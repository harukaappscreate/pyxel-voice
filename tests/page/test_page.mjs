// Tests the page without a browser: jsdom stands in for the page, a thread for the worker.
//   cd tests/page && npm install && npm test
// NO_ENGLISH=1 leaves out what needs sanoTTS from the net. Looks and sound are not tested here.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Worker as Thread } from "node:worker_threads";

import { JSDOM } from "jsdom";

import { PAGE } from "./browser.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DOCS = path.resolve(HERE, "../../docs");
const OUTPUT = process.argv[2]; // where to write the MML that was made (optional)
const ENGLISH = !process.env.NO_ENGLISH;

// -------------------- Instead of a browser --------------------

const dom = new JSDOM(fs.readFileSync(path.join(DOCS, "index.html"), "utf8"), { url: PAGE });
const { window } = dom;
const { document } = window;
globalThis.document = document;
globalThis.addEventListener = window.addEventListener.bind(window);

let thread;
class Worker {
  constructor(url, options) {
    assert.equal(options.type, "module");
    thread = new Thread(new URL("browser.mjs", import.meta.url));
    thread.on("error", (error) => {
      throw error;
    });
  }
  addEventListener(name, listen) {
    if (name === "message") thread.on("message", (data) => listen({ data }));
  }
  postMessage(message) {
    thread.postMessage(message);
  }
}
globalThis.Worker = Worker;

const player = {
  voiceQueue: [], voiceStop: false, voiceState: "",
  pyxelContext: { resolveInput: null },
};
Object.defineProperty(document.getElementById("player"), "contentWindow", { value: player });

let clipboard = "";
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: { clipboard: { writeText: async (text) => void (clipboard = text) } },
});
let saved;
URL.createObjectURL = (blob) => ((saved = blob), "blob:test");
URL.revokeObjectURL = () => {};
window.HTMLAnchorElement.prototype.click = function () {
  saved.name = this.download;
};

const $ = (id) => document.getElementById(id);
const click = (id) => $(id).dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function until(check, what, seconds = 60) {
  for (let count = 0; count < seconds * 50; count++) {
    if (check()) return;
    await sleep(20);
  }
  throw new Error(`timed out: ${what}. The page says: ${$("status").textContent}`);
}
const asked = () =>
  new Promise((resolve) => {
    const listen = (data) => {
      if (data.type !== "asked") return;
      thread.off("message", listen);
      resolve(data);
    };
    thread.on("message", listen);
    thread.postMessage({ type: "asked" });
  });
async function speak(text) {
  $("text").value = text;
  player.voiceQueue.length = 0;
  const begin = performance.now();
  click("speak");
  await until(() => player.voiceQueue.length, "the first sentence");
  const first = performance.now() - begin;
  await until(() => !$("mml").hidden, "the MML");
  // Until all of it has gone to player.html
  await sleep(120);
  console.log(`  ${text.slice(0, 24).replaceAll("\n", " ")}: first sound after ${first.toFixed(0)} ms, ` +
    `all after ${(performance.now() - begin - 120).toFixed(0)} ms, ${player.voiceQueue.length} parts`);
}

// The page says that it speaks as long as something is in the queue. This empties it
async function says(pattern) {
  player.voiceQueue.length = 0;
  await sleep(120);
  assert.match($("status").textContent, pattern);
}

// -------------------- The tests --------------------

const HEADER = "T40000Q100O3L6";
const results = {};
globalThis.setInterval = ((real) => (...args) => {
  const timer = real(...args);
  timer.unref();
  return timer;
})(globalThis.setInterval);

await import(pathToFileURL(path.join(DOCS, "app.js")));
const { joinPieces } = await import(pathToFileURL(path.join(DOCS, "engine.js")));

assert.equal(document.documentElement.lang, "en");

const choose = (id) => {
  $(id).checked = true;
  $(id).dispatchEvent(new window.Event("change", { bubbles: true }));
};
assert.ok($("mei").checked && $("kana-accents").hidden, "the page begins with Mei");
choose("robot");
assert.ok(!$("kana-accents").hidden);

console.log("Pyxel is not running yet: the page must not say that it is done");
$("text").value = "こんにちは";
click("speak");
await until(() => !$("mml").hidden, "the MML");
await sleep(120);
assert.equal(player.voiceQueue.length, 0);
assert.match($("status").textContent, /Pyxel is getting ready/);
const { now } = Date;
Date.now = () => now() + 91_000;
await sleep(120);
assert.match($("status").textContent, /Pyxel did not start/);
Date.now = now;
player.voiceState = "ready";
await until(() => player.voiceQueue.length === 1, "it plays as soon as Pyxel runs");
await says(/^Done$/);

console.log("The robot and kana: spoken without the parts for English and without the dictionary");
$("text").value = "";
$("text").dispatchEvent(new window.Event("input"));
player.voiceState = "ready";
let woke = false;
player.pyxelContext.resolveInput = () => (woke = true);
await speak("こんにちは〜！ わたしは、ろぼっと。");
assert.ok(woke, "Pyxel is told about the press");
let web = await asked();
assert.ok(web.asked.every((url) => url.startsWith(PAGE)), "nothing comes from other sites yet");
assert.ok(!web.asked.some((url) => url.includes("kanji")), "nor the dictionary");
results.kana = joinPieces(player.voiceQueue, HEADER);
assert.ok($("credit").hidden);

await speak("はしをわたる");
const plainKana = joinPieces(player.voiceQueue, HEADER);

if (ENGLISH) {
  console.log("English: fetches sanoTTS and nothing else");
  await speak("Hello! How are you today?");
  web = await asked();
  assert.ok(web.asked.some((url) => url.includes("sanotts")));
  assert.ok(!web.asked.some((url) => url.includes("kanji")));
}

console.log("Kanji: now the dictionary is needed");
await speak(ENGLISH ? "橋を渡って、箸を買う。Pyxelは楽しい！" : "橋を渡って、箸を買う。とても楽しい！");
web = await asked();
assert.ok(web.asked.filter((url) => url.includes("kanji/dict.trie.gz")).length === 1);

console.log("Copying and saving");
const queue = [...player.voiceQueue];
const whole = joinPieces(queue, HEADER);
const rows = [...$("channels").querySelectorAll("button")];
assert.equal(rows.length, 4);
for (const [channel, button] of rows.entries()) {
  button.dispatchEvent(new window.MouseEvent("click", { bubbles: true }));
  await sleep(10);
  assert.equal(clipboard, whole[channel], `channel ${channel}`);
}
click("copy-all");
await sleep(10);
assert.equal(clipboard, whole.join("\n") + "\n");
click("save");
assert.equal(await saved.text(), clipboard);
assert.equal(saved.name, "voice.mml");
click("copy-python");
await sleep(10);
results.python = clipboard;
results.mixed = whole;

console.log("The link to MML Studio");
// What the Studio itself does with "?mml=" (web/mml-studio/index.html in Pyxel 3.0.8)
async function studioReads(link) {
  const url = new URL(link);
  assert.equal(url.origin + url.pathname, "https://kitao.dev/pyxel/mml-studio/");
  const raw = atob(url.searchParams.get("mml").replace(/-/g, "+").replace(/_/g, "/"));
  const stream = new Blob([Uint8Array.from(raw, (c) => c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return (await new Response(stream).text()).split(";", 4);
}
await until(() => !$("studio").hidden, "the link");
assert.deepEqual(await studioReads($("open-studio").href), whole);
click("copy-studio");
await sleep(10);
assert.equal(clipboard, $("open-studio").href);

console.log("A long text: begins with the first sentence, and all of it can be copied");
const { SAMPLES } = await import(pathToFileURL(path.join(DOCS, "samples.js")));
const long = (ENGLISH ? SAMPLES.slice(-2) : [SAMPLES.at(-2), SAMPLES.at(-2)]).map(({ text }) => text).join("\n");
await speak(long);
click("copy-all");
await sleep(10);
results.long = clipboard;
results.longText = long;
assert.ok(player.voiceQueue.length > 3);
await until(() => !$("studio-long").hidden, "too long for a link");
assert.ok($("studio").hidden);

console.log("Stopping, a new text, letters nobody can read");
player.voiceQueue.length = 0;
$("text").value = long;
click("speak");
await until(() => player.voiceQueue.length, "the start");
click("stop");
assert.equal(player.voiceQueue.length, 0);
assert.ok(player.voiceStop);
assert.match($("status").textContent, /^The sound is stopped\. The MML is still being made/);
await until(() => !$("mml").hidden, "the MML is made although the sound is stopped");
assert.equal(player.voiceQueue.length, 0, "nothing plays after Stop");
await says(/^The sound is stopped\. The MML is ready/);
$("text").value = "★♪";
click("speak");
await until(() => $("status").textContent.includes("nothing to speak"), "the message");
await speak(ENGLISH ? "Привет, hello" : "彁と猫");
await says(ENGLISH ? /do not know how to read them: Привет/ : /do not know how to read them: 彁/);
$("accents").checked = true;
if (ENGLISH) await speak("Only English.");
await speak("はしをわたる");
assert.notDeepEqual(joinPieces(player.voiceQueue, HEADER), plainKana, "kana-only text gets its accents, too");
$("accents").checked = false;

console.log("Mei");
choose("mei");
assert.ok($("kana-accents").hidden);
await speak("はしをわたる");
assert.ok(!$("credit").hidden, "her name is shown");
results.mei = joinPieces(player.voiceQueue, HEADER);
click("copy-python");
await sleep(10);
assert.match(clipboard, /HTS Voice "Mei"/);
await speak(long);
results.meiLong = joinPieces(player.voiceQueue, HEADER);
await speak("本当ですか？");
results.meiQuestion = joinPieces(player.voiceQueue, HEADER);
if (ENGLISH) {
  await speak("Only English.");
  assert.ok($("credit").hidden);
}
$("text").value = " ";
click("speak");
assert.match($("status").textContent, /Type a text/);

console.log("Japanese");
click("language");
assert.equal(document.documentElement.lang, "ja");
assert.match($("status").textContent, /入れてください/);

if (OUTPUT) fs.writeFileSync(OUTPUT, JSON.stringify(results));
console.log("All passed");
process.exit(0);
