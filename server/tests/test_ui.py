"""La pagina web in un browser vero (Playwright): schede, file, cartelle, menu, opzioni, conversione, lingua.

Si salta se Playwright non c'e'. In GitHub Actions usa il Chromium di Playwright; in locale si puo' usare Chrome
con UI_BROWSER_CHANNEL=chrome. I convertitori sono finti (nessun programma esterno), il grafo e' quello vero.
"""
import asyncio
import os
import socket
import threading
import time
import zipfile
from io import BytesIO

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
uvicorn = pytest.importorskip("uvicorn")

from converter.app import create_app  # noqa: E402
from converter.config import Settings  # noqa: E402
from converter.graph import default_graph  # noqa: E402

from test_api import upper  # noqa: E402

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def slow(job, inp, out_ext, wd):
    """Convertitore che non finisce mai: serve a provare l'annullamento."""
    await asyncio.sleep(60)


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    g = default_graph()
    # convertitori finti per le conversioni provate (i menu restano quelli veri)
    g.edges = [e if (e.src, e.dst) not in {("txt", "md"), ("md", "html")} else e.__class__(e.src, e.dst, upper, "Test")
               for e in g.edges]
    g.add("txt", "md", upper, "Test", cost=0.1)
    g.edges = [e for e in g.edges if e.src != "vtt"]
    g.add("vtt", "srt", slow, "Test", cost=0.1)
    g.rebuild()
    app = create_app(Settings(work_dir=tmp_path_factory.mktemp("work"), plico_url=":30128"), g)
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    srv.should_exit = True
    t.join(5)


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        channel = os.environ.get("UI_BROWSER_CHANNEL") or None
        b = p.chromium.launch(channel=channel)
        yield b
        b.close()


@pytest.fixture
def page(browser, server):
    ctx = browser.new_context(locale="it-IT", accept_downloads=True)
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" and "Failed to load resource" not in m.text
          else None)
    pg.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
    pg.goto(server + "/")
    pg.wait_for_selector("#grid .tool")
    yield pg
    ctx.close()
    assert errors == [], errors


def open_any(page):
    """Apre l'area di lavoro per qualsiasi formato (dalla home si arriva qui anche solo aggiungendo un file)."""
    page.evaluate("location.hash = 'tool=any'")
    expect(page.locator("#back")).to_be_visible()


def files(*items):
    return [{"name": n, "mimeType": "application/octet-stream", "buffer": b} for n, b in items]


def test_cards(page):
    # 2.8: tutti gli strumenti subito visibili, in blocchi colorati per gruppo; in cima a ogni blocco quelli in evidenza
    groups = page.locator("#grid .gruppo h3").all_inner_texts()
    assert groups[0] == "PDF" and "Documenti" in groups and "Immagini" in groups and "Audio e video" in groups
    cards = page.locator("#grid .tool b").all_inner_texts()
    for name in ("PDF in Word", "PDF in PowerPoint", "Tabelle PDF in Excel", "Email in PDF",
                 "Diagrammi in SVG", "Immagini da un PDF", "Altri strumenti PDF in Plico"):
        assert name in cards, name
    assert page.locator("a.tool[href$='#estraiimg']").count() == 1
    pdf = page.locator("#grid .gruppo", has=page.locator("h3", has_text="PDF")).first
    assert pdf.locator(".tool b").first.inner_text() == "PDF in Word"
    # la descrizione resta per i lettori di schermo e come suggerimento
    word = page.locator("#grid .tool", has_text="Word in PDF").first
    assert word.get_attribute("title") == "DOC, DOCX, ODT, RTF"


def test_convert_and_download_all_keeps_folders(page, server, tmp_path):
    (tmp_path / "Corso" / "Lezioni").mkdir(parents=True)
    (tmp_path / "Corso" / "Lezioni" / "a.txt").write_text("uno")
    (tmp_path / "Corso" / "b.txt").write_text("due")
    (tmp_path / "Corso" / ".DS_Store").write_text("x")  # file nascosto: va ignorato
    open_any(page)
    page.set_input_files("#dirinput", tmp_path / "Corso")
    expect(page.locator("#files .fname")).to_have_count(2)
    assert sorted(page.locator("#files .fname").all_inner_texts()) == ["Corso/Lezioni/a.txt", "Corso/b.txt"]
    page.select_option("#all", "md")
    page.click("#go")
    expect(page.locator("#files .ok")).to_have_count(2, timeout=15000)
    with page.expect_download() as dl:
        page.click("#dlall")
    with zipfile.ZipFile(BytesIO(open(dl.value.path(), "rb").read())) as z:
        assert sorted(z.namelist()) == ["Corso/Lezioni/a.md", "Corso/b.md"]


def test_menus_and_options(page):
    open_any(page)
    page.set_input_files("#input", files(("foto.zip", b"PK\x05\x06" + b"\x00" * 18), ("slide.pdf", b"%PDF-1.4"),
                                         ("schema.dot", b"digraph { a -> b }"), ("film.mov", b"x")))
    expect(page.locator("#files select")).to_have_count(4)
    menus = [s.locator("option").all_inner_texts() for s in page.locator("#files select").all()]
    assert any(t.startswith("Ogni file in PDF") for t in menus[0])  # conversione in blocco
    assert any("PPTX" in t for t in menus[1])
    assert page.locator("#files .fname").nth(2).inner_text() == "schema.gv"  # .dot di Graphviz riconosciuto
    assert page.locator("#files .badge .pill").all_inner_texts() == ["ZIP", "PDF", "GV", "MOV"]
    # PDF -> Word: Impaginazione; video -> MP4: sottotitoli da aggiungere
    page.locator("#files select").nth(1).select_option("docx")
    expect(page.locator("#copts")).to_contain_text("Impaginazione")
    page.locator("#files select").nth(3).select_option("mp4")
    expect(page.locator("#copts")).to_contain_text("Sottotitoli da aggiungere")
    page.locator("#coptbox summary").click()  # le opzioni partono chiuse
    presets = page.locator("#copts select").first.locator("option").all_inner_texts()
    assert "Word identico al PDF" in presets


def test_english(page):
    page.locator(".lang button", has_text="EN").click()
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("#grid .gruppo h3", has_text="Audio and video")).to_have_count(1)
    expect(page.locator("#grid .tool b", has_text="PDF to PowerPoint")).to_have_count(1)
    open_any(page)
    page.set_input_files("#input", files(("foto.zip", b"PK\x05\x06" + b"\x00" * 18)))
    expect(page.locator("#files select")).to_have_count(1)
    assert any(t.startswith("Every file to PDF") for t in page.locator("#files select option").all_inner_texts())
    assert page.locator("#pickdir").inner_text() == "A folder"
    expect(page.locator("#status")).to_have_text("1 file")
    expect(page.locator("#droptitle")).to_have_text("Add more files")


def test_files_from_home(page):
    """Un file aggiunto dalla home apre l'area di lavoro senza perdersi; Indietro torna alla home."""
    page.set_input_files("#input", files(("a.txt", b"uno"), ("strano.qqq", b"x")))
    expect(page.locator("#files .fname")).to_have_count(2)
    expect(page.locator("#files .err")).to_contain_text("Formato .qqq non supportato")
    page.wait_for_timeout(200)
    expect(page.locator("#files .fname")).to_have_count(2)
    page.go_back()
    expect(page.locator("#tools")).to_be_visible()
    expect(page.locator("#footer")).to_be_hidden()


def test_drop_anywhere(page):
    page.evaluate("""() => { const dt = new DataTransfer(); dt.items.add(new File(["x"], "nota.txt"));
        document.querySelector("h1").dispatchEvent(new DragEvent("drop", {bubbles: true, cancelable: true, dataTransfer: dt})); }""")
    expect(page.locator("#files .fname")).to_have_text("nota.txt")


def test_search(page):
    page.fill("#q", "heic")
    names = page.locator("#grid .tool b").all_inner_texts()
    assert names[0] == "HEIC in JPG" and "PDF in Word" not in names
    page.fill("#q", "zzz")
    expect(page.locator("#none")).to_contain_text("Nessuno strumento trovato")
    page.fill("#q", "")
    expect(page.locator("#grid .tool b", has_text="PDF in Word")).to_have_count(1)


def test_cancel(page):
    """Annulla ferma il lavoro sul server e lascia il file pronto da riconvertire."""
    page.set_input_files("#input", files(("film.vtt", b"WEBVTT")))
    page.locator("#files select").select_option("srt")
    with page.expect_response(lambda r: r.url.endswith("/api/jobs") and r.request.method == "POST") as r:
        page.click("#go")
    job = r.value.json()["id"]
    expect(page.locator("#files .prog")).to_be_visible()
    with page.expect_response(lambda r: r.request.method == "DELETE") as d:
        page.locator("#files button", has_text="Annulla").click()
    assert d.value.ok and d.value.url.endswith(job)
    expect(page.locator("#files select")).to_have_value("srt")
    page.wait_for_timeout(1300)  # una risposta in ritardo non deve riportarlo in corso
    expect(page.locator("#files .prog")).to_have_count(0)
    expect(page.locator("#go")).to_be_enabled()


def test_merge_order(page):
    if not page.evaluate("P.some(t => t.name === 'merge')"):
        pytest.skip("strumento non disponibile qui")
    page.locator("#grid .tool", has_text="Unisci PDF").click()
    page.set_input_files("#input", files(("a.pdf", b"%PDF-1.4")))
    expect(page.locator("#go")).to_be_disabled()
    page.set_input_files("#input", files(("b.pdf", b"%PDF-1.4")))
    page.locator("#files .row").first.locator("[data-mv=down]").click()
    assert page.locator("#files .fname").all_inner_texts() == ["b.pdf", "a.pdf"]
    expect(page.locator("#go")).to_be_enabled()


def test_phone_layout(browser, server):
    """Sul telefono niente esce dai bordi e i comandi sono alti almeno 44 px."""
    ctx = browser.new_context(locale="it-IT", viewport={"width": 360, "height": 780}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    pg.goto(server + "/")
    pg.wait_for_selector("#grid .tool")
    # con is_mobile innerWidth si allarga insieme al contenuto: si confronta con la larghezza vera
    wide = "document.documentElement.scrollWidth - 360"
    assert pg.evaluate(wide) <= 0
    pg.set_input_files("#input", files(("un-nome-lunghissimo-senza-spazi-" * 4 + ".pdf", b"%PDF-1.4"), ("film.mov", b"x")))
    expect(pg.locator("#files select")).to_have_count(2)
    pg.locator("#coptbox summary").click()
    assert pg.evaluate(wide) <= 0
    pg.locator("#coptbox summary").click()
    # riga con tutte le azioni: Anteprima, Apri in Plico, Scarica, Rimuovi
    pg.evaluate("""() => { Object.assign(items[0], {state: "done", job: "x", out_name: "risultato.pdf", size: 1000, preview: "image"}); renderFiles(); }""")
    expect(pg.locator("#files .row").first).to_contain_text("Apri in Plico")
    assert pg.evaluate(wide) <= 0
    low = pg.evaluate("""() => [...document.querySelectorAll("#work button, #work select, #drop button, #footer button")]
        .filter(e => e.offsetParent && e.getBoundingClientRect().height < 44).map(e => e.outerHTML.slice(0, 80))""")
    assert low == []
    ctx.close()
