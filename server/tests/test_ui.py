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
    app = create_app(Settings(work_dir=tmp_path_factory.mktemp("work")), g)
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
    assert groups[:4] == ["Pagine", "Modifica", "Sicurezza", "Da e verso PDF"] and "Documenti" in groups and "Immagini" in groups and "Audio e video" in groups
    cards = page.locator("#grid .tool b").all_inner_texts()
    for name in ("PDF in Word", "PDF in PowerPoint", "Tabelle PDF in Excel", "Email in PDF",
                 "Diagrammi in SVG", "Riordina pagine", "Più operazioni in fila"):
        assert name in cards, name
    assert cards.count("Immagini in PDF") == 1  # lo strumento prende il posto della conversione
    pdf = page.locator("#grid .gruppo", has=page.locator("h3", has_text="Da e verso PDF")).first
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
    expect(page.locator("#wtitle")).to_have_text("Unisci PDF")  # l'area di lavoro si apre con l'evento hashchange, dopo il clic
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
    # riga con tutte le azioni: Anteprima, Scarica, Rimuovi
    pg.evaluate("""() => { Object.assign(items[0], {state: "done", job: "x", out_name: "risultato.pdf", size: 1000, preview: "image"}); renderFiles(); }""")
    expect(pg.locator("#files .row").first).to_contain_text("Scarica")
    assert pg.evaluate(wide) <= 0
    low = pg.evaluate("""() => [...document.querySelectorAll("#work button, #work select, #drop button, #footer button")]
        .filter(e => e.offsetParent && e.getBoundingClientRect().height < 44).map(e => e.outerHTML.slice(0, 80))""")
    assert low == []
    ctx.close()


def small_pdf(*texts):
    fitz = pytest.importorskip("pymupdf")
    with fitz.open() as d:
        for t in texts:
            d.new_page(width=300, height=400).insert_text((40, 60), t, fontsize=20)
        return d.tobytes()


def draw_zone(page, x0, y0, x1, y1):
    img = page.locator(".zone .pg")
    img.scroll_into_view_if_needed()
    b = img.bounding_box()
    page.mouse.move(b["x"] + x0 * b["width"], b["y"] + y0 * b["height"])
    page.mouse.down()
    page.mouse.move(b["x"] + x1 * b["width"], b["y"] + y1 * b["height"], steps=4)
    page.mouse.up()


def test_redact_with_a_drawn_zone(page):
    fitz = pytest.importorskip("pymupdf")
    page.evaluate("location.hash = 'pdf=redact'")
    page.set_input_files("#input", files(("lettera.pdf", small_pdf("prima", "SEGRETO"))))
    page.click("#opt-areas")
    expect(page.locator(".zone .pg img")).to_be_visible()
    page.click(".zone [aria-label='Pagina successiva']")
    expect(page.locator(".zone")).to_contain_text("Pagina 2 di 2")
    draw_zone(page, .05, .5, .9, .6)
    draw_zone(page, .05, .08, .9, .2)
    expect(page.locator(".zone .bx")).to_have_count(2)
    page.locator(".zone .bx").first.click()  # premuta: la zona sparisce
    expect(page.locator(".zone .bx")).to_have_count(1)
    assert page.locator("#opt-clean_metadata").is_checked()
    page.click("#go")
    expect(page.locator("#files .ok")).to_contain_text("1 punto oscurato", timeout=20000)
    with page.expect_download() as dl:
        page.click("#files .dl")
    with fitz.open(dl.value.path()) as d:
        assert "prima" in d[0].get_text() and "SEGRETO" not in d[1].get_text()
    # si scarica una volta sola e non resta nella cronologia
    expect(page.locator("#files .row")).to_contain_text("Scaricato")
    assert page.locator("#files .dl").count() == 0 and "lettera" not in (page.evaluate("localStorage['uc-history']") or "")


def test_sign_and_compare(page):
    buf = BytesIO()
    pytest.importorskip("PIL.Image").new("RGB", (60, 30), "navy").save(buf, "PNG")
    page.evaluate("location.hash = 'pdf=sign'")
    page.set_input_files("#input", files(("a.pdf", small_pdf("uno", "due"))))
    page.set_input_files("#opt-image", files(("firma.png", buf.getvalue())))
    page.click("#opt-area")
    expect(page.locator(".zone .pg img")).to_be_visible()
    draw_zone(page, .1, .1, .3, .2)
    draw_zone(page, .5, .5, .8, .6)  # una firma sola: la seconda prende il posto della prima
    expect(page.locator(".zone .bx")).to_have_count(1)
    page.click("#go")
    expect(page.locator("#files .ok")).to_contain_text("firma a pagina 1", timeout=20000)
    page.evaluate("location.hash = 'pdf=compare'")
    page.set_input_files("#input", files(("v1.pdf", small_pdf("gatto")), ("v2.pdf", small_pdf("cane"))))
    page.click("#go")
    expect(page.locator("#files .row", has_text="v1-confronto.pdf").locator(".ok")).to_contain_text("1 pagina diversa", timeout=20000)


def result(page) -> bytes:
    expect(page.locator("#files .ok")).to_have_count(1, timeout=20000)
    with page.expect_download() as dl:
        page.click("#files .dl")
    return open(dl.value.path(), "rb").read()


def test_reorder_pages(page):
    fitz = pytest.importorskip("pymupdf")
    pytest.importorskip("pikepdf")
    if not page.evaluate("P.some(t => t.name === 'organize')"):
        pytest.skip("serve qpdf")
    page.evaluate("location.hash = 'pdf=organize'")
    page.set_input_files("#input", files(("a.pdf", small_pdf("uno", "due", "tre"))))
    expect(page.locator(".mini img")).to_have_count(3)
    page.locator(".mini li").nth(2).drag_to(page.locator(".mini li").nth(0))
    expect(page.locator("#opt-order")).to_have_value("3, 1, 2")
    page.locator(".mini li").nth(1).get_by_label("Gira").click()
    page.locator(".mini li").nth(2).get_by_label("Togli la pagina").click()
    expect(page.locator("#opt-order")).to_have_value("3, 1r90")
    page.locator(".mini li").nth(0).get_by_label("Sposta dopo").click()
    expect(page.locator("#opt-order")).to_have_value("1r90, 3")
    page.fill("#opt-order", "2-3, 1")  # scritto a mano: le miniature lo seguono
    page.locator("#opt-order").blur()
    assert page.locator(".mini li > span").all_inner_texts() == ["Pagina 2", "Pagina 3", "Pagina 1"]
    page.click("#go")
    with fitz.open("pdf", result(page)) as d:
        assert [p.get_text().strip() for p in d] == ["due", "tre", "uno"]


def test_annotate(page):
    fitz = pytest.importorskip("pymupdf")
    page.evaluate("location.hash = 'pdf=annotate'")
    page.set_input_files("#input", files(("a.pdf", small_pdf("uno"))))
    page.click("#opt-marks")
    expect(page.locator(".zone .pg img")).to_be_visible()
    draw_zone(page, .05, .05, .5, .15)
    for kind in ("Freccia", "Disegno", "Riquadro"):
        page.locator(".zone").get_by_role("button", name=kind, exact=True).click()
        draw_zone(page, .1, .3, .4, .4)
        page.locator(".zone .bx").last.click()  # premuto: il segno sparisce
        expect(page.locator(".zone .bx")).to_have_count(1)
        draw_zone(page, .1, .3, .4, .4)
        expect(page.locator(".zone .bx")).to_have_count(2)
        page.locator(".zone .bx").last.click()
    page.locator(".zone").get_by_role("button", name="Testo", exact=True).click()
    page.fill(".zone .words", "<b>ciao</b>")
    draw_zone(page, .1, .6, .6, .7)
    expect(page.locator(".zone .bx span")).to_have_text("<b>ciao</b>")
    page.click("#go")
    with fitz.open("pdf", result(page)) as d:
        assert [a.type[1] for a in d[0].annots()] == ["Highlight", "FreeText"]


def test_fill_form(page):
    fitz = pytest.importorskip("pymupdf")
    from test_pdfpages import form
    page.evaluate("location.hash = 'pdf=fill'")
    page.set_input_files("#input", files(("m.pdf", form())))
    page.get_by_label("nome", exact=True).fill("Zoë")
    page.get_by_label("accetto", exact=True).check()
    page.locator(".fields2 select").select_option("Milano")
    page.click("#go")
    with fitz.open("pdf", result(page)) as d:
        got = {w.field_name: w.field_value for w in d[0].widgets()}
    assert got["nome"] == "Zoë" and got["città"] == "Milano" and got["accetto"] not in ("Off", False)


def test_drawn_signature_and_password(page):
    fitz = pytest.importorskip("pymupdf")
    page.evaluate("location.hash = 'pdf=sign'")
    page.set_input_files("#input", files(("a.pdf", small_pdf("uno"))))
    page.locator(".pad").scroll_into_view_if_needed()
    r = page.locator(".pad").bounding_box()
    page.mouse.move(r["x"] + 40, r["y"] + 40)
    page.mouse.down()
    page.mouse.move(r["x"] + 200, r["y"] + 90, steps=5)
    page.mouse.up()
    page.click("#go")
    with fitz.open("pdf", result(page)) as d:
        assert len(d[0].get_images()) == 1
    page.evaluate("location.hash = 'pdf=protect'")
    page.set_input_files("#input", files(("b.pdf", small_pdf("due"))))
    page.fill("#opt-password", "uno due")
    page.fill("#opt-password-2", "uno")
    page.click("#go")
    assert page.evaluate("document.querySelector('#opt-password-2').validationMessage") == "Le due password sono diverse"
    page.fill("#opt-password-2", "uno due")
    page.click("#go")
    row = page.locator("#files .row", has_text="b-protetto.pdf")
    expect(row.locator(".ok")).to_have_count(1, timeout=20000)
    with page.expect_download() as dl:
        row.locator(".dl").click()
    with fitz.open(dl.value.path()) as d:
        assert d.needs_pass and d.authenticate("uno due")


@pytest.mark.parametrize("tool", ["sign", "stamp", "annotate", "resize", "protect", "fill", "nup"])
def test_tools_fit_on_a_phone(browser, server, tool):
    ctx = browser.new_context(locale="it-IT", viewport={"width": 360, "height": 740}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    pg.goto(server + "/")
    pg.wait_for_selector("#grid .tool")
    pg.evaluate(f"location.hash = 'pdf={tool}'")
    pg.set_input_files("#input", files(("a.pdf", small_pdf("uno"))))
    expect(pg.locator("#go")).to_be_visible()
    if tool == "annotate":
        pg.click("#opt-marks")
        expect(pg.locator(".zone .pg img")).to_be_visible()
    assert pg.evaluate("document.documentElement.scrollWidth") <= 360
    ctx.close()


def add_step(scope, name):
    scope.locator(".stepadd select").select_option(name)


def test_chain_on_the_page(page):
    """Più operazioni in fila: i passaggi si aggiungono, si spostano e si tolgono; il risultato si scarica."""
    fitz = pytest.importorskip("pymupdf")
    page.evaluate("location.hash = 'pdf=chain'")
    page.set_input_files("#input", files(("atto.pdf", small_pdf("uno", "due"))))
    box = page.locator(".stepsbox")
    add_step(box, "stamp")
    add_step(box, "rotate")
    add_step(box, "metadata")
    steps = box.locator(".step")
    expect(steps).to_have_count(3)
    steps.nth(2).get_by_label("Togli l'operazione").click()
    steps.nth(1).get_by_label("Sposta su").click()
    expect(steps.nth(0)).to_contain_text("Ruota")
    steps.nth(1).get_by_label("Piè di pagina").fill("Foglio {n}")
    page.locator("#go").click()
    with page.expect_download() as d:
        page.locator("#files .row").first.get_by_text("Scarica").click(timeout=20000)
    assert d.value.suggested_filename == "atto-elaborato.pdf"
    with fitz.open(d.value.path()) as doc:
        assert doc[0].rotation == 90 and "Foglio 1" in doc[0].get_text() and "Foglio 2" in doc[1].get_text()


def test_chain_without_steps_is_not_sent(page):
    page.evaluate("location.hash = 'pdf=chain'")
    page.set_input_files("#input", files(("atto.pdf", small_pdf("uno"))))
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
    page.locator("#go").click()
    page.wait_for_timeout(300)
    assert sent == []


def test_saved_chains_in_admin(browser, tmp_path):
    """Pagina /admin: catena creata, modificata, usata dalla pagina principale ed eliminata; anche sul telefono."""
    app = create_app(Settings(work_dir=tmp_path, admin_password="prova"), default_graph())
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    while not srv.started:
        time.sleep(0.05)
    ctx = browser.new_context(locale="it-IT", viewport={"width": 360, "height": 780}, has_touch=True, is_mobile=True)
    pg = ctx.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    try:
        pg.goto(f"http://127.0.0.1:{port}/admin")
        pg.fill("input[type=password]", "prova")
        pg.keyboard.press("Enter")
        panel = pg.locator("section, .card, .panel", has=pg.locator("h2", has_text="Catene di operazioni")).last
        expect(panel).to_contain_text("Comprimi e numera")
        pg.fill("#cname", "Da spedire")
        add_step(panel, "protect")
        panel.locator(".step input[type=password]").first.fill("segreta1")
        add_step(panel, "compress")
        assert pg.evaluate("document.documentElement.scrollWidth - 360") <= 0
        wide = pg.add_style_tag(content="*{letter-spacing:2px !important}")  # caratteri larghi, come su Linux e Android
        assert pg.evaluate("document.documentElement.scrollWidth - 360") <= 0
        wide.evaluate("e => e.remove()")
        panel.get_by_text("Salva la catena").click()
        row = pg.locator("[data-c]", has_text="Da spedire")
        expect(row).to_have_count(1)
        row.locator("[data-cedit]").click()
        expect(panel.locator(".step")).to_have_count(2)
        assert panel.locator(".step input[type=password]").first.input_value() == "•••"  # la password non torna al browser
        pg.fill("#cname", "Per la mail")
        panel.get_by_text("Salva la catena").click()
        row = pg.locator("[data-c]", has_text="Per la mail")
        expect(row).to_have_count(1)
        main = ctx.new_page()
        main.goto(f"http://127.0.0.1:{port}/#pdf=chain")
        main.set_input_files("#input", files(("a.pdf", b"%PDF-1.4")))
        expect(main.locator("option", has_text="Per la mail")).to_have_count(1)
        assert main.evaluate("document.documentElement.scrollWidth - 360") <= 0
        row.locator("[data-cdel]").click()
        row.locator("[data-cdel]").click()
        expect(row).to_have_count(0)
        assert errors == []
    finally:
        ctx.close()
        srv.should_exit = True
        t.join(5)
