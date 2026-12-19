# 只讀行情指南｜v7.0

本角色獨立研究可選用本資料夾的 `scripts/market_client.py`。AI 的執行環境必須已有 `LEGENDS_BRIDGE_URL` 與只讀 `LEGENDS_RESEARCH_TOKEN`（由用戶本人在 secret 設定填寫，不可在對話或命令列顯示）。在已安裝技能的實際目錄執行：

```text
python3 scripts/market_client.py doctor
python3 scripts/market_client.py market
```

Windows 依環境用 `py -3`。`doctor` 會分辨 `MARKET_READY`、`DESK_OFFLINE`、`STALE_QUOTE`、認證或網絡故障；它不批准任何交易，亦不能證明資料供應商可靠。`market` 回傳 broker 的確切 symbol、UTC tick/capture 時間、Bid/Ask、M15/H1/H4/D1 的已完成 K 線。`desk_online` 與 `usable_quote` 必須同時為 true 才能當作近期報價；再次核對收到後的延遲、時框缺項、來源和資料口徑。

沒有近期報價時不要猜價；可使用已標記時點的歷史資料。沒有原生腳本或安全 secret 工具就用使用者匯出的 JSON。不要使用 `LEGENDS_AI_TOKEN`（可提交草案）、DESK Token 或券商密碼。Server 對只讀 token 強制只接受 GET status/market；只讀 client 不包含提交草案動作。AI 主機如果本身被授權更高權限，這不是作業系統沙盒，勿讓研究 AI 無限制接觸交易端。歷史重演禁止讀現在行情。
