"""Speaks a text, or writes it to a WAV and an MML file.

Usage:
    python -m pyxel_voice "Hello, こんにちは〜！"
    python -m pyxel_voice "Hello" -o hello.wav --mml hello.mml
    python -m pyxel_voice --file story.txt -o story.wav

SPDX-License-Identifier: MIT
"""

import argparse
import sys
from pathlib import Path

from . import Style, build_mml
from .sound import make_sounds, save_wav


def play(tracks):
    """Opens a small window, plays, and closes when it is done."""
    import pyxel

    sounds = make_sounds(tracks)
    pyxel.init(160, 60, title="Pyxel Voice")
    for channel, sound in enumerate(sounds):
        pyxel.play(channel, sound)

    def update():
        if all(pyxel.play_pos(channel) is None for channel in range(len(sounds))):
            pyxel.quit()

    def draw():
        pyxel.cls(1)
        pyxel.text(48, 27, "Now speaking...", 7)

    pyxel.run(update, draw)


def main():
    parser = argparse.ArgumentParser(
        prog="python -m pyxel_voice", description="Speaks a text with Pyxel's built-in tones only.",
    )
    parser.add_argument("text", nargs="?", help="the text to speak")
    parser.add_argument("--file", type=Path, help="a file with the text to speak (UTF-8)")
    parser.add_argument("-o", "--output", type=Path, metavar="WAV", help="write a WAV file")
    parser.add_argument("--mml", type=Path, help="write the MML (one channel on each line)")
    parser.add_argument("--pitch", type=float, default=0, help="height of the voice (semitones, -12 to 12)")
    parser.add_argument("--speed", type=float, default=1, help="speed (0.5 to 2)")
    parser.add_argument("--intonation", type=float, default=1, help="how much the voice goes up and down (0 to 2)")
    parser.add_argument("--japanese", choices=("mei", "robot"), default="mei",
                        help="who speaks Japanese: a woman (mei) or a robot")
    parser.add_argument("--accents", action=argparse.BooleanOptionalAction,
                        help="look up the accents of kana-only text? (default: for mei, not for the robot)")
    args = parser.parse_args()
    if (args.text is None) == (args.file is None):
        parser.error("give either a text or --file")

    try:
        text = args.text if args.file is None else args.file.read_text(encoding="utf-8-sig")
        style = Style(pitch=args.pitch, speed=args.speed, intonation=args.intonation, japanese=args.japanese)
        unread = []
        tracks = build_mml(text, style, accents=args.accents, unread=unread)
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(str(error))
    if unread:
        print("Skipped, no reading known:", "".join(dict.fromkeys(unread)), file=sys.stderr)

    if args.mml:
        args.mml.write_text("\n".join(tracks) + "\n", encoding="ascii", newline="\n")
        print(f"{args.mml} ({sum(map(len, tracks))} characters)")
    if args.output:
        print(f"{args.output} ({save_wav(tracks, args.output):.1f} seconds)")
    if not (args.mml or args.output):
        play(tracks)


if __name__ == "__main__":
    main()
