# 四大天王試算與 BTC 診斷

**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。


**[v7.4 快速交易 · 券商掃描及本機確認](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/QUICK.md)**　同機 OpenBot Server 已設定插件可請首席投資官核票後交首席交易官要求本機預覽。AI 無權確認送單。舊連結模式及純群組研究仍然可用。

v7.4 RC9 是測試候選版。先用專用 Demo。沒有完成實際券商或各 AI 宿主驗收，勿用真倉驗收。四個角色是 AI 研究方法，未必是四個獨立模型。程式不會自動開倉。

## 先升級，再配對一次

1. 先核對舊工單與 MT5 歷史，停止舊工作台。把下面整句交給同一 Windows 使用者的本機 AI 工具。無需自行輸入計算指令。
   
   > 請按 https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/AI-SETUP.md 升級至 v7.4 RC9，用 --upgrade 備份更新未修改的 Skills，開啟新版工作台，核對 legends-council 和 legends-execution 均為 7.4-rc9，停在配對前。不要登入、改權限、建立工單或交易。

2. 手動安裝可下載 [RC1 ZIP](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/downloads/Investment-Legends-v7.4-RC9-One-Click-Installer.zip)，解壓到新位置，執行 Install-Windows.cmd，升級時選 Y。保留有衝突的自訂檔案。重開 AI 新會話。舊版工作台不支援新版試算工具。
3. 在新版工作台連接專用 Demo，按「BTC 報價診斷 / 選擇」。清單列出候選商品和報價狀態。核對 BTC 的完整代號、報價貨幣、合約大小和交易時段。選取未訂閱的商品會將它加入市場報價。等 Bid、Ask 更新，再檢查。請勿把 Bitcoin Cash 或 ETF 當成 Bitcoin。
4. 核對最大手數、淨值風險、點差和偏離。預設最大 0.01 手、點差 0.50、偏離 0.50 只是示例。BTC 的報價單位、合約與黃金可不同。程式不會自動提高限制。全帳戶須沒有持倉或掛單。
5. 點「對話確認連結」，勾選「四大天王試算」，保留本機自動配對，勿勾 LIVE。啟動後按畫面輸入 DEMO 加空格及本人模擬帳號。每次配對都要重新授權。只讓 AI 執行指定工具，勿授權它操作工作台、確認頁、憑證或券商 API。

## 直接對 AI 說

- 查原因用「只診斷 Demo BTC 報價、交易狀態、點差和最小手數，列出其他候選，不建立工單。」
- 測試試算用「Demo 買 BTC，交四大天王計 SL、TP 同手數，只畀我預覽連結。」已開啟試算後也可簡稱「Demo 買 BTC」。
- 已有止損時可說「Demo 賣 BTC，止損用我指定的價格，止盈 3R，手數按風控計。」請直接在句中填入本人決定的有效止損價。
- 想查結果用「只查剛才工單回執，不要重送。」

四個角色使用同一份已完成 M15 資料評估商品及成本、價格結構、風險情境及波幅。AI 選擇有依據的失效位算法、回報風險倍數和風險份額，清楚說明原因。缺數據或條件不合時可以等待。用戶指定的數值優先，不能自動修改超額手數。

## 試算方法和最後確認

- BUY 取最新 Ask，SELL 取最新 Bid。1R 是試算價與 SL 的絕對差額。3R 表示從試算價往獲利方向移動三倍差額，再對齊最小跳動。成交價尚未確定，實際比例會有差異。
- 結構法取最近 10 根已收 M15 的最低或最高價外一個最小跳動。波幅法用最近 14 根 M15 真實波幅的簡單平均乘以指定倍數。兩者均需 21 根已收 M15 供分析。
- 手數在本機按淨值風險上限乘以 AI 選擇的預算份額，考慮成本緩衝、偏離、deviation、券商手數步進及保證金，往下取可用手數。最小手數仍超額便停止。止損無法保證最大損失。
- 打開本人連結，在正確本機頁輸入工作台的 8 位碼。按最新行情重算，核對最終價格、手數與風險。首次測試選取消。頁面可按「按最新報價重算」，舊確認即失效。僅本人按送出才嘗試一次。送單前如價格或風險觸發重新預覽，需再核對。結果不明先查終端，切勿重送。取消待確認工單不會取消已到達券商的交易。

## BTC 報價過期

超過 15 秒的報價不能用來建立工單或送單。檢查 MT5 的市場報價是否跳動、規格中的該日交易時段、Demo 伺服器連線和 Windows 時鐘。其他合約有新報價時仍需本人核對選擇、重配，不會自動替換。只有舊報價不能判定是休市、券商限制或同步故障。不會用交易所網價代替券商報價，也不會等開市後偷偷送出。

[MT5 報價](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfotick_py) · [合約規格](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfo_py) · [K 線](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesfrompos_py) · [損益估算](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py) · [預檢](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercheck_py)
