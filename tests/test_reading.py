"""Readings of kanji, and the marks of Aozora Bunko."""

import pytest

from pyxel_voice import build_mml, japanese, reading, voice

pytest.importorskip("jpreprocess")


@pytest.fixture(scope="module")
def reader():
    return reading.jpreprocess_reader()


def read(text, reader):
    """Writes high kana as katakana and low kana as hiragana."""
    plain, rubies = reading.read_marks(text)
    result = ""
    for unit in reading.to_units(plain, rubies, reader):
        kana = unit.text
        if unit.high:
            kana = "".join(chr(ord(c) + 0x60) if "ぁ" <= c <= "ゖ" else c for c in kana)
        result += kana
    return result


def flat(text, reader):
    return japanese.normalize(read(text, reader))


def test_accents(reader):
    assert read("橋が", reader) == "はシが"
    assert read("箸が", reader) == "ハしが"
    assert read("端が", reader) == "はシガ"


def test_particles(reader):
    assert flat("私は学校へ行くのを見た", reader) == "わたしわがっこーえいくのおみた".replace("おみ", "をみ")


def test_numbers(reader):
    assert flat("3時", reader) == "さんじ"
    assert flat("10:30に", reader) == flat("10時30分に", reader)
    assert flat("10時〜12時", reader) == flat("10時から12時", reader)


def test_ruby_wins(reader):
    assert flat("春香《はるか》", reader) == "はるか"
    assert flat("春香《しゅんか》です", reader) == "しゅんかです"
    # The reading may stand before the last kana of a word
    assert flat("我々を捕《つかま》えて", reader) == "われわれをつかまえて"
    # If a word comes several times, only the one with the reading changes
    assert flat("今日と今日《こんにち》と今日", reader) == "きょーとこんにちときょー"


def test_waves(reader):
    assert flat("行こう〜", reader) == "いこー〜"
    assert flat("春香《はるか》さ〜ん", reader) == "はるかさ〜ん"
    assert flat("すご〜い", reader) == "すご〜い"


def test_nani(reader):
    assert flat("何でも", reader) == "なんでも"
    assert flat("何の", reader) == "なんの"
    assert flat("何が", reader) == "なにが"


AOZORA = """吾輩は猫である
夏目漱石

-------------------------------------------------------
【テキスト中に現れる記号について】

《》：ルビ
（例）吾輩《わがはい》
-------------------------------------------------------

［＃８字下げ］一［＃「一」は中見出し］

　霧の｜ロンドン警視庁《スコットランドヤード》。いろ／＼、しみ／″＼。※［＃「てへん＋劣」、第3水準1-84-77］《むし》る。

底本：「ためしの本」
入力：だれか
"""


def test_aozora_marks():
    plain, rubies = reading.read_marks(AOZORA)
    assert "記号について" not in plain and "底本" not in plain and "字下げ" not in plain
    assert "いろいろ、しみじみ。むしる。" in plain
    (ruby,) = rubies
    assert plain[ruby.begin:ruby.end] == "ロンドン警視庁"
    assert ruby.kana == "スコットランドヤード"


def test_plain_brackets_are_not_ruby():
    assert reading.read_marks("《注意》です") == ("注意です", [])


def test_after_english(reader):
    """The は in Pyxelは is read as a particle that follows the English."""
    units = reading.to_units("は楽しい", [], reader, after_english=True)
    assert units[0].text == "わ"


def test_unknown_kanji_is_reported():
    unread = []
    assert build_mml("彁と猫", unread=unread)
    assert unread == ["彁"]


def test_needs_reader():
    assert voice.needs_reader("猫") and voice.needs_reader("3じ")
    assert not voice.needs_reader("ねこ") and not voice.needs_reader("Hello 3")
