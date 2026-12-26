# -*- coding: utf-8 -*-
"""
把 elvisc06/antigravity-context-viewer（對話上下文檢視器與 Token 用量看板）
的執行檔案複製到本存放庫的 context-viewer/，並套用繁體中文相容修補。

用法：
    git clone https://github.com/elvisc06/antigravity-context-viewer.git <上游目錄>
    python tools/vendor_context_viewer.py <上游目錄>

為什麼需要修補：
    看板會用 aria-label / 按鈕文字定位 Antigravity 的部分介面元素，
    上游只比對英文與簡體（部分位置已有繁體寫法，但缺「傳送」「權限」「極速」「自訂」「開啟 IDE」等）。
    為相容 Antigravity 官方繁體中文介面，在下列比對處「追加」繁體寫法；
    原本的英文與簡體比對全部保留。每一處修補都必須剛好命中預期次數，
    否則中止（代表上游程式碼已變動，需要重新檢查）。
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(os.path.dirname(HERE), "context-viewer")

# 與上游 v1.1.85 scripts/package-release.js 的 COMMON_FILES 清單一致（不含 .bat/.sh 啟動器與預編譯 .exe/原生二進位）
FILES = [
    "cli.js", "install.js", "restore.js", "native-plugin-installer.js", "launcher-config.js",
    "cloudcode-proxy.js", "custom-generation.js", "model-pricing.js", "provider-catalog.js",
    "custom-models.js", "model-icons.js", "role-picker.js", "swarm-native-bridge.js",
    "live-host.js", "live-i18n.js", "host-recovery.js", "host-guard.js", "local-api.js",
    "meter-main.js", "meter-core.js", "meter-renderer.js", "meter-collector.js", "meter-storage.js",
    "meter-proxy.js", "meter-cli-launcher.js", "meter-cli-monitor.js", "meter-cli-adapter.js",
    "meter-cli-companion.js", "meter-cli-ui.js", "meter-context-unlock.js", "meter-enhance.js",
    "meter-rehydrate.js", "native-bin.js", "meter-autoguard.js", "meter-accounts.js",
    "meter-webhook.js", "meter-mcp.js", "meter-config-sync.js", "meter-task-quota.js",
    "meter-quota-ledger.js", "meter-next-prompt.js", "meter-quota-autostart.js",
    "meter-step-translator.js", "meter-github-http.js", "meter-star-badge.js",
    "meter-community-submit.js", "meter-metrics-spec.js", "meter-session-batch.js",
    "meter-session-bookmarks.js", "meter-session-storage-stats.js", "meter-session-search-index.js",
    "meter-session-export.js", "meter-ledger-export.js", "meter-file-reveal.js",
    "meter-workspace-fs.js", "meter-media-preview.js", "autostart.js",
    "macos-binary-utils.js", "wsl-bridge-utils.js", "attachment_scan.py", "asar-engine.js",
    "modules-config.js", "launch-proxy-probe.js", "modular-installer.js", "mcp_config.json",
    "sidecars/panel/sidecar.json", "sidecars/panel/main.mjs", "sidecars/panel/mcp-entry.mjs",
    "sidecars/panel/single-flight-cache.mjs", "sidecars/panel/sidecar-ui.html",
    "sidecars/panel/sidecar-ui.js", "sidecars/panel/sidecar-ui.css", "sidecars/panel/sidecar-i18n.json",
    "i18n/zh-CN.json", "i18n/i18n-runtime.js",
    "rehydrate/README.md", "rehydrate/rehydrate_after_compact.py", "rehydrate/silent_turn_nudge.py",
    "autoguard/auto_guard_hook.js",
    "unlock/README.md", "unlock/language-server/README.md",
    "unlock/language-server/patch-language_server.py",
    "unlock/agy-cli/README.md", "unlock/agy-cli/README-Windows.md", "unlock/agy-cli/FINDINGS.md",
    "unlock/agy-cli/agy-patch.py", "unlock/agy-cli/apply.sh", "unlock/agy-cli/verify_tui.py",
    "package.json", "plugin.json", "assets/logo.png",
    "README.md", "README.zh-CN.md", "README.en.md", "README.ja.md", "README.ko.md", "README.es.md",
    "AGENTS.md", "CONTRIBUTING.md", "THIRD_PARTY_NOTICES.md", "LICENSE",
]

# (檔案, 原字串, 新字串, 預期命中次數)
PATCHES = [
    ("meter-renderer.js",
     r"/permission|极速|权限|fast\b|local\b|auto\b/i",
     r"/permission|极速|权限|極速|權限|fast\b|local\b|auto\b/i", 1),
    ("meter-renderer.js",
     r"/permission|极速|权限/i",
     r"/permission|极速|权限|極速|權限/i", 1),
    ("meter-renderer.js",
     'button[aria-label*="Send" i], button[aria-label*="发送"]',
     'button[aria-label*="Send" i], button[aria-label*="发送"], button[aria-label*="傳送"]', 2),
    ("meter-renderer.js",
     "shell.querySelector('button[aria-label*=\"發送\"]') ||",
     "shell.querySelector('button[aria-label*=\"發送\"]') ||\n      shell.querySelector('button[aria-label*=\"傳送\"]') ||", 1),
    ("meter-renderer.js",
     "/send|submit|发送/i",
     "/send|submit|发送|發送|傳送/i", 1),
    ("meter-renderer.js",
     'button[aria-label*="麦克风"]',
     'button[aria-label*="麦克风"], button[aria-label*="麥克風"], button[aria-label*="語音"]', 1),
    ("meter-renderer.js",
     '[aria-label*="自定义"].active',
     '[aria-label*="自定义"].active, [aria-label*="自訂"].active', 1),
    ("meter-renderer.js",
     '[aria-label*="自定义"], [aria-label*="Customization"]',
     '[aria-label*="自定义"], [aria-label*="自訂"], [aria-label*="Customization"]', 1),
    ("meter-renderer.js",
     "|| text.includes('Open IDE') || text.includes('打开 IDE') || text.includes('Install IDE') || text.includes('安装 IDE');",
     "|| text.includes('Open IDE') || text.includes('打开 IDE') || text.includes('開啟 IDE') || text.includes('Install IDE') || text.includes('安装 IDE') || text.includes('安裝 IDE');", 2),
    ("meter-renderer.js",
     "txt === 'Open IDE' || txt === '打开 IDE' || /open ide|打开 ide/i.test(label)",
     "txt === 'Open IDE' || txt === '打开 IDE' || txt === '開啟 IDE' || /open ide|打开 ide|開啟 ide/i.test(label)", 1),
    ("meter-renderer.js",
     "tStr === 'Open IDE' || tStr === '打开 IDE' || tStr.includes('Open IDE') || tStr.includes('打开 IDE')",
     "tStr === 'Open IDE' || tStr === '打开 IDE' || tStr === '開啟 IDE' || tStr.includes('Open IDE') || tStr.includes('打开 IDE') || tStr.includes('開啟 IDE')", 1),
    ("meter-renderer.js",
     "text === 'Open IDE' || text === '打开 IDE' || text === 'Install IDE' || text === '安装 IDE'",
     "text === 'Open IDE' || text === '打开 IDE' || text === '開啟 IDE' || text === 'Install IDE' || text === '安装 IDE' || text === '安裝 IDE'", 1),
    ("meter-renderer.js",
     "text === 'Open IDE' || text === '打开 IDE' || text.includes('Open IDE') || text.includes('打开 IDE')",
     "text === 'Open IDE' || text === '打开 IDE' || text === '開啟 IDE' || text.includes('Open IDE') || text.includes('打开 IDE') || text.includes('開啟 IDE')", 1),
    ("meter-renderer.js",
     "txt === 'Open IDE' || txt === '打开 IDE' || txt === 'Install IDE' || txt === '安装 IDE'",
     "txt === 'Open IDE' || txt === '打开 IDE' || txt === '開啟 IDE' || txt === 'Install IDE' || txt === '安装 IDE' || txt === '安裝 IDE'", 1),
    ("meter-renderer.js",
     "|| txt.includes('Open IDE') || txt.includes('打开 IDE');",
     "|| txt.includes('Open IDE') || txt.includes('打开 IDE') || txt.includes('開啟 IDE');", 1),
]


def resolve_source(src, rel):
    parts = rel.split("/")
    candidates = [
        os.path.join(src, *parts),
        os.path.join(src, "lib", *parts),
        os.path.join(src, "docs", "readme", *parts),
        os.path.join(src, "scripts", "installers", *parts),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def git_rev(src):
    try:
        return subprocess.run(["git", "-C", src, "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    src = os.path.abspath(sys.argv[1])
    if not os.path.isfile(os.path.join(src, "cli.js")):
        raise SystemExit("不是 antigravity-context-viewer 的目錄: %s" % src)
    resolved = []
    for rel in FILES:
        s = resolve_source(src, rel)
        if not s:
            raise SystemExit("上游缺少檔案: %s" % rel)
        resolved.append((rel, s))

    if os.path.isdir(DEST):
        shutil.rmtree(DEST)
    for rel, s in resolved:
        d = os.path.join(DEST, *rel.split("/"))
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copyfile(s, d)

    for rel, old, new, expect in PATCHES:
        p = os.path.join(DEST, rel)
        with open(p, "r", encoding="utf-8", newline="") as f:
            text = f.read()
        n = text.count(old)
        if n != expect:
            raise SystemExit("修補比對次數不符（%s：預期 %d，實際 %d）：%s" % (rel, expect, n, old))
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace(old, new))
        print("[patch] %s ×%d" % (rel, n))

    with open(os.path.join(src, "package.json"), encoding="utf-8") as f:
        version = json.load(f).get("version", "?")
    rev = git_rev(src)
    with open(os.path.join(DEST, "UPSTREAM.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(
            "# 上游來源\n\n"
            "- 專案：[elvisc06/antigravity-context-viewer](https://github.com/elvisc06/antigravity-context-viewer)（MIT，見 `LICENSE`、`THIRD_PARTY_NOTICES.md`）\n"
            "- 版本：v%s（commit `%s`）\n"
            "- 由 `tools/vendor_context_viewer.py` 產生，請勿手動修改本資料夾。\n\n"
            "## 繁體中文相容修補\n\n"
            "看板以 aria-label / 按鈕文字定位 Antigravity 介面元素，上游主要比對英文與簡體。"
            "為相容 Antigravity 官方繁體中文介面，因此在下列比對處**追加**繁體寫法（原有英文、簡體比對全部保留）：\n\n"
            "| 位置 | 追加的繁體比對 |\n| --- | --- |\n"
            "| 權限模式按鈕（2 處） | 權限、極速 |\n"
            "| 傳送按鈕（4 處） | `aria-label*=\"傳送\"`、`發送`、`傳送` |\n"
            "| 麥克風 / 語音按鈕 | `aria-label*=\"麥克風\"`、`aria-label*=\"語音\"` |\n"
            "| 自訂擴充功能分頁（2 處） | `aria-label*=\"自訂\"` |\n"
            "| 開啟 / 安裝 IDE 按鈕（8 處） | `開啟 IDE`、`安裝 IDE` |\n\n"
            "未包含上游的 `install.bat` / `uninstall.bat` / `install.sh` / `uninstall.sh` 與未簽章的 "
            "`scripts/cli-window-helper.exe`（上游說明：缺少時 CLI 啟動會自動改用標準 cmd 視窗，功能不受影響）。"
            "安裝、移除請使用外掛根目錄的批次檔。\n" % (version, rev))
    print("[OK] context-viewer v%s (%s) -> %s（%d 個檔案）" % (version, rev[:7], DEST, len(resolved)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
