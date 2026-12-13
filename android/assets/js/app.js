/* pymini 安卓 IDE 主逻辑：启动、界面、运行、导入导出。 */

const SETTINGS_KEY = "pymini.settings.v1";

const app = {
  pyodide: null,
  api: null,
  ready: false,
  running: false,
  stopRequested: false,
  problems: [],
  settings: { fontSize: 13.5, theme: "dracula", tabSize: 4, wrap: true,
              uiScale: 1, outCollapsed: false, workerMode: false,
              uiTheme: "dark", layout: "pages", threePane: false },
  pyminiFiles: {},
  runnerText: "",
  worker: null,
  workerReady: false,
  workerRunning: false,
  workerFinish: null,
  stopped: false,
  saveTimer: 0,
  lintTimer: 0,
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));

function toast(message) {
  const node = $("#toast");
  node.textContent = message;
  node.hidden = false;
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => { node.hidden = true; }, 2200);
}

function setStatusRight(text) {
  const chip = $("#status-right");
  chip.textContent = text;
  FX.flash(chip);
}

function copyText(text) {
  if (!text) { toast("没有可复制的内容"); return; }
  const done = () => toast("已复制");
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
  } else {
    fallbackCopy(text, done);
  }
}

function fallbackCopy(text, done) {
  const area = document.createElement("textarea");
  area.value = text;
  area.style.position = "fixed";
  area.style.opacity = "0";
  document.body.appendChild(area);
  area.select();
  try { document.execCommand("copy"); done(); }
  catch (err) { toast("复制失败"); }
  area.remove();
}

/* ---------------------------------------------------------------- 设置 */
function loadSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "null");
    if (saved) Object.assign(app.settings, saved);
  } catch (err) { /* 忽略 */ }
}

function saveSettings() {
  localStorage.setItem(SETTINGS_KEY, JSON.stringify(app.settings));
}

function applySettings() {
  Editor.setTheme(app.settings.theme);
  Editor.setFontSize(app.settings.fontSize);
  Editor.setTabSize(app.settings.tabSize);
  Editor.cm.setOption("lineWrapping", !!app.settings.wrap);
  document.documentElement.dataset.ui = app.settings.uiTheme || "dark";
  document.documentElement.classList.remove("layout-drawers");
  const scale = Number(app.settings.uiScale || 1);
  document.body.style.zoom = scale === 1 ? "" : String(scale);
  setTimeout(() => Editor.refresh(), 60);
}

function updateCompact() {
  const threePane = !!app.settings.threePane;
  const compact = !(threePane && window.innerWidth >= 1100);
  document.documentElement.classList.toggle("compact", compact);
  return compact;
}

function isWide() {
  updateCompact();
  return !document.documentElement.classList.contains("compact");
}

function updateNavPill() {
  const nav = $("#bottom-nav");
  const active = nav.querySelector(".nav-btn.active");
  const pill = nav.querySelector(".nav-pill");
  if (!active || !pill) return;
  const navRect = nav.getBoundingClientRect();
  const rect = active.getBoundingClientRect();
  pill.style.width = rect.width + "px";
  pill.style.transform = "translateX(" + (rect.left - navRect.left) + "px)";
}

function drawersMode() {
  // 统一为整页切换，抽屉逻辑保留代码但不再启用
  return false;
}

function closeDrawers() {
  $$(".page").forEach((item) => item.classList.remove("active"));
  const editor = $("#page-editor");
  if (editor) editor.classList.add("active");
  const scrim = $("#scrim");
  if (scrim) scrim.hidden = true;
  $$(".nav-btn").forEach((btn) => btn.classList.toggle("active", btn.dataset.goto === "editor"));
  app.page = "editor";
  document.documentElement.classList.remove("drawer-open");
  FX.haptic(8);
}

window.pyminiHandleBack = function () {
  const mask = $("#dialog-mask");
  if (mask && !mask.hidden) { closeDialog(); return true; }
  if (app.page && app.page !== "files") { showPage("files"); return true; }
  return false;
};

function showPage(name) {
  const page = document.querySelector('.page[data-page="' + name + '"]');
  if (!page) return;
  if (drawersMode()) {
    if (name === "editor") {
      closeDrawers();
      return;
    }
    const alreadyOpen = page.classList.contains("active");
    $$(".page").forEach((item) => item.classList.remove("active"));
    const editor = $("#page-editor");
    if (editor) editor.classList.add("active");
    if (!alreadyOpen) {
      page.classList.add("active");
      document.documentElement.classList.add("drawer-open");
      const scrim = $("#scrim");
      if (scrim) scrim.hidden = false;
      app.page = name;
      if (name === "output") setTimeout(() => Editor.refresh(), 90);
    } else {
      closeDrawers();
    }
    $$(".nav-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.goto === name && !alreadyOpen);
    });
    return;
  }
  if (name === "more" && isWide()) {
    page.classList.toggle("active");
    app.page = page.classList.contains("active") ? "more" : "editor";
    return;
  }
  const order = ["files", "editor", "output", "more"];
  const previous = order.indexOf(app.page || "editor");
  const next = order.indexOf(name);
  $$(".page").forEach((item) => {
    item.classList.remove("slide-left", "slide-right");
    item.classList.toggle("active", item === page);
  });
  if (previous !== next && next >= 0) {
    page.classList.add(next > previous ? "slide-right" : "slide-left");
    setTimeout(() => page.classList.remove("slide-left", "slide-right"), 380);
  }
  $$(".nav-btn").forEach((btn) => btn.classList.toggle("active", btn.dataset.goto === name));
  app.page = name;
  FX.haptic(8);
  requestAnimationFrame(() => {
    updateNavPill();
    if (name === "editor" || isWide()) setTimeout(() => Editor.refresh(), 70);
  });
}

function updateSegIndicator() {
  const seg = $("#segmented");
  const active = seg && seg.querySelector(".out-tab.active");
  const indicator = seg && seg.querySelector(".seg-indicator");
  if (!active || !indicator) return;
  const segRect = seg.getBoundingClientRect();
  const rect = active.getBoundingClientRect();
  indicator.style.width = rect.width + "px";
  indicator.style.transform = "translateX(" + (rect.left - segRect.left - 5) + "px)";
}

/* ---------------------------------------------------------------- 对话框 */
function closeDialog() {
  $("#dialog-mask").hidden = true;
  $("#dialog-mask").classList.remove("sheet");
  $("#dialog-box").classList.remove("sheet-box");
  $("#dialog-ok").onclick = null;
  $("#dialog-cancel").onclick = null;
}

function showDialog({ title, bodyHtml, okLabel = "确定", showCancel = true, onOk }) {
  $("#dialog-title").textContent = title;
  $("#dialog-body").innerHTML = bodyHtml || "";
  $("#dialog-mask").hidden = false;
  $("#dialog-ok").textContent = okLabel;
  $("#dialog-ok").style.display = "";
  $("#dialog-cancel").style.display = showCancel ? "" : "none";
  $("#dialog-ok").onclick = () => {
    const value = onOk ? onOk($("#dialog-body")) : undefined;
    if (value !== false) closeDialog();
  };
  $("#dialog-cancel").onclick = closeDialog;
}

function promptDialog(title, defaultValue, onOk) {
  showDialog({
    title,
    bodyHtml: `<input id="dialog-input" value="${escapeHtmlAttr(defaultValue)}" autocomplete="off">`,
    okLabel: "确定",
    onOk: () => {
      const input = $("#dialog-input");
      if (!input) return;
      const value = input.value.trim();
      if (!value) return false;
      onOk(value);
    },
  });
  const input = $("#dialog-input");
  if (input) {
    input.focus();
    input.select();
  }
}

function confirmDialog(title, message, onOk) {
  showDialog({
    title,
    bodyHtml: `<div>${escapeHtml(message)}</div>`,
    okLabel: "删除",
    onOk,
  });
}

function menuDialog(title, options) {
  const rows = options.map((item, index) =>
    `<button class="sheet-row${item.danger ? " danger" : ""}" data-index="${index}">${escapeHtml(item.label)}</button>`
  ).join("");
  showDialog({ title, bodyHtml: rows, okLabel: "取消", showCancel: false, onOk: () => null });
  $("#dialog-mask").classList.add("sheet");
  $("#dialog-box").classList.add("sheet-box");
  $$("#dialog-body .sheet-row").forEach((button) => {
    button.onclick = () => {
      const item = options[Number(button.dataset.index)];
      closeDialog();
      if (item && item.action) item.action();
    };
  });
}

function escapeHtml(text) {
  return String(text)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function escapeHtmlAttr(text) {
  return escapeHtml(text).replace(/'/g, "&#39;");
}

/* ---------------------------------------------------------------- 文件树 */
function currentFolder() {
  const active = Workspace.state.active;
  if (!active) return "";
  const parts = active.split("/");
  parts.pop();
  return parts.join("/");
}

function uniquePath(path) {
  if (!(path in Workspace.state.files) && !Workspace.state.folders[path]) return path;
  const dot = path.lastIndexOf(".");
  const base = dot > 0 ? path.slice(0, dot) : path;
  const ext = dot > 0 ? path.slice(dot) : "";
  let index = 2;
  let candidate = `${base} (${index})${ext}`;
  while (candidate in Workspace.state.files || Workspace.state.folders[candidate]) {
    index += 1;
    candidate = `${base} (${index})${ext}`;
  }
  return candidate;
}

function refreshProjectUI() {
  loadActiveFile();
  renderTabs();
  renderTree();
}

function openProjectList() {
  const projects = Workspace.listProjects();
  const rows = projects.map((item) =>
    `<div class="project-row">
      <button class="sheet-row" data-project="${escapeHtml(item.name)}">
        ${escapeHtml(item.name)}${item.current ? "（当前）" : ""} · ${item.files} 个文件
      </button>
      <button class="mini-btn" data-rename="${escapeHtml(item.name)}" aria-label="重命名">✎</button>
      <button class="mini-btn" data-delete="${escapeHtml(item.name)}" aria-label="删除">🗑</button>
    </div>`).join("");
  showDialog({
    title: "项目",
    bodyHtml: `<div class="cmd-list">${rows || '<div class="sheet-row">还没有项目</div>'}</div>`,
    okLabel: "关闭",
    showCancel: false,
    onOk: () => null,
  });
  $("#dialog-mask").classList.add("sheet");
  $("#dialog-box").classList.add("sheet-box");
  $$("#dialog-body .sheet-row[data-project]").forEach((row) => {
    row.onclick = () => {
      const name = row.dataset.project;
      closeDialog();
      if (Workspace.openProject(name)) {
        refreshProjectUI();
        toast("已打开项目：" + name);
      }
    };
  });
  $$("#dialog-body [data-rename]").forEach((button) => {
    button.onclick = (event) => {
      event.stopPropagation();
      const oldName = button.dataset.rename;
      closeDialog();
      promptDialog("重命名项目", oldName, (name) => {
        if (Workspace.renameProject(oldName, name)) {
          refreshProjectUI();
          toast("已重命名");
        } else {
          toast("重命名失败（可能重名）");
        }
      });
    };
  });
  $$("#dialog-body [data-delete]").forEach((button) => {
    button.onclick = (event) => {
      event.stopPropagation();
      const name = button.dataset.delete;
      closeDialog();
      confirmDialog("删除项目", `删除「${name}」及其文件？`, () => {
        if (Workspace.deleteProject(name)) {
          refreshProjectUI();
          toast("已删除");
        } else {
          toast("不能删除当前项目，请先切换");
        }
      });
    };
  });
  const body = $("#dialog-body");
  const create = document.createElement("button");
  create.className = "sheet-row";
  create.textContent = "＋ 新建 Python 项目";
  create.onclick = () => {
    closeDialog();
    promptDialog("新建 Python 项目", "project", (name) => {
      if (!name) return;
      if (Workspace.createProject(name, "python")) { refreshProjectUI(); toast("已创建：" + name); }
      else { toast("项目已存在"); }
    });
  };
  const createJava = document.createElement("button");
  createJava.className = "sheet-row";
  createJava.textContent = "＋ 新建 Java 项目（可打包 APK）";
  createJava.onclick = () => {
    closeDialog();
    promptDialog("新建 Java 项目", "project", (name) => {
      if (!name) return;
      if (Workspace.createProject(name, "java")) { refreshProjectUI(); toast("已创建：" + name); }
      else { toast("项目已存在"); }
    });
  };
  const exit = document.createElement("button");
  exit.className = "sheet-row";
  exit.textContent = "退出当前项目（回到默认项目）";
  exit.onclick = () => {
    closeDialog();
    const names = Workspace.listProjects().map((item) => item.name);
    const target = names.find((name) => name === "默认项目") || names.find((name) => name !== Workspace.state.project);
    if (target && Workspace.openProject(target)) {
      refreshProjectUI();
      toast("已退出，当前项目：" + target);
    } else {
      toast("没有其他项目");
    }
  };
  body.appendChild(create);
  body.appendChild(createJava);
  body.appendChild(exit);
}

function fileKind(path) {
  const name = String(path || "").toLowerCase();
  if (name.endsWith(".py")) return { cls: "py", label: "PY" };
  if (name.endsWith(".html") || name.endsWith(".htm")) return { cls: "html", label: "HTML" };
  if (name.endsWith(".css")) return { cls: "css", label: "CSS" };
  if (name.endsWith(".js")) return { cls: "js", label: "JS" };
  if (name.endsWith(".json")) return { cls: "json", label: "JSON" };
  if (name.endsWith(".md")) return { cls: "md", label: "MD" };
  if (name.endsWith(".txt")) return { cls: "txt", label: "TXT" };
  if (/\.(png|jpg|jpeg|gif|webp|svg)$/.test(name)) return { cls: "image", label: "IMG" };
  if (name.endsWith(".zip")) return { cls: "zip", label: "ZIP" };
  return { cls: "other", label: "TXT" };
}

function renderTree() {
  const host = $("#file-tree");
  host.innerHTML = "";
  const walk = (nodes, depth) => {
    for (const node of nodes) {
      const row = document.createElement("div");
      row.className = "tree-row"
        + (node.dir ? " dir" : "")
        + (node.dir && Workspace.state.expanded[node.path] ? " open" : "")
        + (node.path === Workspace.state.active ? " active" : "");
      row.style.paddingLeft = 8 + depth * 14 + "px";
      const icon = document.createElement("span");
      if (node.dir) {
        icon.className = "file-icon folder";
        icon.innerHTML = '<svg class="icon"><use href="#i-folder"/></svg>';
      } else {
        const kind = fileKind(node.path);
        icon.className = "file-icon " + kind.cls;
        icon.textContent = kind.label;
      }
      const meta = document.createElement("span");
      meta.className = "file-meta";
      const name = document.createElement("span");
      name.className = "name";
      name.textContent = node.name;
      const subtitle = document.createElement("small");
      if (node.dir) {
        const count = node.children ? node.children.length : 0;
        subtitle.textContent = "文件夹 · " + count + " 项";
      } else {
        const text = Workspace.state.files[node.path] || "";
        subtitle.textContent = formatSize(text.length) + " · " + fileKind(node.path).label;
      }
      meta.append(name, subtitle);
      const actions = document.createElement("span");
      actions.className = "row-actions";
      actions.textContent = "⋯";
      row.append(icon, meta, actions);
      let pressTimer = 0;
      let longPressed = false;
      row.addEventListener("pointerdown", () => {
        longPressed = false;
        pressTimer = setTimeout(() => {
          longPressed = true;
          FX.haptic(14);
          showRowMenu(node);
        }, 480);
      });
      const cancelPress = () => clearTimeout(pressTimer);
      row.addEventListener("pointerup", cancelPress);
      row.addEventListener("pointercancel", cancelPress);
      row.addEventListener("pointermove", cancelPress);
      row.onclick = (event) => {
        if (longPressed) {
          longPressed = false;
          return;
        }
        if (event.target === actions) return;
        if (node.dir) {
          Workspace.state.expanded[node.path] = !Workspace.state.expanded[node.path];
          Workspace.save();
          renderTree();
        } else {
          openFile(node.path);
        }
      };
      actions.onclick = (event) => {
        event.stopPropagation();
        showRowMenu(node);
      };
      host.appendChild(row);
      if (node.dir && Workspace.state.expanded[node.path]) {
        walk(node.children, depth + 1);
      }
    }
  };
  const pathChip = $("#current-path");
  if (pathChip) {
    const folder = currentFolder();
    pathChip.textContent = (Workspace.state.project || "默认项目") + (folder ? " / " + folder : "");
  }
  walk(Workspace.tree(""), 0);
  if (!host.children.length) {
    host.innerHTML = '<div class="tree-row"><span class="name">（空，点 ＋ 新建）</span></div>';
  }
}

function showRowMenu(node) {
  const folder = currentFolder();
  const options = [];
  if (node.dir) {
    options.push({ label: "在此文件夹新建文件", action: () => createFileIn(node.path) });
    options.push({ label: "重命名文件夹", action: () => renameFolder(node.path) });
    options.push({ label: "删除文件夹", danger: true, action: () => deleteFolder(node.path) });
  } else {
    options.push({ label: "打开", action: () => openFile(node.path) });
    options.push({ label: "重命名", action: () => renameFile(node.path) });
    options.push({ label: "复制一份", action: () => duplicateFile(node.path) });
    options.push({ label: "删除", danger: true, action: () => deleteFile(node.path) });
  }
  menuDialog(node.name, options);
}

function createFileIn(folder) {
  promptDialog("新建文件", "untitled.py", (name) => {
    const path = uniquePath(folder ? `${folder}/${name}` : name);
    Workspace.createFile(path);
    renderTree();
    renderTabs();
    openFile(path);
  });
}

function renameFile(path) {
  promptDialog("重命名", path.split("/").pop(), (name) => {
    const folder = path.split("/").slice(0, -1).join("/");
    const target = uniquePath(folder ? `${folder}/${name}` : name);
    if (Workspace.rename(path, target)) {
      renderTree();
      renderTabs();
      if (Workspace.state.active === target) loadActiveFile();
    }
  });
}

function renameFolder(path) {
  promptDialog("重命名文件夹", path.split("/").pop(), (name) => {
    const parent = path.split("/").slice(0, -1).join("/");
    const target = parent ? `${parent}/${name}` : name;
    if (target === path) return;
    const affected = Object.keys(Workspace.state.files).filter(
      (item) => item === path || item.startsWith(path + "/"));
    if (affected.length) {
      for (const oldPath of affected) {
        const next = target + oldPath.slice(path.length);
        Workspace.state.files[next] = Workspace.state.files[oldPath];
        delete Workspace.state.files[oldPath];
        Workspace.state.tabs = Workspace.state.tabs.map((tab) => (tab === oldPath ? next : tab));
        if (Workspace.state.active === oldPath) Workspace.state.active = next;
      }
      Workspace.state.folders[target] = true;
      Workspace.ensureFolders();
      Workspace.save();
      renderTree();
      renderTabs();
      loadActiveFile();
    }
  });
}

function duplicateFile(path) {
  const copy = path.replace(/(\.[^.\/]+)$/, " (副本)$1");
  const target = uniquePath(copy);
  Workspace.createFile(target, Workspace.state.files[path]);
  renderTree();
  openFile(target);
}

function deleteFile(path) {
  confirmDialog("删除文件", `确定删除 ${path}？`, () => {
    Workspace.removeFile(path);
    renderTree();
    renderTabs();
    loadActiveFile();
    toast("已删除 " + path);
  });
}

function deleteFolder(path) {
  confirmDialog("删除文件夹", `确定删除 ${path} 及里面的文件？`, () => {
    Workspace.removeFolder(path);
    renderTree();
    renderTabs();
    loadActiveFile();
    toast("已删除 " + path);
  });
}

/* ---------------------------------------------------------------- 标签 */
function renderTabs() {
  const bar = $("#tab-bar");
  bar.innerHTML = "";
  for (const path of Workspace.state.tabs) {
    const tab = document.createElement("div");
    tab.className = "tab" + (path === Workspace.state.active ? " active" : "");
    const name = document.createElement("span");
    name.textContent = path.split("/").pop();
    const close = document.createElement("span");
    close.className = "close";
    close.textContent = "×";
    close.onclick = (event) => {
      event.stopPropagation();
      Workspace.close(path);
      renderTabs();
      renderTree();
      loadActiveFile();
    };
    tab.append(name, close);
    tab.onclick = () => openFile(path);
    bar.appendChild(tab);
  }
}

function openFile(path) {
  const content = Workspace.open(path);
  if (content === null) return;
  loadActiveFile();
  renderTabs();
  renderTree();
  if (!isWide()) showPage("editor");
  Editor.focus();
}

function loadActiveFile() {
  const active = Workspace.state.active;
  $("#status-file").textContent = active || "—";
  const title = $("#top-title");
  if (title) title.textContent = active ? active.split("/").pop() : "pymini";
  if (!active) {
    Editor.setText("");
    return;
  }
  Editor.setLanguage(active);
  Editor.setText(Workspace.state.files[active] || "");
  setTimeout(() => { Editor.refresh(); scheduleLint(); }, 30);
}

/* ---------------------------------------------------------------- 诊断/大纲 */
function scheduleLint() {
  clearTimeout(app.lintTimer);
  app.lintTimer = setTimeout(() => refreshProblems(), 450);
}

function refreshProblems() {
  if (!app.api) return;
  if (Workspace.state.active && !Workspace.state.active.endsWith(".py")) {
    app.problems = [];
    renderProblems();
    return;
  }
  const text = Editor.getText();
  let problems = [];
  try {
    problems = app.api.lint(text).toJs({ dict_converter: Object.fromEntries });
  } catch (err) {
    problems = [];
  }
  app.problems = problems;
  renderProblems();
  updateLintStatus();
  Editor.lint();
  renderOutline();
}

function renderProblems() {
  const list = $("#problems-list");
  const badge = $("#problem-count");
  const errorBar = $("#error-bar");
  list.innerHTML = "";
  if (!app.problems.length) {
    list.innerHTML = '<div class="problem-row"><span class="where">—</span><span class="msg">没有发现问题</span></div>';
    badge.hidden = true;
    errorBar.hidden = true;
    return;
  }
  badge.hidden = false;
  badge.textContent = String(app.problems.length);
  badge.classList.remove("pop");
  void badge.offsetWidth;
  badge.classList.add("pop");
  const first = app.problems[0];
  errorBar.hidden = false;
  errorBar.textContent = `第 ${first.line} 行：${first.message}（点此跳转）`;
  errorBar.onclick = () => Editor.jump(first.line, first.col);
  for (const problem of app.problems) {
    const row = document.createElement("div");
    row.className = "problem-row " + (problem.severity === 1 ? "error" : "warning");
    row.innerHTML = `<span class="where">${problem.line}:${problem.col}</span>
      <span class="msg">${escapeHtml(problem.message)}</span>`;
    row.onclick = () => Editor.jump(problem.line, problem.col);
    list.appendChild(row);
  }
}

function updateLintStatus() {
  const node = $("#status-lint");
  if (!app.problems.length) {
    node.textContent = "✓ 无问题";
    node.className = "ok";
  } else {
    const errors = app.problems.filter((item) => item.severity === 1).length;
    node.textContent = `✕ ${app.problems.length} 个问题（${errors} 错误）`;
    node.className = "bad";
  }
}

function renderOutline() {
  if (!app.api) return;
  let symbols = [];
  try {
    symbols = app.api.symbols(Editor.getText()).toJs({ dict_converter: Object.fromEntries });
  } catch (err) {
    symbols = [];
  }
  const list = $("#outline-list");
  list.innerHTML = "";
  if (!symbols.length) {
    list.innerHTML = '<div class="problem-row"><span class="where">—</span><span class="msg">当前文件没有顶层函数或类</span></div>';
    return;
  }
  for (const item of symbols) {
    const row = document.createElement("div");
    row.className = "problem-row";
    row.innerHTML = `<span class="where">${item.line}</span>
      <span class="msg">${item.kind === "class" ? "▣" : "ƒ"} ${escapeHtml(item.name)}
      <small style="color:var(--muted)">${escapeHtml(item.detail || "")}</small></span>`;
    row.onclick = () => Editor.jump(item.line, 1);
    list.appendChild(row);
  }
}

/* ---------------------------------------------------------------- 输出面板 */
function scrollConsoleToEnd() {
  const out = $("#console-out");
  if (out) out.scrollTop = out.scrollHeight;
  const err = $("#console-err");
  if (err) err.scrollTop = err.scrollHeight;
}

function switchOutTab(name) {
  if (name === "repl") {
    setTimeout(() => $("#repl-input") && $("#repl-input").focus(), 60);
  }
  $$(".out-tab").forEach((tab) => {
    if (tab.dataset.tab) tab.classList.toggle("active", tab.dataset.tab === name);
  });
  $$(".out-panel").forEach((panel) => panel.classList.remove("active"));
  const target = document.getElementById("panel-" + name);
  if (target) target.classList.add("active");
  requestAnimationFrame(updateSegIndicator);
}

function clearConsole() {
  $("#console-out").textContent = "";
  $("#console-err").textContent = "";
}

/* ---------------------------------------------------------------- 工作区 <-> Python FS */
function fsMkdir(path) {
  try { app.pyodide.FS.mkdirTree(path); } catch (err) { /* 已存在 */ }
}

function fsRemoveTree(path) {
  const FS = app.pyodide.FS;
  let entries = [];
  try { entries = FS.readdir(path); } catch (err) { return; }
  for (const entry of entries) {
    if (entry === "." || entry === "..") continue;
    const full = path + "/" + entry;
    let stat;
    try { stat = FS.stat(full); } catch (err) { continue; }
    if (FS.isDir(stat.mode)) {
      fsRemoveTree(full);
      try { FS.rmdir(full); } catch (err) { /* 忽略 */ }
    } else {
      try { FS.unlink(full); } catch (err) { /* 忽略 */ }
    }
  }
}

function syncWorkspaceToFS() {
  fsMkdir("/workspace");
  fsRemoveTree("/workspace");
  fsMkdir("/workspace");
  for (const [path, content] of Object.entries(Workspace.state.files)) {
    const full = "/workspace/" + path;
    const folder = full.slice(0, full.lastIndexOf("/"));
    fsMkdir(folder);
    app.pyodide.FS.writeFile(full, content, { encoding: "utf8" });
  }
}

function writePyminiFiles(entries) {
  // 兼容旧 bundle：键必须带 pymini/ 前缀，否则 import pymini 会失败
  const normalized = {};
  Object.keys(entries).forEach((key) => {
    const path = key.startsWith("pymini/") ? key : "pymini/" + key;
    normalized[path] = entries[key];
  });
  entries = normalized;
  fsMkdir("/pymini_src");
  const names = Object.keys(entries);
  names.forEach((relative, index) => {
    const text = entries[relative];
    const full = "/pymini_src/" + relative;
    fsMkdir(full.slice(0, full.lastIndexOf("/")));
    app.pyodide.FS.writeFile(full, text, { encoding: "utf8" });
    app.pyminiFiles[relative] = text;
    if (index % 8 === 0 || index === names.length - 1) {
      setBoot(`安装 pymini（${index + 1}/${names.length}）`, 55 + (index / names.length) * 30);
    }
  });
}

function installPymini() {
  // 优先单文件 bundle：一次请求装完，手机上明显更快
  return fetch("pymini_bundle.json", { cache: "no-store" })
    .then((response) => {
      if (!response.ok) throw new Error("no bundle");
      return response.json();
    })
    .then((entries) => writePyminiFiles(entries))
    .catch(() =>
      fetch("pymini_files.json", { cache: "no-store" })
        .then((response) => response.json())
        .then(async (files) => {
          const entries = {};
          for (const relative of files) {
            entries[relative] = await fetchText(relative);
          }
          writePyminiFiles(entries);
        })
    );
}

async function fetchText(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) throw new Error(`读取失败 ${url}（HTTP ${response.status}）`);
  return await response.text();
}

/* ---------------------------------------------------------------- 运行 */
function tick() {
  return new Promise((resolve) => setTimeout(resolve, 0));
}

function pyCall(name, ...args) {
  const fn = app.api && app.api[name];
  if (typeof fn !== "function") {
    throw new Error("运行时未就绪（缺少 " + name + "），请点启动页的重试");
  }
  const proxy = fn(...args);
  const plain = proxy && proxy.toJs ? proxy.toJs({ dict_converter: Object.fromEntries }) : proxy;
  if (proxy && proxy.destroy) proxy.destroy();
  return plain;
}

function updateRunButtons() {
  $("#btn-run").disabled = app.running || !app.ready;
  $("#btn-stop").disabled = !app.running;
}

async function runCurrent() {
  if (!app.ready) { toast("运行时还没加载完"); return; }
  if (app.running) return;
  if (app.settings.workerMode && typeof Worker !== "undefined") {
    const handled = await runInWorker();
    if (handled) return;
  }
  return runMainThread();
}

async function runMainThread() {
  if (!app.ready) { toast("运行时还没加载完"); return; }
  if (app.running) return;

  const path = Workspace.state.active || "main.py";
  const source = Editor.getText();
  syncWorkspaceToFS();

  let prepared;
  try {
    prepared = pyCall("prepare", source, path);
  } catch (err) {
    toast("准备执行失败：" + err);
    return;
  }
  if (prepared && prepared.error) {
    switchOutTab("problems");
    toast(`第 ${prepared.error.line} 行有语法错误`);
    return;
  }

  app.running = true;
  app.stopRequested = false;
  updateRunButtons();
  $("#btn-run").classList.add("running");
  $("#run-progress").classList.add("active");
  FX.haptic(12);
  switchOutTab("console");
  if (!isWide()) showPage("output");
  clearConsole();
  setStatusRight("运行中…");
  const started = performance.now();
  let chunk = null;

  try {
    for (let index = 0; index < prepared.count; index += 1) {
      if (app.stopRequested) break;
      chunk = pyCall("step");
      $("#console-out").textContent = chunk.out;
      $("#console-err").textContent = chunk.err;
      if (chunk.done || chunk.code !== 0) break;
      await tick();
    }
    const final = chunk && chunk.done ? chunk : pyCall("finish");
    $("#console-out").textContent = final.out;
    $("#console-err").textContent = final.err;
    if (!final.out && !final.err) {
      $("#console-out").textContent = "（没有输出）";
    }
    const ms = Math.round(performance.now() - started);
    if (app.stopRequested) {
      setStatusRight(`已停止 · ${ms} ms`);
      toast("已停止");
    } else if (final.code === 0) {
      setStatusRight(`完成 · ${ms} ms`);
    } else {
      setStatusRight(`退出码 ${final.code} · ${ms} ms`);
      switchOutTab("problems");
      FX.haptic(24);
    }
  } catch (err) {
    diag("运行异常：" + (err && err.stack ? err.stack : err));
    $("#console-err").textContent = String(err && err.stack ? err.stack : err);
    setStatusRight("运行异常");
  } finally {
    app.running = false;
    app.stopRequested = false;
    updateRunButtons();
    $("#btn-run").classList.remove("running");
    $("#run-progress").classList.remove("active");
    refreshProblems();
  }
}

function ensureWorker() {
  if (app.worker && app.workerReady) return Promise.resolve();
  if (ensureWorker.promise) return ensureWorker.promise;
  ensureWorker.promise = new Promise((resolve, reject) => {
    let settled = false;
    let worker;
    try {
      worker = new Worker("worker.js");
    } catch (err) {
      reject(err);
      return;
    }
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      try { worker.terminate(); } catch (err) { /* 忽略 */ }
      reject(new Error("Worker 启动超时"));
    }, 25000);
    worker.onerror = (event) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      try { worker.terminate(); } catch (err) { /* 忽略 */ }
      reject(new Error(event.message || "Worker 加载失败"));
    };
    worker.onmessage = (event) => {
      const message = event.data || {};
      if (message.type === "booted" && !settled) {
        settled = true;
        clearTimeout(timer);
        app.worker = worker;
        app.workerReady = true;
        resolve();
      } else if (message.type === "error" && !settled) {
        settled = true;
        clearTimeout(timer);
        try { worker.terminate(); } catch (err) { /* 忽略 */ }
        reject(new Error(message.message || "Worker 启动失败"));
      }
    };
    worker.postMessage({ type: "boot", runner: app.runnerText, files: app.pyminiFiles });
  }).finally(() => {
    ensureWorker.promise = null;
  });
  return ensureWorker.promise;
}

async function runInWorker() {
  const path = Workspace.state.active || "main.py";
  const source = Editor.getText();
  try {
    if (!Object.keys(app.pyminiFiles).length) throw new Error("pymini 文件未就绪");
    await ensureWorker();
  } catch (err) {
    diag("Worker 启动失败，回退主线程：" + err);
    toast("Worker 启动失败，已回退主线程运行");
    app.settings.workerMode = false;
    saveSettings();
    return false;
  }

  app.running = true;
  app.workerRunning = true;
  app.stopped = false;
  updateRunButtons();
  $("#btn-run").classList.add("running");
  $("#run-progress").classList.add("active");
  switchOutTab("console");
  if (!isWide()) showPage("output");
  clearConsole();
  setStatusRight("Worker 运行中…");
  const started = performance.now();

  return await new Promise((resolve) => {
    const worker = app.worker;
    const finish = (code, out, err) => {
      worker.removeEventListener("message", onMessage);
      const stopped = app.stopped;
      app.stopped = false;
      app.workerFinish = null;
      if (out) $("#console-out").textContent = out;
      if (err) $("#console-err").textContent = err;
      if (!$("#console-out").textContent && !$("#console-err").textContent) {
        $("#console-out").textContent = "（没有输出）";
      }
      const ms = Math.round(performance.now() - started);
      setStatusRight((stopped ? "已停止" : code === 0 ? "完成" : "退出码 " + code)
        + " · " + ms + " ms · Worker");
      app.running = false;
      app.workerRunning = false;
      updateRunButtons();
      $("#btn-run").classList.remove("running");
      $("#run-progress").classList.remove("active");
      refreshProblems();
      const consoleOut = $("#console-out");
      if (consoleOut) {
        consoleOut.classList.remove("flash");
        void consoleOut.offsetWidth;
        consoleOut.classList.add("flash");
      }
      resolve(true);
    };
    const onMessage = (event) => {
      const message = event.data || {};
      if (message.type === "output") {
        $("#console-out").textContent = message.out;
        $("#console-err").textContent = message.err;
      } else if (message.type === "done") {
        finish(message.code, message.out, message.err);
      } else if (message.type === "error") {
        finish(1, "", message.message);
      }
    };
    app.workerFinish = finish;
    worker.addEventListener("message", onMessage);
    worker.postMessage({ type: "run", source, filename: path, files: Workspace.state.files });
  });
}

function stopRun() {
  if (app.workerRunning && app.worker) {
    app.stopped = true;
    try { app.worker.terminate(); } catch (err) { /* 忽略 */ }
    app.worker = null;
    app.workerReady = false;
    if (app.workerFinish) {
      const finish = app.workerFinish;
      app.workerFinish = null;
      finish(130, "", "KeyboardInterrupt: 已停止（Worker 终止）");
    }
    return;
  }
  if (!app.running) return;
  app.stopRequested = true;
  setStatusRight("正在停止…");
}

/* ---------------------------------------------------------------- 导入导出 */
const pendingFiles = new Map();
const pendingBinaries = new Map();

function bridgeId() {
  return `${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
}

window.pyminiFileResult = function (id, name, content) {
  const item = pendingFiles.get(id);
  if (!item) return;
  pendingFiles.delete(id);
  if (content === null || content === undefined) item.reject(new Error("取消"));
  else item.resolve({ name: name || "imported.py", content });
};

window.pyminiBinaryResult = function (id, name, base64) {
  const item = pendingBinaries.get(id);
  if (!item) return;
  pendingBinaries.delete(id);
  if (!base64) item.reject(new Error("取消"));
  else item.resolve({ name: name || "project.zip", base64 });
};

window.pyminiSaveResult = function (id, ok) {
  const item = pendingFiles.get(id);
  if (!item) return;
  pendingFiles.delete(id);
  if (ok) item.resolve(true);
  else item.reject(new Error("取消"));
};

function androidOpenFile() {
  return new Promise((resolve, reject) => {
    const id = bridgeId();
    pendingFiles.set(id, { resolve, reject });
    if (window.Android && window.Android.openTextFile) {
      Android.openTextFile(id);
    } else {
      const input = document.createElement("input");
      input.type = "file";
      input.accept = ".py,.txt,.json,.md,text/*";
      input.onchange = () => {
        const file = input.files && input.files[0];
        if (!file) { pendingFiles.delete(id); reject(new Error("取消")); return; }
        const reader = new FileReader();
        reader.onload = () => {
          pendingFiles.delete(id);
          resolve({ name: file.name, content: String(reader.result) });
        };
        reader.readAsText(file);
      };
      input.click();
    }
  });
}

function androidSaveFile(name, content) {
  return new Promise((resolve, reject) => {
    const id = bridgeId();
    pendingFiles.set(id, { resolve, reject });
    if (window.Android && window.Android.saveTextFile) {
      Android.saveTextFile(id, name, content);
    } else {
      const blob = new Blob([content], { type: "text/x-python;charset=utf-8" });
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = name;
      link.click();
      pendingFiles.delete(id);
      resolve(true);
    }
  });
}

function androidOpenBinary() {
  return new Promise((resolve, reject) => {
    const id = bridgeId();
    pendingBinaries.set(id, { resolve, reject });
    if (window.Android && window.Android.openBinaryFile) {
      Android.openBinaryFile(id);
    } else {
      pendingBinaries.delete(id);
      reject(new Error("当前环境不支持二进制导入"));
    }
  });
}

function androidSaveBinary(name, base64) {
  return new Promise((resolve, reject) => {
    const id = bridgeId();
    pendingFiles.set(id, { resolve, reject });
    if (window.Android && window.Android.saveBinaryFile) {
      Android.saveBinaryFile(id, name, base64);
    } else {
      const binary = atob(base64);
      const bytes = new Uint8Array(binary.length);
      for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([bytes], { type: "application/zip" }));
      link.download = name;
      link.click();
      pendingFiles.delete(id);
      resolve(true);
    }
  });
}

async function importFile() {
  try {
    const picked = await androidOpenFile();
    const folder = currentFolder();
    const target = uniquePath(folder ? `${folder}/${picked.name}` : picked.name);
    Workspace.createFile(target, picked.content);
    renderTree();
    renderTabs();
    openFile(target);
    toast("已导入 " + target);
  } catch (err) {
    if (String(err.message) !== "取消") toast("导入失败：" + err.message);
  }
}

async function exportActive() {
  const path = Workspace.state.active;
  if (!path) { toast("没有打开的文件"); return; }
  try {
    await androidSaveFile(path.split("/").pop(), Workspace.state.files[path] || "");
    toast("已导出");
  } catch (err) {
    if (String(err.message) !== "取消") toast("导出失败：" + err.message);
  }
}

/* ---------------------------------------------------------------- REPL */
const replState = { history: [], cursor: -1, booted: false };

function appendRepl(text) {
  const out = $("#repl-out");
  out.textContent += text;
  out.scrollTop = out.scrollHeight;
}

function initRepl() {
  if (replState.booted) return;
  replState.booted = true;
  pyCall("replReset");
  appendRepl("pymini REPL · 回车执行 · ↑↓ 历史 · /reset 重置 · /clear 清屏\n\n");
  $("#repl-form").addEventListener("submit", submitRepl);
  const input = $("#repl-input");
  input.addEventListener("keydown", (event) => {
    if (event.key === "ArrowUp") {
      event.preventDefault();
      if (!replState.history.length) return;
      replState.cursor = Math.max(0, (replState.cursor < 0 ? replState.history.length : replState.cursor) - 1);
      input.value = replState.history[replState.cursor] || "";
      setTimeout(() => input.setSelectionRange(input.value.length, input.value.length), 0);
    } else if (event.key === "ArrowDown") {
      event.preventDefault();
      if (replState.cursor < 0) return;
      replState.cursor += 1;
      if (replState.cursor >= replState.history.length) {
        replState.cursor = -1;
        input.value = "";
      } else {
        input.value = replState.history[replState.cursor];
      }
    }
  });
}

function submitRepl(event) {
  event.preventDefault();
  const input = $("#repl-input");
  const text = input.value;
  if (!text.trim()) return;
  if (text.trim() === "/clear") { $("#repl-out").textContent = ""; input.value = ""; return; }
  if (text.trim() === "/reset") {
    pyCall("replReset");
    appendRepl("（已重置解释器）\n");
    input.value = "";
    toast("REPL 已重置");
    return;
  }
  input.value = "";
  replState.history.push(text);
  replState.cursor = -1;
  appendRepl(">>> " + text + "\n");
  let result;
  try {
    result = pyCall("replRun", text);
  } catch (err) {
    appendRepl(String(err) + "\n");
    return;
  }
  if (result.out) appendRepl(result.out);
  if (result.value !== null && result.value !== undefined) appendRepl(result.value + "\n");
  if (result.err) appendRepl(result.err);
  FX.haptic(result.code === 0 ? 6 : 18);
}

/* ---------------------------------------------------------------- 库管理 */
const LIB_CANDIDATES = [
  ["numpy", "数值数组（matplotlib/pandas 的基础）"],
  ["sympy", "符号计算"],
  ["pandas", "表格数据处理"],
  ["scipy", "科学计算"],
  ["networkx", "图与网络"],
  ["matplotlib", "绘图（体积较大）"],
];
const loadedLibs = new Set();

let libPackages = null;

function renderLibs() {
  const host = $("#libs-list");
  const search = $("#lib-search");
  if (!libPackages) {
    host.innerHTML = '<div class="problem-row"><span class="where">提示</span><span class="msg">正在加载包列表…</span></div>';
    fetch("pyodide/pyodide-lock.json", { cache: "no-store" })
      .then((response) => response.json())
      .then((lock) => {
        libPackages = Object.keys(lock.packages || {}).sort();
        renderLibs();
      })
      .catch(() => {
        libPackages = LIB_CANDIDATES.map(([name]) => name);
        renderLibs();
      });
    return;
  }
  const keyword = (search && search.value || "").trim().toLowerCase();
  const favorites = new Set(LIB_CANDIDATES.map(([name]) => name));
  const names = libPackages.filter((name) => !keyword || name.includes(keyword));
  host.innerHTML = "";
  const hint = document.createElement("div");
  hint.className = "problem-row";
  hint.innerHTML = `<span class="where">共</span><span class="msg">${names.length} 个可安装包（搜索筛选），点击「加载」后可直接 import。</span>`;
  host.appendChild(hint);
  names.slice(0, 120).forEach((name) => {
    const row = document.createElement("div");
    row.className = "lib-row" + (loadedLibs.has(name) ? " loaded" : "");
    row.innerHTML = `<span class="lib-name">${name}</span>
      <span class="lib-desc">${favorites.has(name) ? "常用" : ""}</span>`;
    const button = document.createElement("button");
    button.className = "tool-btn";
    button.textContent = loadedLibs.has(name) ? "已加载" : "加载";
    button.disabled = loadedLibs.has(name);
    button.onclick = () => loadLib(name, button);
    row.appendChild(button);
    host.appendChild(row);
  });
}

async function loadLib(name, button) {
  if (!app.pyodide) return;
  button.disabled = true;
  button.textContent = "加载中…";
  try {
    await app.pyodide.loadPackage(name, {
      messageCallback: (msg) => { if (msg && msg.length < 60) setStatusRight(msg); },
    });
    loadedLibs.add(name);
    button.textContent = "已加载";
    toast(name + " 已加载，可以 import 了");
    FX.haptic(10);
    renderLibs();
  } catch (err) {
    button.disabled = false;
    button.textContent = "重试";
    toast("加载失败：" + (err && err.message ? err.message : err));
  }
}

/* ---------------------------------------------------------------- 项目打包 */
async function exportProject() {
  if (!app.api) return;
  try {
    const files = {};
    for (const [path, content] of Object.entries(Workspace.state.files)) files[path] = content;
    const base64 = pyCall("zipExport", JSON.stringify(files));
    const stamp = new Date().toISOString().slice(0, 10);
    await androidSaveBinary("pymini-" + stamp + ".zip", base64);
    toast("项目已导出");
  } catch (err) {
    if (String(err && err.message) !== "取消") toast("导出失败：" + err.message);
  }
}

async function importProject() {
  try {
    const picked = await androidOpenBinary();
    let data;
    try {
      data = JSON.parse(pyCall("zipImport", picked.base64));
    } catch (err) {
      toast("不是有效的 zip 项目：" + err.message);
      return;
    }
    let count = 0;
    for (const [path, text] of Object.entries(data)) {
      const target = path in Workspace.state.files ? uniquePath(path) : path;
      Workspace.state.files[target] = text;
      count += 1;
    }
    Workspace.ensureFolders();
    Workspace.save();
    renderTree();
    renderTabs();
    toast(`已导入 ${count} 个文件`);
    FX.haptic(12);
  } catch (err) {
    if (String(err && err.message) !== "取消") toast("导入失败：" + err.message);
  }
}

function saveOutput() {
  const text = ($("#console-out").textContent + "\n" + $("#console-err").textContent).trim();
  if (!text) { toast("还没有输出"); return; }
  androidSaveFile("pymini-output.txt", text + "\n")
    .then(() => toast("输出已保存"))
    .catch((err) => { if (String(err.message) !== "取消") toast("保存失败：" + err.message); });
}

/* ---------------------------------------------------------------- 设备文件 */
const TEXT_EXTENSIONS = [".py", ".txt", ".md", ".json", ".cfg", ".ini", ".csv"];

function formatSize(size) {
  if (!size) return "";
  if (size < 1024) return size + " B";
  if (size < 1024 * 1024) return (size / 1024).toFixed(1) + " KB";
  return (size / 1024 / 1024).toFixed(1) + " MB";
}

function hasAndroidBridge() {
  return !!(window.Android && window.Android.listExternal);
}

function renderDeviceBody(path, items) {
  const rows = items.map((item, index) => {
    const meta = item.dir ? "文件夹" : formatSize(item.size);
    return `<div class="dev-row ${item.dir ? "dir" : ""}" data-index="${index}"
      role="button" tabindex="0" aria-label="${escapeHtmlAttr(item.name)}">
      <svg class="icon"><use href="#${item.dir ? "i-folder" : "i-file"}"/></svg>
      <span class="dev-name">${escapeHtml(item.name)}</span>
      <span class="dev-meta">${meta}</span></div>`;
  }).join("");
  return `<div class="dev-path">${escapeHtml(path)}</div>
    <div class="dev-list">${rows || '<div class="dev-empty">（空目录）</div>'}</div>
    <div class="dev-actions">
      <button class="tool-btn" id="dev-up">上一级</button>
      <button class="tool-btn" id="dev-root">根目录</button>
    </div>`;
}

function openDeviceBrowser(path) {
  if (!hasAndroidBridge()) {
    toast("当前环境不支持设备文件浏览");
    return;
  }
  if (!window.Android.hasStorageAccess()) {
    showDialog({
      title: "需要文件访问权限",
      bodyHtml: `<div>浏览设备文件需要「所有文件访问权限」。授权后回到 App 再试一次。</div>`,
      okLabel: "去授权",
      showCancel: true,
      onOk: () => {
        Android.requestStorageAccess();
        toast("授权后请再次打开");
      },
    });
    return;
  }
  let items = [];
  try {
    items = JSON.parse(Android.listExternal(path) || "[]");
  } catch (err) {
    items = [];
    diag("listExternal failed: " + err);
  }
  showDialog({
    title: "设备文件",
    bodyHtml: renderDeviceBody(path, items),
    okLabel: "关闭",
    showCancel: false,
    onOk: () => null,
  });
  const list = $("#dialog-body");
  list.querySelectorAll(".dev-row").forEach((row) => {
    row.onclick = () => {
      const item = items[Number(row.dataset.index)];
      if (!item) return;
      if (item.dir) {
        openDeviceBrowser(item.path);
      } else if (TEXT_EXTENSIONS.some((ext) => item.name.toLowerCase().endsWith(ext))) {
        confirmDialog("导入文件", `把 ${item.name} 复制到工作区？`, () => {
          const text = Android.readExternal(item.path);
          if (text === null || text === undefined) {
            toast("读取失败（文件太大或不可读）");
            return;
          }
          const folder = currentFolder();
          const target = uniquePath(folder ? folder + "/" + item.name : item.name);
          Workspace.createFile(target, text);
          renderTree();
          renderTabs();
          openFile(target);
          toast("已导入 " + target);
        });
      } else {
        toast("只支持导入文本文件");
      }
    };
  });
  const up = $("#dev-up");
  if (up) {
    up.onclick = () => {
      const parent = path.replace(/\/[^/]+$/, "");
      openDeviceBrowser(parent || "/storage/emulated/0");
    };
  }
  const root = $("#dev-root");
  if (root) root.onclick = () => openDeviceBrowser("/storage/emulated/0");
}

/* ---------------------------------------------------------------- 诊断日志 */
const diagLog = [];

function diag(message) {
  const line = `[${new Date().toISOString()}] ${message}`;
  diagLog.push(line);
  if (diagLog.length > 300) diagLog.shift();
}

function installDiagHooks() {
  const originalError = console.error.bind(console);
  const originalWarn = console.warn.bind(console);
  console.error = (...args) => { diag("console.error " + args.join(" ")); originalError(...args); };
  console.warn = (...args) => { diag("console.warn " + args.join(" ")); originalWarn(...args); };
  window.onerror = (message, source, line) => {
    diag(`onerror ${message} @${source}:${line}`);
    return false;
  };
  window.addEventListener("unhandledrejection", (event) => {
    diag("unhandledrejection " + (event.reason && event.reason.message ? event.reason.message : event.reason));
  });
  diag("启动：ua=" + navigator.userAgent);
}

async function exportDiagnostics() {
  let native = {};
  try {
    if (window.Android && Android.diagnostics) {
      native = JSON.parse(Android.diagnostics());
    }
  } catch (err) {
    native = { error: String(err) };
  }
  const payload = {
    generatedAt: new Date().toISOString(),
    app: "pymini-android",
    runtime: app.pyodide ? "CPython " + app.pyodide.version : null,
    userAgent: navigator.userAgent,
    settings: app.settings,
    native,
    jsLog: diagLog,
  };
  const text = JSON.stringify(payload, null, 2);
  try {
    await androidSaveFile("pymini-diagnostics.json", text);
    toast("诊断日志已导出");
  } catch (err) {
    copyText(text);
    toast("已复制诊断日志");
  }
}

/* ---------------------------------------------------------------- 应用内更新 */
function compareVersions(left, right) {
  const parse = (text) => {
    const match = /(\d+)\.(\d+)\.(\d+)/.exec(String(text || ""));
    return match ? match.slice(1).map(Number) : [0, 0, 0];
  };
  const a = parse(left);
  const b = parse(right);
  for (let index = 0; index < 3; index += 1) {
    if (a[index] !== b[index]) return a[index] - b[index];
  }
  return 0;
}

function applyUpdateInfo(info) {
  if (!info || !info.apk) {
    toast("最新版本信息里没有 APK");
    return;
  }
  const current = info.current || (window.Android && Android.appVersion ? Android.appVersion() : "0");
  const latest = info.tag || info.version || "";
  if (compareVersions(latest, current) <= 0) {
    toast("已是最新版本（" + current + "）");
    return;
  }
  const notes = String(info.notes || "").slice(0, 900);
  showDialog({
    title: "发现新版本 " + latest,
    bodyHtml: `<div style="margin-bottom:8px;color:var(--muted);font-size:12px">
      当前 ${escapeHtml(current)} → ${escapeHtml(latest)}</div>
      <pre style="white-space:pre-wrap;font-size:12px;max-height:30vh;overflow:auto;margin:0">${escapeHtml(notes)}</pre>`,
    okLabel: "下载并安装",
    onOk: () => {
      try {
        const urls = (info.mirrors && info.mirrors.length) ? info.mirrors : [info.apk];
        Android.installUpdate(JSON.stringify(urls));
        setStatusRight("开始下载更新…");
      } catch (err) {
        toast("下载失败：" + err);
      }
    },
  });
}

function checkUpdate() {
  toast("正在检查更新…");
  const fallback = () => {
    if (window.Android && Android.checkUpdate) {
      try { Android.checkUpdate("qqdnnb/pymini"); return; } catch (err) { /* 继续 */ }
    }
    toast("检查更新失败：网络不可用");
  };
  fetch("https://raw.githubusercontent.com/qqdnnb/pymini/main/dist/latest.json",
        { cache: "no-store" })
    .then((response) => {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json();
    })
    .then((info) => applyUpdateInfo(info))
    .catch(() => fallback());
}

window.pyminiUpdateInfo = function (jsonText) {
  try {
    applyUpdateInfo(JSON.parse(jsonText));
  } catch (err) {
    toast("检查更新失败：数据解析错误");
  }
};

window.pyminiUpdateError = function (message) {
  toast("检查更新失败：" + message);
};

window.pyminiUpdateProgress = function (text) {
  setStatusRight("下载更新 " + text);
};

window.pyminiUpdateInstallResult = function (code) {
  if (code === "0") {
    toast("更新已安装，重启 App 生效");
  } else {
    toast("安装未完成（结果码 " + code + "）");
  }
};

/* ---------------------------------------------------------------- 启动 */
function setBoot(text, progress) {
  $("#boot-text").textContent = text;
  if (progress !== undefined) $("#bar").style.width = Math.min(100, Math.max(6, progress)) + "%";
}

function hideBoot() {
  $("#boot").classList.add("hidden");
}

function showBootError(err) {
  $("#boot-error").textContent = String(err && err.stack ? err.stack : err);
  $("#boot-retry").style.display = "";
  setStatusRight("启动失败");
}

async function boot() {
  try {
    app.ready = false;
    setBoot("加载 Python 运行时（完全离线）…", 8);
    window.pymini_should_stop = () => app.stopRequested;
    app.pyodide = await loadPyodide({ indexURL: "pyodide/" });
    setBoot("安装 pymini…", 55);
    await installPymini();
    setBoot("初始化解释器…", 92);
    const runner = await fetchText("runner.py");
    app.runnerText = runner;
    await app.pyodide.runPythonAsync(runner);
    app.api = {
      prepare: app.pyodide.globals.get("pymini_prepare"),
      step: app.pyodide.globals.get("pymini_step"),
      finish: app.pyodide.globals.get("pymini_finish"),
      lint: app.pyodide.globals.get("pymini_lint"),
      complete: app.pyodide.globals.get("pymini_complete"),
      symbols: app.pyodide.globals.get("pymini_symbols"),
      signature: app.pyodide.globals.get("pymini_signature"),
      definition: app.pyodide.globals.get("pymini_definition"),
      format: app.pyodide.globals.get("pymini_format"),
      replReset: app.pyodide.globals.get("pymini_repl_reset"),
      replRun: app.pyodide.globals.get("pymini_repl_run"),
      zipExport: app.pyodide.globals.get("pymini_zip_export"),
      zipImport: app.pyodide.globals.get("pymini_zip_import"),
    };
    app.ready = true;
    $("#runtime-badge").textContent = "CPython " + app.pyodide.version;
    const versionChip = $("#app-version");
    if (versionChip) {
      versionChip.textContent = "v" + (window.Android && Android.appVersion
        ? Android.appVersion() : "?");
    }
    hideBoot();
    updateRunButtons();
    Editor.init(app.api, {
      run: runCurrent,
      save: () => toast("代码已自动保存"),
      change: (text) => {
        Workspace.setContent(Workspace.state.active, text);
        clearTimeout(app.saveTimer);
        app.saveTimer = setTimeout(() => Workspace.save(), 400);
        scheduleLint();
      },
      cursor: (cursor) => {
        $("#status-cursor").textContent = `Ln ${cursor.line + 1}, Col ${cursor.ch + 1}`;
      },
    });
    applySettings();
    loadActiveFile();
    renderTree();
    renderTabs();
    refreshProblems();
    initRepl();
    renderLibs();
    setStatusRight("就绪，点「运行」执行当前文件");
  } catch (err) {
    diag("启动失败：" + (err && err.stack ? err.stack : err));
    showBootError(err);
  }
}

function bindEvents() {
  if (app.eventsBound) return;
  app.eventsBound = true;
  $("#btn-run").onclick = runCurrent;
  $("#btn-stop").onclick = stopRun;
  const saveButton = $("#btn-save");
  if (saveButton) saveButton.onclick = () => {
    Workspace.save();
    toast("已保存到本机");
  };
  const newButton = $("#btn-new");
  if (newButton) newButton.onclick = () => createFileIn(currentFolder());
  $("#btn-newfile").onclick = () => {
    menuDialog("新建", [
      { label: "Python 文件", action: () => createFileIn(currentFolder()) },
      { label: "文件夹", action: () => promptDialog("新建文件夹", "newfolder", (name) => {
          Workspace.createFolder(uniquePath(currentFolder() ? `${currentFolder()}/${name}` : name));
          Workspace.save();
          renderTree();
        }) },
    ]);
  };
  $("#btn-projects").onclick = () => openProjectList();
  $("#btn-newfolder").onclick = () => {
    promptDialog("新建文件夹", "newfolder", (name) => {
      const folder = currentFolder();
      Workspace.createFolder(uniquePath(folder ? `${folder}/${name}` : name));
      Workspace.save();
      renderTree();
    });
  };
  $("#btn-refresh").onclick = () => {
    renderTree();
    renderTabs();
    toast("已刷新");
  };
  $("#btn-menu").onclick = () => showPage(drawersMode() ? "files" : "more");
  $("#btn-more").onclick = () => showPage("more");
  $("#btn-command").onclick = () => openCommandPalette();
  $("#btn-undo").onclick = () => { Editor.cm.undo(); FX.haptic(6); };
  $("#btn-redo").onclick = () => { Editor.cm.redo(); FX.haptic(6); };
  $("#btn-more-close").onclick = () => showPage("editor");
  $("#scrim").onclick = () => closeDrawers();

  const isTypingTarget = (target) => {
    if (!target || target.nodeType !== 1) return false;
    if (target.isContentEditable) return true;
    const tag = target.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
    return !!target.closest(".CodeMirror");
  };
  document.addEventListener("focusin", (event) => {
    if (isTypingTarget(event.target)) {
      document.documentElement.classList.add("keyboard-open");
      setTimeout(() => Editor.refresh(), 90);
    }
  });
  document.addEventListener("focusout", () => {
    setTimeout(() => {
      if (!isTypingTarget(document.activeElement)) {
        document.documentElement.classList.remove("keyboard-open");
        if (Editor.refresh) Editor.refresh();
      }
    }, 120);
  });
  $$(".nav-btn").forEach((btn) => {
    btn.onclick = () => showPage(btn.dataset.goto);
  });
  $("#opt-update").onclick = checkUpdate;
  $("#opt-pack").onclick = () => openPackApk();
  $("#opt-device").onclick = () => openDeviceBrowser("/storage/emulated/0");
  $("#opt-import-project").onclick = importProject;
  $("#opt-export-project").onclick = exportProject;
  $("#opt-diagnostics").onclick = exportDiagnostics;
  $("#opt-settings").onclick = openSettings;
  $("#opt-about").onclick = openAbout;
  $("#opt-save").onclick = () => exportActive();
  $("#opt-tools").onclick = () => {
    menuDialog("编辑工具", [
      { label: "多光标：Alt+点击添加", action: () => toast("按住 Alt 点击可加光标，Esc 清除") },
      { label: "清除多光标", action: () => Editor.clearMultiCursors() },
      { label: "搜索 / 替换", action: () => Editor.cm.execCommand("find") },
      { label: "格式化当前文件", action: formatActive },
      { label: "插入代码片段", action: openSnippets },
      { label: "导出输出", action: saveOutput },
    ]);
  };
  $("#btn-import").onclick = importFile;
  $("#btn-export").onclick = exportActive;
  $("#btn-clear").onclick = clearConsole;
  $("#btn-copy-out").onclick = () => {
    const out = $("#console-out").textContent + "\n" + $("#console-err").textContent;
    copyText(out.trim());
  };
  const completeButton = $("#btn-complete");
  if (completeButton) {
    completeButton.onclick = () => {
      Editor.cm.showHint({ hint: CodeMirror.hint.python, completeSingle: false });
      Editor.focus();
      FX.haptic(6);
    };
  }
  $$("#symbol-bar button[data-sym]").forEach((button) => {
    button.onclick = () => {
      Editor.cm.replaceSelection(button.dataset.sym);
      Editor.focus();
      FX.haptic(4);
    };
  });
  ["#console-out", "#console-err"].forEach((selector) => {
    const node = $(selector);
    if (node) new MutationObserver(scrollConsoleToEnd).observe(node, {
      childList: true, characterData: true, subtree: true,
    });
  });
  $("#boot-retry").onclick = () => {
    $("#boot-error").textContent = "";
    $("#boot-retry").style.display = "none";
    boot();
  };
  const libSearch = $("#lib-search");
  if (libSearch) libSearch.oninput = () => renderLibs();
  $$(".out-tab[data-tab]").forEach((tab) => {
    tab.onclick = () => switchOutTab(tab.dataset.tab);
  });
  let drag = null;
  document.addEventListener("pointerdown", (event) => {
    if (!drawersMode()) return;
    const x = event.clientX;
    const y = event.clientY;
    const leftEdge = x < 28;
    const rightEdge = x > window.innerWidth - 28;
    if (!leftEdge && !rightEdge) return;
    const page = leftEdge ? $("#page-files") : $("#page-output");
    if (!page || page.classList.contains("active")) return;
    drag = {
      edge: leftEdge ? "left" : "right",
      page,
      width: page.getBoundingClientRect().width || window.innerWidth * 0.84,
      startX: x,
      startY: y,
      decided: false,
    };
  }, { passive: true });

  document.addEventListener("pointermove", (event) => {
    if (!drag) return;
    const dx = event.clientX - drag.startX;
    const dy = event.clientY - drag.startY;
    if (!drag.decided) {
      if (Math.abs(dx) < 6 && Math.abs(dy) < 6) return;
      if (Math.abs(dy) > Math.abs(dx)) { drag = null; return; }
      drag.decided = true;
      drag.page.classList.add("dragging");
      const scrim = $("#scrim");
      if (scrim) scrim.hidden = false;
    }
    const offset = drag.edge === "left"
      ? Math.min(0, -drag.width + dx)
      : Math.max(0, drag.width + dx);
    drag.page.style.transform = "translateX(" + offset + "px)";
  }, { passive: true });

  document.addEventListener("pointerup", (event) => {
    if (!drag) return;
    const current = drag;
    drag = null;
    current.page.classList.remove("dragging");
    current.page.style.transform = "";
    const dx = event.clientX - current.startX;
    const scrim = $("#scrim");
    let open;
    if (current.decided) {
      open = current.edge === "left" ? dx > current.width * 0.3 : dx < -current.width * 0.3;
    } else {
      open = current.edge === "left" ? dx > 70 : dx < -70;
    }
    if (open) {
      showPage(current.edge === "left" ? "files" : "output");
    } else if (scrim) {
      scrim.hidden = true;
    }
  }, { passive: true });

  window.addEventListener("resize", () => {
    const wasWide = !document.documentElement.classList.contains("compact");
    updateCompact();
    const nowWide = !document.documentElement.classList.contains("compact");
    if (wasWide !== nowWide && !nowWide) showPage(app.page || "editor");
    if (nowWide) { const scrim = $("#scrim"); if (scrim) scrim.hidden = true; }
    updateNavPill();
    if (Editor.refresh) Editor.refresh();
  });
}

function formatActive() {
  const changed = Editor.format();
  if (changed) {
    Workspace.setContent(Workspace.state.active, Editor.getText());
    Workspace.save();
    toast("已格式化");
    setStatusRight("已格式化");
  } else {
    toast("格式化失败（可能语法不完整）");
  }
}

function jumpToError() {
  const err = $("#console-err");
  const match = err && /line (\d+)/.exec(err.textContent || "");
  if (!match) {
    toast("没有运行错误可跳转");
    return;
  }
  Editor.jump(parseInt(match[1], 10), 1);
}

function runJavaCompileTest() {
  if (!(window.Android && Android.compileJava)) {
    toast("当前环境不支持 Java 编译");
    return;
  }
  const source = "package demo;\n\nimport android.app.Activity;\n\npublic class App {\n    public static String hi(Activity activity) {\n        return \"hello from java\";\n    }\n}\n";
  toast("正在编译…");
  setTimeout(() => {
    let result = "";
    try {
      result = Android.compileJava("demo.App", source);
    } catch (err) {
      result = String(err);
    }
    showDialog({
      title: "Java 编译测试",
      bodyHtml: `<pre style="white-space:pre-wrap;font-size:11px;max-height:50vh;overflow:auto">${escapeHtml(result)}</pre>`,
      okLabel: "好",
      showCancel: false,
      onOk: () => null,
    });
  }, 50);
}

function runJavaPackTest() {
  if (!(window.Android && Android.buildJavaApk)) { toast("当前环境不支持打包"); return; }
  const source = "package user;\n\nimport android.app.Activity;\nimport android.widget.TextView;\n\npublic class App {\n    public static void main(Activity activity) {\n        TextView view = new TextView(activity);\n        view.setTextSize(24);\n        view.setText(\"你好，这是 Java 打包的 App\");\n        activity.setContentView(view);\n    }\n}\n";
  toast("正在编译并打包…");
  setTimeout(() => {
    let result = "";
    try { result = Android.buildJavaApk("pymini App", source); } catch (err) { result = String(err); }
    showDialog({ title: "打包测试", bodyHtml: `<pre style="white-space:pre-wrap;font-size:11px;max-height:55vh;overflow:auto">${escapeHtml(result)}</pre>`, okLabel: "好", showCancel: false, onOk: () => null });
  }, 60);
}

function openPackApk() {
  if (!(window.Android && Android.buildApk)) { toast("当前环境不支持打包"); return; }
  const javaFiles = {};
  for (const [path, text] of Object.entries(Workspace.state.files)) {
    if (path.endsWith(".java")) javaFiles[path] = text;
  }
  if (!Object.keys(javaFiles).length) { toast("项目里没有 .java 文件（例如 user/App.java）"); return; }
  app.packIcon = null;
  showDialog({
    title: "打包 APK",
    bodyHtml: `<label>应用名</label><input id="pack-name" value="${escapeHtml(Workspace.state.project || "pymini App")}">
      <label>版本名</label><input id="pack-version" value="1.0">
      <div style="display:flex;gap:8px;align-items:center;margin-top:10px">
        <button id="pack-icon" class="tool-btn">选择图标…</button>
        <span id="pack-icon-info" style="color:var(--muted);font-size:12px">未选择（用默认图标）</span>
      </div>
      <div style="color:var(--muted);font-size:11.5px;margin-top:10px">入口需提供 user.App.main(Activity)；包名固定 dev.pymini.userapp。</div>`,
    okLabel: "开始打包",
    showCancel: true,
    onOk: () => {
      const name = ($("#pack-name") && $("#pack-name").value) || "pymini App";
      const version = ($("#pack-version") && $("#pack-version").value) || "1.0";
      toast("正在编译并打包…");
      setTimeout(() => {
        let result = "";
        try {
          result = Android.buildApk(name, version, JSON.stringify(javaFiles), app.packIcon || "");
        } catch (err) { result = String(err); }
        const ok = result.includes("已保存：");
        showDialog({
          title: ok ? "打包完成" : "打包失败",
          bodyHtml: `<pre style="white-space:pre-wrap;font-size:11px;max-height:50vh;overflow:auto">${escapeHtml(result)}</pre>`,
          okLabel: ok ? "安装" : "好",
          showCancel: true,
          onOk: () => { if (ok) { try { toast(Android.installLastApk()); } catch (err) { toast("安装失败：" + err); } } },
        });
      }, 60);
    },
  });
  $("#pack-icon").onclick = () => {
    try { Android.openBinaryFile("icon"); } catch (err) { toast("无法打开文件选择器"); }
  };
}

window.pyminiBinaryResult = function (id, name, base64) {
  if (id !== "icon") return;
  if (!base64) { toast("未选择图标"); return; }
  app.packIcon = base64;
  const info = $("#pack-icon-info");
  if (info) info.textContent = "已选择：" + (name || "icon.png");
  toast("图标已选择，点「开始打包」生效");
};

function runSelfTest() {
  const lines = [];
  lines.push("app.ready = " + app.ready);
  lines.push("api: " + Object.keys(app.api || {}).join(", "));
  lines.push("file: " + (Workspace.state.active || "main.py"));
  try {
    const prepared = pyCall("prepare", Editor.getText(), Workspace.state.active || "main.py");
    lines.push("prepare: " + JSON.stringify(prepared));
  } catch (err) {
    lines.push("prepare 失败: " + (err && err.stack ? err.stack : err));
  }
  showDialog({
    title: "运行自检",
    bodyHtml: `<pre style="white-space:pre-wrap;font-size:11px;max-height:50vh;overflow:auto">${escapeHtml(lines.join("\n"))}</pre>`,
    okLabel: "好",
    showCancel: false,
    onOk: () => null,
  });
}

function openCommandPalette() {
  const actions = [
    ["运行当前文件", runCurrent],
    ["停止运行", stopRun],
    ["打开文件（系统）", importFile],
    ["保存到本机", exportActive],
    ["新建文件", () => createFileIn(currentFolder())],
    ["新建文件夹", () => promptDialog("新建文件夹", "newfolder", (name) => {
      Workspace.createFolder(uniquePath(currentFolder() ? `${currentFolder()}/${name}` : name));
      Workspace.save();
      renderTree();
    })],
    ["插入代码片段", openSnippets],
    ["格式化代码", formatActive],
    ["搜索 / 替换", () => Editor.cm.execCommand("find")],
    ["撤销", () => Editor.cm.undo()],
    ["重做", () => Editor.cm.redo()],
    ["跳到错误行", jumpToError],
    ["运行自检", runSelfTest],
    ["Java 编译测试", runJavaCompileTest],
    ["打包 APK", openPackApk],
    ["清空控制台", clearConsole],
    ["导出项目 zip", exportProject],
    ["导入项目 zip", importProject],
    ["设备文件", () => openDeviceBrowser("/storage/emulated/0")],
    ["设置", openSettings],
    ["关于", openAbout],
    ["检查更新", checkUpdate],
  ];
  showDialog({
    title: "命令面板",
    bodyHtml: '<input id="cmd-input" autocomplete="off" placeholder="输入命令，回车执行"><div id="cmd-list" class="cmd-list"></div>',
    okLabel: "关闭",
    showCancel: false,
    onOk: () => null,
  });
  const input = $("#cmd-input");
  const list = $("#cmd-list");
  const render = (query) => {
    list.innerHTML = "";
    const keyword = String(query || "").toLowerCase();
    actions
      .filter(([label]) => label.toLowerCase().includes(keyword))
      .forEach(([label, action]) => {
        const row = document.createElement("button");
        row.className = "sheet-row";
        row.textContent = label;
        row.onclick = () => { closeDialog(); action(); };
        list.appendChild(row);
      });
    if (!list.children.length) {
      list.innerHTML = '<div class="sheet-row" style="color:var(--muted)">没有匹配的命令</div>';
    }
  };
  render("");
  input.oninput = () => render(input.value);
  input.onkeydown = (event) => {
    if (event.key === "Enter") {
      const first = list.querySelector("button");
      if (first) first.click();
    }
  };
  setTimeout(() => input.focus(), 80);
}

function openSnippets() {
  const items = (typeof SNIPPETS !== "undefined" ? SNIPPETS : []).map((item) => ({
    name: item.label,
    text: item.text,
  }));
  menuDialog("插入代码片段", items.map((item) => ({
    label: item.name,
    action: () => {
      const cursor = Editor.cm.getCursor();
      Editor.cm.replaceRange(item.text, cursor);
      Editor.cm.focus();
      FX.pop(Editor.cm);
      toast("已插入 " + item.name);
    },
  })));
}

function openSettings() {
  const options = [12, 13, 13.5, 14, 15, 16, 18, 20];
  const themes = [
    ["dracula", "Dracula（暗）"],
    ["material-darker", "Material Dark"],
    ["default", "浅色"],
  ];
  const body = `
    <label>字号</label>
    <select id="set-font">${options.map((size) =>
      `<option value="${size}" ${Number(app.settings.fontSize) === size ? "selected" : ""}>${size}px</option>`).join("")}</select>
    <label>主题</label>
    <select id="set-theme">${themes.map(([value, label]) =>
      `<option value="${value}" ${app.settings.theme === value ? "selected" : ""}>${label}</option>`).join("")}</select>
    <label style="display:flex;align-items:center;gap:8px;margin-top:12px">
      <input type="checkbox" id="set-three-pane" style="width:auto"
             ${app.settings.threePane ? "checked" : ""}>
      平板/桌面三栏（需 ≥1100px，默认关闭）
    </label>
    <label>界面缩放</label>
    <select id="set-scale">${[0.9, 1, 1.1, 1.2, 1.3].map((scale) =>
      `<option value="${scale}" ${Number(app.settings.uiScale || 1) === scale ? "selected" : ""}>${Math.round(scale * 100)}%</option>`).join("")}</select>
    <label style="display:flex;align-items:center;gap:8px;margin-top:12px">
      <input type="checkbox" id="set-worker" style="width:auto"
             ${app.settings.workerMode ? "checked" : ""}>
      Worker 运行（实验：可真正停止长循环，首次启动稍慢）
    </label>
    <label>缩进</label>
    <select id="set-tab">${[2, 4, 8].map((size) =>
      `<option value="${size}" ${Number(app.settings.tabSize) === size ? "selected" : ""}>${size} 空格</option>`).join("")}</select>
  `;
  showDialog({
    title: "设置",
    bodyHtml: body,
    onOk: () => {
      app.settings.fontSize = parseFloat($("#set-font").value);
      app.settings.theme = $("#set-theme").value;
      app.settings.tabSize = parseInt($("#set-tab").value, 10);
      app.settings.uiScale = parseFloat($("#set-scale").value);
      app.settings.threePane = !!$("#set-three-pane").checked;
      updateCompact();
      if (!window.document.documentElement.classList.contains("compact")) {
        $$(".page").forEach((item) => item.classList.remove("slide-left", "slide-right"));
      } else {
        showPage(app.page || "editor");
      }
      app.settings.workerMode = !!$("#set-worker").checked;
      saveSettings();
      applySettings();
      toast("设置已应用");
    },
  });
}

function openAbout() {
  showDialog({
    title: "关于 pymini",
    bodyHtml: `<div>pymini 安卓 IDE <b>v${window.Android && Android.appVersion ? Android.appVersion() : "?"}</b></div>
      <div style="color:var(--muted);font-size:12px;margin-top:8px;line-height:1.7">
      自研 Python 解释器（词法/语法/字节码/虚拟机），运行在 Pyodide（CPython ${app.pyodide ? app.pyodide.version : "?"}）上。<br>
      页面可见性：${["files", "editor", "output", "more"].map((name) => {
        const page = document.querySelector('.page[data-page="' + name + '"]');
        return name + "=" + (page ? getComputedStyle(page).opacity : "?");
      }).join(" ")}<br>
      视口：${window.innerWidth}×${window.innerHeight}px · 布局：${
        document.documentElement.classList.contains("compact") ? "紧凑" : "三栏"
      } · ${app.settings.layout === "drawers" ? "抽屉" : "分页"}<br>
      GitHub: github.com/qqdnnb/pymini</div>`,
    okLabel: "好",
    showCancel: false,
  });
}

window.addEventListener("DOMContentLoaded", () => {
  loadSettings();
  Workspace.load();
  installDiagHooks();
  if (!isWide()) showPage("editor");
  updateNavPill();
  updateSegIndicator();
  FX.bindRipples();
  bindEvents();
  boot();
});
