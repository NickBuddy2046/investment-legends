"""Stable explanations. Only allow-listed values enter a classroom support report."""
import json

ISSUES=(
 ('I01',('只接受明確指示',),'未認清買賣指令','未送單。一次只講一個方向同品種。指定手數放喺代號前面，放後面要加「手」。'),
 ('I06',('sized mode unavailable',),'目前模式不支援指定手數','限已啟用的 Demo「OpenBot 一句落單」。未開單，不可忽略指定手數。'),
 ('I03',('requested size exceeds cap',),'指定手數超出上限或為零','Demo 一句落單須大於零且不超過本機上限，最多 0.01 手。不會改細代落。'),
 ('I04',('requested size outside broker steps',),'券商不接受指定手數','請核對該合約最小手數及步進。不會湊整或放大。'),
 ('I05',('requested size mismatch','requested size needs exact handling'),'無法按指定手數準備','請核對指定手數和風險預算。工作台不會更改手數代落。'),
 ('I02',('未能核對交易室本人指令','一分鐘內嘅新指令','買賣方向不符','代號唔一致'),'未能核對本人原句','請核對原句、發訊人、時間、方向及券商代號，不要重送。'),
 ('R06',('portfolio duplicate',),'同一品種已有持倉','不加倉、不反手。現有倉位維持不變。'),
 ('R07',('portfolio protection',),'未能核對持倉及止損止盈','請在 MT5 檢查現有持倉、手數和保護價，不會修改舊倉。'),
 ('R08',('portfolio limit',),'合計風險或保證金超限','舊倉至止損嘅估計風險連新單及緩衝須符合全戶上限。'),
 ('R09',('portfolio changed','portfolio pending',),'有掛單或持倉狀態改變','請先核對 MT5，工作台不會改動現有交易或自動重試。'),
 ('S03',('ambiguous contract','exact name required'),'有多個可能合約','請提供完整券商代號，勿猜選。'),
 ('S04',('no matching contract','missing instrument'),'未能配對本輪標的','請檢查名稱或查詢券商代號。'),
 ('P05',('meeting in progress',),'上一輪仍在分析','請等待完成或取消上一輪。'),
 ('H01',('historical replay',),'歷史回放不適用','只限 Demo 只試算，須明示回放且具備可核對的歷史行情。'),
 ('Q05',('q05',),'報價時間校驗失敗','請核對 MT5 連線、報價時間及電腦時鐘。勿改時鐘或重送。'),
 ('Q06',('q06',),'10 秒內未取得足夠新報價','請等該商品 Bid／Ask 持續更新，確認交易時段。舊指令不會自動重試。'),
 ('V01',('四席核票',),'四席核票未通過','核對角色、回覆、時限及方向。分歧或觀望請停，不得代投。'),
 ('A01',('wrong mt5 account','教學模式只接受','unsupported contest','only demo'),'帳戶類型不符','請核對 MT5 登入狀態及帳戶類型。競賽帳戶不支援。'),
 ('A02',('bound account','account/server','terminal changed','wrong terminal','帳戶模式不符'),'帳戶或終端已改變','結束配對，再核對正確的終端及伺服器。'),
 ('A03',('not connected','mt5 unavailable','mt5 disconnected','connect to selected','initialize failed','連接失敗'),'尚未連上終端','開啟並登入所選 MT5，確認所選 terminal64.exe。'),
 ('A04',('permission disabled','trading or external','trading/expert'),'交易權限受限','請核對帳戶及終端權限。課堂先用離線練習，不降低保護。'),
 ('S01',('無候選','找不到符合','商品清單','未獲本機授權','exact broker','選擇一個合約'),'未選定合約','重掃清單，核對實際代號、幣別、合約大小與最小手數。'),
 ('S02',('合約規格','合約或規格','此方向','合約權限','broker does not allow','not permit market'),'合約或交易方向受限','核對合約規格及交易方向，請勿改用其他商品代替。'),
 ('Q01',('stale or future tick','no tick','invalid broker tick','invalid crossed bid/ask','市場報價顯示'),'報價未更新','檢查 Bid/Ask、交易時段、MT5 連線與 Windows 時鐘。超過 15 秒會暫停。'),
 ('Q02',('m15','m30','h1 ','h4 ','d1 ','換線','歷史數據'),'已收 K 線資料不足或有變','請在 MT5 同步 D1、H4、H1、M30、M15 各 21 根已收線後重新分析。'),
 ('Q03',('spread','點差'),'點差超限','以 Ask 減 Bid 核對價格單位，等待點差恢復。'),
 ('Q04',('偏離','price moved','quote moved','quote/risk','掃描已失效','行情已過期'),'報價偏離或掃描失效','作廢舊預覽，重新掃描及分析。'),
 ('R01',('minimum lot','lot outside','risk cap','risk share','estimated risk or margin increased','保證金','風險預算','margin exceeds','free-margin'),'手數、風險或保證金不符','核對最小手數、步進及保證金。最小手數也超額就跳過。'),
 ('R02',('existing positions','pending orders','exposure changed','cannot verify open'),'未能確認空倉','檢查全帳戶持倉及掛單，使用另一個空倉 Demo 練習。'),
 ('R05',('r05 order_check',),'MT5 未回傳預檢結果','請重連工作台，記下本機 API 錯誤碼。沒有送單。'),
 ('R03',('order_check','sl/tp','stop on wrong','invalid tp','unsupported fok'),'券商預檢未通過','在本機核對品種規格、止損距離及交易時段。'),
 ('R04',('unresolved','duplicate proposal','receipt record'),'先核對上次回執','查 MT5 歷史、持倉及本機紀錄，禁止重送。'),
 ('P01',('已有待核對','待確認','another ticket'),'已有預覽','先核對或取消上一份預覽。'),
 ('P02',('expired','過期','已停止'),'預覽已過期或配對已停止','檢查配對狀態，重新取價。'),
 ('P03',('10048','address already in use','forbidden'),'插件端點不可用','確認只有一個工作台使用此端點，再核對本機插件設定。'),
 ('P04',('請本人核對帳戶及啟用','confirmation does not match'),'本機核對不符','在私人畫面核對本次提示，勿把資料發到群組。'),
 ('X00',(),'未通過檢查','保留本機畫面，請導師現場核對。不要重送或分享私密資料。')
)
CODES={code:(title,action) for code,_,title,action in ISSUES}


def issue(error):
    message=str(error).casefold()
    return next((code for code,words,_,_ in ISSUES if any(x in message for x in words)),'X00')


def explain(code):
    title,action=CODES[code]
    return f'{code}  ·  {title}　{action}'


def report(code,*,classroom,active,plugin,scanned,previewed,cancelled):
    return json.dumps(dict(version='7.4-rc9',classroom=bool(classroom),active=bool(active),
                           local_plugin_started=bool(plugin),scan=bool(scanned),preview=bool(previewed),
                           cancellation=bool(cancelled),issue=code if code in CODES or code=='OK' else 'X00'),
                      ensure_ascii=True,sort_keys=True)

