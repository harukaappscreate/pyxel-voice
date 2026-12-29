// Two texts at the same time. The older one waits for its files, and when they arrive, the newer one
// is being made. Each has to keep its own sentences. Python and all downloads are stand-ins here.
import assert from "node:assert/strict";

import { Engine, Trouble } from "../../docs/engine.js";

const TEXTS = { older: ["o1", "o2"], newer: ["n1", "n2", "n3", "n4", "n5"] };
const pause = (ms = 0) => new Promise((resolve) => setTimeout(resolve, ms));
const proxy = (value) => ({ toJs: () => value, destroy() {} });

function engineWith(fetchBytes) {
  const names = {
    HEADER: "H",
    look: (text) => proxy([text === "older", false]),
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
  return new Engine({ loadPyodide: async () => python, fetchBytes, base: "https://example.com/" });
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
net = true;
await second.prepare("older");
console.log("Two texts at once, and a failed download: passed");
