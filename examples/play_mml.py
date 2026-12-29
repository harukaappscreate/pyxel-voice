"""Plays written MML with Pyxel alone (pyxel_voice is not needed).

Usage: python examples/play_mml.py samples/hello.mml
"""

import sys
from pathlib import Path

import pyxel

# pyxel.init() changes the current folder, so the file is read first
tracks = Path(sys.argv[1]).read_text(encoding="ascii").splitlines()

pyxel.init(160, 60, title="MML")
sounds = []
for code in tracks:
    sound = pyxel.Sound()
    sound.mml(code)
    sounds.append(sound)
# Everything is made first, so that the four channels start together
for channel, sound in enumerate(sounds):
    pyxel.play(channel, sound)
pyxel.show()
