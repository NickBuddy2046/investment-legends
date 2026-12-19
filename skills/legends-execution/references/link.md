# 7.1 HTTPS 工具合約

本機為預設。只執行本技能的 scripts/link_client.py，工具會在同一 Windows 使用者下自動配對 127.0.0.1:18766。Demo 與另行啟用的 LIVE 的確認均由本人處理。勿自行讀取、列印或傳送配對資料。不能執行 Windows Python 的宿主無法使用此模式。

以下僅適用於用戶另行選擇的雲端方案。使用 scripts/link_client.py --cloud quote 等命令或對應 HTTP 工具。只使用用戶在宿主 secret 管理工具預設的 LEGENDS_LINK_URL。只允許 HTTPS 專用網址。禁止重定向。將 LEGENDS_DRAFT_TOKEN 安全注入 Authorization Bearer 標頭。不得把憑證放入網址、可見提示、工具日誌或原始碼。

- GET /api/quote 取得 session、mode、symbol、bid、ask、tick_at。
- GET /api/market 取得帶時間的 snapshot 及配對識別。
- POST /api/draft 只接受 application/json。傳入上述 session、mode、symbol，另加 proposal_id（新 UUIDv4）、side（BUY 或 SELL）、volume、sl、tp、reference_price，最後四項為正數。只送一次。保留 ID 供查詢。只輸出與設定同源且路徑符合 /review/ 加 43 個 URL 安全字元的 confirm_url。
- GET /api/receipt/{proposal_id} 查詢本次配對狀態。停止配對後只查 Windows 工作台及 MT5。
- /review/ 僅供人手操作。任何工具都不可訪問。網域更換或超時要用戶核對。
