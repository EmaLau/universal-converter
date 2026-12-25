"""Chiavi API e area admin, sul modello di Gokapi (stesso schema di Plico).

- Le chiavi hanno un nome e dei permessi (uno per funzione dell'API). Si creano nella pagina /admin,
  protetta da una password; la chiave intera si vede una sola volta e sul disco resta solo il suo hash SHA-256.
- Gli script mandano la chiave nell'intestazione `apikey`. La pagina web non ne ha bisogno: quando la
  si apre riceve un cookie di sessione firmato.
- L'obbligo della chiave si attiva e si disattiva dalla pagina /admin (salvato in settings.json);
  API_REQUIRE_KEY da' solo il valore iniziale. Se attivo, le chiamate all'API senza chiave e senza la
  sessione della pagina vengono rifiutate.
- Anche la password dell'area admin si puo' disattivare dalla pagina /admin (valore iniziale da
  CONVERTER_ADMIN_LOGIN, predefinito true). Senza password chiunque raggiunga il servizio gestisce le chiavi.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path

from fastapi.security import APIKeyHeader

from . import plico
from .jobs import JobError

# permesso -> descrizione mostrata nella pagina admin
PERMISSIONS = {
    "formats": "Formati e piani di conversione",
    "convert": "Avviare conversioni e strumenti PDF",
    "jobs": "Stato, download e cancellazione dei lavori",
}

KEY_PREFIX = "uconv_"
SESSION_COOKIE = "uconv_session"
ADMIN_COOKIE = "uconv_admin"
SESSION_TTL = 30 * 24 * 3600  # la pagina rinnova la sessione a ogni apertura
ADMIN_TTL = 12 * 3600
LAST_USED_EVERY = 60  # secondi tra un salvataggio e l'altro dell'"ultimo uso"

header_scheme = APIKeyHeader(name="apikey", auto_error=False,
                             description="Chiave creata nella pagina /admin")


def permission_for(method: str, path: str) -> str | None:
    """Permesso richiesto da una chiamata all'API, oppure None se la chiamata non ne richiede."""
    if path in ("/api/formats", "/api/pdf", "/api/pdf/chains", "/api/chains") or path.startswith("/api/plan/"):
        return "formats" if method == "GET" else None
    if path.startswith("/api/options/"):
        return "formats" if method == "GET" else None
    if path in ("/api/jobs", "/api/fetch") or re.fullmatch(r"/api/pdf/[^/]+", path):
        return "convert" if method == "POST" else None
    if re.fullmatch(r"/api/jobs/[^/]+(/download|/preview)?", path):
        return "jobs"
    if plico.perm_of(path):  # vecchi indirizzi di Plico
        return "convert" if method == "POST" else None
    return None


class KeyStore:
    def __init__(self, data_dir: Path, admin_password: str = "", require_key: bool = False,
                 admin_login: bool = True):
        self.dir = data_dir
        self.dir.mkdir(parents=True, exist_ok=True)
        self.file = self.dir / "apikeys.json"
        self.settings_file = self.dir / "settings.json"
        self.lock = threading.Lock()
        self.require_key = require_key
        self.admin_login = admin_login
        if self.settings_file.exists():
            saved = json.loads(self.settings_file.read_text("utf-8"))
            self.require_key = bool(saved.get("require_key", self.require_key))
            self.admin_login = bool(saved.get("admin_login", self.admin_login))
        self.secret = self._load_secret()
        f = self.dir / "admin-password"
        self.admin_password = admin_password or (f.read_text("utf-8").strip() if f.exists() else "")
        self.keys: dict[str, dict] = {}
        self._dirty = False
        self._last_save = 0.0
        self._failures: dict[str, list[float]] = {}
        if self.file.exists():
            self.keys = json.loads(self.file.read_text("utf-8")).get("keys", {})

    # ------------------------------------------------------------ configurazione

    def _load_secret(self) -> bytes:
        f = self.dir / "secret"
        if not f.exists():
            self._write_private(f, secrets.token_hex(32))
        return bytes.fromhex(f.read_text().strip())

    @staticmethod
    def _write_private(path: Path, text: str):
        tmp = path.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)

    @property
    def admin_enabled(self) -> bool:
        return bool(self.admin_password) or not self.admin_login

    def is_admin(self, cookie: str | None) -> bool:
        return self.admin_enabled and (not self.admin_login or self.verify("admin", cookie))

    def update_settings(self, require_key: bool | None = None, admin_login: bool | None = None):
        with self.lock:
            if admin_login and not self.admin_password:
                raise JobError(400, "Imposta prima una password (CONVERTER_ADMIN_PASSWORD o file admin-password)")
            if require_key is not None:
                self.require_key = bool(require_key)
            if admin_login is not None:
                self.admin_login = bool(admin_login)
            self._write_private(self.settings_file, json.dumps({"require_key": self.require_key,
                                                                "admin_login": self.admin_login}))

    # ------------------------------------------------------------ chiavi

    def _save(self):
        self._write_private(self.file, json.dumps({"keys": self.keys}, indent=1, ensure_ascii=False))
        self._dirty = False
        self._last_save = time.time()

    @staticmethod
    def _hash(key: str) -> str:
        return hashlib.sha256(key.encode()).hexdigest()

    @staticmethod
    def _limit(value, name: str) -> int | None:
        """Limite di una chiave: intero positivo, oppure None/0/"" = nessun limite."""
        if value in (None, "", 0):
            return None
        try:
            v = int(value)
        except (TypeError, ValueError):
            raise JobError(400, f"Limite non valido: {name}") from None
        if v < 0 or v > 10**7:
            raise JobError(400, f"Limite non valido: {name}")
        return v or None

    def limits(self, kid: str) -> dict | None:
        rec = self.keys.get(kid)
        if not rec:
            return None
        return {"max_jobs": rec.get("max_jobs"), "max_daily_mb": rec.get("max_daily_mb")}

    def create(self, name: str, perms: list[str], max_jobs=None, max_daily_mb=None) -> tuple[str, dict]:
        name = name.strip()[:80]
        if not name:
            raise JobError(400, "Dai un nome alla chiave")
        perms = self._clean_perms(perms)
        key = KEY_PREFIX + secrets.token_urlsafe(32)
        kid = secrets.token_hex(6)
        rec = {"name": name, "hash": self._hash(key), "prefix": key[:10], "perms": perms,
               "created": int(time.time()), "last_used": None,
               "max_jobs": self._limit(max_jobs, "max_jobs"), "max_daily_mb": self._limit(max_daily_mb, "max_daily_mb")}
        with self.lock:
            self.keys[kid] = rec
            self._save()
        return key, self.public(kid, rec)

    _UNSET = object()

    def update(self, kid: str, name: str | None, perms: list[str] | None, max_jobs=_UNSET,
               max_daily_mb=_UNSET) -> dict:
        with self.lock:
            rec = self.keys.get(kid)
            if not rec:
                raise JobError(404, "Chiave inesistente")
            if name is not None and name.strip():
                rec["name"] = name.strip()[:80]
            if perms is not None:
                rec["perms"] = self._clean_perms(perms)
            if max_jobs is not KeyStore._UNSET:
                rec["max_jobs"] = self._limit(max_jobs, "max_jobs")
            if max_daily_mb is not KeyStore._UNSET:
                rec["max_daily_mb"] = self._limit(max_daily_mb, "max_daily_mb")
            self._save()
            return self.public(kid, rec)

    def delete(self, kid: str):
        with self.lock:
            if self.keys.pop(kid, None) is None:
                raise JobError(404, "Chiave inesistente")
            self._save()

    def list(self) -> list[dict]:
        with self.lock:
            return [self.public(k, r) for k, r in sorted(self.keys.items(), key=lambda kv: kv[1]["created"])]

    @staticmethod
    def public(kid: str, rec: dict) -> dict:
        return {"id": kid, "name": rec["name"], "prefix": rec["prefix"], "perms": rec["perms"],
                "created": rec["created"], "last_used": rec["last_used"],
                "max_jobs": rec.get("max_jobs"), "max_daily_mb": rec.get("max_daily_mb"), "plico": rec.get("plico", [])}

    def plico_perms(self, kid: str) -> set[str] | None:
        """Permessi di Plico di una chiave importata; None se la chiave puo' gia' usare tutti gli strumenti."""
        rec = self.keys.get(kid) or {}
        return None if "convert" in rec.get("perms", []) else set(rec.get("plico", []))

    def import_plico(self, keys: dict[str, dict]) -> int:
        """Chiavi di Plico: valgono solo sui suoi vecchi indirizzi e con i permessi che avevano, finche' in /admin non
        si danno loro anche quelli del convertitore."""
        with self.lock:
            known, done = {r["hash"] for r in self.keys.values()}, 0
            for rec in keys.values():
                if not re.fullmatch(r"[0-9a-f]{64}", rec["hash"]) or rec["hash"] in known:
                    continue
                kid = secrets.token_hex(6)
                self.keys[kid] = {"name": str(rec["name"])[:80], "hash": rec["hash"], "prefix": str(rec["prefix"])[:10], "perms": [],
                                  "created": int(rec["created"]), "last_used": rec.get("last_used"), "max_jobs": None,
                                  "max_daily_mb": None, "plico": [p for p in rec["perms"] if p in plico.PERMS]}
                done += 1
            if done:
                self._save()
            return done

    @staticmethod
    def _clean_perms(perms: list[str]) -> list[str]:
        bad = [p for p in perms if p not in PERMISSIONS]
        if bad:
            raise JobError(400, f"Permessi sconosciuti: {', '.join(bad)}")
        return [p for p in PERMISSIONS if p in perms]

    def check_key(self, key: str, perm: str, old: str | None = None) -> str:
        """401 se la chiave non esiste, 403 se non ha il permesso; aggiorna l'ultimo uso e restituisce l'id.
        ``old``: permesso di Plico che basta al posto di ``perm`` ("" = uno qualsiasi)."""
        h = self._hash(key)
        with self.lock:
            for kid, rec in self.keys.items():
                if hmac.compare_digest(rec["hash"], h):
                    break
            else:
                raise JobError(401, "Chiave API non valida")
            mine = rec.get("plico", [])
            if perm not in rec["perms"] and not (old is not None and (old in mine or (not old and mine))):
                raise JobError(403, f"La chiave non ha il permesso '{old if mine and old else perm}'")
            now = time.time()
            rec["last_used"] = int(now)
            if now - self._last_save >= LAST_USED_EVERY:
                self._save()
            else:
                self._dirty = True
            return kid

    def flush(self):
        with self.lock:
            if self._dirty:
                self._save()

    # ------------------------------------------------------------ token firmati (cookie)

    def sign(self, kind: str, ttl: int) -> str:
        exp = str(int(time.time()) + ttl)
        mac = hmac.new(self.secret, f"{kind}.{exp}".encode(), hashlib.sha256).hexdigest()
        return f"{exp}.{mac}"

    def verify(self, kind: str, token: str | None) -> bool:
        if not token or "." not in token:
            return False
        exp, mac = token.split(".", 1)
        good = hmac.new(self.secret, f"{kind}.{exp}".encode(), hashlib.sha256).hexdigest()
        return hmac.compare_digest(mac, good) and exp.isdigit() and int(exp) > time.time()

    # ------------------------------------------------------------ login admin

    def login(self, ip: str, password: str) -> bool:
        now = time.time()
        recent = [t for t in self._failures.get(ip, []) if now - t < 600]
        if len(recent) >= 5:
            raise JobError(429, "Troppi tentativi: riprova tra qualche minuto")
        if self.admin_password and hmac.compare_digest(password.encode(), self.admin_password.encode()):
            self._failures.pop(ip, None)
            return True
        recent.append(now)
        self._failures[ip] = recent
        return False
