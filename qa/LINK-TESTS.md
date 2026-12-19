# v7.1 RC2 測試範圍

Windows x64、CPython 3.12、Tk 8.6、Waitress 3.0.2。全部交易測試只用 FakeMT5。沒有登入券商、改變交易權限或發送真實訂單。

| 測試 | 結果 |
|---|---|
| Python unittest discovery | 285 項中 281 通過、4 跳過、0 失敗。包括 25 項工單測試 |
| 工作台與 HTTP 整合 | 2 項通過。Demo 及 LIVE 模擬帳戶分別透過實際 Tk、Windows DPAPI、Waitress、Python AI 用戶端、回環 HTTP 及模擬券商測試 |
| v7.1 RC1 原版升級至 v7.1 RC2 | 30 份舊角色目錄，25 份保持一致，5 份更新並備份，30 份驗證通過 |

4 項跳過涉及 Windows 符號連結、以 HOME 隔離的舊 CLI 測試和兩個只適用 POSIX 的 Tunnel 假程式。升級驗證使用隔離的 USERPROFILE，未測試任何實際 AI 宿主載入。舊版測試檔案及 SELF-REVIEW.md 記錄的是歷史版本。

本機測試檢查自動配對、無手動 Token、忽略舊雲端設定、拒絕外部來源和轉發標頭、8 位確認碼、停止時移除配對檔，以及工單連結與回執。

測試包括模擬 Demo 買入、模擬 LIVE 賣出、真倉額外啟用、舊版拒絕真倉、過期、取消、來源及權限限制、密碼鎖定、同時重複批准、送出前切換終端或帳戶、風控、配對中止與未知結果。HTTP 整合使用測試程式送出表單，沒有使用真實聊天平台或手機瀏覽器。

重現方式（隔離測試目錄，先確保 8766 埠空閒）：

```text
python -m unittest discover -s qa -p "test_*.py"
python qa/gui_link_smoke.py
python github/publish.py --check-only
```

尚待實機驗收的部分包括真實 MetaTrader5 Python 連線、券商商品／成交／止損止盈、網際網路固定 HTTPS／臨時通道、手機瀏覽器、Zo、Hermes 和 OpenBot 的實際工具權限及 secrets。此版本未獲獨立安全審核。只應安排隔離 Demo 測試。
