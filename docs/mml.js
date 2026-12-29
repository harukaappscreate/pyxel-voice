// Shapes the MML for copying and saving.
// SPDX-License-Identifier: MIT

/** One channel on each line: channels 0, 1, 2 and 3 from the top. */
export function toText(mml) {
  return mml.join("\n") + "\n";
}

/** A Python program that runs as it is. */
export function toPython(mml) {
  return `# Plays with Pyxel alone (pip install pyxel)
import pyxel

MML = [
${mml.map((code) => `    ${JSON.stringify(code)},`).join("\n")}
]

pyxel.init(160, 120, title="Voice")
sounds = []
for code in MML:
    sound = pyxel.Sound()
    sound.mml(code)
    sounds.append(sound)
# Everything is made first, so that the four channels start together
for channel, sound in enumerate(sounds):
    pyxel.play(channel, sound)
pyxel.show()
`;
}
