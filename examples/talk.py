"""Speaking in a game. The space key says the next words.

Usage: python examples/talk.py
"""

import sys
from pathlib import Path

import pyxel

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pyxel_voice import Style, Voice

WORDS = ["Hello!", "こんにちは〜！", "Let's play a game.", "すごーい！"]


class App:
    def __init__(self):
        pyxel.init(160, 60, title="Talk")
        voice = Voice(Style(pitch=2))
        # A voice takes a moment to make, so it is made before the game starts
        self.sounds = [voice.sounds(word) for word in WORDS]
        self.count = 0
        pyxel.run(self.update, self.draw)

    def update(self):
        if pyxel.btnp(pyxel.KEY_SPACE):
            for channel, sound in enumerate(self.sounds[self.count % len(WORDS)]):
                pyxel.play(channel, sound)
            self.count += 1

    def draw(self):
        pyxel.cls(1)
        pyxel.text(40, 27, "PUSH SPACE TO TALK", 7)


App()
