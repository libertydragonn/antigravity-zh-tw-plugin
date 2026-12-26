# -*- coding: utf-8 -*-
"""
Antigravity 外掛包打包腳本（純 Python 零依賴）
==============================================
把存放庫追蹤檔案與 Windows 免安裝 Python 3.12 執行環境（runtime/）打包為：
    <out_dir>/Antigravity-zh-TW-plugin-v<version>.zip
    <out_dir>/Antigravity-zh-TW-plugin-v<version>.zip.sha256

用法：
    python tools/build_release.py
    python tools/build_release.py --out-dir dist --notes-out dist/release-notes.md
    python tools/build_release.py --version 2.0.0 --runtime-dir runtime
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

EMBED_PYTHON_URL = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
EMBED_PYTHON_SHA256 = "4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"

EXCLUDED_EXACT = {".gitignore", ".gitattributes"}
EXCLUDED_PREFIXES = (".git/", ".github/", "dist/", "runtime/")


def read_json_version(rel_path):
    p = os.path.join(REPO, *rel_path.split("/"))
    try:
        with open(p, "r", encoding="utf-8") as f:
            return str(json.load(f).get("version") or "").strip()
    except Exception:
        return ""


def read_toolkit_version(override=None):
    if override:
        return override.strip().lstrip("v")
    with open(os.path.join(REPO, "VERSION"), "r", encoding="utf-8") as f:
        return f.read().strip().lstrip("v")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_runtime_from_dir(runtime_dir):
    out = {}
    for root, dirs, files in os.walk(runtime_dir):
        dirs[:] = [d for d in sorted(dirs) if d != "__pycache__"]
        for name in sorted(files):
            if name.endswith(".pyc"):
                continue
            full = os.path.join(root, name)
            rel = os.path.relpath(full, runtime_dir).replace(os.sep, "/")
            with open(full, "rb") as f:
                out[rel] = f.read()
    if "python.exe" not in out or "pythonw.exe" not in out:
        raise SystemExit("runtime 目錄缺少 python.exe 或 pythonw.exe: %s" % runtime_dir)
    return out


def load_runtime_from_zip(zip_bytes, label):
    out = {}
    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as z:
        if z.testzip() is not None:
            raise SystemExit("runtime zip 損壞: %s" % label)
        for info in z.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/").lstrip("/")
            if ".." in name.split("/"):
                raise SystemExit("runtime zip 含不安全路徑: %s" % name)
            out[name] = z.read(info.filename)
    if "python.exe" not in out or "pythonw.exe" not in out:
        raise SystemExit("runtime zip 缺少 python.exe 或 pythonw.exe: %s" % label)
    return out


def resolve_runtime(runtime_dir=None, runtime_zip=None):
    if runtime_dir:
        print("[*] 使用指定的 runtime 目錄: %s" % runtime_dir)
        return load_runtime_from_dir(runtime_dir)

    local_rt = os.path.join(REPO, "runtime")
    if os.path.isfile(os.path.join(local_rt, "python.exe")):
        print("[*] 使用存放庫內建 runtime 目錄: %s" % local_rt)
        return load_runtime_from_dir(local_rt)

    if runtime_zip:
        print("[*] 使用指定的 runtime zip: %s" % runtime_zip)
        with open(runtime_zip, "rb") as f:
            data = f.read()
        return load_runtime_from_zip(data, runtime_zip)

    print("[*] 下載官方 Windows 免安裝 Python 3.12.10: %s" % EMBED_PYTHON_URL)
    req = urllib.request.Request(EMBED_PYTHON_URL, headers={"User-Agent": "antigravity-release-builder/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = resp.read()
    actual = sha256_bytes(data)
    if actual != EMBED_PYTHON_SHA256:
        raise SystemExit(
            "官方 Python embeddable zip SHA-256 校驗失敗！\n"
            "  預期: %s\n  實際: %s" % (EMBED_PYTHON_SHA256, actual)
        )
    print("[OK] 官方 Python embeddable zip 校驗通過 (%s, %d bytes)" % (actual[:12], len(data)))
    return load_runtime_from_zip(data, EMBED_PYTHON_URL)


def collect_repo_files():
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=REPO)
    tracked = [p.decode("utf-8") for p in raw.split(b"\x00") if p]
    out = {}
    for rel in tracked:
        norm = rel.replace("\\", "/")
        if norm in EXCLUDED_EXACT:
            continue
        if any(norm.startswith(p) for p in EXCLUDED_PREFIXES):
            continue
        if "__pycache__" in norm.split("/") or norm.endswith(".pyc"):
            continue
        full = os.path.join(REPO, *norm.split("/"))
        if not os.path.isfile(full):
            continue
        out[norm] = full
    return out


def verify_built_zip(zip_path, top_dir, expected_ver):
    with zipfile.ZipFile(zip_path, "r") as z:
        bad = z.testzip()
        if bad is not None:
            raise SystemExit("輸出 zip CRC 校驗失敗: %s" % bad)
        names = set(z.namelist())
        roots = {n.split("/", 1)[0] for n in names}
        if roots != {top_dir}:
            raise SystemExit("輸出 zip 頂層目錄異常: %s" % roots)
        required = [
            f"{top_dir}/VERSION",
            f"{top_dir}/install.py",
            f"{top_dir}/asar.py",
            f"{top_dir}/context-viewer/cli.js",
            f"{top_dir}/context-viewer/package.json",
            f"{top_dir}/powertools/plugin.json",
            f"{top_dir}/runtime/python.exe",
            f"{top_dir}/runtime/pythonw.exe",
        ]
        for r in required:
            if r not in names:
                raise SystemExit("輸出 zip 缺少必要檔案: %s" % r)
        for n in names:
            rel = n[len(top_dir) + 1:]
            if rel in EXCLUDED_EXACT or rel.startswith(".github/") or rel.startswith(".git/"):
                raise SystemExit("輸出 zip 含不應打包的檔案: %s" % rel)
        got_ver = z.read(f"{top_dir}/VERSION").decode("utf-8").strip()
        if expected_ver and got_ver != expected_ver:
            print("[!] 提示: zip 內 VERSION=%s（指定版本=%s）" % (got_ver, expected_ver))
        return len(names)


def render_release_notes(ver, zip_name, size_bytes, digest, cv_ver, pt_ver):
    size_mb = size_bytes / (1024 * 1024)
    top_dir = f"Antigravity外掛包-v{ver}"
    if ver == "2.0.1":
        changelog = (
            "- **修復防毒軟體報毒／攔截（卡巴斯基 `PDM:Trojan.Win32.Generic`）**："
            "上游 `antigravity-context-viewer` v1.1.85 安裝時預設會自動啟用 `hostGuard`，"
            "寫出隱藏的 `host-guard-launcher.vbs`、寫入開機自啟登錄檔並以 WMI PowerShell 啟動背景守護進程，"
            "易觸發防毒軟體行為攔截\n"
            "- **預設停用上游 `hostGuard` 並清理殘留**：新增 `tools/viewer_host_guard.js`，"
            "於執行看板安裝前預設寫入 `hostGuard.preference = 'disabled'`、`AG_HOST_GUARD_DISABLED=1`，"
            "並自動刪除殘留的 `host-guard-launcher.vbs`；更新後自動修復改由本外掛包的「修復並啟動.bat」與選用的「註冊開機自動修復.bat」負責\n"
            "- **保留進階選項**：若確實需要啟用上游背景守護，可設定環境變數 `AGZH_ALLOW_HOST_GUARD=1` 後再執行安裝\n"
            "- 內建 `antigravity-context-viewer` **v" + cv_ver + "**（預設安裝，面板繁體中文）、選用 `agy-powertools` **v" + pt_ver + "**（預設不安裝）\n"
        )
    elif ver == "2.0.0":
        changelog = (
            "- **移除自帶翻譯功能**（[PR #1](https://github.com/libertydragonn/antigravity-zh-tw-plugin/pull/1)）："
            "移除 `dicts/`、`tools/s2tw_convert.py`、`docs/` 及舊入口 `安裝中文化外掛.bat`、`中文化並啟動.bat`；"
            "將 `中文化並啟動.bat` 改名為 `修復並啟動.bat`，以 `安裝上下文看板.bat` 為主入口\n"
            "- **v1.x 升級自動清理**：偵測到舊版 `AG_ZH_*` / `AG_ZH_LOADING` 等翻譯標記時，"
            "優先使用同版本官方原版備份還原基底，否則原位精準剝除標記塊並校驗後再寫入看板\n"
            "- **保留相容性**：沿用 `~/.antigravity-zh` 目錄與 `AntigravityZhAutoRepair` 登錄檔鍵名，"
            "保留既有備份、偏好設定與開機自動修復項\n"
            "- **同步更新上游**（[PR #2](https://github.com/libertydragonn/antigravity-zh-tw-plugin/pull/2)）：\n"
            f"  - `antigravity-context-viewer` `v0.9.3` → **`v{cv_ver}`**（上游移至 `elvisc06/antigravity-context-viewer`，並更新 15 項繁體標籤相容修補）\n"
            f"  - `agy-powertools` `v2.16.12` → **`v{pt_ver}`**（正式穩定版發布包原樣收錄）\n"
        )
    else:
        changelog = (
            f"- 內建 `antigravity-context-viewer` **v{cv_ver}**（預設安裝，面板繁體中文）\n"
            f"- 選用 `agy-powertools` **v{pt_ver}**（預設不安裝）\n"
            "- 完整變更請參閱 `README.md` 更新日誌與 commit 紀錄\n"
        )
    return (
        f"Google Antigravity 官方已內建介面翻譯，本專案自 **v2.0.0** 起移除自帶的翻譯引擎與詞典，"
        f"改為專注整合**對話上下文檢視器與 Token 用量看板**與**選用的 Agy Powertools**。\n\n"
        f"- 看板：[elvisc06/antigravity-context-viewer](https://github.com/elvisc06/antigravity-context-viewer) **v{cv_ver}**（MIT），預設安裝，面板繁體中文\n"
        f"- 選用：[WhiteBr1ck/agy-powertools](https://github.com/WhiteBr1ck/agy-powertools) **v{pt_ver}**（MIT），預設不安裝\n\n"
        f"### 安裝與升級\n"
        f"1. 下載 **`{zip_name}`**（約 {size_mb:.1f} MB，已內建 Windows 免安裝 Python 3.12；看板與 Powertools 使用系統或 Antigravity 內建的 Node，不必另裝）\n"
        f"2. 解壓到任意位置，得到 `{top_dir}` 資料夾\n"
        f"3. 雙擊 **`安裝上下文看板.bat`**：安裝上下文看板（從 v1.x 升級時會自動清除舊版中文化補丁）\n"
        f"4. 客戶端自動更新後，雙擊 **`修復並啟動.bat`** 快速恢復看板\n"
        f"5. 想要 Powertools 再雙擊 **`安裝 Powertools.bat`**（首次安裝將語言設為繁體中文，會重新啟動 Antigravity）\n\n"
        f"### 本版變更\n"
        f"{changelog}\n"
        f"### 注意\n"
        f"- **Powertools 語言與介面翻譯提醒**：Powertools 仍內建對原生介面的翻譯（首次安裝設為繁體中文）；若只想使用 Antigravity 官方翻譯，可在 **Powertools → 設定 → 語言** 切換（例如改選 `English`）\n"
        f"- Powertools 透過**本機除錯連接埠**運作：它會在 Antigravity 捷徑加上 `--remote-debugging-port=0`。連接埠只監聽 `127.0.0.1`，但開著時本機任何程式都能連上 Antigravity，介意的話請不要安裝\n"
        f"- Powertools 與上下文看板功能重疊（上下文圓環、速度、用量看板），可用「移除上下文看板.bat」或「移除 Powertools.bat」只留一套\n"
        f"- 兩者的進階功能（多帳號切換、免 TUN 代理、上下文長度相關選項等）預設關閉，開啟前請先看上游說明，風險自負\n"
        f"- 安裝器內建冒煙自檢，若與當前客戶端不相容會自動回滾原本的 `app.asar`\n\n"
        f"### 校驗\n"
        f"`certutil -hashfile {zip_name} SHA256`\n\n"
        f"應與 `{zip_name}.sha256` 一致：\n"
        f"```text\n{digest}\n```\n\n"
        f"> ⚠️ 非官方外掛，與 Google 及 Antigravity 官方團隊無關。修改 `app.asar` 可能違反官方服務條款，使用風險自負。\n"
    )


def main():
    ap = argparse.ArgumentParser(description="打包 Antigravity 外掛包 Release zip 與 .sha256")
    ap.add_argument("--version", default=None, help="覆寫版本號（預設讀取 VERSION）")
    ap.add_argument("--out-dir", default=os.path.join(REPO, "dist"), help="輸出目錄（預設 dist/）")
    ap.add_argument("--runtime-dir", default=None, help="手動指定現有 runtime/ 目錄")
    ap.add_argument("--runtime-zip", default=None, help="手動指定本地 Python embeddable zip")
    ap.add_argument("--notes-out", default=None, help="選填：輸出 Release 說明 Markdown 路徑")
    args = ap.parse_args()

    ver = read_toolkit_version(args.version)
    if not ver:
        raise SystemExit("無法讀取版本號")
    top_dir = f"Antigravity外掛包-v{ver}"
    zip_name = f"Antigravity-zh-TW-plugin-v{ver}.zip"
    os.makedirs(args.out_dir, exist_ok=True)
    zip_path = os.path.join(args.out_dir, zip_name)
    sha_path = zip_path + ".sha256"

    repo_files = collect_repo_files()
    runtime_files = resolve_runtime(args.runtime_dir, args.runtime_zip)

    entries = {}
    for rel, full in repo_files.items():
        entries[f"{top_dir}/{rel}"] = ("file", full)
    for rel, data in runtime_files.items():
        entries[f"{top_dir}/runtime/{rel}"] = ("bytes", data)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for arc in sorted(entries.keys()):
            kind, val = entries[arc]
            if kind == "file":
                with open(val, "rb") as f:
                    data = f.read()
            else:
                data = val
            zi = zipfile.ZipInfo(arc)
            zi.date_time = (2026, 12, 26, 0, 0, 0)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.create_system = 3
            mode = 0o100755 if arc.endswith(".sh") else 0o100644
            zi.external_attr = mode << 16
            z.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

    total_entries = verify_built_zip(zip_path, top_dir, ver)
    digest = sha256_file(zip_path)
    size_bytes = os.path.getsize(zip_path)
    with open(sha_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{digest}  {zip_name}\n")

    if args.notes_out:
        cv_ver = read_json_version("context-viewer/package.json") or "?"
        pt_ver = read_json_version("powertools/package.json") or "?"
        notes_dir = os.path.dirname(os.path.abspath(args.notes_out))
        if notes_dir:
            os.makedirs(notes_dir, exist_ok=True)
        with open(args.notes_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(render_release_notes(ver, zip_name, size_bytes, digest, cv_ver, pt_ver))

    print("[OK] 已打包: %s（%d 個檔案，%.2f MB）" % (zip_path, total_entries, size_bytes / (1024 * 1024)))
    print("[OK] SHA256: %s" % digest)
    print("[OK] 校驗檔: %s" % sha_path)
    if args.notes_out:
        print("[OK] 說明檔: %s" % args.notes_out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
