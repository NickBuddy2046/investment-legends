> **7.2 RC1 本機優先**　AI 工具與 MT5 在同一 Windows 用戶下執行時，無須設定網址或 Token。　[對話確認連結設定和驗收](../LINK-START.md) 支援 Demo 及另行啟用的 LIVE。下方舊版 JSON 和 Relay 的交易限制不變。

# 平台安裝方式（2026-12-18 核對公開文件）

本包依照 Agent Skills 開放格式封裝，每個角色一個完整資料夾。下面是文件核對及安裝路徑方案，不是各宿主實際安裝成功的聲明。宿主版本、企業政策、沙盒、工作區和 skill allowlist 均可能影響結果。

## 本地或有終端的遠端環境
執行前先 `cd` 到解壓後資料夾。Windows `py -3 install.py --target ...`；macOS/Linux `python3 install.py --target ...`。重開會話。安裝器同時保留 `~/.investment-legends/skills/` 便攜目錄（它本身不是所有宿主的自動發現路徑）。

| 平台 | 參數及目錄 | 啟用／驗證 |
|---|---|---|
| Codex CLI／本地 IDE | `--target codex` → `~/.agents/skills/` | 重開；技能選擇器或 `$legends-council`，再問四位各自名稱。若專案覆蓋同名，先核對來源。 |
| Claude Code 本地 | `--target claude` → `~/.claude/skills/` | 重開；`/legends-council` 或逐一 `/legends-buffett`。雲端 Claude 不讀本地 personal 目錄。 |
| Hermes Agent | `--target hermes` → `~/.hermes/skills/` | 新會話，檢查 `skills_list`／skills list，再以名字召集；如自訂 Hermes home／allowlist，請確認實際載入目錄。 |
| OpenClaw | `--target openclaw` → `~/.openclaw/skills/` | `openclaw skills list`（按實際版本）；檢查 shared skills 及 agent allowlist。 |
| PeerFrame OpenBot 群組 | [一位主持及四份角色技能](../OPENBOT.md) | 在各 Bot 分配及驗證，僅供研究。 |
| OpenBot（next-open-ai CLI） | `--target openbot` → portable 目錄；執行 `openbot -s "$HOME/.investment-legends/skills" "使用 legends-council 列出角色"` | `-s` 路徑按該專案文件。Windows 可用 `%USERPROFILE%` 展開路徑。 |
| OpenBot（nightly-labs 工作區版） | `--target openbot --workspace <實際工作區根目錄>` → 工作區 `.agents/skills` 及 `.claude/skills` | 先識別版本並確認技能頁面/實際 provider 掃描。此為手動檔案佈置，不改 OpenBot skills-lock.json，不冒充 Marketplace 安裝。 |
| 舊版 Zo Computer（具 Skills 目錄） | 在**該 Zo 的實際工作區**用 `--target zo --workspace <已確認根目錄>` → `Skills/` | 新會話核對已安裝技能；亦可使用 Zo 原生 Create Skill／匯入功能。 |
| 其他 Agent Skills 宿主 | `--target generic --skills-dir <已確認技能目錄>` | 由宿主文件查明載入方式及驗證。 |

`--target all-local` 可一次寫入四個本地標準技能路徑（即使未安裝該宿主）；`--target auto` 只根據 CLI 或設定目錄推測本地宿主，沒有偵測結果就只寫 portable。可重複 `--target`。自訂路徑用 generic。安裝器不安裝 AI 本身，不修改設定／登入資料，不同步遠端。

## 雲端或無安裝工具的 AI
1. 上載 ZIP，發送 `INSTALL-AI.txt`。要求 AI 使用自己的原生 Skills 匯入工具，或確認工作區及實際路徑後操作；必要時由用戶登入及批准。不能確認時不可嘗試任意系統路徑。
2. 新 Zo Cloud：當前 Zo 文件有工作區 Agents、Knowledge、CLI、MCP 等功能，與舊版 workspace/Skills 不能直接等同；先在該工作區確認自訂技能的入口。若沒有可驗證的原生安裝入口，採用純文字知識檔或四個獨立 Agent（由宿主用戶自行授權），不宣稱本包有自動 Zo Cloud 設定 API。雲端 Claude/Codex 亦需要其雲端匯入／專案設定，不會因本地 copy 自動生效。
3. ChatGPT、Gemini、DeepSeek 等可用 `portable/ALL-IN-ONE.md` 研究團隊，或各角色單檔；若無檔案支援，可貼上 TEAM-LITE。這只是會話指令；永久保存、背景運行、子代理、網頁及腳本取決於平台。沒有足夠 context 時，分別載入各角色或使用精簡版。

## 更新／移除
預設不覆蓋任何內容不同的同名技能。`--upgrade` 只會備份及升級完全匹配已知 v5/v6 的原版技能，保留用戶修改過的檔案。安裝失敗時先看錯誤列出的路徑；備份自己的技能，確認該版本不再需要後自行移出該目錄，再重跑。`--verify` 不寫檔。移除只刪除自己確認屬於本包的六個資料夾；保留其他 skill、MT5 本地紀錄和設定。檔案 SHA256 用於完整性檢查，不是數位簽章。

## 文件來源
- Agent Skills: https://agentskills.io/specification
- Codex: https://developers.openai.com/codex/skills
- Claude Code: https://code.claude.com/docs/en/skills
- Hermes: https://github.com/NousResearch/hermes-agent/blob/main/website/docs/user-guide/features/skills.md
- OpenClaw: https://docs.openclaw.ai/skills
- OpenBot CLI: https://github.com/next-open-ai/openbot/blob/main/docs/en/features/skills.md
- OpenBot workspace: https://github.com/nightly-labs/openbot/blob/main/docs/architecture/skills-and-plugins.md
- Zo legacy: https://old.zo.computer/guide/skills
- Zo current: https://www.zo.computer/docs/guide/install ; https://www.zo.computer/docs/guide/getting-started


## GitHub 版本
如果由已發布的 GitHub repo 安裝，具 Node.js / Git 權限的宿主可使用 `npx skills add NickBuddy2046/investment-legends@v7.2-rc1 --skill 'legends-*' -g`，先檢查 CLI 實際顯示角色並由用戶選擇宿主。Private repo 使用該用戶自己的 Git 授權，不共享發行者 token。Zo project-only 宿主應在其真實工作區選擇支援的 agent adapter（如已確認 promptscript 才用 `--agent promptscript`），不能假設 `-g` 可用。另保留本包無 Node 的 Python 安裝器。`--upgrade-v5`／`--upgrade-v6` 僅升級完全未修改的對應 RC1，`--upgrade` 接受已知的 v5、v6、v7 RC1 及 v7 RC2 原版。原目錄移至備份，不覆寫其他內容。MT5 網路整合見 `bridge/BRIDGE-START.md`。
來源： https://github.com/vercel-labs/skills/blob/main/docs/commands.md
