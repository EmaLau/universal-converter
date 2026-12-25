"""Strumenti PDF: pagine, compressione, OCR, scansioni, password, moduli, annotazioni, oscuramento, confronto...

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
    """PDF e immagini in uno solo. Con i segnalibri: uno per file, con sotto quelli che il file aveva gia'."""
    out, name = wd / "out.pdf", f"{stem_of(job.filename)}-unito.pdf"
    images = any(p.suffix != ".pdf" for p in inputs)
    files = []
    if images or opts["bookmarks"]:
        _, res = await pdfop("prepare_merge", inputs, wd)
        files = res["files"]
        inputs = [Path(f["path"]) for f in files]
    await run(["qpdf", "--empty", "--pages", *map(str, inputs), "--", str(out)], timeout=1800)
    if not opts["bookmarks"]:
        return out, name
    toc, first = [], 1
    for f, title in zip(files, job.names):
        toc.append([1, stem_of(title), first])
        toc += [[lv + 1, text, first + page - 1 if page > 0 else first] for lv, text, page in f["toc"]]
        first += f["pages"]
    done = wd / "segnalibri"
    done.mkdir()
    out, _ = await pdfop("bookmarks", [out], done, {"toc": toc})
    return out, name


async def split(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Senza intervalli: un PDF per pagina. Con intervalli: un PDF per intervallo. Risultato in uno zip."""
    src, stem = inputs[0], stem_of(job.filename)
    parts = wd / "parts"
    parts.mkdir()
    total = await pdf_page_count(src)
    if not opts["pages"]:
        if total <= opts["every"]:
            raise ConvError("il PDF ha una sola pagina: non c'e' niente da dividere" if total == 1 else
                            f"il PDF ha solo {total} pagine: non c'e' niente da dividere")
        await run(["qpdf", f"--split-pages={opts['every']}", str(src), str(parts / f"{stem}-pagina.pdf")], timeout=1800)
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


COMPRESS_LEVELS = {"low": ("/ebook", 220), "medium": ("/ebook", 150), "high": ("/screen", 72)}
# Scansioni in bianco e nero (1 bit, di solito CCITT G4 a 300 dpi): i preset di Ghostscript le lasciano a 300 dpi
# o piu', e il file non cala mai. Ghostscript abbassa la risoluzione solo se il rapporto supera 1,5
# (300 -> 200 non basta), quindi i valori sono 150 e 100: il testo resta leggibile, il file pesa meta' o meno.
COMPRESS_MONO_DPI = {"low": 300, "medium": 150, "high": 100}


async def compress(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Ghostscript ricomprime le immagini; se il risultato non e' piu' piccolo si tiene l'originale."""
    src, out = inputs[0], wd / "out.pdf"
    preset, dpi = COMPRESS_LEVELS[opts["level"]]
    gray = ["-sColorConversionStrategy=Gray", "-dProcessColorModel=/DeviceGray"] if opts["gray"] else []
    await run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.6",
               f"-dPDFSETTINGS={preset}", "-dDetectDuplicateImages=true", "-dCompressFonts=true", *gray,
               "-dDownsampleColorImages=true", f"-dColorImageResolution={dpi}", "-dDownsampleGrayImages=true",
               f"-dGrayImageResolution={dpi}", "-dDownsampleMonoImages=true",
               f"-dMonoImageResolution={COMPRESS_MONO_DPI[opts['level']]}", f"-sOutputFile={out}", str(src)],
              timeout=3600)
    before, after = src.stat().st_size, out.stat().st_size if out.exists() else 0
    if not after or (after >= before and not opts["gray"]):
        shutil.copy(src, out)
        job.note = "il PDF era gia' compresso: hai ricevuto l'originale"
    else:
        job.note = f"dimensione ridotta del {round(100 * (1 - after / before))}%" if after < before else "convertito in scala di grigi"
    return out, f"{stem_of(job.filename)}-compresso.pdf"


async def ocr(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Aggiunge il testo riconosciuto sotto le immagini delle pagine: il PDF diventa ricercabile e copiabile."""
    src, out = inputs[0], wd / "out.pdf"
    mode = "--force-ocr" if opts["force"] else "--skip-text"  # di base non tocca le pagine che hanno gia' testo
    deskew = ["--deskew"] if opts["deskew"] else []
    await run(["ocrmypdf", "-q", "-l", opts["lang"], mode, "--rotate-pages", *deskew, "--jobs", "2",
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


async def organize(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """Pagine nell'ordine scelto, anche ripetute o girate; quelle non nominate si perdono."""
    src, out = inputs[0], wd / "out.pdf"
    pages = parse_order(opts["order"], await pdf_page_count(src))
    turns = [f"--rotate=+{a}:" + ",".join(str(i) for i, (_, r) in enumerate(pages, 1) if r == a)
             for a in (90, 180, 270) if any(r == a for _, r in pages)]
    await run(["qpdf", str(src), "--pages", str(src), ",".join(str(p) for p, _ in pages), "--", *turns, str(out)], timeout=900)
    return out, f"{stem_of(job.filename)}-riordinato.pdf"


def simple(op: str, suffix: str, note: Callable[[dict], str] | None = None, ext: str = "pdf") -> ToolFn:
    """Strumento che e' una sola operazione di pdfops.py; ``name`` e i file in piu' arrivano all'operazione."""
    async def tool(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
        stem = stem_of(job.filename)
        out, res = await pdfop(op, inputs, wd, {**opts, **job.extras, "name": stem})
        if note:
            job.note = note(res)
        return out, f"{stem}-{suffix}.{ext}"
    return tool


async def stamp(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    if not (opts["numbers"] or opts["watermark"] or opts["header"] or opts["footer"] or job.extras.get("logo")):
        raise ConvError("scegli che cosa aggiungere: numeri di pagina, filigrana, intestazione o piè di pagina")
    return await simple("stamp", "numerato" if opts["numbers"] else "filigrana")(job, inputs, opts, wd)


async def xournal(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    out, res = await pdfop("xournal", inputs, wd, {**opts, "name": stem_of(job.filename)})
    if res["reduced"]:
        n = res["reduced"]
        job.note = "1 pagina molto grande: risoluzione ridotta" if n == 1 else f"{n} pagine molto grandi: risoluzione ridotta"
    return out, f"{stem_of(job.filename)}{'.xopp' if opts['mode'] == 'images' else '-xournal.zip'}"


async def pdfa(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    """PDF/A-2 per l'archiviazione; senza OCR si converte e basta."""
    out = wd / "out.pdf"
    ocr_off = [] if opts["ocr"] else ["--tesseract-timeout", "0"]
    await run(["ocrmypdf", "-q", "--skip-text", "-l", opts["lang"], *ocr_off, "--jobs", "2", "--output-type", "pdfa-2",
               str(inputs[0]), str(out)], timeout=4 * 3600)
    return out, f"{stem_of(job.filename)}-pdfa.pdf"


async def repair(job: Job, inputs: list[Path], opts: dict, wd: Path) -> tuple[Path, str]:
    out, res = await pdfop("repair", inputs, wd)
    if not res["method"]:
        out = wd / "gs.pdf"
        try:
            await run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-dSAFER", "-sDEVICE=pdfwrite", f"-sOutputFile={out}", str(inputs[0])],
                      timeout=1800)
            _, res = await pdfop("has_content", [out], wd)
        except ConvError:
            res = {"content": False}
        if not res["content"]:
            raise ConvError("non sono riuscito a riparare il PDF: e' troppo danneggiato")
    return out, f"{stem_of(job.filename)}-riparato.pdf"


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


MAX_ORDER = 10_000
_ORDER = re.compile(r"^(\d+)(?:-(\d+))?(?:r(90|180|270))?$")


def parse_order(text: str, total: int | None = None) -> list[tuple[int, int]]:
    """"3, 1-2, 9-5, 4r90" -> [(pagina, rotazione), ...] nell'ordine scritto; 9-5 va all'indietro."""
    out: list[tuple[int, int]] = []
    for part in re.split(r"[,;\s]+", re.sub(r"\s*-\s*", "-", text.strip().lower())):
        if not part:
            continue
        m = _ORDER.match(part)
        a, b = (int(m[1]), int(m[2] or m[1])) if m else (0, 0)
        if not a or not b:
            raise OptionError(f"ordine delle pagine non valido: '{part}' (esempio: 3, 1-2, 4r90)")
        if total is not None and max(a, b) > total:
            raise OptionError(f"il PDF ha {total} pagine: '{part}' va oltre")
        if len(out) + abs(b - a) >= MAX_ORDER:
            raise OptionError(f"troppe pagine: al massimo {MAX_ORDER}")
        step = 1 if b >= a else -1
        out += [(p, int(m[3] or 0)) for p in range(a, b + step, step)]
    if not out:
        raise OptionError("indica almeno una pagina (esempio: 1-3, 5)")
    return out


MARKS = {"highlight": "box", "rect": "box", "text": "box", "note": "points", "arrow": "points", "ink": "points"}


def parse_marks(text: str) -> list[dict]:
    """JSON [{"page": 1, "type": "highlight", "box": [...], "color": "#ffd400", "text": ""}, ...]; frecce, note e disegni
    hanno "points" [[x, y], ...] al posto di "box". Coordinate in frazioni della pagina."""
    def number(v) -> float:
        if type(v) not in (int, float) or not 0 <= v <= 1:  # anche NaN
            raise ValueError
        return float(v)
    try:
        out = []
        for m in json.loads(text):
            kind, page, color, words = m["type"], m["page"], m.get("color", "#ffd400"), m.get("text", "")
            row = {"type": kind, "page": page, "color": color, "text": words}
            if type(page) is not int or page < 0 or not re.fullmatch(r"#[0-9a-fA-F]{6}", color) or len(words) > 5000:
                raise ValueError
            if MARKS[kind] == "box":
                row["box"] = [number(v) for v in m["box"]]
                if len(row["box"]) != 4 or row["box"][0] == row["box"][2] or row["box"][1] == row["box"][3]:
                    raise ValueError
            else:
                row["points"] = [[number(x), number(y)] for x, y in m["points"]]
                if not (1 if kind == "note" else 2) <= len(row["points"]) <= 5000:
                    raise ValueError
            out.append(row)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        raise OptionError("annotazioni non valide: vedi la documentazione dell'API") from None
    if len(out) > MAX_AREAS:
        raise OptionError(f"troppe annotazioni: {len(out)} (al massimo {MAX_AREAS})")
    return out


def parse_values(text: str) -> dict:
    """JSON {"nome del campo": "testo" oppure true/false}."""
    try:
        rows = json.loads(text)
        if not isinstance(rows, dict) or not all(isinstance(v, (str, bool, int, float)) for v in rows.values()):
            raise ValueError
    except (ValueError, RecursionError):
        raise OptionError('valori dei campi non validi: serve {"nome": "valore"}') from None
    return rows


STRUCTURED = {"areas": lambda o, raw: parse_areas(raw, o.get("max", MAX_AREAS)), "marks": lambda o, raw: parse_marks(raw),
              "fields": lambda o, raw: parse_values(raw)}
IMAGE_EXT = ("jpg", "jpeg", "png", "webp", "gif", "bmp", "tif", "tiff", "heic", "heif")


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
    accept: tuple[str, ...] = ("pdf",)  # estensioni dei file che riceve
    out: str = "pdf"                # tipo di risultato previsto
    group: str = "Pagine"           # gruppo nella pagina web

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
                if raw not in [c[0] for c in o["choices"]] and not (o.get("pattern") and re.fullmatch(o["pattern"], raw)):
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
            elif o["type"] == "password":  # gli spazi contano
                raw = form.get(o["name"]) or ""
                if len(raw.encode()) > 127:  # limite dei PDF con AES-256
                    raise OptionError(f"testo troppo lungo per '{o['label']}'")
                if o.get("required") and not raw:
                    raise OptionError(f"manca '{o['label']}'")
                opts[o["name"]] = raw
            elif o["type"] == "color":
                raw = raw or o["default"]
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", raw):
                    raise OptionError(f"valore non valido per '{o['label']}': {raw}")
                opts[o["name"]] = raw
            elif o["type"] == "order":
                parse_order(raw)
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
            elif o["type"] in ("chain", "steps"):  # le controlla chains.py, che conosce le catene salvate
                opts[o["name"]] = raw
            elif o["type"] in STRUCTURED:
                if o.get("required") and raw in ("", "[]", "{}"):
                    raise OptionError(f"manca '{o['label']}'")
                opts[o["name"]] = STRUCTURED[o["type"]](o, raw) if raw else []
        if opts.get("angle"):
            opts["angle"] = int(opts["angle"])
        if self.check:
            self.check(opts)
        return opts

    def public(self) -> dict:
        return {"name": self.name, "title": self.title, "description": self.description, "action": self.action,
                "min_files": self.min_files, "max_files": self.max_files, "options": list(self.options),
                "sensitive": self.sensitive, "accept": list(self.accept), "group": self.group}


def _metadata_check(opts: dict) -> None:
    if not any(opts.values()):
        raise OptionError("scrivi almeno un dato da cambiare o scegli di toglierli")


PAPER_OPT = {"name": "paper", "type": "select", "label": "Formato della carta", "default": "a4",
             "choices": [["a4", "A4"], ["a3", "A3"], ["a5", "A5"], ["letter", "Letter"], ["legal", "Legal"]]}
PAGES_OPT = {"name": "pages", "type": "pages", "label": "Pagine", "placeholder": "1-3, 5, 8-"}
TOOLS = (
    PdfTool("merge", "Unisci PDF", "Più PDF in uno solo, nell'ordine scelto", "Unisci", merge,
            min_files=2, max_files=MAX_FILES, accept=("pdf", *IMAGE_EXT),
            options=({"name": "bookmarks", "type": "bool", "label": "Un segnalibro per ogni file", "default": True},)),
    PdfTool("split", "Dividi PDF", "Un PDF per pagina o per intervallo", "Dividi", split, out="zip",
            options=({**PAGES_OPT, "label": "Intervalli (vuoto = tutto il documento)"},
                     {"name": "every", "type": "number", "label": "Senza intervalli: pagine per file", "default": 1, "min": 1,
                      "max": 10000, "integer": True})),
    PdfTool("extract", "Estrai pagine", "Un nuovo PDF con le pagine scelte", "Estrai", extract,
            options=({**PAGES_OPT, "required": True},)),
    PdfTool("remove", "Togli pagine", "Elimina le pagine che non servono", "Togli le pagine", remove,
            options=({**PAGES_OPT, "required": True},)),
    PdfTool("rotate", "Ruota PDF", "Raddrizza tutte le pagine o solo alcune", "Ruota", rotate,
            options=({"name": "angle", "type": "select", "label": "Rotazione", "default": "90",
                      "choices": [["90", "90° in senso orario"], ["180", "180°"], ["270", "90° in senso antiorario"]]},
                     {**PAGES_OPT, "label": "Pagine (vuoto = tutte)"})),
    PdfTool("organize", "Riordina pagine", "Cambia l'ordine, gira, ripeti o togli le pagine", "Salva il nuovo ordine", organize,
            options=({"name": "order", "type": "order", "label": "Ordine delle pagine", "required": True,
                      "placeholder": "3, 1-2, 4r90"},)),
    PdfTool("compress", "Comprimi PDF", "Riduci il peso ricomprimendo le immagini", "Comprimi", compress,
            needs=("gs",), group="Converti",
            options=({"name": "level", "type": "select", "label": "Compressione", "default": "medium",
                      "choices": [["low", "Bassa (qualità di stampa)"], ["medium", "Media (consigliata)"],
                                  ["high", "Alta (file più piccolo)"]]},
                     {"name": "gray", "type": "bool", "label": "In scala di grigi"})),
    PdfTool("ocr", "OCR PDF", "Rendi ricercabile il testo delle scansioni", "Riconosci il testo", ocr,
            needs=("ocrmypdf",), group="Converti",
            options=({"name": "lang", "type": "lang", "label": "Lingue", "default": "ita+eng",
                      "placeholder": "ita+eng"},
                     {"name": "force", "type": "bool", "label": "Rifai l'OCR anche sulle pagine che hanno già testo"},
                     {"name": "deskew", "type": "bool", "label": "Raddrizza le pagine storte"})),
    PdfTool("redact", "Oscura PDF", "Togli davvero parole, dati personali e zone, non solo coperti", "Oscura", redact,
            needs=(), group="Sicurezza", modules=("pymupdf",), sensitive=True, check=_redact_check,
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
            needs=(), group="Modifica", modules=("pymupdf", "PIL"), sensitive=True,
            options=({"name": "image", "type": "file", "label": "Immagine della firma (PNG o JPG)", "required": True, "draw": True,
                      "accept": "image/png,image/jpeg,image/webp"},
                     {"name": "area", "type": "areas", "label": "Posizione (vuoto = in basso a destra, ultima pagina)",
                      "max": 1})),
    PdfTool("compare", "Confronta PDF", "Le differenze tra due versioni: parole e zone cambiate", "Confronta", compare,
            needs=(), group="Sicurezza", modules=("pymupdf", "PIL"), min_files=2, max_files=2,
            options=({"name": "dpi", "type": "number", "label": "Precisione (DPI)", "default": 72, "min": 36, "max": 200,
                      "integer": True},)),
    PdfTool("protect", "Proteggi PDF", "Una password per aprirlo e limiti a stampa, copia e modifiche", "Proteggi",
            simple("protect", "protetto"), needs=(), modules=("pikepdf",), sensitive=True, group="Sicurezza",
            options=({"name": "password", "type": "password", "label": "Password per aprirlo", "required": True, "confirm": True},
                     {"name": "allow_print", "type": "bool", "label": "Permetti di stampare", "default": True},
                     {"name": "allow_copy", "type": "bool", "label": "Permetti di copiare il testo", "default": True},
                     {"name": "allow_edit", "type": "bool", "label": "Permetti di modificare"},
                     {"name": "owner", "type": "password", "label": "Password di proprietario (vuoto = casuale)"})),
    PdfTool("unlock", "Sblocca PDF", "Togli la password a un PDF che sai aprire", "Sblocca",
            simple("unlock", "sbloccato"), needs=(), modules=("pikepdf",), sensitive=True, group="Sicurezza",
            options=({"name": "password", "type": "password", "label": "Password", },)),
    PdfTool("metadata", "Metadati PDF", "Cambia titolo e autore o togli i dati nascosti", "Salva",
            simple("metadata", "metadati"), needs=(), modules=("pymupdf",), group="Sicurezza", check=_metadata_check,
            options=({"name": "clean", "type": "bool", "label": "Togli metadati, allegati, script e testo nascosto"},
                     *({"name": n, "type": "text", "label": f"{label} (vuoto = com'è)", "max_length": 1000} for n, label in
                       (("title", "Titolo"), ("author", "Autore"), ("subject", "Argomento"), ("keywords", "Parole chiave"))))),
    PdfTool("stamp", "Numeri e filigrana", "Numeri di pagina, filigrana, intestazione e piè di pagina", "Aggiungi", stamp,
            needs=(), modules=("pymupdf", "PIL"), group="Modifica",
            options=({"name": "numbers", "type": "bool", "label": "Numeri di pagina"},
                     {"name": "num_position", "type": "select", "label": "Posizione dei numeri", "default": "bottom-center",
                      "when": ["numbers"], "choices": [["bottom-center", "In basso al centro"], ["bottom-right", "In basso a destra"],
                      ["bottom-left", "In basso a sinistra"], ["top-center", "In alto al centro"], ["top-right", "In alto a destra"],
                      ["top-left", "In alto a sinistra"]]},
                     {"name": "num_format", "type": "select", "label": "Formato dei numeri", "default": "{n}", "when": ["numbers"],
                      "pattern": r".{0,60}\{n\}.{0,60}",  # dall'API anche un testo libero, es. "Pag. {n} di {tot}"
                      "choices": [["{n}", "1"], ["{n} / {tot}", "1 / 10"], ["- {n} -", "- 1 -"]]},
                     {"name": "num_start", "type": "number", "label": "Primo numero", "default": 1, "min": 0, "max": 100000,
                      "integer": True, "when": ["numbers"]},
                     {"name": "num_size", "type": "number", "label": "Grandezza dei numeri", "default": 11, "min": 4, "max": 72,
                      "when": ["numbers"]},
                     {"name": "num_skip_first", "type": "bool", "label": "Non numerare la copertina", "when": ["numbers"]},
                     {"name": "watermark", "type": "text", "label": "Filigrana", "max_length": 200, "placeholder": "BOZZA"},
                     {"name": "logo", "type": "file", "label": "Immagine in filigrana (PNG o JPG)",
                      "accept": "image/png,image/jpeg,image/webp"},
                     {"name": "wm_opacity", "type": "number", "label": "Opacità della filigrana (%)", "default": 20, "min": 2,
                      "max": 100, "when": ["watermark", "logo"]},
                     {"name": "wm_size", "type": "number", "label": "Grandezza della filigrana", "default": 60, "min": 6, "max": 400,
                      "when": ["watermark"]},
                     {"name": "wm_angle", "type": "number", "label": "Inclinazione (gradi)", "default": 45, "min": -180, "max": 180,
                      "integer": True, "when": ["watermark"]},
                     {"name": "wm_color", "type": "color", "label": "Colore della filigrana", "default": "#c0392b",
                      "when": ["watermark"]},
                     {"name": "logo_scale", "type": "number", "label": "Larghezza dell'immagine (% della pagina)", "default": 40,
                      "min": 5, "max": 100, "when": ["logo"]},
                     {"name": "header", "type": "text", "label": "Intestazione", "max_length": 300, "placeholder": "{file} – {date}"},
                     {"name": "footer", "type": "text", "label": "Piè di pagina", "max_length": 300})),
    PdfTool("annotate", "Annota PDF", "Evidenziatore, note, testo, riquadri, frecce e disegno a mano", "Salva le annotazioni",
            simple("annotate", "annotato"), needs=(), modules=("pymupdf",), group="Modifica",
            options=({"name": "marks", "type": "marks", "label": "Annotazioni", "required": True},
                     {"name": "flatten", "type": "bool", "label": "Parte della pagina: non si possono più modificare"})),
    PdfTool("fill", "Compila moduli", "Riempi i campi di un modulo PDF", "Compila",
            simple("fill", "compilato", lambda r: "1 campo compilato" if r["filled"] == 1 else f"{r['filled']} campi compilati"),
            needs=(), modules=("pymupdf",), sensitive=True, group="Modifica",
            options=({"name": "values", "type": "fields", "label": "Campi del modulo", "required": True},
                     {"name": "flatten", "type": "bool", "label": "Blocca i campi: non si possono più modificare"})),
    PdfTool("resize", "Formato e margini", "Tutte le pagine in A4, oppure via i margini", "Applica",
            simple("resize", "pagine"), needs=(), modules=("pymupdf", "PIL"),
            options=({"name": "mode", "type": "select", "label": "Che cosa fare", "default": "resize",
                      "choices": [["resize", "Porta tutte le pagine allo stesso formato"], ["trim", "Togli i margini bianchi"],
                                  ["crop", "Taglia margini precisi"]]},
                     {**PAPER_OPT, "when": ["mode=resize"]},
                     {"name": "orientation", "type": "select", "label": "Orientamento", "default": "auto", "when": ["mode=resize"],
                      "choices": [["auto", "Come la pagina"], ["portrait", "Verticale"], ["landscape", "Orizzontale"]]},
                     {"name": "margin", "type": "number", "label": "Margine da lasciare (mm)", "default": 0, "min": 0, "max": 50,
                      "when": ["mode=resize", "mode=trim"]},
                     *({"name": n, "type": "number", "label": f"{label} (mm)", "default": 0, "min": 0, "max": 500,
                        "when": ["mode=crop"]} for n, label in
                       (("top", "Sopra"), ("right", "Destra"), ("bottom", "Sotto"), ("left", "Sinistra"))))),
    PdfTool("nup", "Più pagine per foglio", "2, 4 o più pagine per foglio, o un opuscolo da piegare", "Crea",
            simple("nup", "fogli", lambda r: "1 foglio" if r["sheets"] == 1 else f"{r['sheets']} fogli"),
            needs=(), modules=("pymupdf",),
            options=({"name": "layout", "type": "select", "label": "Pagine per foglio", "default": "2",
                      "choices": [*([str(n), str(n)] for n in (2, 4, 6, 8, 9, 16)), ["booklet", "Opuscolo (fronte-retro)"]]},
                     PAPER_OPT,
                     {"name": "gap", "type": "number", "label": "Spazio tra le pagine (mm)", "default": 4, "min": 0, "max": 30})),
    PdfTool("images", "Immagini in PDF", "Più foto o immagini in un solo PDF, una per pagina", "Crea il PDF",
            simple("images", "immagini"), needs=(), modules=("pymupdf", "PIL"), max_files=200, accept=(*IMAGE_EXT, "pdf"), group="Converti",
            options=({"name": "paper", "type": "select", "label": "Pagina", "default": "fit",
                      "choices": [["fit", "Grande come l'immagine"], ["a4", "A4"], ["letter", "Letter"]]},
                     {"name": "margin", "type": "number", "label": "Margine (mm)", "default": 0, "min": 0, "max": 50})),
    PdfTool("scan", "Scanner", "Foto di documenti raddrizzate e unite in un PDF", "Crea il PDF",
            simple("scan", "scansione", lambda r: f"{r['straightened']} di {r['pages']} raddrizzate"),
            needs=(), modules=("pymupdf", "PIL", "cv2"), max_files=200, accept=IMAGE_EXT, group="Converti",
            options=({"name": "mode", "type": "select", "label": "Colori", "default": "color",
                      "choices": [["color", "A colori"], ["gray", "Scala di grigi"], ["bw", "Bianco e nero"]]},
                     {"name": "paper", "type": "select", "label": "Pagina", "default": "a4",
                      "choices": [["a4", "A4"], ["letter", "Letter"], ["fit", "Grande come l'immagine"]]})),
    PdfTool("extract_images", "Estrai le immagini", "Le immagini originali del PDF in uno ZIP", "Estrai",
            simple("extract_images", "immagini", lambda r: "1 immagine" if r["images"] == 1 else f"{r['images']} immagini", "zip"),
            needs=(), modules=("pymupdf",), out="zip", group="Converti"),
    PdfTool("xournal", "PDF in Xournal++", "Un file .xopp da annotare a mano", "Converti", xournal,
            needs=(), modules=("pymupdf",), out="zip", group="Converti",
            options=({"name": "mode", "type": "select", "label": "Sfondo", "default": "pdf",
                      "choices": [["pdf", "Il PDF, in uno ZIP (nitido e leggero)"], ["images", "Immagini, in un solo file"]]},
                     {"name": "dpi", "type": "number", "label": "Precisione (DPI)", "default": 150, "min": 36, "max": 300,
                      "integer": True, "when": ["mode=images"]})),
    PdfTool("pdfa", "PDF/A", "Il formato per conservare i documenti a lungo", "Converti", pdfa,
            needs=("ocrmypdf",), group="Converti",
            options=({"name": "ocr", "type": "bool", "label": "Riconosci anche il testo delle scansioni"},
                     {"name": "lang", "type": "lang", "label": "Lingue", "default": "ita+eng", "placeholder": "ita+eng",
                      "when": ["ocr"]})),
    PdfTool("repair", "Ripara PDF", "Recupera un PDF danneggiato che non si apre", "Ripara", repair,
            needs=("gs",), modules=("pymupdf", "pikepdf"), group="Sicurezza"),
)


def available_tools() -> dict[str, PdfTool]:
    """Solo gli strumenti i cui programmi sono installati (fuori dal container alcuni possono mancare)."""
    return {t.name: t for t in TOOLS if all(shutil.which(n) for n in t.needs)
            and all(importlib.util.find_spec(m) for m in t.modules)}
