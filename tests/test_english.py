"""English. Uses sanoTTS and its voice, which come from the net the first time."""

import wave

import numpy as np
import pytest

from pyxel_voice import Style, Voice, build_mml, english, voice
from pyxel_voice.sound import make_sounds, save_wav

pytest.importorskip("sanotts")


@pytest.mark.parametrize("text", [
    "Hello, how are you today?",
    "a", "I", "OK!!!", "$1,234.56 & 50% @ 9:45 #1",
    "https://example.com/a?b=c_d&e=f", "<b>bold</b> *star* `code` \\ | ~",
    "café naïve Zürich Ðorđe", "HELLO WORLD", "e=mc^2 + 3/4 - 1 = ?",
    "word" * 100, "Hello 😀🎮 world", "“Quotes” ‘and’ — dashes… done",
    "x" * 40, "Dr. Smith's 3rd U.S. visit, etc.", "\tTabs\r\nand\nlines\n\n\nhere",
])
def test_any_text_becomes_sound(text):
    tracks = build_mml(text)
    lengths = {round(sound.total_sec(), 3) for sound in make_sounds(tracks)}
    assert len(tracks) == 4 and len(lengths) == 1 and lengths.pop() > 0.1


@pytest.mark.parametrize("text", ["", " ", "😀", "★♪", "...", "?!"])
def test_nothing_to_say(text):
    with pytest.raises(ValueError, match="nothing to speak"):
        build_mml(text)


def test_long_text_is_split():
    pieces = english.split_text("one two three four five six seven, " * 60)
    assert len(pieces) > 5 and all(len(piece) <= english.MAX_CHARS for piece in pieces)
    assert "".join(pieces).replace(" ", "") == ("onetwothreefourfivesixseven," * 60)


def test_same_text_same_sound():
    assert build_mml("Good morning.") == build_mml("Good morning.")


def test_wave_holds_the_last_vowel():
    def seconds(text):
        return make_sounds(build_mml(text))[0].total_sec()

    assert 0.35 < seconds("Hello〜!") - seconds("Hello!") < 0.55


def test_no_clipping(tmp_path):
    path = tmp_path / "a.wav"
    save_wav(build_mml("What a beautiful day! こんにちは。", Style(pitch=3)), path)
    with wave.open(str(path)) as f:
        data = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(int)
    assert 2000 < abs(data).max() < 20000


def test_languages():
    def kinds(text):
        return [(kind, text[begin:end]) for kind, begin, end in voice.split_languages(text)]

    assert kinds("Hello、はるか〜！") == [("en", "Hello、"), ("ja", "はるか〜！")]
    assert kinds("Pyxelは楽しい") == [("en", "Pyxel"), ("ja", "は楽しい")]
    assert kinds("iPhone 15が3台") == [("en", "iPhone "), ("ja", "15が3台")]


def test_style_limits():
    for wrong in ({"pitch": 13}, {"speed": 0.4}, {"intonation": 3}, {"volume": 2}):
        with pytest.raises(ValueError):
            Style(**wrong)
    slow = Voice(Style(speed=0.7)).sounds("Hello, はるか")[0].total_sec()
    fast = Voice(Style(speed=1.5)).sounds("Hello, はるか")[0].total_sec()
    assert slow > fast * 1.4
