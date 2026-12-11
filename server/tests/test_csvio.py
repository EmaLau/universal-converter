"""CSV di Excel, codici con gli zeri iniziali e intestazioni ripetute."""
import asyncio
import json
import re
import shutil
import types
import zipfile

import pytest

from converter import csvio, pdftables, tools
from converter.i18n import t
from converter.runner import ConvError

ITALIAN = "Città;CAP;Prezzo\nForlì;00118;3,5\n"


def job(d, target):
    return types.SimpleNamespace(dir=d, target=target, options={}, note="", step="")


def sheet(path):
    """Valori del primo foglio: str per il testo, float per i numeri."""
    z = zipfile.ZipFile(path)
    texts = [re.sub("<[^>]+>", "", x) for x in re.findall(r"<si>.*?</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    cells = re.findall(r"<c ([^>]*)><v>(.*?)</v>", z.read("xl/worksheets/sheet1.xml").decode())
    return [texts[int(v)] if 't="s"' in a else float(v) for a, v in cells]


@pytest.mark.parametrize("encoding", ["cp1252", "utf-16", "utf-8", "utf-8-sig"])
def test_excel_csv_in_every_encoding(tmp_path, encoding):
    src, out = tmp_path / "a.csv", tmp_path / "a.json"
    src.write_bytes(ITALIAN.encode(encoding))
    tools.convert_data(src, out, "csv", "json")
    assert json.loads(out.read_text()) == [{"Città": "Forlì", "CAP": "00118", "Prezzo": "3,5"}]


def test_binary_data_is_refused(tmp_path):
    (tmp_path / "a.csv").write_bytes(b"a,b\n\x00\x01\xff")
    with pytest.raises(ConvError, match="non valido"):
        tools.convert_data(tmp_path / "a.csv", tmp_path / "a.json", "csv", "json")


@pytest.mark.parametrize("text, ext, expected", [
    ("a;b\n1,5;2,5\n3,5;4,5\n", "csv", ";"), ("a,b\n1;2;3,4\n", "csv", ","), ('"x, y, z";b\n', "csv", ";"),
    ("a\tb\n1,2\t3\n", "csv", "\t"), ("a,b\n", "tsv", "\t"), ("sola\n1\n", "csv", ","), ("", "csv", ",")])
def test_separator(text, ext, expected):
    assert csvio.separator(text, ext) == expected


@pytest.mark.parametrize("value", ["00118", "0612345678", "+39061234", "1234567890123456", "12E5", "-007"])
def test_codes_stay_text(value):
    assert csvio.is_code(value) and csvio.as_number(value) is None


@pytest.mark.parametrize("value, number", [("0", 0), ("0.5", 0.5), ("-12", -12), ("1234.50", 1234.5), ("118", 118),
                                           ("3,5", None), ("", None), ("nan", None), ("12/11/2026", None), ("1.2.3", None)])
def test_numbers(value, number):
    assert not csvio.is_code(value) and csvio.as_number(value) == number


def test_headers():
    assert csvio.unique_headers(["a", "a", "a"], 3) == ["a", "a (2)", "a (3)"]
    assert csvio.unique_headers(["a", "a", "a (2)"], 3) == ["a", "a (3)", "a (2)"]
    assert csvio.unique_headers(["", "a", ""], 4) == ["", "a", "colonna 3", "colonna 4"]
    assert csvio.unique_headers(["a", "b"], 2) == ["a", "b"]


def test_renamed_columns_keep_their_data_and_leave_a_note(tmp_path):
    (tmp_path / "a.csv").write_text("a,a\n1,2,3\n\n4\n")
    j = job(tmp_path, "json")
    out = asyncio.run(tools.data(j, tmp_path / "a.csv", "json", tmp_path))
    assert json.loads(out.read_text()) == [{"a": "1", "a (2)": "2", "colonna 3": "3"},
                                           {"a": "4", "a (2)": None, "colonna 3": None}]
    assert j.note == tools.RENAMED_NOTE and t(j.note, "en").startswith("some columns")


def test_pdf_tables_to_excel_keep_codes(tmp_path):
    pytest.importorskip("xlsxwriter")
    rows = [["CAP", "Prezzo"], ["00118", "12.5"], ["20100", "=1+1"]]
    pdftables.write([{"page": 1, "index": 1, "rows": rows}], "xlsx", str(tmp_path / "a.xlsx"))
    assert sheet(tmp_path / "a.xlsx") == ["CAP", "Prezzo", "00118", 12.5, "20100", "=1+1"]


@pytest.mark.skipif(not shutil.which("soffice"), reason="serve LibreOffice")
@pytest.mark.parametrize("encoding", ["cp1252", "utf-16", "utf-8-sig"])
def test_csv_to_excel(tmp_path, encoding):
    (tmp_path / "a.csv").write_bytes("Città;CAP;Lungo;N\nForlì;00118;12345678901234567890;42\n".encode(encoding))
    out = asyncio.run(tools.libreoffice(job(tmp_path, "xlsx"), tmp_path / "a.csv", "xlsx", tmp_path))
    assert sheet(out) == ["Città", "CAP", "Lungo", "N", "Forlì", "00118", "12345678901234567890", 42]


@pytest.mark.skipif(not shutil.which("pandoc"), reason="serve Pandoc")
def test_csv_to_markdown_with_semicolons(tmp_path):
    (tmp_path / "a.csv").write_bytes(ITALIAN.encode("cp1252"))
    text = asyncio.run(tools.pandoc(job(tmp_path, "md"), tmp_path / "a.csv", "md", tmp_path)).read_text()
    assert re.search(r"Forlì\s+00118\s+3,5", text) and ";" not in text
