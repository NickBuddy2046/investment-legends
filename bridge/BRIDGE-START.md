> **7.1 新功能**　[對話確認連結設定和驗收](../LINK-START.md) 支援 Demo 及另行啟用的 LIVE。下方舊版 JSON 和 Relay 的交易限制不變。

# MT5 Bridge v7.0 RC2｜本機與雲端連接

橋接服務已實作：Windows Trade Desk 讀取行情 → Relay → AI，AI 提交用戶指定的 Demo 工單 → Relay → Windows 本機 Inbox → 用戶親自預覽與批准 → MT5 Demo → 精簡回執。網路層只有市場資料、草案、回執，無 broker login 或 order_send API。各用戶使用各自的單租戶 Relay 與獨立 token；不能把一個部署／同一 token 共享給所有客戶。未經 Windows／券商真實驗收，不開放 Live。

## 1. 本機一鍵配對（Windows x64，推薦）
1. 安裝 CPython x64（建議 3.12，含 Tk、pip、venv），開啟並登入專用 Demo MT5。雙擊根目錄 `Connect-MT5-Windows.cmd`；首次確認安裝官方 MT5 Python 依賴，已具備依賴則直接啟動 Desk。
2. 按「偵測已開啟 MT5」或手動選 terminal64.exe，親自選擇並連接正確 Demo；核對本機帳號、server 及幣別。從 Market Watch 黃金候選或手動輸入選定精確券商 symbol，檢查本地風控。不要提供帳戶密碼給 AI。
3. 點「AI ↔ MT5 一鍵配對」→「啟動本機配對」，同意同步券商行情。Desk 自動在 `127.0.0.1:8765` 啟動個人 Relay、生成或重用三組分權憑證、開始行情及 Inbox 同步。舊版交易 journal、工單、回執保留；RC1 首次以本機帳戶配對會輪換舊 token。不可另開第二個 Relay，port 衝突會停止。偵測帳號、終端或配對商品變更會停止同步，重新核對才可配對。每輪約 8 秒，慢網路會延長。停止／關閉 Desk 會停止內嵌 Relay；已進行的 HTTP 請求可能完成但不能自動送單。
4. 同機 AI 點「顯示 AI 連接設定」，在 AI 的受控 secret/environment 填 `LEGENDS_BRIDGE_URL`、`LEGENDS_RESEARCH_TOKEN`，需要 Demo 草案才另加 `LEGENDS_AI_TOKEN`。不要把 token 貼入對話、命令列、repo、截圖或分享給他人。DESK Token 不交給 AI。憑證保存在 `%LOCALAPPDATA%/InvestmentLegends/relay/private-config.json`（明文使用者目錄，非加密保管庫；限制 ACL）。AI 在雲端、WSL、容器或另一電腦通常不能直接使用 Windows loopback，需下節 HTTPS。
5. 重開 AI，四位大師均可在各自技能目錄執行 `python3 scripts/market_client.py doctor`，協調員／下單專員用 `python3 scripts/bridge_client.py doctor`。`MARKET_READY` 才是可用近期行情；`DESK_OFFLINE` / `STALE_QUOTE` / `AUTH_FAILED` / `RATE_LIMITED` / `RELAY_UNAVAILABLE` 按回覆排查。休市／週末資料過時屬正常，不可當成現價。Doctor 不交易、不顯示 token。
6. 手動替代：仍可單獨執行 `bridge/Start-Local-Relay-Windows.cmd`，輸入確切 symbol，按指示在本機取得 DESK Token，於 Desk 手動同步。只運行一個 Desk／Relay。需輪換憑證時先停止所有 Relay，於 Desk「輪換本機配對憑證」，保留 ledger；重新配對後先前待審草案只供歷史查核，不重送任何舊 ID。已綁定帳戶的內嵌 Relay 請由 Trade Desk 啟動；獨立 launcher 不可沿用此綁定。

## 1A. RC2 安全切換 Demo 帳戶 / 券商商品
- 先關閉所有 RC1 Desk / Relay，備份 `%LOCALAPPDATA%/InvestmentLegends/`（含交易 journal、receipts、relay DB；不要將私人備份上載 AI 或 GitHub）。整包更新至 RC2，外部 Relay 及 AI 六個 Skills 一併更新，不可混用 RC1 交易協議或以舊程式開啟已遷移 DB。
- 在 Bridge 視窗點「切換帳戶 / 商品」，確認停止。回主視窗連接新 Demo（若有）、選新的確切商品（例如 XAUUSD.r 或 GOLD），重新開「一鍵配對」並核對畫面上的本機帳戶與 symbol。無須刪除 config 或 SQLite。若同一帳戶、終端、商品重啟，原 token 可沿用；若帳戶、server、幣別、終端或商品改變，內嵌 Relay 自動輪換所有三組 token，重新在 AI 的 secret 設定填入。舊 token 不能讀取新配對。
- 每次重新配對都建立新 UUID，上一配對的待審草案立即退出 Inbox，清除已載入的已知雲端草案及預覽；新配對查到歷史狀態 `PAIRING_ENDED_NO_RECEIPT` 不表示一定未成交。交易 journal、原 ID 及回執保留。不得重用任何舊 ID；已有成交或不明結果先人工核對。
- Desk 預覽／批准前會再確認當前本機帳戶、終端、商品及 Relay Inbox。網路斷開／配對失效則拒絕該雲端草案；不得把它當手動草案繞過。手動匯入未經 Bridge 接收的普通 JSON 沒有雲端綁定資訊，仍須本人確認用途及帳戶，不能替代安全的配對流程。
- 外部自管 Relay 需先由 owner 停止舊服務、輪換三組憑證後再啟動；如更換商品，要以新的確切 symbol 和適當隔離的獨立 Relay DB 啟動，保留舊 DB 供查核。Desk 手動模式也會為每次連線建立新 pairing_id 並拒絕舊工單，但不會替 owner 修改外部服務的 token 或部署。離線時不能保證遠端立即收到 unpair；本機仍阻止舊工單，重新連線會關閉舊 session。

## 2. 雲端 AI（Zo、Hermes、遠端 Codex 等）
### 方案 A：將本機 Relay 透過 Cloudflare Tunnel 提供獨立 HTTPS URL
不用開 Windows 防火牆入站端口；Relay 仍只聽 loopback，Windows 的 cloudflared 主動連出。這是可選部署方式，不是已建立的 tunnel。正式穩定測試需自己的 Cloudflare 帳戶與已托管 domain。

1. 保持本機一鍵配對運行；確認瀏覽器 `http://127.0.0.1:8765/healthz` 返回 `ok:true`。
2. 在 Cloudflare 自己帳戶 Dashboard → Networking → Tunnels → Create Tunnel；選 Windows 安裝及運行指令，由**自己**在 MT5 電腦執行。不要分享 tunnel token。
3. Tunnels → 該 Tunnel → Routes → Add route → Published application。選專用 hostname（例 `legends-demo.your-domain.com`），Service URL 用 `http://127.0.0.1:8765`。只對這個 Relay，絕不指向 RDP、MT5、文件系統、終端、SSH 等其他服務。保持 HTTPS、禁用 cache（應遵守服務 no-store），設定合適的 WAF/限速；API 本身檢查分權 token，外部可到達不等於已認證。測試 HTTPS `/healthz`；未授權 `/v1/market` 應 401。勿停用 TLS 驗證。若企業 Access/SSO 阻擋機器 API，需自行配置受控 service authentication／允許的 API 工具；本版 client 不包含 Access service token adapter。
4. Windows Desk 保持 loopback 配對。點「固定 HTTPS 配對」，輸入自己的 HTTPS origin；程式先核對實例 UUID 與 TLS，才用只讀 token 測試，成功後顯示配對資料。雲端 AI 使用該 URL + RESEARCH_TOKEN（需要草案才加 AI_TOKEN，均在 secret 設定中）。四人透過 CLI/API 即可讀行情；下單專員透過 API 送出草案。從 AI **自己的**執行環境驗證 status、market 及 receipt。沒有可用工具／不能安全保存 token 則使用原有人工 JSON 模式。不同用戶需不同 hostname、Relay 和 token。

短暫測試：先安裝官方 cloudflared（Windows 可雙擊根目錄 `Install-Cloudflare-Windows.cmd`，確認 WinGet 安裝；重新啟動 Desk），按「臨時雲端測試」及確認。工作台自動啟動 cloudflared、讀取臨時網址及核對 TLS/instance；通過後顯示雲端配對資料。停止 Desk 會關閉由它啟動的 Tunnel。僅供短期 Demo/網路測試，隨機地址、無 uptime 保證、不用於商業常設或實盤；停止後失效。正式驗收採固定 HTTPS。見官方 https://developers.cloudflare.com/tunnel/get-started/ 及 https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/ 。

### 方案 B：自己或 IT 部署單租戶 Relay（可選）
已提供 Dockerfile、compose.yaml、Caddyfile。VPS/Linux + Docker Compose + 指向主機的自有 DNS hostname；每客戶各自一個實例與 durable volume，不共用 database。複製 `.env.example` 為 `.env`，設確切 `LEGENDS_SYMBOL`、`LEGENDS_DOMAIN`，分別產生三個 `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` token（不將值上載、不同且至少 43 字元 URL-safe），在自己的 secret 管理環境配置；`.env` 僅限本機權限，Linux `chmod 600 .env`。檢查 `docker compose config --quiet`，`docker compose up -d --build`，只有 Caddy 80/443 暴露，Relay 8765 不公開。保持 TLS/憑證正常，設防火牆，保護 volume，定期備份；勿自動刪除 proposal ID 或本地成交 journal。遠端 Windows Desk 使用相同的 HTTPS origin + DESK token 主動輪詢，AI 使用同 origin + RESEARCH token（需草案另加 AI token）；無 Windows 入站 port。Docker/Caddy 實際部署尚未測試。本機可直接 `python3 bridge/relay.py` 使用環境設定，不需要 Docker，預設只 loopback。

## 3. 用戶操作 Demo 工單（不再手動傳 JSON）
1. 用戶先請四位大師分析黃金。協調員讀一次共享快照並保留時間／缺項；沒有宏觀資料則另外查證。不是四票預測或即時買賣訊號。
2. 用戶自己指定 Demo symbol、BUY/SELL、lots、SL、TP 及參考 Bid/Ask 並明確要求下單專員整理。下單專員生成符合 `legends.mt5.order.v1` 的一次性工單（UUIDv4、UTC、5 分鐘建議有效期，最多 10 分鐘）並以用戶核對時的 market 回應 `pairing_id` 用 `draft <file> --pairing-id <pairing_id>` 提交；只有最新配對報價才接受。草案可被拒絕，不是訂單。
3. Windows Bridge Inbox 自動出現工單。用戶按「載入工單至本機預覽」，核對參數、本地風控及帳號，按預覽／order_check，再親自輸入 DEMO + 帳號並點確認。任何遠端 API 不能代按。若改工單欄位必須重新建新 ID，不可用同一遠端 ID。原 v5 風控、手數合約、點差、報價新鮮度、margin、暴露及本地 journal 仍保留。真倉／Contest 禁止。
4. Desk 在下一輪讀取本地 journal，將精簡回執同步（僅 ID、狀態、retcode、價格、手數；無帳號及訂單編號）。AI 可執行 `receipt <proposal_id>`；失敗只查同一 ID 或回執，不自動重送訂單。`DONE` 是本機 Desk 上報的 broker result，仍核對實際終端交易及 SL/TP；`UNKNOWN`/`PARTIAL`/`PLACED`/`EXPIRED_NO_RECEIPT`/`PAIRING_ENDED_NO_RECEIPT` 不可當作未成交。網路中斷時本機 journal 為主要記錄，恢復後重傳回執（不是重下單）。

## 4. 權限及限制
- RESEARCH Token 只允許 GET market/status；AI Token 可讀取 market/status、提交及查詢草案；DESK Token 只能發布行情、拉取待審草案及回報。三者皆沒有遠端送單 endpoint。Relay 無 MetaTrader5 dependency。認證 header 不寫入服務 log；本地持有 token、relay operator 或取得 desk token 的人仍可能偽造資料或草案。不可宣稱 broker cryptographic attestation。
- 本版只支援一個精確 broker symbol、一台 dedicated Demo MT5 Desk、單一 pending 草案、單筆市價開倉；已有倉位／掛單、過期／重複、非 Demo 由現有 Trade Desk 阻擋。不支援自動執行、掛單、加倉、平倉、Live。收市時行情仍可匯出，但標示 stale；不接受新 draft。
- **安全隔離**：同一 Windows 帳戶的任意 shell／UI 程式可以讀取本地檔案或操作終端；本機確認不是 OS sandbox。將 AI 放在另一機器/雲端或受控不同 OS 帳戶，不給 unrestricted broker／UI 權限。DESK Token 只給本機工作台。若 token 洩漏，先停用 Tunnel／Relay／Desk、旋轉憑證並核對本機 journal，再重新部署；不要刪除交易 ledger。Local config 預設明文但限使用者資料夾，須自行加強 ACL。
- 需要適當的券商市場資料權利、使用者同意、HTTPS ingress。沒有內置金融行情供應商、雲端服務或授權碼。外部 provider、Windows、真實 MT5、Cloudflare、各 AI 平台均需要實機驗收。
