# 四大天王 · OpenBot 群組測試版 v7.4 RC3

**[RC3 · Demo 下單及雙向預檢](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/DEMO-ORDERS.md)**　用戶明確要求在 Demo 實際送單時，使用 Demo-Trading-Windows.cmd，或將安裝指令的 --open 換成 --demo-orders。只供預覽的課堂模式仍用 --classroom。三個參數互斥。本人啟用及逐單確認，禁止 AI 代按。

**[RC3 導師指引 · 班級統計、課前自檢、四席核票及私人覆盤](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/STUDIO.md)**　開啟核票時必須按此指引設定五條獨立連線。一般單一主持人流程只適用於未開核票的模式。

**[v7.4 快速交易 · 券商掃描及本機確認](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/QUICK.md)**　同機 OpenBot Server 已設定插件可請主持人直接要求本機預覽。AI 無權確認送單。舊連結模式及純群組研究仍然可用。

已經有四位 Bot，就保留佢哋嘅名字、記憶同原有設定。指定一位常用助手做主持人。全程可先用虛構資料，毋須 MT5、固定網址、Python 或交易密碼。

**[下載群組包 ZIP](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc3/downloads/Investment-Legends-v7.4-RC3-OpenBot.zip)**　·　[只取通訊測試指令](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc3/openbot/01-CHECK.txt)

## 1　先確認主持人叫得到四位

1. 打開 OpenBot 群組頻道，從頂部成員選單確認主持人及以下四位都已入群。左邊同一個分類之下的私人對話未必屬同一頻道。未有團隊時，才在工作區建立欠缺的成員並加入。只得一位 AI 想自己分角色研究，可繼續用 [本機版](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/AI-SETUP.md)。
2. **只 @ 主持人**，貼上 ZIP 內的 `01-CHECK.txt`。這個步驟可在匯入前做。主持人會按完整名稱核對本輪可委派名單，有重名或別名先核對實際成員。不要同時 @ 五位，以免重複啟動。
3. 查看平台任務紀錄。應有四位不同收件者、四個不同的任務編號、同一代號及各自完成的回覆。只有一則整理好的四段文字不足以驗收。通訊通過只代表叫得到四位。

## 2　每位只匯入一份

解壓後，在對應 Bot 的技能管理匯入該資料夾中的 `SKILL.md`，完成審核、分配並確認狀態為「已驗證」。保留原有人設及其他設定。如已有同名技能，先備份及比較內容，不要直接覆蓋。群組包是精簡的研究指引，完整本機版另含程式及參考資料。

| 現有成員 | ZIP 內的檔案 | 工作 |
|---|---|---|
| 主持人 | legends-chair/SKILL.md | 點名、委派、核對及總結 |
| Warren Buffett | legends-buffett/SKILL.md | 資產性質及成本 |
| Jesse Livermore | legends-livermore/SKILL.md | 趨勢及失效條件 |
| Ray Dalio | legends-dalio/SKILL.md | 宏觀情境及流動性 |
| Jim Simons | legends-simons/SKILL.md | 樣本、波幅及統計局限 |

## 3　再測技能

在同一群組選取主持人的 @ 提及，接著貼上這句。

> 四大天王點名測試。用虛構收市價 100、102、105，請四位各用已驗證的對應技能指出一個不能得出的結論。核對獨立任務紀錄，逐位列出回覆同缺席原因。禁止代答、連 MT5 或下單。

核對每份回覆能否對應角色、會議、證據、風險及未知因素。技能狀態要以各 Bot 檔案為準。點名成功後可用以下指令。

- **單人**　「只請 Jim Simons 檢查呢份數據夠唔夠做統計，唔好開會。」
- **四人**　「四大天王一齊研究 BTC。只用我附上嘅同一份匿名行情，列出共識、分歧及缺少嘅資料。唔好落單。」
- **快速複核**　只限已接上本機工具並保存正式會議的環境。由主持人在 180 秒內核對新報價及同一批 M15 資料，變化超限便停止。純群組沒有此功能。詳見 [本機工具指引](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc3/skills/legends-council/references/team.md)。

## 卡住時先查這裏

| 現象 | 處理 |
|---|---|
| 有 Bot 但名單少一位 | 確認是同一群組，並檢查該成員是否使用工作電腦執行。PeerFrame 這個版本不接受委派給這類成員。可直接 @ 該成員做手動測試，保留原設定。 |
| 找不到委派工具 | 先看平台版本及主持人權限。可手動逐位 @，標記為手動回覆。不能報自動點名成功。 |
| MISSING_SKILL | 回到該 Bot 的檔案查看技能是否已分配、通過審核及啟用。 |
| 只回了三份或逾時 | 報已完成的人數和缺席者，先核對原任務，避免重派。 |
| BTC 沒有新報價 | 四個 Bot 不能補回券商未更新的 tick。回到本機私人對話檢查正確的券商代號、交易時段及報價時間。過期就停。 |

## 如何銜接本機 MT5

以下為沒有啟用快速交易插件的做法。群組沒有交易權。勿貼帳戶、餘額、完整 inspect、配對資料或確認連結。若已在自己 Windows 工作台配對 Demo 並啟用四大天王試算，另開同機私人對話說「Demo 買 BTC，按已授權設定試算 SL、TP、手數，等我確認」。往來資料不會自動跨對話傳送。試算使用工作台規則及新報價，四位的回覆無法代你批准。只測群組就停在第 3 步。

依據 PeerFrame 的 [頻道說明](https://peerframe.github.io/openbot-website/zh-cn/manual/channels/)、[技能管理](https://peerframe.github.io/openbot-website/zh-cn/manual/bots/) 及 [委派規格](https://github.com/Peerframe/openbot/blob/4289027cfa24d812f8977ca7a16b18e7ae4dbe55/docs/ASYNC_COLLABORATION.zh-CN.md)。其他同名產品或版本須以實際工具為準。
