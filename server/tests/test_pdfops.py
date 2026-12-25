"""Strumenti presi da Plico (oscura, firma, confronta), informazioni e miniature: opzioni, API e risultati veri."""
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from converter import pdftools, runner
from converter.app import create_app
from converter.config import Settings
from converter.graph import Graph
from converter.pdftools import OptionError

from test_api import upper, wait

fitz = pytest.importorskip("pymupdf")
Image = pytest.importorskip("PIL.Image")
TOOLS = {t.name: t for t in pdftools.TOOLS}


def pdf(*texts, rotation=0) -> bytes:
    with fitz.open() as d:
        for t in texts:
            p = d.new_page(width=595, height=842)
            p.insert_text((72, 120), t, fontsize=14)
            p.set_rotation(rotation)
        return d.tobytes()


def png(size=(200, 80), color=(200, 0, 0)) -> bytes:
    b = io.BytesIO()
    Image.new("RGB", size, color).save(b, "PNG")
    return b.getvalue()


@pytest.fixture
def client(tmp_path):
    g = Graph()
    g.add("txt", "md", upper, "Upper")
    g.rebuild()
    tools = {n: TOOLS[n] for n in ("redact", "sign", "compare")}
    with TestClient(create_app(Settings(work_dir=tmp_path, previews=False), g, tools)) as c:
        yield c


def start(client, tool, pdfs, data=None, extra=(), **kw):
    files = [("files", (f"doc{i}.pdf", b)) for i, b in enumerate(pdfs)] + list(extra)
    return client.post(f"/api/pdf/{tool}", files=files, data=data or {}, **kw)


def done(client, r):
    assert r.status_code == 201, r.text
    st = wait(client, r.json()["id"], timeout=60)
    assert st["state"] == "done", st
    return st, client.get(f"/api/jobs/{st['id']}/download").content


# ---------------------------------------------------------------------------------------------------- opzioni
def test_options():
    base = TOOLS["redact"].parse({"terms": "Rossi"})
    assert base["clean_metadata"] is True and base["areas"] == [] and base["email"] is False
    assert TOOLS["redact"].parse({"iban": "true", "clean_metadata": ""})["clean_metadata"] is False
    assert TOOLS["compare"].parse({}) == {"dpi": 72} and TOOLS["compare"].parse({"dpi": "100"}) == {"dpi": 100}
    ok = json.dumps([{"page": 2, "box": [0, 0, 0.5, 1]}])
    assert TOOLS["redact"].parse({"areas": ok})["areas"] == [{"page": 2, "box": [0, 0, 0.5, 1]}]
    bad = [("redact", {}), ("redact", {"terms": " ; \n"}), ("redact", {"regex": "("}), ("redact", {"terms": "x" * 20001}),
           ("compare", {"dpi": "9999"}), ("compare", {"dpi": "72.5"}), ("compare", {"dpi": "nan"}),
           ("sign", {"area": json.dumps([{"page": 1, "box": [0, 0, 1, 1]}] * 2)})]
    bad += [("redact", {"areas": a}) for a in ("x", "{}", "[1]", '[{"page": 1, "box": [0, 0, 1]}]', '[{"page": -1, "box": [0,0,1,1]}]',
                                             '[{"page": 1, "box": [0, 0, 2, 1]}]', '[{"page": 1, "box": [0, 0, NaN, 1]}]',
                                             '[{"page": true, "box": [0, 0, 1, 1]}]', '[{"page": 1, "box": [0, 0, 0, 1]}]')]
    for tool, form in bad:
        with pytest.raises(OptionError):
            TOOLS[tool].parse(form)


# --------------------------------------------------------------------------------------------------- oscuramento
def test_redact_removes_the_text(client):
    src = pdf("Mario Rossi mario@example.com IT60X0542811101000000123456 resto", "seconda pagina")
    st, out = done(client, start(client, "redact", [src], {"terms": "Rossi", "email": "true", "iban": "true"}))
    assert st["note"] == "3 punti oscurati" and st["out_name"] == "doc0-oscurato.pdf"
    with fitz.open("pdf", out) as d:
        text = d[0].get_text()
        assert "Mario" in text and "resto" in text and "seconda" in d[1].get_text()
        raw = b"".join(d.xref_stream(x) or b"" for x in range(1, d.xref_length()) if d.xref_is_stream(x))
        for secret in ("Rossi", "example", "IT60"):
            assert secret not in text and secret.encode() not in out and secret.encode() not in raw


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_redact_area_as_seen(client, rotation):
    """La zona disegnata e' quella che si vede, anche sulle pagine ruotate."""
    src = pdf("SEGRETO", rotation=rotation)
    with fitz.open("pdf", src) as d:
        r = d[0].search_for("SEGRETO")[0] * d[0].rotation_matrix
        w, h = d[0].rect.width, d[0].rect.height
        box = [r.x0 / w, r.y0 / h, r.x1 / w, r.y1 / h]
    _, out = done(client, start(client, "redact", [src], {"areas": json.dumps([{"page": 1, "box": box}])}))
    with fitz.open("pdf", out) as d:
        assert "SEGRETO" not in d[0].get_text()


def test_redact_keeps_the_layout(client):
    """Le parole che restano non si spostano: con PyMuPDF 2.2 quelle dopo un pezzo tolto slittavano di una lettera."""
    with fitz.open() as d:
        page = d.new_page(width=595, height=842)
        page.insert_text((72, 50), "x", fontname="helv")
        x = d.get_new_xref()
        d.update_object(x, "<<>>")
        d.update_stream(x, b"BT /helv 12 Tf 72 700 Td [(uno)-378(util)10(e)-378(due)-378(tre)]TJ ET")
        page.set_contents(x)
        src = d.tobytes()
    _, out = done(client, start(client, "redact", [src], {"terms": "il"}))
    with fitz.open("pdf", src) as a, fitz.open("pdf", out) as b:
        before, after = ({w[4]: w[0] for w in doc[0].get_text("words")} for doc in (a, b))
        assert not b[0].search_for("il")
    assert all(abs(before[w] - after[w]) < 0.5 for w in ("uno", "due", "tre")), (before, after)


def test_redact_warns_when_nothing_is_found(client):
    r = start(client, "redact", [pdf("niente")], {"terms": "assente"}, headers={"accept-language": "en"})
    st = wait(client, r.json()["id"], timeout=60)
    assert st["note"].startswith("ATTENZIONE")
    en = client.get(f"/api/jobs/{st['id']}", headers={"accept-language": "en"}).json()
    assert en["note"].startswith("WARNING") and en["out_name"] == "doc0-redacted.pdf"


def test_page_out_of_range(client):
    r = start(client, "redact", [pdf("uno")], {"areas": '[{"page": 5, "box": [0, 0, 1, 1]}]'})
    st = wait(client, r.json()["id"], timeout=60)
    assert st["state"] == "error" and st["error"] == "il PDF ha 1 pagine: non c'è la pagina 5"


# --------------------------------------------------------------------------------------------------------- firma
def test_sign(client):
    src = pdf("uno", "due")
    st, out = done(client, start(client, "sign", [src], extra=[("image", ("f.png", png()))]))
    assert st["note"] == "firma a pagina 2"
    with fitz.open("pdf", out) as d:
        assert not d[0].get_images() and len(d[1].get_images()) == 1
    area = json.dumps([{"page": 1, "box": [0.1, 0.1, 0.5, 0.2]}])
    _, out = done(client, start(client, "sign", [src], {"area": area}, extra=[("image", ("f.png", png()))]))
    with fitz.open("pdf", out) as d:
        r = d[0].get_image_rects(d[0].get_images()[0][0])[0]
        assert fitz.Rect(59, 84, 298, 169).contains(r)


def test_sign_needs_a_good_image(client):
    r = start(client, "sign", [pdf("uno")])
    assert r.status_code == 400 and "Immagine della firma" in r.json()["detail"]
    r = start(client, "sign", [pdf("uno")], extra=[("image", ("f.png", b"non un'immagine"))])
    assert wait(client, r.json()["id"], timeout=60)["error"] == "immagine della firma non leggibile"


# ----------------------------------------------------------------------------------------------------- confronto
def test_compare(client):
    st, out = done(client, start(client, "compare", [pdf("gatto nero", "uguale"), pdf("gatto bianco", "uguale", "nuova")]))
    assert st["note"] == "2 pagine diverse" and "once" not in st
    with fitz.open("pdf", out) as d:
        cover = d[0].get_text()
        assert d.page_count == 3 and "nero" in cover and "bianco" in cover and "doc0.pdf" in cover and "doc1.pdf" in cover
    st, _ = done(client, start(client, "compare", [pdf("x"), pdf("x")]))
    assert st["note"] == "i due PDF sono uguali"
    assert start(client, "compare", [pdf("x")]).status_code == 400


# ------------------------------------------------------------------------------------------------ dati riservati
def test_sensitive_jobs_leave_nothing(client, tmp_path):
    r = start(client, "redact", [pdf("Rossi")], {"terms": "Rossi"})
    jid = r.json()["id"]
    assert r.json()["once"] is True and "Rossi" not in r.text
    wait(client, jid, timeout=60)
    d = tmp_path / "jobs" / jid
    assert d.exists() and not (d / "job.json").exists() and not list(d.glob("input-*"))
    assert client.get(f"/api/jobs/{jid}/download").status_code == 200
    assert not d.exists() and client.get(f"/api/jobs/{jid}/download").status_code == 404
    # scaricato dentro uno ZIP
    jid = start(client, "sign", [pdf("a")], extra=[("image", ("f.png", png()))]).json()["id"]
    wait(client, jid, timeout=60)
    assert client.post("/api/jobs/zip", data={"ids": jid}).status_code == 200
    assert not (tmp_path / "jobs" / jid).exists()


def test_sensitive_jobs_expire_early(client):
    jid = start(client, "redact", [pdf("Rossi")], {"terms": "Rossi"}).json()["id"]
    end = wait(client, jid, timeout=60)["finished"]
    m = client.app.state.manager
    assert m.cleanup(end + 3000) == 0 and m.cleanup(end + 3700) == 1


def test_secrets_are_not_in_the_arguments(client, monkeypatch):
    seen = []
    real = pdftools.run

    async def spy(cmd, **kw):
        seen.append((cmd, kw))
        return await real(cmd, **kw)
    monkeypatch.setattr(pdftools, "run", spy)
    done(client, start(client, "redact", [pdf("Rossi")], {"terms": "Rossi"}))
    assert "Rossi" not in str(seen[0][0]) and seen[0][1]["limit_memory"] is True


# ------------------------------------------------------------------------------------- informazioni e miniature
def test_info_and_thumbs(client, tmp_path):
    f = {"file": ("a.pdf", pdf("uno", "due", "tre"))}
    assert client.post("/api/pdf/info", files=f).json()["pages"] == 3
    r = client.post("/api/pdf/thumbs", files=f, data={"first": 2, "count": 1, "width": 100}).json()
    assert r["total"] == 3 and [p["page"] for p in r["pages"]] == [2]
    assert r["pages"][0]["img"].startswith("data:image/jpeg;base64,")
    assert client.post("/api/pdf/thumbs", files=f, data={"first": 9}).status_code == 400
    assert client.post("/api/pdf/thumbs", files=f, data={"width": 99999}).status_code == 422
    r = client.post("/api/pdf/info", files={"file": ("a.pdf", b"non un PDF")})
    assert r.status_code == 400 and str(tmp_path) not in r.text
    assert not list(tmp_path.glob("quick-*")) and client.get("/healthz").json()["jobs"] == 0


def test_locked_pdf(client):
    with fitz.open("pdf", pdf("x")) as d:
        locked = d.tobytes(encryption=fitz.PDF_ENCRYPT_AES_256, user_pw="a", owner_pw="b")
    assert client.post("/api/pdf/info", files={"file": ("a.pdf", locked)}).json()["encrypted"] is True
    assert client.post("/api/pdf/thumbs", files={"file": ("a.pdf", locked)}).status_code == 400
    st = wait(client, start(client, "redact", [locked], {"terms": "x"}).json()["id"], timeout=60)
    assert "protetto da password" in st["error"]


@pytest.mark.skipif(not runner._PRLIMIT, reason="serve prlimit (Linux)")
def test_out_of_memory_stops_only_that_job(client, monkeypatch):
    with fitz.open() as d:  # a 200 DPI ogni pagina sono 50 milioni di pixel, 150 MB
        d.new_page(width=3000, height=3000)
        big = d.tobytes()
    monkeypatch.setattr(runner, "MEMORY_LIMIT", 200 * 1024 * 1024)
    st = wait(client, start(client, "compare", [big, big], {"dpi": "200"}).json()["id"], timeout=60)
    assert st["state"] == "error" and "ha superato la memoria massima" in st["error"], st
    monkeypatch.setattr(runner, "MEMORY_LIMIT", 0)
    done(client, start(client, "redact", [pdf("Rossi")], {"terms": "Rossi"}))


def test_unexpected_errors_do_not_quote_the_document(tmp_path):
    req = {"op": "redact", "inputs": [str(tmp_path / "x.pdf")], "out": "", "result": str(tmp_path / "r.json"),
           "opts": {"regex": "(SEGRETO"}}
    (tmp_path / "x.pdf").write_bytes(pdf("x"))
    p = subprocess.run([sys.executable, str(Path(pdftools.__file__).with_name("pdfops.py"))], input=json.dumps(req),
                       capture_output=True, text=True)
    assert p.returncode == 1 and "SEGRETO" not in p.stdout + p.stderr
