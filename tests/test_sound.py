import wave

import pytest

from pyxel_voice import sound


def test_length_is_exact():
    """The lengths that length() writes add up to the ticks again."""
    for ticks in range(1, 1000):
        total = 0
        for part in sound.length(ticks).split("&"):
            size = 192 // int(part.rstrip("."))
            total += size + size // 2 if part.endswith(".") else size
        assert total == ticks


def test_pieces_join_into_one(tmp_path):
    tracks = sound.Tracks()
    tracks.add(["V50Y1200C4"], 48)
    first = tracks.finish()
    tracks.rest(100)
    tracks.add([None, "V50Y0C4"], 48)
    second = tracks.finish()
    joined = sound.join_mml([first, second])
    whole = {round(s.total_sec(), 4) for s in sound.make_sounds(joined)}
    parts = sum(sound.make_sounds(piece)[0].total_sec() for piece in (first, second))
    assert len(whole) == 1
    assert whole.pop() == pytest.approx(parts, abs=1e-3)

    path = tmp_path / "a.wav"
    seconds = sound.save_wav(joined, path)
    with wave.open(str(path)) as f:
        assert f.getnframes() / f.getframerate() == pytest.approx(seconds, abs=0.01)
