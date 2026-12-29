# Pyxel Voice

**Type a text, and [Pyxel](https://github.com/kitao/pyxel) speaks it with nothing but its built-in tones.**

### ▶ [Let it speak in the browser](https://harukaappscreate.github.io/pyxel-voice/) (English / 日本語)

[![A text is typed, a small robot on a Pyxel screen speaks it, and the MML appears](images/talk.gif)](https://harukaappscreate.github.io/pyxel-voice/)

It reads English and Japanese, kanji included, and gives you four pieces of MML for channels 0 to 3. There is no recording in it and no extra
tone: the voice is made of Pyxel's triangle wave.

> **This is an unofficial project by one person, not affiliated with Pyxel, its author, or the makers of the works below.** No warranty.

**It stands on the works of others:**

- **[mml-voice](https://github.com/yusei-games/mml-voice) by yusei-games** showed that MML alone can speak Japanese. How the sound is made here
  comes from there, and so does the robot voice. About half of the lines of [japanese.py](pyxel_voice/japanese.py) are from its program.
- **HTS Voice "Mei"** by the [MMDAgent](http://www.mmdagent.jp/) Project Team (Nagoya Institute of Technology) is the voice of a woman. The Japanese
  voice imitates it. What a voice file says about each moment is calculated as in
  [jbonsai](https://github.com/jpreprocess/jbonsai) and the hts_engine API.
- **[sanoTTS](https://github.com/Ampixa/sanoTTS) by Ampixa Labs** turns English into sound. The English voice here imitates what sanoTTS is
  about to say.

New here are the way from these voices to four triangle waves, the sounds ー, 〜, っ and those with small letters for the robot, kanji with their
accents, texts that mix both languages, and the page.

日本語の説明は [README.ja.md](README.ja.md) にあります。

## Listen

| Sample | Text |
|---|---|
| [hello.wav](samples/hello.wav) | Hello, how are you today? |
| [alice.wav](samples/alice.wav) | The beginning of "Alice's Adventures in Wonderland" |
| [numbers.wav](samples/numbers.wav) | The shop opens at 9:45, and a cup of tea is $3.50. ... |
| [neko.wav](samples/neko.wav) | The beginning of "I Am a Cat" by Natsume Soseki (Japanese) |
| [hashi.wav](samples/hashi.wav) | 橋の端を、箸を持って走る。 (three words that differ only in their accent) |
| [nobasu.wav](samples/nobasu.wav) | すご〜い！ ファミリーレストランで、... (long sounds and small letters) |
| [mixed.wav](samples/mixed.wav) | Hello, みなさん！ Pyxelの音だけで、しゃべっています〜！ |
| [robot.wav](samples/robot.wav) | わたしは、ロボットです。よろしく〜！ (the other Japanese voice, `Style(japanese="robot")`) |

The `.mml` file with the same name is the MML of that sound. `samples/make.py` makes them again.

## In a game

```
pip install pyxel                  # enough for the robot voice and kana
pip install numpy                  # for the Japanese voice Mei
pip install jpreprocess==0.2.0     # for kanji, and for the accents of kana
pip install "sanotts==0.7.1"       # for English
```

Put the folder `pyxel_voice` next to your game:

```python
import pyxel
from pyxel_voice import Style, Voice

pyxel.init(160, 120)
voice = Voice(Style(pitch=2, speed=1.1))
voice.say("Hello! 橋を渡ろう〜。")
```

A voice takes a moment to make. Make it before the game starts, as in [examples/talk.py](examples/talk.py), or write it to MML once. Written MML
needs only Pyxel ([examples/play_mml.py](examples/play_mml.py)).

```
python -m pyxel_voice "Hello, こんにちは〜！"
python -m pyxel_voice "Hello" -o hello.wav --mml hello.mml
python -m pyxel_voice --file story.txt -o story.wav
```

| `Style` | Default | Meaning |
|---|---|---|
| `pitch` | 0 | height of the voice in semitones (-12 to 12) |
| `speed` | 1 | 0.5 to 2 |
| `intonation` | 1 | how much the voice goes up and down (0 to 2, 0 is flat) |
| `volume` | 1 | 0 to 1 |
| `japanese` | `"mei"` | who speaks Japanese: `"mei"` (a woman) or `"robot"` |

## How to write

| You write | What happens |
|---|---|
| ー | holds a kana for one more beat |
| 〜 | holds it for two more beats and lets the voice waver, in English, too: `Hello〜` |
| ？ | the end goes up |
| 春香《はるか》 | the reading in 《》 is used |
| 10:30, 10時〜12時, 3.5 | numbers are read in Japanese next to Japanese, in English otherwise |
| texts from Aozora Bunko | their marks are understood, notes are skipped |

- Mei looks up the accents of kana-only text, too, if jpreprocess is there. The robot reads it as it is written: write わ for the particle は inside a
  sentence. `Voice(accents=True)`, `--accents` and a box on the page look the accents up for the robot.
- Readings of kanji can be wrong. 《》 corrects them.

## How it works

**English:** sanoTTS turns a sentence into the pitch, the colour of the voice and the colour of the breath, every 10.7 ms, and then into a sound. This
project takes the values before the last step and looks for the four triangle waves that come closest. With each period of the voice the waves
start again and fade. For breath, the pitch of a wave jumps every millisecond. Spelling and unknown words are the work of sanoTTS.

**Japanese, Mei:** [jpreprocess](https://github.com/jpreprocess/jpreprocess) looks up readings and accents. Every sound of a sentence is described
by its neighbours, its accent and its place ([labels.py](pyxel_voice/labels.py)). The decision trees in the voice file turn that into pitch, colour and
breath for every 5 ms ([hts.py](pyxel_voice/hts.py)). From there it is the same way as in English ([waves.py](pyxel_voice/waves.py)). Her pitch is four
semitones lower than in the voice file, closer to the English voice.

**Japanese, robot:** mouth shapes and consonants come from the table of mml-voice.

**The page:** the same Python program runs in the browser with Pyodide. For kanji, jpreprocess was compiled to WebAssembly ([kanji/](kanji/)).

| When | What is loaded | From | Size |
|---|---|---|---|
| the page opens | Pyxel, Pyodide, Mei | kitao.dev, jsDelivr, this repository | about 12 MB |
| a text has English | sanoTTS, its voice, numpy | PyPI, Hugging Face, jsDelivr | about 11 MB |
| a text has Japanese (robot: kanji) | dictionary, numpy | this repository, jsDelivr | about 20 MB |

These parts are kept in the browser after the first time. What you type is not sent anywhere.

**A link to MML Studio:** for a text of a few seconds, the page makes a link that opens Pyxel's own
[MML Studio](https://kitao.dev/pyxel/mml-studio/) with the four pieces in it. The MML is inside the link, so it goes to kitao.dev when the link is opened.
The site took links of 64,000 characters and refused 100,000, so the page makes none above 60,000.

## How well can it be understood?

**No people were asked.** Speech recognition wrote down what it heard, and the differences were counted: words in English, kana in Japanese.

| Sentences | Recognisers | Wrong, this voice | Wrong, the robot | Wrong, an ordinary synthetic voice |
|---|---|---|---|---|
| 40 ordinary English ones | parakeet / moonshine | 0.3 % / 2.1 % | | 0.0 % / 0.0 % |
| 25 English ones without sense | same | 8.9 % / 10.1 % | | 0.0 % / 0.6 % |
| 24 ordinary Japanese ones | reazonspeech / sense-voice | 4.0 % / 1.9 % | 3.5 % / 2.9 % | 0.0 % / 0.0 % |
| 40 Japanese ones without sense | same | 12.3 % / 7.4 % | 7.5 % / 8.2 % | 2.4 % / 4.3 % |

| One word in 「これは X です。」 | Recognisers | Understood, Mei | Understood, the robot |
|---|---|---|---|
| 30 words that mml-voice could already say | reazonspeech / sense-voice | 28 / 27 | 28 / 21 |
| 32 words with ー, っ or small letters | same | 23 / 21 | 22 / 19 |

So Mei sounds more like a person, but the recognisers do not understand her clearly better than the robot.

Sentences without sense ("The fast table drinks a purple nurse.") keep a recogniser from guessing. Eight sentences full of names and invented words
did worse: 15.1 % / 34.2 %. The voice to compare with is the one that is imitated: sanoTTS itself for English, and Mei herself, spoken by OpenJTalk, for Japanese. Everything that was heard is
in [eval/results/](eval/results/), and [eval/evaluate.py](eval/evaluate.py) measures again. A recogniser is not a human ear.

## What has been checked, and what has not

Checked, with Pyxel 3.0.8 on Linux:

- 34 automatic tests for Japanese, the samples and the files. The 28 tests for English passed on 28 December 2026. Since then the part that both
  languages share has moved to `waves.py`. With made-up values in place of sanoTTS it writes the same MML as before, letter by letter.
- `hts.py` against jbonsai 0.4.2: the same lengths, and pitch and colour equal to six decimals, for 5 sentences at 3 speeds. `labels.py` against jpreprocess:
  the same descriptions for 78 of 78 sentences.
- The page in Chromium, with everything but English: speaking with both Japanese voices, stopping, copying, a long text, a new text in the middle of an
  old one, no connection, Pyxel not starting, window widths from 320 to 1280. The sound of the page was recorded, and speech recognition understood
  most of it. numpy was version 2.6.0 there, the published page takes 2.4.6.
- English on the page before Mei came, in a second browser that is based on Chromium: it made MML that is the same, letter by letter, as
  [samples/hello.mml](samples/hello.mml). Nobody listened to it there.
- The MML of the page is the same as that of Python.
- A link of 62,455 characters, made in the same way from [samples/numbers.mml](samples/numbers.mml), opened in the real MML Studio (Pyxel 3.0.8): all four
  pieces arrived whole and were accepted. Nobody pressed Play there.

Not checked:

- Safari and telephones. The Python program on Windows and macOS.
- What people think of the voice.

## Limits

- A voice fills all four channels. Music and sound effects have to wait.
- One second of speech is about 14,000 to 20,000 characters of MML.
- The English and the Japanese voice are two different voices.

## Working on it

```
pip install -r requirements-dev.txt
python web/build.py                        # after every change in pyxel_voice/
python -m pytest
cd tests/page && npm install && npm test   # the page (Node.js 22.15 or newer)
```

| Folder | Content |
|---|---|
| `pyxel_voice/` | the program that makes the voice |
| `docs/` | the page |
| `web/build.py` | renews the files in `docs/` that come from the program |
| `kanji/` | source of the kanji part (Rust) |
| `samples/`, `examples/` | sounds, and how to use them |
| `tests/`, `eval/` | tests, and the measurements |

## How AI was used

haruka_apps had the idea to join the works, chose the voices by ear, and decided what it should do. AI assistants wrote the program: one made it, another
(Claude) checked it, corrected it, added the voice Mei and turned page and notes into English.

## License

The program is [MIT](LICENSE), except `pyxel_voice/hts.py` (BSD-3-Clause) and the voice "Mei" (CC BY 3.0). What else is inside, and the terms of everything it loads, is in [THIRD_PARTY.md](THIRD_PARTY.md).
**Read it before you use the English voice in something you sell. If you publish something with Mei's voice, name her:**

```
Voice: HTS Voice "Mei", (c) 2009-2013 Nagoya Institute of Technology, MMDAgent Project Team,
CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), turned into MML
```
