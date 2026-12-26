"""Catene di strumenti, cartella magica in Nextcloud e compatibilita' con Plico (vecchi indirizzi, chiavi, catene)."""
import asyncio
import hashlib
import io
import json
import re
import shutil
import threading
import time
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from fastapi.testclient import TestClient

from converter import chains, pdftools, plico
from converter.app import create_app
from converter.config import Settings
from converter.graph import Graph, default_graph

from test_api import upper, wait
from test_pdfops import pdf, png

fitz = pytest.importorskip("pymupdf")
pikepdf = pytest.importorskip("pikepdf")
qpdf = pytest.mark.skipif(not shutil.which("qpdf"), reason="serve qpdf")
gs = pytest.mark.skipif(not shutil.which("gs"), reason="serve Ghostscript")
TOOLS = {t.name: t for t in pdftools.TOOLS}
XRW = {"X-Requested-With": "converter"}
STAMP = {"tool": "stamp", "options": {"footer": "Pagina {n}"}}


async def text_to_pdf(job, inp, ext, wd):
    with fitz.open() as d:
        d.new_page().insert_text((72, 72), inp.read_text())
        d.save(wd / "out.pdf")
    return wd / "out.pdf"


async def pdf_to_text(job, inp, ext, wd):
    with fitz.open(inp, filetype="pdf") as d:
        (wd / "out.txt").write_text("|".join(" ".join(p.get_text().split()) for p in d))
    return wd / "out.txt"


def graph():
    g = Graph()
    g.add("txt", "md", upper, "Upper")
    g.add("txt", "pdf", text_to_pdf, "Finto")
    g.add("pdf", "txt", pdf_to_text, "Finto", source_only=True)
    g.rebuild()
    return g


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(work_dir=tmp_path, admin_login=False), graph(), TOOLS)) as c:
        yield c


def run(client, files, **data):
    data = {k: json.dumps(v) if isinstance(v, list) else v for k, v in data.items()}
    r = client.post("/api/pdf/chain", data=data, files=[("files", f) for f in files])
    assert r.status_code == 201, r.text
    st = wait(client, r.json()["id"], 60)
    return st, client.get(f"/api/jobs/{st['id']}/download").content if st["state"] == "done" else b""


def texts(data):
    with fitz.open("pdf", data) as d:
        return [" ".join(p.get_text().split()) for p in d]


# ---------------------------------------------------------------------------------------------------- controlli
@pytest.mark.parametrize("steps, message", [
    ("{", "catena non valida"), ([], "catena non valida"), ([1], "catena non valida"), ([{"tool": "compress", "options": 3}], "catena non valida"),
    ([{"tool": "sign"}], "non disponibile nelle catene: sign"), ([{"tool": "chain"}], "non disponibile"), ([{}], "non disponibile"),
    ([{"tool": "rotate", "options": {"angle": "45"}}], "valore non valido"), ([{"tool": "protect"}], "manca"),
    ([{"tool": "rotate", "options": {"gradi": 90}}], "opzione sconosciuta: gradi"),
    ([{"tool": "convert", "target": "txt"}, {"tool": "repair"}], "solo l'ultimo"),
    ([{"tool": "repair"}, {"tool": "convert", "target": "mp3"}], "Non so convertire .pdf in .mp3"),
    ([{"tool": "convert", "target": "boh"}], "Non so convertire"), ([{"tool": "repair"}] * 13, "troppi passaggi"),
])
def test_bad_chains(steps, message):
    with pytest.raises(chains.ChainError, match=re.escape(message)):
        chains.check_steps(steps, TOOLS, graph())


def test_steps_are_cleaned():
    out = chains.check_steps([{"tool": "compress", "options": {"gray": True, "level": None}, "x": 1}, {"tool": "convert", "target": ".TXT"}], TOOLS, graph())
    assert out == [{"tool": "compress", "options": {"gray": "true"}}, {"tool": "convert", "target": "txt", "options": {}}]


def test_every_chainable_tool_gives_one_pdf():
    for n in chains.CHAINABLE:
        t = TOOLS[n]
        assert t.min_files == 1 and t.out == "pdf" and t.accept == ("pdf",) and not any(o.get("required") for o in t.file_options), n


# --------------------------------------------------------------------------------------------------- esecuzione
@qpdf
def test_chain_runs_every_step(client):
    st, data = run(client, [("Bozza.pdf", pdf("uno", "due", "tre"))], steps=[{"tool": "extract", "options": {"pages": "2-3"}}, STAMP,
                                                                            {"tool": "metadata", "options": {"title": "Finale"}}])
    assert st["state"] == "done", st
    assert st["out_name"] == "Bozza-elaborato.pdf" and texts(data) == ["due Pagina 1", "tre Pagina 2"]
    with fitz.open("pdf", data) as d:
        assert d.metadata["title"] == "Finale"


def test_other_formats_become_pdf_first_and_the_last_step_can_convert(client):
    st, data = run(client, [("nota.txt", b"ciao")], steps=[STAMP, {"tool": "convert", "target": "txt"}])
    assert st["state"] == "done", st
    assert st["out_name"] == "nota-elaborato.txt" and data == b"ciao Pagina 1"
    st, data = run(client, [("nota.txt", b"ciao")], steps=[{"tool": "convert", "target": "md"}])
    assert st["out_name"] == "nota.md" and data == b"CIAO"
    st, data = run(client, [("a.pdf", pdf("uno"))], steps=[{"tool": "convert", "target": "pdf"}])
    assert st["state"] == "done" and texts(data) == ["uno"]
    r = client.post("/api/pdf/chain", data={"steps": json.dumps([STAMP])}, files={"files": ("a.xyz", b"x")}, headers={"Accept-Language": "en"})
    assert r.status_code == 400 and r.json()["detail"] == "Cannot convert .xyz to .pdf"


def test_several_files_give_a_zip(client):
    st, data = run(client, [("a.pdf", pdf("uno")), ("a.pdf", pdf("due")), ("b.txt", b"tre")], steps=[STAMP])
    assert st["state"] == "done" and st["out_name"] == "risultati.zip"
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert sorted(z.namelist()) == ["a (2).pdf", "a.pdf", "b.pdf"]
        assert texts(z.read("a (2).pdf")) == ["due Pagina 1"]


def test_errors_say_which_file_and_hide_paths(client):
    st, _ = run(client, [("a.pdf", pdf("uno")), ("rotto.pdf", b"%PDF-1.4 niente")], steps=[STAMP])
    assert st["state"] == "error" and st["error"].startswith("rotto.pdf: ") and "/" not in st["error"]


def test_sensitive_chain_leaves_nothing(client, tmp_path):
    st, data = run(client, [("a.pdf", pdf("uno"))], steps=[STAMP, {"tool": "protect", "options": {"password": "segreta1"}}])
    assert st["state"] == "done" and st["once"] is True
    with fitz.open("pdf", data) as d:
        assert d.needs_pass and d.authenticate("segreta1")
    assert client.get(f"/api/jobs/{st['id']}").status_code == 404
    assert not any(b"segreta1" in f.read_bytes() for f in tmp_path.rglob("*") if f.is_file())


def test_redaction_warning_survives(client):
    st, _ = run(client, [("a.pdf", pdf("uno")), ("b.pdf", pdf("due"))], steps=[{"tool": "redact", "options": {"terms": "niente"}}])
    assert st["note"].startswith("ATTENZIONE")


# ----------------------------------------------------------------------------------------------- catene salvate
def test_saved_chains(client, tmp_path):
    first = client.get("/api/pdf/chains").json()["chains"]
    assert [c["name"] for c in first][0] == "Comprimi e numera"
    assert client.get("/api/pdf/chains", headers={"Accept-Language": "en"}).json()["chains"][0]["name"] == "Compress and number"
    body = {"name": " Da/spedire ", "steps": [STAMP, {"tool": "protect", "options": {"password": "segreta1"}}]}
    assert client.post("/admin/api/chains", json=body).status_code == 403  # senza intestazione
    c = client.post("/admin/api/chains", json=body, headers=XRW).json()
    assert c["name"] == "Da spedire" and c["steps"][1]["options"] == {"password": chains.HIDDEN} and c["magic"] is False
    assert client.post("/admin/api/chains", json=body, headers=XRW).status_code == 400  # stesso nome
    file = tmp_path / "data" / "chains.json"
    assert file.stat().st_mode & 0o777 == 0o600
    st, data = run(client, [("a.pdf", pdf("uno"))], chain="da spedire")
    with fitz.open("pdf", data) as d:
        assert d.authenticate("segreta1")
    # modifica con la password nascosta e i passaggi in un altro ordine: resta quella di prima
    steps = [c["steps"][1], {"tool": "unlock", "options": {}}]
    r = client.put(f"/admin/api/chains/{c['id']}", json={"steps": steps, "magic": True}, headers=XRW)
    assert r.status_code == 200 and r.json()["magic"] is True
    saved = next(x for x in json.loads(file.read_text())["chains"] if x["id"] == c["id"])
    assert saved["steps"][0]["options"]["password"] == "segreta1"
    assert client.delete(f"/admin/api/chains/{c['id']}", headers=XRW).json() == {"ok": True}
    assert client.delete(f"/admin/api/chains/{c['id']}", headers=XRW).status_code == 404
    assert client.post("/api/pdf/chain", data={"chain": c["id"]}, files={"files": ("a.pdf", pdf("uno"))}).status_code == 404


def test_admin_chains_need_the_password(tmp_path):
    with TestClient(create_app(Settings(work_dir=tmp_path, admin_password="x"), graph(), TOOLS)) as c:
        assert c.get("/admin/api/chains").status_code == 401
        assert c.post("/admin/api/chains", json={}, headers=XRW).status_code == 401


# -------------------------------------------------------------------------------------- vecchi indirizzi di Plico
def old(client, op, data=None, files=None, **kw):
    return client.post(f"/api/{op}", data=data or {}, files=files or {"file": ("Atto.pdf", pdf("uno", "due", "tre"))}, **kw)


@qpdf
def test_plico_endpoints_answer_with_the_file(client, tmp_path):
    r = old(client, "organize", {"pages": "[[2,0],[0,90]]"})
    assert r.status_code == 200 and texts(r.content) == ["tre", "uno"] and "Atto-modificato.pdf" in r.headers["content-disposition"]
    assert r.headers["content-type"] == "application/pdf" and r.headers["deprecation"] == "true"
    assert texts(old(client, "split", {"ranges": "1,3", "merge_out": "true"}).content) == ["uno", "tre"]
    assert len(zipfile.ZipFile(io.BytesIO(old(client, "split", {"mode": "every", "every": "2"}).content)).namelist()) == 2
    r = client.post("/api/merge", files=[("files", ("a.pdf", pdf("uno"))), ("files", ("b.png", png()))])
    assert r.status_code == 200 and len(texts(r.content)) == 2 and "a-unito.pdf" in r.headers["content-disposition"]
    r = old(client, "stamp", {"numbers": "true", "num_fmt": "Pag. {n} di {tot}", "wm_opacity": "0.2"})
    assert texts(r.content)[1] == "due Pag. 2 di 3"
    r = old(client, "redact", {"terms": "due", "areas": '[{"page": 0, "box": [0, 0, 1, 0.5]}]'})
    assert texts(r.content) == ["", "", "tre"] and r.headers["x-redactions"] == "2"
    locked = old(client, "protect", {"password": "segreta1"}).content
    assert old(client, "unlock", {"password": "no"}, {"file": ("a.pdf", locked)}).status_code == 400
    assert texts(old(client, "unlock", {"password": "segreta1"}, {"file": ("a.pdf", locked)}).content) == ["uno", "due", "tre"]
    r = client.post("/api/compare", files={"file_a": ("a.pdf", pdf("uno")), "file_b": ("b.pdf", pdf("due"))})
    assert r.status_code == 200 and r.headers["x-pages-changed"] == "1" and "confronto-a.pdf" in r.headers["content-disposition"]
    r = old(client, "sign", {"page": "0", "box": "[0.1,0.1,0.4,0.2]"}, {"file": ("a.pdf", pdf("uno")), "image": ("f.png", png())})
    with fitz.open("pdf", r.content) as d:
        assert d[0].get_images()
    r = old(client, "annotate", {"items": '[{"page":1,"type":"note","at":[0.5,0.5],"text":"x"},{"page":0,"type":"arrow","from":[0,0],"to":[1,1]}]'})
    with fitz.open("pdf", r.content) as d:
        assert [len(list(p.annots())) for p in d] == [1, 1, 0]
    r = old(client, "extract", {"kind": "text", "pages": "2-3"})
    assert r.text == "due|tre" and r.headers["content-type"].startswith("text/plain")
    assert not list((tmp_path / "jobs").iterdir())  # come in Plico, sul server non resta niente


def test_plico_small_endpoints(client):
    assert old(client, "info").json()["pages"] == 3
    t = old(client, "thumbs", {"pages": "3,1", "width": "60"}).json()["pages"]
    assert [p["i"] for p in t] == [0, 2] and t[0]["img"].startswith("data:image/jpeg") and t[0]["rot"] == 0
    assert old(client, "forms").json() == {"fields": []}
    f = client.get("/api/features").json()
    assert f["office"] is False and f["magic_folder"] is False


@qpdf
def test_plico_chain(client):
    steps = [{"op": "rotate", "angle": 90}, {"op": "stamp", "footer": "{n}/{tot}"}]
    r = client.post("/api/chain", data={"steps": json.dumps(steps)}, files=[("files", ("a.pdf", pdf("uno")))])
    assert r.status_code == 200 and texts(r.content) == ["uno 1/1"] and "a-elaborato.pdf" in r.headers["content-disposition"]
    r = client.post("/api/chain", data={"steps": json.dumps(steps)}, files=[("files", ("a.pdf", pdf("uno"))), ("files", ("b.pdf", pdf("due")))])
    assert r.headers["content-type"] == "application/zip"
    assert client.get("/api/chains").json()["chains"][0]["steps"][0]["op"] == "compress"


def test_plico_errors(client):
    for op, data in (("organize", {"pages": "boh"}), ("rotate", {"angle": "45"}), ("split", {}), ("annotate", {"items": "[{}]"}), ("pdf2img", {"format": "gif"}),
                     ("chain", {"steps": "[{\"op\": \"sign\"}]"}), ("stamp", {"wm_size": "x"}), ("sign", {"box": "{}"}), ("fill", {"values": "[]"})):
        r = old(client, op, data)
        assert r.status_code == 400 and isinstance(r.json()["detail"], str), op
    assert client.post("/api/merge", data={"x": "1"}).status_code == 400
    assert old(client, "boh").status_code in (404, 405)


def test_plico_api_can_be_switched_off(tmp_path):
    with TestClient(create_app(Settings(work_dir=tmp_path, plico_api=False), graph(), TOOLS)) as c:
        assert old(c, "info").status_code == 404
    assert Settings.from_env({"PLICO_API": "false"}).plico_api is False


def test_import_from_plico(tmp_path):
    data = tmp_path / "data" / "plico"
    data.mkdir(parents=True)
    key = "plico_" + "a" * 43
    rec = {"name": "Script", "hash": hashlib.sha256(key.encode()).hexdigest(), "prefix": key[:10], "perms": ["info", "chain", "rotate"], "created": 1, "last_used": None}
    (data / "apikeys.json").write_text(json.dumps({"keys": {"k1": rec}}))
    (data / "chains.json").write_text(json.dumps({"chains": [
        {"id": "1", "name": "Mia", "magic": True, "steps": [{"op": "pages", "mode": "resize", "paper": "a5"}, {"op": "protect", "password": "p1"}]},
        {"id": "2", "name": "Comprimi e numera", "magic": False, "steps": [{"op": "compress"}]}, {"id": "3", "name": "Strana", "steps": [{"op": "boh"}]}]}))
    settings = Settings(work_dir=tmp_path, admin_login=False, require_key=True)
    for _ in range(2):  # al secondo avvio non si ripete
        with TestClient(create_app(settings, graph(), TOOLS)) as c:
            names = [x["name"] for x in c.get("/admin/api/chains").json()["chains"]]
            assert names.count("Mia") == 1 and names.count("Comprimi e numera") == 1 and "Strana" not in names
            keys = c.get("/admin/api/keys").json()["keys"]
            assert len(keys) == 1 and keys[0]["perms"] == [] and keys[0]["plico"] == ["info", "chain", "rotate"]
            h = {"apikey": key}
            assert old(c, "info", headers=h).status_code == 200
            assert old(c, "compress", headers=h).status_code == 403
            assert c.get("/api/chains", headers=h).status_code == 200
            assert c.get("/api/pdf", headers=h).status_code == 403  # gli indirizzi nuovi vogliono i permessi nuovi
            assert c.post("/api/pdf/rotate", files={"files": ("a.pdf", pdf("uno"))}, headers=h).status_code == 403
            r = old(c, "chain", {"steps": '[{"op": "compress"}]'}, {"files": ("a.pdf", pdf("uno"))}, headers=h)
            assert r.status_code == 403 and "compress" in r.json()["detail"]
            c.cookies.clear()
            assert old(c, "info").status_code == 401
    assert sorted(p.name for p in data.iterdir()) == ["apikeys.json.imported", "chains.json.imported"]


@pytest.mark.parametrize("op, given, tool, want", [
    ("nup", {"mode": "booklet", "gap_mm": 50}, "nup", {"layout": "booklet", "gap": "30"}), ("nup", {"n": 4}, "nup", {"layout": "4"}),
    ("rotate", {"angle": -90, "pages": "5-3"}, "rotate", {"angle": "270", "pages": "3-5"}),
    ("stamp", {"wm_opacity": 0.35, "wm_image_scale": 0.5}, "stamp", {"wm_opacity": "35", "logo_scale": "50"}),
    ("img2pdf", {"page": "a4", "margin": "72"}, "images", {"paper": "a4", "margin": "25.4"}),
    ("redact", {"presets": "email, iban", "areas": []}, "redact", {"email": "true", "iban": "true", "cf": "", "areas": "[]"}),
])
def test_translate(op, given, tool, want):
    name, opts = plico.translate(op, given)
    assert name == tool and {k: opts[k] for k in want} == want
    if op != "redact":
        TOOLS[tool].parse(opts)


# ------------------------------------------------------------------------------------------------ cartella magica
class Cloud(BaseHTTPRequestHandler):
    """Un Nextcloud finto: file in memoria, solo i metodi WebDAV che servono."""
    tree: dict = {}
    refuse: set = set()

    def log_message(self, *a):
        pass

    def reply(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def path_of(self, url):
        return urllib.parse.unquote(urllib.parse.urlparse(url).path).split("/files/ema/", 1)[-1].strip("/")

    def handle_any(self):
        p, t = self.path_of(self.path), self.tree
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.command in self.refuse:
            return self.reply(423)
        if self.command == "MKCOL":
            if p in t:
                return self.reply(405)
            if "/" in p and p.rsplit("/", 1)[0] not in t:
                return self.reply(409)
            t[p] = None
            return self.reply(201)
        if self.command == "PROPFIND":
            rows = [p, *(k for k in t if k.rpartition("/")[0] == p)]
            xml = "".join(f"<d:response><d:href>/remote.php/dav/files/ema/{urllib.parse.quote(k)}{'/' if t[k] is None else ''}</d:href><d:propstat><d:prop>"
                          f"<d:resourcetype>{'<d:collection/>' if t[k] is None else ''}</d:resourcetype><d:getcontentlength>{len(t[k] or b'')}</d:getcontentlength>"
                          "</d:prop></d:propstat></d:response>" for k in rows)
            return self.reply(207, f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">{xml}</d:multistatus>'.encode())
        if self.command == "GET":
            return self.reply(200, t[p])
        if self.command == "PUT":
            t[p] = body
            return self.reply(201)
        if self.command == "MOVE":
            t[self.path_of(self.headers["Destination"])] = t.pop(p)
            return self.reply(201)

    do_GET = do_PUT = do_MOVE = do_MKCOL = do_PROPFIND = handle_any


@pytest.fixture
def cloud():
    Cloud.tree, Cloud.refuse = {}, set()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Cloud)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield Cloud, f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def magic_app(tmp_path, url, **kw):
    return create_app(Settings(work_dir=tmp_path, admin_login=False, nextcloud_url=url, nextcloud_user="ema", nextcloud_password="pw",
                               magic_dir="Strumenti/Città", magic_poll=3600, **kw), graph(), TOOLS)


def until(fn, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        if fn():
            return
        time.sleep(0.05)
    raise AssertionError("tempo scaduto")


def test_magic_folder(tmp_path, cloud):
    srv, url = cloud
    root = "Strumenti/Città"
    store = chains.ChainStore(tmp_path, TOOLS, graph())
    (tmp_path / "data").mkdir()
    store.file = tmp_path / "data" / "chains.json"
    store.create("Timbra", [STAMP], True)
    store.create("In MD", [{"tool": "convert", "target": "md"}], True)
    srv.tree.update({"Strumenti": None, root: None, f"{root}/Timbra": None, f"{root}/In MD": None, f"{root}/Timbra/Fatti": None,
                     f"{root}/Timbra/Fatti/Atto n° 1.pdf": b"vecchio", f"{root}/Timbra/Atto n° 1.pdf": pdf("uno"), f"{root}/Timbra/nota.txt": b"due",
                     f"{root}/Timbra/rotto.pdf": b"%PDF niente", f"{root}/Timbra/.nascosto.pdf": b"x", f"{root}/In MD/lista.v2.txt": b"tre"})
    with TestClient(magic_app(tmp_path, url)) as c:
        until(lambda: c.get("/admin/api/chains").json()["magic"]["stats"]["last_run"])
        m = c.get("/admin/api/chains").json()["magic"]
        assert m["stats"]["processed"] == 3 and m["stats"]["errors"] == 1 and m["stats"]["last_error"] is None and "password" not in m
        assert c.get("/healthz").json()["jobs"] == 0
    t = srv.tree
    assert t[f"{root}/Timbra/Fatti/Atto n° 1.pdf"] == b"vecchio" and texts(t[f"{root}/Timbra/Fatti/Atto n° 1 (2).pdf"]) == ["uno Pagina 1"]
    assert texts(t[f"{root}/Timbra/Fatti/nota.pdf"]) == ["due Pagina 1"] and t[f"{root}/Timbra/Originali/nota.txt"] == b"due"
    assert t[f"{root}/In MD/Fatti/lista.v2.md"] == b"TRE"
    assert t[f"{root}/Timbra/Errori/rotto.pdf"] == b"%PDF niente" and t[f"{root}/Timbra/Errori/rotto.pdf.txt"].startswith(b"rotto.pdf: ")
    assert f"{root}/Timbra/.nascosto.pdf" in t and f"{root}/Timbra/rotto.pdf" not in t


def test_magic_folder_of_a_chain_with_a_slash_in_its_name(tmp_path, cloud):
    """Le catene predefinite ("Archivio (OCR + PDF/A)") non passano da _name: la "/" non deve finire nel percorso."""
    srv, url = cloud
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "chains.json").write_text(json.dumps({"chains": [
        {"id": "1", "name": "Archivio (OCR + PDF/A)", "steps": [STAMP], "magic": True}]}))
    folder = "Strumenti/Città/Archivio (OCR + PDF A)"
    srv.tree.update({"Strumenti": None, "Strumenti/Città": None, folder: None, f"{folder}/a.txt": b"uno"})
    with TestClient(magic_app(tmp_path, url)) as c:
        until(lambda: c.get("/admin/api/chains").json()["magic"]["stats"]["last_run"])
        stats = c.get("/admin/api/chains").json()["magic"]["stats"]
    assert stats["last_error"] is None and stats["processed"] == 1 and f"{folder}/Fatti/a.pdf" in srv.tree


def test_magic_folder_does_not_repeat_a_file_it_cannot_move(tmp_path, cloud):
    srv, url = cloud
    app = magic_app(tmp_path, url, magic_lang="en")
    with TestClient(app) as c:
        until(lambda: c.get("/admin/api/chains").json()["magic"]["stats"]["last_run"])
        c.post("/admin/api/chains", json={"name": "Timbra", "steps": [STAMP], "magic": True}, headers=XRW)
        srv.tree.update({"Strumenti": None, "Strumenti/Città": None, "Strumenti/Città/Timbra": None, "Strumenti/Città/Timbra/a.txt": b"uno"})
        from converter.magic import MagicFolder  # un giro alla volta, nel ciclo di eventi del servizio
        folder = next(x.cell_contents for r in app.routes if getattr(r, "path", "") == "/admin/api/chains" and "GET" in r.methods
                      for x in r.endpoint.__closure__ if hasattr(x.cell_contents, "magic")).magic
        assert isinstance(folder, MagicFolder)
        srv.refuse = {"MOVE"}
        for _ in range(2):
            with pytest.raises(OSError):
                c.portal.call(folder.run_once)
        srv.refuse = set()
        c.portal.call(folder.run_once)
    done = [k for k in srv.tree if k.startswith("Strumenti/Città/Timbra/Done/")]
    assert done == ["Strumenti/Città/Timbra/Done/a.pdf"] and "Strumenti/Città/Timbra/Originals/a.txt" in srv.tree


def test_magic_settings(tmp_path):
    (tmp_path / "pw").write_text("segreta\n")
    env = {"NEXTCLOUD_URL": "https://c.example/", "NEXTCLOUD_USER": "ema", "NEXTCLOUD_PASSWORD_FILE": str(tmp_path / "pw"), "NEXTCLOUD_POLL_SECONDS": "1"}
    s = Settings.from_env(env)
    assert s.magic and s.nextcloud_url == "https://c.example" and s.nextcloud_password == "segreta" and s.magic_poll == 15 and "segreta" not in repr(s)
    assert not Settings.from_env({**env, "NEXTCLOUD_PASSWORD_FILE": "/non/esiste"}).magic and not Settings.from_env({}).magic


# ------------------------------------------------------------------------------------------------ solo PDF
def test_pdf_edition():
    g = default_graph(edition="pdf")
    assert {"docx", "txt", "jpg", "xlsx"} <= set(g.targets("pdf")) and g.targets("jpg") == ["pdf"] and not g.targets("mp4") and not g.targets("docx")
    assert not g.same and not g.targets("zip")
    assert Settings.from_env({"EDITION": "PDF"}).edition == "pdf" and Settings.from_env({"EDITION": "x"}).edition == "full"
