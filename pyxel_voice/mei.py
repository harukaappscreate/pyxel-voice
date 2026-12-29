"""Speaks Japanese with Mei, the voice of a woman (HTS Voice "Mei", see voices/LICENSE_mei.txt).

SPDX-License-Identifier: MIT

labels.py describes the sounds of a sentence, hts.py turns that into pitch, colour of the voice and
breath for every 5 ms, and waves.py imitates it with four triangle waves.
"""

import functools
from pathlib import Path

try:
    import numpy as np
except ImportError as error:
    raise RuntimeError("The Japanese voice Mei needs numpy: pip install numpy\n"
                       "Without it, use the other one: Style(japanese=\"robot\")") from error

from . import japanese, labels
from .hts import HtsVoice
from .waves import BANDS, Frames, fit, write

VOICE_FILE = Path(__file__).with_name("voices") / "mei_normal.htsvoice"
# Mei speaks at about 360 Hz. This much lower (semitones) goes better with the English voice
LOWER = -4.0
# Makes her as loud as the English voice
LOUDNESS = 0.85
# Longer sentences are cut, because all moments of one piece are looked at together
MOST_MORAE = 90
CUT_MS = 80
# 〜 holds a sound for two beats of this length, or longer
HOLD_MS = 190
# A question goes up by this much (semitones) in the last ms
RISE = 5.0
RISE_MS = 170


@functools.lru_cache(maxsize=1)
def _voice():
    return HtsVoice(VOICE_FILE.read_bytes())


@functools.lru_cache(maxsize=1)
def _waves_to_bands():
    """How the numbers of a colour (mel-cepstrum) and of the filter turn into power in BANDS."""
    voice = _voice()
    turn = 2 * np.pi * BANDS / voice.rate
    bent = turn + 2 * np.arctan(voice.alpha * np.sin(turn) / (1 - voice.alpha * np.cos(turn)))
    size, taps = voice.size["MCP"], voice.size["LPF"]
    return np.cos(np.outer(np.arange(size), bent)), np.cos(np.outer(np.arange(taps) - taps // 2, turn))


def to_frames(sentence, speed=1.0):
    """Turns the breath groups of a sentence into Frames of 10 ms."""
    voice = _voice()
    lines, morae = labels.make_labels(sentence)
    least = [HOLD_MS / speed / voice.frame_ms if mora and mora.waver else 0 for mora in morae]
    lengths, pitch, colour, share = voice.frames(lines, speed, least)
    voiced = ~np.isnan(pitch)
    pitch = np.where(voiced, np.nan_to_num(pitch), 0)
    _waver(pitch, lengths, morae, voice.frame_ms)
    if sentence[-1][-1].question and voiced.any():
        time = (np.arange(len(pitch)) - np.flatnonzero(voiced)[-1]) * voice.frame_ms * speed
        pitch += RISE / 12 * np.log(2) * np.clip(1 + time / RISE_MS, 0, 1)

    to_colour, to_share = _waves_to_bands()
    power = np.exp(2 * colour @ to_colour)
    # Where there is voice, the filter lets the low tones of the voice and the high ones of the breath through
    share = np.where(voiced[:, None], share @ to_share, 0)
    harmonic, noise = power * share ** 2, power * (1 - share) ** 2

    # Two frames of 5 ms make one
    count = len(pitch) // 2
    pairs = lambda values: values[:count * 2].reshape(count, 2, *values.shape[1:])
    both = pairs(voiced).sum(1)
    pitch = np.exp((pairs(pitch) * pairs(voiced)).sum(1) / np.maximum(both, 1))
    return Frames(np.where(both > 0, pitch, 200.0), both > 0, pairs(harmonic).mean(1), pairs(noise).mean(1),
                  2 * voice.frame_ms)


def _waver(pitch, lengths, morae, frame_ms):
    """Lets the pitch waver slowly where 〜 holds a sound."""
    ends = np.cumsum(lengths)
    begin = None
    for index, mora in enumerate([*morae, None]):
        inside = mora is not None and mora.waver
        if inside and begin is None:
            begin = ends[index - 1]
        elif not inside and begin is not None:
            time = np.arange(ends[index - 1] - begin) * frame_ms / 1000
            wave = np.sin(2 * np.pi * japanese.WAVE_RATE * time) * np.clip(time / 0.15, 0, 1)
            pitch[begin:ends[index - 1]] += japanese.WAVE_DEPTH / 1200 * np.log(2) * wave
            begin = None


def _cut(groups):
    """Cuts a sentence that is too long, between breath groups if possible, else between phrases."""
    parts = [[]]
    size = 0
    for group in groups:
        rest = []
        for phrase in group:
            if size and size + phrase.size > MOST_MORAE:
                if rest:
                    parts[-1].append(rest)
                parts.append([])
                rest, size = [], 0
            rest.append(phrase)
            size += phrase.size
        parts[-1].append(rest)
    return [part for part in parts if part]


def speak(tracks, units, *, semitones=0.0, intonation=1.0, speed=1.0, volume=1.0, unread=None):
    """Adds Units to tracks and yields after each sentence. At last it returns whether it spoke."""
    sentences = labels.breath_groups(units, unread)
    for index, (groups, _) in enumerate(sentences):
        if index:
            tracks.rest(sentences[index - 1][1])
            yield
        for number, part in enumerate(_cut(groups)):
            if number:
                tracks.rest(CUT_MS)
            write(tracks, fit(to_frames(part, speed), LOWER + semitones, intonation), LOUDNESS * volume)
    return bool(sentences)
