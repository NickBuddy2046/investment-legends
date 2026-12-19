# 發行者｜獨立 GitHub Release

發行工具已準備，未在 GitHub 帳戶建立或公開任何新 repo。先完成 Windows Demo 及遠端驗收（見 qa/SELF-REVIEW.md）。本包是 RC1，不代表投資收益或真倉可用。預設私人 repo，避免把商業產品意外公開；Private repo 的 Release 同樣要獲准帳戶登入，單有 link 不夠。Public repo 的原始碼、Skills 和 Release 可被所有人讀取及轉發，請自行決定。

## 建立新 repo 及上傳 release（一次）
在發行者自己的電腦安裝 Python 3.9+、Git 和 GitHub CLI（https://cli.github.com/）。Windows 可先雙擊 `github/Setup-Publisher-Windows.cmd`，同意由官方 WinGet 安裝 Git/GitHub CLI；重新開啟終端。引導模式在需要時會請你批准開啟瀏覽器登入 GitHub；亦可自行 `gh auth login`，確認登入正確帳戶。切勿將 token 貼給 AI 或上載 config。解壓完整產品後，雙擊 `Publish-GitHub-Windows.cmd`（預設 private，名稱 investment-legends）；或在套裝根目錄執行：

```sh
python3 github/publish.py --repo investment-legends
```

若已決定公開所有內容，可明確使用 `--public`，再輸入 `PUBLIC` 確認。若同名 repo 已存在，新建模式會停止，不覆寫。引導選單亦支援更新完全未修改的 v6/v7 RC1 repo（`--update`）或繼續發布已完整推送的 RC2 repo（`--resume`）。兩者均核對原版 SHA256 清單、所有追蹤檔案及乾淨 main，須再親自確認。修改過的 repo 停止並請 owner 手動處理；原 visibility 不變、不 force push、不刪 tag。工具校驗 SHA256 清單、以 allowlist 建立獨立暫存 Git repo、建立全新遠端 repo 並發布 `v7.0-rc2` prerelease ZIP 和 SHA256。`--check-only` 可只驗證本地封裝、不連 GitHub。沒有 `git`、`gh`、網路或授權則不能發布。

手動方案：建立新 repo，將 GitHub-ready 源碼提交至 main；建立 tag `v7.0-rc2` Release 並上傳正式 ZIP 與 SHA256 檔。不要把本地環境 `.env`、`private-config.json`、SQLite、終端設定、密碼或任何客戶資料加入 repo。文件及程式內的例子為測試資料。不要在其他現有 repo 覆寫或 force push。

## 客戶只需收到這個連結
發布成功後終端會列出 `https://github.com/OWNER/investment-legends/releases/tag/v7.0-rc2`（OWNER 是實際帳戶，未發布前不是真實連結）。客戶可把 repo URL 交給 AI，或直接下載 Release 的 `Investment-Legends-v7.0-RC2-One-Click-Installer.zip`。Private repo 需先邀請客戶的 GitHub 帳戶，且每個 AI 環境必須有自己的授權；不共享發行者的 PAT。公開版才可匿名讀取。之後新版本保留 tag；不使用浮動 main 作為已驗證版本。候選版用固定 tag，不用 `/releases/latest`（prerelease 未必會顯示）。

參考： https://cli.github.com/manual/gh_repo_create 、https://cli.github.com/manual/gh_release_create 、https://docs.github.com/en/repositories/releasing-projects-on-github/managing-releases-in-a-repository
