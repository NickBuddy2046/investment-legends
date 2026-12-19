# Investment Legends v7.0 RC1 — 自我驗收

## 本版目標
由 v6 的三個手動程式與 token 交接，改成一個 MT5 桌面入口、內嵌單用戶 Relay、分權憑證、可選 HTTPS 配對、只讀行情與 doctor 診斷。保留四位獨立大師、協調員、下單專員、原有計算工具和歷史練習。GitHub 發行者工具支援新建、精確 v6 更新及 v7 中斷續傳。不是已發布的 GitHub repo 或已運行的雲端服務。

## 實際本地驗收

| 範圍 | 通過／執行 | 方法 |
|---|---:|---|
| v6 及更早回歸 | 222/222 | Python unittest：原有安裝器、角色、計算、風控、HTTP Bridge |
| v7 新增 | 25/25 | Python unittest：三種 token、只讀 API、doctor、TLS、個人 Relay、遷移與發行封裝 |
| 原有交易桌面 | 6/6 | Tk / Xvfb，模擬 MT5 |
| 舊式 Bridge 桌面 | 3/3 | Tk / Xvfb + 實際本機 HTTP，模擬 MT5 |
| 新式內嵌配對桌面 | 9/9 | Tk / Xvfb + 實際本機 HTTP，模擬 MT5 |
| 合計 | **265/265** | 不包含外部平台或真券商測試 |

結果見 `automated-results.txt`、`gui-results.txt`、`gui-bridge-results.txt`、`gui-managed-results.txt`。另以實際 v6 ZIP 六個技能執行升級，已核對六份舊版本備份及新雜湊。早期 GUI 回歸一次逾時，修正背景 worker 引用 UI 物件及在主執行緒清理 Tk fixture 後重跑通過；新增帳號/終端/商品切換和配對對話框更新測試。

TLS 驗證以本地 HTTPS 及測試憑證驗證（信任該測試憑證，不關閉 TLS 驗證）。Quick Tunnel 用模擬 cloudflared 程式測試程序生命周期及 URL 驗證；沒有連接真正 Cloudflare。Git 發行驗收使用本地 repo、完整性檢查及可重現 ZIP；未執行真實 gh 建立、push 或 release。

## 主要安全設計及已知限制
- 只讀 RESEARCH_TOKEN 不可送草案、查回執或使用 Desk 路由。AI_TOKEN 僅可提交用戶指定草案與查狀態；DESK_TOKEN 僅本地同步。無遠端批准或送單 API。相同 AI 執行環境若同時擁有多組 token，不等於角色級隔離。
- 本機帳號／終端／商品改動會停止同步。憑證輪換保留所有既有草案、回執及交易 journal。私有 config 是使用者目錄內的明文；並非加密 vault，應限制 OS 權限。持有 unrestricted shell/UI 的 AI 可以繞過本程式的隔離，應採不同 OS 帳戶或遠端 AI、僅提供需要的權限。
- 暫時 HTTPS 僅開發／Demo 測試，不是固定或有 SLA 的部署；正式使用需自己配置固定 HTTPS 或獨立 Relay，逐一核對憑證、權限、券商行情授權、隔離及網路。單租戶，不可把同一 Relay/token 共用給客戶。
- 此版只支援由本機用戶親自核對、批准的 Demo 市價單，附 SL/TP；不支援真倉、無人值守、掛單、加倉、平倉、持倉自動管理。交易風險控制仍須真實券商驗收。
- 安裝器不會改其他技能、帳號設定或自動啟用交易權限。原生技能是否被宿主載入、是否支援終端/子代理/secret，取決於實際 AI 環境。普通聊天平台仍使用 Markdown。升級只接受完全一致的已知 v5/v6 文件；修改版保留。
- 發行者預設建立 private repo；public 需明確確認，屆時全部原始碼可被公開存取。沒有真實 GitHub repo、release 或預設服務地址；本地發布工具需 owner GitHub CLI 授權。

## 未完成實機驗收（發售／實機使用前）

| 項目 | 狀態 |
|---|---|
| GitHub 新 repo / Release / 安裝下載 | 待 owner 登入發布；未在 GitHub 建立 |
| Windows 11 實機、各 .cmd launcher / WinGet / Tk | 未測 |
| 真實專用 MT5 Demo：行情、broker suffix、點差、手數、風控、成交及回執 | 未測 |
| 真實 Quick Tunnel / 固定 HTTPS / Docker Caddy | 未部署、未測 |
| 各原生宿主：Codex、Claude Code、Hermes、OpenClaw、OpenBot、Zo | 已提供安裝路徑方案；未逐一實際驗收 |
| 跨模型獨立分析品質 | 未外部盲測；本地測試不證明投資回報 |

請使用 `docs/SMOKE-TEST.md` 進行剩餘實機測試。任何測試未完成、權限不足或資料過時，不可宣稱已完成連線、已成交或已具備盈利能力。
