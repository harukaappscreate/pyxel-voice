"""Turns any English sentence into the MML of four triangle waves.

SPDX-License-Identifier: MIT

How it works:
1. sanoTTS (pip install sanotts) gets the sentence and also turns the spelling into sounds.
   Just before it would make a waveform we take its values: every 10.7 ms the pitch, the
   colour of the voice and the colour of the breath.
2. fit() looks for the pitches and strengths of four triangle waves that come closest.
3. The waves start again with each period of the voice, and fade. Breath is a wave whose
   pitch jumps every millisecond (the same idea as in mml-voice).
"""

import functools
import math
import random
import re
import unicodedata

INSTALL_HELP = 'English needs sanoTTS: pip install "sanotts==0.7.1"'

try:
    # numpy comes with sanoTTS
    import numpy as np
except ImportError as error:
    raise RuntimeError(INSTALL_HELP) from error

from .sound import CHANNELS, SHORT_TICKS, TICKS_PER_MS, cents, easy_period, length

VOICE = "heart"

# One frame of sanoTTS
FRAME_MS = 256 / 24_000 * 1000
FRAME_TICKS = FRAME_MS * TICKS_PER_MS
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


# -------------------- What a triangle wave can do --------------------

RATE = 44_100
TRIANGLE = np.array([*range(8, 16), *range(15, 7, -1), *range(7, -1, -1), *range(8)]) / 7.5 - 1
# The time Pyxel takes to change the volume smoothly
ATTACK_SEC = 0.0008


def _mel(freq):
    return 2595 * np.log10(1 + np.asarray(freq) / 700)


def _unmel(mel):
    return 700 * (10 ** (np.asarray(mel) / 2595) - 1)


# 40 bands in which the colours are compared
EDGES = _unmel(np.linspace(_mel(120), _mel(9000), 41))
BANDS = (EDGES[1:] + EDGES[:-1]) / 2
# The pitches a triangle wave may have
FREQS = np.geomspace(200, 8500, 54)
# How far the pitch of a breath sound jumps
SPREADS = (0.12, 0.3)
# How fast a wave may fade (width of the peak, Hz)
WIDTHS = (70, 100, 150, 250, 500)


def _width(freq):
    return np.interp(freq, [200, 1000, 2500, 4000, 8500], [70, 90, 150, 250, 500])


def _per_band(power, step):
    """Turns an evenly spaced power into the mean of each band."""
    total = np.concatenate([[0], np.cumsum(power)]) * step
    freqs = np.arange(len(total)) * step
    return np.diff(np.interp(EDGES, freqs, total)) / np.diff(EDGES)


@functools.lru_cache(maxsize=64)
def _voiced_atoms(half_ms):
    """The colour of a triangle wave that starts again with every period (half_ms x 0.5 ms)."""
    period = half_ms / 2000
    time = np.arange(int(period * RATE)) / RATE
    size = 8192
    rows = []
    for freq in FREQS:
        data = TRIANGLE[(time * freq * 32).astype(int) % 32]
        data = data * np.exp(-math.pi * _width(freq) * time) * np.minimum(1, time / ATTACK_SEC)
        power = np.abs(np.fft.rfft(data, size)) ** 2 / RATE ** 2 * 2 / period
        rows.append(_per_band(power, RATE / size))
    return np.array(rows, np.float32)


@functools.lru_cache(maxsize=1)
def _noise_atoms():
    """The colour of a triangle wave whose pitch jumps every millisecond."""
    rng = np.random.default_rng(0)
    size = 2048
    window = np.hanning(size)
    rows = []
    for spread in SPREADS:
        for freq in FREQS:
            steps = freq * (1 + spread * rng.uniform(-1, 1, 400))
            phase = np.cumsum(np.repeat(steps, RATE // 1000)) / RATE
            data = TRIANGLE[(phase * 32).astype(int) % 32]
            parts = np.lib.stride_tricks.sliding_window_view(data, size)[::size // 2] * window
            power = (np.abs(np.fft.rfft(parts, axis=1)) ** 2).mean(0) * 2 / RATE / (window ** 2).sum()
            rows.append(_per_band(power, RATE / size))
    return np.array(rows, np.float32)


# -------------------- The four triangle waves that come closest --------------------

# All values were chosen so that speech recognition makes few mistakes
TILT = 0.9          # how much high tones are lifted, against a dull sound
FLOOR_DB = 50       # what is this much weaker than the strongest part need not fit
PEAK_WEIGHT = 0.4   # peaks matter more than valleys
FLAT_WEIGHT = 0.1
WRONG_TYPE = 0.8    # the price for copying voice with breath, or breath with voice
SMOOTH = 0.2        # the price for a jump of the pitch
ROUNDS = 3
SILENT_DB = 60      # frames this much quieter than the loudest are taken as silent
GAINS = (0.4, 0.65, 1.0, 1.6)


def _envelope(values, freqs, bands):
    """The logarithmic colour of sanoTTS as values at freqs."""
    top = 2595 * math.log10(1 + 12_000 / 700)
    position = np.clip(_mel(freqs) / top * (bands - 1), 0, bands - 1)
    low = np.minimum(position.astype(int), bands - 2)
    share = position - low
    return np.exp(np.minimum(values[:, low] * (1 - share) + values[:, low + 1] * share, 4.0))


def _quick_log(values):
    """A rough logarithm of float32 (off by 0.3 dB at most), several times faster than np.log in a browser."""
    result = np.ascontiguousarray(values, np.float32).view(np.int32).astype(np.float32)
    result -= 1064866805
    result *= np.float32(math.log(2) / 2 ** 23)
    return result


class Fit:
    """The pitch of the voice and the four triangle waves of each frame."""

    def __init__(self, pitch, voiced, freq, noisy, spread, level):
        self.pitch = pitch
        self.voiced = voiced
        self.freq = freq
        self.noisy = noisy
        self.spread = spread
        self.level = level


def fit(values, semitones=0.0, intonation=1.0):
    pitch = 200 * np.exp(0.5 * values[:, 0])
    voicing = 1 / (1 + np.exp(-values[:, 1]))
    voiced = voicing > 0.5
    harmonic = _envelope(values[:, 2:2 + HARMONIC_BANDS], BANDS, HARMONIC_BANDS)
    harmonic = (harmonic * voicing[:, None]) ** 2 / 2 / pitch[:, None]
    noise = values[:, 2 + HARMONIC_BANDS:]
    noise = _envelope(noise, BANDS, noise.shape[1]) ** 2 * NOISE_POWER

    middle = float(np.median(pitch[voiced])) if voiced.any() else 200.0
    pitch = middle * (pitch / middle) ** intonation * 2 ** (semitones / 12)
    middle *= 2 ** (semitones / 12)

    target = (harmonic + noise).astype(np.float32)
    share = (harmonic / (harmonic + noise + 1e-30)).astype(np.float32)
    target *= (np.maximum(BANDS, 300) / 1000).astype(np.float32) ** TILT

    loud = target.max(1)
    floor = np.float32(np.percentile(loud, 95) * 10 ** (-FLOOR_DB / 10) + 1e-20)

    # Silent frames at both ends are cut off first
    heard = np.flatnonzero(loud > loud.max() * 10 ** (-SILENT_DB / 10))
    keep = slice(max(0, int(heard[0]) - 2), int(heard[-1]) + 3)
    pitch, voiced, target, share = pitch[keep], voiced[keep], target[keep], share[keep]
    log_target = _quick_log(target + floor)
    weight = (target / (target.max(1, keepdims=True) + 1e-20) + 1e-9) ** PEAK_WEIGHT + FLAT_WEIGHT
    weight /= weight.sum(1, keepdims=True)

    half_ms = int(np.clip(round(2000 / middle), 4, 32))
    atoms = np.concatenate([_voiced_atoms(half_ms), _noise_atoms()])
    states = len(atoms)
    is_noise = np.arange(states) >= len(FREQS)
    log_freq = np.log(np.tile(FREQS, 1 + len(SPREADS)))

    # Where there is no voice, the waves for voice are not allowed
    harmonic_share = share @ (atoms / atoms.sum(1, keepdims=True)).T
    wrong = np.where(is_noise, harmonic_share, 1 - harmonic_share) * WRONG_TYPE
    wrong = np.where(voiced[:, None], wrong, np.where(is_noise, 0, 1e3)).astype(np.float32)
    jump = SMOOTH * np.minimum(np.abs(log_freq[:, None] - log_freq), 1)
    jump += SMOOTH * 0.3 * (is_noise[:, None] != is_noise)

    frames = len(target)
    every = np.arange(frames)
    chosen = np.zeros((frames, CHANNELS), int)
    level = np.zeros((frames, CHANNELS), np.float32)
    parts = np.zeros((CHANNELS, *target.shape), np.float32)
    inverse = 1 / (target + floor)
    work = np.empty((frames, states, len(BANDS)), np.float32)
    for _ in range(ROUNDS):
        for channel in range(CHANNELS):
            # The other three stay, and only this one is chosen again
            others = parts.sum(0) - parts[channel]
            wanted = (weight * inverse * np.maximum(1 - others * inverse, 0)) @ atoms.T
            wanted /= np.maximum((weight * inverse ** 2) @ (atoms ** 2).T, 1e-30)
            wanted = wanted.astype(np.float32)
            base = (others + floor)[:, None]
            # The error of silence does not depend on the pitch
            error = _quick_log(others + floor) - log_target
            cost = np.repeat((error * error * weight).sum(1)[:, None], states, 1)
            best = np.zeros((frames, states), np.float32)
            for gain in GAINS:
                power = wanted * np.float32(gain)
                np.multiply(power[:, :, None], atoms, out=work)
                work += base
                error = _quick_log(work)
                error -= log_target[:, None]
                now = np.einsum("tsb,tsb,tb->ts", error, error, weight)
                now += wrong
                better = now < cost
                cost = np.where(better, now, cost)
                best = np.where(better, power, best)
            chosen[:, channel] = _smooth_path(cost, jump, voiced)
            level[:, channel] = best[every, chosen[:, channel]]
            parts[channel] = level[:, channel, None] * atoms[chosen[:, channel]]

    spread = np.where(chosen >= len(FREQS) * 2, SPREADS[1], SPREADS[0])
    return Fit(pitch, voiced, np.exp(log_freq)[chosen], is_noise[chosen], spread, np.sqrt(level))


def _smooth_path(cost, jump, voiced):
    """The row of pitches with the lowest total price (Viterbi)."""
    frames, states = cost.shape
    back = np.zeros((frames, states), int)
    total = cost[0]
    for index in range(1, frames):
        same = voiced[index] == voiced[index - 1]
        step = total[:, None] + jump * (1.0 if same else 0.2)
        back[index] = step.argmin(0)
        total = step[back[index], np.arange(states)] + cost[index]
    path = np.zeros(frames, int)
    path[-1] = total.argmin()
    for index in range(frames - 1, 0, -1):
        path[index - 1] = back[index, path[index]]
    return path


# -------------------- Writing the MML --------------------

LOUDEST = 120
# How much quiet sounds are lifted. 0 leaves them alone
COMPRESS = 0.3
QUIET = 0.5
HISS_TICKS = SHORT_TICKS


def _volumes(level, volume):
    """Turns the strengths into V values (0 to 127)."""
    loud = level.max(1)
    if not loud.any():
        return level
    top = np.percentile(loud[loud > 0], 94)
    gain = (np.maximum(loud, top * 1e-3) / top) ** -COMPRESS
    gain = np.convolve(np.pad(gain, 2, "edge"), np.ones(5) / 5, "valid")
    scaled = np.clip(level / top * gain[:, None] * LOUDEST, 0, 127)
    return scaled * volume


def _fade_code(slot):
    """Stores a way to fade as @ENV."""
    points = (0, 1, 2, 3.5, 6, 10)
    levels = [round(127 * math.exp(-math.pi * WIDTHS[slot - 1] * p / 1000)) for p in points]
    code = [str(levels[0])]
    for begin, end, value in zip(points, points[1:], levels[1:]):
        code += [str(round((end - begin) * TICKS_PER_MS)), str(value)]
    return f"@ENV{slot}{{{','.join(code)}}}"


class _Channel:
    """The MML of one channel. A setting that did not change is not written again."""

    def __init__(self):
        self.fade = 0
        self.known = set()
        self.volume = None

    def _settings(self, fade, volume):
        code = ""
        if fade != self.fade:
            if fade == 0 or fade in self.known:
                code += f"@ENV{fade}"
            else:
                code += _fade_code(fade)
                self.known.add(fade)
            self.fade = fade
        if volume != self.volume:
            code += f"V{volume}"
            self.volume = volume
        return code

    def pulse(self, freq, volume, ticks):
        slot = 1 + int(np.argmin([abs(math.log(_width(freq) / width)) for width in WIDTHS]))
        return f"{self._settings(slot, volume)}@1@0Y{cents(freq)}C{length(ticks)}"

    def hiss(self, freq, spread, volume, ticks, rng):
        code = [self._settings(0, volume)]
        while ticks > 0:
            step = HISS_TICKS if ticks >= HISS_TICKS * 1.5 else ticks
            size = "" if step == SHORT_TICKS else length(step)
            code.append(f"Y{cents(freq * (1 + spread * rng.uniform(-1, 1)))}C{size}")
            ticks -= step
        return "".join(code)


def _speaking_range(volumes):
    """The range of frames without the silence at both ends."""
    heard = np.flatnonzero(volumes.max(1) >= QUIET)
    return (int(heard[0]), int(heard[-1]) + 1) if len(heard) else (0, 0)


def write(tracks, fitted, volume=1.0, seed=1):
    """Adds a Fit to tracks as MML."""
    volumes = _volumes(fitted.level, volume)
    first, last = _speaking_range(volumes)
    # A fixed seed: the same sentence always gives the same sound
    rng = random.Random(seed)
    channels = [_Channel() for _ in range(CHANNELS)]
    top = len(volumes) - 1

    def look(position):
        """A tick as (frame before, frame after, share of the frame after, nearest frame)."""
        place = position / FRAME_TICKS - 0.5
        before = int(np.clip(math.floor(place), 0, top))
        after = min(before + 1, top)
        share = min(1.0, max(0.0, place - before))
        return before, after, share, after if share > 0.5 else before

    position = round(first * FRAME_TICKS)
    end = round(last * FRAME_TICKS)
    while position < end:
        before, after, share, near = look(position)
        if fitted.voiced[near]:
            pitch = fitted.pitch[near]
            if fitted.voiced[before] and fitted.voiced[after]:
                pitch = fitted.pitch[before] * (1 - share) + fitted.pitch[after] * share
            ticks = easy_period(1000 * TICKS_PER_MS / pitch)
        else:
            ticks = HISS_TICKS * 5

        before, after, share, near = look(position + ticks / 2)
        codes = []
        for index, channel in enumerate(channels):
            noisy = fitted.noisy[near, index]
            loud = volumes[near, index]
            freq = fitted.freq[near, index]
            if fitted.noisy[before, index] == fitted.noisy[after, index]:
                loud = volumes[before, index] * (1 - share) + volumes[after, index] * share
                gap = math.log(fitted.freq[after, index] / fitted.freq[before, index])
                if abs(gap) < 0.35 and not noisy:
                    freq = fitted.freq[before, index] * math.exp(gap * share)
            loud = round(float(loud))
            if loud <= 0:
                codes.append(None)
            elif noisy:
                codes.append(channel.hiss(freq, fitted.spread[near, index], loud, ticks, rng))
            else:
                codes.append(channel.pulse(freq, loud, ticks))
        tracks.add(codes, ticks)
        position += ticks

    # What follows, Japanese for example, must not inherit the way to fade
    for index, channel in enumerate(channels):
        if channel.fade:
            tracks.control(index, "@ENV0")


def speak(tracks, text, *, semitones=0.0, intonation=1.0, speed=1.0, volume=1.0,
          hold=False, gap_ms=250, unread=None):
    """Adds English to tracks and yields after each sentence. At last it returns whether it spoke."""
    pieces = split_text(clean_text(text, unread))
    for index, piece in enumerate(pieces):
        if index:
            tracks.rest(gap_ms)
            yield
        last = index == len(pieces) - 1
        write(tracks, fit(controls(piece, speed, hold and last), semitones, intonation), volume)
    return bool(pieces)
