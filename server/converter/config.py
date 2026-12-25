"""Impostazioni lette dalle variabili d'ambiente."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping


def truthy(v: str | None) -> bool:
    return (v or "").strip().lower() in ("1", "true", "yes", "si", "on")


def _secret(env: Mapping[str, str], name: str) -> str:
    """Segreto da una variabile o, meglio, da un file (<nome>_FILE)."""
    if env.get(name) or not env.get(f"{name}_FILE"):
        return env.get(name, "")
    try:
        return Path(env[f"{name}_FILE"]).read_text("utf-8").strip()
    except OSError as e:
        logging.getLogger("uvicorn.error").error("%s_FILE non leggibile: %s", name, e)
        return ""


def _pairs(text: str) -> set[tuple[str, str]]:
    """"heic>avif, pdf>epub" -> {("heic", "avif"), ("pdf", "epub")}."""
    out = set()
    for item in text.replace(";", ",").split(","):
        if ">" in item:
            src, dst = (p.strip().lower().lstrip(".") for p in item.split(">", 1))
            if src and dst:
                out.add((src, dst))
    return out


@dataclass(frozen=True)
class Settings:
    work_dir: Path = Path("/work")
    max_parallel: int = 2           # conversioni contemporanee
    max_queue: int = 200            # lavori in memoria (in coda + finiti) prima di rifiutarne altri
    retain_hours: float = 6.0       # dopo quante ore si cancellano i risultati
    max_upload_bytes: int = 20 * 1024**3
    max_output_bytes: int = 50 * 1024**3  # limite per ogni file scritto dai programmi di conversione
    disabled: frozenset[tuple[str, str]] = field(default_factory=frozenset)
    data_dir: Path | None = None    # chiavi API e impostazioni dell'area admin (predefinita: <work_dir>/data)
    admin_password: str = ""        # password della pagina /admin (oppure file admin-password in data_dir)
    require_key: bool = False       # valore iniziale di "chiave obbligatoria per le API"
    admin_login: bool = True        # valore iniziale di "password per l'area admin"
    edition: str = "full"           # "pdf" = immagine con i soli strumenti PDF (la imposta il Dockerfile)
    plico_api: bool = True          # vecchi indirizzi dell'API di Plico (plico.py), fino alla 4.0
    webhook_secret: str = ""        # firma HMAC dei webhook (X-Converter-Signature)
    webhook_hosts: frozenset[str] = field(default_factory=frozenset)  # host ammessi per callback_url (vuoto = tutti)
    metrics: bool = True            # GET /metrics per Prometheus
    previews: bool = True           # anteprima dei risultati nella pagina (GET /api/jobs/{id}/preview)
    url_import: bool = True         # conversione di un file da un indirizzo web (POST /api/fetch)
    url_allow_private: bool = False # anche indirizzi della rete locale per POST /api/fetch
    whisper_url: str = ""           # servizio di trascrizione compatibile con OpenAI (vuoto = niente trascrizioni)
    whisper_model: str = ""         # modello chiesto al servizio (es. Systran/faster-whisper-small)
    whisper_api_key: str = ""       # chiave per il servizio, se la chiede
    tool_memory_bytes: int = 3 * 1024**3  # memoria massima dei convertitori in Python (pdf2docx, PyMuPDF...)
    auto_ocr: bool = True           # OCR automatico delle scansioni prima di PDF -> Word, Excel, testo
    ocr_lang: str = "ita+eng"       # lingue di Tesseract per l'OCR automatico
    keep_jobs: bool = True          # i lavori (in coda e finiti) sopravvivono al riavvio del servizio
    nextcloud_url: str = ""         # cartella magica (magic.py): attiva solo con indirizzo, utente e password
    nextcloud_user: str = ""
    nextcloud_password: str = field(default="", repr=False)
    magic_dir: str = "Convertitore"
    magic_poll: int = 60            # secondi tra un controllo e l'altro
    magic_lang: str = "it"          # lingua delle sottocartelle (Fatti/Done...) e dei messaggi

    @property
    def magic(self) -> bool:
        return bool(self.nextcloud_url and self.nextcloud_user and self.nextcloud_password)

    @property
    def jobs_dir(self) -> Path:
        return self.work_dir / "jobs"

    @property
    def keys_dir(self) -> Path:
        return self.data_dir or self.work_dir / "data"

    @classmethod
    def from_env(cls, env: Mapping[str, str] = os.environ) -> "Settings":
        work = Path(env.get("WORK_DIR", "/work"))
        disabled = _pairs(env.get("DISABLED_CONVERSIONS", ""))
        # Compatibilita': elenco [[src, dst], ...] scritto da selftest.py --write-disabled
        legacy = work / "disabled.json"
        if legacy.exists():
            try:
                disabled |= {(str(a), str(b)) for a, b in json.loads(legacy.read_text())}
            except (ValueError, TypeError):
                pass
        return cls(
            work_dir=work,
            max_parallel=max(1, int(env.get("MAX_PARALLEL", "2"))),
            max_queue=max(1, int(env.get("MAX_QUEUE", "200"))),
            retain_hours=float(env.get("RETAIN_HOURS", "6")),
            max_upload_bytes=int(float(env.get("MAX_UPLOAD_GB", "20")) * 1024**3),
            max_output_bytes=int(float(env.get("MAX_OUTPUT_GB", "50")) * 1024**3),
            disabled=frozenset(disabled),
            data_dir=Path(env["DATA_DIR"]) if env.get("DATA_DIR") else None,
            admin_password=env.get("CONVERTER_ADMIN_PASSWORD", ""),
            require_key=truthy(env.get("API_REQUIRE_KEY")),
            admin_login=truthy(env.get("CONVERTER_ADMIN_LOGIN", "true")),
            edition="pdf" if env.get("EDITION", "").strip().lower() == "pdf" else "full",
            plico_api=truthy(env.get("PLICO_API", "true")),
            webhook_secret=env.get("WEBHOOK_SECRET", ""),
            webhook_hosts=frozenset(h.strip().lower() for h in env.get("WEBHOOK_HOSTS", "").split(",") if h.strip()),
            metrics=truthy(env.get("METRICS", "true")),
            previews=truthy(env.get("PREVIEWS", "true")),
            url_import=truthy(env.get("URL_IMPORT", "true")),
            url_allow_private=truthy(env.get("URL_ALLOW_PRIVATE")),
            whisper_url=env.get("WHISPER_URL", "").strip(),
            whisper_model=env.get("WHISPER_MODEL", "Systran/faster-whisper-small").strip(),
            whisper_api_key=env.get("WHISPER_API_KEY", ""),
            tool_memory_bytes=int(float(env.get("TOOL_MEMORY_GB", "3")) * 1024**3),
            auto_ocr=truthy(env.get("AUTO_OCR", "true")),
            ocr_lang=env.get("OCR_LANG", "ita+eng").strip() or "ita+eng",
            keep_jobs=truthy(env.get("KEEP_JOBS", "true")),
            nextcloud_url=env.get("NEXTCLOUD_URL", "").strip().rstrip("/"),
            nextcloud_user=env.get("NEXTCLOUD_USER", "").strip(),
            nextcloud_password=_secret(env, "NEXTCLOUD_PASSWORD"),
            magic_dir=env.get("NEXTCLOUD_MAGIC_DIR", "").strip().strip("/") or "Convertitore",
            magic_poll=max(15, int(env.get("NEXTCLOUD_POLL_SECONDS") or "60")),
            magic_lang="en" if env.get("NEXTCLOUD_MAGIC_LANG", "it").strip().lower() == "en" else "it",
        )
