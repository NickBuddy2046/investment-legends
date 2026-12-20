# 四大天王 Windows 本機 AI 自助安裝

## OpenBot 六人交易室更新

用 [完整頻道指令](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/downloads/RC8-OpenBot-Channel.txt) 取代 RC8 工作台內置範本。毋須重裝。新機先依照 [六人配對教學](OPENBOT.md) 設定角色，然後在 OpenBot 私人頻道設定的「指令」欄貼上新版全文。預設使用本機 Windows 環境變數。若要用絕對路徑，請先在交易工作台按「複製交易室指令」，只取以 `&` 開頭的路徑那一行，替換新版相同的一行。保留新版其他內容，勿將本機路徑貼到公開頻道。

只試算時在交易室用 @ 選單揀首席投資官，一次發以下一句。
 
> @首席投資官 四大天王分析 BTC，今次只用 MT5 Demo 演練買入，請首席交易官自動準備只試算預覽，唔好送單。

- X00 是一般錯誤。若指令紀錄出現 `scan BTC GOAL DEMO`，代表模型照抄範本。請換用新版頻道指令。其他原因要另查，切勿代填方向。
- Q04 表示價格偏離或掃描失效。先核對工作台有無待處理預覽，再取消過期演練。用戶如仍有需要，重新提出新一輪分析。不要放寬上限追價。
- 示範只看工作台實際票數、完整合約、手數、SL、TP 和「只試算」。四票觀望仍可進行指定方向試算，普通交易不會因此取得授權。

**[OpenBot.run 桌面版在此開始](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/OPENBOT.md)**。請直接按「連接交易室」及使用頻道指令。以下舊版 MCP 插件步驟另供支援該插件的環境使用。


**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。

**[RC8 導師指引 · 班級統計、課前自檢、四席核票及私人覆盤](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/STUDIO.md)**　開啟核票時必須按此指引設定六條獨立連線。首次設定兩位主管須用新憑證。

**選擇啟動方式。** 本人明確要求用 Demo 帳戶向模擬伺服器實際送單示範、使用統一工作台或本人另行啟用真倉時，將下方命令末尾的 --open 換成 --workstation，確認啟動器為 MT5-Workspace-Windows.cmd，到未配對畫面即停。不可替本人切換帳戶或啟用交易。若只要求課堂、示範、預覽練習，僅用 --classroom，將以下 PowerShell 安裝命令末尾的 --open 換成 --classroom，不能同時使用。若只需離線練習，直接用學生包，不執行安裝。PeerFrame OpenBot 課堂用 --target openbot 保留便攜技能，另在 OpenBot 本人分配。啟動後確認 launcher 為 Classroom-Windows.cmd，回報後即停。不要改用交易入口。下文的交易說明只適用於明確要求標準版的用戶。

**[v7.4 快速交易 · 券商掃描及本機確認](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/QUICK.md)**　同機 OpenBot Server 已設定插件可請首席投資官核票後交首席交易官要求本機預覽。AI 無權確認送單。舊連結模式及純群組研究仍然可用。

**先分辨宿主。** 如目標是 PeerFrame OpenBot 群組內現有的四位 Bot，先按 [群組安裝及點名](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/OPENBOT.md) 操作。只需群組研究時到此停止。用戶要求快速交易時，在 MT5 電腦以 --target openbot 安裝便攜技能及工作台，再按 QUICK.md 由本人設定插件。禁止代替本人確認或查看密鑰。下方的 OpenBot CLI 和工作區選項不會修改群組成員、指派或驗證伺服器技能。若另有要求安裝 MT5，才在私人本機環境繼續。

這是給本機 AI 工具的安裝步驟。只在用戶要求安裝時執行。目標是 v7.4 RC8 原版六個 Skills 及可選的 MT5 Trade Desk。已安裝 AI 主程式及券商 MT5 終端的用戶，直接將以下一段交給同機 AI 即可。

> 請按 https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/AI-SETUP.md 幫我在這部 Windows 電腦安裝四大天王六個 Skills 及 MT5 工作台，缺少 Python 可安裝用戶版。請核對檔案並開啟工作台，停在 Demo 配對前。不要登入、改交易權限、啟用真倉或下單。

## 先核對環境

- 工具的終端須在用戶實際使用 MT5 的 Windows 帳戶內執行，能下載檔案、寫入自己的技能目錄、執行 Python 和開啟視窗。一般權限即可。先核實用戶主目錄和宿主技能路徑，避免安裝在臨時沙盒、WSL、容器、遠端 Zo 或其他電腦。只有雲端聊天或權限不足時，清楚說明限制，不要宣稱已安裝。
- 使用原生 Windows x64 CPython 3.10 至 3.14，含 tkinter、venv 和 ensurepip。優先使用已安裝的相容 Python。可用 `py -0p` 或已知的本機 Python 路徑核對。檢查輸出必須是 win32、64 位、相容版本。不要使用 Microsoft Store 佔位執行檔。
- 如完全沒有相容 Python 且用戶同意安裝用戶版，可使用 Windows 官方 WinGet 來源，執行 `winget install --exact --id Python.Python.3.13 --source winget --scope user --architecture x64 --silent --disable-interactivity`。安裝後重新找出 python.exe 並再核對。若需條款同意、企業批准或用戶操作，通知用戶處理，勿自行接受或繞過限制。[Python 官方下載](https://www.python.org/downloads/windows/)。
- 只選自己正在使用的宿主。標準目錄對應 Codex CLI 或 IDE 用 `codex`、Claude Code 用 `claude`、Hermes 用 `hermes`、OpenClaw 用 `openclaw`。若使用已確認的自訂 Skills 目錄，改用 `--target generic --skills-dir "實際現有絕對路徑"`。若無法識別安裝位置，先查宿主設定，不要猜測或同時安裝到其他 AI。
- OpenBot 工作區版用 `--target openbot --workspace "現有工作區根目錄絕對路徑"`。OpenBot CLI 用 `--target openbot`，此模式只提供便攜副本，啟動時需指定 `-s "$HOME/.investment-legends/skills"`。詳見[各平台安裝方式](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/docs/PLATFORMS.md)。

## 由 AI 執行安裝

在本機 PowerShell 執行。將範例第一、二行換成核對過的直譯器和宿主參數。用戶只要研究功能時，用 `--skills-only` 取代 `--open`。若已有工作台開啟，不加 `--open`。若用戶明確要升級且舊版已停用，可附加 `--upgrade`，只處理完全符合原版的舊技能，保留備份。自訂檔案有衝突便停下，勿刪除或代改。

```powershell
$pythonExe = 'python.exe'
$targetArgs = @('--target','hermes')
$ErrorActionPreference = 'Stop'
& $pythonExe -I -B -c "import sys,struct,tkinter,venv,ensurepip;print(sys.executable,sys.platform,sys.version,struct.calcsize('P')*8);sys.exit(0 if sys.platform=='win32' and struct.calcsize('P')==8 and (3,10)<=sys.version_info[:2]<=(3,14) else 1)"
if ($LASTEXITCODE -ne 0) { throw 'Compatible Windows Python required' }
$folder = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid().ToString('N')))
$scriptFile = Join-Path $folder.FullName 'ai_setup.py'
$source = 'https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/ai_setup.py'
Invoke-WebRequest -UseBasicParsing -Uri $source -OutFile $scriptFile
$hash = (Get-FileHash -LiteralPath $scriptFile -Algorithm SHA256).Hash
if ($hash -ne '65BCC18DF91618A4EB96E346E6EF3DE4DCE7F5F91E65A7E2186BA27987A682CB') { throw 'Wrong setup file. Stop.' }
& $pythonExe -I -B $scriptFile @targetArgs --open
if ($LASTEXITCODE -ne 0) { throw 'Incomplete. Review the JSON report.' }
```

安裝器自行下載[RC8 ZIP](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/downloads/Investment-Legends-v7.4-RC8-One-Click-Installer.zip)，核對內置 SHA-256，解壓到用戶的 LocalAppData，安裝並再次比對六個技能。若已有這個 ZIP，可在最後的 Python 指令附加 `--archive "ZIP完整路徑"`。工作台另需從 PyPI 安裝 MetaTrader5 5.0.6231、Waitress 3.0.2 和依賴，已有相容環境會重用。無需固定網址、遠端通道或 Token。這不會安裝券商 MT5 終端。網絡或安全政策阻擋時，列出失敗階段，不得停用安全防護或改用來歷不明的鏡像。

## 安裝結果

1. 讀取 JSON。只有 `ok=true` 代表本次所選步驟完成。分別回報 `skills_verified`、`skill_folders`、`desk_dependencies_verified`、`desk_process` 與 `launcher`。程序啟動不代表 MT5 已連線。若失敗，列明 `phase`、錯誤及已完成部分，勿洩露敏感資料。
2. 用宿主技能清單或實際讀取確認六個角色。若必須重開對話，請告知用戶開新對話後輸入「請實際讀取六個 legends 技能，列出名稱及用途，不建立工單」。只驗證了檔案時，將宿主載入標為待驗證。
3. 告知用戶下次可開 `%LOCALAPPDATA%\InvestmentLegends\apps\v7.4-rc8\Connect-MT5-Windows.cmd`。首次請本人按[本機配對說明](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/LINK-START.md)登入獨立 Demo、核對終端與風控、選本機自動配對。要用四大天王自動計算時，在配對前由用戶勾選「四大天王試算」。[操作與報價診斷](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/COUNCIL.md)。提醒用戶只有在配對完成後才另行要求查報價。
4. 到這裏停止。測試候選版尚未通過券商實機驗收。AI 安裝期間不得讀取帳戶密碼、配對檔或本人確認碼，不得操控工作台、瀏覽器或 MT5，也不得改交易權限、開 LIVE、建立工單或送單。安裝後請將 AI 執行權限收窄至必要工具。

