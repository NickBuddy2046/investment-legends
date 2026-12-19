# Investment Legends v7.0 RC2

四位獨立 AI 投資研究角色 + 協調員 + MT5 Demo 下單專員。基於公開方法論的非官方教育及研究工具，不是投資大師本人、金融顧問、買賣訊號或已驗證盈利產品。

## 快速安裝

**先讀 [START-HERE.md](START-HERE.md)。** 在 GitHub Release 下載本版 ZIP，解壓後執行 `Install-Windows.cmd`、`Install-macOS.command` 或 `sh install-linux.sh`（Python 3.9+）。有原生 Skills 的 AI 亦可安裝本 repo 的 `skills/` 六個資料夾；有終端的 AI 可先讀 repo 及 `INSTALL-AI.txt`，由它按宿主確認後執行安裝。普通聊天 AI 用 [portable/ALL-IN-ONE.md](portable/ALL-IN-ONE.md)。原生 Skills 的載入、工具與子代理取決於宿主。

| 角色 | Skill |
|---|---|
| 巴菲特 | legends-buffett |
| 利佛摩 | legends-livermore |
| 達利歐 | legends-dalio |
| 西蒙斯 | legends-simons |
| 協調員 | legends-council |
| 下單專員 | legends-execution |

## GitHub URL 安裝（已發布的 repo）

把實際 GitHub repo URL／固定 release URL 交給自己的 AI，再請它讀 README 和 INSTALL-AI.txt，先核實可用技能功能再安裝。如宿主有 Node.js（按 Skills CLI 最新要求）及 GitHub 讀取權限，可用公開工具 `npx skills add OWNER/REPO@v7.0-rc2 --skill '*' -g`，確認 CLI 實際辨識六個 skill 及指定宿主，再批准安裝；OWNER/REPO 要換成已發布的真實 repo。Private repo 使用自己的 Git/GitHub 授權，不向 AI 貼 PAT。新 Zo、OpenBot 等有不同工作區及代理識別，不可一律使用 global。詳見 [docs/PLATFORMS.md](docs/PLATFORMS.md)。npx 安裝僅限技能，不會安裝 MT5、Relay、Python、秘密或交易權限；需 MT5 時仍應下載 Release 的完整安裝包。

## MT5（可選）

在 Windows 已登入專用 Demo 的電腦雙擊 `Connect-MT5-Windows.cmd`，確認安裝依賴、選擇終端及確切商品。點「AI ↔ MT5 一鍵配對」→「啟動本機配對」即可啟動內嵌 Relay、自動生成三組獨立憑證及同步行情。雲端 AI 可選臨時 HTTPS 測試（先安裝 cloudflared）或用戶已配置的固定 HTTPS；在 AI 的 secret 設定只加入 URL + RESEARCH_TOKEN。需要草案交接才另加 AI_TOKEN。詳見 [bridge/BRIDGE-START.md](bridge/BRIDGE-START.md)。雲端可以同步行情、提交用戶選定的草案、查精簡回執，只有 Windows 本機可預覽及手動確認送 Demo 市價單。沒有真倉或遠端批准 API。無網路或宿主工具就沿用手動 JSON。

## RC2 安全修正與升級
先關閉 RC1 Desk／Relay，備份本機私有資料。執行 `python install.py --target <平台> --upgrade-v7` 或互動安裝器選 `--upgrade`，僅升級已知未修改的 RC1 技能；原檔備份。Desk、Relay 及 AI Skills 必須同步升級。每次配對使用新 `pairing_id`，舊待審工單失效但交易紀錄保留；切換帳戶、終端或券商商品時，內嵌 Relay 自動更新 token。Bridge 視窗新增「切換帳戶 / 商品」。外部自管 Relay 的部署和 token 輪換仍由 owner 處理。[操作說明](bridge/BRIDGE-START.md)。

## 發行者與測試

[GitHub 發行工具](github/PUBLISH.md) 由 repo owner 使用，預設 private，需 Git/GitHub CLI 登入（可先執行 github/Setup-Publisher-Windows.cmd）。引導式選單支援新 repo、精確 v6/v7 RC1 升級或 RC2 發布中斷後續傳。沒有內置任何真實 token、域名或已部署服務。核對 [qa/SELF-REVIEW.md](qa/SELF-REVIEW.md) 與實際測試記錄；候選版尚需 Windows／券商／雲端宿主驗收。
