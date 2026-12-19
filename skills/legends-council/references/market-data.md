# 市場快照資料約定
`legends.mt5.snapshot.v1` 由 Windows Trade Desk 或 `snapshot.py` 匯出；不含帳號、密碼、持倉、餘額或 server 名稱。`captured_at`、`tick_at` 為 UTC；`tick_age_seconds` 顯示匯出時報價年齡，閱讀時須重新計算。`bars` 按時間升序，`time` 是 bar 開始時間，腳本由 pos=1 讀取，排除 MT5 當前 bar；不保證資料完整或市場開放。`bid`/`ask` 是券商當時報價，`point`、`tick_size` 為價格單位。K 線 OHLC 不是可成交雙邊報價，不用於判定即時成交。缺時框、行情錯誤、過時或有來源衝突，明確披露，不做即時價位分析。

本機：在使用者已安裝 MT5 Python 及批准讀取行情時，用套裝 `mt5/snapshot.py --symbol XAUUSD --out market.json`（精確券商代號，必要時 `--terminal` 指定 exe）；沒有 Python/MT5 就由人操作 Trade Desk 匯出。雲端：優先使用已配置的 MT5 Bridge（見 bridge.md）；無實際工具或權限時由用戶手動上載 JSON，不假設可存取 Windows 本機。股票基本面及宏觀資料仍需另行獲得，MT5 快照不能替代。
