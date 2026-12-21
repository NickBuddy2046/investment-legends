# 四大天王 AI 交易室

**第一次用，試問「今日黃金行情點睇？」** 聯席秘書會召集四位分析員，聯席交易官負責覆核。查行情毋須輸入手數、止損或止盈。

OpenBot 桌面版 · Windows 同機使用 MT5 · v7.4 RC9.6.5 測試版

## 第一次安裝

先裝好 OpenBot 同券商嘅 MT5。複製下面一段，交俾**可以喺呢部電腦執行指令嘅 AI**。純網頁聊天無法直接安裝。

```text
請按以下指引，在這部 Windows 電腦安裝或升級四大天王 OpenBot 版及 MT5 工作台。
https://raw.githubusercontent.com/NickBuddy2046/investment-legends/main/AI-SETUP.md
保留原有助手及自訂內容。核對檔案後開啟工作台，停在未配對畫面。
請告訴我下一步要做甚麼。不要登入、啟用交易、確認或下單。
```

見到工作台後，跟住 [首次設定步驟](OPENBOT.md) 將六個角色配對。**已經用緊 RC9.6.5、六人運作正常，就唔使重裝。**

## 每日使用

1. 開啟 MT5、OpenBot 同工作台（`MT5-Workspace-Windows.cmd`）。按「連接 MT5」，核對右上角帳戶，手動標的留空。
2. 第一次練習用獨立 Demo，按 **「連接交易室 · 只試算」**。見到「只試算，無送單功能」先繼續。
3. 喺「四大天王 AI 交易室」用 @ 選 **聯席秘書**，一次問一個商品。

> 今日黃金行情點睇？只分析，唔落單。

想睇入市條件，可以問「今日黃金行情如何，可以下單嗎？」。四位方向一致、通過檢查先有機會出現建議單。**提問唔等於落單。**

| 想做咩 | 工作台揀邊個 | 幾時送單 |
| --- | --- | --- |
| 第一次練習 | 連接交易室 · 只試算 | 唔會送單 |
| 每張單自己決定 | 逐單確認 | 核對預覽後，由你按確認 |
| Demo 明確指示自動送單 | OpenBot 一句落單 | 本人先啟用。明確買賣指示通過風控後可直接送單，四位反對亦可執行 |

**見到「結果待核實」就停。** 先查 MT5「交易」同「歷史」，唔好重送。真倉要另外啟用，唔支援直接用聊天自動授權。

[睇操作、錯誤碼同回執](OPENBOT.md) · [導師開班](classroom/INSTRUCTOR.md) · [離線練習](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/main/downloads/Investment-Legends-v7.4-RC9-Student.zip)

<details>
<summary>手動下載、其他 AI 及進階設定</summary>

- [Windows 完整包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/main/downloads/Investment-Legends-v7.4-RC9.6.5-One-Click-Installer.zip) 已包括六個 OpenBot 角色。解壓後用 `MT5-Workspace-Windows.cmd`，角色喺 `openbot` 資料夾。
- [只下載 OpenBot 六人包](https://raw.githubusercontent.com/NickBuddy2046/investment-legends/main/downloads/Investment-Legends-v7.4-RC9.6.5-OpenBot.zip) 適合已有同版工作台嘅用戶，唔包括 MT5 工作台。
- [其他平台](docs/PLATFORMS.md) · [研究角色](skills/legends-council/references/team.md) · [舊版確認連結](LINK-START.md) · [導師工具](STUDIO.md)
- [版本檔案校驗清單](SHA256SUMS.txt) · [AI 安裝細節](AI-SETUP.md)

</details>

角色參考公開研究方法，與同名人士或機構無官方關係。分析可能出錯，交易可能虧損。
