# 四大天王 · Windows 安裝指引

**學生用 [首頁](https://github.com/NickBuddy2046/investment-legends/blob/main/README.md) 嘅一段安裝指令就夠。** 以下畀同機 AI 執行。用緊 RC9.6.5 且角色已經配對，只需開現有工作台，唔使再裝。

只在用戶提出安裝或升級時執行。若已開啟同版工作台，勿重複啟動。OpenBot 桌面版按下方第一節完成後即停。其他平台用第二節，唔好兩節都跑。安裝不包括券商 MT5 或 OpenBot 主程式。

## 先檢查環境

- 工具的終端須在用戶實際使用 MT5 的 Windows 帳戶內執行，能下載檔案、寫入自己的技能目錄、執行 Python 和開啟視窗。一般權限即可。先核實用戶主目錄和宿主技能路徑，避免安裝在臨時沙盒、WSL、容器、遠端 Zo 或其他電腦。只有雲端聊天或權限不足時，清楚說明限制，不要宣稱已安裝。
- 使用原生 Windows x64 CPython 3.10 至 3.14，含 tkinter、venv 和 ensurepip。優先使用已安裝的相容 Python。可用 `py -0p` 或已知的本機 Python 路徑核對。檢查輸出必須是 win32、64 位、相容版本。不要使用 Microsoft Store 佔位執行檔。
- 如完全沒有相容 Python 且用戶同意安裝用戶版，可使用 Windows 官方 WinGet 來源，執行 `winget install --exact --id Python.Python.3.13 --source winget --scope user --architecture x64 --silent --disable-interactivity`。安裝後重新找出 python.exe 並再核對。若需條款同意、企業批准或用戶操作，通知用戶處理，勿自行接受或繞過限制。[Python 官方下載](https://www.python.org/downloads/windows/)。

先由本人結束舊配對、關閉舊工作台，唔好同時開兩個版本。若已有正確版本運行，直接核對狀態。保留用戶自訂內容。安裝期間禁止讀取密碼、配對檔或確認碼、操作交易介面、代登入、改權限、啟用交易或下單。失敗時報告出錯步驟，唔好繞過校驗。

## 1　OpenBot 桌面版

在已獲授權安裝的 Windows 電腦操作。先結束舊版配對。只安裝及啟動未配對的工作台，不代登入、啟用交易、確認或下單。以下步驟完成後直接看[六個角色及首次配對](OPENBOT.md)，**不用執行本頁下方其他平台的命令**。

1. 使用原生 64 位 Windows Python 3.10 至 3.14。若有 Python Launcher 及 3.13，可用以下命令。否則將最後一行的 `py -3.13` 換成已核實的直譯器絕對路徑並以 PowerShell 的 `&` 呼叫。工作台及 OpenBot 和 MT5 要在同一部 Windows 電腦。
2. 在一般使用者的 PowerShell 執行以下命令，核對成功才啟動。自訂檔案衝突時請停止，保留原檔。

```powershell
$ErrorActionPreference = 'Stop'
$setup = Join-Path $env:TEMP ((New-Guid).Guid + '.py')
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/NickBuddy2046/investment-legends/9445ffbba0f3ca569a664e51b45040b271c102ab/ai_setup.py' -OutFile $setup
if ((Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash -ne '756D0C4C1228EC8AB0F95BF536F7C249680D4EA633EBF9E008AF8D26C6F1A730') { throw 'Invalid installer' }
$zip = Join-Path $env:TEMP ((New-Guid).Guid + '.zip')
Invoke-WebRequest -UseBasicParsing -Uri 'https://raw.githubusercontent.com/NickBuddy2046/investment-legends/9445ffbba0f3ca569a664e51b45040b271c102ab/downloads/Investment-Legends-v7.4-RC9.6.5-One-Click-Installer.zip' -OutFile $zip
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne 'A4E08D4A0833C731670AC063826F2BBA812C9CEAB2255D5EFF3413C52A08AC03') { throw 'Invalid archive' }
py -3.13 -I -B $setup --target openbot --upgrade --workstation --archive $zip
if ($LASTEXITCODE -ne 0) { throw 'Review setup result' }
```

### 完成後只交代下一步

- 確認 JSON 內 `version` 係 `v7.4-rc9.6.5`，`ok`、`skills_verified`、`desk_dependencies_verified` 全部為 true，`launcher` 指向 `MT5-Workspace-Windows.cmd` 且有 `desk_process`。失敗就停，報告 `phase` 及錯誤。工作台啟動唔等於已連接 MT5。
- 在已核對嘅 `launcher` 所在目錄找到 `openbot` 資料夾。先確認裏面有 `legends-chair`、`legends-trader`、`legends-buffett`、`legends-livermore`、`legends-dalio`、`legends-simons`，每個都有 `SKILL.md`，再用檔案總管打開該資料夾畀用戶。直接用呢六份，唔使再下載。一般 `skills` 目錄嘅協調員同下單專員唔適用於呢個交易室。
- 未能開資料夾時，提供已核實嘅完整路徑。只有安裝檔核對通過，唔可以宣稱六位助手已經分配或券商已驗收。已核實分配嘅角色唔使重建。
- 回覆用戶「工作台已開，未配對。下一步請按 [六人設定](https://github.com/NickBuddy2046/investment-legends/blob/main/OPENBOT.md) 核對角色，先揀『連接交易室 · 只試算』。」附上下次開啟嘅 `launcher` 路徑，然後停止。

---

## 2　其他平台或舊版模式

只在用戶指定其他宿主、純研究、舊版確認連結或獨立課堂模式時使用。OpenBot 桌面交易室請返回第一節。

**選擇啟動方式。** 本人明確要求用 Demo 帳戶向模擬伺服器實際送單示範、使用統一工作台或本人另行啟用真倉時，將下方命令末尾的 --open 換成 --workstation，確認啟動器為 MT5-Workspace-Windows.cmd，到未配對畫面即停。不可替本人切換帳戶或啟用交易。若只要求課堂、示範、預覽練習，僅用 --classroom，將以下 PowerShell 安裝命令末尾的 --open 換成 --classroom，不能同時使用。若只需離線練習，直接用學生包，不執行安裝。PeerFrame OpenBot 課堂用 --target openbot 保留便攜技能，另在 OpenBot 本人分配。啟動後確認 launcher 為 Classroom-Windows.cmd，回報後即停。不要改用交易入口。下文的交易說明只適用於明確要求標準版的用戶。

- 只選自己正在使用的宿主。標準目錄對應 Codex CLI 或 IDE 用 `codex`、Claude Code 用 `claude`、Hermes 用 `hermes`、OpenClaw 用 `openclaw`。若使用已確認的自訂 Skills 目錄，改用 `--target generic --skills-dir "實際現有絕對路徑"`。若無法識別安裝位置，先查宿主設定，不要猜測或同時安裝到其他 AI。
- OpenBot 工作區版用 `--target openbot --workspace "現有工作區根目錄絕對路徑"`。OpenBot CLI 用 `--target openbot`，此模式只提供便攜副本，啟動時需指定 `-s "$HOME/.investment-legends/skills"`。詳見[各平台安裝方式](https://github.com/NickBuddy2046/investment-legends/blob/main/docs/PLATFORMS.md)。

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
$source = 'https://raw.githubusercontent.com/NickBuddy2046/investment-legends/9445ffbba0f3ca569a664e51b45040b271c102ab/ai_setup.py'
Invoke-WebRequest -UseBasicParsing -Uri $source -OutFile $scriptFile
$hash = (Get-FileHash -LiteralPath $scriptFile -Algorithm SHA256).Hash
if ($hash -ne '756D0C4C1228EC8AB0F95BF536F7C249680D4EA633EBF9E008AF8D26C6F1A730') { throw 'Wrong setup file. Stop.' }
& $pythonExe -I -B $scriptFile @targetArgs --open
if ($LASTEXITCODE -ne 0) { throw 'Incomplete. Review the JSON report.' }
```

安裝器自行下載[RC9 ZIP](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/main/downloads/Investment-Legends-v7.4-RC9.6.5-One-Click-Installer.zip)，核對內置 SHA-256，解壓到用戶的 LocalAppData，安裝並再次比對六個技能。若已有這個 ZIP，可在最後的 Python 指令附加 `--archive "ZIP完整路徑"`。工作台另需從 PyPI 安裝 MetaTrader5 5.0.6231、Waitress 3.0.2 和依賴，已有相容環境會重用。無需固定網址、遠端通道或 Token。這不會安裝券商 MT5 終端。網絡或安全政策阻擋時，列出失敗階段，不得停用安全防護或改用來歷不明的鏡像。

## 安裝結果

1. 讀取 JSON。只有 `ok=true` 代表本次所選步驟完成。分別回報 `skills_verified`、`skill_folders`、`desk_dependencies_verified`、`desk_process` 與 `launcher`。程序啟動不代表 MT5 已連線。若失敗，列明 `phase`、錯誤及已完成部分，勿洩露敏感資料。
2. 用宿主技能清單或實際讀取確認六個角色。若必須重開對話，請告知用戶開新對話後輸入「請實際讀取六個 legends 技能，列出名稱及用途，不建立工單」。只驗證了檔案時，將宿主載入標為待驗證。
3. 請按本次回傳嘅 `launcher` 提供開啟路徑。只安裝技能時不用啟動工作台。首次請本人按[本機配對說明](https://github.com/NickBuddy2046/investment-legends/blob/main/LINK-START.md)登入獨立 Demo、核對終端與風控、選本機自動配對。要用四大天王自動計算時，在配對前由用戶勾選「四大天王試算」。[操作與報價診斷](https://github.com/NickBuddy2046/investment-legends/blob/main/COUNCIL.md)。提醒用戶只有在配對完成後才另行要求查報價。
4. 到這裏停止。測試候選版尚未通過券商實機驗收。AI 安裝期間不得讀取帳戶密碼、配對檔或本人確認碼，不得操控工作台、瀏覽器或 MT5，也不得改交易權限、開 LIVE、建立工單或送單。安裝後請將 AI 執行權限收窄至必要工具。
