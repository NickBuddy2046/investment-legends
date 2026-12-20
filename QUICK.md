# v7.4 RC3　四大天王快速交易

**[RC3 · Demo 下單及雙向預檢](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/DEMO-ORDERS.md)**　用戶明確要求在 Demo 實際送單時，使用 Demo-Trading-Windows.cmd，或將安裝指令的 --open 換成 --demo-orders。只供預覽的課堂模式仍用 --classroom。三個參數互斥。本人啟用及逐單確認，禁止 AI 代按。

**[RC3 導師指引 · 班級統計、課前自檢、四席核票及私人覆盤](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/STUDIO.md)**　開啟核票時必須按此指引設定五條獨立連線。一般單一主持人流程只適用於未開核票的模式。

**首次請用獨立、無持倉及掛單的 Demo。** 這是測試版，尚未完成券商或 OpenBot 實機驗收。不要交出交易密碼、密鑰、桌面控制權或要求 AI 按確認。

## 第一次設定

1. 關閉舊工作台，讓在 MT5 同一 Windows 使用者下工作的安裝助手執行以下指示。無本機權限可用 [完整安裝包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc3/downloads/Investment-Legends-v7.4-RC3-One-Click-Installer.zip)，解壓至新位置，執行 Install-Windows.cmd，按畫面升級並設定工作台。
   
   > 請根據 https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc3/AI-SETUP.md 安裝或升級 v7.4 RC3 的 Windows MT5 工作台。我用 PeerFrame OpenBot，工作台及便攜副本用 --target openbot --upgrade --open。備份原版技能，保留自訂檔、Bot 人設及記憶。確認快速交易按鈕後停下，不代我登入、配對、啟用真倉或交易。

2. 自行登入專用 MT5 Demo。工作台按「偵測已開啟 MT5」→「連接 / 檢查」。核對帳戶和伺服器，按合約設定手數、淨值風險、最大點差及偏離。不要為了過關盲目提高限制。
3. 按 **快速交易 · 掃描合約**，輸入 BTC 或黃金，再按「掃描 MT5 帳戶商品」。只找到一個候選時自動選取，多個候選要本人揀。核對完整代號、幣別、合約大小及最小手數。要接主持人就勾「啟用本機 OpenBot MCP」。按「啟用此合約」，在工作台本人輸入畫面所示的 DEMO 加帳號。每次啟用只限一個合約，最長八小時。關窗即停，換商品或帳戶要重新啟用。
4. **先試本機**。按 BUY 預覽或 SELL 預覽，核對後按「取消預覽」。這兩個手動按鈕用 M15 結構止損、2R 目標及本機風險預算的一半作測試，並非四位 Bot 的判斷。未啟用插件也可操作。

## 將 OpenBot 主持人接到工作台

適用於可在同一 Windows 網絡環境存取工作台的 PeerFrame OpenBot **Server**。只在同一部電腦開瀏覽器並不足夠。雲端、容器及 WSL 的 localhost 可能指向別處。連不到時用上方本機模式，不要公開端口或將金鑰貼在頻道。

1. 依 [群組教學](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/OPENBOT.md) 完成四位點名。未開核票才可保留 v7.2 的四份研究員技能，更新主持人的 [legends-chair/SKILL.md](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc3/openbot/legends-chair/SKILL.md)，確認狀態已驗證。
2. 在啟動 OpenBot Server 的環境加入本機端點白名單 `OPENBOT_PLUGIN_LOCAL_ENDPOINTS=http://127.0.0.1:18767/mcp` 後重啟 Server，保留原有項目。託管版本若不能設定，請用本機預覽。不要改用公網轉發。
3. 保持已啟用的快速交易視窗開啟。按「插件設定」查看專用 Bearer token，只貼到 OpenBot 插件管理的密鑰欄。端點填 `http://127.0.0.1:18767/mcp`。預覽工具、安裝，只分配給主持人，再啟用。掃描 `legends_scan` 選唯讀，顯示預覽 `legends_preview` 選逐次確認。這個平台確認只容許彈出預覽。若更換 token 須重新安裝連接。
4. 群組只 @ 主持人，先測一遍。

   > 只用 legends_scan 檢查 BTC，回報實際代號、Bid、Ask、報價 UTC 和可用方向。不要開預覽或下單。

   成功後才試以下指令。

   > 四大天王分析 BTC。四位回覆齊後，最後再掃 MT5 實際合約同最新價。條件合適先彈 Demo 預覽，自動計 SL、TP 同手數，由我本人確認。唔合適就等。

5. 在 MT5 電腦核對帳戶、DEMO/LIVE、方向、合約、手數、止損、止盈、風險與保證金。**首次按取消**。實際按「確認送出」會立即嘗試一次市價單。預覽有效 60 秒，按「按最新價格重算」令舊預覽失效，換 M15 要重新分析。結果不明時先查 MT5 歷史，切勿重送。止損和預算不能保證實際損失。

## 券商代號如何核對

- 在本人使用的終端查全部商品，包括未加入市場報價的候選。BTC 預設對應美元合約，辨認 BITCOIN、BTCUSD.m、XBTUSD 等常見名稱，核對商品描述、基礎幣別、盈虧幣別及合約類型。不把 BCH、ETF、USDT 當 BTCUSD。黃金、白銀和常見外匯可用簡稱或貨幣對。特殊指數、非美元標的或未辨認的後綴請填券商完整代號並自行核對合約。
- 市價單、SL、TP、方向、交易權限、21 根已收 M15、點差、保證金和手數均需通過檢查。報價超過 15 秒就停。已選合約停報價時不會跳去另一個合約。出現「無候選」請核對帳戶商品規格，未有新報價則查市場報價、交易時段和 Windows 時鐘。
- 插件只回傳選定合約的行情、規格及預覽狀態。群組不會取得帳戶編號、餘額或確認網址。預覽請求無法證明四人已到齊，主持人須自行核實回執。工作台只信任本機核對及本人的最後選擇。同一 Windows 使用者的程式可要求預覽，請勿授權 AI 控制鍵鼠、工作台或直接呼叫券商 API。
- LIVE 交易會影響真實資金，預設關閉，須另行勾選、核對真倉並輸入 LIVE 加帳號，群組還須本人明確指明 LIVE。測試請只使用 Demo。舊的「對話確認連結」仍有獨立驗證碼，和新模式分開使用。

[OpenBot 本機插件說明](https://peerframe.github.io/openbot-website/zh-cn/plugins/quickstart/) · [MT5 商品清單](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolsget_py) · [商品規格](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfo_py)
