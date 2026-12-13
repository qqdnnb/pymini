/* 工作区：文件、文件夹、标签页。全部存在 localStorage，离线可用。 */

const DEFAULT_FILES = {
  "main.py": `"""pymini 示例：按「运行」看结果。"""

print("你好，pymini！")
print(1 + 2 * 3, 7 // 2, 2 ** 10)

names = ["ann", "bob", "carl"]
for index, name in enumerate(names):
    print(f"{index}: {name}")

print(f"平方：{[n * n for n in range(6)]}")
`,
  "examples/classes.py": `class Animal:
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
    print(animal.speak(), animal)
`,
  "examples/generators.py": `def fib():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


g = fib()
print("前 8 个：", [next(g) for _ in range(8)])
print("平方和：", sum(n * n for n in range(10)))


def squares(limit):
    for i in range(limit):
        yield i * i


print(list(squares(5)))
`,
  "examples/errors.py": `def safe_div(a, b):
    try:
        return a / b
    except ZeroDivisionError as err:
        print("除零：", err)
        return None
    finally:
        print("清理完成")


print(safe_div(6, 3))
print(safe_div(1, 0))

try:
    assert 1 == 2, "断言失败示例"
except AssertionError as err:
    print("捕获：", err)
`,
  "examples/files.py": `import json

data = {"name": "pymini", "ok": True, "tags": ["python", "android"]}

with open("demo.json", "w") as f:
    json.dump(data, f, ensure_ascii=False)

with open("demo.json") as f:
    print(f.read())

print(json.dumps({"a": [1, 2]}, sort_keys=True))
`,
  "examples/itertools.py": `import itertools
import functools

print(list(itertools.chain([1, 2], "ab")))
print(list(itertools.islice(itertools.count(10), 4)))
print(list(itertools.takewhile(lambda n: n < 3, [1, 2, 3, 1])))
print(functools.reduce(lambda a, b: a + b, range(1, 6)))
`,
};

const JAVA_APP = `package user;

import android.app.Activity;
import android.widget.TextView;

public class App {
    public static void main(Activity activity) {
        TextView view = new TextView(activity);
        view.setTextSize(24);
        view.setPadding(48, 96, 48, 48);
        view.setText("你好，这是用 pymini 打包的 App");
        activity.setContentView(view);
    }
}
`;

const Workspace = {
  KEY: "pymini.workspace.v2",
  PROJECTS_KEY: "pymini.projects.v1",
  CURRENT_KEY: "pymini.project.v1",
  state: { files: {}, folders: {}, expanded: {}, tabs: [], active: "", project: "默认项目" },

  load() {
    let saved = null;
    try {
      saved = JSON.parse(localStorage.getItem(this.KEY) || "null");
    } catch (err) {
      saved = null;
    }
    if (saved && typeof saved.files === "object") {
      this.state.files = saved.files;
      this.state.folders = saved.folders || {};
      this.state.expanded = saved.expanded || { examples: true };
      this.state.tabs = Array.isArray(saved.tabs) ? saved.tabs.filter((p) => p in saved.files) : [];
      this.state.active = saved.active && saved.active in saved.files ? saved.active : "";
    } else {
      this.state.files = { ...DEFAULT_FILES };
      this.state.folders = {};
      this.state.expanded = { examples: true };
      this.state.tabs = ["main.py"];
      this.state.active = "main.py";
    }
    if (!this.state.tabs.length && this.state.files["main.py"]) {
      this.state.tabs = ["main.py"];
      this.state.active = "main.py";
    }
    this.state.project = localStorage.getItem(this.CURRENT_KEY) || "默认项目";
    this.ensureFolders();
    this.save();
  },

  snapshot() {
    return {
      files: this.state.files,
      folders: this.state.folders,
      expanded: this.state.expanded,
      tabs: this.state.tabs,
      active: this.state.active,
      updated: Date.now(),
    };
  },

  projects() {
    try {
      return JSON.parse(localStorage.getItem(this.PROJECTS_KEY) || "{}");
    } catch (err) {
      return {};
    }
  },

  writeProjects(map) {
    localStorage.setItem(this.PROJECTS_KEY, JSON.stringify(map));
  },

  listProjects() {
    const map = this.projects();
    map[this.state.project] = this.snapshot();
    this.writeProjects(map);
    return Object.keys(map).map((name) => ({
      name,
      files: Object.keys(map[name].files || {}).length,
      updated: map[name].updated || 0,
      current: name === this.state.project,
    })).sort((a, b) => b.updated - a.updated);
  },

  openProject(name) {
    const map = this.projects();
    map[this.state.project] = this.snapshot();
    this.writeProjects(map);
    if (!map[name]) return false;
    const snap = map[name];
    this.state.files = { ...(snap.files || {}) };
    this.state.folders = snap.folders || {};
    this.state.expanded = snap.expanded || { examples: true };
    this.state.tabs = Array.isArray(snap.tabs) ? snap.tabs.filter((path) => path in this.state.files) : [];
    this.state.active = snap.active && snap.active in this.state.files ? snap.active : (this.state.tabs[0] || "");
    this.state.project = name;
    localStorage.setItem(this.CURRENT_KEY, name);
    this.ensureFolders();
    this.save();
    return true;
  },

  createProject(name, kind) {
    const map = this.projects();
    if (map[name]) return false;
    map[this.state.project] = this.snapshot();
    if (kind === "java") {
      map[name] = {
        files: { "user/App.java": JAVA_APP, "README.md": "运行「命令面板 → 打包 APK」生成安装包。\n" },
        tabs: ["user/App.java"], active: "user/App.java",
        expanded: {}, updated: Date.now(),
      };
    } else {
      map[name] = { files: { ...DEFAULT_FILES }, tabs: ["main.py"], active: "main.py", expanded: { examples: true }, updated: Date.now() };
    }
    this.writeProjects(map);
    return this.openProject(name);
  },

  renameProject(oldName, newName) {
    if (!newName || oldName === newName) return false;
    const map = this.projects();
    if (map[newName]) return false;
    map[newName] = map[oldName] || this.snapshot();
    delete map[oldName];
    this.writeProjects(map);
    if (this.state.project === oldName) {
      this.state.project = newName;
      localStorage.setItem(this.CURRENT_KEY, newName);
      this.save();
    }
    return true;
  },

  deleteProject(name) {
    if (name === this.state.project) return false;
    const map = this.projects();
    delete map[name];
    this.writeProjects(map);
    return true;
  },

  save() {
    try {
      localStorage.setItem(this.KEY, JSON.stringify({
        files: this.state.files,
        folders: this.state.folders,
        expanded: this.state.expanded,
        tabs: this.state.tabs,
        active: this.state.active,
      }));
      const map = this.projects();
      map[this.state.project] = this.snapshot();
      this.writeProjects(map);
      localStorage.setItem(this.CURRENT_KEY, this.state.project);
    } catch (err) {
      console.warn("保存工作区失败", err);
    }
  },

  ensureFolders() {
    for (const path of Object.keys(this.state.files)) {
      const parts = path.split("/");
      parts.pop();
      let prefix = "";
      for (const part of parts) {
        prefix = prefix ? prefix + "/" + part : part;
        this.state.folders[prefix] = true;
      }
    }
    for (const folder of Object.keys(this.state.folders)) {
      if (!folder) delete this.state.folders[folder];
    }
  },

  paths() {
    return Object.keys(this.state.files).sort();
  },

  filesIn(folder) {
    const prefix = folder ? folder + "/" : "";
    const result = [];
    for (const path of this.paths()) {
      if (!path.startsWith(prefix)) continue;
      const rest = path.slice(prefix.length);
      if (rest.includes("/")) continue;
      result.push(path);
    }
    return result;
  },

  subfolders(folder) {
    const prefix = folder ? folder + "/" : "";
    const names = new Set();
    for (const path of Object.keys(this.state.folders)) {
      if (!path.startsWith(prefix)) continue;
      const rest = path.slice(prefix.length);
      if (!rest || rest.includes("/")) continue;
      names.add(prefix + rest);
    }
    return [...names].sort();
  },

  tree(folder = "") {
    const nodes = [];
    for (const sub of this.subfolders(folder)) {
      nodes.push({ name: sub.split("/").pop(), path: sub, dir: true, children: this.tree(sub) });
    }
    for (const file of this.filesIn(folder)) {
      nodes.push({ name: file.split("/").pop(), path: file, dir: false });
    }
    nodes.sort((a, b) => (a.dir === b.dir ? a.name.localeCompare(b.name) : a.dir ? -1 : 1));
    return nodes;
  },

  open(path) {
    if (!(path in this.state.files)) return null;
    if (!this.state.tabs.includes(path)) this.state.tabs.push(path);
    this.state.active = path;
    this.save();
    return this.state.files[path];
  },

  close(path) {
    this.state.tabs = this.state.tabs.filter((item) => item !== path);
    if (this.state.active === path) {
      this.state.active = this.state.tabs[this.state.tabs.length - 1] || "";
      if (!this.state.active) {
        if (!("main.py" in this.state.files)) this.state.files["main.py"] = "";
        this.state.tabs = ["main.py"];
        this.state.active = "main.py";
      }
    }
    this.save();
  },

  setContent(path, text) {
    if (!(path in this.state.files)) return;
    this.state.files[path] = text;
  },

  createFile(path, content = "") {
    if (path in this.state.files) return false;
    this.state.files[path] = content;
    this.ensureFolders();
    this.open(path);
    return true;
  },

  createFolder(path) {
    if (this.state.folders[path]) return false;
    this.state.folders[path] = true;
    this.state.expanded[path] = true;
    this.state.expanded[path.split("/").slice(0, -1).join("/")] = true;
    return true;
  },

  rename(oldPath, newPath) {
    if (!(oldPath in this.state.files) || newPath in this.state.files) return false;
    this.state.files[newPath] = this.state.files[oldPath];
    delete this.state.files[oldPath];
    this.state.tabs = this.state.tabs.map((item) => (item === oldPath ? newPath : item));
    if (this.state.active === oldPath) this.state.active = newPath;
    this.state.project = localStorage.getItem(this.CURRENT_KEY) || "默认项目";
    this.ensureFolders();
    this.save();
    return true;
  },

  removeFile(path) {
    delete this.state.files[path];
    this.state.tabs = this.state.tabs.filter((item) => item !== path);
    if (this.state.active === path) {
      this.state.active = this.state.tabs[this.state.tabs.length - 1] || "";
      if (!this.state.active) {
        if (!("main.py" in this.state.files)) this.state.files["main.py"] = "";
        this.state.tabs = ["main.py"];
        this.state.active = "main.py";
      }
    }
    this.save();
  },

  removeFolder(path) {
    const prefix = path + "/";
    for (const file of Object.keys(this.state.files)) {
      if (file.startsWith(prefix)) delete this.state.files[file];
    }
    for (const folder of Object.keys(this.state.folders)) {
      if (folder === path || folder.startsWith(prefix)) delete this.state.folders[folder];
    }
    this.state.tabs = this.state.tabs.filter((item) => item in this.state.files);
    if (!(this.state.active in this.state.files)) {
      this.state.active = this.state.tabs[0] || "";
      if (!this.state.active) {
        this.state.files["main.py"] = this.state.files["main.py"] || "";
        this.state.tabs = ["main.py"];
        this.state.active = "main.py";
      }
    }
    this.save();
  },
};
