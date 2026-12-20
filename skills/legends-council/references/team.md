# 已有團隊的使用方式

沒有獨立 Bot 時繼續用單一 AI，清楚標明分角色模擬。想建立新團隊就在宿主建立主持人和四個獨立角色，按下方方法核對。已有團隊直接重用，禁止改名、改人格、刪除記憶或擅自切換工作電腦。

## OpenBot 群組優先

先看 [群組安裝指引](https://github.com/NickBuddy2046/investment-legends/blob/classroom-v7.4-rc5/OPENBOT.md)。主持人用 legends-chair 工作流程。只在本人要求下派發任務。每次先用 list_channel_bots 取得完整名單，按四位全名唯一配對。每位獨立 start_task，記錄各自的 runId，再分別 wait_for_task。只看平台回執，成員、會議代號或任務不符就停。只支援 delegate_task 時按宿主工具結構一次指定一位，缺核對資料就標示未核實。群組不需要本機命令，也不能使用 MT5 或回傳確認連結。

## 可選的本機紀錄及核對工具

有可信任的本機終端才使用。以下在 legends-council 目錄執行，PRIVATE 必須換成使用者專用、技能及同步目錄以外的資料夾。不要把私人內容貼到群組。使用原生 JSON，不准由 AI 編造或補寫回執。工具只核對輸入一致性，無法證明本機檔案真偽。

1. 將實際 list_channel_bots 回傳的 bots 及 truncated 存為 roster.json。執行 `python scripts/team.py --dir PRIVATE pair --host openbot --roster roster.json`。姓名不唯一或使用別名時，經本人核對後加 `--mapping map.json`，格式為角色代號對實際 Bot ID。保存配對後仍要重查本輪名單重跑 pair，成員更換時需本人核對再改用新的專用資料夾。
2. `python scripts/team.py --dir PRIVATE prepare --test` 產生虛構任務。只點一位加 `--role simons`。正式研究時經本人授權，可將 --test 換成 `--snapshot inspect.json` 或 `--snapshot -`，使用同機私人 link_client.py inspect 產生的原始輸出。只傳產生的 tasks，勿分享 inspect.json。快照含帳戶相關資料，優先透過標準輸入，勿放在共享或公開目錄。
3. 將每個 tasks[角色] 原樣交給該平台的 start_task。把原始回執按角色組成 starts.json，每位有 botId、runId、status（queued）。`python scripts/team.py --dir PRIVATE started --id MEETING --input starts.json`。MEETING 換為本輪會議代號。
4. 等待上述各任務。將完成的原始回執按角色組成 replies.json，每位含 botId、runId、status（completed）及 result 字串。字串內必須是 meeting、role、evidence、risk、unknown 五個欄位的 JSON。`python scripts/team.py --dir PRIVATE collect --id MEETING --input replies.json`。五分鐘內收齊才報完成。逐位列證據、風險及未知，再總結分歧。失敗先查原紀錄，勿自動重派。
5. 正式四人研究在建立後 180 秒內可用 `python scripts/team.py --dir PRIVATE reuse --id MEETING --input new-inspect.json`。必須重新取得實時快照，檢查同一配對、模式、商品、已收 M15、點差和價格偏離。點名、單人或缺席不可複用。此指令永遠不會批准交易。

## Hermes 獨立 profiles

先用已安裝的 Hermes 核對 profile 名稱及 CLI 選項。四個獨立 profile 各自載入對應 legends-角色技能，例如將群組包的 legends-simons 置於量化研究員自己的技能目錄，主持人使用 legends-council。命令會呼叫本機設定的模型，可能產生費用。勿在技能未驗證、profile 不明或不允許對外傳送資料時執行。

以實際 profile 名作 id，核實顯示名後建立 roster.json。以下為格式示例。

```json
{"truncated":false,"bots":[{"id":"value","name":"Warren Buffett"},{"id":"trend","name":"Jesse Livermore"},{"id":"macro","name":"Ray Dalio"},{"id":"quant","name":"Jim Simons"}]}
```

```text
python scripts/team.py --dir PRIVATE pair --host hermes --roster roster.json
python scripts/team.py --dir PRIVATE hermes --test
```

hermes 命令可選 --role 或以 --snapshot 替代 --test。它並行呼叫四個本機 CLI 程序。任務編號為本機產生的關聯代號，不能當作 OpenBot 平台回執。沒有安裝 CLI、使用不支援的啟動器或輸出格式不合時，停止並報錯。不要把群組輸出當成私人委託。
