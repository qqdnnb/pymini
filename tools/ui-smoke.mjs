/* 界面冒烟测试（需先 npm i jsdom）：node tools/ui-smoke.mjs android/assets */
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
for (const css of ["liquid-glass.css", "style.css"]) {
  const style = window.document.createElement("style");
  style.textContent = fs.readFileSync(path.join(ROOT, css), "utf8");
  window.document.head.appendChild(style);
}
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
  "js/app.js": "globalThis.__app = app; globalThis.__showPage = showPage;",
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
const opacityOf = (name) => window.getComputedStyle(window.document.querySelector(`.page[data-page="${name}"]`)).opacity;
assert(opacityOf("editor") === "1", "编辑页可见");
const drawersDefault = window.document.documentElement.classList.contains("layout-drawers");
if (drawersDefault) {
  assert(!$("#page-files").classList.contains("active"), "文件抽屉默认关闭");
  assert(!$("#page-output").classList.contains("active"), "输出抽屉默认关闭");
} else {
  assert(opacityOf("files") === "0", "文件页不可见（无堆叠）");
  assert(opacityOf("output") === "0", "输出页不可见（无堆叠）");
}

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
assert(!!$("#set-layout"), "设置里有手机布局");
assert(!!$("#set-ui"), "设置里有界面主题");
$("#set-layout").value = "drawers";
$("#set-ui").value = "aurora";
$("#dialog-ok").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(window.document.documentElement.classList.contains("layout-drawers"), "抽屉布局已启用");
assert(window.document.documentElement.dataset.ui === "aurora", "极光主题已启用");

$('.nav-btn[data-goto="files"]').dispatchEvent(new window.Event("click", { bubbles: true }));
assert($("#page-files").classList.contains("active"), "抽屉：文件面板滑出");
assert(window.document.documentElement.classList.contains("drawer-open"), "抽屉打开时编辑器后退");
assert(!$("#scrim").hidden, "抽屉：遮罩出现");
$("#scrim").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(!$("#page-files").classList.contains("active"), "点击遮罩关闭抽屉");
assert($("#page-editor").classList.contains("active"), "关闭后回到编辑器");
assert(!window.document.documentElement.classList.contains("drawer-open"), "关闭后编辑器恢复");

function drag(fromX, toX) {
  const down = new window.MouseEvent("pointerdown", { clientX: fromX, clientY: 400, bubbles: true });
  const move = new window.MouseEvent("pointermove", { clientX: (fromX + toX) / 2, clientY: 401, bubbles: true });
  const up = new window.MouseEvent("pointerup", { clientX: toX, clientY: 402, bubbles: true });
  window.document.body.dispatchEvent(down);
  window.document.body.dispatchEvent(move);
  const follow = window.document.querySelector("#page-files").style.transform;
  window.document.body.dispatchEvent(up);
  return follow;
}
function swipe(fromX, toX) {
  const down = new window.MouseEvent("pointerdown", { clientX: fromX, clientY: 400, bubbles: true });
  const up = new window.MouseEvent("pointerup", { clientX: toX, clientY: 402, bubbles: true });
  window.document.body.dispatchEvent(down);
  window.document.body.dispatchEvent(up);
}
const follow = drag(5, 900);
assert(follow && follow.includes("translateX"), "抽屉跟手拖动（transform 生效）");
assert($("#page-files").classList.contains("active"), "拖动松手打开文件抽屉");
$("#scrim").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(!$("#page-files").classList.contains("active"), "遮罩关闭文件抽屉");

function setWidth(width) {
  Object.defineProperty(window, "innerWidth", { configurable: true, value: width });
  window.dispatchEvent(new window.Event("resize"));
}
setWidth(980);
assert(window.document.documentElement.classList.contains("compact"), "980px 仍为紧凑单页");
setWidth(1400);
assert(window.document.documentElement.classList.contains("compact"), "默认 1400px 也不进三栏");
setWidth(400);
setWidth(400);
assert(window.document.documentElement.classList.contains("compact"), "400px 回到紧凑单页");

$("#code").dispatchEvent(new window.Event("focusin", { bubbles: true }));
assert(window.document.documentElement.classList.contains("keyboard-open"), "输入时隐藏底部导航");
window.document.body.focus();
$("#code").dispatchEvent(new window.Event("focusout", { bubbles: true }));
await new Promise((resolve) => setTimeout(resolve, 260));
assert(!window.document.documentElement.classList.contains("keyboard-open"), "失焦后恢复底部导航");

setWidth(1400);
$('.nav-btn[data-goto="more"]').dispatchEvent(new window.Event("click", { bubbles: true }));
$("#opt-settings").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(!!$("#set-three-pane"), "设置里有平板三栏开关");
$("#set-three-pane").checked = true;
$("#dialog-ok").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(!window.document.documentElement.classList.contains("compact"), "手动开启后 1400px 才三栏");
$("#opt-settings").dispatchEvent(new window.Event("click", { bubbles: true }));
$("#set-three-pane").checked = false;
$("#dialog-ok").dispatchEvent(new window.Event("click", { bubbles: true }));
assert(window.document.documentElement.classList.contains("compact"), "关闭后回到紧凑布局");

if (errors.length) {
  console.log("\nERRORS:");
  for (const err of errors) console.log(" -", err);
  process.exit(1);
}
console.log("\nUI 冒烟通过");
