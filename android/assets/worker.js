/* pymini Worker 运行器：在独立线程里跑解释器，主线程可以随时 terminate 实现真停止。
   需要能 importScripts 加载同一来源的 Pyodide；加载失败就由主线程回退。 */

importScripts("pyodide/pyodide.js");

let pyodide = null;
let api = null;

function post(message) {
  self.postMessage(message);
}

function toPlain(proxy) {
  const plain = proxy && proxy.toJs
    ? proxy.toJs({ dict_converter: Object.fromEntries })
    : proxy;
  if (proxy && proxy.destroy) proxy.destroy();
  return plain;
}

function writeFiles(files) {
  const FS = pyodide.FS;
  try { FS.mkdirTree("/workspace"); } catch (err) { /* 已存在 */ }
  for (const [path, text] of Object.entries(files || {})) {
    const full = "/workspace/" + path;
    const folder = full.slice(0, full.lastIndexOf("/"));
    if (folder && folder !== "/workspace") {
      try { FS.mkdirTree(folder); } catch (err) { /* 已存在 */ }
    }
    FS.writeFile(full, text, { encoding: "utf8" });
  }
}

self.onmessage = async (event) => {
  const message = event.data || {};
  try {
    if (message.type === "boot") {
      pyodide = await loadPyodide({ indexURL: "pyodide/" });
      for (const [path, text] of Object.entries(message.files || {})) {
        const full = "/pymini_src/" + path;
        const folder = full.slice(0, full.lastIndexOf("/"));
        try { pyodide.FS.mkdirTree(folder); } catch (err) { /* 已存在 */ }
        pyodide.FS.writeFile(full, text, { encoding: "utf8" });
      }
      await pyodide.runPythonAsync(message.runner || "");
      api = {
        prepare: pyodide.globals.get("pymini_prepare"),
        step: pyodide.globals.get("pymini_step"),
        finish: pyodide.globals.get("pymini_finish"),
      };
      post({ type: "booted" });
      return;
    }

    if (message.type === "run") {
      if (!api) {
        post({ type: "error", message: "Worker 还没初始化" });
        return;
      }
      writeFiles(message.files);
      const prepared = toPlain(api.prepare(message.source, message.filename));
      if (prepared && prepared.error) {
        post({ type: "done", code: 1, out: "", err: prepared.error.message });
        return;
      }
      let chunk = null;
      for (let index = 0; index < prepared.count; index += 1) {
        chunk = toPlain(api.step());
        post({ type: "output", out: chunk.out, err: chunk.err });
        if (chunk.done || chunk.code !== 0) {
          break;
        }
        await new Promise((resolve) => setTimeout(resolve, 0));
      }
      const final = chunk && chunk.done ? chunk : toPlain(api.finish());
      post({ type: "done", code: final.code, out: final.out, err: final.err });
    }
  } catch (err) {
    post({ type: "error", message: String(err && err.stack ? err.stack : err) });
  }
};
