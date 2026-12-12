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
        "Esc": (cm) => { this.hideSignature(); cm.getWrapperElement().focus(); },
      },
    });

    this.cm.on("change", (cm, change) => {
      if (this.silent) return;
      this.animateInput(cm, change);
      this.scheduleSignature(cm);
      if (this.callbacks.change) this.callbacks.change(cm.getValue(), change);
    });

    this.cm.on("cursorActivity", () => {
      this.scheduleSignature(this.cm);
      if (this.callbacks.cursor) this.callbacks.cursor(this.cm.getCursor());
    });

    this.cm.on("inputRead", (cm, change) => {
      const typed = change.text[0];
      if (typed === ".") {
        setTimeout(() => cm.showHint({ hint: CodeMirror.hint.python }), 90);
      }
    });

    this.cm.on("mousedown", (cm, event) => {
      if (!(event.ctrlKey || event.metaKey || event.altKey)) return;
      event.preventDefault();
      const pos = cm.coordsChar({ left: event.clientX, top: event.clientY });
      const word = cm.getWordAt(pos).string;
      if (!word) return;
      this.jumpToDefinition(word);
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

  setText(text) {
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
