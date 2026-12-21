# Investment Legends 四大天王 · v7.4 RC9.6.5

**[一句提問、六人協作、一次確認或自動確認](OPENBOT.md)**

RC9.6.5 測試版。修正 Alpari Demo 報價較疏時嘅校時誤判。用 @ 選聯席秘書，四席分析後由聯席交易官覆核。Demo「OpenBot 一句落單」支援「幫我buy 0.01 EURCHF」。小數手數放在品種前可省略單位，放在品種後須加「手」或 lot。啟用期間明確指令可自動送單。只查行情請問「GBPCHF 點睇？」。升級需同步六個角色技能及私人頻道指令。連接交易室後可直接問「今日納指點睇？」或「美油可以買嗎？」。系統會對照券商合約，多個候選先問清楚。[睇選擇方法](OPENBOT.md)。

Demo「OpenBot 一句落單」接受「幫我買一張 EURUSD」等單筆指示，可持有不同品種，同一品種限一倉。自動單按工作台回執回報成交狀態、實際成交價和手數及要求的止損止盈。結果未明請查 MT5，切勿重送。安裝不會啟用交易。Demo 首次配對後可以直接在「四大天王 AI 交易室」對聯席秘書講「幫我買黃金」。只有主動啟用「OpenBot 一句落單」的 Demo 可以根據聊天原句自動送單，每張上限 0.01 手，即使有反對票仍可執行。一般提問不會自動送單。真倉仍需另行授權。詳見 [操作及限制](OPENBOT.md)。

**[RC9 多標的交易室新手教學](OPENBOT.md)**　選擇交易室時可留空標的，連接後每次直接問。下文的預先選擇商品、單一合約及 MCP 設定只供舊模式。

**[OpenBot.run 桌面版在此開始](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/OPENBOT.md)**。請直接按「連接交易室」及使用頻道指令。以下舊版 MCP 插件步驟另供支援該插件的環境使用。


**[四大天王 ｜ MT5 交易工作台及示範流程](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/WORKSTATION.md)**　統一入口 MT5-Workspace-Windows.cmd，安裝參數 --workstation。按 MT5 識別帳戶，真倉須另外本人啟用。舊版專用入口仍保留。

**[RC9 導師指引 · 班級統計、課前自檢、四席核票及私人覆盤](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/STUDIO.md)**　開啟核票時必須按此指引設定六條獨立連線。首次設定兩位主管須用新憑證。

## 開課由這裏開始

**[下載學生離線練習](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/downloads/Investment-Legends-v7.4-RC9-Student.zip)**　·　[導師開班手冊及驗收清單](classroom/INSTRUCTOR.md)　·　[版本檢討](REVIEW.md)

離線包只含網頁和說明書。導師要接 MT5 Demo，請從完整版的 Classroom-Windows.cmd 開啟，這個入口沒有送單功能。下方是獨立的交易工作台，包含實際送單功能，未經券商實機驗收。

**[v7.4 快速交易 · 券商掃描及本機確認](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/QUICK.md)**　同機 OpenBot Server 已設定插件可請聯席秘書核票後交聯席交易官要求本機預覽。AI 無權確認送單。舊連結模式及純群組研究仍然可用。

## OpenBot 群組 · 用返你已有嘅四位 Bot

[安裝步驟及點名測試](OPENBOT.md) · [下載六份群組技能](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/downloads/Investment-Legends-v7.4-RC9-OpenBot.zip) · [Hermes profiles 及本機核對](skills/legends-council/references/team.md)

先在群組只 @ 聯席秘書，按成員名單派發獨立任務。無須更改人設或交易設定。群組只作研究。單一 AI 可以繼續用下方本機版。

## 四大天王試算

[BTC 診斷、試算及升級](COUNCIL.md) · 本人配對時勾選「四大天王試算」後，說「Demo 買 BTC」即可要求自動計算 SL、TP 和手數。已有 SL 和 3R 時直接按最新報價換算。每筆均需本人核對。舊報價或超出限制不送單。

## 讓本機 AI 幫你安裝

把以下整段貼給能在同一台 Windows 電腦執行指令的 AI。一般首次安裝免手動解壓、選數字或逐項按 Y。作業系統或 AI 平台仍可能要求授權。

```text
請按 https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/AI-SETUP.md 幫我在這部 Windows 電腦安裝四大天王六個 Skills 及 MT5 工作台，缺少 Python 可安裝用戶版。請核對檔案並開啟工作台，停在 Demo 配對前。不要登入、改交易權限、啟用真倉或下單。
```

[AI 安裝步驟](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc9/AI-SETUP.md) · 請先裝好你使用的 AI 和券商 MT5 桌面版。純網頁聊天無法直接安裝到你的電腦。只試分析時可要求「只安裝六個 Skills」。安裝完成後，Demo 登入、權限及配對由本人操作。

## 手動安裝及說明

[下載 Windows / AI 完整安裝包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/classroom-v7.4-rc9/downloads/Investment-Legends-v7.4-RC9.6.5-One-Click-Installer.zip) · [安裝與升級](START-HERE.md) · [AI 安裝指令](INSTALL-AI.txt) · [MT5 連線及本人確認](LINK-START.md)

巴菲特、利佛摩、達利歐及西蒙斯四個研究角色各自分析，再由協調員整合觀點。只有用戶明確指定交易方向、商品和參數或授權試算時，工單專員才準備草案。研究角色依公開方法設計，與相關人物及機構沒有官方關係。只供研究及教育，沒有收益保證。

## 同一部 Windows 電腦即可連接

**本機 AI 工具、MT5 和確認瀏覽器使用同一個 Windows 帳戶。** 不需要申請網址、配置 HTTPS、安裝 Cloudflare 或手動輸入 Token。AI 模型可以使用雲端推理，但執行下單專員 Python 程式的工具必須在此電腦上運作。純網頁聊天、獨立的 WSL 或雲端容器不能直接使用此本機配對。

1. 在 Windows 下載並解壓完整套裝，執行 `Install-Windows.cmd`，選擇安裝 Skills 並啟動 MT5 工作台。已裝用戶可直接開 `Connect-MT5-Windows.cmd`。
2. 在已登入的專用 MT5 終端選取帳戶和商品，核對本機風控。選「對話確認連結」，保留預設「本機自動配對」，先使用 Demo。重開 AI 對話，請下單專員只查報價。
3. AI 回覆專屬連結。用戶在這部電腦開啟連結，或在工作台開啟待確認工單，核對本機網址，輸入工作台的 8 位本人確認碼，檢視交易資料，親自按確認。Windows 在重新檢查後送出一次市價請求。用戶可要求 AI 查詢精簡回執，最終以 MT5 成交與持倉為準。

**測試候選版，請先使用 Demo。** 本版包含真實送單能力。LIVE 預設關閉，每次須在 Windows 另行啟用。本機 Demo 及 LIVE 均免設 HTTPS。只有另外選用雲端 AI 遠端真倉模式才需要自管固定 HTTPS。舊版 Relay 與本機 JSON 仍只限 Demo。只支援附 SL 及 TP 的市價新單，須無掛單。除 Demo「OpenBot 一句落單」可按限制持有不同品種外，其餘模式須空倉。實際券商、公開 HTTPS 和各 AI 宿主尚待[實機驗收](qa/LINK-TESTS.md)。

## 六個 Skills

| 角色 | 任務 |
|---|---|
| [巴菲特](skills/legends-buffett) | 企業價值與護城河 |
| [利佛摩](skills/legends-livermore) | 趨勢及突破確認 |
| [達利歐](skills/legends-dalio) | 宏觀經濟及資產風險 |
| [西蒙斯](skills/legends-simons) | 回測及統計驗證 |
| [協調員](skills/legends-council) | 彙整四份獨立研究、檢視分歧 |
| [下單專員](skills/legends-execution) | 查報價、建立用戶指定的工單、提供確認連結和查詢回執 |

只做研究毋須連接 MT5。[平台指引](docs/PLATFORMS.md)涵蓋自管及雲端工作區。純文字模式使用 [ALL-IN-ONE](portable/ALL-IN-ONE.md)，只供研究與舊版手動示例，沒有連線能力。
