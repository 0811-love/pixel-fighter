"""把本项目上传到 GitHub（不需要安装 git）。

原理：用 GitHub 官方 REST API（Contents API）逐个文件提交，
所以只要有一个 Personal Access Token 就能用，本机不必装 git。

用法（在项目根目录下）：

    # 1) 先在 https://github.com/settings/tokens 生成一个 token
    #    经典 token 勾选 repo 即可；fine-grained token 需要 "Contents: Read and write"
    #    以及 "Administration: Read and write"（第一次要建仓库的话）

    set GITHUB_TOKEN=ghp_xxxxxxxx        # PowerShell 里写 $env:GITHUB_TOKEN="ghp_xxx"

    python tools/upload_to_github.py --repo pixel-fighter --public

参数：
    --repo      仓库名，默认 pixel-fighter
    --private   建成私有仓库（默认公开）
    --dry-run   只列出会传哪些文件，不联网
    --update    仓库已存在时覆盖更新同名文件（默认跳过已存在的文件）
"""

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"

# 要跳过的东西：缓存、IDE 配置、开发时的临时脚本
SKIP_DIRS = {"__pycache__", ".git", ".idea", ".venv", "venv", ".vscode"}
SKIP_SUFFIX = (".pyc", ".log")
SKIP_PREFIX = "_"      # _preview.py / _grab.ps1 / _shot_x.png 这类调试文件


def is_scratch(name):
    """是不是开发时的临时文件（__init__.py 这种要保留）。"""
    return name.startswith(SKIP_PREFIX) and not name.startswith("__")


def collect_files():
    """收集要上传的文件，返回 [(相对路径, 绝对路径)]，按路径排序。"""
    items = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            if name.endswith(SKIP_SUFFIX):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), ROOT)
            parts = rel.split(os.sep)
            if is_scratch(parts[0]) or is_scratch(name):
                continue
            items.append((rel.replace(os.sep, "/"), os.path.join(dirpath, name)))
    return sorted(items)


def request(method, path, token, payload=None):
    url = API + path if path.startswith("/") else path
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Authorization", "Bearer " + token)
    req.add_header("User-Agent", "pixel-fighter-uploader")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read().decode("utf-8")
            return resp.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(body)
        except ValueError:
            return exc.code, {"message": body}


def main():
    parser = argparse.ArgumentParser(description="用 GitHub API 上传项目")
    parser.add_argument("--repo", default="pixel-fighter", help="仓库名")
    parser.add_argument("--private", action="store_true", help="建成私有仓库")
    parser.add_argument("--dry-run", action="store_true", help="只看文件列表")
    parser.add_argument("--update", action="store_true", help="覆盖更新已存在的文件")
    parser.add_argument("--owner", default="", help="用户名，默认取 token 的账号")
    args = parser.parse_args()

    files = collect_files()
    print("待上传 %d 个文件：" % len(files))
    for rel, _ in files:
        print("  ", rel)
    if args.dry_run:
        return 0

    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token:
        print("\n[错误] 没找到 GITHUB_TOKEN 环境变量。")
        print('  PowerShell：$env:GITHUB_TOKEN="ghp_你的令牌"')
        return 1

    status, me = request("GET", "/user", token)
    if status != 200:
        print("[错误] token 无效或网络不通：%s %s" % (status, me.get("message")))
        return 1
    owner = args.owner or me["login"]
    print("\n账号：%s" % owner)

    # 1) 建仓库（已存在就复用）
    status, info = request("POST", "/user/repos", token, {
        "name": args.repo,
        "private": bool(args.private),
        "description": "像素拳皇：Python + tkinter 写的双人格斗小游戏",
        "has_issues": True,
        "has_wiki": False,
    })
    if status in (200, 201):
        print("仓库已创建：%s" % info["html_url"])
    elif status == 422:
        print("仓库已存在，直接往里传：https://github.com/%s/%s" % (owner, args.repo))
    else:
        print("[错误] 建仓库失败：%s %s" % (status, info.get("message")))
        return 1

    # 2) 逐个文件上传
    ok = skipped = failed = 0
    for rel, path in files:
        with open(path, "rb") as fp:
            raw = fp.read()
        payload = {
            "message": "添加 %s" % rel,
            "content": base64.b64encode(raw).decode("ascii"),
        }

        # 先查这个文件在不在，在的话需要带 sha 才能更新
        cstatus, cinfo = request(
            "GET", "/repos/%s/%s/contents/%s" % (owner, args.repo, rel), token)
        if cstatus == 200:
            if not args.update:
                print("  跳过（已存在） %s" % rel)
                skipped += 1
                continue
            payload["sha"] = cinfo["sha"]

        status, res = request(
            "PUT", "/repos/%s/%s/contents/%s" % (owner, args.repo, rel), token, payload)
        if status in (200, 201):
            print("  上传成功 %s（%d 字节）" % (rel, len(raw)))
            ok += 1
        else:
            print("  [失败] %s → %s %s" % (rel, status, res.get("message")))
            failed += 1

    print("\n完成：成功 %d / 跳过 %d / 失败 %d" % (ok, skipped, failed))
    print("仓库地址：https://github.com/%s/%s" % (owner, args.repo))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())