// Turns a text into MML. Runs in worker.js in a browser, and in Node for the tests.
// SPDX-License-Identifier: MIT
//
// pyxel_voice runs in Pyodide (Python for browsers). The parts for English, the calculation for the
// Japanese voice Mei and the dictionary are large, so they are fetched only when a text needs them.

export const PYODIDE_VERSION = "314.0.8";
// From the same place as Pyxel itself, so that the browser downloads it only once
export const PYODIDE_URLS = [
  `https://kitao.dev/pyxel/pyodide/v${PYODIDE_VERSION}/`,
  `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`,
];
const PACKAGE_URL = PYODIDE_URLS[1];

// A fixed version of sanoTTS, from where its author publishes it.
// It is not part of this page's files (see THIRD_PARTY.md for its terms).
const SANOTTS_WHEEL = {
  url: "https://files.pythonhosted.org/packages/a9/c8/6c3f4f0a9a0764dc5b297c025927b38741036d64955000714a28d29105f4/sanotts-0.7.1-py3-none-any.whl",
  size: 4557253,
  sha256: "6f5d9b5ce86a345362f6c6329ddb9e62dc8e74daed11d010b2f72ab53576f376",
};
const VOICE_URL =
  "https://huggingface.co/ampixa/sanoTTS/resolve/7b73aa7ac2ee72b5a135697591edea924559286b/heart-dsp/";
const VOICE_FILES = [
  ["front_f32.bin", 3273696, "02e8086ebedf70216efa7beae274351d7ee916579277e83161748a08325d0b49"],
  ["dsp_decoder.npz", 160132, "9d7d1429300bb66e7168812d2d49f48b48174eece03d486ac89a9649c00d29d4"],
  ["meta.json", 970, "dff025a089d22f5b11391805d058a17987c7b405b22cb5c6864a57952b361ba8"],
  ["nano_q8_meta.h", 7324, "989e7192a133b808bcbfb8a34b26a4d6be8ed953a5a9761ad134d060438ae867"],
];
const NUMPY_SIZE = 3_000_000; // a rough size, only for showing the progress

// The kanji dictionary. The numbers are the slots of reserve() in kanji/src/lib.rs
const KANJI_FILES = [
  [0, "metadata.json"], [1, "char_def.bin"], [2, "matrix.mtx"], [3, "dict.trie"],
  [4, "dict.valsidx"], [5, "dict.vals"], [6, "dict.wordsidx"], [7, "dict.words"], [9, "unk.bin"],
];
const KANJI_TEXT = 8;

const SETUP = `
import sys
sys.path.insert(0, "/voice")
from pyxel_voice import reading, voice
from pyxel_voice.sound import HEADER

def look(text, accents):
    """What is in this text? English, Japanese, and something that only the dictionary can read"""
    plain, _ = reading.read_marks(text)
    kanji = voice.needs_reader(text)
    kinds = [kind for kind, _, _ in voice.split_languages(plain, accents or kanji)]
    return "en" in kinds, "ja" in kinds, kanji and "ja" in kinds

def open_voice():
    import sanotts
    from pyxel_voice import english
    synthesizer = sanotts.Synthesizer(english.VOICE, voice_dir="/voice/heart")
    english._synthesizer = lambda: synthesizer

def begin(text, kanji, pitch, speed, intonation, japanese):
    """Returns the pieces of this text and the list of what nobody could read. Every text keeps its
    own, because an older text may still be waiting for its files while a newer one is spoken."""
    unread = []
    reader = (lambda sentence: reading.words_from_csv(read_kanji(sentence))) if kanji else None
    style = voice.Style(pitch=pitch, speed=speed, intonation=intonation, japanese=japanese)
    return voice.build_pieces(text, style, reader=reader, accents=kanji, unread=unread), unread

def advance(pieces):
    return next(pieces, None)
`;

/** Something that went wrong. code: "start", "english", "mei", "kanji" (could not be loaded), "silent" or "other". */
export class Trouble extends Error {
  constructor(code, detail = "") {
    super(detail || code);
    this.code = code;
    this.detail = detail;
  }
}

/** Finds out what kind of trouble an error is. */
export function explain(error) {
  if (error instanceof Trouble) return error;
  const detail = lastLine(error);
  return detail.includes("nothing to speak") ? new Trouble("silent") : new Trouble("other", detail);
}

/** Checks the content, so that nothing broken or changed on the way is used. */
export async function matches(bytes, sha256) {
  if (!sha256) return true;
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", bytes));
  return sha256 === [...digest].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}

export class Engine {
  /**
   * loadPyodide: starts Pyodide (gets the places to load it from, returns Pyodide)
   * fetchBytes: (url, SHA-256 of the content, function that is told the progress) => Uint8Array
   * base: where this page is
   * report: is told (what, amount done, whole amount)
   */
  constructor({ loadPyodide, fetchBytes, base, report = () => {} }) {
    Object.assign(this, { loadPyodide, fetchBytes, base, report });
    this.waiting = {};
  }

  // Nothing is fetched twice. After a failure, the next call may try again
  once(name, work) {
    this.waiting[name] ??= Promise.resolve().then(work).catch((error) => {
      delete this.waiting[name];
      throw error instanceof Trouble ? error : new Trouble(name, lastLine(error));
    });
    return this.waiting[name];
  }

  // After a failure, the files that still arrive are not worth a word
  tell(name, done, total) {
    if (this.waiting[name]) this.report(name, done, total);
  }

  start() {
    return this.once("start", async () => {
      this.tell("start", 0, 1);
      const [python, source] = await Promise.all([
        this.loadPyodide(PYODIDE_URLS, PACKAGE_URL),
        this.fetchBytes(new URL("pyxel_voice.zip", this.base)),
      ]);
      python.unpackArchive(source, "zip", { extractDir: "/voice" });
      python.runPython(SETUP);
      this.python = python;
      this.header = python.globals.get("HEADER");
      this.tell("start", 1, 1);
    });
  }

  numpy() {
    this.calculator ??= this.python
      .loadPackage("numpy", { messageCallback: () => {} })
      // Pyodide does not say when it did not arrive, but then this fails
      .then(() => this.python.runPython("import numpy"))
      .catch((error) => {
        console.warn(error);
        this.calculator = null;
        throw new Error("numpy");
      });
    return this.calculator;
  }

  /** The calculation for the Japanese voice Mei. Her voice itself is in pyxel_voice.zip. */
  mei() {
    return this.once("mei", async () => {
      await this.start();
      this.tell("mei", 0, 1);
      await this.numpy();
      this.tell("mei", 1, 1);
    });
  }

  english() {
    return this.once("english", async () => {
      await this.start();
      const files = [
        { ...SANOTTS_WHEEL, name: "sanotts.whl" },
        ...VOICE_FILES.map(([name, size, sha256]) => ({ url: VOICE_URL + name, name, size, sha256 })),
      ];
      const total = files.reduce((sum, file) => sum + file.size, NUMPY_SIZE);
      const done = files.map(() => 0);
      let numpy = 0;
      const show = () => this.tell("english", numpy + done.reduce((a, b) => a + b, 0), total);
      show();
      const [, ...bytes] = await Promise.all([
        this.numpy().then(() => {
          numpy = NUMPY_SIZE;
          show();
        }),
        ...files.map((file, index) =>
          this.fetchBytes(file.url, file.sha256, (size) => {
            done[index] = size;
            show();
          }),
        ),
      ]);
      this.python.unpackArchive(bytes[0], "wheel", { extractDir: "/voice" });
      this.python.FS.mkdirTree("/voice/heart");
      VOICE_FILES.forEach(([name], index) =>
        this.python.FS.writeFile(`/voice/heart/${name}`, bytes[index + 1]),
      );
      this.python.runPython("import importlib; importlib.invalidate_caches(); open_voice()");
      this.tell("english", 1, 1);
    });
  }

  kanji() {
    return this.once("kanji", async () => {
      await this.start();
      const list = await this.fetchBytes(new URL("kanji/files.json", this.base));
      const files = JSON.parse(new TextDecoder().decode(list));
      const total = Object.values(files).reduce((sum, { size }) => sum + size, 0);
      const done = {};
      const get = async (name) => {
        const file = `${name}.gz`;
        const url = new URL(`kanji/${file}`, this.base);
        const packed = await this.fetchBytes(url, files[file].sha256, (size) => {
          done[name] = size;
          this.tell("kanji", Object.values(done).reduce((a, b) => a + b, 0), total);
        });
        const stream = new Blob([packed]).stream().pipeThrough(new DecompressionStream("gzip"));
        return new Uint8Array(await new Response(stream).arrayBuffer());
      };
      const [program, ...parts] = await Promise.all([
        get("kanji_reader.wasm"),
        ...KANJI_FILES.map(([, name]) => get(name)),
      ]);
      const { instance } = await WebAssembly.instantiate(program, {});
      const reader = instance.exports;
      const put = (slot, bytes) => {
        const place = reader.reserve(slot, bytes.length);
        new Uint8Array(reader.memory.buffer).set(bytes, place);
      };
      const result = () =>
        new TextDecoder().decode(
          new Uint8Array(reader.memory.buffer, reader.result_ptr(), reader.result_len()),
        );
      KANJI_FILES.forEach(([slot], index) => put(slot, parts[index]));
      if (reader.open()) throw new Error(`the dictionary does not open: ${result()}`);
      this.python.globals.set("read_kanji", (text) => {
        put(KANJI_TEXT, new TextEncoder().encode(text));
        if (reader.read()) throw new Error(`the dictionary does not read: ${result()}`);
        return result();
      });
      this.tell("kanji", 1, 1);
    });
  }

  /** Fetches what this text needs. Returns whether the dictionary is used. */
  async prepare(text, { accents = false, japanese = "mei" } = {}) {
    await this.start();
    const mei = japanese === "mei";
    const [hasEnglish, hasJapanese, needed] = this.python.globals.get("look")(text, accents || mei).toJs();
    const wanted = needed || (hasJapanese && (accents || mei));
    const [kanji] = await Promise.all([
      // Kana can also be read without the dictionary, only not with their accents
      wanted && this.kanji().then(() => true, (error) => {
        if (needed || accents) throw error;
        return false;
      }),
      hasJapanese && mei && this.mei(),
      hasEnglish && this.english(),
    ]);
    return kanji;
  }

  /** Yields the four pieces of MML of each sentence. At last it returns the characters nobody could read. */
  async *make(text, { accents = false, japanese = "mei", pitch = 0, speed = 1, intonation = 1 } = {}) {
    const kanji = await this.prepare(text, { accents, japanese });
    const get = (name) => this.python.globals.get(name);
    const made = get("begin")(text, kanji, pitch, speed, intonation, japanese);
    const [pieces, unread] = made.toJs({ depth: 1 });
    made.destroy();
    const advance = get("advance");
    try {
      for (;;) {
        const piece = advance(pieces);
        if (!piece) break;
        const mml = piece.toJs();
        piece.destroy();
        yield mml;
      }
      return unread.toJs();
    } finally {
      pieces.destroy();
      unread.destroy();
    }
  }
}

/** Joins the MML of all sentences into four pieces that play without a break. */
export function joinPieces(pieces, header) {
  return [0, 1, 2, 3].map(
    (channel) => header + pieces.map((piece) => piece[channel].slice(header.length)).join(""),
  );
}

/** The last line of an error. In an error from Python, that is the one that says what happened. */
function lastLine(error) {
  const lines = String(error?.message ?? error).trim().split("\n");
  return lines[lines.length - 1].replace(/^\w*(Error|Exception): /, "");
}
