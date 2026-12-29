"""The Japanese voice Mei: descriptions of the sounds, the calculation, and what comes out."""

import pytest

np = pytest.importorskip("numpy")

from pyxel_voice import Style, build_mml, japanese, labels, mei, reading
from pyxel_voice.sound import make_sounds


def as_written(text):
    return japanese.units_as_written(text)


def seconds(text, **style):
    # accents=False: read as it is written, so that no dictionary is needed
    return make_sounds(build_mml(text, Style(**style), accents=False))[0].total_sec()


def pitches(text, speed=1.0):
    ((groups, _),) = labels.breath_groups(as_written(text))
    frames = mei.to_frames(groups, speed)
    return frames.pitch[frames.voiced]


def test_every_kana_has_its_sound():
    voice = mei._voice()
    for kana in japanese.KANA:
        ((groups, _),) = labels.breath_groups(as_written(kana))
        lines, _ = labels.make_labels(groups)
        lengths, pitch, colour, _ = voice.frames(lines)
        assert lengths.sum() == len(pitch) == len(colour) and np.isfinite(colour).all(), kana


def test_labels_are_those_of_jpreprocess():
    """The voice was made with these descriptions, so they have to be the same to the letter."""
    jpreprocess = pytest.importorskip("jpreprocess")
    engine = jpreprocess.jpreprocess()
    for text in (
        "橋の端を、箸を持って走る。", "今日は、いい天気ですね。", "本当ですか？", "コーヒーを二杯ください！",
        "吾輩は猫である。", "学校へ行って、ちょっと勉強しました。", "三時に、駅の前で待っています。",
    ):
        units = reading.to_units(text, [], reading.jpreprocess_reader())
        ((groups, _),) = labels.breath_groups(units)
        assert labels.make_labels(groups)[0] == engine.extract_fullcontext(text), text


def test_a_question_rises():
    assert pitches("げんき？")[-3:].mean() > 1.15 * pitches("げんき。")[-3:].mean()


def test_a_wave_is_held_and_wavers():
    assert seconds("すご〜い") > seconds("すごい") + 0.25
    assert seconds("らーめん") > seconds("らめん") + 0.05
    assert build_mml("〜あ", accents=False)
    for mark in "～〰~∼":
        assert build_mml(f"すご{mark}い", accents=False) == build_mml("すご〜い", accents=False)


def test_style():
    base = seconds("こんにちわ")
    assert seconds("こんにちわ", speed=2) < 0.7 * base
    assert seconds("こんにちわ", speed=0.5) > 1.6 * base
    assert build_mml("あ", Style(pitch=5)) != build_mml("あ") != build_mml("あ", Style(japanese="robot"))
    with pytest.raises(ValueError):
        Style(japanese="somebody")


def test_a_very_long_sentence_is_cut():
    ((groups, _),) = labels.breath_groups(as_written("かきくけこさしすせそ" * 30))
    parts = mei._cut(groups)
    assert "".join(str(phrase.size) for part in parts for group in part for phrase in group)
    assert all(sum(phrase.size for group in part for phrase in group) for part in parts)
    assert seconds("かきくけこ、" * 60) > 40


def test_kana_get_their_accents_if_the_dictionary_is_there():
    pytest.importorskip("jpreprocess")
    robot = Style(japanese="robot")
    assert build_mml("はしをわたる") == build_mml("はしをわたる", accents=True) != build_mml("はしをわたる", accents=False)
    assert build_mml("はしをわたる", robot) == build_mml("はしをわたる", robot, accents=False)


def test_marks_that_end_a_sentence():
    """Full-width marks, as they are usually typed, count as well after reading with the dictionary."""
    pytest.importorskip("jpreprocess")
    for style in (Style(), Style(japanese="robot")):
        assert build_mml("本当ですか？", style) == build_mml("本当ですか?", style) != build_mml("本当ですか。", style)
    units = reading.to_units("本当！　行こう", [], reading.jpreprocess_reader())
    assert [unit.text for unit in units if unit.text in japanese.PAUSES] == ["!", " "]
