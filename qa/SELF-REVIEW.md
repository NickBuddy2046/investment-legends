# Investment Legends v7.0 RC2｜缺陷修正及驗收

本次限定修復 RC1 獨立驗收中已確認的 IL-01、IL-02。四位大師的研究方法論不改動；仍有六個獨立 Skills。未增加真倉、自動平倉、無人值守交易或銷售功能。

## 1. 問題及修正

| 缺陷 | RC1 表現 | RC2 修正 |
|---|---|---|
| IL-01 帳戶隔離（高） | Demo A 待審草案可能在 Demo B 重新配對後出現並可預覽 | 每次配對建立新的 UUIDv4，Relay 持久化配對與工單關聯，SQLite 交易內檢查；停止／重啟／配對變更使舊草案成為歷史。Desk 持久化舊 ID，預覽及送單前重新核對本機身份、配對及遠端 Inbox，舊已載入工單及預覽清除。 |
| IL-02 券商商品切換（中） | 原 config 與 DB 固定 symbol，切換 XAUUSD.r / GOLD 需手動遷移 | 新增「切換帳戶 / 商品」入口；停止 → 主視窗選 Demo 及精確商品 → 確認重新配對。內嵌 Relay 在成功綁定監聽 port 後切換同一 DB 的 active symbol，輪換所有分權 token，保留歷史 ID、收據及本機送單 journal。 |

- 每次建立配對均取消上一配對的待審工單（包括同帳戶重啟）。同身份重啟可重用 token；身份包括 login/server/currency/terminal 路徑/data_path/symbol，任何變更則內嵌 Relay 換新憑證。身份摘要只存在本機私有 config；API 不回傳上述個人帳戶欄位。
- `PAIRING_ENDED_NO_RECEIPT` 是歷史狀態，不是未成交保證。歷史 ID 不可重用，真實晚到回執可以核對原歷史 ID，不會重新啟用草案。
- RC2 下單 client 要求 `--pairing-id`，使用核對用戶參數時的行情 UUID，禁止以新配對 ID 自動重送。新 HTTP header 只作用於草案及 Desk 的配對相關路徑；四位研究角色原有只讀行情使用方式不變。
- 設定及 SQLite 自動遷移；未有配對綁定的舊草案只能查歷史，舊收據保留。原始成交 journal 不被修改。先停用全部 RC1 元件並備份，再一併升級 RC2，不可降級混用。

## 2. 本地測試

| 組別 | 通過 / 執行 |
|---|---:|
| 原有 Python 回歸（含新協議的 fixture 與預期重啟行為） | 247/247 |
| RC2 新增 SQLite／HTTP／配對／遷移負面測試 | 13/13 |
| 原有 Tk 交易桌面 | 6/6 |
| 原有 Tk 手動 Bridge | 3/3 |
| Tk 內嵌配對（原有 9 項＋新增 6 項） | 15/15 |
| **合計** | **284/284** |

原始日志：`automated-results.txt`、`gui-results.txt`、`gui-bridge-results.txt`、`gui-managed-results.txt`。修正後另重跑 13 項新增回歸，見 `rc2-regression-results.txt`；不重複計入總數。第一次並行執行原有全套測試有一次逾時，獨立重跑 260 項 Python 測試全部通過。GUI 三組各自均通過。所有 broker 都是 FakeMT5；沒有真實交易或向外部服務發送工單。

新增測試涵蓋：未讀舊草案、已載入草案、預覽後切帳戶、確認對話期間切帳戶、舊 token、同帳戶重啟、舊 UUID、過期配對 header、舊 server generation、並行重配對與提交、舊網路回應、網路故障、回執歷史、舊 DB 與 cache 遷移、XAUUSD.r / GOLD 及回切、非 Desk 無權重配對。實際 GUI 切換並測新工單可出現，舊工單不能預覽／送單。

另由實際 RC1 ZIP 在隔離 HOME 執行安裝與升級：30 份 Skills 安裝、30 份升級、30 份 RC2 雜湊驗證及 30 份 RC1 備份（六角色 × 四個宿主文件夾及 portable）。見 `rc1-upgrade-results.txt`。這不是五個宿主 runtime 驗收。

## 3. 已知界線 / 未驗收

- 內嵌 Relay 的 token 輪換與安全商品切換已驗證；外部自管 Relay 要由 owner 停止舊部署、輪換 token 並配置新 symbol。Desk 本機仍拒絕舊 session。遠端網路不可達時不能保證立即收到 unpair；新連線會關閉舊 session，網路失敗不能使用已知雲端草案。未經 Bridge 接收的純手動 JSON 沒有配對欄位；不得以匯入舊工單繞過流程。
- 本機用戶帳戶內 unrestricted shell/UI 可以繞過本程式，不等同 OS 隔離。MT5 在最後檢查與 broker API 間的極短競態無法原子鎖定；使用專用 Demo 並不要在交易確認過程切換帳戶。仍需實機風控驗收。
- GitHub 實際 Repo、正式 HTTPS／Cloudflare Tunnel、Windows 真實 MT5 Demo 券商、六種原生 AI runtime 尚未驗收。GitHub publisher 僅在本地驗證封裝，不宣稱已發布。
- 結論：IL-01／IL-02 的程式修復及本地模擬驗收通過；尚非無條件正式發行。本版只有本機人工批准的 Demo 市價開倉；不支援真倉或自動送單。

實機驗收使用 `docs/SMOKE-TEST.md`。更新指引見 `bridge/BRIDGE-START.md` 及 `START-HERE.md`。舊 RC1 驗收記錄在 `archive-v7-rc1/`。
