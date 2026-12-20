"""Dedicated link gateway. Only the Windows operator can bind/arm a session."""
from dataclasses import dataclass
from datetime import timedelta
import html, json, re, secrets, threading, time
from urllib.parse import parse_qs
from trade_core import (Account, Binding, TradeError, require, validate_ticket, preview,
                        send_approved, connected_account, tick_data, utc_now, stamp,
                        no_duplicates, SCHEMA, UNRESOLVED)
from snapshot import export_market
from council_plan import calculate, diagnostics, structure, btc_symbols

LOCAL='http://127.0.0.1:18766'
TUNNEL='http://127.0.0.1:8766'
HOST=re.compile(r'https://(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
def check_origin(origin,mode):
    require(mode in ('DEMO','LIVE'),'Choose a mode')
    if origin==LOCAL or (mode=='DEMO' and origin==TUNNEL): return
    require(HOST.fullmatch(origin) and len(origin)<260,'Use a dedicated HTTPS hostname without a path')
    if mode=='LIVE':
        require(not origin.endswith(('.trycloudflare.com','.localhost','.local')),'Live requires a fixed private gateway hostname')

def bind(api,mode):
    a=api.account_info(); t=api.terminal_info()
    require(a and t and mode in ('DEMO','LIVE'),'MT5 unavailable')
    b=Binding(Account(a.login,a.server,a.currency),t.path,getattr(t,'data_path',None),mode)
    connected_account(api,binding=b)
    return b

def same(a,b):
    return isinstance(a,str) and isinstance(b,str) and bool(b) and a.isascii() and secrets.compare_digest(a,b)

@dataclass
class Draft:
    ticket: dict
    link: str
    expires: float
    state: str='PENDING'
    view: object=None
    nonce: str=''
    preview_until: float=0
    receipt: object=None
    rule: object=None

class Session:
    def __init__(self,api,binding,limits,journal,origin,activation,*,council=False):
        self.council=council
        check_origin(origin,binding.mode)
        require(activation==f'{binding.mode} {binding.account.login}','Explicit local activation required')
        self.api=api; self.b=binding; self.limits=limits.check(); self.journal=journal
        self.origin=origin; self.mode=binding.mode; self.symbol=limits.symbol
        self.lock=threading.Lock(); self.closed=threading.Event()
        self.id=secrets.token_urlsafe(24); self.token=secrets.token_urlsafe(32)
        self.local=origin==LOCAL
        self.password=f'{secrets.randbelow(100000000):08d}' if self.local else secrets.token_urlsafe(16)
        self.deadline=time.monotonic()+8*3600
        self.items={}; self.bad=0; self.enabled=False
        self.check_account()
        info=api.symbol_info(self.symbol)
        require(info and info.visible,'Add the exact symbol to Market Watch')
    def stop(self):
        self.closed.set()
    def guard(self):
        require(self.enabled and not self.closed.is_set() and time.monotonic()<self.deadline,'Session offline or expired')
    def check_account(self):
        try: connected_account(self.api,binding=self.b)
        except Exception:
            self.stop(); raise
    def quote(self):
        self.guard(); self.check_account()
        bid,ask,t=tick_data(self.api.symbol_info_tick(self.symbol),utc_now())
        self.check_account()
        return dict(mode=self.mode,symbol=self.symbol,bid=bid,ask=ask,tick_at=stamp(t),session=self.id)
    def inspect(self):
        self.guard(); self.check_account()
        data=diagnostics(self.api,self.symbol)
        data.update(mode=self.mode,session=self.id,council=self.council,spread_cap=self.limits.max_spread_price,
                    volume_cap=self.limits.max_volume,drift_cap=self.limits.max_drift_price)
        if self.local and any(k in self.symbol.upper() for k in ('BTC','BITCOIN','XBT')):
            data['alternatives']=[diagnostics(self.api,s) for s in btc_symbols(self.api) if s!=self.symbol][:15]
        if data['fresh']:
            try: data['m15']=structure(self.api,self.symbol,utc_now())
            except (TradeError,AttributeError,TypeError,ValueError,KeyError,OverflowError):
                data['m15_issue']='Check the latest 21 closed M15 bars and UTC clock'
        self.check_account()
        return data
    def evaluate(self,ticket,rule):
        self.guard(); self.check_account()
        if rule is not None:
            ticket={**ticket,**calculate(self.api,self.limits,ticket['side'],rule,self.council)}
        view=preview(self.api,ticket,self.limits,binding=self.b)
        if rule is not None and 'volume' not in rule:
            require(view.risk_estimate<=view.risk_budget*rule.get('risk_share',1),'Chosen risk fraction exceeded; refresh')
        self.guard()
        return view
    def draft(self,d,*,smart=False):
        fields={'symbol','side','volume','sl','tp','reference_price','mode','session','proposal_id'}
        if smart: fields=(fields-{'volume','sl','tp','reference_price'})|{'rule'}
        require(type(d) is dict and set(d)==fields and d['session']==self.id and d['mode']==self.mode and d['symbol']==self.symbol,'Wrong fields, mode, session or symbol')
        now=utc_now()
        ticket=({k:v for k,v in d.items() if k!='session'}|
            dict(schema=SCHEMA,intent='USER_SELECTED',created_at=stamp(now),expires_at=stamp(now+timedelta(minutes=5))))
        rule=ticket.pop('rule',None)
        if smart: require(isinstance(rule,dict),'Calculation plan required')
        ident=ticket['proposal_id']
        require(type(ident) is str and len(ident)==36,'Invalid proposal ID')
        require(ident not in self.items and self.journal.lookup(ident) is None,'ID already used; check receipt')
        require(len(self.items)<100,'Session limit reached')
        self.expire()
        require(not any(x.state=='PENDING' for x in self.items.values()),'Another ticket is pending')
        self.guard(); self.check_account()
        self.journal.check_clear()
        v=self.evaluate(ticket,rule)
        x=Draft(v.ticket,secrets.token_urlsafe(32),time.monotonic()+300,rule=rule)
        self.items[ident]=x
        result=dict(state=x.state,proposal_id=ident,mode=self.mode,expires_at=ticket['expires_at'],confirm_url=self.origin+'/review/'+x.link)
        if smart:
            result.update(estimate={k:v.ticket[k] for k in ('symbol','side','volume','reference_price','sl','tp')},rule=rule,
                          recalculate_at_review=True)
        return result
    def expire(self):
        for x in self.items.values():
            if x.state=='PENDING' and (time.monotonic()>=x.expires or stamp(utc_now())>=x.ticket['expires_at']):
                x.state='EXPIRED'; x.nonce=''
    def get_pending(self,key):
        self.guard(); self.expire()
        x=next((v for v in self.items.values() if same(key,v.link)),None)
        require(x and x.state=='PENDING','This link is invalid, expired or already used')
        return x
    def unlock(self,x,password):
        require(self.get_pending(x.link) is x,'Wrong link')
        if not same(password,self.password):
            self.bad+=1
            if self.bad>=5: self.stop()
            raise TradeError('Invalid approval password')
        self.refresh(x)
    def refresh(self,x):
        x.nonce=''
        self.journal.check_clear()
        x.view=self.evaluate(x.ticket,x.rule)
        x.ticket=x.view.ticket
        x.preview_until=time.monotonic()+60
        x.nonce=secrets.token_urlsafe(32)
    def decide(self,x,nonce,action):
        require(self.get_pending(x.link) is x and same(nonce,x.nonce),'Review required')
        x.nonce=''
        if action=='cancel':
            x.state='CANCELLED'; return
        require(action=='approve-'+self.mode and x.view and time.monotonic()<x.preview_until,'Review expired or invalid')
        self.check_account()
        x.state='PROCESSING'
        def guard():
            self.guard()
            require(time.monotonic()<min(x.preview_until,x.expires),'Expired approval')
        try:
            r=send_approved(self.api,x.view,x.ticket,self.limits,self.journal,
                f'{self.mode} {self.b.account.login}',binding=self.b,guard=guard,risk_share=(x.rule or {}).get('risk_share',1))
            x.state=r['state']
            x.receipt={k:r['broker_result'].get(k) for k in ('retcode','price','volume')}
        except Exception:
            x.state='UNKNOWN'
            record=self.journal.lookup(x.ticket['proposal_id'])
            if not record or record[0]=='BLOCKED': x.state='BLOCKED'
            raise
    def status(self,ident):
        self.expire()
        x=self.items.get(ident)
        require(x is not None,'Unknown proposal in this session')
        return dict(state=x.state,mode=self.mode,proposal_id=ident,broker=x.receipt)
    def route(self,e):
        path=e['PATH_INFO']; method=e['REQUEST_METHOD']
        require(e.get('HTTP_HOST')==self.origin.split('//')[1] and not e.get('QUERY_STRING'),'Invalid host or query')
        if self.local:
            require(e.get('REMOTE_ADDR')=='127.0.0.1' and self.origin==LOCAL and
                not any(k.startswith(('HTTP_FORWARDED','HTTP_X_FORWARDED','HTTP_CF_CONNECTING_IP','HTTP_VIA','HTTP_X_REAL_IP')) for k in e),
                'Only direct local access is supported')
        if path=='/health' and method=='GET': return dict(instance=self.id)
        self.guard()
        if path.startswith('/api/'):
            require(same(e.get('HTTP_AUTHORIZATION'),'Bearer '+self.token),'Unauthorised')
            if method=='GET' and path=='/api/inspect': return self.inspect()
            if method=='GET' and path=='/api/quote': return self.quote()
            if method=='GET' and path=='/api/market':
                self.check_account(); data=export_market(self.api,self.symbol); self.check_account()
                return dict(snapshot=data,session=self.id,mode=self.mode)
            if method=='GET' and path.startswith('/api/receipt/'): return self.status(path[13:])
            if method=='POST' and path in ('/api/draft','/api/plan'):
                return self.draft(json.loads(body(e,'application/json'),object_pairs_hook=no_duplicates),smart=path=='/api/plan')
            raise TradeError('Unsupported AI request')
        require(path.startswith('/review/'),'Unknown route')
        x=self.get_pending(path[8:])
        if method=='GET': return login_page(self)
        require(method=='POST' and e.get('HTTP_ORIGIN')==self.origin and e.get('HTTP_SEC_FETCH_SITE','same-origin')=='same-origin' and not e.get('HTTP_AUTHORIZATION'),'Human form required')
        fields=parse_qs(body(e,'application/x-www-form-urlencoded'),strict_parsing=True,max_num_fields=3)
        require(all(len(v)==1 for v in fields.values()),'Invalid form')
        if set(fields)=={'password'}:
            self.unlock(x,fields['password'][0]); return review_page(self,x)
        require(set(fields)=={'action','nonce'},'Invalid confirmation')
        if fields['action'][0]=='refresh':
            require(x.rule is not None and same(fields['nonce'][0],x.nonce) and time.monotonic()<x.preview_until,'Review required')
            self.refresh(x)
            return review_page(self,x)
        try:
            self.decide(x,fields['nonce'][0],fields['action'][0])
        except TradeError as ex:
            # Only pre-reservation price/risk checks can return a new preview.
            # A reserved/attempted request must never be replayed.
            if (x.rule is not None and x.state=='BLOCKED' and
                str(ex).startswith(('Price moved beyond','Estimated risk or margin increased')) and
                self.journal.lookup(x.ticket['proposal_id']) is None):
                self.refresh(x)
                x.state='PENDING'
                return review_page(self,x,changed=True)
            raise
        return page(self.mode,'工單結果',f'<h2>{esc(x.state)}</h2><p>請到 MT5 核對成交、實際手數及止損止盈。如結果不明，切勿重送。</p>')
    def __call__(self,e,start):
        status='200 OK'
        try:
            with self.lock:
                result=self.route(e)
        except Exception as ex:
            status='400 Bad Request'
            msg='請檢查工作台及 MT5 紀錄，切勿重送。'
            if isinstance(ex,TradeError):
                msg=str(ex).split(':')[0][:135]
                if e.get('PATH_INFO','').startswith('/review/'):
                    msg={'Invalid approval password':'確認密碼錯誤，累計五次失敗須重新配對。',
                         'This link is invalid, expired or already used':'連結無效、過期或已使用。',
                         'Review expired or invalid':'預覽已過期，請重新核對。',
                         'Review required':'請重新核對工單。',
                         'Session offline or expired':'配對已停止或到期。',
                         'Estimated risk or margin increased; preview again':'估算風險或保證金上升，本次未送單。請先查回執及最新報價。'}.get(msg,msg)
                if 'order_check' in msg: msg='MT5 order_check refused'
            result=page(self.mode,'未能完成',f'<p>{esc(msg)}</p><p>請核對 MT5 紀錄，切勿重送。</p>') if e.get('PATH_INFO','').startswith('/review/') else {'error':msg}
        is_web=isinstance(result,str)
        raw=(result if is_web else json.dumps(result,allow_nan=False)).encode()
        start(status,[('Content-Type',('text/html' if is_web else 'application/json')+'; charset=utf-8'),
            ('Content-Length',str(len(raw))),('Cache-Control','private, no-store, max-age=0'),
            ('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('X-Frame-Options','DENY'),
            ('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")])
        return [raw]

def body(e,kind):
    require(e.get('CONTENT_TYPE','').split(';')[0]==kind,'Wrong content type')
    n=int(e.get('CONTENT_LENGTH') or '0')
    require(0<n<=4096,'Invalid body length')
    return e['wsgi.input'].read(n).decode('utf8')

def esc(v): return html.escape(str(v),quote=True)
def page(mode,title,body):
    accent='#aa3526' if mode=='LIVE' else '#126152'
    badge='LIVE · 真倉資金' if mode=='LIVE' else 'DEMO · 模擬帳戶'
    return f'''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Investment Legends</title><style>
body{{background:#f1f4f4;color:#1b3035;font:16px/1.55 system-ui;margin:0}}main{{max-width:460px;margin:3vh auto;background:white;padding:24px;border-radius:16px}}
strong,small{{color:{accent};font-weight:700}}h1{{font-size:24px}}div{{display:flex;justify-content:space-between;gap:12px;border-bottom:1px solid #e0e8e9;padding:8px 0}}
b{{text-align:right;overflow-wrap:anywhere}}p{{color:#46565e}}button,input{{display:block;width:100%;padding:13px;font:inherit;box-sizing:border-box;margin-top:12px;border:1px solid #9aa;border-radius:8px}}
button{{border:none;background:{accent};color:white;font-weight:700;cursor:pointer}}button.secondary{{background:#e7eced;color:#26373d}}</style>
<main><small>INVESTMENT LEGENDS　/　{badge}</small><h1>{title}</h1>{body}</main></html>'''
def login_page(s):
    hint='請確認網址開頭是 http://127.0.0.1:18766/review/，再輸入工作台顯示的 8 位本人確認碼。' if s.local else '請先核對網址與 Windows 工作台顯示的網域一致。'
    return page(s.mode,'核對工單',f'''<p>{hint}只在此頁輸入本次配對的確認密碼。不要把密碼交給 AI，亦不要輸入券商密碼。</p>
<form method="post" autocomplete="off"><input required type="password" name="password" aria-label="確認密碼" placeholder="本次配對的確認密碼" maxlength="64"><button>查看預覽（不送單）</button></form>''')
def review_page(s,x,changed=False):
    p=x.view; t=p.ticket; a=p.account; cur=a.currency
    fields=[('交易帳戶',f'{a.login} · {a.server}'),('商品',t['symbol']),('方向及手數',f'{t["side"]} · {t["volume"]} lots'),
        ('參考價 / 預覽價',f'{t["reference_price"]} / {p.price}'),('止損 / 止盈',f'{t["sl"]} / {t["tp"]}'),
        ('預計止損含緩衝',f'{p.risk_estimate:.2f} {cur}'),('預計保證金',f'{p.margin:.2f} {cur}'),
        ('本機風險預算',f'{p.risk_budget:.2f} {cur}'),('工單期限 UTC',t['expires_at']),('工單編號',t['proposal_id'])]
    if changed: fields.insert(0,('未送單','報價或風險變動，已重新計算。請重新核對。'))
    refresh=''
    if x.rule is not None:
        rule=x.rule
        sl='指定價' if 'sl' in rule else ('M15 近十根高低位外一格' if rule['method']=='swing' else f"M15 波幅 × {rule['atr']}")
        tp='指定價' if 'tp' in rule else f"{rule['rr']}R"
        vol='指定手數' if 'volume' in rule else f"按本地風險預算 {100*rule.get('risk_share',1):g}% 計算"
        fields.insert(2,('本次試算',f'{sl} · {tp} · {vol}'))
        refresh='<button class="secondary" name="action" value="refresh">按最新報價重算（不送單）</button>'
    rows=''.join(f'<div>{k}<b>{esc(v)}</b></div>' for k,v in fields)
    text='確認動用真實資金，送出一筆市價單' if s.mode=='LIVE' else '確認送出一筆 Demo 市價單'
    return page(s.mode,'市價開倉 · 尚未送單',rows+f'''<p>以本頁最新數字為準。R 倍數以試算報價計，實際成交比例可有差異。預覽最多有效 60 秒。下單前會重新檢查價格及帳戶。滑點、跳空與費用可令實際損失高於估算。請核對所有數字。</p>
<form method="post"><input type="hidden" name="nonce" value="{x.nonce}">{refresh}<button class="secondary" name="action" value="cancel">取消工單</button><button name="action" value="approve-{s.mode}">{text}</button></form>''')
