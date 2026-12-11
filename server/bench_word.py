#!/usr/bin/env python3
"""PDF -> Word: pdf2docx contro le alternative. Vedi campioni/risultati/ per i risultati.

    bench_word.py [motore...]      con /in (PDF), /out (risultati) e gli ambienti di prova in /v

Ogni Word viene reimpaginato con LibreOffice e confrontato con il PDF di partenza:
  parole   parole giuste in tutto il documento (F1)
  ordine   parole nella stessa sequenza (ordine di lettura)
  pagina   parole sulla pagina giusta (F1, media delle pagine)
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from bench_python import f1, words

IN, OUT = Path("/in"), Path("/out")
OLD = ("import sys,logging;logging.disable(logging.WARNING);from pdf2docx import Converter;"
       "c=Converter(sys.argv[1]);c.convert(sys.argv[2]);c.close()")
SPACES = ("import sys,logging;logging.disable(logging.WARNING);import pdf2docx.text.Spans as S;"
          "S.Spans.restore=lambda self,raws:([self.append(S.ImageSpan(r) if 'image' in r else S.TextSpan(r)) for r in raws],self)[1];")
EXACT = "import sys;from exactdoc import convert;convert(sys.argv[1],sys.argv[2]{})"
LLM = "import sys,pymupdf4llm,pathlib;pathlib.Path(sys.argv[2]).write_text(pymupdf4llm.to_markdown(sys.argv[1]))"
DOCLING = ("import sys;from docling.document_converter import DocumentConverter,PdfFormatOption;"
           "from docling.datamodel.pipeline_options import PdfPipelineOptions;from docling.datamodel.base_models import InputFormat;"
           "o=PdfPipelineOptions(artifacts_path='/models');o.do_ocr=False;o.generate_picture_images=True;o.images_scale=2;"
           "r=DocumentConverter(format_options={InputFormat.PDF:PdfFormatOption(pipeline_options=o)}).convert(sys.argv[1]);"
           "from docling_core.types.doc import ImageRefMode;r.document.save_as_html(sys.argv[2],image_mode=ImageRefMode.EMBEDDED)")


def sh(*cmd, cwd=None, timeout=300):
    return subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout, cwd=cwd)


def py(env, code, *a):
    return lambda i, o, d: sh(f"/v/{env}/bin/python" if env else "python3", "-c", code, i, o, *a)


def via(step, ext, reader):
    def go(i, o, d):
        mid = d / f"m.{ext}"
        p = step(i, mid, d)
        return p if p.returncode else sh("pandoc", "-f", reader, mid, "-o", o, cwd=d)
    return go


def writer(i, o, d):
    p = sh("soffice", f"-env:UserInstallation=file://{d}/lw", "--headless", "--infilter=writer_pdf_import",
           "--convert-to", "docx:MS Word 2007 XML", "--outdir", d / "w", i)
    f = d / "w" / f"{i.stem}.docx"
    if f.exists():
        shutil.move(f, o)
    return p


ENGINES = {
    "pdf2docx-0.5.8": py("", OLD),
    "0.5.8+spazi": py("", SPACES + OLD),
    "spazi+no-finte": py("", SPACES + OLD.replace("convert(sys.argv[2])", "convert(sys.argv[2],parse_stream_table=False)")),
    "pdf2docx-0.5.13": py("p9", OLD),
    "healer": lambda i, o, d: sh("/v/healer/bin/pdf2docx-heal", i, "-o", o),
    "healer-editable": lambda i, o, d: sh("/v/healer/bin/pdf2docx-heal", i, "-o", o, "--mode", "editable"),
    "pdf2docx-plus": lambda i, o, d: sh("/v/plus/bin/python", "-c", "import sys;from pdf2docx_plus import Converter;c=Converter(sys.argv[1]);c.convert(sys.argv[2]);c.close()", i, o),
    "exactdoc": py("exact", EXACT.format(",refine_rounds=0,oracle='none'")),
    "exactdoc+LO": py("exact", EXACT.format("")),
    "libreoffice": writer,
    "pymupdf4llm": via(py("llm", LLM), "md", "gfm"),
    "docling": via(py("docling", DOCLING), "html", "html"),
}


def page_words(pdf) -> list[list[str]]:
    return [words(p) for p in sh("pdftotext", "-enc", "UTF-8", pdf, "-").stdout.split("\f")[:-1]]


def measure(pdf: Path, docx: Path, d: Path) -> dict:
    sh("soffice", f"-env:UserInstallation=file://{d}/lo", "--headless", "--convert-to", "pdf", "--outdir", d / "r", docx)
    a, b = page_words(pdf), page_words(d / "r" / f"{docx.stem}.pdf")
    fa, fb = sum(a, []), sum(b, [])
    xml = re.sub(r"<mc:Fallback>.*?</mc:Fallback>", "", zipfile.ZipFile(docx).read("word/document.xml").decode(), flags=re.S)
    paras = [len(re.sub(r"<[^>]+>", "", p)) for p in re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)]
    return {"parole": f1(fa, fb)[2], "ordine": difflib.SequenceMatcher(None, fa, fb, autojunk=False).ratio(),
            "pagina": statistics.mean(f1(x, b[n] if n < len(b) else [])[2] for n, x in enumerate(a) if x),
            "pagine": [len(a), len(b)], "titoli": len(re.findall(r'<w:pStyle w:val="(?:Heading|Titolo)', xml)),
            "tabelle": xml.count("<w:tbl>"), "caselle": xml.count("<w:txbxContent>") + xml.count("<w:framePr"),
            "immagini": xml.count("<pic:pic"), "paragrafo": statistics.median([p for p in paras if p > 20] or [0]),
            "kB": docx.stat().st_size // 1024}


if __name__ == "__main__":
    for name in sys.argv[1:] or ENGINES:
        for pdf in sorted(IN.glob("*.pdf")):
            with tempfile.TemporaryDirectory() as tmp:
                d, out = Path(tmp), OUT / f"{pdf.stem}.{name}.docx"
                out.unlink(missing_ok=True)
                t = time.perf_counter()
                r = {"motore": name, "file": pdf.stem}
                try:
                    p = ENGINES[name](pdf, out, d)
                    r["s"] = round(time.perf_counter() - t, 2)
                    if out.exists():
                        r |= measure(pdf, out, d)
                    else:
                        r["errore"] = (p.stderr or p.stdout).strip()[-250:]
                except subprocess.TimeoutExpired:
                    r["errore"] = "tempo scaduto"
                except Exception as e:  # noqa: BLE001
                    r["errore"] = f"{type(e).__name__}: {e}"[:250]
            with (OUT / "risultati.jsonl").open("a") as fh:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(json.dumps(r, ensure_ascii=False), flush=True)
