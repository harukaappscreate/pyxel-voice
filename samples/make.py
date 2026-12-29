"""Makes the WAV and MML files in samples/ again.

Usage: python samples/make.py

SPDX-License-Identifier: MIT
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from pyxel_voice import Style, build_mml
from pyxel_voice.sound import save_wav

SAMPLES = {
    "hello": "Hello, how are you today?",
    "numbers": "The shop opens at 9:45, and a cup of tea is $3.50. See you on July 4, 2026!",
    "mixed": "Hello, みなさん！ Pyxelの音だけで、しゃべっています〜！",
    "hashi": "橋の端を、箸を持って走る。",
    "nobasu": "すご〜い！ ファミリーレストランで、ケーキとコーヒーをください。ちょっと、待ってね〜。",
    "robot": "わたしは、ロボットです。よろしく〜！",
    # Lewis Carroll "Alice's Adventures in Wonderland" (1865)
    # https://www.gutenberg.org/ebooks/11
    "alice": (
        "Alice was beginning to get very tired of sitting by her sister on the bank, and of having "
        "nothing to do: once or twice she had peeped into the book her sister was reading, but it "
        "had no pictures or conversations in it, “and what is the use of a book,” thought Alice "
        "“without pictures or conversations?”"
    ),
    # Natsume Soseki, "I Am a Cat" (1905), from https://www.aozora.gr.jp/cards/000148/card789.html
    # Source: 「夏目漱石全集1」ちくま文庫、筑摩書房 1987年
    # Typed by 柴田卓治, proofread by 田尻幹二、高橋真也、しず、瀬戸さえ子、おのしげひこ、渡部峰子
    # A part of the beginning, with its readings 《》
    "neko": (
        "　吾輩《わがはい》は猫である。名前はまだ無い。\n"
        "　どこで生れたかとんと見当《けんとう》がつかぬ。何でも薄暗いじめじめした所で"
        "ニャーニャー泣いていた事だけは記憶している。吾輩はここで始めて人間というものを見た。"
        "しかもあとで聞くとそれは書生という人間中で一番獰悪《どうあく》な種族であったそうだ。"
    ),
}


def main():
    for name, text in SAMPLES.items():
        tracks = build_mml(text, Style(japanese="robot" if name == "robot" else "mei"))
        (HERE / f"{name}.mml").write_text("\n".join(tracks) + "\n", encoding="ascii", newline="\n")
        print(f"{name}: {save_wav(tracks, HERE / f'{name}.wav'):.1f} seconds")


if __name__ == "__main__":
    main()
