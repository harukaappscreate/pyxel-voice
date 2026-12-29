# What this project uses, and on which terms

Looked up on 28 and 29 December 2026. This was not checked by a lawyer.

## Works of others in this repository

| Work | Where | Terms |
|---|---|---|
| [mml-voice](https://github.com/yusei-games/mml-voice) by yusei-games | the basis of `pyxel_voice/japanese.py` and `sound.py`. `eval/japanese_words.tsv` follows the range of words it could speak | MIT. The copyright notice is in [LICENSE](LICENSE) |
| HTS Voice "Mei" (normal), (c) 2009-2013 Nagoya Institute of Technology, Department of Computer Science, released by the [MMDAgent](http://www.mmdagent.jp/) Project Team | `pyxel_voice/voices/mei_normal.htsvoice`, unchanged, also in `docs/pyxel_voice.zip`. The Japanese samples and `images/talk.gif` were made with it | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Notice: [LICENSE_mei.txt](pyxel_voice/voices/LICENSE_mei.txt) |
| [jbonsai](https://github.com/jpreprocess/jbonsai) 0.4.2 by the JPreprocess Team, a rewrite of the hts_engine API by the HTS Working Group | `pyxel_voice/hts.py` is a rewrite of its first part in Python | BSD-3-Clause. Full texts: [LICENSE_hts.txt](pyxel_voice/voices/LICENSE_hts.txt) |
| [jpreprocess](https://github.com/jpreprocess/jpreprocess) 0.17.0 and the crates in it | `docs/kanji/kanji_reader.wasm.gz` | BSD-3-Clause, MIT and similar, no GPL. Full texts: [docs/kanji/LICENSES.txt](docs/kanji/LICENSES.txt) |
| [naist-jdic](https://github.com/jpreprocess/naist-jdic) (NAIST Japanese Dictionary, UniDic) | the other `.gz` files in `docs/kanji/` | terms like BSD-3-Clause. Full texts: [docs/kanji/LICENSES.txt](docs/kanji/LICENSES.txt) |
| Natsume Soseki, "I Am a Cat" (吾輩は猫である), the beginning | `docs/samples.js`, `samples/make.py`, `samples/neko.*` | public domain (he died in 1916). Copied from [Aozora Bunko](https://www.aozora.gr.jp/cards/000148/card789.html). Source: 「夏目漱石全集1」ちくま文庫、筑摩書房 1987年. Typed by 柴田卓治, proofread by 田尻幹二、高橋真也、しず、瀬戸さえ子、おのしげひこ、渡部峰子. Only a part, with its readings |
| Lewis Carroll, "Alice's Adventures in Wonderland" (1865), the beginning | `docs/samples.js`, `samples/make.py`, `samples/alice.*` | public domain (he died in 1898). Read at [Project Gutenberg, #11](https://www.gutenberg.org/ebooks/11). Its preface and licence are not included. Project Gutenberg is a trademark, and this repository is neither approved nor endorsed by it |

## Not in this repository, but fetched from its authors when it is needed

| Work | When | Terms |
|---|---|---|
| [Pyxel](https://github.com/kitao/pyxel) | always. The page takes it from kitao.dev | MIT |
| [Pyodide](https://github.com/pyodide/pyodide) 314.0.8 and numpy | on the page, from kitao.dev and jsDelivr | MPL-2.0, BSD-3-Clause |
| `sanotts` 0.7.1, the Python package of [sanoTTS](https://github.com/Ampixa/sanoTTS) by Ampixa Labs | for English, from PyPI | see below |
| "heart", a voice of sanoTTS | for English, from Hugging Face (Python also tries GitHub) | see below |

### The terms of sanoTTS

They differ a little from place to place. This is what was found:

- PyPI, `pyproject.toml` and the README of sanoTTS call the Python package MIT.
- The file `LICENSE.MIT` of sanoTTS lists the files that are MIT and says that everything else is GPL-3.0-or-later. The Python package is not on
  that list.
- No page was found that gives the terms of the voice "heart" alone. The page on Hugging Face as a whole is marked GPL-3.0, and Ampixa Labs asks
  to be contacted for commercial use and questions about licences.
- "heart" was made with the help of Kokoro-82M, which is Apache-2.0.

For this reason **neither the program nor the voice is in this repository**. The browser or the computer of the person who uses it gets them from
their authors. The program here is MIT and can be used together with either licence.

`sanotts` 0.7.1 also contains the spelling dictionary misaki (Apache-2.0) and a list of words based on wordfreq (CC BY-SA 4.0).

### The MML and WAV files you make

- **Japanese spoken by Mei** imitates a voice under CC BY 3.0. That licence allows any use, also in things you sell, and asks for the name of the
  source. So write this next to what you publish:
  `Voice: HTS Voice "Mei", (c) 2009-2013 Nagoya Institute of Technology, MMDAgent Project Team, CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), turned into MML`.
  Do not make it look as if they endorsed you.
- Japanese spoken by the robot comes from a program under MIT and a dictionary under BSD-like terms. Neither sets terms for what you make with it.
- English imitates the pitch and the colour of the voice of sanoTTS. According to the
  [GPL FAQ](https://www.gnu.org/licenses/gpl-faq.html#WhatCaseIsOutputGPL), the output of a program is usually not covered by the licence of the
  program. No official answer was found for voices. **Ask Ampixa Labs before you use the English voice in something you sell.**

## Not used

- "en-hfc-26k", the small voice of sanoTTS (53 KB): its recordings, Hi-Fi-CAPTAIN, are CC BY-NC-SA 4.0, for non-commercial use only.
- espeak-ng (GPL-3.0): English spelling is read with the dictionary inside `sanotts`.
