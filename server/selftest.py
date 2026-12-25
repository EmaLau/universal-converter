"""Autotest: genera file di prova e prova le conversioni tramite l'API di un server avviato.

Dentro il container (dove ci sono gli strumenti per creare i file di prova):
    docker compose exec converter python3 /app/selftest.py [--all] [--write-disabled]

Senza --all prova un campione rappresentativo; con --all ogni coppia sorgente -> destinazione dei campioni.
Prova anche gli strumenti PDF disponibili (unire, dividere, estrarre, togliere, ruotare, comprimere, OCR) e le catene,
alcune conversioni con le opzioni (qualita', dimensione, taglio, pagine, impaginazione delle slide),
le tabelle di un PDF, una conversione in blocco (ZIP -> ZIP) e le anteprime dei risultati.
Con --write-disabled salva le conversioni fallite in WORK_DIR/disabled.json: al prossimo avvio il server
le toglie dai menu. Esce con codice 1 se almeno una conversione fallisce.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BATCH = 50
SAMPLE_TARGETS = {
    "md": "pdf docx html pptx adoc typ", "txt": "pdf docx", "csv": "xlsx pdf json md tsv html", "html": "pdf md",
    "svg": "png pdf jpg", "docx": "pdf odt md epub jpg txt", "epub": "pdf mobi azw3 docx htmlz",
    "png": "jpg webp heic avif ico pdf gif jp2 qoi tga", "jpg": "png pdf tiff", "pdf": "txt html svg png",
    "eps": "pdf png", "mp4": "mkv webm mp3 gif mov avi wmv mpg ogv ts 3gp", "avi": "mp4",
    "wav": "mp3 flac opus ogg m4a wma ac3 aiff", "srt": "vtt ass", "json": "yaml csv xlsx", "yaml": "json",
    "toml": "json yaml csv", "ttf": "woff woff2", "zip": "7z tar.gz tar.zst", "tar.gz": "zip",
}


def make_table_pdf(path: Path) -> None:
    """PDF con una tabella a righe e colonne disegnate (per PDF -> CSV/XLSX/JSON)."""
    import pymupdf
    rows = [["Nome", "Eta", "Citta"], ["Anna", "30", "Roma"], ["Luca", "25", "Milano"]]
    with pymupdf.open() as doc:
        page = doc.new_page()
        for r in range(len(rows) + 1):
            page.draw_line((72, 100 + r * 24), (432, 100 + r * 24))
        for c in range(4):
            page.draw_line((72 + c * 120, 100), (72 + c * 120, 172))
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                page.insert_text((78 + c * 120, 116 + r * 24), cell, fontsize=11)
        doc.save(path)


FODS = """<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"
 office:version="1.3" office:mimetype="application/vnd.oasis.opendocument.spreadsheet"><office:body><office:spreadsheet>
<table:table table:name="Spese"><table:table-row><table:table-cell office:value-type="string"><text:p>Voce</text:p></table:table-cell>
<table:table-cell office:value-type="string"><text:p>Euro</text:p></table:table-cell></table:table-row>
<table:table-row><table:table-cell office:value-type="string"><text:p>Libri</text:p></table:table-cell>
<table:table-cell office:value-type="float" office:value="42"><text:p>42</text:p></table:table-cell></table:table-row></table:table>
<table:table table:name="Entrate"><table:table-row><table:table-cell office:value-type="string"><text:p>Borsa</text:p></table:table-cell>
</table:table-row></table:table></office:spreadsheet></office:body></office:document>
"""


def check_fonts() -> tuple[int, list]:
    """I caratteri commerciali piu' usati hanno un sostituto (fonts.conf)."""
    wanted = {"Gill Sans MT": "Gillius ADF", "Century Gothic": "URW Gothic", "Garamond": "EB Garamond",
              "Calibri": "Carlito", "Segoe UI": "Open Sans"}
    ok, failed = 0, []
    for family, expected in wanted.items():
        got = subprocess.run(["fc-match", "-f", "%{family}", family], capture_output=True, text=True).stdout
        if expected.lower() in got.lower():
            ok += 1
            print(f"ok   carattere {family:16} -> {got.split(',')[0]}")
        else:
            failed.append(["font", family])
            print(f"FAIL carattere {family:16} -> {got} (atteso {expected})")
    return ok, failed


def sh(d: Path, *cmd: str) -> None:
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=d)


def make_pdf_samples(d: Path) -> None:
    """I campioni dell'immagine "solo PDF", senza Pandoc, ImageMagick e gli altri programmi."""
    import pymupdf
    make_table_pdf(d / "tabella.pdf")
    with pymupdf.open() as doc:
        doc.new_page(width=320, height=200).insert_text((20, 100), "Testo da riconoscere", fontsize=24)
        doc.save(d / "s.pdf")
        pix = doc[0].get_pixmap(dpi=200)
        pix.save(d / "s.png")
        pix.save(d / "s.jpg")
        doc.new_page(width=320, height=200)
        doc.delete_page(0)
        doc[0].insert_image(doc[0].rect, filename=str(d / "s.png"))
        doc.save(d / "scan.pdf")
    sh(d, "gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=eps2write", "-sOutputFile=s.eps", "s.pdf")


def make_samples(d: Path) -> None:
    (d / "s.md").write_text("# Titolo\n\nCiao **mondo** con *corsivo* e una lista:\n\n- uno\n- due\n\n"
                            "| a | b |\n|---|---|\n| 1 | 2 |\n")
    (d / "s.txt").write_text("Riga uno\nRiga due àèìòù\n")
    (d / "s.csv").write_text("nome;eta\nAnna;30\nLuca;25\n")
    (d / "s.html").write_text("<html><body><h1>Ciao</h1><p>Paragrafo <b>forte</b></p></body></html>")
    (d / "s.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80">'
                             '<rect width="120" height="80" fill="#e5322d"/><circle cx="60" cy="40" r="25" fill="#fff"/></svg>')
    sh(d, "pandoc", "-s", "s.md", "-o", "s.docx")
    sh(d, "pandoc", "-s", "s.md", "-o", "s.epub", "--metadata", "title=Prova")
    # slide vere (testo selezionabile, pagine 16:9) per PDF -> Word/PowerPoint
    sh(d, "pandoc", "s.md", "-o", "slide.pptx")
    sh(d, "soffice", f"-env:UserInstallation={(d / 'lo').as_uri()}", "--headless", "--convert-to", "pdf", "slide.pptx")
    sh(d, "magick", "-size", "320x200", "gradient:red-blue", "s.png")
    make_table_pdf(d / "tabella.pdf")
    sh(d, "magick", "s.png", "s.jpg")
    sh(d, "magick", "s.png", "s.pdf")
    sh(d, "magick", "s.png", "s.eps")
    sh(d, "magick", "-size", "800x400", "xc:white", "-pointsize", "48", "-annotate", "+40+200", "Testo da riconoscere",
       "scan.pdf")  # una "scansione": solo immagine, niente testo
    (d / "s.srt").write_text("1\n00:00:01,000 --> 00:00:03,000\nCiao mondo\n\n2\n00:00:04,000 --> 00:00:06,000\nSeconda riga\n")
    (d / "s.json").write_text('{"persone": [{"nome": "Anna", "eta": 30, "tag": ["a", "b"]}, {"nome": "Luca", "eta": 25}]}')
    (d / "s.yaml").write_text("titolo: Prova\nelementi:\n  - uno\n  - due\n")
    (d / "s.toml").write_text('titolo = "Prova"\n[[persone]]\nnome = "Anna"\n[[persone]]\nnome = "Luca"\n')
    fonts = sorted(Path("/usr/share/fonts").rglob("*.ttf"))
    if fonts:
        shutil.copy(fonts[0], d / "s.ttf")
    lavfi = ["-f", "lavfi", "-i", "testsrc=duration={0}:size=320x240:rate=25", "-f", "lavfi", "-i",
             "sine=frequency=440:duration={0}"]
    sh(d, "ffmpeg", "-v", "error", *[a.format(3) for a in lavfi], "-c:v", "libx264", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-shortest", "s.mp4")
    sh(d, "ffmpeg", "-v", "error", *[a.format(2) for a in lavfi], "-c:v", "mpeg4", "-c:a", "mp3", "-shortest", "s.avi")
    sh(d, "ffmpeg", "-v", "error", "-i", "s.mp4", "-vn", "-c:a", "pcm_s16le", "s.wav")
    (d / "dir").mkdir()
    (d / "dir" / "a.txt").write_text("a")
    sh(d, "bsdtar", "-a", "-cf", "s.zip", "dir")
    sh(d, "bsdtar", "-a", "-cf", "s.tar.gz", "dir")
    # 2.6: Excel con due fogli (ODS piatto), diagramma Graphviz, email con allegato, video con sottotitoli
    (d / "fogli.fods").write_text(FODS)
    (d / "s.gv").write_text('digraph G { rankdir=LR; Convertitore -> PDF; Convertitore -> Word [label="2.6"]; }')
    from email.message import EmailMessage
    mail = EmailMessage()
    mail["Subject"], mail["From"], mail["To"] = "Prova", "anna@example.org", "luca@example.org"
    mail.set_content("Testo della mail di prova.")
    mail.add_alternative("<p>Testo della <b>mail</b> di prova. <img src='https://example.org/pixel.gif'></p>",
                         subtype="html")
    mail.add_attachment((d / "s.png").read_bytes(), maintype="image", subtype="png", filename="foto.png")
    (d / "s.eml").write_bytes(bytes(mail))
    sh(d, "ffmpeg", "-v", "error", "-i", "s.mp4", "-i", "s.srt", "-map", "0", "-map", "1", "-c", "copy", "-c:s", "srt",
       "-metadata:s:s:0", "language=ita", "sottotitoli.mkv")
    # conversione in blocco: documenti e un'immagine in PDF, l'audio va saltato
    (d / "lotto").mkdir()
    for f in ("s.md", "s.txt", "s.png", "s.wav"):
        shutil.copy(d / f, d / "lotto" / f)
    sh(d, "bsdtar", "-a", "-cf", "lotto.zip", "lotto")


class Api:
    def __init__(self, base: str, key: str = ""):
        self.base = base.rstrip("/")
        self.auth = {"apikey": key} if key else {}  # chiave con i permessi formats, convert e jobs

    def get(self, path: str) -> dict:
        with urllib.request.urlopen(urllib.request.Request(self.base + path, headers=self.auth), timeout=30) as r:
            return json.load(r)

    def post(self, url: str, fields: dict[str, str], files: list[tuple[str, Path]], raw: bool = False):
        b = uuid.uuid4().hex
        body = b"".join(f"--{b}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode()
                        for k, v in fields.items())
        for name, path in files:
            body += (f"--{b}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{path.name}\"\r\n"
                     "Content-Type: application/octet-stream\r\n\r\n").encode() + path.read_bytes() + b"\r\n"
        body += f"--{b}--\r\n".encode()
        req = urllib.request.Request(self.base + url, body, {"Content-Type": f"multipart/form-data; boundary={b}", **self.auth})
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.read() if raw else json.load(r)

    def post_file(self, path: Path, target: str) -> dict:
        return self.post("/api/jobs", {"target": target}, [("file", path)])

    def delete(self, job: str) -> None:
        urllib.request.urlopen(urllib.request.Request(f"{self.base}/api/jobs/{job}", method="DELETE", headers=self.auth), timeout=30)

    def wait(self, job: str, limit: float = 600) -> dict:
        end = time.time() + limit
        while time.time() < end:
            st = self.get(f"/api/jobs/{job}")
            if st["state"] in ("done", "error"):
                return st
            time.sleep(0.5)
        return {"state": "error", "error": "tempo del test scaduto"}


def form_pdf() -> bytes:
    """Un PDF con un campo di testo «nome», scritto a mano: qui non serve nessuna libreria."""
    objs = [b"<</Type/Catalog/Pages 2 0 R/AcroForm<</Fields[4 0 R]/DA(/Helv 12 Tf 0 g)/DR<</Font<</Helv 5 0 R>>>>>>>>",
            b"<</Type/Pages/Kids[3 0 R]/Count 1>>", b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Annots[4 0 R]>>",
            b"<</Type/Annot/Subtype/Widget/FT/Tx/T(nome)/F 4/P 3 0 R/Rect[20 150 200 170]/DA(/Helv 12 Tf 0 g)>>",
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>"]
    out, at = b"%PDF-1.7\n", []
    for i, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj%sendobj\n" % (i, o)
    table = b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"xref\n0 6\n0000000000 65535 f \n" + table + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n" % len(out)


def pdf_cases(d: Path) -> list[tuple[str, dict, list[Path]]]:
    one, scan = d / "s.pdf", d / "scan.pdf"
    three = d / "tre.pdf"
    sh(d, "qpdf", "--empty", "--pages", "s.pdf", "s.pdf", "scan.pdf", "--", "tre.pdf")
    locked, broken, form = d / "chiuso.pdf", d / "rotto.pdf", d / "modulo.pdf"
    sh(d, "qpdf", "--encrypt", "prova", "prova", "256", "--", "tre.pdf", "chiuso.pdf")
    data = three.read_bytes()
    broken.write_bytes(data[:data.rindex(b"startxref")])  # senza la fine: molti lettori non lo aprono
    form.write_bytes(form_pdf())
    return [("merge", {}, [one, scan]), ("split", {}, [three]), ("split", {"pages": "1-2, 3"}, [three]),
            ("extract", {"pages": "2-"}, [three]), ("remove", {"pages": "1"}, [three]),
            ("rotate", {"angle": "90", "pages": "1"}, [three]), ("compress", {"level": "high"}, [three]),
            ("ocr", {"lang": "ita+eng"}, [scan]), ("redact", {"areas": '[{"page": 1, "box": [0, 0, 1, 0.5]}]'}, [three]), ("compare", {}, [three, one]),
            ("sign", {"image": d / "s.png"}, [three]), ("sign", {"image": d / "s.png"}, [scan]),
            ("merge", {}, [one, d / "s.jpg"]), ("split", {"every": "2"}, [three]), ("compress", {"level": "low", "gray": "true"}, [three]),
            ("ocr", {"lang": "ita", "deskew": "true"}, [scan]), ("organize", {"order": "3, 1r90, 1"}, [three]),
            ("protect", {"password": "prova"}, [three]), ("unlock", {"password": "prova"}, [locked]),
            ("metadata", {"title": "Prova", "clean": "true"}, [three]),
            ("stamp", {"numbers": "true", "watermark": "BOZZA", "header": "{file}", "logo": d / "s.png"}, [three]),
            ("annotate", {"marks": '[{"page": 1, "type": "rect", "box": [0.1, 0.1, 0.4, 0.3]}, {"page": 2, "type": "text", "box": [0.1, 0.5, 0.6, 0.6], "text": "ciao"}]'}, [three]),
            ("fill", {"values": '{"nome": "Prova"}', "flatten": "true"}, [form]),
            ("resize", {"paper": "a5"}, [three]), ("resize", {"mode": "trim"}, [three]), ("nup", {"layout": "2"}, [three]),
            ("nup", {"layout": "booklet"}, [three]), ("images", {"paper": "a4"}, [d / "s.png", d / "s.jpg"]),
            ("scan", {"mode": "bw"}, [d / "s.jpg"]), ("extract_images", {}, [scan]), ("xournal", {}, [three]),
            ("xournal", {"mode": "images"}, [three]), ("pdfa", {}, [three]), ("repair", {}, [broken]),
            ("chain", {"steps": json.dumps([{"tool": "ocr"}, {"tool": "stamp", "options": {"numbers": True}}, {"tool": "compress"},
                                            {"tool": "convert", "target": "txt"}])}, [scan]),
            ("chain", {"steps": '[{"tool": "resize", "options": {"paper": "a5"}}, {"tool": "pdfa"}]'}, [d / "s.jpg", three])]


def run_pdf_tools(api: Api, d: Path) -> tuple[int, list]:
    available = {t["name"] for t in api.get("/api/pdf")["tools"]}
    ok, failed = 0, []
    for tool, opts, files in pdf_cases(d):
        if tool not in available:
            print(f"--   pdf {tool:8} non disponibile su questo server")
            continue
        label = f"pdf {tool:8} {' '.join(f'{k}={getattr(v, "name", v)}' for k, v in opts.items())[:90]}"
        try:
            extra = [(k, v) for k, v in opts.items() if isinstance(v, Path)]  # opzioni che sono file (firma)
            st = api.wait(api.post(f"/api/pdf/{tool}", {k: v for k, v in opts.items() if not isinstance(v, Path)},
                                   [("files", f) for f in files] + extra)["id"])
        except Exception as e:  # noqa: BLE001
            st = {"state": "error", "error": str(e)}
        if st["state"] == "done":
            ok += 1
            print(f"ok   {label:32} {st['size']:>9} B  {st['out_name']}  {st.get('note', '')}")
            api.delete(st["id"])
        else:
            failed.append(["pdf", tool])
            print(f"FAIL {label:32} {st.get('error', '')[:300]}")
    return ok, failed


def option_cases(d: Path) -> list[tuple[Path, str, dict]]:
    return [(d / "s.png", "jpg", {"quality": 70, "max_size": 160, "strip": True}),
            (d / "s.jpg", "jpg", {"max_size": 100}),
            (d / "s.mp4", "mp4", {"start": "1", "height": "360", "video_quality": "low", "audio_bitrate": "96"}),
            (d / "s.mp4", "gif", {"end": "1.5", "height": "360"}),
            (d / "s.wav", "mp3", {"end": "2", "audio_bitrate": "64", "mono": True}),
            (d / "tre.pdf", "png", {"pages": "2-3", "dpi": "72"}),
            (d / "slide.pdf", "docx", {}), (d / "slide.pdf", "docx", {"layout": "exact"}),
            (d / "slide.pdf", "pptx", {}), (d / "slide.pdf", "pptx", {"layout": "exact"}),
            (d / "tabella.pdf", "xlsx", {}), (d / "tabella.pdf", "csv", {}),
            (d / "lotto.zip", "pdf", {}),
            # 2.6: OCR automatico, un CSV per foglio, Graphviz, email, sottotitoli estratti e aggiunti
            (d / "scan.pdf", "docx", {}), (d / "scan.pdf", "txt", {}),
            (d / "fogli.fods", "csv", {}), (d / "s.gv", "svg", {}), (d / "s.gv", "png", {}), (d / "s.gv", "pdf", {}),
            (d / "s.eml", "pdf", {}), (d / "s.eml", "zip", {}), (d / "s.eml", "md", {}),
            (d / "sottotitoli.mkv", "srt", {}), (d / "sottotitoli.mkv", "txt", {}),
            (d / "s.mp4", "mp4", {}, [("subtitles", d / "s.srt")]),
            (d / "s.mp4", "mkv", {"burn_subtitles": True}, [("subtitles", d / "s.srt")]),
            (d / "s.docx", "pdf", {}), (d / "s.md", "html", {}), (d / "s.avi", "avi", {})]


def run_plico(api: Api, d: Path) -> tuple[int, list]:
    """I vecchi indirizzi di Plico (se accesi) rispondono subito con il file."""
    ok, failed = 0, []
    for op, fields, name, start in (("compress", {"level": "high"}, "tre.pdf", b"%PDF"), ("split", {"mode": "every"}, "tre.pdf", b"PK"),
                                    ("pdf2img", {"format": "jpg", "dpi": "72", "ranges": "1"}, "tre.pdf", b"\xff\xd8"),
                                    ("chain", {"steps": '[{"op": "rotate", "angle": 90}, {"op": "repair"}]'}, "tre.pdf", b"%PDF")):
        try:
            data = api.post(f"/api/{op}", fields, [("files" if op == "chain" else "file", d / name)], raw=True)
            good = data.startswith(start)
        except urllib.error.HTTPError as e:
            if e.code in (404, 405):
                print("--   vecchi indirizzi di Plico spenti (PLICO_API)")
                return 0, []
            data, good = e.read()[:200], False
        ok += good
        print(f"{'ok  ' if good else 'FAIL'} Plico /api/{op:9} {len(data):>9} B{'' if good else f'  {data[:200]!r}'}")
        if not good:
            failed.append(["plico", op])
    return ok, failed


def run_options(api: Api, d: Path) -> tuple[int, list]:
    """Conversioni con le opzioni e anteprima di ogni risultato (se il server le ha)."""
    ok, failed = 0, []
    formats = api.get("/api/formats")
    known = {**formats["inputs"], **(formats.get("same") or {})}
    for f, target, opts, *extra in option_cases(d):
        extra_files = extra[0] if extra else []
        label = f"{f.name:8} -> {target:4} {json.dumps(opts)[:30]}{' +' + extra_files[0][1].name if extra_files else ''}"
        if not f.exists() or (formats.get("edition") == "pdf" and target not in known.get(f.suffix[1:], [])):
            continue
        try:
            fields = {"target": target, **({"options": json.dumps(opts)} if opts else {})}
            st = api.wait(api.post("/api/jobs", fields, [("file", f), *extra_files])["id"])
            kind = ""
            if st["state"] == "done" and st.get("preview"):
                req = urllib.request.Request(f"{api.base}/api/jobs/{st['id']}/preview", headers=api.auth)
                with urllib.request.urlopen(req, timeout=600) as r:
                    kind = f"anteprima {st['preview']} {len(r.read())} B"
        except Exception as e:  # noqa: BLE001
            st = {"state": "error", "error": str(e)}
        if st["state"] == "done":
            ok += 1
            print(f"ok   {label:52} {st['size']:>9} B  {kind}  {st.get('note', '')}")
            api.delete(st["id"])
        else:
            failed.append([f.name, target])
            print(f"FAIL {label:52} {st.get('error', '')[:300]}")
    return ok, failed


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--url", default=os.environ.get("CONVERTER_URL", "http://127.0.0.1:8080"))
    p.add_argument("--key", default=os.environ.get("CONVERTER_API_KEY", ""),
                   help="chiave API, se nella pagina /admin la chiave e' obbligatoria")
    p.add_argument("--all", action="store_true", help="prova tutte le destinazioni possibili dei campioni")
    p.add_argument("--write-disabled", action="store_true", help="salva le conversioni fallite in disabled.json")
    args = p.parse_args()

    api = Api(args.url, args.key)
    d = Path(tempfile.mkdtemp(prefix="selftest-"))
    pdf_failed: list = []
    try:
        formats = api.get("/api/formats")
        only_pdf = formats.get("edition") == "pdf"
        (make_pdf_samples if only_pdf else make_samples)(d)
        formats = formats["inputs"]
        pairs = []
        for f in sorted(d.glob("s.*")):
            src = f.name[2:]
            wanted = formats.get(src, []) if args.all else SAMPLE_TARGETS.get(src, "").split()
            pairs += [(f, t) for t in wanted if t in formats.get(src, [])]

        ok, failed = 0, []
        for i in range(0, len(pairs), BATCH):  # a gruppi: il server rifiuta oltre MAX_QUEUE lavori
            jobs = []
            for f, t in pairs[i:i + BATCH]:
                try:
                    jobs.append((f, t, api.post_file(f, t)["id"]))
                except Exception as e:  # noqa: BLE001
                    print(f"FAIL {f.name:10} -> {t:6} {e}")
                    failed.append([f.name[2:], t])
            for f, t, job in jobs:
                st = api.wait(job)
                if st["state"] == "done":
                    ok += 1
                    print(f"ok   {f.name:10} -> {t:6} {st['size']:>9} B  {st['out_name']}")
                else:
                    failed.append([f.name[2:], t])
                    print(f"FAIL {f.name:10} -> {t:6} {st.get('error', '')[:300]}")
                api.delete(job)
        pdf_ok, pdf_failed = run_pdf_tools(api, d)
        ok += pdf_ok
        old_ok, old_failed = run_plico(api, d)
        ok += old_ok
        pdf_failed += old_failed
        opt_ok, opt_failed = run_options(api, d)
        ok += opt_ok
        pdf_failed += opt_failed
        if not only_pdf and shutil.which("fc-match") and Path("/etc/fonts/conf.d/60-universal-converter.conf").exists():
            font_ok, font_failed = check_fonts()  # solo dentro l'immagine, dove gira il servizio
            ok += font_ok
            pdf_failed += font_failed
    finally:
        shutil.rmtree(d, ignore_errors=True)

    print(f"\n{ok} riuscite, {len(failed) + len(pdf_failed)} fallite")
    if args.write_disabled:
        out = Path(os.environ.get("WORK_DIR", "/work")) / "disabled.json"
        out.write_text(json.dumps(failed))
        print(f"Scritto {out}: riavvia il servizio per applicarlo")
    return 1 if failed or pdf_failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
