"""Cartella "magica" in Nextcloud (facoltativa): i file messi li' vengono elaborati da soli.

Si attiva con NEXTCLOUD_URL, NEXTCLOUD_USER e NEXTCLOUD_PASSWORD (una password per le app) oppure
NEXTCLOUD_PASSWORD_FILE. Dentro NEXTCLOUD_MAGIC_DIR c'e' una sottocartella per ogni catena con "cartella magica" attiva
nella pagina /admin: un file messo in "<catena>/" viene elaborato, il risultato va in "<catena>/Fatti/" e l'originale in
"<catena>/Originali/". Se qualcosa va storto l'originale va in "<catena>/Errori/" con un .txt che spiega il motivo.
Una catena fatta di una sola conversione fa di quella cartella un convertitore di formato (es. "In MP3").
"""
from __future__ import annotations

import asyncio
import logging
import shutil
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from base64 import b64encode
from pathlib import Path
from typing import TYPE_CHECKING

from . import i18n
from .chains import ChainError, ChainStore, folder_name, free_name
from .config import Settings
from .formats import ext_of, stem_of
from .jobs import JobError, LocalUpload

if TYPE_CHECKING:
    from .jobs import JobManager

log = logging.getLogger("uvicorn.error")
FOLDERS = {"it": ("Fatti", "Originali", "Errori"), "en": ("Done", "Originals", "Errors")}
TEMPORARY = (".part", ".tmp", ".crdownload", ".download")


class WebDAV:
    def __init__(self, url: str, user: str, password: str):
        self.root = f"{url.rstrip('/')}/remote.php/dav/files/{urllib.parse.quote(user)}"
        self.base_path = urllib.parse.urlparse(self.root).path
        self.auth = "Basic " + b64encode(f"{user}:{password}".encode()).decode()

    def _url(self, path: str) -> str:
        return self.root + urllib.parse.quote("/" + path.strip("/"))

    def request(self, method: str, path: str, body=None, headers: dict | None = None, timeout: int = 120):
        req = urllib.request.Request(self._url(path), body, {"Authorization": self.auth, **(headers or {})}, method=method)
        return urllib.request.urlopen(req, timeout=timeout)

    def listdir(self, path: str) -> list[tuple[str, bool, int]]:
        """[(nome, e' una cartella, dimensione)]"""
        body = b'<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:resourcetype/><d:getcontentlength/></d:prop></d:propfind>'
        with self.request("PROPFIND", path, body, {"Depth": "1", "Content-Type": "application/xml"}) as r:
            tree = ET.fromstring(r.read())
        out, me = [], "/" + path.strip("/")
        for resp in tree.findall("{DAV:}response"):
            href = urllib.parse.unquote(urllib.parse.urlparse(resp.findtext("{DAV:}href") or "").path)
            rel = href[len(urllib.parse.unquote(self.base_path)):].rstrip("/")
            if rel != me:
                out.append((rel.rsplit("/", 1)[-1], resp.find(".//{DAV:}collection") is not None,
                            int(resp.findtext(".//{DAV:}getcontentlength") or 0)))
        return out

    def mkdir(self, path: str) -> None:
        try:
            self.request("MKCOL", path).close()
        except urllib.error.HTTPError as e:
            if e.code != 405:  # 405 = esiste gia'
                raise

    def download(self, path: str, dst: Path) -> None:
        with self.request("GET", path, timeout=3600) as r, dst.open("wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)

    def upload(self, src: Path, path: str) -> None:
        with src.open("rb") as f:  # a pezzi: il file non passa dalla memoria
            self.request("PUT", path, f, {"Content-Type": "application/octet-stream", "Content-Length": str(src.stat().st_size),
                                          "If-None-Match": "*"}, timeout=3600).close()

    def move(self, src: str, dst: str) -> None:
        self.request("MOVE", src, headers={"Destination": self._url(dst), "Overwrite": "F"}).close()


class MagicFolder:
    def __init__(self, settings: Settings, manager: "JobManager", chains: ChainStore):
        self.settings, self.manager, self.chains = settings, manager, chains
        self.root, self.names = settings.magic_dir, FOLDERS.get(settings.magic_lang, FOLDERS["it"])
        self.dav = WebDAV(settings.nextcloud_url, settings.nextcloud_user, settings.nextcloud_password)
        self.stats: dict = {"processed": 0, "errors": 0, "last_run": None, "last_error": None}
        self.finished: set[tuple[str, int]] = set()  # risultato gia' salvato, ma l'originale non si e' lasciato spostare

    def public(self) -> dict:
        s = self.settings
        return {"url": s.nextcloud_url, "user": s.nextcloud_user, "dir": self.root, "poll": s.magic_poll}

    async def loop(self) -> None:
        log.warning("Cartella magica attiva: %s/%s, ogni %s s", self.settings.nextcloud_url, self.root, self.settings.magic_poll)
        while True:
            try:
                await self.run_once()
                self.stats["last_error"] = None
            except Exception as e:  # noqa: BLE001 - rete, credenziali, Nextcloud spento: si riprova al giro dopo
                self.stats["last_error"] = str(e)[:300]
                log.error("Cartella magica: %s", e)
            self.stats["last_run"] = int(time.time())
            await asyncio.sleep(self.settings.magic_poll)

    async def run_once(self) -> int:
        """Un giro su tutte le catene magiche; restituisce quanti file ha elaborato."""
        do = asyncio.to_thread
        active, done, problem = [c for c in self.chains.list() if c.get("magic")], 0, None
        if not active:
            return 0
        parts = self.root.split("/")
        for i in range(1, len(parts) + 1):  # anche le cartelle intermedie, es. "Strumenti/Convertitore"
            await do(self.dav.mkdir, "/".join(parts[:i]))
        for c in active:
            folder = f"{self.root}/{folder_name(c['name'])}"  # le catene predefinite possono avere una "/" nel nome
            await do(self.dav.mkdir, folder)
            files = [(n, size) for n, is_dir, size in await do(self.dav.listdir, folder)
                     if not is_dir and size and not n.startswith((".", "~$")) and not n.lower().endswith(TEMPORARY)]
            if files:
                for sub in self.names:
                    await do(self.dav.mkdir, f"{folder}/{sub}")
            for name, size in files:
                try:
                    done += await self._file(c, folder, name, size)
                except (OSError, ET.ParseError) as e:  # un file che non si sposta non deve fermare gli altri
                    problem = e
        if problem:
            raise problem
        return done

    async def _move(self, folder: str, name: str, sub: str) -> str:
        used = {n for n, _, _ in await asyncio.to_thread(self.dav.listdir, f"{folder}/{sub}")}
        target = free_name(used, name)
        await asyncio.to_thread(self.dav.move, f"{folder}/{name}", f"{folder}/{sub}/{target}")
        return target

    async def _file(self, chain: dict, folder: str, name: str, size: int) -> int:
        done_dir, originals, errors = self.names
        lang, key = self.settings.magic_lang, (f"{folder}/{name}", size)
        if key in self.finished:  # manca solo lo spostamento
            await self._move(folder, name, originals)
            self.finished.discard(key)
            return 0
        tmp, job = Path(tempfile.mkdtemp(prefix="magic-", dir=self.settings.work_dir)), None
        try:
            try:
                tool, opts = self.chains.prepare(chain["id"], None, [name])
                src = tmp / f"in.{ext_of(name) or 'bin'}"
                await asyncio.to_thread(self.dav.download, f"{folder}/{name}", src)
                job = await self.manager.create_tool([(LocalUpload(src), name)], tool, opts, "nextcloud", lang)
                src.unlink()
                await self.manager.wait(job)
            except (JobError, ChainError) as e:
                if e.status == 503:  # coda piena: al prossimo giro
                    return 0
                target = await self._move(folder, name, errors)
                note = tmp / "note.txt"
                note.write_text(f"{name}: {i18n.t(str(e), lang)}\n", encoding="utf-8")
                await asyncio.to_thread(self.dav.upload, note, f"{folder}/{errors}/{target}.txt")
                self.stats["errors"] += 1
                return 0
            # il risultato prende il nome dell'originale: la cartella dice gia' che e' stato elaborato
            used = {n for n, _, _ in await asyncio.to_thread(self.dav.listdir, f"{folder}/{done_dir}")}
            ext = ext_of(job.out_name)
            out = free_name(used, name if ext == ext_of(name) else f"{stem_of(name)}.{ext}")
            await asyncio.to_thread(self.dav.upload, job.out_path, f"{folder}/{done_dir}/{out}")
            self.finished.add(key)
            await self._move(folder, name, originals)
            self.finished.discard(key)
            self.stats["processed"] += 1
            return 1
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            if job:
                self.manager.drop(job)
