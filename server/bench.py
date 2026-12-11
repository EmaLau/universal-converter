#!/usr/bin/env python3
"""Prove di prestazioni: confronta il modo attuale con le alternative, per tempo, dimensione e fedelta'.

    docker run --rm -v "$PWD/server:/src:ro" --entrypoint python3 universal-converter:prove /src/bench.py [png heic yaml lo]

Non fa parte del servizio: serve a decidere quali modifiche portare in tools.py. I file creati sono temporanei.
"""
from __future__ import annotations

import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RUNS = int(os.environ.get("RUNS", "3"))


def sh(*cmd, ok=True) -> str:
    p = subprocess.run([str(c) for c in cmd], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=600)
    if ok and p.returncode:
        raise RuntimeError(f"{cmd[0]} -> {p.returncode}: {(p.stderr or p.stdout)[-300:]}")
    return p.stdout + p.stderr


def timed(fn, before=None) -> float:
    """Mediana in millisecondi; `before` prepara ogni giro e non viene contato."""
    ms = []
    for _ in range(RUNS):
        if before:
            before()
        t = time.perf_counter()
        fn()
        ms.append((time.perf_counter() - t) * 1000)
    return statistics.median(ms)


def row(name: str, ms: float, extra: str = "") -> None:
    print(f"  {name:<38}{ms:>9.0f} ms   {extra}", flush=True)


def psnr(a: Path, b: Path) -> str:
    """Fedelta' rispetto all'originale in dB (piu' alto = meglio; inf = pixel identici)."""
    m = re.search(r"inf|[\d.]+", sh("magick", "compare", "-metric", "PSNR", a, b, "null:", ok=False))
    return m.group(0) if m else "?"


def photo(d: Path) -> Path:
    """12 MP con sfumature, bordi netti e rumore: piu' simile a una foto di un plasma liscio."""
    f = d / "foto.jpg"
    sh("magick", "-seed", "7", "-size", "4032x3024", "plasma:blue-tomato", "(", "-size", "4032x3024",
       "pattern:checkerboard", "-scale", "400%", "-crop", "4032x3024+0+0", "+repage", ")", "-compose", "blend",
       "-define", "compose:args=15", "-composite", "-attenuate", "0.15", "+noise", "Gaussian", "-quality", "92", f)
    return f


def images(d: Path):
    """Foto da provare: quelle in BENCH_PHOTOS, altrimenti una sintetica."""
    given = os.environ.get("BENCH_PHOTOS")
    return sorted(p for p in Path(given).iterdir() if p.is_file()) if given else [photo(d)]


def bench_png(d: Path) -> None:
    for f in images(d):
        print(f"\nPNG da {f.name} ({f.stat().st_size / 1e6:.1f} MB)")
        ref = d / "ref.png"
        for name, opts in [("attuale", []), *((f"compression-level={n}", ["-define", f"png:compression-level={n}"])
                                              for n in (1, 2, 3, 4, 5))]:
            out = d / "o.png"
            ms = timed(lambda: sh("magick", f"{f}[0]", "-auto-orient", *opts, out))
            if not opts:
                shutil.copy(out, ref)
            same = sh("magick", "compare", "-metric", "AE", ref, out, "null:", ok=False).split()[0] == "0"
            row(name, ms, f"{out.stat().st_size / 1e6:6.1f} MB   pixel identici: {'si' if same else 'NO'}")


def bench_heic(d: Path) -> None:
    for f in images(d):
        print(f"\nHEIC da {f.name} ({f.stat().st_size / 1e6:.1f} MB), qualita' 90")
        out = d / "o.heic"
        ms = timed(lambda: sh("magick", f"{f}[0]", "-auto-orient", "-quality", "90", out))
        row("attuale (magick)", ms, f"{out.stat().st_size / 1e6:6.2f} MB   PSNR {psnr(f, out)}")
        if not shutil.which("heif-enc"):
            print("  heif-enc non installato (pacchetto libheif-examples)")
            continue
        for preset in ("slow", "medium", "fast", "veryfast", "ultrafast"):
            ms = timed(lambda: sh("heif-enc", "-q", "90", "-p", f"preset={preset}", "-o", out, f))
            row(f"heif-enc preset={preset}", ms, f"{out.stat().st_size / 1e6:6.2f} MB   PSNR {psnr(f, out)}")


def bench_yaml(d: Path) -> None:
    import datetime

    import yaml
    print(f"\nYAML (libreria C disponibile: {yaml.__with_libyaml__})")
    random.seed(7)
    big = [{"id": i, "nome": f"riga {i}", "v": i * 1.5, "tag": ["a", "b"], "nota": None} for i in range(20000)]
    text = yaml.safe_dump(big, allow_unicode=True, sort_keys=False, default_flow_style=False)
    for name, load, dump in (("attuale (Python)", yaml.SafeLoader, yaml.SafeDumper),
                             ("libyaml (C)", yaml.CSafeLoader, yaml.CSafeDumper)):
        row(f"{name}: lettura", timed(lambda: yaml.load(text, Loader=load)), f"{len(text) / 1e6:.1f} MB")
        row(f"{name}: scrittura", timed(lambda: yaml.dump(big, Dumper=dump, allow_unicode=True, sort_keys=False,
                                                          default_flow_style=False)))
    # casi difficili: il risultato deve essere lo stesso
    hard = {"accenti": "perché è così", "emoji": "📦 🚀", "lunga": "parola " * 60, "righe": "uno\ndue\n\n  tre\n",
            "finto numero": "0123", "finto bool": "no", "data": datetime.date(2026, 12, 11), "vuota": "", "spazi": "  x ",
            "due punti": "a: b # c", "tab": "a\tb", "nbsp": "a b c", "int": 2**70, "float": [1e300, float("inf")],
            "annidati": [[1, [2, {"k": []}]], {}]}
    py = yaml.safe_dump(hard, allow_unicode=True, sort_keys=False, default_flow_style=False)
    c = yaml.dump(hard, Dumper=yaml.CSafeDumper, allow_unicode=True, sort_keys=False, default_flow_style=False)
    print(f"  casi difficili: testo identico {py == c}, riletto uguale "
          f"{yaml.load(c, Loader=yaml.CSafeLoader) == hard and yaml.safe_load(c) == hard}")
    if py != c:
        for a, b in zip(py.splitlines(), c.splitlines()):
            if a != b:
                print(f"    Python: {a[:90]!r}\n    C:      {b[:90]!r}")
                break
    for bad in ("a: [1, 2", "a: b: c", "\t- x", "a: \x00", "- &a [*a]", "!!python/object:os.system x"):
        res = []
        for loader in (yaml.SafeLoader, yaml.CSafeLoader):
            try:
                yaml.load(bad, Loader=loader)
                res.append("accettato")
            except yaml.YAMLError:
                res.append("rifiutato")
            except Exception as e:  # noqa: BLE001
                res.append(type(e).__name__)
        print(f"  non valido {bad!r:<34} Python {res[0]}, C {res[1]}{'' if res[0] == res[1] else '   <-- DIVERSI'}")


def bench_lo(d: Path) -> None:
    print("\nLibreOffice, documento minimo -> PDF")
    (d / "a.md").write_text("# Prova\n\nTesto di prova, perché no.\n\n- uno\n- due\n")
    doc, out, tpl, prof = d / "a.docx", d / "lo", d / "modello", d / "profilo"
    sh("pandoc", d / "a.md", "-o", doc)

    def convert(profile: Path, dest: Path = out):
        sh("soffice", f"-env:UserInstallation={profile.as_uri()}", "--headless", "--norestore", "--nolockcheck",
           "--convert-to", "pdf", "--outdir", dest, doc)
        if not (dest / "a.pdf").stat().st_size:
            raise RuntimeError("PDF vuoto")
    convert(tpl)
    size = sum(f.stat().st_size for f in tpl.rglob("*") if f.is_file())
    print(f"  profilo modello: {size / 1e3:.0f} kB, {sum(1 for _ in tpl.rglob('*'))} elementi")
    clean = lambda: (shutil.rmtree(prof, ignore_errors=True), shutil.rmtree(out, ignore_errors=True))
    row("attuale (profilo nuovo)", timed(lambda: convert(prof), clean))
    text = sh("pdftotext", "-layout", out / "a.pdf", "-")
    row("copia del profilo modello", timed(lambda: (shutil.copytree(tpl, prof), convert(prof)), clean),
        "")
    print(f"  testo del PDF identico: {text == sh('pdftotext', '-layout', out / 'a.pdf', '-')}")

    def parallel(n=8, workers=4):
        def one(i):
            p = d / f"par{i}"
            shutil.copytree(tpl, p)
            convert(p, d / f"pout{i}")
            shutil.rmtree(p)
            shutil.rmtree(d / f"pout{i}")
        with ThreadPoolExecutor(workers) as ex:
            list(ex.map(one, range(n)))
    row("8 lavori, 4 in parallelo, con modello", timed(parallel))


if __name__ == "__main__":
    tests = {"png": bench_png, "heic": bench_heic, "yaml": bench_yaml, "lo": bench_lo}
    for t in sys.argv[1:] or tests:
        with tempfile.TemporaryDirectory(prefix="bench-") as tmp:
            tests[t](Path(tmp))
