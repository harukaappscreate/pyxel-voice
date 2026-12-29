"""The robot voice with kana only. This needs neither numpy nor sanoTTS nor jpreprocess."""

import subprocess
import sys
from pathlib import Path

import pytest

import pyxel_voice
from pyxel_voice import Style, japanese
from pyxel_voice.sound import make_sounds


def build_mml(text):
    return pyxel_voice.build_mml(text, Style(japanese="robot"))


def phrases(text):
    items = japanese.parse_units(japanese.units_as_written(text))
    return [item for item in items if isinstance(item, japanese.Phrase)]


def seconds(text):
    return make_sounds(build_mml(text))[0].total_sec()


def test_every_kana_can_be_spoken():
    for kana, mora in japanese.KANA.items():
        assert mora.vowel in "aiueo"
        assert build_mml(kana + "あ")


def test_long_marks():
    assert seconds("らーめん") == pytest.approx(seconds("らめん") + 0.15, abs=0.01)
    assert seconds("すご〜い") == pytest.approx(seconds("すごい") + 0.30, abs=0.01)
    # All wavy marks are alike
    for mark in "～〰~∼":
        assert build_mml(f"すご{mark}い") == build_mml("すご〜い")
    (word,) = phrases("すご〜い")
    assert word.morae[1].longer == 2 and word.morae[1].waver
    # With nothing to hold, it still goes on
    assert build_mml("ーあ") and build_mml("〜あ")


def test_small_tsu():
    (word,) = phrases("がっこう")
    assert word.morae[1].double == 1
    assert seconds("がっこう") == pytest.approx(seconds("がこう") + 0.15, abs=0.01)
    (word,) = phrases("あっ")
    assert word.morae[0].stop


def test_small_vowels_and_katakana():
    (word,) = phrases("ファミリー")
    assert (word.morae[0].consonant, word.morae[0].vowel) == ("f", "a")
    assert build_mml("ファミリー") == build_mml("ふぁみりー") == build_mml("ﾌｧﾐﾘｰ")


def test_topic_wa():
    def vowels(text):
        return [mora.consonant for phrase in phrases(text) for mora in phrase.morae]

    assert vowels("こんにちは。")[-1] == "w"
    assert vowels("こんにちは〜！")[-1] == "w"
    assert vowels("わたしは、")[-1] == "w"
    assert vowels("はな")[0] == "h"
    assert vowels("あはは。")[-1] == "h"


def test_question_rises():
    assert phrases("げんき？")[0].rise
    assert build_mml("げんき？") != build_mml("げんき。")


def test_kana_needs_only_pyxel():
    """Kana can be spoken without any other package."""
    code = (
        "import sys\n"
        "for name in ('numpy', 'sanotts', 'jpreprocess'): sys.modules[name] = None\n"
        "import pyxel_voice\n"
        "robot = pyxel_voice.Style(japanese='robot')\n"
        "build_mml = lambda text, **options: pyxel_voice.build_mml(text, robot, **options)\n"
        "assert len(build_mml('こんにちは、らーめん〜！')) == 4\n"
        "for text, name in (('Hello', 'sanotts'), ('漢字', 'jpreprocess')):\n"
        "    try: build_mml(text)\n"
        "    except RuntimeError as error: assert 'pip install' in str(error) and name in str(error), error\n"
        "    else: raise AssertionError(text)\n"
        "assert build_mml('春香《はるか》です')\n"
        "try: build_mml('Hello', accents=True)\n"
        "except RuntimeError as error: assert 'sanotts' in str(error), error\n"
        "try: pyxel_voice.build_mml('かな')\n"
        "except RuntimeError as error: assert 'numpy' in str(error) and 'robot' in str(error), error\n"
        "else: raise AssertionError('Mei needs numpy')\n"
    )
    root = Path(__file__).resolve().parent.parent
    subprocess.run([sys.executable, "-c", code], cwd=root, check=True)
