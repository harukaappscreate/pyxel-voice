"""Do the files that belong together still fit?"""

import hashlib
import json
import runpy
import sys
import types
import zipfile
from pathlib import Path

import pyxel
import pytest

ROOT = Path(__file__).resolve().parent.parent
MIB = 1024 * 1024


def test_page_has_the_newest_code():
    """Was python web/build.py forgotten?"""
    with zipfile.ZipFile(ROOT / "docs/pyxel_voice.zip") as pack:
        inside = {name: pack.read(name) for name in pack.namelist()}
    folder = ROOT / "pyxel_voice"
    outside = {path.relative_to(ROOT).as_posix(): path.read_bytes()
               for path in [*folder.glob("*.py"), *folder.glob("voices/*")]}
    assert inside == outside


def test_kanji_files():
    listed = json.loads((ROOT / "docs/kanji/files.json").read_text())
    files = {path.name: path for path in (ROOT / "docs/kanji").glob("*.gz")}
    assert set(listed) == set(files)
    for name, path in files.items():
        data = path.read_bytes()
        assert listed[name] == {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def test_github_can_hold_every_file():
    """A browser can upload files of up to 25 MiB to GitHub."""
    for path in ROOT.rglob("*"):
        if path.is_file() and not {"node_modules", ".git"} & set(path.parts):
            assert path.stat().st_size < 25 * MIB, path


started = []


def fake_window(monkeypatch):
    """Runs Pyxel without a window. pyxel.init can be called only once in a program."""
    if not started:
        pyxel.init(160, 120, headless=True)
        started.append(True)
    pyxel.stop()
    monkeypatch.setattr(pyxel, "init", lambda w, h, **options: None)


@pytest.mark.parametrize("name", ["hello", "neko"])
def test_mml_plays_with_pyxel_alone(name, monkeypatch, capsys):
    fake_window(monkeypatch)
    played = {}
    play = pyxel.play
    monkeypatch.setattr(pyxel, "play", lambda ch, snd: (played.setdefault(ch, snd), play(ch, snd)))
    monkeypatch.setattr(pyxel, "show", lambda: None)
    monkeypatch.setattr(sys, "argv", ["play_mml.py", str(ROOT / f"samples/{name}.mml")])
    runpy.run_path(str(ROOT / "examples/play_mml.py"), run_name="__main__")
    assert sorted(played) == [0, 1, 2, 3]
    assert len({round(sound.total_sec(), 3) for sound in played.values()}) == 1


def test_player_of_the_page(monkeypatch):
    """Does docs/player.py play what arrives, one after the other, and can it be stopped?"""
    fake_window(monkeypatch)
    mml = (ROOT / "samples/hello.mml").read_text().split()

    class Queue(list):
        length = property(len)

        def shift(self):
            return self.pop(0)

    window = types.SimpleNamespace(voiceQueue=Queue([mml, mml]), voiceStop=False, voiceState="")
    monkeypatch.setitem(sys.modules, "js", types.SimpleNamespace(window=window))
    app = {}
    monkeypatch.setattr(pyxel, "run", lambda update, draw: app.update(update=update, draw=draw))
    runpy.run_path(str(ROOT / "docs/player.py"), run_name="__main__")
    assert window.voiceState == "ready"
    app["update"](), app["draw"]()
    assert window.voiceState == "playing" and window.voiceQueue.length == 1
    app["update"]()
    assert window.voiceQueue.length == 1, "the next one waits until this one is done"
    window.voiceStop = True
    app["update"]()
    assert pyxel.play_pos(0) is None and not window.voiceStop
