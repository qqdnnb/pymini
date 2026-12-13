/* CodeMirror 编辑器：主题、补全、诊断、参数提示、跳转定义、搜索、动效。 */

const SNIPPETS = [
  { prefix: "def", label: "def 函数模板", text: "def function(args):\n    pass\n" },
  { prefix: "class", label: "class 类模板", text: "class Name:\n    def __init__(self):\n        pass\n" },
  { prefix: "for", label: "for 循环模板", text: "for item in items:\n    pass\n" },
  { prefix: "while", label: "while 循环模板", text: "while condition:\n    pass\n" },
  { prefix: "try", label: "try/except 模板", text: "try:\n    pass\nexcept Exception as err:\n    print(err)\n" },
  { prefix: "with", label: "with 模板", text: "with open(path) as f:\n    pass\n" },
  { prefix: "if", label: "if/else 模板", text: "if condition:\n    pass\nelse:\n    pass\n" },
];

const Editor = {
  cm: null,
  api: null,
  ready: false,
  silent: false,
  sigTimer: 0,
  multi: { offsets: [], syncing: false },

  setLanguage(path) {
    const java = /\.java$/i.test(path || "");
    this.javaMode = java;
    this.cm.setOption("mode", java ? "text/x-java" : "python");
    this.cm.setOption("lint", java ? false : { delay: 600, lintOnChange: true });
  },

  init(api, callbacks) {
    this.api = api;
    this.callbacks = callbacks || {};

    CodeMirror.registerHelper("lint", "python", (text) => {
      try {
        const problems = this.api.lint(text).toJs({ dict_converter: Object.fromEntries });
        return problems.map((item) => ({
          message: item.message,
          severity: item.severity === 2 ? "warning" : "error",
          from: { line: item.line - 1, ch: Math.max(item.col - 1, 0) },
          to: { line: item.line - 1, ch: Math.max(item.col, 1) },
        }));
      } catch (err) {
        return [];
      }
    });

    CodeMirror.registerHelper("hint", "python", (cm) => {
      if (!this.api || !this.api.complete) return null;
      const cursor = cm.getCursor();
      const offset = cm.indexFromPos(cursor);
      const text = cm.getValue();
      let items = [];
      try {
        items = this.api.complete(text, offset).toJs({ dict_converter: Object.fromEntries });
      } catch (err) {
        return null;
      }
      const prefix = /[A-Za-z0-9_]*$/.exec(text.slice(0, offset))[0];
      const from = { line: cursor.line, ch: cursor.ch - prefix.length };
      const list = items.map((item) => ({
        text: item.label,
        displayText: item.label,
        className: item.kind === 14 ? "hint-keyword" : item.kind === 3 ? "hint-builtin" : "",
      }));
      if (!prefix.includes(".") && prefix) {
        for (const snippet of SNIPPETS) {
          if (snippet.prefix.startsWith(prefix.toLowerCase())) {
            list.push({ text: snippet.text, displayText: "✂ " + snippet.label, className: "hint-snippet" });
          }
        }
      }
      return { list, from, to: cursor };
    });

    this.cm = CodeMirror.fromTextArea(document.getElementById("code"), {
      mode: "python",
      theme: "dracula",
      lineNumbers: true,
      indentUnit: 4,
      tabSize: 4,
      indentWithTabs: false,
      matchBrackets: true,
      autoCloseBrackets: true,
      styleActiveLine: true,
      foldGutter: true,
      gutters: ["CodeMirror-linenumbers", "CodeMirror-foldgutter", "CodeMirror-lint-markers"],
      lineWrapping: true,
      hintOptions: { completeSingle: false, alignWithWord: true, closeOnUnfocus: true },
      lint: { delay: 600, lintOnChange: true },
      extraKeys: {
        "Ctrl-Enter": () => this.callbacks.run && this.callbacks.run(),
        "Cmd-Enter": () => this.callbacks.run && this.callbacks.run(),
        "Ctrl-S": () => this.callbacks.save && this.callbacks.save(),
        "Ctrl-F": "find",
        "Cmd-F": "find",
        "Ctrl-H": "replace",
        "Ctrl-Space": (cm) => cm.showHint({ hint: CodeMirror.hint.python }),
        "Ctrl-G": "findNext",
        "Esc": (cm) => {
          this.hideSignature();
          this.clearMultiCursors();
          cm.getWrapperElement().focus();
        },
      },
    });

    const inputField = this.cm.getInputField && this.cm.getInputField();
    if (inputField) {
      inputField.setAttribute("autocorrect", "off");
      inputField.setAttribute("autocapitalize", "off");
      inputField.setAttribute("spellcheck", "false");
    }

    this.cm.on("change", (cm, change) => {
      if (this.silent) return;
      this.animateInput(cm, change);
      this.scheduleSignature(cm);
      if (this.callbacks.change) this.callbacks.change(cm.getValue(), change);
    });

    this.cm.on("cursorActivity", () => {
      this.renderMultiCursors();
      this.scheduleSignature(this.cm);
      if (this.callbacks.cursor) this.callbacks.cursor(this.cm.getCursor());
    });

    this.cm.on("inputRead", (cm, change) => {
      const typed = change.text[0];
      if (typed === ".") {
        clearTimeout(this.hintTimer);
        this.hintTimer = setTimeout(() => {
          if (!cm.state.completionActive) cm.showHint({ hint: CodeMirror.hint.python, completeSingle: false });
        }, 80);
        return;
      }
      if (this.javaMode) return;
      if (!/[A-Za-z_\u4e00-\u9fff]/.test(typed) || change.origin === "paste") return;
      clearTimeout(this.hintTimer);
      this.hintTimer = setTimeout(() => {
        if (cm.state.completionActive) return;
        const cursor = cm.getCursor();
        const line = cm.getRange({ line: cursor.line, ch: 0 }, cursor);
        const word = /[A-Za-z_][A-Za-z0-9_]*$/.exec(line);
        if (word && word[0].length >= 2) {
          cm.showHint({ hint: CodeMirror.hint.python, completeSingle: false });
        }
      }, 150);
    });

    this.cm.on("mousedown", (cm, event) => {
      const altClick = event.altKey;
      const ctrlClick = (event.ctrlKey || event.metaKey) && !event.altKey;
      if (altClick) {
        event.preventDefault();
        const pos = cm.coordsChar({ left: event.clientX, top: event.clientY });
        this.addMultiCursor(pos);
        return;
      }
      if (ctrlClick) {
        event.preventDefault();
        const pos = cm.coordsChar({ left: event.clientX, top: event.clientY });
        const word = cm.getWordAt(pos).string;
        if (word) this.jumpToDefinition(word);
        return;
      }
    });

    this.cm.on("changes", (cm, changes) => {
      if (this.multi.syncing) return;
      for (const change of changes) {
        const origin = change.origin || "";
        if (!(origin.indexOf("+input") === 0 || origin.indexOf("+delete") === 0)) continue;
        if (!this.multi.offsets.length) continue;
        this.replicateChange(change);
      }
    });

    this.cm.on("blur", () => this.hideSignature());
    this.ready = true;
  },

  animateInput(cm, change) {
    if (!window.FX || FX.reduced()) return;
    const removed = change.removed && change.removed.join("").length;
    const inserted = change.text.join("").length;
    if (removed > 0) FX.swipe(cm);
    if (inserted === 1 && !(change.text[0] === "\n")) FX.pop(cm);
  },

  /* -------------------------------------------------------------- 参数提示 */
  scheduleSignature(cm) {
    clearTimeout(this.sigTimer);
    this.sigTimer = setTimeout(() => this.updateSignature(cm), 140);
  },

  callContext(cm) {
    const cursor = cm.getCursor();
    let before = "";
    try {
      before = cm.getRange({ line: 0, ch: 0 }, cursor);
    } catch (err) {
      return null;
    }
    let depth = 0;
    let inString = null;
    for (let index = before.length - 1; index >= 0; index -= 1) {
      const ch = before[index];
      if (inString) {
        if (ch === inString) inString = null;
        continue;
      }
      if (ch === "'" || ch === '"') { inString = ch; continue; }
      if (ch === ")") { depth += 1; continue; }
      if (ch === "(") {
        if (depth === 0) {
          const match = /([A-Za-z_][\w.]*)\s*$/.exec(before.slice(0, index));
          if (!match) return null;
          const full = match[1];
          const name = full.includes(".") ? full.split(".").pop() : full;
          if (["if", "while", "for", "return", "print"].includes(full)) return { name, full };
          return { name, full };
        }
        depth -= 1;
      }
    }
    return null;
  },

  updateSignature(cm) {
    if (!this.api || !this.api.signature) return;
    const context = this.callContext(cm);
    if (!context) { this.hideSignature(); return; }
    let signature = null;
    try {
      signature = this.api.signature(cm.getValue(), context.name);
    } catch (err) {
      signature = null;
    }
    if (!signature) { this.hideSignature(); return; }
    const popup = document.getElementById("sig-pop");
    popup.textContent = signature;
    popup.hidden = false;
    const point = this.cursorPoint(cm);
    if (point) {
      const host = document.getElementById("editor-host");
      const maxLeft = host.clientWidth - popup.offsetWidth - 8;
      popup.style.left = Math.max(8, Math.min(point.left, maxLeft)) + "px";
      popup.style.top = Math.max(4, point.top - 40) + "px";
    }
  },

  hideSignature() {
    const popup = document.getElementById("sig-pop");
    if (popup) popup.hidden = true;
  },

  /* -------------------------------------------------------------- 跳转定义 */
  jumpToDefinition(word) {
    if (!this.api || !this.api.definition) return;
    let line = null;
    try {
      line = this.api.definition(this.cm.getValue(), word);
    } catch (err) {
      line = null;
    }
    if (!line) {
      if (window.toast) toast(`找不到 ${word} 的定义`);
      return;
    }
    this.cm.setCursor({ line: line - 1, ch: 0 });
    this.cm.focus();
    FX.lineFlash(this.cm, line - 1);
    FX.haptic(10);
    if (this.callbacks.definition) this.callbacks.definition(word, line);
  },

  /* -------------------------------------------------------------- 多光标 */
  addMultiCursor(pos) {
    const offset = this.cm.indexFromPos(pos);
    if (this.multi.offsets.includes(offset)) return;
    this.multi.offsets.push(offset);
    this.multi.offsets.sort((a, b) => a - b);
    this.renderMultiCursors();
    FX.haptic(8);
    if (window.toast) toast(`多光标：${this.multi.offsets.length + 1} 个（Esc 清除）`);
  },

  clearMultiCursors(silent) {
    if (!this.multi.offsets.length) return;
    this.multi.offsets = [];
    this.renderMultiCursors();
    if (!silent && window.toast) toast("已清除多光标");
  },

  renderMultiCursors() {
    const layer = document.getElementById("cursor-layer");
    if (!layer) return;
    layer.innerHTML = "";
    const height = this.cm.defaultTextHeight ? this.cm.defaultTextHeight() : 18;
    for (const offset of this.multi.offsets) {
      const pos = this.cm.posFromIndex(offset);
      let coords;
      try {
        coords = this.cm.charCoords(pos, "local");
      } catch (err) {
        continue;
      }
      const caret = document.createElement("i");
      caret.className = "extra-caret";
      caret.style.left = coords.left + "px";
      caret.style.top = coords.top + "px";
      caret.style.height = Math.max(height - 2, 10) + "px";
      layer.appendChild(caret);
    }
  },

  replicateChange(change) {
    const cm = this.cm;
    const inserted = change.text.join("\n");
    const removed = change.removed.join("\n");
    const insertedLen = inserted.length;
    const removedLen = removed.length;
    if (!insertedLen && !removedLen) return;
    const baseFrom = cm.indexFromPos(change.from);
    const baseTo = cm.indexFromPos(change.to);
    const delta = insertedLen - removedLen;
    const adjusted = this.multi.offsets.map((offset) => {
      if (offset >= baseTo) return offset + delta;
      if (offset > baseFrom) return baseTo + insertedLen;
      return offset;
    });

    const targets = adjusted.map((offset, index) => ({ offset, index }))
      .sort((a, b) => b.offset - a.offset);
    const next = adjusted.slice();
    const self = this;
    cm.operation(() => {
      self.multi.syncing = true;
      try {
        for (const target of targets) {
          let from = target.offset;
          let to = target.offset;
          if (removedLen > 0) {
            from = Math.max(0, target.offset - removedLen);
            to = target.offset;
          }
          cm.replaceRange(inserted, cm.posFromIndex(from), cm.posFromIndex(to), "+multi");
          next[target.index] = from + insertedLen;
        }
      } finally {
        self.multi.syncing = false;
      }
    });
    this.multi.offsets = next.sort((a, b) => a - b);
    this.renderMultiCursors();
  },

  setText(text) {
    this.clearMultiCursors(true);
    this.silent = true;
    const cursor = this.cm.getCursor();
    this.cm.setValue(text);
    this.cm.setCursor(cursor);
    this.silent = false;
  },

  getText() { return this.cm.getValue(); },
  focus() { this.cm.focus(); },
  refresh() { if (this.cm) this.cm.refresh(); },
  lint() { if (this.cm) this.cm.performLint(); },

  jump(line, ch) {
    this.cm.setCursor({ line: Math.max(line - 1, 0), ch: Math.max(ch - 1, 0) });
    this.cm.focus();
    FX.lineFlash(this.cm, Math.max(line - 1, 0));
  },

  setTheme(theme) {
    this.cm.setOption("theme", theme);
    document.documentElement.setAttribute("data-theme", theme === "default" ? "light" : "dark");
  },

  setFontSize(size) {
    if (this.cm) this.cm.getWrapperElement().style.fontSize = size + "px";
    this.cm.refresh();
  },

  setTabSize(size) {
    this.cm.setOption("tabSize", size);
    this.cm.setOption("indentUnit", size);
  },

  format() {
    if (!this.api || !this.api.format) return false;
    try {
      const formatted = this.api.format(this.cm.getValue());
      if (!formatted) return false;
      const cursor = this.cm.getCursor();
      this.setText(formatted);
      this.cm.setCursor(cursor);
      if (this.callbacks.change) this.callbacks.change(formatted, null);
      FX.lineFlash(this.cm, cursor.line);
      return true;
    } catch (err) {
      return false;
    }
  },
};
