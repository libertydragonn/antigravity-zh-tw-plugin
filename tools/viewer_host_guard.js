'use strict';
// 停用 antigravity-context-viewer 內建的 hostGuard 背景守護，並移除殘留的 host-guard-launcher.vbs。
// 避免在 Windows 執行安裝時自動產生 .vbs 隱藏腳本、寫入登錄檔 Run 項與啟動 WMI PowerShell 背景進程，
// 防止觸發卡巴斯基 PDM:Trojan.Win32.Generic 等防毒軟體的行為誤報。
// 更新後自動修復改由本外掛包的「修復並啟動.bat」與選用的「註冊開機自動修復.bat」負責。
const fs = require('fs');
const path = require('path');

const { getStateDir } = require(path.join(__dirname, '..', 'context-viewer', 'asar-engine.js'));
const { loadModulesConfig, saveModulesConfig } = require(path.join(__dirname, '..', 'context-viewer', 'modules-config.js'));

try {
  const stateDir = getStateDir();
  const cfg = loadModulesConfig({ stateDir });
  cfg.modules.hostGuard = {
    ...(cfg.modules.hostGuard || {}),
    enabled: false,
    preference: 'disabled',
    disabledBy: 'user',
    legacyPromptHandled: true,
    registerAutostart: false,
    lastUpdated: new Date().toISOString()
  };
  saveModulesConfig(cfg, { stateDir });

  let removedVbs = false;
  const vbsPath = path.join(stateDir, 'host-guard-launcher.vbs');
  if (fs.existsSync(vbsPath)) {
    fs.unlinkSync(vbsPath);
    removedVbs = true;
  }
  console.log(removedVbs ? 'disabled:removed_vbs' : 'disabled');
  process.exit(0);
} catch (e) {
  console.log('failed:' + (e && e.message ? e.message : String(e)));
  process.exit(1);
}
