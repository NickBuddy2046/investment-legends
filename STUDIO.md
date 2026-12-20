# 四大天王課堂工具　/　7.4 RC8

**[OpenBot.run 桌面版在此開始](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/OPENBOT.md)**。請直接按「連接交易室」及使用頻道指令。以下舊版 MCP 插件步驟另供支援該插件的環境使用。


**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。

## 導師先試一班

1. 派發 [學生離線包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/downloads/Investment-Legends-v7.4-RC8-Student.zip)。每位派一個座號，如 A01 至 A50。不要用帳號或電話。學員解壓、開 START.html、做完九題，在學習紀錄按「匯出座號成績」。
2. 學員透過班內原有私人渠道交回 JSON。導師解壓 [導師離線包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/downloads/Investment-Legends-v7.4-RC8-Teacher.zip)，打開 TEACHER.html。一次選取同班多份 JSON，檢查已收座號數及拒收數。座號重複保留最先匯入的一份。需要更正時先整理檔案，再清空並重匯。
3. 先重講答對率最低的題目，再請學員用自己的話講解判斷。列印前隱藏座號。資料留在本頁，重新整理會清空，換班前請清空。只收版本、座號和九題首次選項，能自行重做或修改，只宜作課堂回饋。這是離線班級統計，沒有雲端帳號、考勤或防作弊功能。
4. [導師流程及答案](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/classroom/INSTRUCTOR.md) 和原始碼均公開。不要把成績檔上載到 GitHub。

## Windows 試機

解壓 [完整測試包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/downloads/Investment-Legends-v7.4-RC8-One-Click-Installer.zip) 至新資料夾。只派離線包給初學者。完整包另含具備送單權的標準工作台。

- 先開 Check-Windows.cmd 檢查專用 Python、Tk、MT5 模組、Waitress 和已啟動的終端。缺少環境時照提示設定。此檢查不登入、不安裝、不改終端。
- 專用空倉 Demo 開好後，執行 Classroom-Windows.cmd。首次設定需要網絡。本人核對風險限制及券商代號。暫不勾 MCP，啟用合約後按「連線檢查」。見 Q01 要查交易時段、終端及時鐘，不能用其他網站的幣價替代。
- 測試手動預覽、重算和取消。關閉投影，按「私人覆盤」，對照原價及更新價格，解釋為何估算損失可能改變。最後結束配對。課堂模式沒有送單功能。
- 升級本機 Skills 可參閱 [AI 安裝](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/AI-SETUP.md)，用 --target openbot --upgrade --classroom。這不會更新已匯入 OpenBot 伺服器的六份技能。

## OpenBot 四席核票

這項試驗功能適合導師先做。沒有合適的本機 Server 或無法隔離六份密鑰，請停留在手動課堂練習和獨立點名，不能宣稱核票通過。

1. 按 [群組設定](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc8/OPENBOT.md) 核對同一頻道的首席投資官、首席交易官與四位研究員。備份自訂內容，再分別更新 [六份技能](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc8/downloads/Investment-Legends-v7.4-RC8-OpenBot.zip)，先用虛構資料點名。首席投資官仍要核對四個不同平台收件者、任務號及完成結果。
2. 在同一 Windows 網絡環境啟動 PeerFrame OpenBot Server，按 QUICK.md 加入本機端點白名單。插件連線用 http://127.0.0.1:18767/mcp 。勿把本機端口公開。僅在電腦打開雲端網頁並不足夠。
3. 回到課堂核對合約畫面，**停止投影**。勾「啟用本機 OpenBot MCP」及「六人協作（需 MCP）」。啟用合約前按「席位密鑰」，分別輸入下列角色，將密鑰分別放進對應私人插件連線。兩位主管各用新密鑰，不沿用單人設定。若平台需要連線後才可安裝，先在私人密碼管理器分開保存，再啟用合約後安裝。密鑰不交給 AI、不貼進對話。相同端點需要六條可獨立授權的連線。若平台只容許一條或所有 Bot 共用密鑰，停止這項測試。
4. 啟用合約後，按下表分配插件。每個操作選逐次確認，先核對參數。若工具列表仍舊，重新載入。每次配對模式改變都要重新核對。逐一查看「連線檢查」顯示曾收到的憑證，這不代表服務持續在線。

| Bot | 專用密鑰 | 可見工具 |
|---|---|---|
| 首席投資官 | cio | legends_scan、legends_tally |
| 首席交易官 | trader | legends_prepare |
| Warren Buffett | buffett | legends_vote |
| Jesse Livermore | livermore | legends_vote |
| Ray Dalio | dalio | legends_vote |
| Jim Simons | simons | legends_vote |

只 @ 首席投資官，貼以下指令。

> 四大天王用四席核票研究 BTC，先查我已核准嘅 Demo 合約。只分享匿名行情。四位各自投票，核對平台任務及最後報價。資料不足就觀望。四票同向而且條件仍然成立，先彈出課堂 Demo 預覽，由我核對同取消。禁止送單。

- 首席投資官首次掃描建立 180 秒會議。四席分別提交方向、證據、風險和資料缺口。最後用 legends_tally 重新查合約及行情。重新調 legends_scan 會開新會並清票。缺席、觀望、分歧或過期都停。資料不足時 WAIT 是有效學習結果，勿為顯示預覽而誘導同意。
- 核票模式只在 MCP 和核票選項同時啟用時生效，並停用該視窗手動預覽。預設勾選六人協作，仍需另行開啟 MCP。單純手動練習不開 MCP。插件無法確認送單。
- 每個密鑰只代表一席。無法保證不同人或不同模型操作，亦無法核實證據真偽。密鑰外洩請結束所有配對，按相應設定，拒絕顯示後選擇重設，再更新插件。不要在共用 Windows 帳戶上保存私人憑證。

## 覆盤資料

記錄預覽、重算、取消、完整核票結果及研究文字。標準快速工作台另按預覽編號讀取本機送單回報。沒有自動跟蹤平倉、佣金、實際損益或全戶歷史。回執不明查 MT5，切勿重送。失敗或未完成的會議不一定有紀錄。

本機 Windows 使用者的 %LOCALAPPDATA%\InvestmentLegends 下，study-class.sqlite3 和 study-desk.sqlite3 分開保留最近 200 項，跨帳戶，未另行加密。不要在研究文字填寫私隱。若要清除，關閉工作台後只清除對應 study 檔。**不可刪除 demo-attempts.sqlite3 等送單紀錄。**
