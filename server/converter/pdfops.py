"""Strumenti PDF presi da Plico: oscuramento, firma, confronto, password, moduli, annotazioni, pagine, scansioni.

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
import contextlib
import difflib
import gzip
import io
import json
import math
import re
import secrets
import shutil
import sys
import time
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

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
        count = 0 if doc.needs_pass else doc.page_count
    except Exception as e:
        if is_memory_error(e):
            raise
        raise OpError("PDF danneggiato o non leggibile") from None
    if doc.needs_pass:
        doc.close()
        raise OpError("il PDF e' protetto da password: togli prima la password")
    if not count:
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


def frac_point(page: fitz.Page, pt) -> fitz.Point:
    return fitz.Point(pt[0] * page.rect.width, pt[1] * page.rect.height) * page.derotation_matrix


def hex_color(text: str) -> tuple[float, float, float]:
    return tuple(int(text.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))


def zip_files(files: list[Path], out: str | Path) -> None:
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.name)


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


# ------------------------------------------------------------------------------------------- immagini in PDF
def pillow_rgb(path: str | Path):
    """Immagine RGB con Pillow, dritta secondo l'EXIF (anche HEIC, se c'e' pi_heif)."""
    from PIL import Image, ImageOps
    with contextlib.suppress(ImportError):
        import pi_heif
        pi_heif.register_heif_opener()
    try:
        with Image.open(path) as im:
            return ImageOps.exif_transpose(im).convert("RGB")
    except MemoryError:
        raise
    except Exception:
        raise OpError(f"immagine non leggibile: {Path(path).name}") from None


def image_doc(path: str | Path, paper: str = "fit", margin: float = 0) -> fitz.Document:
    """Un'immagine -> PDF di una pagina, grande come l'immagine oppure A4 o Letter."""
    from PIL import Image
    turned = True
    with contextlib.suppress(Exception), Image.open(path) as im:
        turned = im.getexif().get(0x0112, 1) != 1
    try:
        if turned:  # girata dall'EXIF, oppure un formato che Pillow apre solo con un modulo in piu' (HEIC)
            raise ValueError
        with fitz.open(path) as img:
            data = img.convert_to_pdf()
        src = fitz.open("pdf", data)
        if not src.page_count:
            raise ValueError
    except Exception as e:
        if is_memory_error(e):
            raise
        buf = io.BytesIO()
        pillow_rgb(path).save(buf, "JPEG", quality=92)
        with fitz.open("jpg", buf.getvalue()) as img:
            src = fitz.open("pdf", img.convert_to_pdf())
    if paper == "fit" and not margin:
        return src
    r = src[0].rect
    if paper == "fit":
        w, h = r.width + 2 * margin, r.height + 2 * margin
    else:
        w, h = fitz.paper_size(paper)
        if r.width > r.height:
            w, h = h, w
    out = fitz.open()
    out.new_page(width=w, height=h).show_pdf_page(fitz.Rect(margin, margin, w - margin, h - margin), src, 0)
    src.close()
    return out


def is_pdf(path: str) -> bool:
    return Path(path).suffix.lower() == ".pdf"


def images(inputs: list[str], out: str, opts: dict) -> dict:
    """Immagini (e PDF) in un solo PDF, una pagina per immagine."""
    with fitz.open() as doc:
        for p in inputs:
            with open_pdf(p) if is_pdf(p) else image_doc(p, opts["paper"], opts["margin"] * MM) as src:
                doc.insert_pdf(src)
        doc.save(out, garbage=3, deflate=True)
        return {"pages": doc.page_count}


def prepare_merge(inputs: list[str], out: str, opts: dict) -> dict:
    """Per Unisci: le immagini diventano PDF; di ogni file servono pagine e segnalibri, che qpdf non riporta."""
    rows = []
    for n, p in enumerate(inputs, 1):
        if is_pdf(p):
            with open_pdf(p) as d:
                rows.append({"path": p, "pages": d.page_count, "toc": d.get_toc()})
        else:
            dest = f"{out}.{n}.pdf"
            with image_doc(p) as d:
                d.save(dest, garbage=3, deflate=True)
                rows.append({"path": dest, "pages": d.page_count, "toc": []})
    return {"files": rows}


def bookmarks(inputs: list[str], out: str, opts: dict) -> dict:
    """Scrive i segnalibri ``toc`` ([livello, titolo, pagina])."""
    with open_pdf(inputs[0]) as doc:
        toc, last = [], 0
        for level, title, page in opts["toc"]:
            last = min(max(1, level), last + 1)  # un livello non puo' saltarne altri
            toc.append([last, title, page])
        doc.set_toc(toc)
        doc.save(out)
    return {}


# ------------------------------------------------------------------------------------ password e metadati
def _pikepdf(path: str, password: str = ""):
    import pikepdf
    try:
        return pikepdf.open(path, password=password)
    except pikepdf.PasswordError:
        raise OpError("password sbagliata" if password else "il PDF e' protetto da password: togli prima la password") from None
    except MemoryError:
        raise
    except Exception:
        raise OpError("PDF danneggiato o non leggibile") from None


def protect(inputs: list[str], out: str, opts: dict) -> dict:
    """AES-256. Senza ``owner`` la password di proprietario e' casuale: i divieti valgono anche per chi apre il file."""
    import pikepdf
    edit = opts["allow_edit"]
    allow = pikepdf.Permissions(print_lowres=opts["allow_print"], print_highres=opts["allow_print"], extract=opts["allow_copy"],
                                accessibility=True, modify_other=edit, modify_annotation=edit, modify_form=edit,
                                modify_assembly=edit)
    with _pikepdf(inputs[0]) as pdf:
        pdf.save(out, encryption=pikepdf.Encryption(user=opts["password"], owner=opts["owner"] or secrets.token_urlsafe(24),
                                                    R=6, allow=allow))
    return {}


def unlock(inputs: list[str], out: str, opts: dict) -> dict:
    with _pikepdf(inputs[0], opts["password"]) as pdf:
        pdf.save(out)  # senza encryption= salva in chiaro
    return {}


META_KEYS = ("title", "author", "subject", "keywords", "creator", "producer")


def metadata(inputs: list[str], out: str, opts: dict) -> dict:
    """``clean`` toglie metadati, XMP, JavaScript, allegati e testo nascosto; i campi scritti sostituiscono i vecchi."""
    with open_pdf(inputs[0]) as doc:
        if opts["clean"]:
            doc.scrub(attached_files=True, clean_pages=True, embedded_files=True, hidden_text=True, javascript=True,
                      metadata=True, redactions=True, redact_images=0, remove_links=False, reset_fields=False,
                      reset_responses=True, thumbnails=True, xml_metadata=True)
        old = {} if opts["clean"] else doc.metadata or {}
        doc.set_metadata({k: opts.get(k) or old.get(k) or "" for k in META_KEYS})
        if opts["clean"]:
            doc.del_xml_metadata()
        doc.save(out, garbage=4, deflate=True, clean=True)
    return {}


# --------------------------------------------------------------------------------- numeri, filigrana, testi
def _write(page, font, x, y, text, size, color=(0.15, 0.15, 0.15), opacity=1.0, angle=0, center=None):
    """Testo nelle coordinate "come si vede", anche sulle pagine ruotate."""
    derot = page.derotation_matrix
    p = fitz.Point(x, y) * derot
    tw = fitz.TextWriter(page.rect)
    tw.append(p, text, font=font, fontsize=size)
    pivot = (fitz.Point(*center) * derot) if center else p
    tw.write_text(page, color=color, opacity=opacity, morph=(pivot, fitz.Matrix(page.rotation + angle)))


def _logo(path: str, opacity: float) -> bytes:
    from PIL import Image
    try:
        with Image.open(path) as im:
            im = im.convert("RGBA")
    except MemoryError:
        raise
    except Exception:
        raise OpError("immagine della filigrana non leggibile") from None
    if opacity < 1:
        im.putalpha(im.getchannel("A").point(lambda v: int(v * opacity)))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def stamp(inputs: list[str], out: str, opts: dict) -> dict:
    font, m, o = text_font(), 28, opts
    logo = _logo(o["logo"], o["wm_opacity"] / 100) if o.get("logo") else None
    first = 1 if o["num_skip_first"] else 0
    with open_pdf(inputs[0]) as doc:
        total = doc.page_count
        last = total + o["num_start"] - 1 - first
        fill = {"{tot}": str(total), "{date}": time.strftime("%d/%m/%Y"), "{file}": o.get("name", "")}
        for i, page in enumerate(doc):
            page.wrap_contents()
            w, h = page.rect.width, page.rect.height
            if o["numbers"] and i >= first:
                text = o["num_format"].replace("{n}", str(o["num_start"] + i - first)).replace("{tot}", str(last))
                size, tw = o["num_size"], font.text_length(text, o["num_size"])
                vert, horiz = o["num_position"].split("-")
                x = {"left": m, "center": (w - tw) / 2, "right": w - m - tw}[horiz]
                _write(page, font, x, m + size if vert == "top" else h - m, text, size)
            for text, y in ((o["header"], m * 0.75 + 9), (o["footer"], h - m * 0.75)):
                if text:
                    text = text.replace("{n}", str(i + 1))
                    for k, v in fill.items():
                        text = text.replace(k, v)
                    _write(page, font, (w - font.text_length(text, 9)) / 2, y, text, 9, color=(0.3, 0.3, 0.3))
            if o["watermark"]:
                size, c = o["wm_size"], (w / 2, h / 2)
                _write(page, font, c[0] - font.text_length(o["watermark"], size) / 2, c[1] + size * 0.35, o["watermark"], size,
                       color=hex_color(o["wm_color"]), opacity=o["wm_opacity"] / 100, angle=o["wm_angle"], center=c)
            if logo:
                k = 0.5 - o["logo_scale"] / 200
                page.insert_image(frac_rect(page, (k, k, 1 - k, 1 - k)), stream=logo, keep_proportion=True,
                                  rotate=-page.rotation % 360)
        doc.save(out, garbage=3, deflate=True)
    return {"pages": total}


# ------------------------------------------------------------------------- formato, margini, pagine per foglio
MM = 72 / 25.4


def _content_box(page: fitz.Page) -> fitz.Rect | None:
    """Rettangolo che contiene tutto cio' che non e' bianco (nelle coordinate "come si vede")."""
    from PIL import Image
    zoom = 1 if max(page.rect.width, page.rect.height) < 2000 else 0.3
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), colorspace=fitz.csGRAY, alpha=False)
    box = Image.frombytes("L", (pix.width, pix.height), pix.samples).point(lambda v: 255 if v < 245 else 0).getbbox()
    return fitz.Rect(*(v / zoom for v in box)) if box else None


def resize(inputs: list[str], out: str, opts: dict) -> dict:
    """resize: tutte le pagine nel formato scelto; crop: toglie margini fissi; trim: ritaglio automatico."""
    mode, pad = opts["mode"], opts["margin"] * MM
    with open_pdf(inputs[0]) as doc:
        if mode == "resize":
            W, H = fitz.paper_size(opts["paper"])
            with fitz.open() as new:
                for page in doc:
                    r = page.rect
                    land = r.width > r.height if opts["orientation"] == "auto" else opts["orientation"] == "landscape"
                    w, h = (H, W) if land else (W, H)
                    dest = new.new_page(width=w, height=h)
                    if page.get_contents():  # una pagina vuota non si puo' ricopiare: resta bianca
                        dest.show_pdf_page(fitz.Rect(pad, pad, w - pad, h - pad), doc, page.number)
                new.save(out, garbage=3, deflate=True)
            return {"pages": doc.page_count}
        for page in doc:
            r = page.rect
            if mode == "crop":
                box = fitz.Rect(opts["left"] * MM, opts["top"] * MM, r.width - opts["right"] * MM, r.height - opts["bottom"] * MM)
            else:
                found = _content_box(page)
                if not found:
                    continue
                # mai sotto i 36 punti: alcuni programmi rifiutano le pagine piu' piccole
                px, py = max(pad, (36 - found.width) / 2), max(pad, (36 - found.height) / 2)
                box = fitz.Rect(found.x0 - px, found.y0 - py, found.x1 + px, found.y1 + py) & r
            if mode == "crop" and (box.width < 36 or box.height < 36):
                raise OpError(f"i margini sono troppo grandi per la pagina {page.number + 1}")
            # cropbox si esprime rispetto alla pagina intera, page.rect rispetto a quella gia' ritagliata
            crop, origin = box * page.derotation_matrix, page.cropbox_position
            page.set_cropbox(fitz.Rect(crop.x0 + origin.x, crop.y0 + origin.y, crop.x1 + origin.x, crop.y1 + origin.y) & page.mediabox)
        doc.save(out, garbage=3, deflate=True)
        return {"pages": doc.page_count}


GRIDS = {2: (2, 1), 4: (2, 2), 6: (3, 2), 8: (4, 2), 9: (3, 3), 16: (4, 4)}


def nup(inputs: list[str], out: str, opts: dict) -> dict:
    """Piu' pagine per foglio, oppure un opuscolo da stampare fronte-retro e piegare a meta'."""
    W, H = fitz.paper_size(opts["paper"])
    gap = opts["gap"] * MM
    with open_pdf(inputs[0]) as doc, fitz.open() as new:
        total = doc.page_count
        if opts["layout"] == "booklet":
            k, cols, rows = math.ceil(total / 4) * 4, 2, 1
            order = [i for s in range(k // 4) for i in (k - 1 - 2 * s, 2 * s, 2 * s + 1, k - 2 - 2 * s)]
        else:
            (cols, rows), order = GRIDS[int(opts["layout"])], list(range(total))
        w, h = (H, W) if cols > rows else (W, H)
        cw, ch = w / cols, h / rows
        for start in range(0, len(order), cols * rows):
            sheet = new.new_page(width=w, height=h)
            for slot, i in enumerate(order[start:start + cols * rows]):
                if i < total and doc[i].get_contents():
                    c, r = slot % cols, slot // cols
                    sheet.show_pdf_page(fitz.Rect(c * cw + gap, r * ch + gap, (c + 1) * cw - gap, (r + 1) * ch - gap), doc, i)
        new.save(out, garbage=3, deflate=True)
        return {"sheets": new.page_count}


# ------------------------------------------------------------------------------------- moduli e annotazioni
CHECKS = (fitz.PDF_WIDGET_TYPE_CHECKBOX, fitz.PDF_WIDGET_TYPE_RADIOBUTTON)


MENUS = (fitz.PDF_WIDGET_TYPE_COMBOBOX, fitz.PDF_WIDGET_TYPE_LISTBOX)


def field_choices(path: str, xrefs: list[int]) -> dict[int, list[str]]:
    """Le scelte dei menu, come le legge chi compila. PyMuPDF 1.26 le perde quando stanno nel campo padre."""
    if not xrefs:
        return {}
    import pikepdf
    out = {}
    try:
        with pikepdf.open(path) as pdf:
            for x in xrefs:
                node, depth = pdf.get_object(x, 0), 0
                while "/Opt" not in node and "/Parent" in node and depth < 32:
                    node, depth = node["/Parent"], depth + 1
                out[x] = [str(c[1] if isinstance(c, pikepdf.Array) else c) for c in node.get("/Opt", [])]
    except (pikepdf.PdfError, ValueError, TypeError, IndexError):
        pass  # modulo rovinato: i menu restano vuoti, gli altri campi si compilano
    return out


def fields(inputs: list[str], out: str, opts: dict) -> dict:
    with open_pdf(inputs[0]) as doc:
        menus = field_choices(inputs[0], [w.xref for p in doc for w in p.widgets() if w.field_type in MENUS])
        return {"fields": [{"name": w.field_name, "label": w.field_label or w.field_name, "type": w.field_type_string,
                            "value": w.field_value, "options": menus.get(w.xref, []),
                            "page": page.number + 1, "on": w.on_state() if w.field_type in CHECKS else None}
                           for page in doc for w in page.widgets()]}


def fill(inputs: list[str], out: str, opts: dict) -> dict:
    values, count = opts["values"], 0
    with open_pdf(inputs[0]) as doc:
        for page in doc:
            for w in page.widgets():
                if w.field_name not in values:
                    continue
                v = values[w.field_name]
                if w.field_type in CHECKS:
                    on = w.on_state()
                    w.field_value = on if v is True or v == on or str(v).lower() in ("true", "1", "on", "yes", "si") else "Off"
                else:
                    w.field_value = str(v)
                w.update()
                count += 1
        if not count:
            raise OpError("nel PDF non ci sono campi con questi nomi")
        if opts["flatten"]:
            doc.bake(annots=False, widgets=True)
        doc.save(out, garbage=3, deflate=True)
    return {"filled": count}


def annotate(inputs: list[str], out: str, opts: dict) -> dict:
    with open_pdf(inputs[0]) as doc:
        check_areas(doc, opts["marks"])
        for it in opts["marks"]:
            page, kind, color = doc[(it["page"] or doc.page_count) - 1], it["type"], hex_color(it["color"])
            if kind == "highlight":
                r = frac_rect(page, it["box"])
                words = [fitz.Rect(w[:4]) for w in page.get_text("words") if fitz.Rect(w[:4]).intersects(r)]
                a = page.add_highlight_annot([w.quad for w in words] if words else r.quad)
            elif kind == "rect":
                a = page.add_rect_annot(frac_rect(page, it["box"]))
            elif kind == "text":
                a = page.add_freetext_annot(frac_rect(page, it["box"]), it["text"], fontsize=12, text_color=color,
                                            fontname="helv", rotate=page.rotation)
            elif kind == "note":
                a = page.add_text_annot(frac_point(page, it["points"][0]), it["text"])
            elif kind == "arrow":
                a = page.add_line_annot(frac_point(page, it["points"][0]), frac_point(page, it["points"][-1]))
                a.set_line_ends(fitz.PDF_ANNOT_LE_NONE, fitz.PDF_ANNOT_LE_OPEN_ARROW)
            else:
                a = page.add_ink_annot([[tuple(frac_point(page, p)) for p in it["points"]]])
            if kind in ("rect", "arrow", "ink"):
                a.set_border(width=2)
            if kind != "text":
                a.set_colors(stroke=color)
            a.update()
        if opts["flatten"]:
            doc.bake(annots=True, widgets=False)
        doc.save(out, garbage=3, deflate=True)
    return {"marks": len(opts["marks"])}


# --------------------------------------------------------------------------------------- immagini, Xournal++
def extract_images(inputs: list[str], out: str, opts: dict) -> dict:
    """Le immagini originali del PDF, in uno ZIP; quelle sotto i 32 pixel (righe, punti) si saltano."""
    seen, files, tmp = set(), [], Path(f"{out}.d")
    tmp.mkdir()
    with open_pdf(inputs[0]) as doc:
        for page in doc:
            for img in page.get_images(full=True):
                if img[0] in seen:
                    continue
                seen.add(img[0])
                try:
                    data = doc.extract_image(img[0])
                except Exception as e:
                    if is_memory_error(e):
                        raise
                    continue
                if not data or min(data["width"], data["height"]) < 32:
                    continue
                base = tmp / f"{opts['name']}-p{page.number + 1:03d}-{len(files) + 1:03d}"
                if data["ext"] in ("png", "jpeg", "jpg"):
                    dest = base.with_name(base.name + (".png" if data["ext"] == "png" else ".jpg"))
                    dest.write_bytes(data["image"])
                else:
                    pix = fitz.Pixmap(doc, img[0])
                    dest = base.with_name(base.name + ".png")
                    (fitz.Pixmap(fitz.csRGB, pix) if pix.n - pix.alpha >= 4 else pix).save(dest)
                files.append(dest)
    if not files:
        raise OpError("nel PDF non ci sono immagini da estrarre")
    zip_files(files, out)
    shutil.rmtree(tmp)
    return {"images": len(files)}


def xournal(inputs: list[str], out: str, opts: dict) -> dict:
    """pdf: ZIP con il .xopp e il PDF come sfondo, da tenere insieme; images: un solo .xopp con le pagine come immagini."""
    base, pages = opts["name"], opts["mode"] == "images"
    tmp = Path(f"{out}.d")
    tmp.mkdir()
    xopp, reduced = Path(out) if pages else tmp / f"{base}.xopp", 0
    with open_pdf(inputs[0]) as doc, open(xopp, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as z:
        def add(text):
            z.write(text.encode("utf-8"))
        add('<?xml version="1.0" standalone="no"?>\n<xournal creator="Universal Converter" fileversion="4">\n'
            f"<title>{escape(base)}</title>\n")
        for page in doc:
            size = f'width="{page.rect.width:.2f}" height="{page.rect.height:.2f}"'
            if pages:
                dpi = safe_dpi(page, opts["dpi"])
                reduced += dpi < opts["dpi"]
                png = page.get_pixmap(dpi=int(dpi), alpha=False).tobytes("png")
                add(f'<page {size}><background type="solid" color="#ffffffff" style="plain"/><layer name="PDF"><image left="0" '
                    f'top="0" right="{page.rect.width:.2f}" bottom="{page.rect.height:.2f}">')
                add(base64.b64encode(png).decode())
                add('</image></layer><layer name="Note"/></page>\n')
            else:  # il nome del PDF e' relativo: Xournal++ lo cerca nella cartella del .xopp
                src = f'domain="absolute" filename={quoteattr(base + ".pdf")} ' if page.number == 0 else ""
                add(f'<page {size}><background type="pdf" {src}pageno="{page.number + 1}"/><layer/></page>\n')
        add("</xournal>\n")
    if not pages:
        shutil.copyfile(inputs[0], tmp / f"{base}.pdf")
        zip_files([xopp, tmp / f"{base}.pdf"], out)
    shutil.rmtree(tmp)
    return {"reduced": reduced}


# ------------------------------------------------------------------------------------ scansioni, riparazione
def _scan_image(path: str, mode: str) -> tuple[bytes, bool]:
    """Cerca il foglio nella foto e lo raddrizza: (JPEG, trovato)."""
    import cv2
    import numpy as np
    img = cv2.imdecode(np.frombuffer(Path(path).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if img is None:  # HEIC e altri formati: passiamo da Pillow
        img = cv2.cvtColor(np.array(pillow_rgb(path)), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    scale = min(1, 1000 / max(h, w))
    small = cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale)))) if scale < 1 else img
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)
    edges = cv2.dilate(cv2.Canny(gray, 50, 150), np.ones((3, 3), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    quad = None
    for c in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
        approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
        if len(approx) == 4 and cv2.contourArea(approx) > 0.25 * small.shape[0] * small.shape[1]:
            quad = approx.reshape(4, 2).astype("float32") / scale
            break
    if quad is not None:  # angoli in ordine: alto a sinistra, alto a destra, basso a destra, basso a sinistra
        s, d = quad.sum(1), np.diff(quad, axis=1).ravel()
        tl, br, tr, bl = quad[np.argmin(s)], quad[np.argmax(s)], quad[np.argmin(d)], quad[np.argmax(d)]
        W = max(1, int(max(np.linalg.norm(br - bl), np.linalg.norm(tr - tl))))
        H = max(1, int(max(np.linalg.norm(tr - br), np.linalg.norm(tl - bl))))
        M = cv2.getPerspectiveTransform(np.array([tl, tr, br, bl]), np.array([[0, 0], [W, 0], [W, H], [0, H]], "float32"))
        img = cv2.warpPerspective(img, M, (W, H))
    if mode != "color":
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if mode == "bw":
        img = cv2.adaptiveThreshold(img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)
    return cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])[1].tobytes(), quad is not None


def scan(inputs: list[str], out: str, opts: dict) -> dict:
    found = 0
    with fitz.open() as doc:
        for p in inputs:
            jpg, ok = _scan_image(p, opts["mode"])
            found += ok
            with fitz.open("jpg", jpg) as im:
                r = im[0].rect
            if opts["paper"] == "fit":
                doc.new_page(width=r.width, height=r.height).insert_image(fitz.Rect(0, 0, r.width, r.height), stream=jpg)
            else:
                w, h = fitz.paper_size(opts["paper"])
                if r.width > r.height:
                    w, h = h, w
                doc.new_page(width=w, height=h).insert_image(fitz.Rect(14, 14, w - 14, h - 14), stream=jpg, keep_proportion=True)
        doc.save(out, garbage=3, deflate=True)
        return {"pages": doc.page_count, "straightened": found}


def repair(inputs: list[str], out: str, opts: dict) -> dict:
    """Prima qpdf (dentro pikepdf), poi MuPDF; {"method": ""} = nessuno dei due ci riesce."""
    import pikepdf
    try:
        with pikepdf.open(inputs[0], attempt_recovery=True) as pdf:
            if len(pdf.pages):
                pdf.save(out)
                return {"method": "qpdf"}
    except pikepdf.PasswordError:
        raise OpError("il PDF e' protetto da password: togli prima la password") from None
    except MemoryError:
        raise
    except Exception:
        pass
    try:
        with fitz.open(inputs[0], filetype="pdf") as doc:
            if doc.page_count:
                doc.save(out, garbage=4, deflate=True, clean=True)
                return {"method": "mupdf"}
    except Exception as e:
        if is_memory_error(e):
            raise
    return {"method": ""}


def has_content(inputs: list[str], out: str, opts: dict) -> dict:
    """Ghostscript produce una pagina bianca anche da un file illeggibile: ci deve essere qualcosa."""
    with open_pdf(inputs[0]) as doc:
        return {"content": any(p.get_text().strip() or p.get_images() or p.get_drawings() for p in doc)}


OPS = {f.__name__: f for f in (info, thumbs, sign, redact, compare, images, prepare_merge, bookmarks, protect, unlock, metadata,
                               stamp, resize, nup, fields, fill, annotate, extract_images, xournal, scan, repair, has_content)}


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
        # errori delle librerie su file rovinati: un messaggio chiaro, senza il testo dell'eccezione
        kind = type(e)
        known = ("PDF danneggiato o non leggibile" if kind.__name__.startswith("FzError") and not is_memory_error(e) else
                 "immagine troppo grande" if kind.__name__ == "DecompressionBombError" or kind.__module__ == "cv2" else "")
        if known:
            Path(req["result"]).write_text(json.dumps({"error": known}), encoding="utf-8")
            return 0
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
