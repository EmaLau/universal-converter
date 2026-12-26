"""Catene: piu' strumenti PDF in fila sullo stesso file, anche con una conversione alla fine.

Una catena e' un elenco di passaggi: ``{"tool": "compress", "options": {"level": "high"}}`` per uno strumento PDF,
``{"tool": "convert", "target": "docx"}`` per una conversione. Se il file non e' un PDF e il primo passaggio e' uno
strumento, viene prima convertito in PDF. Le catene salvate stanno in DATA_DIR/chains.json: si creano nella pagina
/admin e si usano dalla pagina web, dall'API (``POST /api/pdf/chain``), dall'app Nextcloud e dalla cartella magica.
"""
from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import threading
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from . import i18n, options, plico
from .formats import ext_of, normalize, stem_of
from .graph import Graph
from .pdftools import OptionError, PdfTool
from .runner import ConvError, zip_many

if TYPE_CHECKING:
    from .jobs import Job, JobManager

MAX_STEPS = 12
MAX_FILES = 50
HIDDEN = "•••"
# strumenti che prendono un PDF e ne restituiscono uno, senza file in piu' ne' dati che valgono per un solo documento
CHAINABLE = ("compress", "ocr", "stamp", "metadata", "rotate", "extract", "remove", "organize", "resize", "nup", "redact",
             "unlock", "protect", "pdfa", "repair")
DEFAULTS = (
    {"name": "Comprimi e numera", "steps": [{"tool": "compress", "options": {"level": "medium"}},
                                            {"tool": "stamp", "options": {"numbers": "true", "num_format": "{n} / {tot}"}}]},
    {"name": "Archivio (OCR + PDF/A)", "steps": [{"tool": "ocr", "options": {}}, {"tool": "pdfa", "options": {}}]},
    {"name": "Pulisci prima di condividere", "steps": [{"tool": "metadata", "options": {"clean": "true"}},
                                                       {"tool": "compress", "options": {"level": "medium"}}]},
)


class ChainError(ValueError):
    """Catena non valida o sconosciuta; ``status`` e' il codice HTTP."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def folder_name(name) -> str:
    """Nome senza i caratteri che una cartella di Nextcloud non accetta ("PDF/A" -> "PDF A")."""
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", str(name or "")).strip(" .")[:60].strip(" .")


def _text(value) -> str:
    """Valore JSON di un'opzione come lo manderebbe un modulo web ("" = no)."""
    if isinstance(value, bool):
        return "true" if value else ""
    if isinstance(value, (str, int, float)):
        return str(value)
    return json.dumps(value)  # es. le zone da oscurare


def check_steps(steps, tools: dict[str, PdfTool], graph: Graph) -> list[dict]:
    """Controlla passaggi e opzioni; restituisce i passaggi puliti, con le opzioni come testo."""
    if isinstance(steps, str):
        try:
            steps = json.loads(steps)
        except (ValueError, RecursionError):
            steps = None
    if not isinstance(steps, list) or not steps or not all(isinstance(s, dict) for s in steps):
        raise ChainError('catena non valida: serve [{"tool": "compress", "options": {}}, ...]')
    if len(steps) > MAX_STEPS:
        raise ChainError(f"troppi passaggi: al massimo {MAX_STEPS}")
    out = []
    for i, s in enumerate(steps):
        name, opts = s.get("tool"), s.get("options") or {}
        if not isinstance(opts, dict):
            raise ChainError('catena non valida: serve [{"tool": "compress", "options": {}}, ...]')
        if name == "convert":
            target = normalize(str(s.get("target") or ""))
            if i < len(steps) - 1:
                raise ChainError("la conversione puo' essere solo l'ultimo passaggio")
            plan = graph.plan("pdf", target) if i else None
            if i and not plan:
                raise ChainError(f"Non so convertire .pdf in .{target or '?'}")
            if not i and not any(target in graph.targets(src) for src in graph.plans):
                raise ChainError(f"Non so convertire .? in .{target or '?'}")
            try:
                if i:
                    options.parse(opts, plan, target)
            except options.OptionError as e:
                raise ChainError(str(e)) from None
            out.append({"tool": "convert", "target": target, "options": opts})
            continue
        tool = tools.get(name) if name in CHAINABLE else None
        if not tool:
            raise ChainError(f"operazione non disponibile nelle catene: {name}")
        unknown = set(opts) - {o["name"] for o in tool.options if o["type"] != "file"}
        if unknown:
            raise ChainError(f"opzione sconosciuta: {sorted(unknown)[0]}")
        clean = {k: _text(v) for k, v in opts.items() if v is not None}
        try:
            tool.parse(clean)
        except OptionError as e:
            raise ChainError(str(e)) from None
        out.append({"tool": name, "options": clean})
    return out


def check_sources(steps: list[dict], names: list[str], graph: Graph) -> None:
    """Ogni file deve poter diventare il formato di partenza della catena."""
    target = steps[0]["target"] if steps[0]["tool"] == "convert" else "pdf"
    for n in names:
        src = ext_of(n)
        if (src != "pdf" or target != "pdf") and not graph.plan(src, target):
            raise ChainError(f"Non so convertire .{src or '?'} in .{target}")


def is_sensitive(steps: list[dict], tools: dict[str, PdfTool]) -> bool:
    return any(s["tool"] in tools and tools[s["tool"]].sensitive for s in steps)


class ChainStore:
    """Catene salvate. Le password dei passaggi "proteggi" restano nel file (permessi 600) e non escono dall'API."""

    def __init__(self, data_dir: Path, tools: dict[str, PdfTool], graph: Graph):
        self.file, self.tools, self.graph = data_dir / "chains.json", tools, graph
        self.lock = threading.Lock()
        if self.file.exists():
            self.items = json.loads(self.file.read_text("utf-8")).get("chains", [])
        else:
            self.items = [{"id": secrets.token_hex(4), "magic": False, **c} for c in DEFAULTS
                          if all(s["tool"] in tools for s in c["steps"])]

    def _save(self) -> None:
        tmp = self.file.with_suffix(".tmp")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump({"chains": self.items}, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.file)

    def _secret(self, step: dict) -> set[str]:
        tool = self.tools.get(step["tool"])
        return {o["name"] for o in tool.options if o["type"] == "password"} if tool else {"password", "owner"}

    def _name(self, name, skip: str = "") -> str:
        """Il nome e' anche quello della cartella in Nextcloud."""
        name = folder_name(name)
        if not name:
            raise ChainError("Dai un nome alla catena")
        if any(c["name"].lower() == name.lower() and c["id"] != skip for c in self.items):
            raise ChainError("Esiste gia' una catena con questo nome")
        return name

    def list(self) -> list[dict]:
        with self.lock:
            return json.loads(json.dumps(self.items))

    def public(self, lang: str = "it") -> list[dict]:
        out = self.list()
        for c in out:
            c["name"] = i18n.t(c["name"], lang)
            for s in c["steps"]:
                s["options"] = {k: HIDDEN if v and k in self._secret(s) else v for k, v in s["options"].items()}
        return out

    def get(self, key: str) -> dict:
        """Catena per id o per nome."""
        for c in self.list():
            if c["id"] == key or key.lower() in (c["name"].lower(), i18n.t(c["name"], "en").lower()):
                return c
        raise ChainError("Catena inesistente", 404)

    def create(self, name, steps, magic: bool = False) -> dict:
        steps = check_steps(steps, self.tools, self.graph)
        with self.lock:
            c = {"id": secrets.token_hex(4), "name": self._name(name), "steps": steps, "magic": bool(magic)}
            self.items.append(c)
            self._save()
        return next(x for x in self.public() if x["id"] == c["id"])

    def update(self, cid: str, name=None, steps=None, magic: bool | None = None) -> dict:
        with self.lock:
            c = next((x for x in self.items if x["id"] == cid), None)
            if not c:
                raise ChainError("Catena inesistente", 404)
            if steps is not None:
                if isinstance(steps, list):
                    self._restore_secrets(steps, c["steps"])
                steps = check_steps(steps, self.tools, self.graph)
            name = self._name(name, cid) if name is not None else c["name"]
            c.update(name=name, steps=c["steps"] if steps is None else steps,
                     magic=c["magic"] if magic is None else bool(magic))
            self._save()
        return next(x for x in self.public() if x["id"] == cid)

    @staticmethod
    def _restore_secrets(steps: list, old: list[dict]) -> None:
        """Le password arrivate nascoste ("•••") restano quelle salvate, anche se i passaggi hanno cambiato posto."""
        for name in {s.get("tool") for s in steps if isinstance(s, dict)}:
            before = [s for s in old if s["tool"] == name]
            for i, s in enumerate(s for s in steps if isinstance(s, dict) and s.get("tool") == name):
                for k, v in (s.get("options") or {}).items() if isinstance(s.get("options"), dict) else ():
                    if v == HIDDEN:
                        s["options"][k] = before[i]["options"].get(k, "") if i < len(before) else ""

    def delete(self, cid: str) -> None:
        with self.lock:
            left = [c for c in self.items if c["id"] != cid]
            if len(left) == len(self.items):
                raise ChainError("Catena inesistente", 404)
            self.items = left
            self._save()

    def prepare(self, chain: str, steps, names: list[str]) -> tuple[PdfTool, dict]:
        """Strumento e opzioni per eseguire una catena salvata (``chain``) o i passaggi ``steps`` su questi file."""
        steps = self.get(chain)["steps"] if chain else check_steps(steps, self.tools, self.graph)
        check_sources(steps, names, self.graph)
        return replace(self.tools["chain"], sensitive=is_sensitive(steps, self.tools)), {"steps": steps}

    def import_plico(self, chains: list[dict]) -> tuple[int, list[str]]:
        """Aggiunge le catene di Plico che non ci sono gia': (quante, quelle lasciate fuori con il motivo)."""
        done, skipped = 0, []
        for c in chains:
            try:
                self.create(c.get("name"), plico.chain_steps(c.get("steps")), bool(c.get("magic")))
                done += 1
            except (ChainError, plico.PlicoError) as e:
                skipped.append(f"{c.get('name')}: {e}")
        return done, skipped


# --------------------------------------------------------------------------------------------- esecuzione
def free_name(names: set[str], name: str) -> str:
    """"a.pdf" -> "a (2).pdf" se c'e' gia'."""
    if name not in names:
        return name
    stem, ext = stem_of(name), name[len(stem_of(name)):]
    k = 2
    while f"{stem} ({k}){ext}" in names:
        k += 1
    return f"{stem} ({k}){ext}"


def make_tool(manager: Callable[[], "JobManager"], graph: Graph, tools: dict[str, PdfTool]) -> PdfTool:
    """Lo strumento "chain", che esegue gli altri strumenti uno dopo l'altro."""

    async def run_file(job: "Job", src: Path, name: str, steps: list[dict], wd: Path, report: Callable[[int, str], None]) -> tuple[Path, list[str]]:
        cur, ext, notes = src, ext_of(name), []
        # copia del lavoro con il nome di questo file: gli strumenti ci leggono il nome e ci scrivono le note
        sub = replace(job, filename=name, names=[name], extras={}, note="", options={}, tool=None, task=None)
        todo = list(steps)
        if ext != "pdf" and todo[0]["tool"] != "convert":
            todo.insert(0, {"tool": "convert", "target": "pdf", "options": {}})
        elif ext == "pdf" and todo[0] == {"tool": "convert", "target": "pdf", "options": {}}:
            todo.pop(0)
        for i, s in enumerate(todo):
            d = wd / f"p{i}"
            d.mkdir()
            sub.note = ""
            if s["tool"] == "convert":
                report(i, f"{ext.upper()} → {s['target'].upper()}")
                sub.target = s["target"]
                sub.options = options.parse(s["options"], graph.plan(ext, s["target"]), s["target"])
                cur = await manager()._convert(sub, cur, ext, s["target"], d)
                ext = "zip" if cur.suffix == ".zip" else s["target"]
            else:
                tool = tools[s["tool"]]
                report(i, tool.title)
                cur, _ = await tool.fn(sub, [cur], tool.parse(s["options"]), d)
                if not cur.exists() or not cur.stat().st_size:
                    raise ConvError(f"{tool.title}: risultato vuoto")
            if sub.note:
                notes += [n for n in sub.note.split("; ") if n not in notes]
            if i:
                shutil.rmtree(wd / f"p{i - 1}", ignore_errors=True)
        if cur == src:  # un PDF da "convertire" in PDF
            cur = Path(shutil.copy(src, wd / "out.pdf"))
        return cur, notes

    async def chain(job: "Job", inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
        steps, total, many = opts["steps"], len(inputs), len(inputs) > 1
        only_convert = len(steps) == 1 and steps[0]["tool"] == "convert"
        outs, used, notes = wd / "out", set(), []
        outs.mkdir()
        for n, (src, name) in enumerate(zip(inputs, job.names)):
            def report(i: int, title: str, n: int = n) -> None:
                job.progress = min(0.99, (n + i / (len(steps) + 1)) / total)
                job.step = f"{n + 1}/{total} · {title}" if many else title
            d = wd / f"f{n}"
            d.mkdir()
            try:
                res, found = await run_file(job, src, name, steps, d, report)
            except (ConvError, ValueError) as e:
                raise ConvError(f"{name}: {e}" if many else str(e)) from None
            suffix = "" if only_convert or many else "-elaborato"
            out = free_name(used, f"{stem_of(name)}{suffix}{res.suffix if res.suffix == '.zip' else '.' + (steps[-1].get('target') or 'pdf')}")
            used.add(out)
            shutil.move(res, outs / out)
            shutil.rmtree(d, ignore_errors=True)
            # con piu' file restano solo gli avvisi: le altre note valgono per un file solo
            notes += [x for x in found if x not in notes and (not many or x.startswith("ATTENZIONE"))]
        job.note = "; ".join(notes)
        if not many:
            return outs / out, out
        return zip_many(sorted(outs.iterdir()), wd / "risultati.zip"), "risultati.zip"

    accept = tuple(dict.fromkeys(["pdf", *graph.payload()["inputs"]]))
    return PdfTool("chain", "Più operazioni in fila", "Una dopo l'altra sugli stessi file, anche con una catena salvata",
                   "Esegui", chain, needs=(), max_files=MAX_FILES, accept=accept, group="Pagine",
                   options=({"name": "chain", "type": "chain", "label": "Catena salvata (nome o id)"},
                            {"name": "steps", "type": "steps", "label": "Operazioni", "tools": list(t for t in CHAINABLE if t in tools)}))
