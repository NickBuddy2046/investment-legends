# 四大天王與 MT5 在同一台 Windows 自動配對

**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc7/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。


**[v7.4 快速交易 · 券商掃描及本機確認](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc7/QUICK.md)**　同機 OpenBot Server 已設定插件可請首席投資官核票後交首席交易官要求本機預覽。AI 無權確認送單。舊連結模式及純群組研究仍然可用。

**v7.4 RC7 · 測試候選版**　先用獨立 Demo 帳戶完成驗收。此版包含會向券商送出真實交易請求的程式碼，未完成實際券商或公開 HTTPS 驗收。不要把此版本當作已通過真倉驗收的產品。

[RC3 新增四大天王試算及 BTC 報價診斷](COUNCIL.md)。已授權試算可只說商品和方向。未授權時請提供手數、SL 和 TP 或 R 倍數。

## 1　Windows 端只須安裝一次

1. 下載 [v7.4 RC7 完整安裝包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc7/downloads/Investment-Legends-v7.4-RC7-One-Click-Installer.zip)，解壓至固定資料夾。需要 Windows x64、Python x64 3.10–3.14（建議 3.12，包含 Tk、pip、venv），以及已安裝的 MT5。先在 MT5 登入專用 Demo，打開「市場報價」並加入正確商品。不要將交易密碼提供給 AI。
2. 執行 `Install-Windows.cmd`。如使用雲端 AI，可選 8 保留便攜檔案，再於雲端安裝 Skills。見到 MT5 設定提示時選 Y，接受安裝 MetaTrader5 與 Waitress 至本機獨立環境。之後可用 `Connect-MT5-Windows.cmd` 直接啟動。安裝器不會修改交易權限、登入帳號或送單。
3. 只在你信任的專用終端檢查「工具 → 選項 → EA 交易」。需要允許演算法交易、允許外部 Python API 交易、券商交易與 EA 權限，亦需開啟 Algo Trading。開放 Python API 會影響該終端上的其他本機程式。不要同時執行其他 EA 或不可信的腳本。
4. 點「偵測已開啟 MT5」選擇終端，或手動選擇 terminal64.exe，按「連接 / 檢查」。確認帳戶類型、帳號、伺服器及貨幣。只有連接成功才可配對。選取市場報價的黃金代號或填入實際商品，例如有後綴的 XAUUSD.r。核對合約、最小手數及步進。

## 2　決定自己可接受的風險

在 Windows 設定最大手數、每單預估風險佔 Equity 的百分比、最高點差、相對參考價的最高偏移、deviation、額外費用緩衝及可用保證金使用比例。點差和偏移用**報價差額**，deviation 用 **points**，費用緩衝用**帳戶貨幣**。預設數字只供測試，不能跨商品直接套用。風險比例的軟件上限為 2%，保證金比例上限為 0.5。只接受整個帳戶沒有持倉或掛單時的單筆市價開倉，必須同時附帶止損和止盈。沒有加倉、主動平倉、掛單、追蹤止損或無人值守策略。已開的倉位請在 MT5 管理。

預計損失按券商計算、報價偏移及本機費用緩衝估算。SL、deviation 及預估損失均無法保證成交價格或最大損失。跳空、滑點、佣金和市場執行方式都會影響結果。

## 3　啟動「對話確認連結」

點主畫面的「對話確認連結 · Demo / LIVE」，保留預設的「本機自動配對」。先用 Demo，核對畫面資料並按指示輸入 DEMO 加帳號。成功後請保持視窗開啟。每次只選一個帳戶及商品。

**本機完全不用設定網址、HTTPS、憑證或 Cloudflare。** 本機程式只監聽 127.0.0.1:18766。請不要對外轉發此埠。確認連結在同一部電腦的瀏覽器開啟，不能直接在手機使用。只用本機時可跳過下方的進階選項。

| 使用場景 | 選項 | 要準備的連線 |
|---|---|---|
| 同一 Windows 使用者（推薦） | 本機自動配對 | Demo 及另行啟用的 LIVE 均免填網址和 Token |
| Zo、Hermes、OpenBot 等雲端測試 | 臨時雲端 Demo | 先執行 Install-Cloudflare-Windows.cmd，重新開工作台。啟動配對會建立臨時 HTTPS 網址 |
| 自管固定網址 | 固定 HTTPS | 準備一個專用子網域及自己管理的 HTTPS 反向代理。Demo 或另行啟用的 LIVE 可用 |

<details><summary>進階選項 · 只適用於雲端 AI 遠端連線</summary>

**固定 HTTPS 設定**　每台 MT5 電腦使用獨立網域和獨立後端，不可由多名客戶共用同一路由。可在自家 Cloudflare Tunnel 的 Published application 設專用主機名，服務選 HTTP，指向 `127.0.0.1:8766`。保留原始 Host 和 Origin，所有路徑只經 HTTPS，禁止快取、腳本注入、請求正文與密碼記錄，限制請求速率。不要在路由器公開 8766，不要將確認端點放在其他網站同一網域。TLS 終止方可接觸敏感資料，只用可信的代理。確認頁不能經廣告跳轉或縮網址。填入如 `https://mt5.example.com` 的實際網址，不加路徑。工作台會檢查 /health 是否回到本次配對。此檢查不能代替對網域和代理的信任核實。

雲端 AI 請在工單專員的安全設定存入 LEGENDS_LINK_URL 及 LEGENDS_DRAFT_TOKEN，在客戶端動作名稱前面加 --cloud，如 python scripts/link_client.py --cloud quote。本人確認密碼只輸入自己核實過的 HTTPS 頁面。

</details>

**LIVE 必須另外啟用**　先停止 Demo 配對，在獨立專用終端登入正確真倉並重新連接，再勾選「另行啟用 LIVE 真倉」，保留「本機自動配對」，核對資料並在本機輸入畫面指定的 LIVE 加帳號。預設不勾選，不會自動從 Demo 切換。配對最長 8 小時，重啟後須重新啟用。遠端 LIVE 仍須使用自管固定 HTTPS，臨時通道不能啟用 LIVE。不要在交易期間切換帳戶。MT5 帳戶檢查與券商送單之間並非原子操作，最後一刻切換仍有風險。

## 4　讓本機 AI 查報價

先在本機安裝 [六個 Skills](skills/)，見 [平台指南](docs/PLATFORMS.md)。AI 工具必須在這部 Windows 電腦、同一 Windows 使用者下執行，並能使用本機 Python 及存取工作台。模型可以在雲端，但工具若只在另一台機器、WSL、容器或遠端沙盒運行，就不能直接使用這個本機模式。只有網頁對話亦不夠。

本機工單專員在自己的技能資料夾用 `python scripts/link_client.py quote` 自動核對連線，無須自行尋找或複製憑證。若 Python 未加入 PATH，可在 Windows PowerShell 使用 `& "$env:LOCALAPPDATA\InvestmentLegends\mt5-venv\Scripts\python.exe" scripts/link_client.py quote`。這只會查報價。配對資料使用 Windows DPAPI 保護，只包括工單權限，不含本人確認碼。停止配對後該次授權失效。

**重要限制**　同一 Windows 用戶下的其他程式也可能讀取草案權限。請只授權 AI 執行受信任的工單工具，不要讓它操控桌面、讀取畫面或瀏覽器、修改工作台或直接使用 MT5 API。具有不受限系統權限的程式可以繞過本工具。本機連線不等於完全離線，券商仍需網絡，使用雲端模型亦可能將對話或回傳的行情傳至模型供應商。

第一次可直接問 AI：

> 請下單專員只查閱目前 MT5 連線的模式、商品、Bid、Ask 和報價時間。不要建立工單。

使用全手動參數時填妥下列資料，先在 Demo 進行。請勿用教學佔位文字代替真實數字。

> 請為我的 Demo 帳戶建立一張 [券商商品代號] [BUY 或 SELL] 市價開倉工單，手數 [數量]，止損價 [SL]、止盈價 [TP]。使用最新報價作參考，回覆專屬確認連結和工單編號，由我自己核對。

## 5　本人確認及查回執

1. 在本機打開 AI 提供的連結，或到工作台按「在本機瀏覽器開啟待確認工單」。本機網址必須以 `http://127.0.0.1:18766/review/` 開始。在工作台本人確認密碼一行按「顯示」，將 8 位確認碼輸入本人確認頁。不要給 AI 或貼到聊天。**開啟、預覽、聊天答「確認」都不會送單。** 五次密碼錯誤會停止配對。工單最多有效 5 分鐘，同時只接受一張待審工單。
2. 核對 Demo / LIVE、帳號及伺服器、商品、方向、手數、參考價及預覽價、SL、TP、估計損失及保證金。可取消，或在預覽 60 秒內親自按確認。重新驗證價格、帳戶、持倉、風控和券商檢查後，Windows 才會發送一次交易請求。風險或保證金增加可能使舊預覽失效。
3. 請 AI 以工單編號查回執，並親自檢查 MT5 的交易及歷史。DONE 仍需核實成交與 SL/TP。PLACED、PARTIAL、UNKNOWN、SENDING 或中途斷線時，切勿再發一張。檢查成交、持倉、掛單和券商紀錄。需要時用主視窗「查看本地送單紀錄」及人工核對功能，人工解除只紀錄本人的確認，不會撤單或證明已成交。配對中止後從本機日誌和 MT5 核對。
4. 需要停止時按「立即停止接單並關閉」。已到達券商的請求及持倉不會自動撤回。電腦睡眠、終端關閉或斷網都會影響服務。停止後重新配對，舊連結不再可用。

## 初次驗收及排查

- 在交易時段以 Demo 先查報價、建立草案、取消及核對沒有成交。再由本人選擇一張 Demo 工單，逐項確認，按一次提交，對照 MT5 成交編號、手數、SL、TP。確認重新整理沒有第二筆交易。切換配對後測試舊連結失效。
- 連不到終端時，確認已登入交易帳戶、MT5 權限、正確 exe 和專用帳戶。沒有報價時，檢查市場開放時間、商品後綴、Market Watch、時鐘同步及連線。超過 15 秒的報價不會送單。
- 連結無法開啟時，核對配對是否仍生效、主機名、HTTPS、代理路由及使用的裝置。用手機不能連接 Windows 的 127.0.0.1。AI 沒有工具或被宿主阻擋時，不要把密碼貼到聊天嘗試補救。
- 交易前請閱讀 [測試範圍](qa/LINK-TESTS.md)。官方資料包括 [MetaTrader 5 設定](https://www.metatrader5.com/en/terminal/help/startworking/settings)、[order_check](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercheck_py)、[order_send](https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py) 及 [Cloudflare 測試通道限制](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)。
