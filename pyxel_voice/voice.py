"""Mixes English and Japanese and makes Pyxel speak them.

SPDX-License-Identifier: MIT
"""

import re
from dataclasses import dataclass, replace

from . import japanese, reading
from .sound import Tracks, join_mml, make_sounds, save_wav

# The robot: its middle pitch (note number, about 131 Hz) is the same as in mml-voice
ROBOT_NOTE = 48
ROBOT_MORA_MS = 150
# Makes it as loud as English
ROBOT_VOLUME = 1.2
# The short break where the language changes
SWITCH_MS = 60
STRETCH_MARKS = japanese.WAVE_MARKS + japanese.LONG_MARK + "ｰ"


@dataclass(frozen=True)
class Style:
    """How the voice speaks.

    pitch: height of the voice. 0 is normal, 1 is a semitone higher (-12 to 12)
    speed: 1 is normal (0.5 to 2)
    intonation: how much the voice goes up and down. 0 is flat (0 to 2)
    volume: 0 to 1
    japanese: who speaks Japanese. "mei" is a woman and needs numpy, "robot" needs nothing but Pyxel
    """

    pitch: float = 0.0
    speed: float = 1.0
    intonation: float = 1.0
    volume: float = 1.0
    japanese: str = "mei"

    def __post_init__(self):
        for name, low, high in (
            ("pitch", -12, 12), ("speed", 0.5, 2), ("intonation", 0, 2), ("volume", 0, 1),
        ):
            if not low <= getattr(self, name) <= high:
                raise ValueError(f"{name} has to be between {low} and {high}")
        if self.japanese not in ("mei", "robot"):
            raise ValueError('japanese has to be "mei" or "robot"')


def _is_japanese(char):
    return japanese.is_kana(char) or reading.is_kanji(char) or char == "ヶ"


_NUMBER = re.compile(r"[0-9０-９]+(?:[.,:．，：][0-9０-９]+)*")


def _number_kinds(text):
    """Is a number read in Japanese or in English? Next to Japanese, in Japanese."""
    kinds = {}
    for found in _NUMBER.finditer(text):
        around = text[found.end():found.end() + 1], text[found.start() - 1:found.start()]
        kind = "ja" if any(char and _is_japanese(char) for char in around) else "en"
        kinds.update(dict.fromkeys(range(*found.span()), kind))
    return kinds


# Japanese marks and full-width letters, changed before they go to the English side
_TO_ENGLISH = {code: code - 0xFEE0 for code in range(0xFF01, 0xFF5E)}
_TO_ENGLISH |= str.maketrans("、。「」『』・\u3000", ",.\"\"\"\"  ")


def split_languages(text, japanese_numbers=True):
    """Cuts a text into ("en" or "ja", begin, end). Marks belong to the language before them."""
    numbers = _number_kinds(text) if japanese_numbers else {}
    runs = []
    begin = 0
    for index, char in enumerate(text):
        kind = numbers.get(index)
        if char in STRETCH_MARKS:
            # In "Hello〜", the 〜 is a sign to hold the end of the English word
            continue
        if kind is None and _is_japanese(char):
            kind = "ja"
        elif kind is None and char.isalnum():
            kind = "en"
        if kind is None:
            continue
        if runs and runs[-1][0] == kind:
            continue
        if runs:
            runs[-1][2] = index
            begin = index
        runs.append([kind, begin, len(text)])
    return [tuple(run) for run in runs]


def needs_reader(text):
    """Does the text have kanji, or numbers between Japanese, so that it needs the dictionary?"""
    plain, _ = reading.read_marks(text)
    return any(map(reading.is_kanji, plain)) or "ja" in _number_kinds(plain).values()


_ENDINGS = {",": 200, ".": 400, "!": 400, "?": 400, ";": 300, ":": 300, "\n": 400}


def _english_ending(run):
    """Looks at the marks after English: (hold the last vowel?, break before the next word)."""
    stretched = False
    pause = SWITCH_MS
    for char in reversed(run):
        if char in STRETCH_MARKS:
            stretched = True
        elif char in _ENDINGS:
            pause = max(pause, _ENDINGS[char])
        elif not char.isspace() and char not in "\"')":
            break
    return stretched, pause


def _japanese_ending(run):
    pause = SWITCH_MS
    for char in reversed(japanese.normalize(run)):
        if char in japanese.PAUSES:
            pause = max(pause, japanese.PAUSES[char])
        elif char not in japanese.SILENT:
            break
    return pause


def _choose_reader(plain, rubies, reader, accents, speaker):
    """The dictionary for this text. None: it is read as it is written."""
    # Mei was made with accents, so she gets them for kana, too, if a dictionary is there
    if accents is None and speaker == "mei" and any(map(_is_japanese, plain)):
        try:
            return reader or reading.jpreprocess_reader()
        except RuntimeError:
            pass
    accents = accents and any(map(_is_japanese, plain))
    if not (accents or any(map(reading.is_kanji, plain)) or "ja" in _number_kinds(plain).values()):
        return None
    if reader:
        return reader
    try:
        return reading.jpreprocess_reader()
    except RuntimeError:
        # If every kanji has its reading, or there is no kanji, it works without the dictionary
        if accents or any(map(reading.is_kanji, reading.apply_rubies(plain, rubies))):
            raise
        return None


def build_pieces(text, style=None, *, reader=None, accents=None, unread=None):
    """Turns the text into MML sentence by sentence, so that a long text can begin at once.

    reader: a function that reads kanji (from a string to a list of reading.Word). Default: jpreprocess
    accents: look up kana-only text as well, for its accents and to read は as "wa"?
        None: for Mei if the dictionary is there, for the robot not
    unread: a list that receives the characters nobody could read
    """
    style = style or Style()
    plain, rubies = reading.read_marks(text)
    reader = _choose_reader(plain, rubies, reader, accents, style.japanese)
    tracks = Tracks()
    # A short silence at both ends lets every sound fade out and makes each start the same
    tracks.rest(3)
    pause = 0
    spoken = False
    before = None
    for kind, begin, end in split_languages(plain, reader is not None):
        run = plain[begin:end]
        inside = [replace(ruby, begin=ruby.begin - begin, end=ruby.end - begin)
                  for ruby in rubies if begin <= ruby.begin and ruby.end <= end]
        if pause:
            tracks.rest(pause)
            if pause >= japanese.SENTENCE_MS:
                yield tracks.finish()
        if kind == "en":
            # numpy and sanoTTS are loaded only when there is English
            from . import english

            run = run.translate(_TO_ENGLISH)
            stretched, pause = _english_ending(run)
            for mark in STRETCH_MARKS:
                run = run.replace(mark, "")
            sentences = english.speak(
                tracks, run, semitones=style.pitch, intonation=style.intonation,
                speed=style.speed, volume=style.volume, hold=stretched, unread=unread,
            )
        else:
            if reader:
                joined = before == "en" and pause == SWITCH_MS
                units = reading.to_units(run, inside, reader, joined)
            else:
                units = japanese.units_as_written(reading.apply_rubies(run, inside))
            pause = _japanese_ending(run)
            if style.japanese == "mei":
                from . import mei

                sentences = mei.speak(
                    tracks, units, semitones=style.pitch, intonation=style.intonation,
                    speed=style.speed, volume=style.volume, unread=unread,
                )
            else:
                sentences = japanese.speak(
                    tracks, units, note=ROBOT_NOTE + style.pitch, intonation=style.intonation,
                    mora_ms=round(ROBOT_MORA_MS / style.speed),
                    volume=ROBOT_VOLUME * style.volume, unread=unread,
                )
        while True:
            try:
                next(sentences)
            except StopIteration as done:
                spoken |= done.value
                break
            yield tracks.finish()
        before = kind
    if not spoken:
        raise ValueError("There is nothing to speak in this text.")
    tracks.rest(3)
    yield tracks.finish()


def build_mml(text, style=None, **options):
    """Returns four pieces of MML for channels 0 to 3. The options are those of build_pieces."""
    return join_mml(list(build_pieces(text, style, **options)))


class Voice:
    """A voice made of built-in tones. It uses all four channels while it speaks.

        voice = Voice()              # after pyxel.init()
        voice.say("Hello、はるか〜！")
    """

    def __init__(self, style=None, *, reader=None, accents=None):
        self.style = style or Style()
        self.reader = reader
        self.accents = accents

    def mml(self, text):
        """Returns the four pieces of MML for channels 0 to 3."""
        return build_mml(text, self.style, reader=self.reader, accents=self.accents)

    def sounds(self, text):
        return make_sounds(self.mml(text))

    def say(self, text):
        """Begins to speak and does not wait for the end."""
        import pyxel

        # Everything is made first, so that the four channels start together
        for channel, sound in enumerate(self.sounds(text)):
            pyxel.play(channel, sound)

    def save(self, text, path):
        """Writes a WAV and returns its length in seconds."""
        return save_wav(self.mml(text), path)
