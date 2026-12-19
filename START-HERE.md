# Investment Legends v7.0 RC2｜一鍵安裝及使用

四位獨立研究角色 + 四人協調員 + MT5 下單專員。基於公開方法論，非本人／官方授權，並非投資顧問。此版為 GitHub 發行及 MT5 Bridge 整合候選版：研究技能可移植；Bridge 已有 HTTP 實作，MT5 實際執行只支援 **Demo**，尚待 Windows／券商及真實 HTTPS 驗收。若由 GitHub 取得，請使用已發布的固定版本 Release，或由 AI 依 [README](README.md) 安裝。

## A. 先裝四位大師（不需要 MT5）
1. 將整個 ZIP 解壓至自己的資料夾（可先開啟 `START-HERE.html` 查看圖文快速指引），不要在 ZIP 預覽中直接執行腳本。保留 `skills/`、`install.py` 及 `install-manifest.json` 原位。
2. 本地 AI：Windows 雙擊 `Install-Windows.cmd`；macOS 執行 `Install-macOS.command`；Linux `sh install-linux.sh`。須先有 Python 3.9+（未安裝則可請 AI 安裝至自己的環境，或手動複製 skills）。選擇自己的 AI，預設自動偵測。無管理員權限、不下載依賴、不改 AI 設定、不覆蓋已有不同的同名技能。可選 `--upgrade`，只備份及升級完全符合原版雜湊的 v5/v6/v7 RC1（亦可指定 `--upgrade-v5`、`--upgrade-v6` 或 `--upgrade-v7`）；用戶改過的技能仍保留。`ALREADY INSTALLED` 代表完全一致；`ERROR` 不代表完成。
3. 重開該 AI 的會話，請它列出以下六個 skill，並確認它可以讀取完整 SKILL.md。執行 `python install.py --target 你的平台 --verify` 只能核對檔案，不代表宿主已啟用。若技能未載入，見下方平台指南。

| 角色 | 技能名稱 | 任務 |
|---|---|---|
| 巴菲特 Warren Buffett | `legends-buffett` | 企業價值、護城河、資產機會成本 |
| 利佛摩 Jesse Livermore | `legends-livermore` | 趨勢、關鍵價位、突破確認 |
| 達利歐 Ray Dalio | `legends-dalio` | 宏觀、利率、美元、資產風險 |
| 西蒙斯 Jim Simons | `legends-simons` | 數據、EA、回測、統計驗證 |
| 協調員 | `legends-council` | 四人分開研究、互相質疑、合併 |
| 下單專員 | `legends-execution` | 用戶指定的 Demo 工單、回執及操作流程 |

## B. 你用哪一種 AI？
本地 Codex CLI／Claude Code／Hermes Agent／OpenClaw 有文件夾自動複製方式；OpenBot 有不同同名專案，本包提供 CLI `-s` 及已確認工作區的安裝方式。Zo 舊版與新 Zo Cloud 可能不同，必須在實際雲端工作區安裝，不能在 Windows 複製後當作雲端已安裝。詳見 `docs/PLATFORMS.md`。

雲端 AI（包括雲端版 Codex/Claude、Zo、雲端 Hermes/OpenBot）或具有檔案／終端工具的其他 AI：把 ZIP 上載給該 AI，並複製 `INSTALL-AI.txt` 全文發送。若平台的技能匯入入口一次只接受單一 ZIP，可使用 `import/` 內的六個獨立技能包。AI 要先確認其實際的原生 skills 目錄／功能、取得你的允許才安裝、列出結果並讓你開新會話驗證。若宿主沒有檔案或安裝功能，直接上載 `portable/ALL-IN-ONE.md`；只需一位則上載該位 MD。上下文較小可用 `portable/TEAM-LITE.md`，但它是簡化流程而非完整知識庫。

## C. 開始對話（不需寫複雜 Prompt）
- 「請巴菲特用價值方法分析這間公司的財報。」
- 「請四位大師一齊分析 XAUUSD 黃金，分別研究，再提出相反情境；有資料來源及截止時間。」
- 「請西蒙斯審核這份 MT5 回測，區分實際計算、樣本外測試及過度擬合。」
- 「請下單專員按我已選定的 Demo 交易參數製作 MT5 工單。」

四人可獨立使用；若宿主具備子代理功能，協調員可分派四個獨立任務；否則以同一模型分角色順序研究，明確標示。不是保證四個不同模型在背景運行。

## D. 可選：連接 Windows MT5（Demo）
1. 在已登入專用 Demo MT5 的 Windows x64 電腦，雙擊根目錄 `Connect-MT5-Windows.cmd`。首次會請你確認安裝依賴，已安裝則直接開啟工作台。需要官方 Python x64 3.10–3.14、Tk、網路及相容的券商終端；推薦 Python 3.12。
2. 點「偵測已開啟 MT5」，親自選擇正確 `terminal64.exe` 並連接，核對 Demo 帳號；從 Market Watch 選擇確切券商黃金代號，再匯出無帳戶資料的行情 JSON 給 AI（D1/H4/H1/M15 已完成 K 線及 Bid/Ask）。本機 AI 獲你許可也可運行只讀 `snapshot.py`。宏觀及基本面仍需來源；MT5 行情不是全部資料。
3. 你選定 Demo 買賣、手數、SL/TP 及參考價格後，下單專員可整理 JSON，下載到該 Windows 電腦並匯入。可直接在本機建立工單。風控由本機用戶設定。點預覽、核對帳號及完整工單，再輸入本機確認文字，親自點送出。實際 `order_send` 只在通過所有 Demo 檢查後呼叫一次。查終端成交及 SL/TP，不把預覽當成交。
4. **推薦一鍵配對**：點「AI ↔ MT5 一鍵配對」→「啟動本機配對」並同意行情同步。程式自動啟動 Relay、生成／重用三組分權憑證。AI 在同一 Windows 可直接「顯示 AI 連接設定」；雲端 AI 則先裝官方 cloudflared（可執行 `Install-Cloudflare-Windows.cmd`），選「臨時雲端測試」（非正式服務），或配置自己的固定 HTTPS 再點「固定 HTTPS 配對」。只把 URL + RESEARCH_TOKEN 填入自己的 AI secret；需要草案才另填 AI_TOKEN。不要分享 DESK Token。請 AI 執行 doctor 確認 MARKET_READY。詳見 [bridge/BRIDGE-START.md](bridge/BRIDGE-START.md)。報價、待批准工單及精簡回執自動同步，無遠端送單 API；只有本機使用者可確認 Demo 市價單。此版沒有 Live、自動下單、掛單、加倉、平倉或持倉管理；無工具時仍可手動 JSON。

## D1. RC1 用戶升級及切換帳戶
先停止 RC1 Desk／Relay，備份私有資料目錄，不刪交易紀錄。以新版安裝器選擇 `--upgrade` 或 `--upgrade-v7`，並用 RC2 Trade Desk、Relay 及 AI Skills。切換時點 Bridge 的「切換帳戶 / 商品」，回主視窗連接新 Demo／選券商代號，再啟動配對。每次重啟舊工單失效；帳戶、終端或商品改變會輪換 token，請更新 AI secret。首次 RC1 遷移也需重新配對。詳細見 [安全切換流程](bridge/BRIDGE-START.md#1a-rc2-安全切換-demo-帳戶--券商商品)。

## E. 安裝後自查
請 AI 先完成 `docs/SMOKE-TEST.md`；再由用戶在 Demo 終端驗證。`qa/` 內是本地自動化測試、模擬 MT5 回歸測試及驗收限制。無實際平台／券商回執不可宣稱已通過該平台或真實 Demo 驗收。不要在驗收中下真倉。
