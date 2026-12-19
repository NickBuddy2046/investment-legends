> **7.1 新功能**　[對話確認連結設定和驗收](../LINK-START.md) 支援 Demo 及另行啟用的 LIVE。下方舊版 JSON 和 Relay 的交易限制不變。

# v7 更新：本機與雲端 MT5 Bridge

本文件其餘部分為原有本機 JSON 操作，仍可使用。**v7 可選的一鍵配對及自動同步**見 [bridge/BRIDGE-START.md](../bridge/BRIDGE-START.md)。Bridge 不改真倉、遠端批准、現有風控及本機確認的限制。

# MT5 Demo Trade Desk｜Windows 本機安裝

本功能是下單專員的可執行本機端，採用官方 MetaTrader5 Python API。不會替你登入帳號、索取密碼或改 MT5 設定；可選啟動本機 Relay 及測試 Tunnel；安裝技能本身不啟用交易。此版只支援 Demo 市價新單（需 SL/TP），不支援真倉、Contest、掛單、加倉、反手、平倉或自動管理。禁止使用真倉終端做驗收。這是待實際 Demo 整合驗收的候選版。

## 一次性設定（有明確意願才做）
1. Windows x64，安裝 CPython x64 3.10–3.14（建議 3.12，含 Tcl/Tk、pip、venv）及正確券商的 MT5。使用專用、**從未登入真倉**的 Demo 終端，避免在操作期間切換帳號或使用其他 EA。先在 MT5 手動登入自己的 Demo，不要把密碼交給 AI。
2. 雙擊根目錄 `Connect-MT5-Windows.cmd`（會檢查依賴，必要時呼叫 `Setup-MT5-Windows.cmd`），閱讀依賴說明並批准。它只在 `%LOCALAPPDATA%\InvestmentLegends\mt5-venv` 安裝指定 `MetaTrader5==5.0.6231` 及依賴（需網路，官方 PyPI Windows wheel；未捆綁執行檔）。不需要管理員；已有 venv 會重用。若 Python wheel 不相容、網路不可用或 import 失敗，停止並排查。
3. 如果只要行情，無需開啟交易權限。要測試 Demo 送單，僅在專用 Demo 終端進入 Tools > Options > Expert Advisors，確認 Allow Auto Trading，取消預設勾選的 Disable automatic trading through the external Python API；保留切換帳號時停用交易等保護。不要為此啟用 DLL、WebRequest 或調整真倉設定。完成 Demo 測試後可關閉外部交易權限。
4. 打開 `TradeDesk-Windows.cmd`，選擇專用 `terminal64.exe`、連接；確認畫面所顯示的本機帳號、server、幣別與 Demo 模式。如果有多個終端要確認路徑，程式也會比對 MT5 回傳的終端目錄。下單前須空倉且沒有任何掛單（整個帳戶），避免與其他 EA/netting 持倉互相影響。

## 匯出市場數據
- 在 Market Watch 手動加入精確商品（例如 XAUUSD 或 XAUUSD.r，不自動猜後綴），Trade Desk 的 symbol 填相同名稱，按「匯出行情 JSON」。含 Bid、Ask、tick UTC、point、tick size、D1/H4/H1/M15 已完成 bar（pos=1）及資料不足提示；不含帳號、餘額、server、持倉或密碼。市場停盤可能有舊報價，AI 必須核對時間，不當成現價。
- 本地有 shell 的 AI，在用戶明確許可後可讀同一套程式：PowerShell `& "$env:LOCALAPPDATA\InvestmentLegends\mt5-venv\Scripts\python.exe" .\snapshot.py --symbol XAUUSD --out market.json --terminal "C:\實際目錄\terminal64.exe"`（在 mt5 目錄，替換為真實路徑及代號，已存在檔案不覆蓋）。或使用本資料夾 `MarketSnapshot-Windows.cmd --symbol XAUUSD --out market.json --terminal "C:\實際目錄\terminal64.exe"`（參數需替換）。這只讀行情、不會呼叫下單。雲端 AI 可由用戶手動上載 JSON，或使用已配對的 HTTPS Bridge。

## 用戶指定交易 → 工單 → 本地確認
1. 確認自己選定的 symbol、BUY/SELL、lots、SL/TP **絕對價格**、參考 Ask（BUY）或 Bid（SELL）；下單專員按 `skills/legends-execution/references/ticket.md` 整理，或你在 GUI 「本地建立工單」輸入。工單不等於批准。只接受 `DEMO`、UUIDv4、UTC 時間、最長10分鐘的 JSON；範例刻意過期，不可發單。
2. 在本地填風控。預設只是 Demo 工具示例：允許 XAUUSD、0.01 lot 上限、Equity 風險比例0.5%、點差及價差偏離各0.50 **報價價格單位**、deviation 10 **券商 points**、成本緩衝1 **帳戶幣別**、最多使用25% free margin。務必依該券商合約和使用者的本地測試要求核對，絕不把 USD 當 cent；數值不由 AI 工單覆寫。風險比例最高2%、margin fraction最高0.5是本版硬限制。止損損失由 `order_calc_profit` 以帳戶幣別估算，含不利入場緩衝及本地成本預留，並非最壞情境保證。市場執行 deviation 未必是成交價硬上限。
3. 匯入工單，按「預覽 / order_check」。程式核對 Demo 帳號、券商合約、exact symbol、手數限制及步進、報價新鮮度（15秒）、SL/TP 方向及距離、spread、價格偏離、FOK/IOC、保證金、風險及已存在委託。拒絕時不改大風控或縮減單量來繞過，只重新核對。
4. 親自閱讀完整預覽，輸入 `DEMO <畫面顯示的帳號>`，按送出及最終確認。預覽有效60秒、工單須仍有效；送單前重新檢查帳號、價格、成本風險、持倉及 broker check。市場快速變動可能需要多次**重新預覽**，但不能重送已提交工單。程式用 SQLite 先記錄唯一 ID，才呼叫一次 `order_send`；無背景程式或遠端下單 API。
5. `DONE` 表示 broker 回報成功及有 deal/order ID，仍須查實際成交、手數、SL/TP；`PARTIAL`／`PLACED`／`UNKNOWN` 或逾時必須查 MT5 history、orders、positions；不可猜成功／失敗或自動重試。若出現未確認狀態，阻止下一筆送單。只在**本人已確定**終端歷史及持倉情況後，用本地「人工核對」按鈕輸入 ID、核對證據及 `RECONCILE <ID>`，保留原始結果；這是用戶聲明，不是自動券商核實，原工單永不能重送。只可由用戶在 MT5 自行平倉／管理 Demo 持倉。本機紀錄 `%LOCALAPPDATA%\InvestmentLegends\demo-attempts.sqlite3` 有帳戶識別資料，不要直接上傳給 AI。

## 邊界及故障
- 雲端 AI 無法直接訪問 Windows MT5；可用本版已實作的 Bridge 交接行情及草案（見上方指引）。選用時 Relay 在 loopback 監聽，只有用戶另行啟用 HTTPS 才對外可達；無遠端執行或批准 API。也可繼續用人工 JSON。
- 這不是抵抗同一 Windows 使用者帳戶下惡意程式的沙盒；有完整系統權限的 AI 可繞過本工具直接調用其他程式，因此不要給 AI unrestricted terminal／GUI 操作權限。人手確認是本程式操作流程，而非 OS 安全隔離。MT5 端的帳戶切換／其他 EA 競爭與成交延遲不能完全消除，因此只用專用 Demo 終端。
- 支援 FOK／IOC；不接受只支援 RETURN 或不允許同時附加 SL/TP 的券商。資料不足、權限不符、已有倉位、價格移動或預覽過期會拒絕。此版未測實際 Windows MT5／券商，先按 QA 清單完成 Demo 驗收，不能當作真倉交易工具。

## 官方文件
https://www.mql5.com/en/docs/python_metatrader5
https://www.mql5.com/en/docs/python_metatrader5/mt5ordersend_py
https://www.mql5.com/en/docs/python_metatrader5/mt5ordercheck_py
https://www.mql5.com/en/docs/constants/tradingconstants/orderproperties
https://www.mql5.com/en/docs/constants/environment_state/accountinformation
https://www.metatrader5.com/en/terminal/help/startworking/settings
https://pypi.org/project/MetaTrader5/5.0.6231/
