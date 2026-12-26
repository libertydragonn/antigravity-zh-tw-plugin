# Antigravity 外掛包（上下文看板 + 選用 Agy Powertools）

Google Antigravity 桌面客戶端的外掛整合包，內建「對話上下文檢視器與 Token 用量看板」與選用的「Agy Powertools」，提供雙備份、冒煙測試自動回滾與更新後自動修復。

> **重要變更（v2.0.0）**：Google Antigravity 官方已內建介面翻譯，本專案自 v2.0.0 起**移除自帶的翻譯引擎與詞典**，改為專注整合上下文看板與 Powertools。從 v1.x 升級時，直接執行安裝或修復指令碼即可自動清除舊版中文化補丁。

| 項目 | 說明 |
| --- | --- |
| 當前版本 | **v2.0.1** |
| 已驗證客戶端 | Antigravity **2.35.1**、**2.35.2**（v1.9.0 Windows 實測；v2.0.0 尚未於實機重測；macOS / Linux 提供同邏輯指令碼） |
| 內建元件 | [antigravity-context-viewer](https://github.com/elvisc06/antigravity-context-viewer) v1.1.85（預設安裝，面板繁體中文）· [agy-powertools](https://github.com/WhiteBr1ck/agy-powertools) v2.20.23（選用，預設不安裝） |
| 執行環境 | 內建 Windows 免安裝 Python 執行環境；看板與 Powertools 使用 Antigravity 內建的 Node，不必另裝 |
| 許可證 | [MIT](LICENSE)；看板見 [`context-viewer/LICENSE`](context-viewer/LICENSE)、Powertools 見 [`powertools/LICENSE`](powertools/LICENSE)（皆為 MIT） |

---

## 目錄

- [三步快速開始](#三步快速開始)
- [對話上下文檢視器與 Token 用量看板](#對話上下文檢視器與-token-用量看板)
- [選用：Agy Powertools](#選用agy-powertools)
- [客戶端更新後怎麼辦](#客戶端更新後怎麼辦)
- [命令與參數](#命令與參數)
- [工作原理](#工作原理)
- [故障排查](#故障排查)
- [常見問題](#常見問題)
- [更新日誌](#更新日誌)
- [給開發者](#給開發者)

---

## 三步快速開始

### 第一步：下載外掛包

開啟 [Releases](https://github.com/libertydragonn/antigravity-zh-tw-plugin/releases/latest)，下載最新版本的發布壓縮檔（含 `.sha256` 校驗檔）。

### 第二步：解壓

把 zip 解壓到任意位置（例如 `D:\Tools\`）。外掛包已內建 Python 執行環境，**不需要 git、不需要命令列、不需要自己裝 Python**。

### 第三步：雙擊「安裝上下文看板.bat」

1. 雙擊 **`安裝上下文看板.bat`**
2. 指令碼自動：關閉正在執行的 Antigravity → 備份官方原版（或清除舊版 v1.x 中文化補丁）→ 寫入上下文看板 → 啟動客戶端做冒煙自檢
3. 看到頂欄出現上下文與 Token 用量看板即安裝成功；若自檢失敗，指令碼會自動回滾原本的 `app.asar` 並告訴你原因（詳見[工作原理](#工作原理)）

還原官方原版：雙擊 **`還原官方原版.bat`**。

macOS / Linux 解壓後執行 `./install-macos.sh`（安裝）、`./launch-macos.sh`（更新後修復並啟動）、`./restore-macos.sh`（還原），需系統自帶 `python3`。

> 💡 **把這個外掛資料夾留在硬碟上**。客戶端每次自動更新都會覆蓋 `app.asar`，留著外掛包就能隨時一鍵恢復。

---

## 對話上下文檢視器與 Token 用量看板

外掛包內建 [elvisc06/antigravity-context-viewer](https://github.com/elvisc06/antigravity-context-viewer) v1.1.85（MIT）的看板，面板預設為繁體中文。安裝後 Antigravity 右上角頂欄會出現一排指標，點一下即可展開面板：

| 功能 | 說明 |
| --- | --- |
| 上下文監控 | 目前對話已用的 Token 與剩餘空間；可依模型分別設定上下文長度 |
| 模型額度 | 頂欄圓環顯示剩餘額度；展開可看共享額度池、5 小時 / 每週額度與重置時間 |
| 生成速度 | 輸出速度（tok/s）、首字延遲、生成耗時與本次輸出 Token |
| 對話明細 | 提示詞、回覆、思考與工具呼叫的 Token 統計 |
| 歷史用量 | 桌面端與 CLI 的累計 Token 用量、不同週期統計與活躍熱力圖 |
| 費用參考 | 依已記錄用量估算 API 費用並與訂閱比較（僅供參考，不是實際扣費） |

- **安裝 / 移除**：雙擊 **`安裝上下文看板.bat`** 安裝；不想要看板就雙擊 **`移除上下文看板.bat`**（會還原官方原版 `app.asar` 並關閉自動修復，不影響已安裝的 Powertools）。你的選擇會被記住，之後「修復並啟動.bat」與開機自動修復都照這個選擇處理。
- **不必另外安裝 Node.js**：看板需要 Node.js 22.4 以上；電腦裡有就用系統的 Node，沒有就用 Antigravity 本身內建的 Node 執行。
- **面板語言與內建漢化**：首次安裝會把看板面板設為繁體中文；之後你在面板裡改選的語言會被保留。上游 `context-viewer` 內建的「客戶端漢化」**預設關閉**，請保持關閉以免覆蓋官方介面翻譯。
- **與上游的差異**：看板以按鈕標籤定位部分介面，上游主要比對英文與簡體，本外掛保留繁體標籤相容修補（傳送、麥克風、自訂、開啟／安裝 IDE 等）以相容官方繁中介面；未附上游未簽章的 `cli-window-helper.exe`，從看板啟動 CLI 時會改用一般命令提示字元視窗。詳見 [`context-viewer/UPSTREAM.md`](context-viewer/UPSTREAM.md)。
- **連線對象**：看板讀取本機對話紀錄計算用量。依程式碼中的網址，它會連線到 Google 官方 API（`cloudcode-pa.googleapis.com`，使用 Antigravity 現有的登入狀態查詢模型額度）、`models.dev` 與 GitHub（取得模型價格表、檢查看板更新）；本機 API 只監聽 `127.0.0.1`。
- **進階選項預設關閉**：免 TUN 本地代理、系統提示詞檔位、上下文長度解鎖、多帳號自動切換等功能來自上游，預設全部關閉。「上下文長度解鎖」會修改 Antigravity 的 language server，「提示詞檔位」會改寫系統提示詞，開啟前請先看上游說明，風險自負。

---

## 選用：Agy Powertools

外掛包另附 [WhiteBr1ck/agy-powertools](https://github.com/WhiteBr1ck/agy-powertools) v2.20.23（MIT）的正式發布包，**預設不安裝**。它是 Antigravity 的原生外掛，提供緊湊排版與階段回報、會話分支與原位編輯訊息、全文搜尋歷史對話、輸入框旁的上下文 / 速度統計、左側邊欄「Powertools」用量與請求看板、檔案右鍵選單等功能（完整說明見[上游 README](https://github.com/WhiteBr1ck/agy-powertools/blob/main/docs/README_ZH_TW.md)）。

- **安裝**：雙擊 **`安裝 Powertools.bat`**。會安裝到 `~/.gemini/config/plugins/agy-powertools/`，第一次安裝時把它的介面語言設為繁體中文，然後重新啟動 Antigravity，左側邊欄出現「Powertools」。
- **移除**：雙擊 **`移除 Powertools.bat`**。會先把它的設定另存到 `%USERPROFILE%\.antigravity-zh\powertools-settings.json`（Antigravity 會在外掛移除後清掉外掛資料），重新安裝時自動還原；捷徑也會還原。
- **語言與介面翻譯提醒**：Powertools **本身仍內建對原生介面的翻譯**（跟隨其自身語言設定）。若你只想使用 Antigravity 官方翻譯、不希望 Powertools 額外翻譯主介面，請在 **Powertools → 設定 → 語言** 中調整（切換為 `English` 可停用它對介面的翻譯替換）。
- **會改動什麼**：Powertools 不改 `app.asar`，而是透過**本機除錯連接埠**掛載介面——它會在 Antigravity 的桌面與開始功能表捷徑加上 `--remote-debugging-port=0`，本外掛的「修復並啟動.bat」、開機自動修復與冒煙測試在已安裝 Powertools 時也會帶上這個參數。連接埠只監聽 `127.0.0.1`，但開著時本機任何程式都能連上並操控 Antigravity，介意的話請不要安裝。
- **與上下文看板重疊**：兩者都有上下文圓環、生成速度與用量看板。只想留一套時，可雙擊「移除上下文看板.bat」或「移除 Powertools.bat」。
- **進階功能預設關閉**：多帳號切換（含額度耗盡自動切號）、免 TUN 代理、實驗性上下文目標等都在 Powertools 設定裡，預設關閉，開啟前請先看上游說明，風險自負。
- **更新**：可在 Powertools → 設定 → 關於 中檢查更新；之後再雙擊「安裝 Powertools.bat」時，若已安裝的版本比外掛包內的新，會保留較新的版本。

---

## 客戶端更新後怎麼辦

Antigravity 自動更新時，官方 `app.asar` 會覆蓋上下文看板——這是正常現象，不是安裝失敗。

### 方案一：雙擊「修復並啟動.bat」（最快）

1. 開啟外掛包資料夾
2. 雙擊 **`修復並啟動.bat`**
3. 指令碼會自動判斷：看板已安裝且客戶端與看板版本都沒變 → 直接開啟客戶端（通常 1 秒內）；客戶端剛更新過或殘留舊版中文化補丁 → 自動清理並重新安裝看板，再開啟客戶端

> macOS / Linux 使用者執行 `./launch-macos.sh`，效果相同（等價於 `install.py --auto`）。

### 方案二：註冊開機自動修復（一勞永逸）

雙擊 **`註冊開機自動修復.bat`**，會在當前使用者的登錄檔啟動項裡登記一條命令：
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`，值名 `AntigravityZhAutoRepair`（沿用舊鍵名以相容 v1.x 升級）。
以後每次登入系統都會靜默檢查：發現看板消失（客戶端更新過）且偏好為開啟時，就自動重新安裝，不用再手動操作。
不需要管理員權限，重新安裝時若之前註冊過，會自動把啟動項重新整理為當前外掛目錄。

不想用了就雙擊 **`取消開機自動修復.bat`**。

### 方案三：建立桌面捷徑 / 重新安裝

雙擊 **`建立桌面捷徑.bat`** 會在桌面建立「Antigravity 外掛版」捷徑，指向 `修復並啟動.bat`。也可以隨時雙擊 **`安裝上下文看板.bat`** 執行完整安裝。

### 關於備份

官方原版始終保留兩份，客戶端更新清掉一份也不會丟（沿用 `%USERPROFILE%\.antigravity-zh\` 以保留 v1.x 既有備份）：

| 備份位置 | 作用 |
| --- | --- |
| `Antigravity\resources\app.asar.bak` | 安裝目錄內的就地備份 |
| `%USERPROFILE%\.antigravity-zh\backup\app.asar.orig` | 使用者目錄持久備份，**客戶端更新清空 `resources\` 也不會丟** |

---

## 命令與參數

批次檔已經封裝了常用組合，普通使用者不需要命令。需要精細控制時，在外掛包目錄（或原始碼目錄）執行 `python install.py <參數>`；外掛包內可用自帶的 `runtime\python.exe`：

```bat
runtime\python.exe install.py --status
```

| 參數 | 作用 | 什麼時候用 |
| --- | --- | --- |
| `--install-viewer` | 安裝（並保持開啟）上下文看板，從 v1.x 升級時會自動清除舊版中文化補丁 | 「安裝上下文看板.bat」內部使用 |
| `--remove-viewer` | 移除看板並還原官方原版，之後自動修復不再安裝看板 | 「移除上下文看板.bat」內部使用 |
| `--auto` | 智慧模式：狀態檔案表明看板已是最新 → 直接啟動（通常 <1 秒）；否則清理／安裝後啟動 | 「修復並啟動.bat」內部使用；客戶端更新後恢復看板 |
| `--auto-silent` | 智慧模式，但**只修復、不啟動**客戶端 | 開機自動修復（登入啟動項）、指令碼背景修復 |
| `--launch` | 安裝完成後啟動客戶端 | 希望裝完立刻開啟 |
| `--no-smoke` | 跳過安裝後的冒煙自檢 | 自動啟動客戶端被環境禁止時排障（**不推薦**，會失去自動回滾保護） |
| `--status` | 列印狀態：客戶端版本、舊版中文化補丁、上下文看板與偏好、兩處備份、Node 執行環境、Powertools | 排查安裝狀態 |
| `--restore` | 還原官方原版（還原前校驗客戶端版本） | 徹底移除看板與舊版中文化補丁 |
| `--force` | 與 `--restore` 合用：允許用客戶端版本不一致的舊備份還原 | 確認要用舊版本備份恢復時 |
| `--install-task` | 在 HKCU 登錄檔 Run 項登記登入自動修復（值名 `AntigravityZhAutoRepair`） | 客戶端經常自動更新 |
| `--remove-task` | 刪除該登錄檔值（並清理舊方案殘留） | 不再需要自動修復 |
| `--create-shortcut` | 在桌面建立「Antigravity 外掛版」捷徑（指向 `修復並啟動.bat`） | 想從桌面直接啟動並自動修復 |
| `--install-powertools` | 安裝選用的 Agy Powertools（捷徑加上本機除錯連接埠，重新啟動客戶端） | 「安裝 Powertools.bat」內部使用 |
| `--remove-powertools` | 解除安裝 Powertools（先備份其設定），還原捷徑 | 「移除 Powertools.bat」內部使用 |
| `--asar PATH` | 手動指定 `app.asar` 路徑 | 客戶端裝在非預設位置（或離線操作副本） |
| `--version` | 列印安裝器版本 | 確認外掛包版本 |

補充說明：

- **退出碼**：`0` 成功或無需操作；`1` 前置條件 / 參數錯誤（如找不到 `app.asar`、找不到 Node.js 22.4+、客戶端無法關閉）；`2` 安裝失敗（已還原原本的 `app.asar`）；`3` 冒煙測試失敗，已自動回滾；`4` 還原被拒（沒有可用備份，或備份版本與當前客戶端不一致）。
- `--help` 可檢視全部參數說明。

---

## 工作原理

### 1. 官方原版雙備份與純淨檢查

安裝前若偵測到目前 `app.asar` 為官方原版（不含舊版中文化補丁、不含上下文看板），會同時備份至 `resources\app.asar.bak` 與 `%USERPROFILE%\.antigravity-zh\backup\app.asar.orig`。若目前檔案已含修改，絕不會覆寫既有官方備份。

### 2. 升級自 v1.x 時自動清除舊版中文化補丁

若安裝器偵測到 `app.asar` 內含有舊版 v1.x 翻譯標記（`AG_ZH_BEGIN:*`、`Antigravity Chinese Translation Injection`、`AG_ZH_LOADING` 等）：

- 優先尋找**同版本**且純淨的官方原版備份還原基底；
- 找不到同版本備份時，改採原位剝除：優先用成對正則移除 `AG_ZH_BEGIN..END` 標記塊（避免誤刪後續外掛附加的程式碼），並清除 `AG_ZH_LOADING` 標籤，再重新打包並校驗 `unpacked` 集合與入口檔案完整性。

### 3. 安裝上下文看板

確認舊版翻譯已清除後，呼叫 `context-viewer/cli.js install --path <app.asar> --disk-only` 寫入上下文看板，再透過 `tools/viewer_panel_lang.js zh-TW` 將看板面板設為繁體中文（若使用者曾自行在看板內切換語言則保留原設定）。

### 4. 安裝後冒煙測試 + 自動回滾

替換 `app.asar` 後，安裝器會在 Windows 下清空 `ELECTRON_RUN_AS_NODE` 並啟動客戶端自檢：

- **通過**：60 秒內於 `%APPDATA%\Antigravity\logs\main.log` 新增內容中出現 `Starting app (v` 且程序穩定存活 6 秒 → 安裝成功，客戶端保持執行。
- **失敗**：程序提前退出或超時 → 殺掉程序 → 用操作前保留的 `app.asar.agzh_keep.asar` 快照回滾 → 重新啟動客戶端 → 以退出碼 `3` 結束。

`--no-smoke` 可跳過自檢，但會失去自動回滾保護。

### 5. 還原版本校驗與狀態檔案

還原前會比對目前 `app.asar` 與備份 `app.asar` 內的 `package.json` 版本，不一致時預設拒絕還原（退出碼 `4`），避免把舊版檔案蓋到新版客戶端上。

每次安裝完成會寫入 `%USERPROFILE%\.antigravity-zh\state.json`：

```json
{
  "app_version": "2.35.2",
  "viewer_version": "1.1.85",
  "injected_sha256": "…",
  "injected_at": "2026-12-26 12:00:00",
  "toolkit_version": "2.0.1"
}
```

`--auto` 會比對客戶端版本、看板版本與 `app.asar` 狀態；皆為最新且無舊版翻譯殘留時直接秒開。

---

## 故障排查

### 雙擊安裝後客戶端打不開

安裝器自帶冒煙自檢：若安裝看板後客戶端起不來，會自動回滾原本的 `app.asar` 並重新啟動，以**退出碼 3**結束。

1. 檢視安裝視窗最後幾行提示。
2. 雙擊 **`還原官方原版.bat`** 再確認一次。
3. 仍打不開：在 Antigravity 裡執行「修復 / 重新安裝」。
4. 檢視安裝日誌 `%USERPROFILE%\.antigravity-zh\logs\install-*.log` 或執行 `runtime\python.exe install.py --status`。

### 客戶端自動更新後看板消失（正常現象）

官方更新會覆蓋 `app.asar`。雙擊 **`修復並啟動.bat`** 即可重新安裝看板並啟動；或雙擊 **`註冊開機自動修復.bat`** 交由登入時自動處理。

### 還原時提示「備份版本與當前客戶端不一致」

還原只接受與當前客戶端版本一致的官方備份。請在 Antigravity 中執行「修復 / 重新安裝」恢復官方檔案；確認要用舊備份恢復時再加 `--force`。

### 防毒軟體報毒／攔截（例如卡巴斯基 `PDM:Trojan.Win32.Generic`）

`v2.0.0` 所整合的上游 `context-viewer v1.1.85` 預設會在安裝後啟用 `hostGuard`（自動建立 `host-guard-launcher.vbs`、寫入開機登錄檔並以 WMI PowerShell 啟動背景進程），容易觸發卡巴斯基等防毒軟體的行為攔截。

自 **`v2.0.1`** 起，安裝器會在執行看板安裝前自動停用 `hostGuard` 並清除殘留的 `host-guard-launcher.vbs`（若確實需要啟用上游背景守護，可設定環境變數 `AGZH_ALLOW_HOST_GUARD=1` 後再執行）。若舊版檔案已被隔離，直接下載新版 `v2.0.1` 重新解壓執行即可，不需關閉防毒軟體。

### 如何徹底還原與解除安裝

1. 若有安裝 Powertools，先雙擊 **`移除 Powertools.bat`**。
2. 雙擊 **`還原官方原版.bat`**（或 `python install.py --restore`）。
3. 雙擊 **`取消開機自動修復.bat`**（如果註冊過）。
4. 可選：刪除 `%USERPROFILE%\.antigravity-zh\`（狀態檔案、備份、Powertools 設定備份都在此）與桌面捷徑，再刪除外掛資料夾。

---

## 常見問題

**Q：為什麼移除了翻譯功能？**
A：Google Antigravity 官方已內建介面翻譯，不需要再透過修改 `app.asar` 注入翻譯引擎與詞典。移除翻譯功能後，維護成本更低、與官方更新的衝突也更少。

**Q：從 v1.x 升級上來，舊版翻譯會殘留嗎？**
A：不會。執行 `安裝上下文看板.bat` 或 `修復並啟動.bat` 時，安裝器會自動偵測並清除舊版中文化補丁（優先還原同版本官方原版備份，無備份時原位剝除 `AG_ZH_*` 標記塊）。若只想還原純淨官方原版，直接執行 `還原官方原版.bat` 即可。

**Q：為什麼我裝了 Powertools 後介面文字還是被改寫？**
A：Agy Powertools 自身仍包含對原生介面的翻譯功能，第一次安裝時本外掛包會將它的語言設為繁體中文。若只想使用 Antigravity 官方翻譯，可在 **Powertools → 設定 → 語言** 改選 `English`（或其它偏好設定）。

**Q：為什麼狀態與備份資料夾還叫 `.antigravity-zh`？**
A：為了相容既有 v1.x 使用者的官方原版備份、偏好設定、Powertools 設定備份與開機自動修復登錄檔項，沿用原本的路徑與鍵名，不影響使用。

**Q：這個外掛收費嗎？**
A：不收費，[MIT 協議](LICENSE) 開源。

**Q：外掛會收集或上傳我的資料嗎？**
A：安裝器本身只在本機讀寫 `app.asar` 與備份，不聯網。上下文看板與 Powertools 的連線對象見各自章節與上游說明。

**Q：macOS 提示「應用已損壞，無法開啟」？**
A：`sudo xattr -rd com.apple.quarantine /Applications/Antigravity.app`；安裝器也會自動做 ad-hoc 重簽名。

---

## 更新日誌

### v2.0.1（2026-12-26）

- **修復卡巴斯基 `PDM:Trojan.Win32.Generic` 等防毒行為誤報**：新增 `tools/viewer_host_guard.js`，在呼叫 `context-viewer/cli.js install` 前預設停用上游 `hostGuard`（寫入 `preference: 'disabled'` 與環境變數 `AG_HOST_GUARD_DISABLED=1`）並自動刪除殘留的 `host-guard-launcher.vbs`，避免安裝時自動寫出 `.vbs` 隱藏腳本、註冊登錄檔自啟與透過 WMI PowerShell 啟動背景進程
- **保留進階選項**：更新後自動修復改由本外掛包的「修復並啟動.bat」與選用的「註冊開機自動修復.bat」處理；若確實需要上游背景守護，可設定 `AGZH_ALLOW_HOST_GUARD=1` 後安裝

### v2.0.0（2026-12-26）

- **移除自帶翻譯功能**：因官方已內建介面翻譯，移除 `dicts/`（翻譯引擎與繁體詞典）、`tools/s2tw_convert.py`、`docs/HOW_IT_WORKS.md`、`docs/PROMPT.md` 及舊版入口 `安裝中文化外掛.bat`、`中文化並啟動.bat`
- **重整為上下文看板 + 選用 Powertools 外掛包**：以 `安裝上下文看板.bat` 為主入口、`修復並啟動.bat` 為更新後恢復入口；`install.py` 支援 `--install-viewer`、`--remove-viewer`、`--auto`、`--restore` 與 Powertools 管理（移除 `--no-viewer`）
- **v1.x 升級自動清理**：偵測到舊版 `AG_ZH_*` / `AG_ZH_LOADING` 等翻譯標記時，優先以同版本官方原版備份還原基底，否則原位精準剝除標記塊並校驗後再寫入看板
- **保留相容與上游原樣**：沿用 `~/.antigravity-zh` 與 `AntigravityZhAutoRepair` 登錄檔鍵名以相容既有備份與啟動項；`context-viewer/` 與 `powertools/` 保持原樣不改原始碼

### v1.9.0 繁體中文版（2026-11-27）

- **選用整合 Agy Powertools**：附上 [WhiteBr1ck/agy-powertools](https://github.com/WhiteBr1ck/agy-powertools) v2.16.12（MIT）正式發布包，預設不安裝；新增「安裝 Powertools.bat」/「移除 Powertools.bat」，第一次安裝把介面語言設為繁體中文
- **安裝器**：新增 `--install-powertools` / `--remove-powertools`；已安裝 Powertools 時，中文化並啟動、開機自動修復與冒煙測試都以 `--remote-debugging-port=0` 啟動客戶端；移除前備份 Powertools 設定、重新安裝時還原；已安裝較新版本時不會被外掛包降版
- **實測**：Windows / Antigravity 2.35.2 安裝、移除、重新安裝 Powertools，捷徑與外掛設定都正確寫入與還原；Powertools 自我檢查正常，與繁體翻譯、上下文看板同時運作

### v1.8.0 繁體中文版（2026-11-27）

- **內建對話上下文檢視器與 Token 用量看板**：整合 [elviscjn-cjn/antigravity-context-viewer](https://github.com/elviscjn-cjn/antigravity-context-viewer) v0.9.3（MIT），安裝中文化時一起寫入，面板預設繁體中文；可用「移除上下文看板.bat」/「安裝上下文看板.bat」切換
- **看板繁體相容**：在看板定位介面元素的比對處補上繁體標籤（傳送、麥克風、自訂、開啟 IDE、權限、極速），原有英文與簡體比對保留
- **安裝器**：新增 `--install-viewer`、`--remove-viewer`、`--no-viewer`；先中文化再寫入看板、一次冒煙測試驗證兩者；官方原版備份與還原會排除含看板的檔案；沒有系統 Node 時改用 Antigravity 內建 Node
- **實測**：Windows / Antigravity 2.35.2 安裝、移除、重新安裝看板皆通過冒煙測試，系統 Node 與 Antigravity 內建 Node 兩條路徑都驗證過

### v1.7.0.1 繁體中文版（2026-11-27）

- **同步上游 macOS 修正**（上游 PR #1，2026-11-26）：修正 `.app` 路徑識別，補上 ad-hoc 重簽名與 Electron ASAR 完整性 Fuse 檢查（Windows 行為不變）
- **修正誤轉**：表示「通過（pass）」的「校驗通過」「未通過」等不再被轉成「透過」
- **實測**：Windows / Antigravity 2.35.2 安裝成功，冒煙測試通過，介面為繁體中文

### v1.7.0 繁體中文版（2026-11-27）

- **簡體 → 繁體（臺灣用語）**：以上游 v1.7.0 為基礎轉換詞典、規則、安裝器與文件；此版本功能已於 v2.0.0 移除。

### v1.6.0 及更早（歸檔）

- v1.7.0 ~ v1.0.0 為舊版繁體 / 簡體中文化外掛歷史版本（自 v2.0.0 起移除翻譯功能）。

---

## 給開發者

### 從原始碼執行

```bat
git clone https://github.com/libertydragonn/antigravity-zh-tw-plugin.git
cd antigravity-zh-tw-plugin

python install.py --install-viewer             :: 安裝上下文看板並啟動
python install.py --remove-viewer              :: 移除看板並還原官方原版
python install.py --auto                       :: 智慧模式（需要時修復並啟動）
python install.py --status                     :: 檢視狀態
python install.py --restore                    :: 還原官方原版
python install.py --restore --force            :: 版本不一致也強制還原
python install.py --install-task               :: 註冊開機自動修復
python install.py --remove-task                :: 取消開機自動修復
python install.py --create-shortcut            :: 建立桌面捷徑
python install.py --version                    :: 安裝器版本
python install.py --asar "D:\Portable\Antigravity\resources\app.asar"   :: 手動指定路徑
```

> 存放庫不含 `runtime\`（免安裝 Python），從原始碼執行需要系統已安裝 Python 3.8+。批次檔會優先使用 `runtime\python.exe`，找不到時改用系統的 `python` / `py`。

### 存放庫結構

```text
antigravity-zh-tw-plugin/
├── 安裝上下文看板.bat          # 主入口：安裝上下文看板（自動清除舊版翻譯）
├── 移除上下文看板.bat          # 移除看板並還原官方原版
├── 修復並啟動.bat              # 智慧修復並啟動（客戶端更新後恢復看板）
├── 安裝 Powertools.bat         # 選用：安裝 Agy Powertools
├── 移除 Powertools.bat         # 選用：移除 Agy Powertools
├── 還原官方原版.bat            # 一鍵還原官方原版
├── 建立桌面捷徑.bat            # 建立桌面捷徑
├── 註冊開機自動修復.bat        # 註冊開機自動修復
├── 取消開機自動修復.bat        # 取消開機自動修復
├── install-macos.sh            # macOS / Linux 安裝上下文看板
├── launch-macos.sh             # macOS / Linux 修復並啟動
├── restore-macos.sh            # macOS / Linux 還原官方原版
├── install.py                  # 安裝器：備份 / 舊補丁清理 / 看板 / Powertools / 冒煙測試
├── asar.py                     # 純 Python asar 解包與打包
├── VERSION                     # 版本號
├── 使用說明.txt
├── context-viewer/             # 上下文看板（上游 v1.1.85 執行檔案 + 繁體相容修補，勿手動修改）
├── powertools/                 # 選用外掛 Agy Powertools（上游 v2.20.23 發布包原樣，勿手動修改）
├── tools/
│   ├── build_release.py          # 打包 Release zip 與 .sha256（自動下載並校驗官方 Python 3.12 runtime）
│   ├── vendor_context_viewer.py  # 從上游看板更新 context-viewer/ 並套用繁體相容修補
│   ├── viewer_panel_lang.js      # 安裝時把看板面板語言設為繁體中文（不覆蓋使用者選擇）
│   ├── viewer_host_guard.js      # 預設停用看板內建背景守護與清除殘留 .vbs（避免防毒誤報）
│   ├── vendor_powertools.py      # 從上游 Release zip 更新 powertools/
│   └── powertools_lang.mjs       # 第一次安裝 Powertools 時把語言設為繁體中文
├── .github/workflows/release.yml # 推送 v* tag 時自動打包並發布 GitHub Release
├── runtime/                    # Windows 免安裝 Python 執行環境（不進 Git，Release 包內建）
├── README.md
└── LICENSE                     # MIT
```

### 打包發布

本機打包（會自動下載官方 Windows 免安裝 Python 3.12.10 並驗證 SHA-256，若根目錄已有 `runtime\python.exe` 則直接沿用）：

```bat
python tools/build_release.py
```

輸出會產生於 `dist/Antigravity-zh-TW-plugin-v<VERSION>.zip` 與對應的 `.sha256` 校驗檔。推送 `v*` tag（或在 Actions 頁面手動執行 **Release** workflow）即會由 GitHub Actions 自動打包並建立／更新 Release。

### 跟進上游看板更新

```bat
git clone https://github.com/elvisc06/antigravity-context-viewer.git ..\antigravity-context-viewer
python tools\vendor_context_viewer.py ..\antigravity-context-viewer
```

指令碼會依上游發布清單複製執行檔案到 `context-viewer/`，並套用繁體相容修補；任一修補比對次數不符就中止（代表上游程式碼已變動，需要重新檢查定位標籤）。

### 跟進上游 Powertools 更新

```bat
gh release download vX.Y.Z --repo WhiteBr1ck/agy-powertools --pattern "agy-powertools-vX.Y.Z.zip"
python tools\vendor_powertools.py agy-powertools-vX.Y.Z.zip
```

---

## 免責宣告

本專案與 Google 及 Antigravity 官方團隊無關，不包含 Antigravity 任何二進位內容。
內建的上下文看板來自 [elvisc06/antigravity-context-viewer](https://github.com/elvisc06/antigravity-context-viewer)（MIT，作者 ELVISCHEN 與貢獻者，授權與第三方聲明見 `context-viewer/LICENSE`、`context-viewer/THIRD_PARTY_NOTICES.md`）。
選用的 Agy Powertools 來自 [WhiteBr1ck/agy-powertools](https://github.com/WhiteBr1ck/agy-powertools)（MIT，授權見 `powertools/LICENSE`、`powertools/lib/vendor/NOTICE.txt`）。
修改 `app.asar` 可能違反官方服務條款，請自行評估使用風險。

## License

[MIT](LICENSE)；`context-viewer/` 依其 [MIT 授權](context-viewer/LICENSE)，`powertools/` 依其 [MIT 授權](powertools/LICENSE)。
