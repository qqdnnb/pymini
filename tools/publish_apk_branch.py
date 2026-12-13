"""把当前 APK 发布到 apk-dist 分支（供 raw.githubusercontent.com 加速下载）。

用法：GH_TOKEN=... python3 tools/publish_apk_branch.py
"""
import base64
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

BASE = "https://api.github.com/repos/qqdnnb/pymini"
TOKEN = os.environ.get("GH_TOKEN", "")


def call(url, method="GET", payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, method=method, data=data)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "pymini-apk")
    req.add_header("Authorization", "Bearer " + TOKEN)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = resp.read().decode()
            return resp.status, (json.loads(body) if body.strip().startswith("{") else body)
    except urllib.error.HTTPError as err:
        return err.code, err.read().decode()[:200]


def main():
    apk_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "android", "pymini-android.apk")
    version = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                             capture_output=True, text=True).stdout.strip()
    status, ref = call(BASE + "/git/ref/heads/apk-dist")
    if status != 200:
        print("找不到 apk-dist 分支:", status, ref)
        sys.exit(1)
    parent = ref["object"]["sha"]
    status, commit = call(BASE + "/git/commits/" + parent)
    tree_sha = commit["tree"]["sha"]
    with open(apk_path, "rb") as handle:
        raw = handle.read()
    status, blob = call(BASE + "/git/blobs", "POST",
                        {"content": base64.b64encode(raw).decode(), "encoding": "base64"})
    assert status in (200, 201), blob
    status, tree = call(BASE + "/git/trees", "POST", {
        "base_tree": tree_sha,
        "tree": [{"path": "pymini-android.apk", "mode": "100644",
                  "type": "blob", "sha": blob["sha"]}]})
    assert status in (200, 201), tree
    status, new_commit = call(BASE + "/git/commits", "POST", {
        "message": f"apk-dist: pymini-android {os.path.getsize(apk_path)} bytes ({version})",
        "tree": tree["sha"], "parents": [parent],
        "author": {"name": "qqdnnb", "email": "qqdnnb@users.noreply.github.com"},
        "committer": {"name": "qqdnnb", "email": "qqdnnb@users.noreply.github.com"}})
    assert status in (200, 201), new_commit
    status, updated = call(BASE + "/git/refs/heads/apk-dist", "PATCH",
                           {"sha": new_commit["sha"], "force": True})
    print("apk-dist 更新:", status, updated.get("object", {}).get("sha", "")[:8]
          if isinstance(updated, dict) else updated)


if __name__ == "__main__":
    main()
