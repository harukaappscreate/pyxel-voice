# Pyxel Voice

**Type a text, and [Pyxel](https://github.com/kitao/pyxel) speaks it with nothing but its built-in tones.**

### ▶ [Let it speak in the browser](https://harukaappscreate.github.io/pyxel-voice/) (English / 日本語)

[![A text is typed, a small robot on a Pyxel screen speaks it, and the MML appears](images/talk.gif)](https://harukaappscreate.github.io/pyxel-voice/)

It reads English and Japanese, kanji included, and gives you four pieces of MML for channels 0 to 3. There is no recording in it and no extra
tone: the voice is made of Pyxel's triangle wave.

> **This is an unofficial project by one person, not affiliated with Pyxel, its author, yusei-games or Ampixa Labs.** No warranty.

**It stands on two other works:**

- **[mml-voice](https://github.com/yusei-games/mml-voice) by yusei-games** showed that MML alone can speak Japanese. The Japanese voice here is
  based on its program. About half of the lines of [japanese.py](pyxel_voice/japanese.py) are from there.
- **[sanoTTS](https://github.com/Ampixa/sanoTTS) by Ampixa Labs** turns English into sound. The English voice here imitates what sanoTTS is
  about to say.

New here are the way from sanoTTS to four triangle waves, the sounds ー, 〜, っ and those with small letters, kanji with their accents, texts that mix
both languages, and the page.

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

The `.mml` file with the same name is the MML of that sound. `samples/make.py` makes them again.

## In a game

```
pip install pyxel                  # enough for kana
pip install "sanotts==0.7.1"       # for English
pip install jpreprocess==0.2.0     # for kanji
```

Put the folder `pyxel_voice` next to your game:

```python
import pyxel
from pyxel_voice import Style, Voice

pyxel.init(160, 120)
voice = Voice(Style(pitch=2, speed=1.1))
voice.say("Hello! 橋を渡ろう〜。")
```

English takes a moment to make. Make it before the game starts, as in [examples/talk.py](examples/talk.py), or write it to MML once. Written MML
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

## How to write

| You write | What happens |
|---|---|
| ー | holds a kana for one more beat |
| 〜 | holds it for two more beats and lets the voice waver, in English, too: `Hello〜` |
| ？ | the end goes up |
| 春香《はるか》 | the reading in 《》 is used |
| 10:30, 10時〜12時, 3.5 | numbers are read in Japanese next to Japanese, in English otherwise |
| texts from Aozora Bunko | their marks are understood, notes are skipped |

- Kana-only text is read as it is written, without accents. Write わ for the particle は inside a sentence. `Voice(accents=True)`, `--accents`
  and a box on the page look the accents up.
- Readings of kanji can be wrong. 《》 corrects them.

## How it works

**English:** sanoTTS turns a sentence into the pitch, the colour of the voice and the colour of the breath, every 10.7 ms, and then into a sound. This
project takes the values before the last step and looks for the four triangle waves that come closest. With each period of the voice the waves
start again and fade. For breath, the pitch of a wave jumps every millisecond. Spelling and unknown words are the work of sanoTTS.

**Japanese:** mouth shapes and consonants come from mml-voice. [jpreprocess](https://github.com/jpreprocess/jpreprocess) looks up readings and accents.

**The page:** the same Python program runs in the browser with Pyodide. For kanji, jpreprocess was compiled to WebAssembly ([kanji/](kanji/)).

| When | What is loaded | From | Size |
|---|---|---|---|
| the page opens | Pyxel, Pyodide | kitao.dev, jsDelivr | about 11 MB |
| a text has English | sanoTTS, its voice, numpy | PyPI, Hugging Face, jsDelivr | about 11 MB |
| a text has kanji | dictionary | this repository | about 17 MB |

The parts for English and kanji are kept in the browser after the first time. What you type is not sent anywhere.

## How well can it be understood?

**No people were asked.** Speech recognition wrote down what it heard, and the differences were counted: words in English, kana in Japanese.

| Sentences | Recognisers | Wrong, this voice | Wrong, an ordinary synthetic voice |
|---|---|---|---|
| 40 ordinary English ones | parakeet / moonshine | 0.3 % / 2.1 % | 0.0 % / 0.0 % |
| 25 English ones without sense | same | 8.9 % / 10.1 % | 0.0 % / 0.6 % |
| 24 ordinary Japanese ones | reazonspeech / sense-voice | 3.5 % / 2.9 % | 0.0 % / 0.0 % |
| 40 Japanese ones without sense | same | 7.5 % / 8.2 % | 2.4 % / 4.3 % |

| One word in 「これわ X です。」 | Recognisers | Understood |
|---|---|---|
| 30 words that mml-voice could already say | reazonspeech / sense-voice | 28 / 21 |
| 32 words with ー, っ or small letters | same | 22 / 19 |

Sentences without sense ("The fast table drinks a purple nurse.") keep a recogniser from guessing. Eight sentences full of names and invented words
did worse: 15.1 % / 34.2 %. The voice to compare with is sanoTTS itself for English and an OpenJTalk voice for Japanese. Everything that was heard is
in [eval/results/](eval/results/), and [eval/evaluate.py](eval/evaluate.py) measures again. A recogniser is not a human ear.

## What has been checked, and what has not

Checked, with Pyxel 3.0.8 on Linux:

- 26 automatic tests for Japanese, the samples and the files. The 28 tests for English passed on 28 December 2026. Since then only the comments and one message of
  the English part have changed (compared by syntax tree).
- The page in Chromium, with everything but English: speaking, stopping, copying, a long text, a new text in the middle of an old one, no connection,
  Pyxel not starting, window widths from 320 to 1280. The sound of the page was recorded, and speech recognition understood most of it.
- The MML of the page is the same as that of Python (Japanese).

Not checked:

- **English on the page in a real browser.** It ran in Node.js with a stand-in for the browser.
- Safari, telephones, Windows and macOS.
- What people think of the voice.

## Limits

- A voice fills all four channels. Music and sound effects have to wait.
- One second of speech is about 15,000 to 20,000 characters of MML.
- There is one English voice, and it sounds different from the Japanese one.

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

haruka_apps had the idea to join the two works and decided what it should do. AI assistants wrote the program: one made it, another (Claude) checked
it, corrected it and turned page and notes into English.

## License

The program is [MIT](LICENSE). What else is inside, and the terms of everything it loads, is in [THIRD_PARTY.md](THIRD_PARTY.md).
**Read it before you use the English voice in something you sell.**
