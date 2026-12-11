"""Le scorciatoie per la velocita' non devono cambiare i risultati."""
import asyncio
import datetime
import types

import pytest

from converter import tools
from converter.runner import ConvError

yaml = pytest.importorskip("yaml")


def job(target, **options):
    return types.SimpleNamespace(target=target, options=options, note="")


@pytest.mark.parametrize("value", [
    "perché è così", "parola " * 60, "uno\ndue\n\n  tre\n", "0123", "no", "", "  x ", "a: b # c", "a\tb",
    "📦 🚀", "testo \\U0001F4E6", datetime.date(2026, 12, 11), 2**70, [[1, [2, {"k": []}]], {}], None])
def test_yaml_is_written_as_before(tmp_path, value):
    out = tmp_path / "a.yaml"
    tools.dump_data({"k": value}, out, "yaml")
    assert out.read_text(encoding="utf-8") == yaml.safe_dump({"k": value}, allow_unicode=True, sort_keys=False,
                                                             default_flow_style=False)
    assert tools.load_data(out, "yaml") == {"k": value}


@pytest.mark.parametrize("bad", ["a: [1, 2", "a: b: c", "!!python/object:os.system x", "[" * 50000, "- " * 50000])
def test_bad_yaml_is_refused(tmp_path, bad):
    src = tmp_path / "a.yaml"
    src.write_text(bad)
    with pytest.raises(ConvError, match="non valido"):
        tools.convert_data(src, tmp_path / "a.json", "yaml", "json")


def commands(monkeypatch, tmp_path, target, heif_enc, **options):
    seen = []

    async def fake(cmd, **_):
        seen.append(cmd)
        (tmp_path / "heic.png").touch()
        return ""
    monkeypatch.setattr(tools, "run", fake)
    monkeypatch.setattr(tools.shutil, "which", lambda n: f"/usr/bin/{n}" if heif_enc else None)
    asyncio.run(tools.imagemagick(job(target, **options), tmp_path / "a.jpg", target, tmp_path))
    return seen


def test_heic_uses_heif_enc_and_keeps_the_options(monkeypatch, tmp_path):
    magick, enc = commands(monkeypatch, tmp_path, "heic", True, quality=70, max_size=1600, strip=True)
    assert "1600x1600>" in magick and "-strip" in magick and "-auto-orient" in magick
    assert enc[0] == "heif-enc" and enc[enc.index("-q") + 1] == "70"
    assert not (tmp_path / "heic.png").exists()


def test_heic_without_heif_enc_falls_back_to_imagemagick(monkeypatch, tmp_path):
    (cmd,) = commands(monkeypatch, tmp_path, "heic", False)
    assert cmd[0] == "magick" and cmd[-1].endswith("out.heic") and "-quality" in cmd
