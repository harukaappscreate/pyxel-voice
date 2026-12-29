"""Lets speech recognition listen to the voice and counts what it got wrong.

No person has listened here. Speech recognition guesses words from their neighbours, so with
ordinary sentences it may do better than a human ear, or worse.

Usage:
    pip install sherpa-onnx scipy
    python eval/evaluate.py FOLDER_WITH_THE_MODELS [files with sentences ...]
    python eval/evaluate.py FOLDER_WITH_THE_MODELS --voice robot      (or: ordinary)

The four models are at https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models
    sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8            English
    sherpa-onnx-moonshine-base-en-int8                    English
    sherpa-onnx-zipformer-ja-reazonspeech-2024-08-01      Japanese
    sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17    Japanese

The results, with everything that was heard, go to eval/results/.

SPDX-License-Identifier: MIT
"""

import argparse
import functools
import multiprocessing
import os
import re
import sys
import tempfile
import unicodedata
import wave
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pyxel_voice import Style, build_mml, reading
from pyxel_voice.sound import save_wav

ENGLISH = ("parakeet", "moonshine")
JAPANESE = ("reazonspeech", "sense-voice")


# -------------------- Speech recognition --------------------

@functools.lru_cache(maxsize=None)
def recognizer(name, folder):
    import sherpa_onnx

    make = sherpa_onnx.OfflineRecognizer
    if name == "parakeet":
        d = f"{folder}/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8/"
        return make.from_transducer(
            d + "encoder.int8.onnx", d + "decoder.int8.onnx", d + "joiner.int8.onnx",
            d + "tokens.txt", num_threads=1, model_type="nemo_transducer")
    if name == "moonshine":
        d = f"{folder}/sherpa-onnx-moonshine-base-en-int8/"
        return make.from_moonshine(
            d + "preprocess.onnx", d + "encode.int8.onnx", d + "uncached_decode.int8.onnx",
            d + "cached_decode.int8.onnx", d + "tokens.txt", num_threads=1)
    if name == "reazonspeech":
        d = f"{folder}/sherpa-onnx-zipformer-ja-reazonspeech-2024-08-01/"
        return make.from_transducer(
            d + "encoder-epoch-99-avg-1.int8.onnx", d + "decoder-epoch-99-avg-1.int8.onnx",
            d + "joiner-epoch-99-avg-1.int8.onnx", d + "tokens.txt", num_threads=1)
    d = f"{folder}/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/"
    return make.from_sense_voice(
        d + "model.int8.onnx", d + "tokens.txt", num_threads=1, language="ja", use_itn=False)


def listen(name, folder, samples, rate):
    from scipy.signal import resample_poly

    samples = resample_poly(samples, 16_000, rate)
    samples = samples / (np.abs(samples).max() + 1e-9) * 0.7
    quiet = np.zeros(16_000 // 3)
    model = recognizer(name, folder)
    stream = model.create_stream()
    stream.accept_waveform(16_000, np.concatenate([quiet, samples, quiet]).astype(np.float32))
    model.decode_stream(stream)
    return stream.result.text.strip()


# -------------------- Counting --------------------

def edits(right, heard):
    """How many changes, additions and removals turn right into heard."""
    row = list(range(len(heard) + 1))
    for i, a in enumerate(right, 1):
        corner, row[0] = row[0], i
        for j, b in enumerate(heard, 1):
            corner, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, corner + (a != b))
    return row[-1]


DIGITS = "zero one two three four five six seven eight nine ten eleven twelve".split()


def english_words(text):
    """Compares sounds, not letters, so week and weak count as the same word."""
    from sanotts import nano_g2p

    text = re.sub(r"[^a-z0-9' ]", " ", text.lower().replace("-", " "))
    words = [DIGITS[int(w)] if w.isdigit() and int(w) < 13 else w for w in text.split()]
    return [nano_g2p.phonemize_to_string(w).replace("ˈ", "").replace("ˌ", "").strip() for w in words]


def japanese_sounds(text):
    """Compares the sounds in katakana, so it does not matter whether kanji were written."""
    text = unicodedata.normalize("NFKC", text).replace(" ", "")
    words = reading.jpreprocess_reader()(text) if text else []
    sounds = "".join(word.pron for word in words).replace("ヲ", "オ")
    return re.sub(r"[^ァ-ヺー]", "", sounds)


# -------------------- One sentence --------------------

def ordinary_voice(text, language):
    """A synthetic voice to compare with: sanoTTS for English, pyopenjtalk for Japanese."""
    if language == "en":
        import sanotts

        result = sanotts.Synthesizer("heart").synthesize(text)
        return result.audio, result.sample_rate
    import pyopenjtalk

    return pyopenjtalk.tts(text)


def one(job):
    text, answers, language, folder, voice = job
    if voice == "ordinary":
        samples, rate = ordinary_voice(text, language)
    else:
        spoken = text
        if voice == "robot" and answers:
            # Kana only: the robot reads it as it is written, so it is written the way it sounds
            spoken = re.sub(r"これは(.*)です。", r"これわ \1 です。", text)
        style = Style(japanese="robot" if voice == "robot" else "mei")
        with tempfile.TemporaryDirectory() as place:
            path = os.path.join(place, "voice.wav")
            save_wav(build_mml(spoken, style), path)
            with wave.open(path) as f:
                rate = f.getframerate()
                samples = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
    rows = []
    for name in ENGLISH if language == "en" else JAPANESE:
        heard = listen(name, folder, np.asarray(samples, float), int(rate))
        if answers:
            wrong, size = int(not any(a in heard.replace(" ", "") for a in answers)), 1
        else:
            split = english_words if language == "en" else japanese_sounds
            right = split(text)
            wrong, size = edits(right, split(heard)), len(right)
        rows.append((name, text, heard, wrong, size))
    return rows


def read_lines(path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            text, _, answers = line.partition("\t")
            yield text, answers.split("|") if answers else None


def main():
    parser = argparse.ArgumentParser(description="Lets speech recognition listen to the voice, and counts.")
    parser.add_argument("models", type=Path)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--voice", choices=("this", "robot", "ordinary"), default="this",
                        help="this: English and Mei, robot: the other Japanese one, ordinary: one to compare with")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    files = args.files or sorted([*HERE.glob("*.txt"), *HERE.glob("*.tsv")])
    if args.voice == "robot":
        files = [path for path in files if path.stem.startswith("japanese")]
    (HERE / "results").mkdir(exist_ok=True)

    with multiprocessing.Pool(args.jobs) as pool:
        for path in files:
            language = "en" if path.stem.startswith("english") else "ja"
            jobs = [(text, answers, language, str(args.models), args.voice)
                    for text, answers in read_lines(path)]
            rows = [row for part in pool.imap(one, jobs, chunksize=1) for row in part]
            name = path.stem + ("" if args.voice == "this" else f"_{args.voice}")
            with open(HERE / "results" / f"{name}.tsv", "w", encoding="utf-8", newline="\n") as f:
                f.write("recogniser\ttext\theard\twrong\ttotal\n")
                f.writelines("\t".join(map(str, row)) + "\n" for row in rows)
            scores = []
            for model in dict.fromkeys(row[0] for row in rows):
                part = [row for row in rows if row[0] == model]
                wrong, size = sum(row[3] for row in part), sum(row[4] for row in part)
                scores.append(f"{model} {wrong}/{size} ({100 * wrong / size:.1f}%)")
            print(f"{name} ({len(jobs)} sentences), wrong:", ", ".join(scores), flush=True)


if __name__ == "__main__":
    main()
