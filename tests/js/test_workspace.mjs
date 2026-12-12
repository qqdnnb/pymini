/* 前端模型测试：用 node:vm 在无浏览器环境里加载 workspace.js，验证文件/标签逻辑。 */
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import assert from "node:assert";

const ROOT = path.resolve(process.argv[2] || ".");
const source = fs.readFileSync(path.join(ROOT, "android/assets/js/workspace.js"), "utf8");

class FakeStorage {
  constructor() { this.data = new Map(); }
  getItem(key) { return this.data.has(key) ? this.data.get(key) : null; }
  setItem(key, value) { this.data.set(key, String(value)); }
  removeItem(key) { this.data.delete(key); }
}

function load(storage = new FakeStorage()) {
  const sandbox = {
    localStorage: storage,
    console,
    setTimeout,
    clearTimeout,
    JSON,
  };
  vm.createContext(sandbox);
  vm.runInContext(`${source}\nglobalThis.__Workspace = Workspace;`, sandbox);
  const Workspace = sandbox.__Workspace;
  Workspace.load();
  return { Workspace, storage };
}

let passed = 0;
function test(name, fn) {
  try {
    fn();
    passed += 1;
    console.log(`ok - ${name}`);
  } catch (err) {
    console.error(`FAIL - ${name}`);
    console.error(err && err.stack ? err.stack : err);
    process.exitCode = 1;
  }
}

test("默认工作区有 main.py 与示例", () => {
  const { Workspace } = load();
  assert.ok("main.py" in Workspace.state.files);
  assert.ok("examples/classes.py" in Workspace.state.files);
  assert.strictEqual(Workspace.state.active, "main.py");
  assert.strictEqual(Workspace.state.tabs.length, 1);
  assert.strictEqual(Workspace.state.tabs[0], "main.py");
});

test("自动推导文件夹", () => {
  const { Workspace } = load();
  assert.ok(Workspace.state.folders["examples"]);
  const tree = Workspace.tree("");
  const names = tree.map((node) => node.name);
  assert.ok(names.includes("main.py"));
  assert.ok(names.includes("examples"));
});

test("新建文件会打开并生成标签", () => {
  const { Workspace } = load();
  assert.ok(Workspace.createFile("src/note.py", "x = 1\n"));
  assert.strictEqual(Workspace.state.active, "src/note.py");
  assert.ok(Workspace.state.tabs.includes("src/note.py"));
  assert.ok(Workspace.state.folders["src"]);
});

test("重命名同步标签与活动文件", () => {
  const { Workspace } = load();
  Workspace.open("main.py");
  assert.ok(Workspace.rename("main.py", "app.py"));
  assert.ok("app.py" in Workspace.state.files);
  assert.ok(!("main.py" in Workspace.state.files));
  assert.ok(Workspace.state.tabs.includes("app.py"));
  assert.strictEqual(Workspace.state.active, "app.py");
});

test("删除最后一个文件会自动补 main.py", () => {
  const { Workspace } = load();
  Workspace.removeFile("main.py");
  assert.ok("main.py" in Workspace.state.files);
  assert.strictEqual(Workspace.state.active, "main.py");
});

test("删除文件夹会连带删除里面的文件", () => {
  const { Workspace } = load();
  Workspace.createFile("pkg/a.py", "");
  Workspace.createFile("pkg/b.py", "");
  Workspace.removeFolder("pkg");
  assert.strictEqual(Workspace.filesIn("pkg").length, 0);
  assert.ok(!Workspace.state.folders["pkg"]);
});

test("工作区可持久化并读回", () => {
  const storage = new FakeStorage();
  const first = load(storage);
  first.Workspace.createFile("keep.py", "print(1)\n");
  first.Workspace.save();
  const second = load(storage);
  assert.ok("keep.py" in second.Workspace.state.files);
  assert.strictEqual(second.Workspace.state.files["keep.py"], "print(1)\n");
});

if (!process.exitCode) {
  console.log(`\n${passed} 项前端测试通过`);
}
