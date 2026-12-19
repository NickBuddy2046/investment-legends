# Investment Legends v6.0 RC1｜驗收報告

## 結果

| 實際執行測試 | 通過 |
|---|---:|
| v5 回歸及 v6 新增 Python 單元／整合測試 | 222/222 |
| 原有 Trade Desk GUI 模擬測試 | 6/6 |
| 新 Bridge GUI 整合測試 | 3/3 |
| 合計 | 231/231 |

測試記錄：`automated-results.txt`、`gui-results.txt`、`gui-bridge-results.txt`。v5 記錄保留在 `archive-v5/`，不計入本次測試數字。實際使用 Python、Linux/Xvfb、Tk、loopback HTTP server、SQLite 及模擬 MetaTrader5 broker adapter。不是實際券商下單或模型獨立評測。

## 驗收覆蓋

- 六個獨立 Skills、安裝完整性、衝突／升級備份、四位研究角色的原有計算回歸。
- 分權 AI／DESK token、錯誤 token、過期行情、格式不符、重複／並發工單、回執狀態與資料最小化；不提供遠端成交或批准 endpoint。
- CLI 以真實 subprocess 連接本地 HTTP relay。GUI 以本地 relay 取工單、手動預覽／確認、模擬 broker 下單、同步回執；拒絕工單不成交、切換真倉停止同步。
- 原有 Demo 本機風控及去重 journal，未確認、已修改、過期、不符商品、非 Demo 等拒絕情況。未知成交結果只查證，不重送。
- GitHub 發行工具的本地 allowlist／SHA256 校驗與打包可執行 `python github/publish.py --check-only`；需要發行者本人登入 GitHub CLI 才能真正建立 repo／Release。

## 發行前仍須完成

1. **GitHub 未發布**：本版為 GitHub-ready 源碼和 ZIP；沒有建立新 repo、tag 或 Release，現有 repo 沒有變動。GitHub CLI 真實推送尚未驗收。
2. **雲端 HTTPS 未部署**：HTTP loopback 測試通過，不等於 Cloudflare Tunnel、Docker/Caddy、DNS、TLS、跨網路及斷線環境驗收。各客戶需要專屬 relay／token 及可用的 HTTPS 網址。沒有共享中央服務。
3. **Windows 實機與券商**：需要 Windows x64、可用 MT5 terminal、登入專用 Demo、正確 broker symbol、Python、MT5 wheel，完成 `docs/SMOKE-TEST.md`。本次未連接實際 MT5 終端或券商，未測試真實成交、實際點差／滑點／成交模式差異。
4. **AI 宿主**：未逐一實際安裝及運行 Codex、Claude Code、Hermes、Zo、OpenBot、OpenClaw；宿主需要安裝／工具／網路／secret 權限。不支援的宿主只能用 portable Markdown 或人工 JSON，不保證所有 AI 自動連接。
5. **操作與安全邊界**：只支援單用戶、單精確 symbol、單筆 Demo 市價單、Windows 本機人工確認。不支援真倉、無人值守交易、掛單、平倉、持倉管理。MT5 密碼不需要經 relay；AI token 與 DESK token 分開。local config 在使用者資料夾明文儲存，非加密保管庫；OS 帳戶隔離、TLS、ACL、備份、限速及安全審查仍由部署者負責。不得讓不受限的 AI 操作交易主機的桌面或檔案系統。
6. 本版候選軟體未經第三方安全審計、獨立 AI 評測或實盤成效驗證，不能以測試數量作盈利證明。完成實機驗收後才適合擴大發行。
