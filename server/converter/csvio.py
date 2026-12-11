"""Lettura dei CSV/TSV uguale per tutti i convertitori: codifica, separatore, intestazioni e codici da non toccare.

Excel in italiano salva i CSV con il punto e virgola e in Windows-1252 (oppure in UTF-16, come "Testo Unicode").
CAP, telefoni e altri codici sembrano numeri ma non lo sono: scritti come numeri perdono gli zeri iniziali.
"""
from __future__ import annotations

import codecs
import csv
import io
import re
from pathlib import Path

MAX_PREPARE = 100 * 1024 * 1024  # oltre questa dimensione il file non si legge tutto in memoria

# Testo che un foglio di calcolo cambierebbe leggendolo come numero: zeri iniziali, prefisso +, codici come 12E5,
# piu' di 15 cifre (Excel azzera le altre).
CODE = re.compile(r"[+-]?0\d+|\+\d+|\d+[eE]\d+|[+-]?\d{16,}")
NUMBER = re.compile(r"-?(?:0|[1-9]\d*)(?:\.\d+)?")


def decode(raw: bytes) -> str:
    """UTF-16 (con BOM), UTF-8 oppure Windows-1252. UnicodeError se non e' testo."""
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = raw.decode("utf-16")
    else:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
    if "\0" in text:
        raise UnicodeError("il file contiene dati binari")
    return text


def separator(sample: str, ext: str) -> str:
    """Tab, punto e virgola o virgola: decide la prima riga, perche' nelle altre la virgola puo' essere decimale."""
    if ext == "tsv":
        return "\t"
    first = next((line for line in sample.splitlines() if line.strip()), "")
    for text in (re.sub(r'"[^"]*"', "", first), sample):
        n = {s: text.count(s) for s in ("\t", ";", ",")}
        if any(n.values()):
            return max(n, key=n.get)
    return ","


def is_code(value: str) -> bool:
    return bool(CODE.fullmatch(value.strip()))


def as_number(value: str) -> float | None:
    """Il numero da scrivere in Excel, oppure None se il valore deve restare testo."""
    if not NUMBER.fullmatch(value) or len(re.sub(r"\D", "", value).lstrip("0")) > 15:
        return None
    return float(value)


def code_columns(rows) -> set[int]:
    """Indici delle colonne con almeno un codice: restano testo per intero, cosi' i valori sono tutti uguali."""
    return {c for row in rows for c, v in enumerate(row) if is_code(v)}


def unique_headers(names: list[str], width: int) -> list[str]:
    """Nomi diversi tra loro, uno per colonna: "a", "a" -> "a", "a (2)"; colonne senza nome -> "colonna 3"."""
    names = names + [None] * (width - len(names))
    taken = {n for n in names if n is not None}
    seen: set[str] = set()
    out = []
    for i, name in enumerate(names, 1):
        if name is None or name in seen:
            base, n = name or f"colonna {i}", 2
            name = base if not name else f"{base} ({n})"
            while name in taken or name in seen:
                n += 1
                name = f"{base} ({n})"
        seen.add(name)
        out.append(name)
    return out


def read_records(text: str, ext: str) -> tuple[list[dict], bool]:
    """(righe, True se qualche colonna ha cambiato nome). Le celle mancanti in fondo a una riga diventano None."""
    rows = [r for r in csv.reader(io.StringIO(text, newline=""), delimiter=separator(text[:65536], ext)) if r]
    if not rows:
        return [], False
    width = max(map(len, rows))
    names = unique_headers(rows[0], width)
    return [dict(zip(names, r + [None] * (width - len(r)))) for r in rows[1:]], names != rows[0]


def prepare(inp: Path, ext: str, wd: Path, comma: bool = False) -> tuple[Path, str, list[int]]:
    """Copia in UTF-8 per i programmi esterni: (file, separatore, colonne da tenere come testo).

    comma=True riscrive i CSV con la virgola (Pandoc accetta solo quella).
    """
    if inp.stat().st_size > MAX_PREPARE:
        with inp.open("rb") as fh:
            return inp, separator(fh.read(65536).decode("utf-8", "replace"), ext), []
    text = decode(inp.read_bytes())
    sep = separator(text[:65536], ext)
    rows = csv.reader(io.StringIO(text, newline=""), delimiter=sep)
    folder = wd / "utf8"
    folder.mkdir(exist_ok=True)
    out = folder / inp.name
    with out.open("w", encoding="utf-8", newline="") as fh:
        if comma and ext == "csv" and sep != ",":
            csv.writer(fh).writerows(rows)
            return out, ",", []
        fh.write(text)
    return out, sep, sorted(code_columns(rows))
