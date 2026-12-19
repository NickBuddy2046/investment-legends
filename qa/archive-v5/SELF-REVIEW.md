# Investment Legends v5.0 RC1｜工程驗收紀錄

日期：2026-12-18。此版本以可攜式六技能安裝包及獨立 Windows MT5 Demo Trade Desk 為交付範圍。不宣稱已取得任何投資大師的官方授權、達成投資績效或完成真實券商測試。

## 實際執行結果
| 項目 | 數量 | 結果及範圍 |
|---|---:|---|
| 四位研究角色計算／歷史資料過濾／MD 一致性／案例 | 83 | 通過；執行本地實際腳本及比較檔案 |
| 安裝器及六個技能格式／路徑／完整性 | 21 | 通過；Linux 臨時 home、模擬各宿主目錄、真 CLI process、重複安裝、衝突保留、雜湊破壞及 symlink 檢查 |
| MT5 工單／風控／模擬 broker／journal／只讀行情匯出 | 74 | 通過；FakeMT5，不連線真實 MT5；包括 real/contest 阻擋、缺欄位、報價老化、帳號變更、手數、SL/TP、保證金、重複、未知回執與人工核對 |
| Tk GUI 互動 smoke | 6 | 通過；Linux Xvfb + FakeMT5；預覽、取消、模擬一次送單、真倉拒絕、修改工單拒絕、匯出、視窗控制項可見性 |
| **合計** | **184** | **178/178 自動化 + 6/6 GUI smoke** |

`automated-results.txt` 與 `gui-results.txt` 為實際執行記錄。四個角色的計算及歷史研究內容沿用 v4 的底稿，加入團隊工作流及獨立下單專員；本版沒有重新全面考證原著。原生 Agent Skills frontmatter 已解析；六個獨立 import ZIP 已檢查 CRC、根目錄與 SKILL.md。測試不會呼叫任何真實 broker。

## 尚待真實驗收／不能聲稱完成
- 未在實際 Windows/macOS 宿主環境執行 launcher；本地安裝器以 Linux Python 3.13 驗證。Windows `.cmd` 已靜態檢查，MT5 套件與 Tk 在真實 Windows 的安裝及終端連線尚未實測。
- Codex、Claude Code、Hermes、OpenClaw、OpenBot、Zo 的安裝路徑依公開文件設計，並測試檔案複製；尚未逐平台確認技能載入、子代理、持久性及實際模型答覆。OpenBot 有同名不同專案；新 Zo Cloud 不能保證舊版 Skills 路徑。`INSTALL-AI.txt` 有確認及 fallback；通用 Markdown 不等於原生安裝。
- MT5 Demo 是已實作的 `order_check` / `order_send` 流程，非純概念；但尚未安裝官方 MT5 Windows wheel 或連接真實券商 Demo。填單、風控及回執測試僅以注入模擬 broker 執行。需完成 `docs/SMOKE-TEST.md` 的真實 Demo 驗收才可確認與該券商相容。沒有提交真實交易。
- 此版硬性 Demo-only；只支援單筆市價開倉，不支援真倉、無人值守交易、掛單、加倉、平倉或自動持倉管理。必須無既有倉位及掛單；FOK/IOC 可用但不保證所有券商支援。止損估計不保證最大損失，實際成交、跳空、佣金及滑點可能有差異。
- 雲端 AI ↔ Windows 採用人工檔案交接，沒有已部署的自動 MT5 bridge、遠端 API、登入或授權服務。人工確認流程不是能隔離同一 OS 帳戶惡意程式的安全邊界。只用專用 Demo 終端，避免帳號切換競爭；不要給 AI unrestricted terminal/GUI 權限。
- 安裝器拒絕覆蓋不同同名技能，並不保證整套操作具原子性：某一角色衝突時其他角色可已成功安裝，需按逐項報告修正。SHA256 是完整性而非簽章。依賴未捆綁、Windows MT5 setup 需網路及相容 Python。一般聊天平台可能只可用單檔／精簡文字模式。

## 重跑方式
在套裝根目錄：
```
python3 -m unittest discover -s qa -p 'test_*.py' -v
```
GUI 測試需 Tk 及顯示環境，Linux：`xvfb-run -a python3 qa/gui_smoke.py`。在 Windows 可在桌面環境執行 `py -3 qa/gui_smoke.py`（FakeMT5；不會發真單）。跨宿主真實測試及 Demo 券商整合按 `docs/SMOKE-TEST.md` 進行，未執行不得打勾。
