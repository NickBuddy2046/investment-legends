# v7.4 RC9　四大天王快速交易

**[OpenBot.run 桌面版在此開始](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/OPENBOT.md)**。請直接按「連接交易室」及使用頻道指令。以下舊版 MCP 插件步驟另供支援該插件的環境使用。


**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。

**[RC9 導師指引 · 班級統計、課前自檢、四席核票及私人覆盤](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/STUDIO.md)**　開啟核票時必須按此指引設定六條獨立連線。首次設定兩位主管須用新憑證。

**首次請用獨立、無持倉及掛單的 Demo。** 這是測試版，尚未完成券商或 OpenBot 實機驗收。不要交出交易密碼、密鑰、桌面控制權或要求 AI 按確認。

## 第一次設定

1. 關閉舊工作台，讓在 MT5 同一 Windows 使用者下工作的安裝助手執行以下指示。無本機權限可用 [完整安裝包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/downloads/Investment-Legends-v7.4-RC9-One-Click-Installer.zip)，解壓至新位置，執行 Install-Windows.cmd，按畫面升級並設定工作台。
   
   > 請根據 https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/AI-SETUP.md 安裝或升級 v7.4 RC9 的 Windows MT5 工作台。我用 PeerFrame OpenBot，工作台及便攜副本用 --target openbot --upgrade --open。備份原版技能，保留自訂檔、Bot 人設及記憶。確認快速交易按鈕後停下，不代我登入、配對、啟用真倉或交易。

2. 自行登入專用 MT5 Demo。工作台按「偵測已開啟 MT5」→「連接 / 檢查」。核對帳戶和伺服器，按合約設定手數、淨值風險、最大點差及偏離。不要為了過關盲目提高限制。
3. 按 **快速交易 · 掃描合約**，輸入 BTC 或黃金，再按「掃描 MT5 帳戶商品」。只找到一個候選時自動選取，多個候選要本人揀。核對完整代號、幣別、合約大小及最小手數。要接首席投資官就勾「啟用本機 OpenBot MCP」。按「啟用此合約」，在工作台本人輸入畫面所示的 DEMO 加帳號。每次啟用只限一個合約，不設固定時限。關窗即停，換商品或帳戶要重新啟用。
4. **先試本機**。按 BUY 預覽或 SELL 預覽，核對後按「取消預覽」。這兩個手動按鈕用 M15 結構止損、2R 目標及本機風險預算的一半作測試，並非四位 Bot 的判斷。未啟用插件也可操作。

## 六個角色連接本機

先讀 [群組設定](OPENBOT.md)，完成點名後再按 [角色權限表](STUDIO.md) 分配六條私人連線。必須在啟用合約前設定。首席投資官只負責掃描及核票，四席各投一票，首席交易官只可請求本機預覽。未接妥請選 [手動路線](WORKSTATION.md)。

同機 OpenBot Server 如支援本機插件，須在其環境的 OPENBOT_PLUGIN_LOCAL_ENDPOINTS 包含 http://127.0.0.1:18767/mcp 後重啟 Server，保留原有項目。勿公開端口。勾選工作台「啟用本機 OpenBot MCP」及「六人協作（需 MCP）」。停止投影，按「席位密鑰」逐一配對，Bearer token 只填在對應插件的密鑰欄。本人啟用合約後逐一檢視工具，設定預覽逐次確認，再用「連線檢查」核對。不支援分配獨立連線便停用插件，勿共用憑證。

## 券商代號如何核對

- 在本人使用的終端查全部商品，包括未加入市場報價的候選。BTC 預設對應美元合約，辨認 BITCOIN、BTCUSD.m、XBTUSD 等常見名稱，核對商品描述、基礎幣別、盈虧幣別及合約類型。不把 BCH、ETF、USDT 當 BTCUSD。黃金、白銀和常見外匯可用簡稱或貨幣對。特殊指數、非美元標的或未辨認的後綴請填券商完整代號並自行核對合約。
- 市價單、SL、TP、方向、交易權限、21 根已收 M15、點差、保證金和手數均需通過檢查。報價超過 15 秒就停。已選合約停報價時不會跳去另一個合約。出現「無候選」請核對帳戶商品規格，未有新報價則查市場報價、交易時段和 Windows 時鐘。
- 插件只回傳選定合約的行情、規格及預覽狀態。群組不會取得帳戶編號、餘額或確認網址。預覽請求無法證明四人已到齊，首席投資官須自行核實回執。工作台只信任本機核對及本人的最後選擇。同一 Windows 使用者的程式可要求預覽，請勿授權 AI 控制鍵鼠、工作台或直接呼叫券商 API。
- LIVE 交易會影響真實資金，預設關閉，須另行勾選、核對真倉並輸入 LIVE 加帳號，群組還須本人明確指明 LIVE。測試請只使用 Demo。舊的「對話確認連結」仍有獨立驗證碼，和新模式分開使用。

[OpenBot 本機插件說明](https://peerframe.github.io/openbot-website/zh-cn/plugins/quickstart/) · [MT5 商品清單](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolsget_py) · [商品規格](https://www.mql5.com/en/docs/python_metatrader5/mt5symbolinfo_py)
