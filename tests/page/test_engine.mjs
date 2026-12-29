// Two texts at the same time. The older one waits for its files, and when they arrive, the newer one
// is being made. Each has to keep its own sentences. Python and all downloads are stand-ins here.
import assert from "node:assert/strict";

import { Engine, Trouble } from "../../docs/engine.js";

const TEXTS = { older: ["o1", "o2"], newer: ["n1", "n2", "n3", "n4", "n5"] };
const pause = (ms = 0) => new Promise((resolve) => setTimeout(resolve, ms));
const proxy = (value) => ({ toJs: () => value, destroy() {} });

function engineWith(fetchBytes, report) {
  const names = {
    HEADER: "H",
    look: (text) => proxy([text === "older", text === "kana", false]),
    begin: (text) => {
      const pieces = Object.assign(TEXTS[text].values(), { destroy() {} });
      return { toJs: () => [pieces, proxy([text])], destroy() {} };
    },
    advance: (pieces) => {
      const { value, done } = pieces.next();
      return done ? null : proxy([value]);
    },
  };
  const python = {
    globals: { get: (name) => names[name], set() {} },
    FS: { mkdirTree() {}, writeFile() {} },
    loadPackage: async () => {},
    runPython() {},
    unpackArchive() {},
  };
  return new Engine({ loadPyodide: async () => python, fetchBytes, report, base: "https://example.com/" });
}

const waiting = [];
const engine = engineWith((url) =>
  String(url).endsWith("pyxel_voice.zip")
    ? Promise.resolve(new Uint8Array())
    : new Promise((resolve) => waiting.push(() => resolve(new Uint8Array()))),
);
await engine.start();

async function run(text, each = () => {}) {
  const made = [];
  const pieces = engine.make(text);
  for (;;) {
    const { value, done } = await pieces.next();
    if (done) return { made, unread: value };
    made.push(value[0]);
    await each(made.length);
  }
}

const older = run("older");
await pause(5);
const newer = await run("newer", async (count) => {
  if (count === 2) waiting.forEach((arrive) => arrive());
  await pause(5);
});
assert.deepEqual(newer, { made: TEXTS.newer, unread: ["newer"] });
assert.deepEqual(await older, { made: TEXTS.older, unread: ["older"] });

// A failed download says what is missing, and the next try may work
let net = false;
const second = engineWith(async (url) => {
  if (!net && !String(url).endsWith("pyxel_voice.zip")) throw new TypeError("Failed to fetch");
  return new Uint8Array();
});
await assert.rejects(second.prepare("older"), (error) => error instanceof Trouble && error.code === "english");
// Kana can be spoken without the dictionary, as long as nobody asked for the accents
assert.equal(await second.prepare("kana"), false);
await assert.rejects(second.prepare("kana", { japanese: "robot", accents: true }), (error) => error.code === "kanji");
assert.equal(await second.prepare("kana", { japanese: "robot" }), false);
net = true;
await second.prepare("older");
// Without numpy the Japanese voice is missing, and the message says so
const third = engineWith(async () => new Uint8Array());
await third.start();
third.python.loadPackage = () => Promise.reject(new Error("no net"));
await assert.rejects(third.prepare("kana"), (error) => error.code === "mei");
delete third.python.loadPackage;
third.python.loadPackage = async () => {};
await third.prepare("kana");

// What still arrives after a failure must not look as if something were being loaded
const told = [];
const fourth = engineWith(
  async (url, _, progress = () => {}) => {
    if (String(url).endsWith(".whl")) throw new TypeError("Failed to fetch");
    await pause(20);
    progress(1);
    return new Uint8Array();
  },
  (what) => told.push(what),
);
await assert.rejects(fourth.prepare("older"), (error) => error.code === "english");
told.length = 0;
await pause(50);
assert.deepEqual(told, []);
console.log("Two texts at once, and failed downloads: passed");
