# 四大天王 v7.4 RC6 安裝與升級

**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc6/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。


**[v7.4 快速交易 · 券商掃描及本機確認](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc6/QUICK.md)**　同機 OpenBot Server 已設定插件可請首席投資官核票後交首席交易官要求本機預覽。AI 無權確認送單。舊連結模式及純群組研究仍然可用。

## 只做研究

下載[完整 ZIP](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc6/downloads/Investment-Legends-v7.4-RC6-One-Click-Installer.zip) 後全部解壓。不要在 ZIP 預覽中直接啟動。Skills 安裝器需要 Python 3.9+。Windows 雙擊 Install-Windows.cmd，macOS 執行 Install-macOS.command，Linux 執行 sh install-linux.sh。選擇目標平台。不需要交易時跳過 Windows 的 MT5 安裝提示。

用雲端 AI 時將 [INSTALL-AI.txt](INSTALL-AI.txt) 貼到該 AI。六個資料夾在 skills/，獨立 ZIP 在 import/。請在真正執行的工作區安裝，並重開會話確認能載入技能。詳見 [平台指引](docs/PLATFORMS.md)。可以先問「請四大天王用不同角度分析我提供的資料，指出分歧與欠缺的證據，不建立交易工單」。

## 在同一台 Windows 電腦確認交易

Windows 電腦另需 Python x64 3.10–3.14、MT5 及運行中的工作台。請按 [MT5 連線指南](LINK-START.md) 設定。先在 Demo 測試。在 AI 聊天輸入「確認」不會送單，必須由本人核實網域並在專屬確認頁按下送出。預設「本機自動配對」不用設定網址、Token 或 HTTPS。請使用同一 Windows 使用者，讓本機 AI 執行下單專員的 Python 工具。本人確認頁須在這部電腦打開。此版本未通過實際券商驗收。

## 由 v7.0 RC2、v7.1 RC1 或 v7.1 RC2 升級

停止舊 Relay 和工作台，妥善備份本機資料及歷史紀錄。將新版本解壓到另一個資料夾。互動安裝時選擇 Upgrade，或在新資料夾執行 `python install.py --target hermes --upgrade`（把 hermes 換成已確認的宿主）。只有與已知原版雜湊一致的目錄才會自動備份及更新。若出現 CONFLICT，保留手動修改並先檢查差異。安裝後用相同目標加 --verify 核對檔案，再重開 AI 確認。四個研究角色保留原版，協調員與下單專員需要更新。啟動新工作台，詳閱 [四大天王試算](COUNCIL.md)。

用新版本的 Connect-MT5-Windows.cmd 安裝依賴。新連結功能使用獨立設定，不沿用舊 Relay token。不要向任何人分享確認密碼。
