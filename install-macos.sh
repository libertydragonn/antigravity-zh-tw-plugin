#!/usr/bin/env bash
# Antigravity 上下文看板一鍵安裝（macOS / Linux）
# 注入上下文看板後自動啟動；從 v1.x 升級時會自動清除舊版中文化補丁
set -uo pipefail
cd "$(dirname "$0")"

echo "============================================"
echo "  Antigravity 上下文看板一鍵安裝"
echo "============================================"

PY=""
if command -v python3 >/dev/null 2>&1; then PY="python3";
elif command -v python >/dev/null 2>&1; then PY="python";
else
  echo "[ERR] 未找到 python3，請先安裝 Python 3.8+。"
  exit 1
fi

echo "[*] 安裝上下文看板（需要時自動備份官方原版並清除舊版翻譯補丁）..."
if ! "$PY" install.py --launch "$@"; then
  echo "[ERR] 安裝失敗，請檢視上方錯誤資訊。"
  exit 1
fi

echo "[OK] 完成。客戶端更新後，執行 ./launch-macos.sh 或重新執行本指令碼即可快速恢復看板。"
