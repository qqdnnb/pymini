/* CodeMirror 编辑器：主题、补全、诊断、跳转。 */

const Editor = {
  cm: null,
  api: null,
  ready: false,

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
      if (!this.api) return null;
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
      return {
        list: items.map((item) => ({ text: item.label, displayText: item.label })),
        from,
        to: cursor,
      };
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
      hintOptions: { completeSingle: false, alignWithWord: true },
      lint: { delay: 600, lintOnChange: true },
      extraKeys: {
        "Ctrl-Enter": () => this.callbacks.run && this.callbacks.run(),
        "Cmd-Enter": () => this.callbacks.run && this.callbacks.run(),
        "Ctrl-S": () => this.callbacks.save && this.callbacks.save(),
        "Ctrl-Space": (cm) => cm.showHint({ hint: CodeMirror.hint.python }),
      },
    });

    this.cm.on("change", () => {
      if (this.silent) return;
      if (this.callbacks.change) this.callbacks.change(this.cm.getValue());
    });
    this.cm.on("cursorActivity", () => {
      if (this.callbacks.cursor) this.callbacks.cursor(this.cm.getCursor());
    });
    this.cm.on("inputRead", (cm, change) => {
      const typed = change.text[0];
      if (typed === ".") {
        setTimeout(() => cm.showHint({ hint: CodeMirror.hint.python }), 80);
      }
    });
    this.ready = true;
  },

  setText(text) {
    this.silent = true;
    const cursor = this.cm.getCursor();
    this.cm.setValue(text);
    this.cm.setCursor(cursor);
    this.silent = false;
  },

  getText() {
    return this.cm.getValue();
  },

  focus() {
    this.cm.focus();
  },

  refresh() {
    if (this.cm) this.cm.refresh();
  },

  jump(line, ch) {
    this.cm.setCursor({ line: Math.max(line - 1, 0), ch: Math.max(ch - 1, 0) });
    this.cm.focus();
  },

  lint() {
    if (this.cm) this.cm.performLint();
  },

  setTheme(theme) {
    this.cm.setOption("theme", theme);
    document.documentElement.setAttribute("data-theme",
      theme === "default" ? "light" : "dark");
  },

  setFontSize(size) {
    document.documentElement.style.setProperty("--editor-font", size + "px");
    if (this.cm) this.cm.getWrapperElement().style.fontSize = size + "px";
    this.cm.refresh();
  },

  setTabSize(size) {
    this.cm.setOption("tabSize", size);
    this.cm.setOption("indentUnit", size);
  },
};
