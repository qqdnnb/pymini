/* 界面冒烟测试（需要先 npm i jsdom）：
   node tools/ui-smoke.mjs android/assets
   在无浏览器环境下加载新界面，验证启动、分页、更多页与设置弹窗。 */
import fs from "node:fs";
import path from "node:path";
import { JSDOM } from "jsdom";

const ROOT = process.argv[2] || "android/assets";
let html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
html = html.replace(/<script src="[^"]+"><\/script>\s*/g, "");

const errors = [];
const dom = new JSDOM(html, {
  url: "https://appassets.pymini.local/",
  runScripts: "outside-only",
  pretendToBeVisual: true,
});
const { window } = dom;
const logs = [];
const virtualConsole = dom.window.console;
const originalError = virtualConsole.error;
virtualConsole.error = (...args) => { logs.push(args.join(" ")); originalError(...args); };
window.matchMedia = (query) => ({ matches: false, media: query, addListener() {}, removeListener() {}, addEventListener() {}, removeEventListener() {} });
window.requestAnimationFrame = (fn) => setTimeout(() => fn(0), 0);
window.fetch = async (url) => ({
  ok: true,
  json: async () => [],
  text: async () => "",
});
window.loadPyodide = async () => ({
  version: "3.12.0",
  FS: { mkdirTree() {}, writeFile() {}, readFile() { return new Uint8Array(); } },
  runPythonAsync: async () => {},
  loadPackage: async () => {},
  globals: { get: () => () => ({ out: "", err: "", code: 0, done: true, count: 0 }) },
});

class FakeCM {
  constructor(el, opts = {}) {
    this.el = el;
    this.value = opts.value || "";
    this.handlers = {};
    this.wrap = window.document.createElement("div");
    this.wrap.className = "CodeMirror";
    el.parentNode.insertBefore(this.wrap, el.nextSibling);
  }
}
const fakeMethods = {
  on(ev, fn) { (this.handlers[ev] ||= []).push(fn); return this; },
  getValue() { return this.value; },
  setValue(v) { this.value = v; },
  getCursor() { return { line: 0, ch: 0 }; },
  indexFromPos() { return 0; },
  posFromIndex() { return { line: 0, ch: 0 }; },
  lineCount() { return 1; },
  lastLine() { return 0; },
  getLine() { return ""; },
  getRange() { return ""; },
  getWrapperElement() { return this.wrap; },
  getScroller() { return this.wrap; },
  getDoc() { return this; },
  setOption() {}, refresh() {}, focus() {}, replaceRange() {}, setCursor() {},
  performLint() {}, setSize() {}, addLineWidget() {}, removeLineWidget() {},
  showHint() {}, closeHint() {}, execCommand() {}, setGutterMarker() {},
  addOverlay() {}, scrollIntoView() {}, replaceSelection() {}, undo() {},
  redo() {}, setSelections() {}, addSelection() {}, operation(fn) { fn && fn(); },
  setBookmark() { return { clear() {} }; },
  getSearchCursor() { return { findNext() { return null; }, findPrev() { return null; } }; },
  listSelections() { return [{ anchor: { line: 0, ch: 0 }, head: { line: 0, ch: 0 } }]; },
  getOption() { return false; },
  getInputField() { return this.wrap; },
  addKeyMap() {},
};
for (const [name, fn] of Object.entries(fakeMethods)) FakeCM.prototype[name] = fn;

window.CodeMirror = {
  fromTextArea(el, opts) { return new FakeCM(el, opts); },
  registerHelper() {},
  hint: {},
  Pos: (line, ch) => ({ line, ch }),
  keyMap: {},
  commands: {},
};
window.CodeMirror.prototype = FakeCM.prototype;

const expose = {
  "js/workspace.js": "globalThis.Workspace = Workspace; globalThis.SEED_FILES = typeof SEED_FILES !== 'undefined' ? SEED_FILES : undefined;",
  "js/effects.js": "globalThis.FX = FX;",
  "js/editor.js": "globalThis.Editor = Editor; globalThis.SNIPPETS = SNIPPETS;",
  "js/app.js": "",
};
for (const name of ["js/workspace.js", "js/effects.js", "js/editor.js", "js/app.js"]) {
  const code = fs.readFileSync(path.join(ROOT, name), "utf8") + "\n" + expose[name];
  try {
    window.eval(code);
  } catch (err) {
    errors.push(`${name}: ${err.message}`);
  }
}

window.addEventListener("error", (event) => errors.push("window error: " + event.message));
process.on("uncaughtException", (err) => errors.push("uncaught: " + err.message));

window.document.dispatchEvent(new window.Event("DOMContentLoaded", { bubbles: true }));

function $(sel) { return window.document.querySelector(sel); }
function assert(cond, label) {
  if (cond) console.log("ok -", label);
  else { errors.push("assert: " + label); console.log("FAIL -", label); }
}

await new Promise((resolve) => setTimeout(resolve, 500));

if (!$("#boot").classList.contains("hidden")) {
  console.log("boot-text:", $("#boot-text")?.textContent);
  console.log("boot-error:", $("#boot-error")?.textContent?.slice(0, 800));
  console.log("console logs:", logs.slice(-8).join("\n"));
}
assert($("#boot").classList.contains("hidden"), "启动完成并隐藏启动页");
assert($("#file-tree").children.length > 0, "文件树有内容");
assert($("#tab-bar").children.length > 0, "标签栏有标签");
assert($("#page-editor").classList.contains("active"), "默认进入编辑页");

$('.nav-btn[data-goto="output"]').dispatchEvent(new window.Event("click", { bubbles: true }));
assert($("#page-output").classList.contains("active"), "导航切到输出页");

$('.nav-btn[data-goto="files"]').dispatchEvent(new window.Event("click", { bubbles: true }));
assert($("#page-files").classList.contains("active"), "导航切到文件页");

console.log("step: dir menu");
const dirActions = $('.tree-row.dir .row-actions');
console.log("dirActions:", !!dirActions, "rows:", window.document.querySelectorAll(".tree-row").length);
try { dirActions.dispatchEvent(new window.Event("click", { bubbles: true })); } catch (e) { console.log("dir click threw:", e.message); }
assert(!$("#dialog-mask").hidden, "目录操作菜单可打开");
$("#dialog-cancel").dispatchEvent(new window.Event("click", { bubbles: true }));

$("#btn-more").dispatchEvent(new window.Event("click", { bubbles: true }));
assert($("#page-more").classList.contains("active"), "更多页可打开");

$("#opt-settings").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(!$("#dialog-mask").hidden, "设置弹窗可打开");
assert(!!$("#set-scale"), "设置里有界面缩放");
assert(!!$("#set-worker"), "设置里有 Worker 开关");
$("#dialog-cancel").dispatchEvent(new window.Event("click", { bubbles: true }));

if (errors.length) {
  console.log("\nERRORS:");
  for (const err of errors) console.log(" -", err);
  process.exit(1);
}
console.log("\nUI 冒烟通过");
