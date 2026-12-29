"""Turns any English sentence into the MML of four triangle waves.

SPDX-License-Identifier: MIT

sanoTTS (pip install sanotts) gets the sentence and also turns the spelling into sounds. Just
before it would make a waveform we take its values: every 10.7 ms the pitch, the colour of the
voice and the colour of the breath. waves.py imitates them.
"""

import functools
import math
import re
import unicodedata

INSTALL_HELP = 'English needs sanoTTS: pip install "sanotts==0.7.1"'

try:
    # numpy comes with sanoTTS
    import numpy as np
except ImportError as error:
    raise RuntimeError(INSTALL_HELP) from error

from .waves import BANDS, Frames, fit, to_mel, write

VOICE = "heart"

# One frame of sanoTTS
FRAME_MS = 256 / 24_000 * 1000
HARMONIC_BANDS = 40
# How strong the noise of sanoTTS is per Hz (measured from its sound)
NOISE_POWER = 4.582e-7

# -------------------- Cutting a text into sentences --------------------

MAX_CHARS = 220
_SENTENCE_END = re.compile(r"(?<=[.!?;:])\s+|\n+")
# Characters that have a simple stand-in
_REPLACE = str.maketrans({
    "‘": "'", "’": "'", "“": '"', "”": '"', "–": ", ", "—": ", ", "…": "...",
    "×": " times ", "÷": " divided by ", "°": " degrees ", "→": " to ",
    "©": " copyright ", "®": " registered ", "™": " trademark ",
})
_SPEAKABLE = re.compile(r"[A-Za-z0-9]")


def clean_text(text, unread=None):
    """Keeps what sanoTTS can read. Anything unreadable, such as emoji, becomes a space."""
    text = unicodedata.normalize("NFC", text).translate(_REPLACE)
    kept = []
    for char in text:
        if ord(char) < 128 or char in "£€¥₹":
            kept.append(char)
        elif unicodedata.category(char)[0] == "L":
            # Letters such as é stay, because the dictionary of sanoTTS may know the word
            plain = unicodedata.normalize("NFKD", char)
            kept.append(char if plain[0].isascii() else " ")
            if not plain[0].isascii() and unread is not None:
                unread.append(char)
        else:
            kept.append(" ")
    return re.sub(r"[^\S\n]+", " ", "".join(kept)).strip()


def split_text(text):
    """Cuts the text into pieces that can be spoken in one go."""
    pieces = []
    for sentence in _SENTENCE_END.split(text):
        sentence = sentence.strip()
        while len(sentence) > MAX_CHARS:
            cut = max(sentence.rfind(mark, 0, MAX_CHARS) for mark in (", ", " "))
            comma = sentence.rfind(", ", 0, MAX_CHARS)
            if comma > MAX_CHARS // 2:
                cut = comma + 1
            if cut <= 0:
                cut = MAX_CHARS
            pieces.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        if sentence:
            pieces.append(sentence)
    return [piece for piece in pieces if _SPEAKABLE.search(piece)]


# -------------------- Pitch and colour of the voice, from sanoTTS --------------------

@functools.lru_cache(maxsize=1)
def _synthesizer():
    try:
        import sanotts
    except ImportError as error:
        raise RuntimeError(INSTALL_HELP) from error
    # sanoTTS fetches the voice from its author's site the first time
    return sanotts.Synthesizer(VOICE)


# "Hello〜": how long the last vowel is held, and how fast (Hz) and deep (semitones) it wavers
WAVE_MS = 450
WAVE_RATE = 5.5
WAVE_DEPTH = 0.6


def _hold(values):
    """Holds the last vowel, as in "Hello〜", and lets the pitch waver slowly."""
    loud = np.exp(values[:, 2:2 + HARMONIC_BANDS]).max(1) * (values[:, 1] > 0)
    heard = np.flatnonzero(loud > loud.max() * 0.03) if loud.any() else []
    if not len(heard):
        return values
    # The frames around the loudest one of the last voiced stretch are made longer
    last = int(heard[-1])
    first = last
    while first > max(0, last - 24) and loud[first - 1] > 0:
        first -= 1
    top = first + int(loud[first:last + 1].argmax())
    begin, end = max(first, top - 1), min(last, top + 5)
    extra = round(WAVE_MS / FRAME_MS)
    held = np.linspace(begin, end, end - begin + 1 + extra)
    places = np.concatenate([np.arange(begin), held, np.arange(end + 1, len(values))])
    low = np.minimum(places.astype(int), len(values) - 2)
    share = (places - low)[:, None]
    result = values[low] * (1 - share) + values[low + 1] * share
    # The pitch value is a logarithm in which 2 log 2 is an octave
    time = np.arange(len(held)) * FRAME_MS / 1000
    fade = np.clip((time - 0.12) / 0.15, 0, 1) * np.clip((time[-1] - time) / 0.05, 0, 1)
    wave = WAVE_DEPTH / 12 * np.sin(2 * np.pi * WAVE_RATE * (time - 0.12))
    result[begin:begin + len(held), 0] += 2 * np.log(2) * wave * fade
    return result


def controls(text, speed=1.0, hold=False):
    """Turns a sentence into values of [frame, 66], in the order of nano_dsp in sanoTTS."""
    from sanotts import nano, nano_dsp

    synth = _synthesizer()
    weights = synth._nano_weights()
    ids = np.asarray(synth._nano_ids(text), dtype=np.int64)
    durations = nano.duration_forward(weights, ids, length_scale=1 / speed)
    # Python in the browser is 32-bit, and np.repeat does not take int64 there
    plan = nano.acoustic_plan(weights, ids, durations.astype(np.intp))
    mel = nano.acoustic_frames(weights, plan, 0, plan.frames)
    values = nano_dsp.controls(synth._dsp_weights(), mel, True, True)
    return _hold(values) if hold else values


def _envelope(values, freqs, bands):
    """The logarithmic colour of sanoTTS as values at freqs."""
    top = 2595 * math.log10(1 + 12_000 / 700)
    position = np.clip(to_mel(freqs) / top * (bands - 1), 0, bands - 1)
    low = np.minimum(position.astype(int), bands - 2)
    share = position - low
    return np.exp(np.minimum(values[:, low] * (1 - share) + values[:, low + 1] * share, 4.0))


def to_frames(values):
    """Turns the values of sanoTTS into Frames."""
    pitch = 200 * np.exp(0.5 * values[:, 0])
    voicing = 1 / (1 + np.exp(-values[:, 1]))
    voiced = voicing > 0.5
    harmonic = _envelope(values[:, 2:2 + HARMONIC_BANDS], BANDS, HARMONIC_BANDS)
    harmonic = (harmonic * voicing[:, None]) ** 2 / 2 / pitch[:, None]
    noise = values[:, 2 + HARMONIC_BANDS:]
    noise = _envelope(noise, BANDS, noise.shape[1]) ** 2 * NOISE_POWER
    return Frames(pitch, voiced, harmonic, noise, FRAME_MS)


def speak(tracks, text, *, semitones=0.0, intonation=1.0, speed=1.0, volume=1.0,
          hold=False, gap_ms=250, unread=None):
    """Adds English to tracks and yields after each sentence. At last it returns whether it spoke."""
    pieces = split_text(clean_text(text, unread))
    for index, piece in enumerate(pieces):
        if index:
            tracks.rest(gap_ms)
            yield
        last = index == len(pieces) - 1
        frames = to_frames(controls(piece, speed, hold and last))
        write(tracks, fit(frames, semitones, intonation), volume)
    return bool(pieces)
