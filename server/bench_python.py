#!/usr/bin/env python3
"""Tempo e qualita' delle librerie Python usate dal convertitore, sui file di prova.

    docker run --rm -v "$PWD/server:/src:ro" -v "$PWD/campioni:/c:ro" -v "$PWD/campioni/risultati:/out" -w /src \
        --entrypoint python3 universal-converter:prove bench_python.py [word identico tabelle img2pdf dati font email web]

Non fa parte del servizio. Usa il codice vero (tools.py, pdftables.py...), non copie.
"""
from __future__ import annotations

import asyncio
import collections
import csv
import difflib
import io
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import types
import unicodedata
import zipfile
from pathlib import Path

from converter import emailconv, pageimages, pdftables, tools, webpage

C, OUT = Path("/c"), Path("/out")
HERE = Path(tools.__file__).parent


def sh(*cmd, ok=True, timeout=900) -> subprocess.CompletedProcess:
    p = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)
    if ok and p.returncode:
        raise RuntimeError(f"{cmd[0]} -> {p.returncode}: {(p.stderr or p.stdout)[-300:]}")
    return p


def timed(fn, runs=3):
    ms, res = [], None
    for _ in range(runs):
        t = time.perf_counter()
        res = fn()
        ms.append(time.perf_counter() - t)
    return statistics.median(ms), res


def words(text: str) -> list[str]:
    text = unicodedata.normalize("NFKC", text).replace("­", "")
    text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)  # parole divise a fine riga
    return re.findall(r"\w+", text.lower())


def f1(expected, got) -> tuple[float, float, float]:
    a, b = collections.Counter(expected), collections.Counter(got)
    hit = sum((a & b).values())
    p, r = hit / max(1, sum(b.values())), hit / max(1, sum(a.values()))
    return p, r, 2 * p * r / max(1e-9, p + r)


def pages(pdf) -> int:
    return int(re.search(r"Pages:\s+(\d+)", sh("pdfinfo", pdf).stdout)[1])


def to_pdf(src: Path, d: Path) -> Path:
    sh("soffice", f"-env:UserInstallation=file://{d}/lo", "--headless", "--convert-to", "pdf", "--outdir", d, src)
    return d / f"{src.stem}.pdf"


def psnr(a: Path, b: Path) -> float:
    m = re.search(r"inf|[\d.]+(?:e[+-]?\d+)?", sh("magick", "compare", "-metric", "PSNR", a, b, "null:", ok=False).stderr)
    v = float(m[0]) if m else float("nan")
    return float("inf") if v == 0 else v  # ImageMagick 7.1.1 scrive 0 quando le immagini sono identiche


def docx_text(path: Path) -> tuple[str, int, int]:
    xml = zipfile.ZipFile(path).read("word/document.xml").decode()
    paras = [re.sub(r"<[^>]+>", "", re.sub(r"<w:(?:br|tab|cr)\b[^>]*/>", " ", p))
             for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)]
    import html
    return html.unescape("\n".join(paras)), xml.count("<w:tbl>"), xml.count("<pic:pic")


def word(d: Path) -> None:
    print("\n== pdf2docx: PDF -> Word modificabile")
    print(f"{'file':<28}{'pag':>4}{'s':>7}{'s/pag':>7}{'parole':>8}{'ordine':>8}{'pag Word':>9}{'tab':>5}{'img':>5}")
    code = ("import sys,logging;logging.disable(logging.WARNING);from pdf2docx import Converter;"
            "c=Converter(sys.argv[1]);c.convert(sys.argv[2]);c.close()")
    for pdf in sorted((C / "pdf-word").glob("*.pdf")) + sorted((C / "slide").glob("*.pdf")):
        n, out = pages(pdf), OUT / f"{pdf.stem}.docx"
        t, p = timed(lambda: sh("python3", "-c", code, pdf, out, ok=False), 1)
        if p.returncode:
            print(f"{pdf.stem:<28}{n:>4}{t:>7.1f}  FALLITO: {(p.stderr or p.stdout).strip().splitlines()[-1][:110]}")
            continue
        a = words(sh("pdftotext", "-enc", "UTF-8", pdf, "-").stdout)
        text, tab, img = docx_text(out)
        b = words(text)
        order = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if len(a) < 15000 else float("nan")
        got = pages(to_pdf(out, OUT))
        print(f"{pdf.stem:<28}{n:>4}{t:>7.1f}{t / n:>7.2f}{f1(a, b)[2]:>8.1%}{order:>8.1%}{got:>9}{tab:>5}{img:>5}", flush=True)


def identico(d: Path) -> None:
    print("\n== PyMuPDF + python-docx / python-pptx: «identico» (pagine come immagini, 150 dpi)")
    for pdf in (C / "pdf-word/due-colonne-resnet.pdf", C / "pdf-word/testo-1-pagina.pdf", C / "slide/slide-testo.pdf"):
        n = pages(pdf)
        for kind in ("docx", "pptx"):
            out = d / f"{pdf.stem}.{kind}"
            t, _ = timed(lambda: sh("python3", pageimages.__file__, kind, pdf, out))
            back = to_pdf(out, d)
            for name, f in (("a", pdf), ("b", back)):
                sh("pdftoppm", "-r", "100", "-png", "-singlefile", "-f", "1", "-l", "1", f, d / name)
            sh("magick", d / "b.png", "-resize", sh("magick", "identify", "-format", "%wx%h!", d / "a.png").stdout, d / "b.png")
            print(f"{pdf.stem:<24}{kind}  {n:>3} pag  {t:5.2f} s  {out.stat().st_size / 1e6:5.1f} MB (PDF "
                  f"{pdf.stat().st_size / 1e6:.1f})  pagine {pages(back)}/{n}  somiglianza pag. 1: PSNR {psnr(d / 'a.png', d / 'b.png'):.1f}", flush=True)


def norm(c) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(c or ""))).lower()


def neighbours(rows) -> list[tuple[str, str]]:
    """Coppie di celle vicine nella stessa riga (misura ICDAR): giuste solo se testo e colonne sono giusti."""
    out = []
    for r in rows:
        cells = [x for x in map(norm, r) if x]
        out += list(zip(cells, cells[1:]))
    return out


def tabelle(d: Path) -> None:
    print("\n== PyMuPDF find_tables: PDF -> tabelle (trovate = quota di celle attese presenti; vicine = celle nel posto giusto)")
    print(f"{'file':<38}{'pag':>4}{'s':>6}{'tab':>5}{'righe':>11}{'trovate':>9}{'giuste':>8}{'vicine':>8}")
    for pdf in sorted((C / "tabelle").glob("*.pdf")):
        t, p = timed(lambda: sh("python3", pdftables.__file__, "json", pdf, d / "t.json", ok=False))
        ref = pdf.with_suffix(".atteso.csv")
        exp = list(csv.reader(io.StringIO(ref.read_text(encoding="utf-8-sig")))) if ref.exists() else None
        if p.returncode:
            print(f"{pdf.stem[:37]:<38}{pages(pdf):>4}{t:>6.2f}   {p.stderr.strip()}  (attese {len(exp) if exp else '?'} righe)")
            continue
        tabs = json.loads((d / "t.json").read_text())
        rows = [r for x in tabs for r in x["rows"]]
        shutil.copy(d / "t.json", OUT / f"tabelle-{pdf.stem}.json")
        line = f"{pdf.stem[:37]:<38}{pages(pdf):>4}{t:>6.2f}{len(tabs):>5}"
        if exp:
            cp, cr, _ = f1([x for r in exp for x in map(norm, r) if x], [x for r in rows for x in map(norm, r) if x])
            _, nr, _ = f1(neighbours(exp), neighbours(rows))
            line += f"{f'{len(rows)}/{len(exp)}':>11}{cr:>9.0%}{cp:>8.0%}{nr:>8.0%}"
        else:
            line += f"{len(rows):>11}   (senza CSV atteso)"
        print(line, flush=True)
    print("\n-- XlsxWriter: valori delicati scritti in Excel")
    vals = ["Codice", "00118", "0612345678", "1.234,56", "1234.56", "3,5", "12/11/2026", "=SOMMA(A1)", "1E5", "IT60X0542811101000000123456", "12345678901234567890"]
    pdftables.write([{"page": 1, "index": 1, "rows": [[v] for v in vals]}], "xlsx", str(d / "x.xlsx"))
    z = zipfile.ZipFile(d / "x.xlsx")
    ss = re.findall(r"<t[^>]*>(.*?)</t>", z.read("xl/sharedStrings.xml").decode())
    for v, (attrs, x) in zip(vals, re.findall(r"<c ([^>]*)><v>(.*?)</v>", z.read("xl/worksheets/sheet1.xml").decode())):
        is_text = 't="s"' in attrs
        print(f"   {v!r:<32} -> {'testo ' + repr(ss[int(x)]) if is_text else 'NUMERO ' + x}")


def job(target):
    return types.SimpleNamespace(target=target, options={}, note="", step="", progress=None)


def img2pdf(d: Path) -> None:
    print("\n== img2pdf: immagini -> PDF")
    import pymupdf
    sh("magick", "-size", "800x600", "xc:none", "-fill", "red", "-draw", "circle 400,300 400,100", d / "trasparente.png")
    sh("magick", C / "immagini/kodim23.png", "-depth", "16", "-evaluate", "multiply", "0.97", d / "16bit.png")
    sh("magick", C / "immagini/kodim23.png", "-colorspace", "CMYK", "-quality", "95", d / "cmyk.jpg")
    sh("magick", C / "immagini/kodim05.png", C / "immagini/kodim23.png", "-compress", "lzw", d / "due-pagine.tiff")
    sh("magick", C / "immagini/kodim23.png", "-orient", "RightTop", "-quality", "92", d / "ruotata.jpg")
    for f in [*sorted((C / "immagini").glob("utente-*.jpg")), C / "immagini/kodim23.png", *sorted(d.glob("*.*"))]:
        wd = Path(tempfile.mkdtemp(dir=d))
        try:
            t, out = timed(lambda: asyncio.run(tools.image_to_pdf(job("pdf"), f, "pdf", wd)))
        except Exception as e:  # noqa: BLE001
            print(f"{f.name:<20} FALLITO {str(e)[-200:]!r}")
            continue
        with pymupdf.open(out) as doc:
            img = doc.extract_image(doc[0].get_images()[0][0])
            r, n = doc[0].rect, len(doc)
        (d / "x.bin").write_bytes(img["image"])
        same = "file identico" if img["image"] == f.read_bytes() else f"PSNR {psnr(Path(f'{f}[0]'), d / 'x.bin'):.1f}"
        print(f"{f.name:<20}{t * 1000:>6.0f} ms  {f.stat().st_size / 1e3:>6.0f} -> {out.stat().st_size / 1e3:>6.0f} kB  {n} pag {r.width:.0f}x{r.height:.0f} pt  {same}", flush=True)


def dati(d: Path) -> None:
    print("\n== Python / PyYAML: dati")
    def go(src: Path, dst: str):
        out = d / f"{src.stem}-{src.suffix[1:]}.{dst}"
        t, _ = timed(lambda: tools.convert_data(src, out, src.suffix[1:], dst))
        return t * 1000, out
    t1, j = go(C / "altro/titanic.csv", "json")
    t2, back = go(j, "csv")
    orig, again = (list(csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig")))) for p in (C / "altro/titanic.csv", back))
    t3, y = go(j, "yaml")
    t4, j2 = go(y, "json")
    print(f"titanic.csv ({len(orig)} righe)  ->json {t1:.0f} ms  ->csv {t2:.0f} ms, uguale: {orig == again}  "
          f"json->yaml {t3:.0f} ms  ->json {t4:.0f} ms, uguale: {json.loads(j.read_text()) == json.loads(j2.read_text())}")
    cases = {
        "excel-italiano.csv": "Nome;Città;Prezzo\nNiccolò;Forlì;1.234,56\n".encode("cp1252"),
        "utf16.csv": "Nome\tCittà\nNiccolò\tForlì\n".encode("utf-16"),
        "cap.csv": b"citta,cap\nRoma,00118\n",
        "celle-in-piu.csv": b"a,b\n1,2,3\n",
        "a-capo.csv": b'a,b\n"uno\ndue","x, y"\n',
        "doppie.csv": b"a,a\n1,2\n",
        "config.toml": b'titolo = "x"\ndata = 2026-12-11\nora = 2026-12-11T10:00:00Z\n[a.b]\nc = [1, 2.5, true]\n',
        "chiavi.yaml": b"si: yes\nno: no\nversione: 1.10\ncap: 00118\nora: 12:30\ndata: 2026-12-11\n1: uno\n",
        "nan.json": b'{"a": NaN, "n": 12345678901234567890, "f": 0.1}',
        "annidato.json": b'[{"id":1,"indirizzo":{"via":"Roma","n":3}},{"id":2}]',
    }
    for name, raw in cases.items():
        f = d / name
        f.write_bytes(raw)
        dst = "csv" if name == "annidato.json" else "json" if not name.endswith("json") else "yaml"
        try:
            _, out = go(f, dst)
            print(f"   {name:<20} -> {' '.join(out.read_text(encoding='utf-8').split())[:170]}")
        except Exception as e:  # noqa: BLE001
            print(f"   {name:<20} -> ERRORE {str(e)[:150]}")


def font(d: Path) -> None:
    print("\n== fontTools: TTF/OTF <-> WOFF/WOFF2")
    from fontTools.ttLib import TTFont
    for f in ("truetype/open-sans/OpenSans-Regular.ttf", "truetype/dejavu/DejaVuSans.ttf", "opentype/ebgaramond/EBGaramond12-Regular.otf",
              "truetype/noto/NotoSansSignWriting-Regular.ttf"):
        src = Path("/usr/share/fonts") / f
        ext = src.suffix[1:]
        line = f"{src.name:<34}{src.stat().st_size / 1e3:>6.0f} kB"
        for web in ("woff", "woff2"):
            a, b = d / f"a.{web}", d / f"b.{ext}"
            t, _ = timed(lambda: sh("python3", "-c", tools.FONT_SCRIPT, src, a, web), 1)
            t2, _ = timed(lambda: sh("python3", "-c", tools.FONT_SCRIPT, a, b, ext), 1)
            x, y = TTFont(src), TTFont(b)
            gx, gy = x.getGlyphSet(), y.getGlyphSet()
            from fontTools.pens.recordingPen import RecordingPen
            def draw(gs, g):
                p = RecordingPen()
                gs[g].draw(p)
                return p.value
            names = x.getGlyphOrder()
            same = names == y.getGlyphOrder() and all(draw(gx, g) == draw(gy, g) for g in names[:1500])
            meta = x.getBestCmap() == y.getBestCmap() and all((x.getTableData(k) == y.getTableData(k)) for k in ("GSUB", "GPOS", "name") if k in x and k in y)
            line += f" | {web} {t:.1f} s, {a.stat().st_size / 1e3:.0f} kB, ritorno {t2:.1f} s, contorni {'ok' if same else 'DIVERSI'}, caratteri e legature {'ok' if meta else 'DIVERSI'}"
        print(line, flush=True)


def email_(d: Path) -> None:
    print("\n== Email")
    from email.message import EmailMessage
    png = (C / "immagini/kodim23.png").read_bytes()
    m = EmailMessage()
    m["Subject"], m["From"], m["To"], m["Date"] = "Perché no? 📦 Offerta", "Niccolò <a@example.com>", "b@example.com", "Fri, 11 Dec 2026 10:00:00 +0100"
    m.set_content("Testo semplice: città")
    m.add_alternative('<p>Testo <b>ricco</b>: città</p><img src="cid:foto"><img src="https://example.com/t.gif" alt="traccia"><script>x()</script>', subtype="html")
    m.get_payload()[1].add_related(png, "image", "png", cid="<foto>")
    m.add_attachment("àèì;1\n".encode(), maintype="text", subtype="csv", filename="perché (1).csv")
    (d / "prova.eml").write_bytes(m.as_bytes())
    for f in (d / "prova.eml", C / "altro/outlook.msg"):
        t, p = timed(lambda: sh("python3", emailconv.__file__, "html", f, d / "e.html", ok=False))
        t2, q = timed(lambda: sh("python3", emailconv.__file__, "zip", f, d / "e.zip", ok=False))
        if p.returncode:
            print(f.name, "FALLITO", p.stderr)
            continue
        h = (d / "e.html").read_text()
        mail = emailconv.read_msg(str(f)) if f.suffix == ".msg" else emailconv.read_eml(str(f))
        txt = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<(style|title)>.*?</\1>", "", h, flags=re.S)).split())
        print(f"{f.name:<14} html {t * 1000:.0f} ms, zip {t2 * 1000:.0f} ms | oggetto {mail.subject[:60]!r} | allegati "
              f"{[(x.name, len(x.data), 'incorporato' if x.inline else 'file') for x in mail.parts][:6]} | zip "
              f"{zipfile.ZipFile(d / 'e.zip').namelist() if q.returncode == 0 else q.stderr.strip()} | immagini incorporate {h.count('src=\"data:')}"
              f" | script {'<script' in h} | testo: {txt[:160]!r}")


def web(d: Path) -> None:
    print("\n== readability-lxml: pagina web -> articolo (qualita' rispetto al testo dato dall'API di Wikipedia)")
    import urllib.parse
    import urllib.request
    def get(u):
        return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; converter-test)"}), timeout=40).read()
    for lang, title in (("it", "Le avventure di Pinocchio. Storia di un burattino"), ("it", "Algoritmo di Dijkstra"), ("en", "HEVC"), ("it", "Roma")):
        u = f"https://{lang}.wikipedia.org/wiki/{urllib.parse.quote(title)}"
        try:
            raw = get(u)
            api = json.loads(get(f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&redirects=1&format=json&titles={urllib.parse.quote(title)}"))
            ref = words(next(iter(api["query"]["pages"].values())).get("extract", ""))
            orig, webpage.fetch_image = webpage.fetch_image, lambda *_: None  # solo il tempo della libreria, non della rete
            t, (tt, page) = timed(lambda: webpage.article(raw, u))
            webpage.fetch_image = orig
            import lxml.html
            doc = lxml.html.document_fromstring(page)
            got = words(doc.body.text_content())
            p, r, _ = f1(ref, got)
            print(f"{title[:34]:<36}{len(raw) / 1e3:>6.0f} kB {t * 1000:>6.0f} ms  testo conservato {r:.0%}, testo in piu' {1 - p:.0%}, "
                  f"tabelle {len(doc.xpath('//table'))}, titoletti {len(doc.xpath('//h2|//h3'))}, titolo {tt!r}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"{title}: {type(e).__name__} {str(e)[:150]}")


if __name__ == "__main__":
    ALL = {"word": word, "identico": identico, "tabelle": tabelle, "img2pdf": img2pdf, "dati": dati, "font": font, "email": email_, "web": web}
    OUT.mkdir(exist_ok=True)
    for name in sys.argv[1:] or ALL:
        with tempfile.TemporaryDirectory(prefix="bench-") as tmp:
            ALL[name](Path(tmp))
