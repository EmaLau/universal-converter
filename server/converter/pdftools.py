"""Strumenti PDF: unire, dividere, estrarre o togliere pagine, ruotare, comprimere, OCR, oscurare, firmare, confrontare.

A differenza delle conversioni (un file -> un formato) uno strumento riceve uno o piu' PDF e delle opzioni.
Firma comune: ``async def tool(job, inputs, opts, wd) -> (risultato, nome del file da scaricare)``
  inputs  i PDF caricati, nell'ordine in cui sono arrivati
  opts    opzioni gia' controllate da ``PdfTool.parse``; i file in piu' (opzioni "file") sono in job.extras
  wd      cartella vuota in cui scrivere il risultato
"""
from __future__ import annotations

import importlib.util
import json
import math
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Awaitable, Callable

from .formats import stem_of
from .runner import ConvError, run, zip_many
from .tools import pdf_page_count

if TYPE_CHECKING:
    from .jobs import Job

ToolFn = Callable[["Job", list[Path], dict, Path], Awaitable[tuple[Path, str]]]
MAX_FILES = 50
MAX_AREAS = 2000
_RANGE = re.compile(r"^(\d+)?(-)?(\d+)?$")
_LANG = re.compile(r"^[a-z_]{3,10}(\+[a-z_]{3,10}){0,4}$")


class OptionError(ValueError):
    """Opzione non valida: il messaggio viene mostrato all'utente (HTTP 400)."""


# ------------------------------------------------------------------------------------- intervalli di pagine
def parse_ranges(text: str, total: int | None = None) -> list[tuple[int, int | None]]:
    """"1-3, 5, 8-" -> [(1, 3), (5, 5), (8, None)]; None = fino all'ultima pagina.

    Con ``total`` controlla anche che le pagine esistano e sostituisce None con l'ultima pagina.
    """
    out: list[tuple[int, int | None]] = []
    for part in re.split(r"[,;\s]+", re.sub(r"\s*-\s*", "-", text.strip())):
        if not part:
            continue
        m = _RANGE.match(part)
        if not m or not (m.group(1) or m.group(3)):
            raise OptionError(f"intervallo di pagine non valido: '{part}' (esempio: 1-3, 5, 8-)")
        a, dash, b = m.groups()
        start = int(a) if a else 1
        end = (int(b) if b else None) if dash else start
        if start < 1 or (end is not None and end < start):
            raise OptionError(f"intervallo di pagine non valido: '{part}'")
        if total is not None:
            end = total if end is None else end
            if end > total:
                raise OptionError(f"il PDF ha {total} pagine: '{part}' va oltre")
        out.append((start, end))
    if not out:
        raise OptionError("indica almeno una pagina (esempio: 1-3, 5)")
    return out


def qpdf_ranges(ranges: list[tuple[int, int | None]]) -> str:
    return ",".join(f"{a}" if a == b else f"{a}-{b if b is not None else 'z'}" for a, b in ranges)


def complement(ranges: list[tuple[int, int | None]], total: int) -> list[tuple[int, int]]:
    """Pagine NON comprese negli intervalli, come intervalli."""
    drop = {p for a, b in ranges for p in range(a, (b or total) + 1)}
    keep, out = [p for p in range(1, total + 1) if p not in drop], []
    for p in keep:
        if out and out[-1][1] == p - 1:
            out[-1] = (out[-1][0], p)
        else:
            out.append((p, p))
    return out


# ------------------------------------------------------------------------------------------------ strumenti
async def merge(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    out = wd / "out.pdf"
    await run(["qpdf", "--empty", "--pages", *map(str, inputs), "--", str(out)], timeout=1800)
    return out, f"{stem_of(job.filename)}-unito.pdf"


async def split(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Senza intervalli: un PDF per pagina. Con intervalli: un PDF per intervallo. Risultato in uno zip."""
    src, stem = inputs[0], stem_of(job.filename)
    parts = wd / "parts"
    parts.mkdir()
    total = await pdf_page_count(src)
    if not opts["pages"]:
        if total < 2:
            raise ConvError("il PDF ha una sola pagina: non c'e' niente da dividere")
        await run(["qpdf", "--split-pages", str(src), str(parts / f"{stem}-pagina.pdf")], timeout=1800)
    else:
        ranges = parse_ranges(opts["pages"], total)
        for i, r in enumerate(ranges, 1):
            job.progress = (i - 1) / len(ranges)
            name = f"{stem}-{r[0]}" + (f"-{r[1]}" if r[1] != r[0] else "") + ".pdf"
            await run(["qpdf", str(src), "--pages", str(src), qpdf_ranges([r]), "--", str(parts / name)],
                      timeout=900)
    files = sorted(parts.iterdir())
    if len(files) == 1:
        return files[0], files[0].name
    return zip_many(files, wd / "parti.zip"), f"{stem}-diviso.zip"


async def extract(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    src, out = inputs[0], wd / "out.pdf"
    ranges = parse_ranges(opts["pages"], await pdf_page_count(src))
    await run(["qpdf", str(src), "--pages", str(src), qpdf_ranges(ranges), "--", str(out)], timeout=900)
    return out, f"{stem_of(job.filename)}-estratto.pdf"


async def remove(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    src, out = inputs[0], wd / "out.pdf"
    total = await pdf_page_count(src)
    keep = complement(parse_ranges(opts["pages"], total), total)
    if not keep:
        raise ConvError("non puoi togliere tutte le pagine")
    await run(["qpdf", str(src), "--pages", str(src), qpdf_ranges(keep), "--", str(out)], timeout=900)
    return out, f"{stem_of(job.filename)}-senza-pagine.pdf"


async def rotate(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    src, out = inputs[0], wd / "out.pdf"
    spec = f"+{opts['angle']}"
    if opts["pages"]:
        spec += ":" + qpdf_ranges(parse_ranges(opts["pages"], await pdf_page_count(src)))
    await run(["qpdf", str(src), str(out), f"--rotate={spec}"], timeout=900)
    return out, f"{stem_of(job.filename)}-ruotato.pdf"


COMPRESS_LEVELS = {"low": "/printer", "medium": "/ebook", "high": "/screen"}
# Scansioni in bianco e nero (1 bit, di solito CCITT G4 a 300 dpi): i preset di Ghostscript le lasciano a 300 dpi
# o piu', e il file non cala mai. Ghostscript abbassa la risoluzione solo se il rapporto supera 1,5
# (300 -> 200 non basta), quindi i valori sono 150 e 100: il testo resta leggibile, il file pesa meta' o meno.
COMPRESS_MONO_DPI = {"low": 300, "medium": 150, "high": 100}


async def compress(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Ghostscript ricomprime le immagini; se il risultato non e' piu' piccolo si tiene l'originale."""
    src, out = inputs[0], wd / "out.pdf"
    await run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.6",
               f"-dPDFSETTINGS={COMPRESS_LEVELS[opts['level']]}", "-dDetectDuplicateImages=true",
               "-dCompressFonts=true", "-dDownsampleMonoImages=true",
               f"-dMonoImageResolution={COMPRESS_MONO_DPI[opts['level']]}", f"-sOutputFile={out}", str(src)],
              timeout=3600)
    before, after = src.stat().st_size, out.stat().st_size if out.exists() else 0
    if not after or after >= before:
        shutil.copy(src, out)
        job.note = "il PDF era gia' compresso: hai ricevuto l'originale"
    else:
        job.note = f"dimensione ridotta del {round(100 * (1 - after / before))}%"
    return out, f"{stem_of(job.filename)}-compresso.pdf"


async def ocr(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Aggiunge il testo riconosciuto sotto le immagini delle pagine: il PDF diventa ricercabile e copiabile."""
    src, out = inputs[0], wd / "out.pdf"
    mode = "--force-ocr" if opts["force"] else "--skip-text"  # di base non tocca le pagine che hanno gia' testo
    await run(["ocrmypdf", "-q", "-l", opts["lang"], mode, "--rotate-pages", "--jobs", "2",
               "--output-type", "pdf", str(src), str(out)], timeout=4 * 3600)
    return out, f"{stem_of(job.filename)}-ocr.pdf"


# ------------------------------------------------------------------- strumenti di Plico (pdfops.py, processo a parte)
async def pdfop(op: str, inputs: list[Path], wd: Path, opts: dict | None = None, *, timeout: int = 1800) -> tuple[Path, dict]:
    """Esegue un'operazione di pdfops.py con il limite di memoria: (PDF prodotto, dati dell'operazione)."""
    out, result = wd / "out.pdf", wd / "result.json"
    req = {"op": op, "inputs": [str(p) for p in inputs], "out": str(out), "result": str(result), "opts": opts or {}}
    path = os.environ.get("PDFOPS_PATH", "")  # cartella con la versione di PyMuPDF riservata a questi strumenti (Dockerfile)
    await run([sys.executable or "python3", str(Path(__file__).with_name("pdfops.py"))], timeout=timeout, limit_memory=True,
              stdin=json.dumps(req).encode(), env={"PYTHONPATH": path} if path else None)
    res = json.loads(result.read_text(encoding="utf-8"))
    if "error" in res:
        raise ConvError(res["error"])
    return out, res


async def redact(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    out, res = await pdfop("redact", inputs, wd, opts)
    n = res["redactions"]
    job.note = ("ATTENZIONE: niente da oscurare trovato, il PDF contiene ancora tutto (se è una scansione, prima usa OCR PDF "
                "o disegna le zone)" if not n else "1 punto oscurato" if n == 1 else f"{n} punti oscurati")
    return out, f"{stem_of(job.filename)}-oscurato.pdf"


async def sign(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    area = (opts["area"] or [{"page": 0, "box": [0.6, 0.82, 0.92, 0.92]}])[0]
    out, res = await pdfop("sign", inputs, wd, {"image": str(job.extras["image"]), "area": area})
    job.note = f"firma a pagina {res['page']}"
    return out, f"{stem_of(job.filename)}-firmato.pdf"


async def compare(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    out, res = await pdfop("compare", inputs, wd, {**opts, "lang": job.lang, "names": job.names})
    n = res["pages_changed"]
    job.note = "i due PDF sono uguali" if not n else "1 pagina diversa" if n == 1 else f"{n} pagine diverse"
    return out, f"{stem_of(job.filename)}-confronto.pdf"


def _redact_check(opts: dict) -> None:
    if not (opts["terms"].strip(" ;\n") or opts["regex"] or opts["areas"]
            or any(opts[k] for k in ("email", "phone", "iban", "cf", "card"))):
        raise OptionError("scrivi che cosa oscurare o disegna le zone")
    if opts["regex"]:
        try:
            re.compile(opts["regex"])
        except re.error:
            raise OptionError("espressione regolare non valida") from None


def parse_areas(text: str, limit: int) -> list[dict]:
    """JSON [{"page": 1, "box": [x0, y0, x1, y1]}, ...]: pagina da 1 (0 = ultima), zona in frazioni della pagina."""
    try:
        rows = json.loads(text)
        areas = [{"page": r["page"], "box": [float(v) for v in r["box"]]} for r in rows]
        ok = all(type(a["page"]) is int and a["page"] >= 0 and len(a["box"]) == 4
                 and all(math.isfinite(v) and 0 <= v <= 1 for v in a["box"])
                 and a["box"][0] != a["box"][2] and a["box"][1] != a["box"][3] for a in areas)
    except (ValueError, TypeError, KeyError, RecursionError):
        ok = False
    if not ok:
        raise OptionError('zone non valide: serve [{"page": 1, "box": [x0, y0, x1, y1]}] con valori tra 0 e 1')
    if len(areas) > limit:
        raise OptionError(f"troppe zone: {len(areas)} (al massimo {limit})")
    return areas


# --------------------------------------------------------------------------------------------- definizioni
@dataclass(frozen=True)
class PdfTool:
    name: str
    title: str
    description: str
    action: str                 # testo del pulsante
    fn: ToolFn
    needs: tuple[str, ...] = ("qpdf",)
    min_files: int = 1
    max_files: int = 1
    options: tuple[dict, ...] = field(default_factory=tuple)
    modules: tuple[str, ...] = ()   # moduli Python richiesti
    sensitive: bool = False         # dati riservati: niente stato su disco, file cancellati dopo il download
    check: Callable[[dict], None] | None = None  # controllo delle opzioni nel loro insieme

    @property
    def file_options(self) -> list[dict]:
        return [o for o in self.options if o["type"] == "file"]

    def parse(self, form: dict[str, str]) -> dict:
        """Controlla le opzioni ricevute; solleva OptionError con un messaggio comprensibile."""
        opts: dict = {}
        for o in self.options:
            raw = (form.get(o["name"]) or "").strip()
            if o["type"] == "pages":
                if raw:
                    parse_ranges(raw)  # solo la sintassi: le pagine si controllano quando si apre il PDF
                elif o.get("required"):
                    raise OptionError(f"indica le pagine ({o['label'].lower()})")
                opts[o["name"]] = raw
            elif o["type"] == "select":
                raw = raw or o["default"]
                if raw not in [c[0] for c in o["choices"]]:
                    raise OptionError(f"valore non valido per '{o['label']}': {raw}")
                opts[o["name"]] = raw
            elif o["type"] == "bool":
                # campo assente = valore predefinito; campo vuoto = no
                opts[o["name"]] = raw.lower() in ("1", "true", "on", "yes", "si") if form.get(o["name"]) is not None \
                    else bool(o.get("default"))
            elif o["type"] == "lang":
                raw = (raw or o["default"]).lower()
                if not _LANG.match(raw):
                    raise OptionError("lingue non valide: usa i codici di Tesseract, per esempio ita+eng")
                opts[o["name"]] = raw
            elif o["type"] == "text":
                if len(raw) > o.get("max_length", 1000):
                    raise OptionError(f"testo troppo lungo per '{o['label']}'")
                if o.get("required") and not raw:
                    raise OptionError(f"manca '{o['label']}'")
                opts[o["name"]] = raw
            elif o["type"] == "number":
                try:
                    v = float(raw.replace(",", ".")) if raw else float(o["default"])
                    if not (o["min"] <= v <= o["max"]) or (o.get("integer") and v != int(v)):
                        raise ValueError
                except ValueError:
                    raise OptionError(f"valore non valido per '{o['label']}': {raw}") from None
                opts[o["name"]] = int(v) if o.get("integer") else v
            elif o["type"] == "areas":
                opts[o["name"]] = parse_areas(raw, o.get("max", MAX_AREAS)) if raw else []
        if opts.get("angle"):
            opts["angle"] = int(opts["angle"])
        if self.check:
            self.check(opts)
        return opts

    def public(self) -> dict:
        return {"name": self.name, "title": self.title, "description": self.description, "action": self.action,
                "min_files": self.min_files, "max_files": self.max_files, "options": list(self.options), "sensitive": self.sensitive}


PAGES_OPT = {"name": "pages", "type": "pages", "label": "Pagine", "placeholder": "1-3, 5, 8-"}
TOOLS = (
    PdfTool("merge", "Unisci PDF", "Più PDF in uno solo, nell'ordine scelto", "Unisci", merge,
            min_files=2, max_files=MAX_FILES),
    PdfTool("split", "Dividi PDF", "Un PDF per pagina o per intervallo", "Dividi", split,
            options=({**PAGES_OPT, "label": "Intervalli (vuoto = una pagina per file)"},)),
    PdfTool("extract", "Estrai pagine", "Un nuovo PDF con le pagine scelte", "Estrai", extract,
            options=({**PAGES_OPT, "required": True},)),
    PdfTool("remove", "Togli pagine", "Elimina le pagine che non servono", "Togli le pagine", remove,
            options=({**PAGES_OPT, "required": True},)),
    PdfTool("rotate", "Ruota PDF", "Raddrizza tutte le pagine o solo alcune", "Ruota", rotate,
            options=({"name": "angle", "type": "select", "label": "Rotazione", "default": "90",
                      "choices": [["90", "90° in senso orario"], ["180", "180°"], ["270", "90° in senso antiorario"]]},
                     {**PAGES_OPT, "label": "Pagine (vuoto = tutte)"})),
    PdfTool("compress", "Comprimi PDF", "Riduci il peso ricomprimendo le immagini", "Comprimi", compress,
            needs=("gs",),
            options=({"name": "level", "type": "select", "label": "Compressione", "default": "medium",
                      "choices": [["low", "Bassa (qualità di stampa)"], ["medium", "Media (consigliata)"],
                                  ["high", "Alta (file più piccolo)"]]},)),
    PdfTool("ocr", "OCR PDF", "Rendi ricercabile il testo delle scansioni", "Riconosci il testo", ocr,
            needs=("ocrmypdf",),
            options=({"name": "lang", "type": "lang", "label": "Lingue", "default": "ita+eng",
                      "placeholder": "ita+eng"},
                     {"name": "force", "type": "bool", "label": "Rifai l'OCR anche sulle pagine che hanno già testo"})),
    PdfTool("redact", "Oscura PDF", "Togli davvero parole, dati personali e zone, non solo coperti", "Oscura", redact,
            needs=(), modules=("pymupdf",), sensitive=True, check=_redact_check,
            options=({"name": "terms", "type": "text", "label": "Parole o frasi, una per riga", "multiline": True,
                      "max_length": 20000},
                     {"name": "email", "type": "bool", "label": "Indirizzi email"},
                     {"name": "phone", "type": "bool", "label": "Numeri di telefono"},
                     {"name": "iban", "type": "bool", "label": "IBAN"},
                     {"name": "cf", "type": "bool", "label": "Codici fiscali"},
                     {"name": "card", "type": "bool", "label": "Numeri di carte"},
                     {"name": "areas", "type": "areas", "label": "Zone da oscurare", "max": MAX_AREAS},
                     {"name": "regex", "type": "text", "label": "Espressione regolare", "max_length": 500},
                     {"name": "clean_metadata", "type": "bool", "label": "Togli anche autore, titolo e altri metadati",
                      "default": True})),
    PdfTool("sign", "Firma PDF", "Metti l'immagine della tua firma sulla pagina", "Firma", sign,
            needs=(), modules=("pymupdf", "PIL"), sensitive=True,
            options=({"name": "image", "type": "file", "label": "Immagine della firma (PNG o JPG)", "required": True,
                      "accept": "image/png,image/jpeg,image/webp"},
                     {"name": "area", "type": "areas", "label": "Posizione (vuoto = in basso a destra, ultima pagina)",
                      "max": 1})),
    PdfTool("compare", "Confronta PDF", "Le differenze tra due versioni: parole e zone cambiate", "Confronta", compare,
            needs=(), modules=("pymupdf", "PIL"), min_files=2, max_files=2,
            options=({"name": "dpi", "type": "number", "label": "Precisione (DPI)", "default": 72, "min": 36, "max": 200,
                      "integer": True},)),
)


def available_tools() -> dict[str, PdfTool]:
    """Solo gli strumenti i cui programmi sono installati (fuori dal container alcuni possono mancare)."""
    return {t.name: t for t in TOOLS if all(shutil.which(n) for n in t.needs)
            and all(importlib.util.find_spec(m) for m in t.modules)}
