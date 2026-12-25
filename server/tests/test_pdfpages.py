"""Strumenti presi da Plico: pagine, password, moduli, annotazioni, filigrana, immagini, scansioni, riparazione."""
import gzip
import io
import json
import shutil
import zipfile

import pytest
from fastapi.testclient import TestClient

from converter import pdftools
from converter.app import create_app
from converter.config import Settings
from converter.graph import Graph
from converter.pdftools import OptionError, parse_order

from test_api import upper, wait
from test_pdfops import done, pdf, png, start

fitz = pytest.importorskip("pymupdf")
pikepdf = pytest.importorskip("pikepdf")
Image = pytest.importorskip("PIL.Image")
TOOLS = {t.name: t for t in pdftools.TOOLS}
qpdf = pytest.mark.skipif(not shutil.which("qpdf"), reason="serve qpdf")
gs = pytest.mark.skipif(not shutil.which("gs"), reason="serve Ghostscript")
ocrmypdf = pytest.mark.skipif(not shutil.which("ocrmypdf"), reason="serve OCRmyPDF")


@pytest.fixture
def client(tmp_path):
    g = Graph()
    g.add("txt", "md", upper, "Upper")
    g.rebuild()
    with TestClient(create_app(Settings(work_dir=tmp_path, previews=False), g, TOOLS)) as c:
        yield c


def failed(client, r):
    assert r.status_code == 201, r.text
    st = wait(client, r.json()["id"], timeout=60)
    assert st["state"] == "error", st
    return st["error"]


def texts(data: bytes) -> list[str]:
    with fitz.open("pdf", data) as d:
        return [p.get_text().strip() for p in d]


def image(name="foto.png", data=None):
    return ("files", (name, data or png()))


# ---------------------------------------------------------------------------------------------------- opzioni
def test_order():
    assert parse_order("3, 1-2, 4r90") == [(3, 0), (1, 0), (2, 0), (4, 90)]
    assert parse_order("5-3r180", 5) == [(5, 180), (4, 180), (3, 180)]
    for bad in ("", "0", "a", "1r45", "1-", "-3", "1-20000"):
        with pytest.raises(OptionError):
            parse_order(bad)
    with pytest.raises(OptionError):
        parse_order("6", 5)


@pytest.mark.parametrize("tool,form", [
    ("protect", {}), ("protect", {"password": "x" * 128}), ("metadata", {}), ("organize", {}), ("fill", {}), ("fill", {"values": "{}"}),
    ("fill", {"values": "[1]"}), ("fill", {"values": '{"a": [1]}'}), ("annotate", {}), ("annotate", {"marks": "[]"}),
    ("annotate", {"marks": '[{"page": 1, "type": "bomb", "box": [0, 0, 1, 1]}]'}),
    ("annotate", {"marks": '[{"page": 1, "type": "rect", "box": [0, 0, 1, NaN]}]'}),
    ("annotate", {"marks": '[{"page": 1, "type": "ink", "points": [[0, 0]]}]'}),
    ("annotate", {"marks": '[{"page": 1, "type": "note", "points": [[0, 0]], "color": "red"}]'}),
    ("stamp", {"wm_color": "red"}), ("stamp", {"num_format": "{x}"}), ("stamp", {"wm_opacity": "0"}), ("nup", {"layout": "3"}),
    ("resize", {"paper": "a0"}), ("split", {"every": "0"})])
def test_bad_options(tool, form):
    with pytest.raises(OptionError):
        TOOLS[tool].parse(form)


def test_password_keeps_spaces():
    assert TOOLS["protect"].parse({"password": " a b "})["password"] == " a b "


def test_accepted_files(client):
    assert start(client, "organize", [], {"order": "1"}, [image()]).status_code == 400
    assert "solo immagini" in start(client, "scan", [pdf("a")]).json()["detail"]
    assert "PDF e immagini" in start(client, "images", [], extra=[image("a.txt")]).json()["detail"]


# ----------------------------------------------------------------------------------------------------- pagine
@qpdf
def test_organize(client):
    _, out = done(client, start(client, "organize", [pdf("uno", "due", "tre")], {"order": "3, 1r90, 1"}))
    assert texts(out) == ["tre", "uno", "uno"]
    with fitz.open("pdf", out) as d:
        assert [p.rotation for p in d] == [0, 90, 0]
    assert "va oltre" in failed(client, start(client, "organize", [pdf("uno")], {"order": "2"}))


@qpdf
def test_merge_with_images_and_bookmarks(client):
    with fitz.open("pdf", pdf("a", "b")) as d:
        d.set_toc([[1, "Capitolo", 1], [2, "Paragrafo", 2]])
        first = d.tobytes()
    r = client.post("/api/pdf/merge", files=[("files", ("primo.pdf", first)), image(), ("files", ("terzo.pdf", pdf("c")))])
    _, out = done(client, r)
    with fitz.open("pdf", out) as d:
        assert d.page_count == 4
        assert d.get_toc() == [[1, "primo", 1], [2, "Capitolo", 1], [3, "Paragrafo", 2], [1, "foto", 3], [1, "terzo", 4]]
    _, out = done(client, start(client, "merge", [first, pdf("c")], {"bookmarks": ""}))
    with fitz.open("pdf", out) as d:
        assert d.page_count == 3 and not d.get_toc()


@qpdf
def test_split_every(client):
    _, out = done(client, start(client, "split", [pdf("a", "b", "c", "d", "e")], {"every": "2"}))
    with zipfile.ZipFile(io.BytesIO(out)) as z:
        assert [len(texts(z.read(n))) for n in sorted(z.namelist())] == [2, 2, 1]
    assert "solo 2 pagine" in failed(client, start(client, "split", [pdf("a", "b")], {"every": "2"}))


@pytest.mark.parametrize("rotation", [0, 90])
def test_resize_crop_trim(client, rotation):
    src = pdf("contenuto", rotation=rotation)
    _, out = done(client, start(client, "resize", [src], {"paper": "a5"}))
    with fitz.open("pdf", out) as d:
        assert sorted(round(v) for v in d[0].rect[2:]) == [420, 595] and "contenuto" in d[0].get_text()
    with fitz.open("pdf", src) as d:
        before = d[0].rect
    _, out = done(client, start(client, "resize", [src], {"mode": "crop", "top": "10", "left": "20"}))
    with fitz.open("pdf", out) as d:
        assert abs(before.height - d[0].rect.height - 28.35) < 1 and abs(before.width - d[0].rect.width - 56.7) < 1
    # due ritagli di fila: il secondo parte da cio' che si vede dopo il primo
    _, twice = done(client, start(client, "resize", [out], {"mode": "crop", "top": "10"}))
    with fitz.open("pdf", twice) as d, fitz.open("pdf", out) as one:
        assert abs(one[0].rect.height - d[0].rect.height - 28.35) < 1 and d[0].rect.width == pytest.approx(one[0].rect.width, abs=1)
        a = one[0].get_pixmap(clip=fitz.Rect(0, 28.35, one[0].rect.width, one[0].rect.height), dpi=36)
        b = d[0].get_pixmap(dpi=36)
        assert abs(sum(a.samples) / len(a.samples) - sum(b.samples) / len(b.samples)) < 1
    _, out = done(client, start(client, "resize", [src], {"mode": "trim", "margin": "2"}))
    with fitz.open("pdf", out) as d:
        assert d[0].rect.width < 120 and d[0].rect.height < 120 and "contenuto" in d[0].get_text()
    assert "margini" in failed(client, start(client, "resize", [src], {"mode": "crop", "top": "290"}))


@pytest.mark.parametrize("layout,sheets", [("2", 3), ("4", 2), ("9", 1), ("booklet", 4)])
def test_nup(client, layout, sheets):
    st, out = done(client, start(client, "nup", [pdf(*"abcde")], {"layout": layout}))
    pages = texts(out)
    assert len(pages) == sheets and sorted("".join(pages).replace("\n", "")) == list("abcde")
    if layout == "booklet":  # 5 pagine: 8 facciate, la prima accanto all'ottava (bianca)
        assert pages[0] == "a" and pages[1] == "b"
        with fitz.open("pdf", out) as d:
            assert d[0].search_for("a")[0].x0 > d[0].rect.width / 2


def test_nup_blank_page(client):
    with fitz.open() as d:
        d.new_page()
        d.new_page().insert_text((72, 72), "x")
        blank = d.tobytes()
    assert texts(done(client, start(client, "nup", [blank]))[1]) == ["x"]
    assert texts(done(client, start(client, "resize", [blank]))[1]) == ["", "x"]


# --------------------------------------------------------------------------------------- password e metadati
def test_protect_and_unlock(client, tmp_path):
    r = start(client, "protect", [pdf("segreto")], {"password": "pàss wörd", "allow_copy": ""})
    files = b"".join(p.read_bytes() for p in tmp_path.rglob("*") if p.is_file())
    assert "pàss".encode() not in files
    st, locked = done(client, r)
    assert st["once"] is True and client.get(f"/api/jobs/{st['id']}").status_code == 404
    with fitz.open("pdf", locked) as d:
        assert d.needs_pass and not d.authenticate("altro") and d.authenticate("pàss wörd")
        assert not d.permissions & fitz.PDF_PERM_COPY and d.permissions & fitz.PDF_PERM_PRINT
    assert failed(client, start(client, "unlock", [locked], {"password": "altro"})) == "password sbagliata"
    assert "protetto da password" in failed(client, start(client, "unlock", [locked]))
    assert "protetto da password" in failed(client, start(client, "protect", [locked], {"password": "x"}))
    assert texts(done(client, start(client, "unlock", [locked], {"password": "pàss wörd"}))[1]) == ["segreto"]


def test_metadata(client):
    with fitz.open("pdf", pdf("x")) as d:
        d.set_metadata({"title": "Vecchio", "author": "Tizio"})
        d.embfile_add("allegato", b"dati")
        src = d.tobytes()
    _, out = done(client, start(client, "metadata", [src], {"title": "Nuovo"}))
    with fitz.open("pdf", out) as d:
        assert (d.metadata["title"], d.metadata["author"], d.embfile_count()) == ("Nuovo", "Tizio", 1)
    _, out = done(client, start(client, "metadata", [src], {"clean": "true"}))
    with fitz.open("pdf", out) as d:
        assert not d.metadata["title"] and not d.metadata["author"] and not d.embfile_count() and "x" in d[0].get_text()


# ------------------------------------------------------------------------------- filigrana, moduli, annotazioni
@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_stamp(client, rotation):
    data = {"numbers": "true", "num_format": "{n} / {tot}", "num_skip_first": "true", "watermark": "BOZZA è",
            "header": "{file} pagina {n}"}
    _, out = done(client, start(client, "stamp", [pdf("a", "b", "c", rotation=rotation)], data))
    with fitz.open("pdf", out) as d:
        assert "1 / 2" not in d[0].get_text() and "1 / 2" in d[1].get_text() and "2 / 2" in d[2].get_text()
        for i, page in enumerate(d):
            assert "BOZZA è" in page.get_text() and f"doc0 pagina {i + 1}" in page.get_text()
        spot = d[1].search_for("1 / 2")[0] * d[1].rotation_matrix  # in basso al centro di cio' che si vede
        assert abs((spot.x0 + spot.x1) / 2 - d[1].rect.width / 2) < 3 and spot.y0 > d[1].rect.height - 60


def test_stamp_logo_and_nothing(client):
    _, out = done(client, start(client, "stamp", [pdf("a")], {"wm_opacity": "50"}, [("logo", ("l.png", png()))]))
    with fitz.open("pdf", out) as d:
        assert len(d[0].get_images()) == 1
    assert "che cosa aggiungere" in failed(client, start(client, "stamp", [pdf("a")]))


def form() -> bytes:
    with fitz.open() as d:
        p = d.new_page()
        for i, (name, kind) in enumerate((("nome", fitz.PDF_WIDGET_TYPE_TEXT), ("accetto", fitz.PDF_WIDGET_TYPE_CHECKBOX),
                                          ("città", fitz.PDF_WIDGET_TYPE_COMBOBOX))):
            w = fitz.Widget()
            w.field_name, w.field_type, w.rect = name, kind, fitz.Rect(72, 72 + 40 * i, 272, 92 + 40 * i)
            if kind == fitz.PDF_WIDGET_TYPE_COMBOBOX:
                w.choice_values = ["Roma", "Milano"]
            p.add_widget(w)
        return d.tobytes()


def test_form(client, tmp_path):
    rows = client.post("/api/pdf/fields", files={"file": ("m.pdf", form())}).json()["fields"]
    assert [(r["name"], r["type"], r["page"]) for r in rows] == [("nome", "Text", 1), ("accetto", "CheckBox", 1), ("città", "ComboBox", 1)]
    assert rows[2]["options"] == ["Roma", "Milano"] and not list(tmp_path.glob("quick-*"))
    values = {"values": json.dumps({"nome": "Zoë", "accetto": True, "città": "Milano"})}
    st, out = done(client, start(client, "fill", [form()], values))
    assert st["note"] == "3 campi compilati" and st["once"] is True
    with fitz.open("pdf", out) as d:
        got = {w.field_name: w.field_value for w in d[0].widgets()}
        assert got["nome"] == "Zoë" and got["accetto"] not in ("Off", False) and got["città"] == "Milano"
    _, out = done(client, start(client, "fill", [form()], {**values, "flatten": "true"}))
    with fitz.open("pdf", out) as d:
        assert not list(d[0].widgets()) and "Zoë" in d[0].get_text()
    assert "questi nomi" in failed(client, start(client, "fill", [form()], {"values": '{"altro": "x"}'}))


def test_form_choices_in_the_parent_field(client):
    """Nome e scelte nel campo padre, l'aspetto nel figlio: molti moduli sono fatti cosi'."""
    with pikepdf.open(io.BytesIO(form())) as p:
        for i, w in enumerate(p.pages[0].Annots):
            if "/Opt" in w:
                keep = {k: w[k] for k in ("/T", "/FT", "/Ff", "/DA") if k in w}
                for k in (*keep, "/Opt"):
                    del w[k]
                pairs = pikepdf.Array([pikepdf.Array([pikepdf.String(a), pikepdf.String(b)]) for a, b in (("RM", "Roma"), ("MI", "Milano"))])
                w["/Parent"] = p.make_indirect(pikepdf.Dictionary({**keep, "/Opt": pairs, "/Kids": pikepdf.Array([w])}))
                fields = p.Root.AcroForm.Fields
                fields[i] = w["/Parent"]
        b = io.BytesIO()
        p.save(b)
    rows = client.post("/api/pdf/fields", files={"file": ("m.pdf", b.getvalue())}).json()["fields"]
    assert [r["options"] for r in rows if r["type"] == "ComboBox"] == [["Roma", "Milano"]]
    _, out = done(client, start(client, "fill", [b.getvalue()], {"values": json.dumps({"città": "Milano"}), "flatten": "true"}))
    with fitz.open("pdf", out) as d:
        assert "Milano" in d[0].get_text()


@pytest.mark.parametrize("rotation", [0, 90])
def test_annotate(client, rotation):
    marks = [{"page": 1, "type": "highlight", "box": [0, 0, 1, 1]}, {"page": 1, "type": "rect", "box": [.1, .1, .3, .3], "color": "#ff0000"},
             {"page": 1, "type": "text", "box": [.1, .4, .6, .5], "text": "ciao", "color": "#000000"},
             {"page": 1, "type": "note", "points": [[.5, .5]], "text": "nota"}, {"page": 1, "type": "arrow", "points": [[.1, .1], [.5, .5]]},
             {"page": 0, "type": "ink", "points": [[.1, .1], [.2, .2], [.3, .1]]}]
    src = pdf("parola", "fine", rotation=rotation)
    _, out = done(client, start(client, "annotate", [src], {"marks": json.dumps(marks)}))
    with fitz.open("pdf", out) as d:
        assert [a.type[1] for a in d[0].annots()] == ["Highlight", "Square", "FreeText", "Text", "Line"]
        assert [a.type[1] for a in d[1].annots()] == ["Ink"]
    _, out = done(client, start(client, "annotate", [src], {"marks": json.dumps(marks), "flatten": "true"}))
    with fitz.open("pdf", out) as d:
        assert not list(d[0].annots()) and "ciao" in d[0].get_text()
    assert "pagina 9" in failed(client, start(client, "annotate", [src], {"marks": json.dumps([{**marks[1], "page": 9}])}))


# ------------------------------------------------------------------------------------ immagini e scansioni
def test_images_to_pdf(client):
    im = Image.new("RGB", (300, 100), (0, 0, 200))
    exif = im.getexif()
    exif[0x0112] = 6  # foto del telefono girata: va raddrizzata
    b = io.BytesIO()
    im.save(b, "JPEG", exif=exif)
    r = client.post("/api/pdf/images", files=[image(), image("t.jpg", b.getvalue()), ("files", ("x.pdf", pdf("testo")))])
    _, out = done(client, r)
    with fitz.open("pdf", out) as d:
        assert d.page_count == 3 and d[0].rect.width > d[0].rect.height and d[1].rect.height > d[1].rect.width
    _, out = done(client, client.post("/api/pdf/images", files=[image()], data={"paper": "a4", "margin": "10"}))
    with fitz.open("pdf", out) as d:
        assert [round(v) for v in d[0].rect[2:]] == [842, 595]
    assert "non leggibile" in failed(client, client.post("/api/pdf/images", files=[image("a.png", b"niente")]))


def test_images_heic(client):
    heif = pytest.importorskip("pi_heif")
    assert heif
    if not shutil.which("heif-enc"):
        pytest.skip("serve heif-enc")
    import subprocess
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as t:
        Path(t, "a.png").write_bytes(png((320, 200)))
        subprocess.run(["heif-enc", "a.png", "-o", "a.heic"], cwd=t, check=True, capture_output=True)
        data = Path(t, "a.heic").read_bytes()
    _, out = done(client, client.post("/api/pdf/images", files=[image("a.heic", data)]))
    with fitz.open("pdf", out) as d:
        assert d[0].rect.width > d[0].rect.height


@pytest.mark.parametrize("mode", ["color", "gray", "bw"])
def test_scan(client, mode):
    pytest.importorskip("cv2")
    from PIL import ImageDraw
    im = Image.new("RGB", (900, 1200), (60, 60, 60))
    ImageDraw.Draw(im).polygon([(150, 100), (780, 160), (740, 1080), (110, 1000)], fill=(250, 250, 250))
    b = io.BytesIO()
    im.save(b, "JPEG")
    st, out = done(client, client.post("/api/pdf/scan", files=[image("f.jpg", b.getvalue())], data={"mode": mode}))
    assert st["note"] == "1 di 1 raddrizzate"
    with fitz.open("pdf", out) as d:
        px = d[0].get_pixmap(dpi=30, colorspace=fitz.csGRAY).samples
        assert sum(px) / len(px) > 235  # lo sfondo scuro non c'e' piu'


def test_extract_images(client):
    with fitz.open() as d:
        for _ in range(2):  # la stessa immagine su due pagine si estrae una volta
            d.new_page().insert_image(fitz.Rect(50, 50, 250, 130), stream=png())
        src = d.tobytes(garbage=4)
    st, out = done(client, start(client, "extract_images", [src]))
    with zipfile.ZipFile(io.BytesIO(out)) as z:
        assert z.namelist() == ["doc0-p001-001.png"] and st["note"] == "1 immagine" and st["out_name"] == "doc0-immagini.zip"
    assert "immagini da estrarre" in failed(client, start(client, "extract_images", [pdf("solo testo")]))


def test_xournal(client):
    st, out = done(client, start(client, "xournal", [pdf("a", "b")]))
    with zipfile.ZipFile(io.BytesIO(out)) as z:
        xml = gzip.decompress(z.read("doc0.xopp")).decode()
        assert sorted(z.namelist()) == ["doc0.pdf", "doc0.xopp"] and xml.count("<page ") == 2 and 'filename="doc0.pdf"' in xml
    st, out = done(client, start(client, "xournal", [pdf("a")], {"mode": "images", "dpi": "50"}))
    assert st["out_name"] == "doc0.xopp" and "data" not in gzip.decompress(out)[:40].decode() and b"<image " in gzip.decompress(out)


# --------------------------------------------------------------------------------- riparazione, grigi, PDF/A
@gs
def test_repair(client):
    src = pdf("testo salvo", "altra")
    cut = src[:src.rindex(b"xref")]
    assert texts(done(client, start(client, "repair", [cut]))[1]) == ["testo salvo", "altra"]
    assert "troppo danneggiato" in failed(client, start(client, "repair", [b"%PDF-1.7\nniente di buono"]))


@gs
def test_compress_gray(client):
    with fitz.open() as d:
        d.new_page().insert_image(fitz.Rect(50, 50, 250, 130), stream=png())
        src = d.tobytes()
    _, out = done(client, start(client, "compress", [src], {"gray": "true"}))
    with fitz.open("pdf", out) as d:
        p = d[0].get_pixmap(dpi=36).samples
        assert all(abs(p[i] - p[i + 1]) < 4 and abs(p[i] - p[i + 2]) < 4 for i in range(0, len(p), 3))


@ocrmypdf
def test_pdfa(client):
    _, out = done(client, start(client, "pdfa", [pdf("archivio")]))
    with fitz.open("pdf", out) as d:
        assert "pdfaid:part" in d.xref_stream(d.xref_xml_metadata()).decode() if hasattr(d, "xref_xml_metadata") and d.xref_xml_metadata() \
            else "pdfaid" in d.get_xml_metadata()
        assert "archivio" in d[0].get_text()


@qpdf
def test_slightly_damaged_pdf(client):
    """qpdf esce con 3 quando riesce ma con avvisi: il risultato e' buono."""
    src = pdf("uno", "due")
    bad = src[:src.rindex(b"startxref")] + b"startxref\n7\n%%EOF\n"
    for tool, opts in (("extract", {"pages": "2"}), ("organize", {"order": "2"})):
        assert texts(done(client, start(client, tool, [bad], opts))[1]) == ["due"]


def test_page_loop(client):
    from fuzz import pdf_page_loop
    assert failed(client, start(client, "nup", [pdf_page_loop()])) == "PDF danneggiato o non leggibile"


@pytest.mark.skipif(not shutil.which("pdftoppm"), reason="serve Poppler")
def test_huge_pages_become_smaller_images(tmp_path):
    """Una tavola di 5 metri a 300 DPI sarebbe da 3,6 miliardi di pixel: la risoluzione cala solo per quella pagina."""
    import asyncio
    from types import SimpleNamespace

    from converter import tools
    src = tmp_path / "tavola.pdf"
    with fitz.open() as d:
        for size in (200, 200, 14400, 200):
            d.new_page(width=size, height=size)
        d.save(src)
    job = SimpleNamespace(options={"dpi": "300"}, target="png", note="")
    wd = tmp_path / "w"
    wd.mkdir()
    out = asyncio.run(tools.pdf_to_images(job, src, "png", wd))
    with zipfile.ZipFile(out) as z:
        assert z.namelist() == [f"pagina-{n}.png" for n in range(1, 5)]
        Image.MAX_IMAGE_PIXELS = None
        sizes = [Image.open(io.BytesIO(z.read(n))).size[0] for n in z.namelist()]
    assert sizes[0] == sizes[1] == sizes[3] == 834 and 9000 < sizes[2] <= 10001, sizes
    assert job.note == "1 pagina molto grande: risoluzione ridotta"
