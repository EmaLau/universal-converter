"""Strumenti PDF presi da Plico: oscuramento, firma, confronto, informazioni e miniature.

Gira sempre in un processo separato, con il limite di memoria di runner.py: un PDF che esaurisce la memoria ferma
solo il suo lavoro.

    python3 pdfops.py < richiesta.json

La richiesta arriva dallo standard input e non dagli argomenti ne' da un file: i termini da oscurare non devono
comparire nell'elenco dei processi ne' restare sul disco. Forma della richiesta:

    {"op": "redact", "inputs": ["in.pdf"], "out": "out.pdf", "result": "result.json", "opts": {...}}

``result`` riceve i dati dell'operazione, oppure {"error": "..."} se la colpa e' del file o delle opzioni.
Le zone sono [x0, y0, x1, y1] in frazioni della pagina come si vede (0-1, origine in alto a sinistra); le pagine
partono da 1.
"""
from __future__ import annotations

import base64
import difflib
import io
import json
import math
import re
import sys
from pathlib import Path

import pymupdf as fitz

MAX_PAGE_PX = 50_000_000
MAX_THUMBS = 1000
DEJAVU = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


class OpError(Exception):
    """Errore da mostrare all'utente."""


# ------------------------------------------------------------------------------------------------- utilita'
def open_pdf(path: str | Path) -> fitz.Document:
    try:
        doc = fitz.open(path, filetype="pdf")
    except Exception as e:
        if is_memory_error(e):
            raise
        raise OpError("PDF danneggiato o non leggibile") from None
    if doc.needs_pass:
        doc.close()
        raise OpError("il PDF e' protetto da password: togli prima la password")
    if not doc.page_count:
        doc.close()
        raise OpError("nessuna pagina nel PDF")
    return doc


def is_memory_error(e: BaseException) -> bool:
    return isinstance(e, MemoryError) or bool(re.search(r"(malloc|calloc|realloc|alloc\w*) .*failed", str(e)))


def safe_dpi(page: fitz.Page, dpi: float) -> float:
    """Dpi per la pagina, abbassati se l'immagine supererebbe MAX_PAGE_PX pixel."""
    px = (page.rect.width * dpi / 72) * (page.rect.height * dpi / 72)
    return dpi if px <= MAX_PAGE_PX else max(1, math.floor(dpi * math.sqrt(MAX_PAGE_PX / px)))


def frac_rect(page: fitz.Page, box) -> fitz.Rect:
    """Zona in frazioni della pagina come si vede -> rettangolo nelle coordinate della pagina non ruotata."""
    x0, y0, x1, y1 = box
    w, h = page.rect.width, page.rect.height
    r = fitz.Rect(min(x0, x1) * w, min(y0, y1) * h, max(x0, x1) * w, max(y0, y1) * h)
    return r * page.derotation_matrix


def check_areas(doc: fitz.Document, areas: list[dict]) -> None:
    for a in areas:
        if a["page"] > doc.page_count:
            raise OpError(f"il PDF ha {doc.page_count} pagine: non c'è la pagina {a['page']}")


def text_font() -> fitz.Font:
    """DejaVu Sans (lettere accentate, greco, cirillico) se c'e', altrimenti Helvetica."""
    return fitz.Font(fontfile=str(DEJAVU)) if DEJAVU.exists() else fitz.Font("helv")


# -------------------------------------------------------------------------------- informazioni e miniature
def info(inputs: list[str], out: str, opts: dict) -> dict:
    try:
        doc = fitz.open(inputs[0], filetype="pdf")
    except Exception as e:
        if is_memory_error(e):
            raise
        raise OpError("PDF danneggiato o non leggibile") from None
    with doc:
        locked = bool(doc.needs_pass)
        meta = {} if locked else {k: v for k, v in (doc.metadata or {}).items() if v and k in
                                  ("title", "author", "subject", "keywords", "creator", "producer")}
        return {"pages": None if locked else doc.page_count, "encrypted": locked,
                "size": Path(inputs[0]).stat().st_size, "metadata": meta,
                "form_fields": 0 if locked else sum(1 for p in doc for _ in p.widgets())}


def thumbs(inputs: list[str], out: str, opts: dict) -> dict:
    """Miniature JPEG di ``count`` pagine a partire da ``first``."""
    first, count = opts.get("first", 1), opts.get("count", MAX_THUMBS)
    with open_pdf(inputs[0]) as doc:
        if first > doc.page_count:
            raise OpError(f"il PDF ha {doc.page_count} pagine: non c'è la pagina {first}")
        rows = []
        for i in range(first - 1, min(doc.page_count, first - 1 + count)):
            page = doc[i]
            zoom = max(0.05, min(4.0, opts.get("width", 160) / max(page.rect.width, 1)))
            zoom = min(zoom, safe_dpi(page, zoom * 72) / 72)
            jpg = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False).tobytes("jpeg", jpg_quality=75)
            rows.append({"page": i + 1, "w": page.rect.width, "h": page.rect.height, "rotation": page.rotation,
                         "img": "data:image/jpeg;base64," + base64.b64encode(jpg).decode()})
        return {"total": doc.page_count, "pages": rows}


# -------------------------------------------------------------------------------------------------- firma
def sign(inputs: list[str], out: str, opts: dict) -> dict:
    """Mette l'immagine della firma nella zona scelta (pagina 0 = ultima)."""
    from PIL import Image
    try:
        with Image.open(opts["image"]) as im:
            buf = io.BytesIO()
            im.convert("RGBA").save(buf, "PNG")
    except MemoryError:
        raise
    except Exception:
        raise OpError("immagine della firma non leggibile") from None
    with open_pdf(inputs[0]) as doc:
        area = opts["area"]
        check_areas(doc, [area])
        page = doc[(area["page"] or doc.page_count) - 1]
        page.insert_image(frac_rect(page, area["box"]), stream=buf.getvalue(), keep_proportion=True,
                          rotate=-page.rotation % 360)
        doc.save(out, garbage=3, deflate=True)
        return {"page": page.number + 1}


# -------------------------------------------------------------------------------------------- oscuramento
REDACT_PRESETS = {
    "email": r"[\w.+-]+@[\w-]+\.[\w.-]+",
    "phone": r"(?:\+\d{1,3})?\d{6,13}",
    "iban": r"[A-Z]{2}\d{2}[A-Z0-9]{11,30}",
    "cf": r"[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]",  # codice fiscale
    "card": r"\d{13,19}",
}
REDACT_FLUSH = 15  # pagine oscurate tra un salvataggio e l'altro


def redact(inputs: list[str], out: str, opts: dict) -> dict:
    """Oscuramento vero: cio' che sta sotto i riquadri viene tolto dal file, non solo coperto."""
    words = [t.strip() for t in re.split(r"[\n;]+", opts.get("terms", "")) if t.strip()]
    patterns = [rx for name, rx in REDACT_PRESETS.items() if opts.get(name)]
    if opts.get("regex"):
        patterns.append(opts["regex"])
    rx = [re.compile(p) for p in patterns]
    areas = opts.get("areas") or []
    count = touched = 0
    doc, part = open_pdf(inputs[0]), None
    try:
        check_areas(doc, areas)
        for n in range(doc.page_count):
            page = doc[n]
            hits = [r for w in words for r in page.search_for(w)]
            if rx:
                for wd in page.get_text("words"):
                    token = re.sub(r"[^\w@.+-]", "", wd[4])
                    if any(r.fullmatch(token) or r.fullmatch(wd[4]) for r in rx):
                        hits.append(fitz.Rect(wd[:4]))
            hits += [frac_rect(page, a["box"]) for a in areas if (a["page"] or doc.page_count) == n + 1]
            if not hits:
                continue
            for r in hits:
                page.add_redact_annot(r, fill=(0, 0, 0))
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_PIXELS)
            count += len(hits)
            touched += 1
            # le immagini ritoccate restano in memoria non compresse (una pagina scansionata: 25 MB e piu'):
            # ogni tanto si salva e si riapre dal disco
            if touched % REDACT_FLUSH == 0:
                page, old, part = None, part, Path(f"{out}.{touched}.pdf")
                doc.save(part, garbage=1, deflate=True)
                doc.close()
                doc = open_pdf(part)
                if old:
                    old.unlink()
        if opts.get("clean_metadata", True):
            doc.set_metadata({})
            doc.del_xml_metadata()
        doc.save(out, garbage=4, deflate=True, clean=True)
    finally:
        doc.close()
        if part:
            part.unlink(missing_ok=True)
    return {"redactions": count}


# ---------------------------------------------------------------------------------------------- confronto
TEXTS = {
    "it": {"title": "Confronto tra due PDF", "file": "{k}: {name} ({n} pagine)", "same": "Nessuna differenza trovata.",
           "pages": "Pagine con differenze: {list}", "sheet": "{k} · pagina {n}",
           "row": "Pagina {n}: {a} parole tolte, {b} aggiunte, {c} zone diverse"},
    "en": {"title": "Comparison of two PDFs", "file": "{k}: {name} ({n} pages)", "same": "No differences found.",
           "pages": "Pages with differences: {list}", "sheet": "{k} · page {n}",
           "row": "Page {n}: {a} words removed, {b} added, {c} different areas"},
}


def page_diff(da: fitz.Document, db: fitz.Document, i: int, dpi: int):
    """Parole tolte, parole aggiunte, zone diverse e se la pagina manca in uno dei due.
    Le immagini delle pagine non escono di qui: tenerle tutte riempie la memoria con i documenti lunghi."""
    from PIL import Image, ImageChops
    wa, wb = ([w[4] for w in d[i].get_text("words")] if i < d.page_count else [] for d in (da, db))
    ops = difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes()
    removed = [w for op, i1, i2, _, _ in ops if op in ("delete", "replace") for w in wa[i1:i2]]
    added = [w for op, _, _, j1, j2 in ops if op in ("insert", "replace") for w in wb[j1:j2]]
    if i >= da.page_count or i >= db.page_count:
        return removed, added, [], True
    imgs = []
    for d in (da, db):
        pix = d[i].get_pixmap(dpi=int(safe_dpi(d[i], dpi)), alpha=False)
        imgs.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
    diff = ImageChops.difference(imgs[0], imgs[1].resize(imgs[0].size)).convert("L").point(lambda v: 255 if v > 40 else 0)
    step, w, h = 24, *diff.size
    boxes = [(x / w, y / h, (x + step) / w, (y + step) / h) for y in range(0, h, step) for x in range(0, w, step)
             if diff.crop((x, y, x + step, y + step)).getbbox()]
    return removed, added, boxes, False


def compare(inputs: list[str], out: str, opts: dict) -> dict:
    """Rapporto: riepilogo, parole tolte e aggiunte, pagine diverse affiancate con le zone cambiate in rosso."""
    t, font = TEXTS["en" if opts.get("lang") == "en" else "it"], text_font()
    names = opts.get("names") or ["A.pdf", "B.pdf"]
    W, H = fitz.paper_size("a4")
    with open_pdf(inputs[0]) as da, open_pdf(inputs[1]) as db, fitz.open() as rep:
        changed = []
        for i in range(max(da.page_count, db.page_count)):
            removed, added, boxes, missing = page_diff(da, db, i, opts.get("dpi", 72))
            if removed or added or boxes or missing:
                changed.append((i, removed, added, boxes))
        cover, y = rep.new_page(width=W, height=H), 60
        lines = [(t["title"], 20), *((t["file"].format(k=k, name=n, n=d.page_count), 11)
                                     for k, n, d in zip("AB", names, (da, db))), ("", 8),
                 (t["pages"].format(list=", ".join(str(c[0] + 1) for c in changed)) if changed else t["same"], 12)]
        for i, removed, added, boxes in changed[:40]:
            lines.append((t["row"].format(n=i + 1, a=len(removed), b=len(added), c=len(boxes)), 10))
            lines += [("  − " + " ".join(removed)[:180], 8)] if removed else []
            lines += [("  + " + " ".join(added)[:180], 8)] if added else []
        for text, size in lines:
            if y > H - 50:
                break
            if text:
                tw = fitz.TextWriter(cover.rect)
                tw.append((50, y), text, font=font, fontsize=size)
                tw.write_text(cover, color=(0.85, 0.1, 0.1) if text.startswith("  −") else
                              (0.1, 0.55, 0.2) if text.startswith("  +") else (0.1, 0.1, 0.1))
            y += size * 1.6
        for i, _, _, boxes in changed:
            sheet, half = rep.new_page(width=H, height=W), H / 2
            for slot, (d, k) in enumerate(((da, "A"), (db, "B"))):
                x0 = slot * half
                tw = fitz.TextWriter(sheet.rect)
                tw.append((x0 + 20, 24), t["sheet"].format(k=k, n=i + 1), font=font, fontsize=10)
                tw.write_text(sheet)
                if i >= d.page_count:
                    continue
                area = fitz.Rect(x0 + 16, 34, x0 + half - 16, W - 16)
                sheet.show_pdf_page(area, d, i, keep_proportion=True)
                pr = d[i].rect
                s = min(area.width / pr.width, area.height / pr.height)
                w, h = pr.width * s, pr.height * s
                ox, oy = area.x0 + (area.width - w) / 2, area.y0 + (area.height - h) / 2
                for b in boxes:
                    sheet.draw_rect(fitz.Rect(ox + b[0] * w, oy + b[1] * h, ox + b[2] * w, oy + b[3] * h),
                                    color=None, fill=(1, 0, 0), fill_opacity=0.25, overlay=True)
        rep.save(out, garbage=3, deflate=True)
    return {"pages_changed": len(changed)}


OPS = {"info": info, "thumbs": thumbs, "sign": sign, "redact": redact, "compare": compare}


def main() -> int:
    try:  # se la memoria del contenitore finisce, il kernel deve scegliere questo processo e non il server
        Path("/proc/self/oom_score_adj").write_text("1000")
    except OSError:
        pass
    req = json.load(sys.stdin)
    try:
        res = OPS[req["op"]](req["inputs"], req.get("out", ""), req.get("opts") or {})
    except OpError as e:
        res = {"error": str(e)}
    except Exception as e:
        if not is_memory_error(e):
            # senza il testo dell'eccezione, che potrebbe contenere pezzi del documento
            print(f"{type(e).__name__} in {req['op']}")
            return 1
        print("MemoryError")
        return 1
    Path(req["result"]).write_text(json.dumps(res), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
