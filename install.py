# -*- coding: utf-8 -*-
"""
Antigravity 外掛包安裝器 v2.0.1（對話上下文檢視器與 Token 用量看板 + 選用 Agy Powertools）
=====================================================================================
Google Antigravity 官方已內建介面翻譯，v2.0.0 起移除本外掛自帶的翻譯引擎與詞典，
改為專注整合：
- 對話上下文檢視器與 Token 用量看板（antigravity-context-viewer，面板繁體中文）
- 選用的 Agy Powertools（原生外掛，預設不安裝）

從 v1.x 升級時，安裝器會自動清除 app.asar 內殘留的舊版中文化補丁（優先使用同版本
官方原版備份還原基底，否則原位精準剝除 AG_ZH 標記塊）。

用法：
    python install.py                       # 安裝上下文看板（含冒煙測試）
    python install.py --install-viewer      # 安裝上下文看板並啟動（並開啟偏好）
    python install.py --remove-viewer       # 移除上下文看板（還原官方原版並關閉偏好）
    python install.py --auto                # 智慧模式：需要時修復並啟動
    python install.py --auto-silent         # 需要時修復，不啟動（供開機任務用）
    python install.py --launch              # 安裝後啟動客戶端
    python install.py --no-smoke            # 跳過冒煙測試（不推薦）
    python install.py --restore             # 還原官方原版（校驗版本）
    python install.py --force               # 還原時允許使用版本不匹配的備份（不推薦）
    python install.py --status              # 檢視狀態
    python install.py --install-task        # 註冊登入時自動修復任務
    python install.py --remove-task         # 移除登入時自動修復任務
    python install.py --create-shortcut     # 建立桌面捷徑
    python install.py --install-powertools  # 安裝選用的 Agy Powertools
    python install.py --remove-powertools   # 解除安裝 Agy Powertools
    python install.py --asar PATH           # 手動指定 app.asar 路徑
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import asar  # noqa: E402

TOOLKIT_VERSION = "2.0.1"
UNPACK_PATTERNS = ["**/node_modules/chrome-devtools-mcp/**"]

# 舊版 v1.x 中文化補丁偵測與原位清除標記
ENGINE_START_MARKER = "(function() {\n  const dictionary = {"
BLOCK_BEGIN_PREFIX = "// ===== AG_ZH_BEGIN:"
BLOCK_PAIR_RE = re.compile(
    r"\n?// ===== AG_ZH_BEGIN:[^\n]+ =====[\s\S]*?// ===== AG_ZH_END:[^\n]+ =====\n?"
)
LEGACY_MARKERS = [
    "// ===== Antigravity Chinese Translation Injection v3-full =====",
    "// ===== Antigravity Chinese Translation Injection v2-extra =====",
    "// ===== Antigravity Chinese Translation Injection v4-appendonly =====",
    "const menuTranslationMap = {",
]
LEGACY_MENU_CALL = "if (typeof translateMenu === 'function') { menu.items.forEach(translateMenu); } "
LEGACY_LOADING_RE = re.compile(r'\n?[ \t]*<div class="text">[^<]*</div> <!-- AG_ZH_LOADING -->')
LEGACY_ZH_NEEDLES = [
    b"Antigravity Chinese Translation Injection",
    b"AG_ZH_BEGIN:engine",
    b"AG_ZH_BEGIN:menu",
    b"AG_ZH_BEGIN:dialog",
    b"Antigravity-ZH",
    b"AG_ZH_LOADING",
]

# 保留 ~/.antigravity-zh 目錄與登錄檔鍵名，確保與 v1.x 既有備份、偏好與啟動項相容
USER_DIR = os.path.join(os.path.expanduser("~"), ".antigravity-zh")
BACKUP_DIR = os.path.join(USER_DIR, "backup")
BACKUP_ASAR = os.path.join(BACKUP_DIR, "app.asar.orig")
BACKUP_META = os.path.join(BACKUP_DIR, "meta.json")
STATE_FILE = os.path.join(USER_DIR, "state.json")
PREFS_FILE = os.path.join(USER_DIR, "prefs.json")

# 對話上下文檢視器與 Token 用量看板（elvisc06/antigravity-context-viewer，MIT）
VIEWER_DIR = os.path.join(HERE, "context-viewer")
VIEWER_CLI = os.path.join(VIEWER_DIR, "cli.js")
VIEWER_LANG_JS = os.path.join(HERE, "tools", "viewer_panel_lang.js")
VIEWER_GUARD_JS = os.path.join(HERE, "tools", "viewer_host_guard.js")
VIEWER_ASAR_MARK = "dist/meter-main.js"  # 看板注入後 asar 內才會出現的檔案
NODE_MIN_VERSION = (22, 4)

# Agy Powertools（WhiteBr1ck/agy-powertools，MIT）：選用的 Antigravity 原生外掛，預設不安裝
POWERTOOLS_DIR = os.path.join(HERE, "powertools")
POWERTOOLS_LANG_JS = os.path.join(HERE, "tools", "powertools_lang.mjs")
POWERTOOLS_HOME = os.path.join(os.path.expanduser("~"), ".gemini", "config", "plugins", "agy-powertools")
POWERTOOLS_RECEIPT = os.path.join(POWERTOOLS_HOME, ".agy-install.json")
POWERTOOLS_SETTINGS = os.path.join(os.path.expanduser("~"), ".gemini", "antigravity", "plugin_data",
                                   "agy-powertools", "settings.json")
# Antigravity 會在外掛移除後清掉它的 plugin_data，所以移除前另存一份，重新安裝時還原
POWERTOOLS_SETTINGS_BACKUP = os.path.join(USER_DIR, "powertools-settings.json")
POWERTOOLS_NODE_MIN = (22, 13)
DEBUG_PORT_FLAG = "--remote-debugging-port=0"  # Powertools 透過本機除錯連接埠掛載介面
LOG_DIR = os.path.join(USER_DIR, "logs")
TASK_NAME = "AntigravityZhAutoRepair"
APP_EXE_NAMES = ["Antigravity.exe"]
# 登入時自動修復：寫 HKCU Run 登錄檔項（無需管理員權限；
# 啟動資料夾裡的 .bat 會被安全軟體攔截，登錄檔 Run 更穩）
REG_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
REG_VALUE_NAME = "AntigravityZhAutoRepair"
# 舊方案殘留（v1.5.0 早期測試用），清理用
LEGACY_STARTUP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")),
                                  "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
LEGACY_STARTUP_FILE = os.path.join(LEGACY_STARTUP_DIR, "AntigravityZhAutoRepair.bat")

_LOG_PATH = None


def toolkit_version():
    try:
        with open(os.path.join(HERE, "VERSION"), "r", encoding="utf-8") as f:
            return f.read().strip() or TOOLKIT_VERSION
    except Exception:
        return TOOLKIT_VERSION


def setup_log():
    global _LOG_PATH
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        _LOG_PATH = os.path.join(LOG_DIR, "install-%s.log" % time.strftime("%Y%m%d-%H%M%S"))
        with open(_LOG_PATH, "w", encoding="utf-8") as f:
            f.write("Antigravity 外掛包安裝器 v%s\n" % toolkit_version())
            f.write("time: %s\nplatform: %s\npython: %s\n\n" % (
                time.strftime("%Y-%m-%d %H:%M:%S"), sys.platform, sys.version.replace("\n", " ")))
    except Exception:
        _LOG_PATH = None


def say(msg=""):
    print(msg)
    if _LOG_PATH:
        try:
            with open(_LOG_PATH, "a", encoding="utf-8") as f:
                f.write(str(msg) + "\n")
        except Exception:
            pass


def die(msg, code=1):
    say("")
    say("[ERR] " + msg)
    if _LOG_PATH:
        say("[i] 詳細日誌: " + _LOG_PATH)
    sys.exit(code)


def read_text(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(path, content):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- 平臺與路徑
def detect_paths(asar_path=None):
    if asar_path:
        if not os.path.exists(asar_path):
            die("指定的 app.asar 不存在: %s" % asar_path)
        return os.path.abspath(asar_path), os.path.dirname(os.path.abspath(asar_path))

    candidates = []
    if sys.platform == "darwin":
        candidates = [
            "/Applications/Antigravity.app/Contents/Resources/app.asar",
            os.path.expanduser("~/Applications/Antigravity.app/Contents/Resources/app.asar"),
        ]
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            os.path.join(base, "Programs", "Antigravity", "resources", "app.asar"),
            os.path.join(os.environ.get("ProgramFiles", "C:\\Program Files"), "Antigravity", "resources", "app.asar"),
        ]
    elif sys.platform.startswith("linux"):
        candidates = [
            "/opt/Antigravity/resources/app.asar",
            os.path.expanduser("~/.local/share/Antigravity/resources/app.asar"),
        ]
    for c in candidates:
        if c and os.path.exists(c):
            return c, os.path.dirname(c)
    die("未找到 Antigravity app.asar。\n"
        "      macOS: /Applications/Antigravity.app\n"
        "      Windows: %%LOCALAPPDATA%%\\Programs\\Antigravity\n"
        "      或使用 --asar 手動指定路徑。")


def app_exe_path(resources_dir=None):
    if sys.platform == "darwin":
        if resources_dir:
            return os.path.dirname(os.path.dirname(resources_dir))
        return "/Applications/Antigravity.app"
    if sys.platform.startswith("linux"):
        return "/opt/Antigravity/Antigravity"
    if resources_dir:
        app_root = os.path.dirname(resources_dir)
        exe = os.path.join(app_root, "Antigravity.exe")
        if os.path.exists(exe):
            return exe
    for base in (os.environ.get("LOCALAPPDATA", ""),
                 os.environ.get("ProgramFiles", ""),
                 os.environ.get("ProgramFiles(x86)", "")):
        if not base:
            continue
        exe = os.path.join(base, "Programs", "Antigravity", "Antigravity.exe")
        if not os.path.exists(exe):
            exe = os.path.join(base, "Antigravity", "Antigravity.exe")
        if os.path.exists(exe):
            return exe
    return None


def _macos_proc_pattern(exe=None):
    if exe and exe.endswith(".app"):
        return os.path.basename(exe) + "/Contents/MacOS"
    return "Antigravity.app/Contents/MacOS"


def is_app_running(exe=None):
    try:
        if sys.platform == "darwin":
            r = subprocess.run(["pgrep", "-f", _macos_proc_pattern(exe)], capture_output=True)
            return r.returncode == 0
        if sys.platform == "win32":
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Antigravity.exe"],
                               capture_output=True, text=True, encoding="utf-8", errors="ignore")
            return "Antigravity.exe" in (r.stdout or "")
        r = subprocess.run(["pgrep", "-x", "Antigravity"], capture_output=True)
        return r.returncode == 0
    except Exception:
        return False


def kill_app(wait_seconds=20, exe=None):
    if not is_app_running(exe):
        return True
    say("[*] 正在關閉 Antigravity ...")
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/IM", "Antigravity.exe", "/F", "/T"],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
        elif sys.platform == "darwin":
            subprocess.run(["pkill", "-f", _macos_proc_pattern(exe)], capture_output=True)
        else:
            subprocess.run(["pkill", "-x", "Antigravity"], capture_output=True)
    except Exception:
        pass
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if not is_app_running(exe):
            time.sleep(1.0)  # 留時間給系統釋放檔案控制代碼
            return True
        time.sleep(0.5)
    return not is_app_running(exe)


def check_macos_asar_integrity_fuse(app_path):
    """檢查 macOS 客戶端 Electron Fuse 是否啟用了 EnableEmbeddedAsarIntegrityValidation。
    返回: 'ENABLED' / 'DISABLED' / 'UNKNOWN'。
    """
    if sys.platform != "darwin" or not app_path:
        return "UNKNOWN"
    fw_bin = os.path.join(
        app_path, "Contents", "Frameworks",
        "Electron Framework.framework", "Versions", "A", "Electron Framework",
    )
    if not os.path.exists(fw_bin):
        return "UNKNOWN"
    sentinel = b"dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX"
    try:
        with open(fw_bin, "rb") as f:
            data = f.read()
        idx = data.find(sentinel)
        if idx < 0:
            return "UNKNOWN"
        length = data[idx + len(sentinel) + 1]
        fuses = data[idx + len(sentinel) + 2 : idx + len(sentinel) + 2 + length]
        if len(fuses) > 4:
            return {0x30: "DISABLED", 0x31: "ENABLED", 0x72: "REMOVED"}.get(fuses[4], "UNKNOWN")
    except Exception:
        pass
    return "UNKNOWN"


def codesign_macos(app_path):
    """macOS 清除隔離屬性並執行 ad-hoc 重簽名 + 嚴格校驗，解決修改 app.asar 後簽名失效問題。"""
    if sys.platform != "darwin":
        return True, "非 macOS 跳過"
    if not app_path or not os.path.isdir(app_path) or not app_path.endswith(".app"):
        return True, "非 .app 包跳過"
    try:
        subprocess.run(["xattr", "-dr", "com.apple.quarantine", app_path],
                       capture_output=True, text=True)
    except Exception:
        pass
    try:
        say("[*] macOS 正在執行 ad-hoc 重簽名: %s" % app_path)
        r = subprocess.run(["codesign", "--force", "--deep", "--sign", "-", app_path],
                           capture_output=True, text=True)
        if r.returncode != 0:
            err = (r.stderr or r.stdout or "").strip()[:300]
            say("[!] macOS 重簽名失敗: %s" % err)
            return False, err or "codesign 返回非零退出碼"
        v = subprocess.run(["codesign", "--verify", "--deep", "--strict", app_path],
                           capture_output=True, text=True)
        if v.returncode != 0:
            err = (v.stderr or v.stdout or "").strip()[:300]
            say("[!] macOS 簽名校驗未通過: %s" % err)
            return False, err or "codesign --verify 失敗"
        say("[OK] macOS ad-hoc 重簽名與校驗通過")
        return True, "ok"
    except FileNotFoundError:
        say("[!] 未找到 codesign 命令，跳過重簽名（若啟動提示「應用已損壞」，請手動執行 codesign）")
        return True, "codesign 未找到"
    except Exception as e:
        say("[!] macOS 重簽名異常: %s" % e)
        return False, str(e)


def start_app(exe):
    if not exe:
        return False
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", "-a", exe], close_fds=True)
            return True
        env = os.environ.copy()
        for k in ("ELECTRON_RUN_AS_NODE", "NODE_USE_ENV_PROXY", "ELECTRON_NO_ATTACH_CONSOLE"):
            env.pop(k, None)
        flags = 0
        if sys.platform == "win32":
            flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        cmd = [exe]
        if powertools_installed_version():
            # 已安裝 Powertools：和它改過的捷徑一樣帶上除錯連接埠參數，介面增強才會掛上
            cmd.append(DEBUG_PORT_FLAG)
        subprocess.Popen(cmd, env=env, close_fds=True, creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception as e:
        say("[!] 啟動客戶端失敗: %s" % e)
        return False


def app_log_path():
    if sys.platform == "win32":
        return os.path.join(os.environ.get("APPDATA", ""), "Antigravity", "logs", "main.log")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Antigravity/logs/main.log")
    return os.path.expanduser("~/.config/Antigravity/logs/main.log")


def _read_from_offset(path, offset):
    try:
        if not os.path.exists(path):
            return ""
        size = os.path.getsize(path)
        if size <= offset:
            return ""
        with open(path, "rb") as f:
            f.seek(offset)
            return f.read().decode("utf-8", "ignore")
    except Exception:
        return ""


def smoke_test(exe, timeout=60):
    """真啟動一次客戶端，確認能正常起來。返回 (ok, reason)。成功時客戶端保持執行。"""
    if sys.platform != "win32":
        return True, "非 Windows 平臺跳過冒煙測試"
    if not exe:
        return False, "找不到 Antigravity.exe"
    log = app_log_path()
    try:
        offset = os.path.getsize(log) if os.path.exists(log) else 0
    except Exception:
        offset = 0
    say("[*] 冒煙測試：啟動客戶端驗證（最多 %d 秒）..." % timeout)
    if not start_app(exe):
        return False, "啟動失敗"
    deadline = time.time() + timeout
    seen_start = False
    stable_since = None
    while time.time() < deadline:
        if not is_app_running():
            return False, "客戶端程序啟動後退出"
        if not seen_start:
            chunk = _read_from_offset(log, offset)
            if "Starting app (v" in chunk:
                seen_start = True
                stable_since = time.time()
        if seen_start and stable_since and (time.time() - stable_since) >= 6:
            if is_app_running():
                return True, "客戶端已正常啟動"
            return False, "客戶端啟動後又退出"
        time.sleep(1.0)
    if seen_start:
        return False, "客戶端啟動後不穩定"
    return False, "等待超時（未看到啟動日誌）"


# ---------------------------------------------------------------- 舊版 v1.x 翻譯補丁偵測與清理
def has_legacy_zh_patch(path):
    """判斷 asar 是否含舊版 v1.x（任意歷史版本）翻譯補丁。"""
    try:
        with open(path, "rb") as f:
            tail = b""
            while True:
                chunk = f.read(1 << 20)
                if not chunk:
                    return False
                buf = tail + chunk
                for n in LEGACY_ZH_NEEDLES:
                    if n in buf:
                        return True
                tail = buf[-64:]
    except OSError:
        return False


def _truncate_tail(content, markers):
    idx = -1
    for m in markers:
        if not m:
            continue
        i = content.find(m)
        if i >= 0 and (idx < 0 or i < idx):
            idx = i
    if idx >= 0:
        content = content[:idx]
    return content.rstrip() + "\n"


def _strip_legacy_blocks(path, engine=False):
    """移除檔案中舊版 v1.x 翻譯補丁塊（優先以成對標記精準移除，避免誤刪後續外掛）。"""
    if not os.path.exists(path):
        return False
    orig = read_text(path)
    content = orig.replace(LEGACY_MENU_CALL, "")
    content = BLOCK_PAIR_RE.sub("\n", content)
    markers = [BLOCK_BEGIN_PREFIX] + LEGACY_MARKERS
    if engine:
        markers = markers + [ENGINE_START_MARKER]
    if any(m and m in content for m in markers):
        content = _truncate_tail(content, markers)
    if content != orig:
        write_text(path, content)
        return True
    return False


def original_unpacked_set(asar_path):
    """讀取原 asar 中被標記為 unpacked 的檔案集合（唯讀頭，很快）。"""
    try:
        return set(rel for rel, size, unp in asar.list_files(asar_path) if unp)
    except Exception:
        return set()


def extract_and_prepare(asar_path):
    tmp = tempfile.mkdtemp(prefix="agy_pkg_")
    try:
        asar.extract(asar_path, tmp)
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        die("解包 app.asar 失敗: %s" % e)
    return tmp


def verify_clean_asar(path, tmp_dir, expected_unpacked=None):
    """校驗清理後的 asar 結構完整且無舊版翻譯標記殘留。"""
    try:
        files = asar.list_files(path)
    except Exception as e:
        return False, "重建的 app.asar 無法讀取: %s" % e
    expected = 0
    for root, dirs, fs in os.walk(tmp_dir):
        expected += len(fs)
    if len(files) != expected:
        return False, "檔案數量不一致（期望 %d，實際 %d）" % (expected, len(files))
    names = set(rel for rel, size, unp in files)
    if expected_unpacked:
        got_unpacked = set(rel for rel, size, unp in files if unp)
        if got_unpacked != expected_unpacked:
            return False, "unpacked 檔案集合不一致（期望 %d，實際 %d）" % (
                len(expected_unpacked), len(got_unpacked))
    try:
        pkg = asar.read_json(path, "package.json")
    except Exception as e:
        return False, "讀取 package.json 失敗: %s" % e
    main_rel = str(pkg.get("main") or "").replace("\\", "/").lstrip("./")
    if main_rel and main_rel not in names:
        return False, "入口檔案不存在: %s" % main_rel
    if has_legacy_zh_patch(path):
        return False, "清理後仍殘留舊版中文化補丁標記"
    return True, "ok"


def strip_legacy_zh_from_asar(asar_path):
    """無可用官方原版備份時，原位剝除 app.asar 內的舊版 v1.x 中文化補丁。"""
    unpacked_set = original_unpacked_set(asar_path)
    tmp = extract_and_prepare(asar_path)
    build_dir = tempfile.mkdtemp(prefix="agy_clean_out_")
    try:
        changed = []
        for rel, is_engine in (
            ("dist/preload.js", True),
            ("dist/ideInstall/wizardPreload.js", True),
            ("dist/menu.js", False),
            ("dist/main.js", False),
        ):
            target = os.path.join(tmp, *rel.split("/"))
            if _strip_legacy_blocks(target, engine=is_engine):
                changed.append(rel)

        loading_js = os.path.join(tmp, "dist", "loadingOverlay.js")
        if os.path.exists(loading_js):
            content = read_text(loading_js)
            if "AG_ZH_LOADING" in content:
                cleaned = LEGACY_LOADING_RE.sub("", content)
                if cleaned != content:
                    write_text(loading_js, cleaned)
                    changed.append("dist/loadingOverlay.js")

        new_asar = os.path.join(build_dir, "app.asar")
        asar.pack(tmp, new_asar, UNPACK_PATTERNS, exact_unpack=unpacked_set)
        if not os.path.exists(new_asar) or os.path.getsize(new_asar) == 0:
            raise RuntimeError("清理舊版翻譯後的打包結果為空")
        ok, reason = verify_clean_asar(new_asar, tmp, expected_unpacked=unpacked_set)
        if not ok:
            raise RuntimeError("清理舊版翻譯後的 app.asar 校驗失敗：%s" % reason)

        # 僅改動 dist/*.js，不動既有 app.asar.unpacked
        stage = asar_path + ".agzh_clean"
        shutil.copy2(new_asar, stage)
        try:
            os.replace(stage, asar_path)
        finally:
            if os.path.exists(stage):
                os.remove(stage)
        if changed:
            say("[OK] 已原位清除舊版中文化補丁：%s" % "、".join(changed))
        else:
            say("[i] 未找到可剝除的舊版標記塊")
        return changed
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(build_dir, ignore_errors=True)


# ---------------------------------------------------------------- 備份、快照與狀態
def save_persistent_backup(asar_path, app_version=""):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    shutil.copy2(asar_path, BACKUP_ASAR)
    meta = {
        "app_version": app_version,
        "toolkit_version": toolkit_version(),
        "size": os.path.getsize(asar_path),
        "sha256": sha256(asar_path),
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(BACKUP_META, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def read_meta():
    try:
        with open(BACKUP_META, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def safe_asar_version(path):
    try:
        return asar.read_json(path, "package.json").get("version", "") or ""
    except Exception:
        return ""


def find_clean_backup(asar_path, cur_version):
    """尋找與目前客戶端版本一致且不含舊版中文化與看板的官方原版備份。"""
    if not cur_version:
        return None
    for path in (asar_path + ".bak", BACKUP_ASAR):
        if not os.path.exists(path):
            continue
        if has_legacy_zh_patch(path) or viewer_in_asar(path):
            continue
        if safe_asar_version(path) == cur_version:
            return path
    return None


def ensure_backup(asar_path, app_version):
    bak = asar_path + ".bak"
    if has_legacy_zh_patch(asar_path) or viewer_in_asar(asar_path):
        usable = [p for p in (bak, BACKUP_ASAR)
                  if os.path.exists(p) and not has_legacy_zh_patch(p) and not viewer_in_asar(p)]
        if not usable:
            say("[!] 目前的 app.asar 已含舊版補丁或上下文看板，且兩處皆無可用的官方原版備份。")
            say("    不覆寫備份；若日後需要還原官方原版，建議在 Antigravity 執行「修復 / 重新安裝」。")
        else:
            say("[*] 目前的 app.asar 已含修改，保留既有官方原版備份。")
        return read_meta()
    if not os.path.exists(bak):
        shutil.copy2(asar_path, bak)
        say("[OK] 已備份官方原版 -> %s" % bak)
    elif os.path.getmtime(asar_path) > os.path.getmtime(bak):
        shutil.copy2(asar_path, bak)
        say("[OK] 檢測到官方版本已更新，已重新整理備份 -> %s" % bak)
    else:
        say("[*] 已有官方原版備份，直接使用")
    try:
        meta = save_persistent_backup(asar_path, app_version)
        say("[OK] 官方原版已另存：%s（版本 %s）" % (BACKUP_ASAR, app_version or "未知"))
        return meta
    except Exception as e:
        say("[!] 持久備份失敗（不影響安裝）: %s" % e)
    return read_meta()


def begin_rollback_snapshot(asar_path):
    keep_asar = asar_path + ".agzh_keep.asar"
    if os.path.exists(keep_asar):
        os.remove(keep_asar)
    shutil.copy2(asar_path, keep_asar)
    return {"keep_asar": keep_asar}


def finalize_swap(state):
    if not state:
        return
    try:
        if state.get("keep_asar") and os.path.exists(state["keep_asar"]):
            os.remove(state["keep_asar"])
    except Exception:
        pass


def rollback_swap(asar_path, state):
    keep_asar = state.get("keep_asar") if state else None
    if not keep_asar or not os.path.exists(keep_asar):
        return False
    stage = asar_path + ".agzh_restore"
    shutil.copy2(keep_asar, stage)
    try:
        os.replace(stage, asar_path)
    finally:
        if os.path.exists(stage):
            os.remove(stage)
    if os.path.exists(keep_asar):
        os.remove(keep_asar)
    return True


def load_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(app_version, viewer_version, asar_sha):
    data = {
        "app_version": app_version,
        "viewer_version": viewer_version,
        "injected_sha256": asar_sha,
        "injected_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "toolkit_version": toolkit_version(),
    }
    os.makedirs(USER_DIR, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- 上下文看板
def load_prefs():
    try:
        with open(PREFS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_prefs(**kw):
    prefs = load_prefs()
    prefs.update(kw)
    os.makedirs(USER_DIR, exist_ok=True)
    with open(PREFS_FILE, "w", encoding="utf-8") as f:
        json.dump(prefs, f, ensure_ascii=False, indent=2)


def viewer_bundled():
    return os.path.isfile(VIEWER_CLI)


def viewer_bundled_version():
    try:
        with open(os.path.join(VIEWER_DIR, "package.json"), "r", encoding="utf-8") as f:
            return json.load(f).get("version") or ""
    except Exception:
        return ""


def viewer_in_asar(path):
    try:
        # asar.list_files 回傳 (相對路徑, 大小, 是否 unpacked)
        return any(entry[0] == VIEWER_ASAR_MARK for entry in asar.list_files(path))
    except Exception:
        return False


def _node_version(cmd, env):
    try:
        r = subprocess.run(cmd + ["-p", "process.versions.node"], capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=90, env=env,
                           stdin=subprocess.DEVNULL)
        lines = (r.stdout or "").strip().splitlines()
        v = lines[-1].strip() if (r.returncode == 0 and lines) else ""
        return v, tuple(int(x) for x in v.split(".")[:2])
    except Exception:
        return "", ()


def find_node_runtime(exe, min_version=NODE_MIN_VERSION):
    """找符合最低版本的 Node.js：優先系統 node，其次用 Antigravity 內建的 Electron（ELECTRON_RUN_AS_NODE）。"""
    base_env = os.environ.copy()
    base_env.pop("ELECTRON_RUN_AS_NODE", None)
    candidates = []
    forced = os.environ.get("AGZH_VIEWER_NODE", "").strip()
    node = shutil.which("node")
    if node and forced.lower() != "antigravity":
        candidates.append(([node], base_env, "Node.js"))
    electron = exe
    if exe and exe.endswith(".app"):
        electron = os.path.join(exe, "Contents", "MacOS", "Antigravity")
    if electron and os.path.isfile(electron):
        env = dict(base_env, ELECTRON_RUN_AS_NODE="1")
        candidates.append(([electron], env, "Antigravity 內建 Node"))
    for cmd, env, label in candidates:
        v, parts = _node_version(cmd, env)
        if parts and parts >= min_version:
            return cmd, env, "%s %s" % (label, v)
    return None


def _run_logged(cmd, env, cwd, timeout):
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    if _LOG_PATH:
        try:
            with open(_LOG_PATH, "a", encoding="utf-8") as f:
                f.write("---- %s (exit %d)\n%s\n----\n" % (" ".join(cmd[-4:]), r.returncode, out))
        except Exception:
            pass
    return r.returncode, out


def install_viewer(asar_path, exe, rt=None, force_mac_asar=False):
    """在客戶端關閉時把看板寫進 app.asar（--disk-only，不碰執行中的視窗）。"""
    if rt is None:
        rt = find_node_runtime(exe)
    if not rt:
        say("[!] 找不到 Node.js 22.4 以上的執行環境，無法安裝上下文看板。")
        return False
    cmd, env, label = rt
    viewer_env = dict(env)
    if os.environ.get("AGZH_ALLOW_HOST_GUARD") != "1":
        viewer_env["AG_HOST_GUARD_DISABLED"] = "1"
        if os.path.isfile(VIEWER_GUARD_JS):
            try:
                code, out = _run_logged(cmd + [VIEWER_GUARD_JS], viewer_env, HERE, 60)
                last = out.strip().splitlines()[-1] if out.strip() else ""
                if code == 0 and last.startswith("disabled"):
                    say("[OK] 已停用看板內建背景守護（改由本外掛包控制更新修復，避免觸發防毒行為攔截）")
                    if "removed_vbs" in last:
                        say("[OK] 已清除殘留的 host-guard-launcher.vbs")
                else:
                    say("[!] 停用看板內建背景守護未完成（繼續安裝）: %s" % last)
            except Exception as e:
                say("[!] 停用看板內建背景守護未完成（繼續安裝）: %s" % e)
    say("[*] 安裝對話上下文檢視器與 Token 用量看板（%s）..." % label)
    cli_args = cmd + [VIEWER_CLI, "install", "--path", asar_path, "--disk-only"]
    if force_mac_asar:
        cli_args.append("--force-mac-asar")
    try:
        code, out = _run_logged(cli_args, viewer_env, VIEWER_DIR, 900)
    except Exception as e:
        say("[!] 上下文看板安裝程序執行失敗: %s" % e)
        return False
    if code != 0 or not viewer_in_asar(asar_path):
        say("[!] 上下文看板安裝失敗（代碼 %d）。最後幾行輸出：" % code)
        for line in out.splitlines()[-8:]:
            say("    " + line)
        return False
    say("[OK] 上下文看板已寫入 app.asar")
    try:
        code, out = _run_logged(cmd + [VIEWER_LANG_JS, "zh-TW"], viewer_env, HERE, 120)
        last = out.strip().splitlines()[-1] if out.strip() else ""
        if last.startswith("set:"):
            say("[OK] 看板面板語言設為繁體中文")
        elif last.startswith("kept:"):
            say("[i] 保留看板面板語言設定：%s" % last[5:])
        else:
            say("[!] 看板面板語言設定未完成（可在看板內自行切換）: %s" % last)
    except Exception as e:
        say("[!] 看板面板語言設定未完成（可在看板內自行切換）: %s" % e)
    return True


# ---------------------------------------------------------------- Agy Powertools（選用）
def _version_tuple(v):
    try:
        return tuple(int(x) for x in str(v).strip().lstrip("v").split(".")[:3])
    except Exception:
        return ()


def powertools_bundled_version():
    try:
        with open(os.path.join(POWERTOOLS_DIR, "package.json"), "r", encoding="utf-8") as f:
            return json.load(f).get("version") or ""
    except Exception:
        return ""


def powertools_installed_version():
    try:
        with open(POWERTOOLS_RECEIPT, "r", encoding="utf-8") as f:
            return json.load(f).get("version") or ""
    except Exception:
        return ""


def _restart_client(exe):
    """關閉並重新開啟客戶端，讓 Powertools 的除錯連接埠參數生效 / 失效。"""
    if not exe:
        return
    if is_app_running(exe):
        say("[*] 重新啟動 Antigravity ...")
        if not kill_app(exe=exe):
            say("[!] 無法關閉 Antigravity，請手動完全退出後重新開啟。")
            return
    if start_app(exe):
        say("[OK] 已啟動 Antigravity%s。" % ("（帶除錯連接埠，Powertools 介面增強會掛上）"
                                       if powertools_installed_version() else ""))


def cmd_install_powertools(args):
    bundled = powertools_bundled_version()
    if not bundled or not os.path.isfile(os.path.join(POWERTOOLS_DIR, "scripts", "install.mjs")):
        die("外掛包內沒有 powertools 資料夾，無法安裝 Agy Powertools。")
    _, resources_dir = detect_paths(args.asar)
    exe = app_exe_path(resources_dir)
    rt = find_node_runtime(exe, POWERTOOLS_NODE_MIN)
    if not rt:
        die("找不到 Node.js 22.13 以上的執行環境（系統 Node 或 Antigravity 內建 Node），無法安裝 Powertools。")
    cmd, env, label = rt
    installed = powertools_installed_version()
    if installed and _version_tuple(installed) > _version_tuple(bundled):
        say("[i] 已安裝較新的 Powertools v%s（外掛包內為 v%s），保留現有版本。" % (installed, bundled))
    else:
        say("[*] 安裝 Agy Powertools v%s（%s）..." % (bundled, label))
        code, out = _run_logged(cmd + [os.path.join(POWERTOOLS_DIR, "scripts", "install.mjs")],
                                env, POWERTOOLS_DIR, 600)
        if code != 0 or powertools_installed_version() != bundled:
            for line in out.splitlines()[-8:]:
                say("    " + line)
            die("Powertools 安裝失敗（代碼 %d）。上下文看板不受影響。" % code, 2)
        say("[OK] Powertools v%s 已安裝到 %s" % (bundled, POWERTOOLS_HOME))
    if not os.path.exists(POWERTOOLS_SETTINGS) and os.path.isfile(POWERTOOLS_SETTINGS_BACKUP):
        try:
            os.makedirs(os.path.dirname(POWERTOOLS_SETTINGS), exist_ok=True)
            shutil.copy2(POWERTOOLS_SETTINGS_BACKUP, POWERTOOLS_SETTINGS)
            say("[OK] 已還原上次移除前的 Powertools 設定")
        except Exception as e:
            say("[!] 還原 Powertools 設定失敗（改用預設）: %s" % e)
    try:
        code, out = _run_logged(cmd + [POWERTOOLS_LANG_JS, "zh-TW"], env, HERE, 120)
        last = out.strip().splitlines()[-1] if out.strip() else ""
        if last.startswith("set:"):
            say("[OK] Powertools 介面語言設為繁體中文")
        elif last == "kept":
            say("[i] 保留 Powertools 現有設定（語言可在 Powertools → 設定 中切換）")
        else:
            say("[!] Powertools 語言設定未完成（可在 Powertools → 設定 中切換）: %s" % last)
    except Exception as e:
        say("[!] Powertools 語言設定未完成（可在 Powertools → 設定 中切換）: %s" % e)
    save_prefs(powertools=True)
    _restart_client(exe)
    say("")
    say("[DONE] Agy Powertools 已啟用：左側邊欄會出現「Powertools」。")
    say("[i] Antigravity 的捷徑已加上 %s，從捷徑開啟時介面增強會自動掛上。" % DEBUG_PORT_FLAG)
    say("[i] Powertools 仍內建原生介面翻譯；若只想使用官方翻譯，可在 Powertools → 設定 中切換語言。")
    return 0


def cmd_remove_powertools(args):
    _, resources_dir = detect_paths(args.asar)
    exe = app_exe_path(resources_dir)
    save_prefs(powertools=False)
    if not powertools_installed_version():
        say("[OK] 目前沒有安裝 Agy Powertools。")
        return 0
    rt = find_node_runtime(exe, POWERTOOLS_NODE_MIN)
    if not rt:
        die("找不到 Node.js 22.13 以上的執行環境，無法執行 Powertools 解除安裝程式。")
    cmd, env, label = rt
    if os.path.isfile(POWERTOOLS_SETTINGS):
        try:
            os.makedirs(USER_DIR, exist_ok=True)
            shutil.copy2(POWERTOOLS_SETTINGS, POWERTOOLS_SETTINGS_BACKUP)
            say("[OK] 已備份 Powertools 設定（重新安裝時會還原）：%s" % POWERTOOLS_SETTINGS_BACKUP)
        except Exception as e:
            say("[!] 備份 Powertools 設定失敗: %s" % e)
    say("[*] 解除安裝 Agy Powertools ...")
    code, out = _run_logged(cmd + [os.path.join(POWERTOOLS_DIR, "scripts", "uninstall.mjs"), "--keep-settings"],
                            env, POWERTOOLS_DIR, 600)
    if code != 0 or powertools_installed_version():
        for line in out.splitlines()[-8:]:
            say("    " + line)
        die("Powertools 解除安裝失敗（代碼 %d）。" % code, 2)
    say("[OK] Powertools 已移除，Antigravity 捷徑已還原（不再帶除錯連接埠）。")
    _restart_client(exe)
    return 0


def has_installed_app(resources_dir):
    """判斷 asar 所在目錄是否是真實安裝目錄（旁邊有客戶端執行檔）。"""
    root = os.path.dirname(resources_dir)
    if sys.platform == "win32":
        return os.path.exists(os.path.join(root, "Antigravity.exe"))
    if sys.platform == "darwin":
        # macOS 結構為 <App>.app/Contents/Resources/app.asar，需向上兩級定位 .app 包
        app_bundle = os.path.dirname(root)
        return (os.path.isdir(app_bundle)
                and app_bundle.endswith(".app")
                and os.path.isdir(os.path.join(app_bundle, "Contents", "MacOS")))
    return os.path.exists(os.path.join(root, "Antigravity"))


# ---------------------------------------------------------------- 安裝主流程
def cmd_install(args, launch_after=None):
    if not viewer_bundled():
        die("外掛包內沒有 context-viewer 資料夾，無法安裝上下文看板。")
    asar_path, resources_dir = detect_paths(args.asar)
    installed_app = has_installed_app(resources_dir)
    offline = bool(args.asar) and not installed_app
    exe = app_exe_path(resources_dir) if installed_app else None
    say("[*] 使用 app.asar: %s" % asar_path)
    say("[*] 客戶端: %s" % (exe or "未找到（離線模式）"))

    if sys.platform == "darwin" and installed_app and exe:
        fuse_val = check_macos_asar_integrity_fuse(exe)
        if fuse_val == "ENABLED":
            die("檢測到當前 macOS 客戶端啟用了 Electron ASAR 完整性校驗（EnableEmbeddedAsarIntegrityValidation），"
                "修改 app.asar 將導致無法啟動，已中止（未改動任何檔案）。", 2)

    rt = find_node_runtime(exe)
    if not rt:
        die("找不到 Node.js 22.4 以上的執行環境（系統 Node 或 Antigravity 內建 Node），無法安裝上下文看板。", 1)

    if offline:
        say("[i] 離線模式（操作的是自訂 app.asar 副本，不關閉/不啟動已安裝客戶端）")
    elif is_app_running(exe):
        if not kill_app(exe=exe):
            die("Antigravity 正在執行且無法關閉，請手動完全退出後重試。")

    app_version = safe_asar_version(asar_path)
    say("[*] 客戶端版本: %s" % (app_version or "未知"))
    ensure_backup(asar_path, app_version)

    swap_state = begin_rollback_snapshot(asar_path)
    do_smoke = (not args.no_smoke) and sys.platform == "win32" and not offline
    macos_tmp_dir = None
    try:
        # ---- 升級自 v1.x：自動清除舊版中文化補丁 ----
        if has_legacy_zh_patch(asar_path):
            clean_bak = find_clean_backup(asar_path, app_version)
            if clean_bak:
                say("[*] 檢測到舊版中文化補丁，先用同版本官方原版備份還原基底 ...")
                stage = asar_path + ".agzh_base"
                shutil.copy2(clean_bak, stage)
                try:
                    os.replace(stage, asar_path)
                finally:
                    if os.path.exists(stage):
                        os.remove(stage)
                say("[OK] 已還原官方原版基底：%s" % clean_bak)
            else:
                say("[*] 檢測到舊版中文化補丁（無同版本官方備份），嘗試原位清除 ...")
                strip_legacy_zh_from_asar(asar_path)

        # ---- 安裝上下文看板 ----
        force_mac = (sys.platform == "darwin" and installed_app and not offline)
        viewer_ok = install_viewer(asar_path, exe, rt=rt, force_mac_asar=force_mac)
        if not viewer_ok:
            rollback_swap(asar_path, swap_state)
            swap_state = None
            die("上下文看板安裝失敗，已還原原本的 app.asar。", 2)

        say("[OK] SHA256: %s" % sha256(asar_path))

        # ---- 冒煙測試 ----
        if do_smoke:
            ok, reason = smoke_test(exe)
            if not ok:
                say("")
                say("[X] 冒煙測試失敗：%s" % reason)
                say("[*] 正在自動回滾原本的 app.asar ...")
                kill_app(15)
                if rollback_swap(asar_path, swap_state):
                    swap_state = None
                    say("[OK] 已自動還原原本的 app.asar")
                    if exe:
                        start_app(exe)
                        say("[i] 已重新啟動客戶端。")
                else:
                    say("[!] 自動回滾失敗！請執行「還原官方原版.bat」。")
                say("[i] 這說明當前客戶端版本與上下文看板不相容。請把日誌發給作者：")
                say("    " + (_LOG_PATH or "(無日誌)"))
                die("上下文看板未生效，已回滾，客戶端保持可用。", 3)
        else:
            if args.no_smoke:
                say("[!] 已跳過冒煙測試（--no-smoke）")
            elif offline:
                say("[i] 離線模式跳過冒煙測試")
            else:
                say("[i] 非 Windows 平臺跳過冒煙測試")

        macos_rollback_asar = None
        if sys.platform == "darwin" and installed_app and exe and swap_state.get("keep_asar"):
            macos_tmp_dir = tempfile.mkdtemp(prefix="agy_mac_rb_")
            macos_rollback_asar = os.path.join(macos_tmp_dir, "keep.asar")
            shutil.copy2(swap_state["keep_asar"], macos_rollback_asar)

        finalize_swap(swap_state)
        swap_state = None

        # ---- macOS ad-hoc 重簽名（必須在清理 .agzh_keep 臨時檔案之後，避免被封籤後又刪除導致校驗失敗）----
        if sys.platform == "darwin" and installed_app and exe:
            sign_ok, sign_reason = codesign_macos(exe)
            if not sign_ok:
                say("[*] macOS 重簽名失敗，正在回滾 app.asar ...")
                if macos_rollback_asar and os.path.exists(macos_rollback_asar):
                    stage_rb = asar_path + ".agzh_restore"
                    shutil.copy2(macos_rollback_asar, stage_rb)
                    os.replace(stage_rb, asar_path)
                    say("[OK] 已回滾 app.asar")
                die("macOS 重簽名失敗：%s" % sign_reason, 2)

        save_prefs(context_viewer=True)
        viewer_ver = viewer_bundled_version()
        save_state(app_version, viewer_ver, sha256(asar_path))
        if task_installed():
            try:
                write_autorepair_entry()
                say("[OK] 已重新整理開機自動修復項（指向當前安裝目錄）")
            except Exception as e:
                say("[!] 重新整理開機自動修復項失敗: %s" % e)
        say("")
        say("[DONE] 對話上下文檢視器與 Token 用量看板（v%s）已安裝，客戶端版本 %s。" % (
            viewer_ver or "?", app_version or "未知"))
    except SystemExit:
        raise
    except Exception as e:
        if swap_state:
            say("[!] 安裝過程出錯，正在回滾: %s" % e)
            rollback_swap(asar_path, swap_state)
            swap_state = None
        raise
    finally:
        if macos_tmp_dir:
            shutil.rmtree(macos_tmp_dir, ignore_errors=True)

    if offline:
        launch_after = False
    if launch_after is None:
        launch_after = args.launch or args.auto
    if launch_after or do_smoke:
        if is_app_running(exe):
            say("[i] 客戶端已在執行。")
        else:
            if start_app(exe):
                say("[OK] 已啟動 Antigravity。")
            else:
                say("[!] 未能自動啟動，請手動開啟 Antigravity。")
    say("[i] 日誌: %s" % (_LOG_PATH or "(無)"))
    return 0


# ---------------------------------------------------------------- 還原
def cmd_restore(args, final_msg=True):
    asar_path, resources_dir = detect_paths(args.asar)
    installed_app = has_installed_app(resources_dir)
    offline = bool(args.asar) and not installed_app
    exe = app_exe_path(resources_dir) if installed_app else None
    cur_legacy_zh = has_legacy_zh_patch(asar_path)
    cur_viewer = viewer_in_asar(asar_path)
    cur_version = safe_asar_version(asar_path)
    say("[*] 使用 app.asar: %s" % asar_path)
    parts = []
    if cur_viewer:
        parts.append("含上下文看板")
    if cur_legacy_zh:
        parts.append("含舊版中文化補丁")
    say("[*] 當前客戶端版本: %s，狀態: %s" % (cur_version or "未知", "、".join(parts) if parts else "官方原版"))

    if not cur_legacy_zh and not cur_viewer:
        say("[OK] 當前 app.asar 就是官方原版，無需還原。")
        return 0

    candidates = []
    for label, path in (("安裝目錄備份", asar_path + ".bak"), ("使用者目錄備份", BACKUP_ASAR)):
        if not os.path.exists(path):
            continue
        if has_legacy_zh_patch(path) or viewer_in_asar(path):
            say("[!] %s 不是官方原版（含舊版中文化或看板修改），忽略：%s" % (label, path))
            continue
        candidates.append((label, path, safe_asar_version(path)))
    if not candidates:
        say("[!] 找不到可用的官方原版備份。")
        say("    解決辦法（任選其一）：")
        say("      1. 若之前備份已被移除，在 Antigravity 裡執行「重新安裝 / 修復」恢復官方檔案；")
        say("      2. 恢復官方檔案後再雙擊「安裝上下文看板.bat」，會為當前版本重新生成官方備份。")
        die("沒有可用備份，未做任何改動。", 4)

    matching = [c for c in candidates if c[2] and c[2] == cur_version]
    chosen = None
    if matching:
        chosen = matching[0]
    else:
        detail = "，".join("%s=%s" % (c[0], c[2] or "未知") for c in candidates)
        if args.force:
            chosen = candidates[0]
            say("[!] 備份版本與當前客戶端不一致（當前 %s，%s），因 --force 強制使用「%s」。"
                % (cur_version or "未知", detail, chosen[0]))
        else:
            say("[X] 備份版本與當前客戶端不一致：當前 %s，%s" % (cur_version or "未知", detail))
            say("    舊版本的 app.asar 還原到新客戶端會導致客戶端打不開。")
            say("    建議：在 Antigravity 執行「重新安裝 / 修復」，或確認後加上 --force。")
            die("版本不匹配，已拒絕還原（可用 --force 強制，但不推薦）。", 4)

    if not offline and not kill_app(exe=exe):
        die("Antigravity 正在執行且無法關閉，請手動退出後重試。")
    say("[*] 正在用「%s」還原 ..." % chosen[0])
    stage = asar_path + ".agzh_restore"
    shutil.copy2(chosen[1], stage)
    try:
        os.replace(stage, asar_path)
    finally:
        if os.path.exists(stage):
            os.remove(stage)
    if sys.platform == "darwin" and installed_app and exe:
        codesign_macos(exe)
        say("[i] macOS 已重新整理 ad-hoc 簽名以保證應用可正常啟動；如需恢復 Google 官方簽名，重新安裝官方客戶端即可。")
    try:
        if os.path.exists(STATE_FILE):
            os.remove(STATE_FILE)
    except Exception:
        pass
    say("[OK] 已還原官方原版（SHA256: %s）" % sha256(asar_path))
    if final_msg:
        removed = "與".join(x for x in ("上下文看板" if cur_viewer else "", "舊版中文化補丁" if cur_legacy_zh else "") if x)
        say("[OK] %s已移除，已還原為官方原版，請手動啟動 Antigravity。" % (removed or "修改"))
    return 0


def cmd_install_viewer(args):
    if not viewer_bundled():
        die("外掛包內沒有 context-viewer 資料夾，無法安裝上下文看板。")
    save_prefs(context_viewer=True)
    say("[*] 安裝對話上下文檢視器與 Token 用量看板 ...")
    return cmd_install(args, launch_after=True)


def cmd_remove_viewer(args):
    """關閉看板偏好，還原官方原版 app.asar。"""
    save_prefs(context_viewer=False)
    asar_path, resources_dir = detect_paths(args.asar)
    installed_app = has_installed_app(resources_dir)
    offline = bool(args.asar) and not installed_app
    exe = app_exe_path(resources_dir) if installed_app else None
    if not viewer_in_asar(asar_path) and not has_legacy_zh_patch(asar_path):
        say("[OK] 目前沒有安裝上下文看板；之後的自動修復也不會再安裝看板。")
        return 0
    say("[*] 正在移除上下文看板並還原官方原版 ...")
    cmd_restore(args, final_msg=False)
    if viewer_in_asar(asar_path):
        die("找不到不含看板的官方原版備份，無法移除看板。請在 Antigravity 裡執行「修復 / 重新安裝」後，"
            "再雙擊「安裝上下文看板.bat」。", 4)
    say("[OK] 上下文看板已移除，已還原為官方原版。")
    if not offline and exe:
        if start_app(exe):
            say("[OK] 已啟動 Antigravity。")
        else:
            say("[!] 未能自動啟動，請手動開啟 Antigravity。")
    return 0


# ---------------------------------------------------------------- 狀態
def cmd_status(args):
    asar_path, resources_dir = detect_paths(args.asar)
    exe = app_exe_path(resources_dir)
    say("安裝器版本: %s" % toolkit_version())
    say("客戶端: %s" % (exe or "未找到"))
    say("asar 路徑: %s" % asar_path)
    if not os.path.exists(asar_path):
        say("狀態: app.asar 不存在")
        return 0
    legacy_zh = has_legacy_zh_patch(asar_path)
    has_viewer = viewer_in_asar(asar_path)
    cur_version = safe_asar_version(asar_path)
    say("客戶端版本: %s" % (cur_version or "未知"))
    say("大小: %d bytes" % os.path.getsize(asar_path))
    say("SHA256: %s" % sha256(asar_path))
    say("舊版中文化補丁: %s" % ("有（執行安裝或修復時會自動清除）" if legacy_zh else "無"))
    say("執行中: %s" % ("是" if is_app_running(exe) else "否"))
    if sys.platform == "darwin" and has_installed_app(resources_dir) and exe:
        say("ASAR 完整性校驗(Fuse): %s" % check_macos_asar_integrity_fuse(exe))

    state = load_state()
    if state:
        say("狀態檔案: 客戶端 %s，看板 %s，安裝於 %s" % (
            state.get("app_version", "?"), state.get("viewer_version", "?"),
            state.get("injected_at", "?")))

    bak = asar_path + ".bak"
    if os.path.exists(bak):
        say("備份(安裝目錄): 存在，版本 %s" % (safe_asar_version(bak) or "未知"))
    else:
        say("備份(安裝目錄): 無（客戶端更新通常會清掉）")
    if os.path.exists(BACKUP_ASAR):
        meta = read_meta()
        say("備份(使用者目錄): 存在，版本 %s，保存於 %s" % (
            meta.get("app_version") or safe_asar_version(BACKUP_ASAR) or "未知",
            meta.get("saved_at", "")))
    else:
        say("備份(使用者目錄): 無")
    say("開機自動修復: %s" % ("已註冊" if task_installed() else "未註冊"))
    if viewer_bundled():
        pref_on = load_prefs().get("context_viewer", True) is not False
        say("上下文看板: %s（外掛包內 v%s，偏好：%s）" % (
            "已安裝" if has_viewer else "未安裝",
            viewer_bundled_version() or "?",
            "開啟" if pref_on else "關閉"))
        rt = find_node_runtime(exe)
        say("看板執行環境: %s" % (rt[2] if rt else "找不到 Node.js 22.4+（看板無法安裝）"))
    if powertools_bundled_version():
        inst = powertools_installed_version()
        say("Agy Powertools: %s（外掛包內 v%s，選用）" % (
            ("已安裝 v%s，啟動時帶 %s" % (inst, DEBUG_PORT_FLAG)) if inst else "未安裝",
            powertools_bundled_version()))
    return 0


def _read_autorepair_value():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_RUN_KEY, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, REG_VALUE_NAME)
            return val
    except Exception:
        return ""


def task_installed():
    if sys.platform != "win32":
        return False
    return bool(_read_autorepair_value())


def _python_for_startup():
    """優先用外掛包自帶的 pythonw.exe（無黑框），否則退回當前直譯器。"""
    cands = [os.path.join(HERE, "runtime", "pythonw.exe"),
             os.path.join(HERE, "runtime", "python.exe")]
    for c in cands:
        if os.path.exists(c):
            return c
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        w = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(w):
            return w
    return exe


def write_autorepair_entry():
    import winreg
    python = _python_for_startup()
    script = os.path.join(HERE, "install.py")
    command = '"%s" "%s" --auto-silent' % (python, script)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, REG_VALUE_NAME, 0, winreg.REG_SZ, command)
    # 清理舊方案（啟動資料夾 .bat / 計劃任務）殘留
    try:
        if os.path.exists(LEGACY_STARTUP_FILE):
            os.remove(LEGACY_STARTUP_FILE)
    except Exception:
        pass
    try:
        subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"],
                       capture_output=True)
    except Exception:
        pass
    return command


def cmd_install_task(args):
    if sys.platform != "win32":
        die("僅 Windows 支援開機自動修復。")
    try:
        command = write_autorepair_entry()
    except Exception as e:
        die("註冊失敗: %s" % e)
    say("[OK] 已註冊登入時自動修復（HKCU 登錄檔 Run 項）：%s" % REG_VALUE_NAME)
    say("    命令: %s" % command)
    say("    之後每次登入系統會自動檢查；客戶端更新導致上下文看板消失時會自動恢復。")
    say("    注意：請不要移動或刪除本外掛目錄，否則自動修復會失效。")
    return 0


def cmd_remove_task(args):
    if sys.platform != "win32":
        die("僅 Windows 支援開機自動修復。")
    removed = False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, REG_VALUE_NAME)
            removed = True
    except FileNotFoundError:
        pass
    except OSError:
        pass
    try:
        if os.path.exists(LEGACY_STARTUP_FILE):
            os.remove(LEGACY_STARTUP_FILE)
            removed = True
    except Exception:
        pass
    try:
        r = subprocess.run(["schtasks", "/Delete", "/TN", TASK_NAME, "/F"], capture_output=True)
        if r.returncode == 0:
            removed = True
    except Exception:
        pass
    if removed:
        say("[OK] 已取消登入時自動修復。")
    else:
        say("[!] 之前沒有註冊自動修復，無需取消。")
    return 0


# ---------------------------------------------------------------- 智慧模式
def cmd_auto(args, silent=False):
    asar_path, resources_dir = detect_paths(args.asar)
    installed_app = has_installed_app(resources_dir)
    offline = bool(args.asar) and not installed_app
    exe = app_exe_path(resources_dir) if installed_app else None
    if not offline and is_app_running(exe):
        if silent:
            say("[i] 客戶端正在執行，自動修復跳過。")
            return 0
        say("[i] 客戶端已在執行。")
        if exe:
            start_app(exe)
        return 0
    if not os.path.exists(asar_path):
        die("找不到 app.asar，請先安裝 Antigravity。")

    if load_prefs().get("context_viewer", True) is False:
        say("[i] 上下文看板已設為關閉，跳過自動修復。")
        if not silent and not offline and exe:
            start_app(exe)
        return 0

    state = load_state()
    ver = safe_asar_version(asar_path)
    bundled_viewer = viewer_bundled_version()
    legacy_zh = has_legacy_zh_patch(asar_path)
    has_viewer = viewer_in_asar(asar_path)
    up_to_date = (
        not legacy_zh
        and has_viewer
        and state.get("app_version") == ver
        and state.get("viewer_version") == bundled_viewer
    )
    if up_to_date:
        say("[OK] 上下文看板已是最新（客戶端 %s，看板 v%s），直接啟動。" % (
            ver or "未知", bundled_viewer or "?"))
        if not silent and not offline and exe:
            start_app(exe)
        return 0
    if legacy_zh:
        say("[*] 檢測到舊版中文化補丁，開始清除並安裝上下文看板 ...")
    elif not has_viewer:
        say("[*] 檢測到上下文看板尚未安裝（可能是客戶端剛更新過），開始安裝 ...")
    else:
        say("[*] 客戶端或上下文看板版本有更新，重新安裝 ...")

    if silent:
        args.no_smoke = True
        args.launch = False
        return cmd_install(args, launch_after=False)
    args.launch = True
    return cmd_install(args, launch_after=True)


def cmd_create_shortcut(args):
    if sys.platform != "win32":
        die("僅 Windows 支援建立桌面捷徑。")
    launcher = None
    for name in ("修復並啟動.bat", "launch-windows.bat"):
        cand = os.path.join(HERE, name)
        if os.path.exists(cand):
            launcher = cand
            break
    if not launcher:
        die("找不到「修復並啟動.bat」，請確認外掛包檔案完整。")
    ps = (
        "$ErrorActionPreference = 'Stop'\n"
        "$desktop = [Environment]::GetFolderPath('Desktop')\n"
        "$path = Join-Path $desktop 'Antigravity 外掛版.lnk'\n"
        "$ws = New-Object -ComObject WScript.Shell\n"
        "$lnk = $ws.CreateShortcut($path)\n"
        "$lnk.TargetPath = '%TARGET%'\n"
        "$lnk.WorkingDirectory = '%WORKDIR%'\n"
        "$lnk.Description = 'Antigravity 外掛版（更新後自動修復上下文看板並啟動）'\n"
        "$lnk.IconLocation = '%ICON%'\n"
        "$lnk.Save()\n"
        "Write-Output $path\n"
    )
    target = launcher
    workdir = HERE
    icon = app_exe_path() or ""
    content = ps.replace("%TARGET%", target.replace("'", "''")) \
                .replace("%WORKDIR%", workdir.replace("'", "''")) \
                .replace("%ICON%", (icon.replace("'", "''") + ",0") if icon else "")
    ps1 = os.path.join(tempfile.gettempdir(), "agy_pkg_shortcut.ps1")
    with open(ps1, "w", encoding="utf-8-sig") as f:
        f.write(content)
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                            "-File", ps1],
                           capture_output=True, text=True, encoding="utf-8", errors="ignore")
        if r.returncode != 0:
            die("建立捷徑失敗：%s %s" % ((r.stdout or "").strip(), (r.stderr or "").strip()))
        say("[OK] 已建立桌面捷徑：Antigravity 外掛版")
        say("    指向：%s" % launcher)
        say("    以後從桌面這個捷徑啟動，客戶端更新後會自動修復上下文看板。")
    finally:
        try:
            os.remove(ps1)
        except Exception:
            pass
    return 0


def main():
    setup_log()
    ap = argparse.ArgumentParser(description="Antigravity 外掛包安裝器 v%s（上下文看板 + Powertools）" % toolkit_version())
    ap.add_argument("--restore", action="store_true", help="還原官方原版（會校驗版本）")
    ap.add_argument("--status", action="store_true", help="檢視安裝狀態")
    ap.add_argument("--auto", action="store_true", help="智慧模式：需要時修復並啟動")
    ap.add_argument("--auto-silent", action="store_true", help="智慧模式：需要時修復，不啟動（開機任務用）")
    ap.add_argument("--launch", action="store_true", help="完成安裝後啟動客戶端")
    ap.add_argument("--no-smoke", action="store_true", help="跳過安裝後的啟動冒煙測試（不推薦）")
    ap.add_argument("--force", action="store_true", help="還原時允許使用版本不匹配的備份（不推薦）")
    ap.add_argument("--install-task", action="store_true", help="註冊登入時自動修復（HKCU 登錄檔 Run 項）")
    ap.add_argument("--remove-task", action="store_true", help="取消登入時自動修復")
    ap.add_argument("--create-shortcut", action="store_true", help="建立「Antigravity 外掛版」桌面捷徑")
    ap.add_argument("--install-viewer", action="store_true",
                    help="安裝（並保持開啟）對話上下文檢視器與 Token 用量看板")
    ap.add_argument("--remove-viewer", action="store_true",
                    help="移除上下文看板並還原官方原版")
    ap.add_argument("--install-powertools", action="store_true",
                    help="安裝選用的 Agy Powertools（Antigravity 原生外掛，啟動時帶除錯連接埠）")
    ap.add_argument("--remove-powertools", action="store_true",
                    help="解除安裝 Agy Powertools（先備份其設定，重新安裝時還原）")
    ap.add_argument("--asar", default=None, help="手動指定 app.asar 路徑")
    ap.add_argument("--version", action="store_true", help="顯示版本")
    args = ap.parse_args()

    if args.version:
        say("Antigravity 外掛包安裝器 v%s" % toolkit_version())
        return
    if args.status:
        sys.exit(cmd_status(args))
    if args.restore:
        sys.exit(cmd_restore(args))
    if args.install_task:
        sys.exit(cmd_install_task(args))
    if args.remove_task:
        sys.exit(cmd_remove_task(args))
    if args.create_shortcut:
        sys.exit(cmd_create_shortcut(args))
    if args.install_viewer:
        sys.exit(cmd_install_viewer(args))
    if args.remove_viewer:
        sys.exit(cmd_remove_viewer(args))
    if args.install_powertools:
        sys.exit(cmd_install_powertools(args))
    if args.remove_powertools:
        sys.exit(cmd_remove_powertools(args))
    if args.auto_silent:
        sys.exit(cmd_auto(args, silent=True))
    if args.auto:
        sys.exit(cmd_auto(args, silent=False))
    sys.exit(cmd_install(args))


if __name__ == "__main__":
    main()
