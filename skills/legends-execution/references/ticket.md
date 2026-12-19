# 工單格式 `legends.mt5.order.v1`
只接受單個 JSON 物件，無額外欄位。`proposal_id` 小寫 UUIDv4，`created_at`/`expires_at` 以 UTC ISO8601（Z）表示；最長 600 秒。`mode` 固定 `DEMO`、`symbol` 精確券商品種代號、`side` 為 BUY/SELL，`volume` 為 lots、`sl`/`tp`/`reference_price` 為絕對報價價格（非點數），數字有限且正。`reference_price` 是使用者同意的參考 Ask 或 Bid；預覽會檢查與當前可成交方向報價的距離。`intent` 固定 `USER_SELECTED`，表示用戶選擇，不代表經本機確認。不得在工單中配置下單權限、風控或帳號。

範例 `assets/example-expired.json` 是故意過期的虛構工單，永不可當作真實交易。Trade Desk 可由人輸入自己的完整參數建立新工單，不可將範例直接送出。
