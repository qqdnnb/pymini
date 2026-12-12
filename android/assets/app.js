/* pymini 安卓 App 前端：CodeMirror 编辑 + Pyodide 里跑 pymini */

const EXAMPLES = [
  {
    name: "你好，pymini",
    code: `print("你好，pymini！")
print(1 + 2 * 3)
print("a" * 3, 3.14, True)`,
  },
  {
    name: "类与继承",
    code: `class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return self.name + " 叫了一声"

    def __repr__(self):
        return "Animal(" + self.name + ")"


class Dog(Animal):
    def speak(self):
        return super().speak() + "：汪"


for animal in [Dog("阿黄"), Animal("小猫")]:
    print(animal.speak(), animal)`,
  },
  {
    name: "生成器 + f-string",
    code: `def fib():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


g = fib()
nums = [next(g) for _ in range(8)]
print(f"前 8 个斐波那契数：{nums}")
print(f"平方：{[n * n for n in range(6)]}")`,
  },
  {
    name: "异常与文件",
    code: `import json

try:
    1 / 0
except ZeroDivisionError as err:
    print("抓到除零：", err)

with open("/tmp_demo.json", "w") as f:
    json.dump({"name": "pymini", "ok": True}, f)

with open("/tmp_demo.json") as f:
    print("读回：", f.read())`,
  },
  {
    name: "try 与 help",
    code: `help(len)
print("---")

try:
    print([1, 2][5])
except IndexError as err:
    print("越界：", err)

assert 1 + 1 == 2
print("断言通过")`,
  },
];

const $ = (id) => document.getElementById(id);
let editor = null;
let pyodide = null;
let running = false;

function setStatus(text) {
  $("status").textContent = text;
}

function setBoot(text, progress) {
  $("boot-text").textContent = text;
  if (progress !== undefined) {
    $("bar").style.width = Math.max(5, Math.min(100, progress)) + "%";
  }
}

function hideBoot() {
  $("boot").classList.add("hidden");
}

async function fetchText(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error("读取失败 " + url + "（HTTP " + response.status + "）");
  }
  return await response.text();
}

async function installPymini() {
  const list = await (await fetch("pymini_files.json", { cache: "no-store" })).json();
  const FS = pyodide.FS;
  try { FS.mkdirTree("/pymini_src"); } catch (err) { /* 已存在 */ }
  for (let index = 0; index < list.length; index += 1) {
    const relative = list[index];
    const full = "/pymini_src/" + relative;
    const folder = full.slice(0, full.lastIndexOf("/"));
    try { FS.mkdirTree(folder); } catch (err) { /* 已存在 */ }
    const text = await fetchText(relative);
    FS.writeFile(full, text, { encoding: "utf8" });
    setBoot("安装 pymini：" + relative, 55 + (index / list.length) * 35);
  }
}

async function boot() {
  editor = CodeMirror.fromTextArea($("code"), {
    mode: "python",
    theme: "dracula",
    lineNumbers: true,
    indentUnit: 4,
    tabSize: 4,
    indentWithTabs: false,
    matchBrackets: true,
    autoCloseBrackets: true,
    viewportMargin: Infinity,
  });

  const saved = localStorage.getItem("pymini.code");
  editor.setValue(saved === null ? EXAMPLES[0].code : saved);
  editor.on("change", () => {
    clearTimeout(boot._saveTimer);
    boot._saveTimer = setTimeout(() => {
      localStorage.setItem("pymini.code", editor.getValue());
    }, 400);
  });

  const select = $("examples");
  EXAMPLES.forEach((item, index) => {
    const option = document.createElement("option");
    option.value = String(index);
    option.textContent = item.name;
    select.appendChild(option);
  });
  select.addEventListener("change", () => {
    editor.setValue(EXAMPLES[Number(select.value)].code);
    editor.focus();
  });

  $("run").addEventListener("click", run);
  $("clear").addEventListener("click", () => {
    editor.setValue("");
    editor.focus();
    $("stdout").textContent = "";
    $("stderr").textContent = "";
    $("timing").textContent = "";
  });

  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      run();
    }
  });

  window.addEventListener("resize", () => editor.refresh());

  setStatus("正在加载 Python 运行时…");
  try {
    pyodide = await loadPyodide({ indexURL: "pyodide/" });
    setBoot("正在安装 pymini…", 55);
    await installPymini();
    setBoot("正在初始化…", 95);
    const runner = await fetchText("runner.py");
    await pyodide.runPythonAsync(runner);
    $("version").textContent = "CPython " + pyodide.version + " · WASM";
    setStatus("就绪 · 点「运行」执行代码");
    hideBoot();
  } catch (err) {
    setBoot("启动失败：" + err, 100);
    setStatus("启动失败：" + err);
    $("stderr").textContent = String(err && err.stack ? err.stack : err);
  }
}

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

async function run() {
  if (running) return;
  if (!pyodide) {
    setStatus("运行时还没加载完，等一下…");
    return;
  }
  running = true;
  $("run").disabled = true;
  setStatus("运行中…");
  $("stdout").textContent = "";
  $("stderr").textContent = "";
  $("timing").textContent = "";

  const source = editor.getValue();
  localStorage.setItem("pymini.code", source);
  const started = performance.now();

  try {
    const runFunction = pyodide.globals.get("pymini_run");
    let result = runFunction(source);
    const data = result.toJs({ dict_converter: Object.fromEntries });
    result.destroy();
    runFunction.destroy();

    $("stdout").textContent = data.out || "";
    $("stderr").textContent = data.err || "";
    const elapsed = (performance.now() - started).toFixed(0);
    $("timing").textContent = "· " + elapsed + " ms";
    setStatus(data.code === 0 ? "运行结束（退出码 0）" : "运行结束（有错误，退出码 " + data.code + "）");
  } catch (err) {
    $("stderr").textContent = String(err && err.stack ? err.stack : err);
    setStatus("运行出错：" + err);
  } finally {
    running = false;
    $("run").disabled = false;
  }
}

window.addEventListener("load", boot);
