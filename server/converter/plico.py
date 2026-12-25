"""Compatibilita' con Plico, il vecchio progetto gemello degli strumenti PDF, unito qui dalla 3.0.

- ``translate``: nomi e valori delle opzioni di Plico -> strumento e opzioni di pdftools.py;
- ``add_routes``: i vecchi indirizzi (``POST /api/merge``, ``/api/compress``...) rispondono ancora, in modo sincrono e
  con il file risultato. Restano per tutta la 3.x (``PLICO_API=false`` li spegne); gli indirizzi nuovi sono in app.py;
- ``import_data``: chiavi API e catene salvate, da una copia della cartella dei dati di Plico in DATA_DIR/plico.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.background import BackgroundTask
from starlette.datastructures import UploadFile

from .formats import ext_of, stem_of
from .jobs import JobError

if TYPE_CHECKING:
    from .app import AppContext

log = logging.getLogger("uvicorn.error")

# permesso delle chiavi di Plico per ogni suo indirizzo
PERMS = {p: p for p in ("info", "merge", "split", "organize", "rotate", "compress", "img2pdf", "pdf2img", "pdf2xopp", "protect", "stamp",
                        "ocr", "sign", "forms", "annotate", "redact", "compare", "pages", "nup", "repair", "pdfa", "metadata",
                        "extract", "scan", "office", "chain")} | {"thumbs": "info", "unlock": "protect", "fill": "forms"}
CHAIN_OPS = ("compress", "stamp", "protect", "unlock", "rotate", "ocr", "pdfa", "repair", "metadata", "pages", "nup", "redact",
             "organize")
# fine del nome del risultato, come in Plico (dove manca si usa il nome dello strumento)
NAMES = {"merge": "-unito.pdf", "organize": "-modificato.pdf", "rotate": "-ruotato.pdf", "compress": "-compresso.pdf",
         "protect": "-protetto.pdf", "unlock": "-sbloccato.pdf", "stamp": "-timbrato.pdf", "ocr": "-ocr.pdf", "pdfa": "-pdfa.pdf",
         "repair": "-riparato.pdf", "metadata": "-metadati.pdf", "pages": "-pagine.pdf", "nup": "-fogli.pdf",
         "sign": "-firmato.pdf", "annotate": "-annotato.pdf", "fill": "-compilato.pdf", "redact": "-oscurato.pdf",
         "scan": "-scansione.pdf", "chain": "-elaborato.pdf"}
# numero contenuto nella nota del lavoro -> intestazione con cui lo dava Plico
COUNTS = {"redact": "X-Redactions", "fill": "X-Fields-Filled", "compare": "X-Pages-Changed", "scan": "X-Pages-Straightened", "pdf2img": "X-Dpi-Reduced"}


class PlicoError(ValueError):
    """Richiesta o catena di Plico che non si puo' tradurre."""


def _bool(v, default: bool = False) -> bool:
    if v is None:
        return default
    return v if isinstance(v, bool) else str(v).strip().lower() in ("1", "true", "yes", "si", "on")


def _num(v, default: float, low: float, high: float) -> str:
    """Numero riportato nei limiti dello strumento, come faceva Plico."""
    try:
        n = float(default if v in (None, "") else v)
        if n != n:
            raise ValueError
    except (TypeError, ValueError):
        raise PlicoError(f"numero non valido: {v}") from None
    return f"{min(max(n, low), high):g}"


def _json(v, what: str, kind: type):
    try:
        out = json.loads(v) if isinstance(v, str) else v
    except (ValueError, RecursionError):
        out = None
    if not isinstance(out, kind):
        raise PlicoError(f"{what} non valido")
    return out


def _ranges(text) -> str:
    """Intervalli di Plico; "9-5" (all'indietro) diventa "5-9"."""
    return re.sub(r"(\d+)\s*-\s*(\d+)", lambda m: m[0] if int(m[1]) <= int(m[2]) else f"{m[2]}-{m[1]}", str(text or ""))


def _areas(v) -> str:
    return json.dumps([{"page": int(a.get("page", 0)) + 1, "box": a["box"]} for a in _json(v or [], "elenco delle zone", list)])


def _marks(v) -> str:
    out = []
    for m in _json(v, "elenco delle annotazioni", list):
        row = {"page": int(m.get("page", 0)) + 1, "type": m.get("type"), "text": str(m.get("text", ""))}
        color = str(m.get("color", "#ffd400"))
        row["color"] = color if color.startswith("#") else f"#{color}"
        if m.get("type") == "note":
            row["points"] = [m["at"]]
        elif m.get("type") == "arrow":
            row["points"] = [m["from"], m["to"]]
        else:
            row |= {k: m[k] for k in ("box", "points") if k in m}
        out.append(row)
    return json.dumps(out)


def _order(v) -> str:
    out = []
    for i, turn in _json(v, "elenco delle pagine", list):
        turn = int(turn) % 360
        if turn % 90 or int(i) < 0:
            raise PlicoError("elenco delle pagine non valido")
        out.append(f"{int(i) + 1}" + (f"r{turn}" if turn else ""))
    return ",".join(out)


def translate(op: str, o: dict) -> tuple[str, dict]:
    """Operazione di Plico e sue opzioni -> (strumento, opzioni come testo). ``o``: valori JSON o campi di un modulo."""
    try:
        tool, opts = _translate(op, o)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise e if isinstance(e, PlicoError) else PlicoError(f"opzioni non valide per '{op}'") from None
    return tool, {k: ("true" if v else "") if isinstance(v, bool) else str(v) for k, v in opts.items() if v is not None}


def _translate(op: str, o: dict) -> tuple[str, dict]:
    get = o.get
    if op == "merge":
        return "merge", {"bookmarks": False}
    if op == "split":
        if get("mode") == "every":
            return "split", {"every": _num(get("every"), 1, 1, 10000)}
        if not str(get("ranges") or "").strip():
            raise PlicoError("indica almeno una pagina (esempio: 1-3, 5)")
        return ("extract" if _bool(get("merge_out")) else "split"), {"pages": _ranges(get("ranges"))}
    if op == "organize":
        return "organize", {"order": _order(get("pages"))}
    if op == "rotate":
        angle = int(get("angle") or 90) % 360
        if angle not in (90, 180, 270):
            raise PlicoError("la rotazione deve essere di 90, 180 o 270 gradi")
        return "rotate", {"angle": angle, "pages": _ranges(get("pages"))}
    if op == "compress":
        return "compress", {"level": get("level") or "medium", "gray": _bool(get("gray"))}
    if op == "img2pdf":
        return "images", {"paper": get("page") or "fit", "margin": _num(float(get("margin") or 0) * 25.4 / 72, 0, 0, 50)}  # in punti
    if op == "pdf2xopp":
        return "xournal", {"mode": get("mode") or "pdf", "dpi": f"{int(float(_num(get('dpi'), 150, 36, 300)))}"}
    if op == "protect":
        return "protect", {"password": get("password"), "owner": get("owner"), "allow_print": _bool(get("allow_print"), True),
                           "allow_copy": _bool(get("allow_copy"), True), "allow_edit": _bool(get("allow_edit"))}
    if op == "unlock":
        return "unlock", {"password": get("password")}
    if op == "stamp":
        return "stamp", {"numbers": _bool(get("numbers")), "num_position": get("num_pos"), "num_format": get("num_fmt"),
                         "num_start": int(float(_num(get("num_start"), 1, 0, 100000))), "num_size": _num(get("num_size"), 11, 4, 72),
                         "num_skip_first": _bool(get("num_skip_first")), "watermark": get("watermark"),
                         "wm_opacity": _num(float(_num(get("wm_opacity"), 0.2, 0, 1)) * 100, 20, 2, 100),
                         "wm_size": _num(get("wm_size"), 60, 6, 400), "wm_angle": int(float(_num(get("wm_angle"), 45, -180, 180))),
                         "wm_color": get("wm_color"), "header": get("header"), "footer": get("footer"),
                         "logo_scale": _num(float(_num(get("wm_image_scale"), 0.4, 0, 1)) * 100, 40, 5, 100)}
    if op == "ocr":
        return "ocr", {"lang": get("lang"), "force": _bool(get("force")), "deskew": _bool(get("deskew"))}
    if op == "pdfa":
        return "pdfa", {"ocr": _bool(get("ocr_text")), "lang": get("lang")}
    if op == "repair":
        return "repair", {}
    if op == "metadata":
        return "metadata", {"clean": _bool(get("clean")), **{k: get(k) for k in ("title", "author", "subject", "keywords")}}
    if op == "pages":
        return "resize", {"mode": get("mode"), "paper": get("paper"), "orientation": get("orientation"),
                          "margin": _num(get("margin_mm"), 0, 0, 50),
                          **{k: _num(get(k), 0, 0, 500) for k in ("top", "right", "bottom", "left")}}
    if op == "nup":
        return "nup", {"layout": "booklet" if get("mode") == "booklet" else str(get("n") or 2), "paper": get("paper"),
                       "gap": _num(get("gap_mm"), 4, 0, 30)}
    if op == "redact":
        on = re.split(r"[,\s]+", str(get("presets") or ""))
        return "redact", {"terms": get("terms"), "regex": get("regex"), "areas": _areas(get("areas")),
                          "clean_metadata": _bool(get("clean_metadata"), True),
                          **{k: k in on for k in ("email", "phone", "iban", "cf", "card")}}
    if op == "sign":
        page = int(get("page") if get("page") not in (None, "") else -1)
        box = _json(get("box") or [0.6, 0.82, 0.92, 0.92], "riquadro della firma", list)
        return "sign", {"area": json.dumps([{"page": page + 1 if page >= 0 else 0, "box": box}])}
    if op == "annotate":
        return "annotate", {"marks": _marks(get("items")), "flatten": _bool(get("flatten"))}
    if op == "fill":
        return "fill", {"values": json.dumps(_json(get("values"), "elenco dei valori", dict)), "flatten": _bool(get("flatten"))}
    if op == "compare":
        return "compare", {}
    if op == "scan":
        return "scan", {"mode": get("mode"), "paper": get("paper")}
    raise PlicoError(f"operazione sconosciuta: {op}")


def chain_steps(steps) -> list[dict]:
    """Passaggi di una catena di Plico (``{"op": "compress", "level": "high"}``) -> passaggi di chains.py."""
    out = []
    for s in _json(steps, "elenco dei passaggi", list):
        if not isinstance(s, dict) or s.get("op") not in CHAIN_OPS:
            raise PlicoError(f"operazione sconosciuta: {s.get('op') if isinstance(s, dict) else s}")
        tool, opts = translate(s["op"], s)
        out.append({"tool": tool, "options": opts})
    return out


# ------------------------------------------------------------------------------------- vecchi indirizzi dell'API
def perm_of(path: str) -> str | None:
    """Permesso di Plico richiesto da un suo vecchio indirizzo."""
    return PERMS.get(path[5:]) if path.startswith("/api/") else None


def add_routes(app: FastAPI, ctx: "AppContext") -> None:
    manager, tools, chains, graph, keys = ctx.manager, ctx.pdf_tools, ctx.chains, ctx.graph, ctx.keys

    def key_perms(request: Request) -> set[str] | None:
        """Permessi di Plico della chiave importata; None = chiave del convertitore o pagina web (puo' tutto)."""
        kid = getattr(request.state, "key_id", "")
        return keys.plico_perms(kid) if kid else None

    async def answer(job, name: str, op: str) -> FileResponse:
        size = job.size_in
        await manager.wait(job)
        after = job.out_path.stat().st_size
        headers = {"Cache-Control": "no-store", "Deprecation": "true"}
        if op == "compress":
            headers |= {"X-Size-Before": str(size), "X-Size-After": str(min(size, after))}
        elif op in COUNTS:
            m = re.match(r"\d+", job.note)
            if m or op != "pdf2img":
                headers[COUNTS[op]] = m[0] if m else "0"
        headers["Access-Control-Expose-Headers"] = ", ".join(k for k in headers if k.startswith("X-")) or "Deprecation"
        media = {"pdf": "application/pdf", "zip": "application/zip", "txt": "text/plain; charset=utf-8", "png": "image/png",
                 "jpg": "image/jpeg"}.get(ext_of(name), "application/octet-stream")
        return FileResponse(job.out_path, filename=name, media_type=media, headers=headers,
                            background=BackgroundTask(manager.drop, job))

    async def run(op: str, request: Request):
        form = await request.form()
        names = ("file_a", "file_b") if op == "compare" else ("files", "file")
        files = [f for n in names for f in form.getlist(n) if isinstance(f, UploadFile) and f.filename]
        if not files:
            raise JobError(400, "Manca il file")
        o = {k: v for k, v in form.items() if isinstance(v, str)}
        args = ctx.job_args(request, "")
        lang, stem = args.pop("lang"), stem_of(files[0].filename or "")
        pages = _ranges(o.get("ranges" if op.startswith("pdf2") else "pages")).strip()
        if pages and (op in ("pdf2xopp", "extract") or (op == "pdf2img" and not re.fullmatch(r"\d+(\s*-\s*\d*)?", pages))):
            # prima un PDF con le sole pagine scelte, poi l'operazione su quello
            part = await manager.create_tool([(files[0], files[0].filename)], tools["extract"], {"pages": pages}, "plico", lang, **args)
            await manager.wait(part)
            try:
                files = [UploadFile(part.out_path.open("rb"), filename=files[0].filename)]
                return await run_on(op, request, {**o, "ranges": "", "pages": ""}, form, files, stem, lang, {**args, "limits": None})
            finally:
                manager.drop(part)
        return await run_on(op, request, o, form, files, stem, lang, args)

    async def run_on(op: str, request: Request, o: dict, form, files: list[UploadFile], stem: str, lang: str, args: dict):
        if op in ("office", "pdf2img") or (op == "extract" and o.get("kind") == "text"):
            return await convert(op, files[0], o, stem, lang, args)
        if op == "chain":
            tool, opts = chain_for(request, o, [f.filename for f in files])
        else:
            name, raw = ("extract_images", {}) if op == "extract" else translate(op, o)
            tool = tools.get(name)
            if not tool:
                raise JobError(501, "Funzione non disponibile su questo server")
            opts = tool.parse(raw)
        extras = {}
        for old, new in (("image", "image"), ("wm_image", "logo")):
            if isinstance(form.get(old), UploadFile) and form[old].filename:
                extras[new] = (form[old], form[old].filename)
        job = await manager.create_tool([(f, f.filename) for f in files], tool, opts, "plico", lang, extras=extras, **args)
        await manager.wait(job)
        ext = ext_of(job.out_name)
        out = f"confronto-{stem}.pdf" if op == "compare" else stem + NAMES[op] if op in NAMES and ext == "pdf" else job.out_name
        if op == "nup" and o.get("mode") == "booklet":
            out = f"{stem}-opuscolo.pdf"
        return await answer(job, out, op)

    async def convert(op: str, file: UploadFile, o: dict, stem: str, lang: str, args: dict):
        target, opts = {"office": o.get("target") or "pdf", "pdf2img": o.get("format") or "png"}.get(op, "txt"), {}
        if op == "pdf2img":
            if target not in ("png", "jpg"):
                raise JobError(400, "Formato immagine sconosciuto")
            dpi = float(_num(o.get("dpi"), 150, 36, 600))
            opts["dpi"] = str(min((72, 100, 150, 200, 300, 400, 600), key=lambda d: abs(d - dpi)))
            if opts["dpi"] == "150":
                del opts["dpi"]  # valore predefinito
            if (o.get("ranges") or "").strip():
                opts["pages"] = _ranges(o["ranges"])
        job = await manager.create(file, file.filename, target, "plico", opts=opts, lang=lang, **args)
        await manager.wait(job)
        return await answer(job, f"{stem}-immagini.zip" if op == "pdf2img" and ext_of(job.out_name) == "zip" else job.out_name, op)

    def chain_for(request: Request, o: dict, names: list[str]):
        saved, steps = (o.get("chain") or "").strip(), o.get("steps") or ""
        if saved:
            used = chains.get(saved)["steps"]
        else:
            used = chain_steps(steps)
        mine = key_perms(request)
        if mine is not None:  # una chiave di Plico deve avere anche i permessi delle singole operazioni
            need = {"resize": "pages", "unlock": "protect", "extract": "split", "remove": "organize", "convert": "office"}
            for s in used:
                perm = need.get(s["tool"], s["tool"])
                if perm not in mine:
                    raise JobError(403, f"La chiave non ha il permesso '{perm}'")
        return chains.prepare(saved, used, names)

    async def small(op: str, request: Request) -> JSONResponse:
        """Informazioni, miniature e campi: come in Plico le pagine si contano da 0."""
        form = await request.form()
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise JobError(400, "Manca il file")
        if op == "info":
            return JSONResponse(await ctx.quick_op("info", file, {}))
        if op == "forms":
            res = await ctx.quick_op("fields", file, {})
            return JSONResponse({"fields": [f | {"page": f["page"] - 1} for f in res["fields"]]})
        from .pdftools import parse_ranges
        wanted = parse_ranges(_ranges(form["pages"])) if str(form.get("pages") or "").strip() else [(1, None)]
        first, last = min(a for a, _ in wanted), None if any(b is None for _, b in wanted) else max(b for _, b in wanted)
        res = await ctx.quick_op("thumbs", file, {"first": first, "count": min(1000, last - first + 1) if last else 1000,
                                                  "width": int(float(_num(form.get("width"), 160, 40, 2000)))})
        return JSONResponse({"pages": [{"i": p["page"] - 1, "w": p["w"], "h": p["h"], "rot": p["rotation"], "img": p["img"]}
                                       for p in res["pages"] if any(a <= p["page"] <= (b or p["page"]) for a, b in wanted)]})

    @app.get("/api/features", include_in_schema=False)
    async def features():
        return {"office": bool(graph.plan("docx", "pdf")), "ocr": "ocr" in tools, "magic_folder": ctx.magic is not None,
                "office_formats": sorted(t for t in ("docx", "odt", "xlsx", "pptx", "txt") if graph.plan("pdf", t)), "converter_page": ""}

    @app.get("/api/chains", include_in_schema=False)
    async def chains_list(request: Request):
        return {"chains": [{**c, "steps": [{"op": s["tool"], **s["options"]} for s in c["steps"]]} for c in chains.public(ctx.lang_of(request))]}

    def add(op: str) -> None:
        async def route(request: Request):
            try:
                return await (small(op, request) if op in ("info", "thumbs", "forms") else run(op, request))
            except ValueError as e:  # PlicoError, OptionError, ChainError
                raise JobError(getattr(e, "status", 400), str(e)) from None
        app.post(f"/api/{op}", include_in_schema=False)(route)

    for op in PERMS:
        add(op)


# ------------------------------------------------------------------------------------------ dati di Plico
def import_data(folder: Path, keys, chains) -> None:
    """Importa ``folder/apikeys.json`` e ``folder/chains.json`` una volta sola: poi li rinomina in *.imported."""
    for name in ("apikeys.json", "chains.json"):
        f = folder / name
        if not f.exists():
            continue
        try:
            data = json.loads(f.read_text("utf-8"))
            if name == "apikeys.json":
                n, skipped = keys.import_plico(data.get("keys", {})), []
            else:
                n, skipped = chains.import_plico(data.get("chains", []))
            f.rename(f.with_name(f"{name}.imported"))
        except (OSError, ValueError, AttributeError, TypeError, KeyError) as e:
            log.error("Dati di Plico: %s non importato: %s", f, e)
            continue
        log.warning("Dati di Plico: %s, importati: %d%s", name, n, "".join(f"; lasciata fuori {s}" for s in skipped))
