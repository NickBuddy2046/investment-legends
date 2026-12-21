"""MT5 execution core. Demo by default. Live requires a separate local session. The legacy Relay and Desk remain Demo only.
Broker object is injected for deterministic tests. Does not recommend orders.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
import json
from contextlib import closing
import math
from pathlib import Path
import re
import sqlite3
import uuid

SCHEMA='legends.mt5.order.v1'
MAGIC=50612025
FIELDS={'schema','proposal_id','created_at','expires_at','mode','intent','symbol','side','volume','sl','tp','reference_price'}
UNRESOLVED=('SENDING','UNKNOWN','PARTIAL','PLACED')

class TradeError(Exception):
    pass

def require(condition,message):
    if not condition:
        raise TradeError(message)

def number(value,name,positive=True):
    require(type(value) in (int,float), f'{name}: must be a JSON number, not text/bool')
    try: x=float(value)
    except (ValueError, OverflowError): raise TradeError(f'{name}: invalid number')
    require(math.isfinite(x) and (x>0 if positive else x>=0), f'{name}: invalid or non-finite number')
    return x

def utc_now(): return datetime.now(timezone.utc)
def stamp(t): return t.astimezone(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z')
def parse_time(s):
    require(isinstance(s,str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z',s) is not None,'Timestamp must be UTC ISO8601 ending Z')
    try: return datetime.fromisoformat(s[:-1]+'+00:00')
    except ValueError: raise TradeError('Invalid timestamp')

def no_duplicates(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,f'Duplicate JSON key: {k}')
        out[k]=v
    return out

def load_ticket(raw, now=None):
    require(isinstance(raw,str) and len(raw.encode('utf-8'))<=16384,'JSON too large or invalid')
    def bad_constant(x): raise TradeError('Non-finite JSON constant: '+x)
    try: data=json.loads(raw,object_pairs_hook=no_duplicates,parse_constant=bad_constant)
    except (ValueError,RecursionError) as e: raise TradeError(f'Invalid JSON: {e}')
    return validate_ticket(data,now)

def valid_symbol(s):
    return isinstance(s,str) and re.fullmatch(r'[A-Za-z0-9._+\-#]{1,40}',s) is not None

def validate_ticket(data, now=None, *, mode='DEMO'):
    now=now or utc_now()
    require(isinstance(data,dict) and set(data)==FIELDS, 'Ticket schema fields missing or unexpected; no extra account/risk/approval fields allowed')
    require(data['schema']==SCHEMA and mode in ('DEMO','LIVE') and data['mode']==mode and data['intent']=='USER_SELECTED','Mode mismatch, invalid intent or incorrect schema')
    try: ident=uuid.UUID(data['proposal_id'])
    except (ValueError,TypeError,AttributeError): raise TradeError('proposal_id must be canonical UUIDv4')
    require(ident.version==4 and str(ident)==data['proposal_id'],'proposal_id must be canonical UUIDv4')
    start,end=parse_time(data['created_at']),parse_time(data['expires_at'])
    require(start<=now+timedelta(seconds=5),'Ticket created in the future; check UTC clock')
    require(start<end<=start+timedelta(minutes=10),'Ticket expiry must be within 10 minutes of creation')
    require(now<end,'Ticket expired; create a new user-selected ticket')
    require(valid_symbol(data['symbol']),'Invalid exact broker symbol')
    require(data['side'] in ('BUY','SELL'),'Side must be BUY or SELL')
    out=dict(data)
    for k in ('volume','sl','tp','reference_price'): out[k]=number(data[k],k)
    if out['side']=='BUY': require(out['sl']<out['reference_price']<out['tp'],'BUY requires SL < reference < TP')
    else: require(out['tp']<out['reference_price']<out['sl'],'SELL requires TP < reference < SL')
    return out

def make_ticket(symbol,side,volume,sl,tp,reference_price,now=None):
    now=now or utc_now()
    return validate_ticket({'schema':SCHEMA,'proposal_id':str(uuid.uuid4()),'created_at':stamp(now),
        'expires_at':stamp(now+timedelta(minutes=5)),'mode':'DEMO','intent':'USER_SELECTED',
        'symbol':symbol,'side':side,'volume':volume,'sl':sl,'tp':tp,'reference_price':reference_price},now)

@dataclass(frozen=True)
class Limits:
    # Example limits for DEMO. Local user must review; none taken from imported JSON.
    symbol: str='XAUUSD'
    max_volume: float=0.01
    risk_pct: float=0.5
    max_spread_price: float=0.50
    max_drift_price: float=0.50
    deviation_points: int=10
    cost_buffer: float=1.0
    max_margin_fraction: float=0.25
    def check(self):
        require(valid_symbol(self.symbol),'Set exact locally allowed symbol')
        require(number(self.max_volume,'max_volume')<=100,'max_volume out of range')
        require(number(self.risk_pct,'risk_pct')<=2,'Risk cap must be <= 2%')
        number(self.max_spread_price,'max_spread_price'); number(self.max_drift_price,'max_drift_price')
        require(type(self.deviation_points)==int and 0<=self.deviation_points<=1000,'Deviation must be integer 0..1000 points')
        number(self.cost_buffer,'cost_buffer',False)
        require(number(self.max_margin_fraction,'max_margin_fraction')<=0.5,'Margin fraction must be <= 0.5')
        return self

@dataclass(frozen=True)
class Account:
    login: int
    server: str
    currency: str

@dataclass(frozen=True)
class Preview:
    ticket: dict
    account: Account
    terminal_path: str
    limits: Limits
    price: float
    bid: float
    ask: float
    spread: float
    point: float
    tick_size: float
    stop_distance: float
    risk_estimate: float
    equity: float
    risk_budget: float
    margin: float
    free_margin: float
    filling: str
    checked_at: datetime
    request: dict
    exposure: tuple|None=None  # Never included in a summary or a request.
    def summary(self):
        return {'account':asdict(self.account),'terminal_path':self.terminal_path,'mode':self.ticket['mode'],
                'ticket':self.ticket,'bid':self.bid,'ask':self.ask,'reference_entry':self.price,
                'spread_price':self.spread,'point':self.point,'tick_size':self.tick_size,'stop_distance':self.stop_distance,
                'estimated_loss_with_buffer':self.risk_estimate,'equity':self.equity,'risk_budget':self.risk_budget,
                'estimated_margin':self.margin,'free_margin':self.free_margin,'filling':self.filling,
                'checked_at':stamp(self.checked_at),'limits':asdict(self.limits),'order_check':'PASS (not a fill)'}

def broker_num(x,name,positive=True):
    try: return number(x,name,positive)
    except TradeError: raise TradeError('Broker data invalid: '+name)

def tick_data(tick,now):
    require(tick is not None,'No tick returned from MT5')
    bid,ask=broker_num(tick.bid,'bid'),broker_num(tick.ask,'ask')
    require(ask>=bid,'Invalid crossed bid/ask')
    t_msc=getattr(tick,'time_msc',0)
    try:
        ts=datetime.fromtimestamp(t_msc/1000 if t_msc else tick.time,timezone.utc)
    except (ValueError,OSError,OverflowError,TypeError,AttributeError): raise TradeError('Invalid broker tick time')
    age=(now-ts).total_seconds()
    require(-5<=age<=15,f'Stale or future tick ({age:.1f}s); market must be active and clock synced')
    return bid,ask,ts

def aligned(x,step,origin=0):
    try:
        k=(Decimal(str(x))-Decimal(str(origin)))/Decimal(str(step))
        return abs(k-k.to_integral_value())<=Decimal('0.0000001')
    except (InvalidOperation,ZeroDivisionError): return False

@dataclass(frozen=True)
class Binding:
    account: Account
    path: str
    data_path: str
    mode: str

def connected_account(api, expected=None, terminal_path=None, *, binding=None):
    ti=api.terminal_info(); ai=api.account_info()
    require(ti is not None and ai is not None and getattr(ti,'connected',False),'MT5 terminal/account is not connected')
    mode=binding.mode if binding else 'DEMO'
    wanted=api.ACCOUNT_TRADE_MODE_DEMO if mode=='DEMO' else getattr(api,'ACCOUNT_TRADE_MODE_REAL',None)
    require(mode in ('DEMO','LIVE') and type(wanted) is int and type(getattr(ai,'trade_mode',None)) is int and ai.trade_mode==wanted,'Wrong MT5 account type or unsupported contest account')
    if binding:
        require(binding.data_path and getattr(ti,'data_path',None)==binding.data_path and ti.path==binding.path and
                Account(ai.login,ai.server,ai.currency)==binding.account,'Bound account or MT5 terminal changed')
    if not (mode=='DEMO' and getattr(api,'classroom_only',False) is True):
        require(getattr(ti,'trade_allowed',False) and not getattr(ti,'tradeapi_disabled',True),'MT5 trading or external Python API is disabled; check terminal settings')
        require(getattr(ai,'trade_allowed',False) and getattr(ai,'trade_expert',False),'Account trading/expert permission disabled')
    account=Account(int(ai.login),str(ai.server),str(ai.currency))
    require(account.login>0 and bool(account.server) and bool(account.currency),'Account identity incomplete')
    path=str(getattr(ti,'path',''))
    require(bool(path),'Cannot identify terminal path')
    if expected is not None: require(account==expected,'Account/server/currency changed since approval')
    if terminal_path is not None: require(path==terminal_path,'Terminal changed since approval')
    return ai,account,path

def portfolio_state(api,binding,limits,now):
    """Local only. A different protected Demo contract may remain open."""
    require(binding is not None and binding.mode=='DEMO' and limits.max_volume<=.01
            and not getattr(api,'classroom_only',False),'Portfolio protection')
    positions,orders=api.positions_get(),api.orders_get()
    require(positions is not None and orders is not None,'Cannot verify open positions/pending orders')
    require(not orders,'Portfolio pending')
    from quick_trade import matches, ROOTS, FX
    from instrument_names import family
    def key(symbol):
        if family(symbol): return 'INDEX_OR_OIL:'+family(symbol)
        for asset in ROOTS:
            if matches(symbol,asset): return asset
        for pair in re.findall(r'(?=([A-Z]{6}))',symbol.upper()):
            if pair[:3] in FX and pair[3:] in FX and matches(symbol,pair): return pair
        return symbol.upper()
    seen={key(limits.symbol)}
    rows=[]
    total=0.
    for p in positions:
        symbol=getattr(p,'symbol',None)
        require(valid_symbol(symbol),'Portfolio protection')
        asset=key(symbol)
        require(asset not in seen,'Portfolio duplicate')
        seen.add(asset)
        ticket=getattr(p,'ticket',None)
        side=getattr(p,'type',None)
        require(type(ticket) is int and ticket>0 and type(side) is int and side in (0,1),'Portfolio protection')
        volume,sl,tp,entry=(broker_num(getattr(p,k,None),'Portfolio protection') for k in ('volume','sl','tp','price_open'))
        require(volume<=.01,'Portfolio protection')
        reader=getattr(api,'portfolio_tick',api.symbol_info_tick)
        bid,ask,_=tick_data(reader(symbol),now)
        buy=side==0
        price=bid if buy else ask
        require((sl<price<tp if buy else tp<price<sl),'Portfolio protection')
        # Equity includes floating P/L. Also cover the original entry if more conservative.
        start=max(entry,price) if buy else min(entry,price)
        loss=api.order_calc_profit(api.ORDER_TYPE_BUY if buy else api.ORDER_TYPE_SELL,symbol,volume,start,sl)
        require(type(loss) in (float,int) and math.isfinite(loss) and loss<0,'Portfolio protection')
        total+=-loss+limits.cost_buffer
        rows.append((ticket,symbol,side,volume,entry,sl,tp))
    return tuple(sorted(rows)),total


def check_portfolio(ai,limits,existing,risk,margin):
    equity=broker_num(ai.equity,'equity')
    free=broker_num(ai.margin_free,'free margin')
    used=broker_num(getattr(ai,'margin',None),'Portfolio protection',False) if existing else 0.
    require(existing+risk<=equity*limits.risk_pct/100 and
            margin<=free*limits.max_margin_fraction and
            used+margin<=(free+used)*limits.max_margin_fraction,'Portfolio limit')


def preview(api,ticket,limits,now=None,previous=None,*,binding=None,demo_portfolio=False):
    now=now or utc_now()
    t=validate_ticket(ticket,now,mode=binding.mode if binding else 'DEMO'); limits.check()
    require(t['symbol']==limits.symbol,'Ticket symbol is not the exact locally allowed symbol')
    if previous:
        require(t==previous.ticket and limits==previous.limits,'Ticket or local limits changed; preview again')
        require(0 <= (now-previous.checked_at).total_seconds() <= 60,'Preview expired (60s); preview again')
    ai,account,path=connected_account(api,previous.account if previous else None,previous.terminal_path if previous else None,binding=binding)
    exposure=None
    if demo_portfolio:
        exposure,existing=portfolio_state(api,binding,limits,now)
    else:
        positions,orders=api.positions_get(),api.orders_get()
        require(positions is not None and orders is not None,'Cannot verify open positions/pending orders')
        require(len(positions)==0 and len(orders)==0,'Existing positions or pending orders present; no adding/netting in this version')
    if previous: require(previous.exposure==exposure,'Portfolio changed')
    info=api.symbol_info(t['symbol'])
    require(info is not None,'Exact broker symbol not found (check suffix)')
    if not getattr(info,'visible',False):
        require(api.symbol_select(t['symbol'],True),'Cannot select exact broker symbol')
        info=api.symbol_info(t['symbol']); require(info is not None,'No symbol data after selection')
    long=t['side']=='BUY'
    allowed=(api.SYMBOL_TRADE_MODE_FULL,api.SYMBOL_TRADE_MODE_LONGONLY if long else api.SYMBOL_TRADE_MODE_SHORTONLY)
    require(info.trade_mode in allowed,'Broker does not allow opening this side')
    # SYMBOL_ORDER_MARKET=1, SL=16, TP=32 bit flags; no unprotected opening.
    require(int(info.order_mode)&49==49,'Broker symbol does not permit market + SL + TP in one request')
    point,ticksize=broker_num(info.point,'point'),broker_num(info.trade_tick_size,'tick size')
    vmin,vmax,step=broker_num(info.volume_min,'min lot'),broker_num(info.volume_max,'max lot'),broker_num(info.volume_step,'lot step')
    v=t['volume']
    require(vmin<=v<=min(vmax,limits.max_volume) and aligned(v,step,vmin),'Lot outside broker/local limits or not aligned to step')
    vlimit=broker_num(info.volume_limit,'volume limit',False)
    require(not vlimit or v<=vlimit,'Volume limit exceeded')
    require(aligned(t['sl'],ticksize) and aligned(t['tp'],ticksize),'SL/TP not aligned to broker tick size')
    bid,ask,_=tick_data(api.symbol_info_tick(t['symbol']),now)
    price=ask if long else bid; spread=ask-bid
    require(spread<=limits.max_spread_price+1e-10,'Spread exceeds local cap (quote price units)')
    require(abs(price-t['reference_price'])<=limits.max_drift_price+1e-10,'Price moved beyond approved reference; new ticket needed')
    if previous: require(abs(price-previous.price)<=limits.max_drift_price+1e-10,'Price moved beyond preview; preview again')
    sd=broker_num(info.trade_stops_level,'stops level',False)*point
    # Broker triggers BUY exits on Bid, SELL exits on Ask. Ensure also profitable TP at reference/current entry.
    # Demo chat already reserved the whole drift band. Never move that band
    # with the quote or add the allowance twice. order_check uses current price.
    anchor=previous.price if demo_portfolio and previous is not None else price
    adverse=anchor + (1 if long else -1)*(limits.max_drift_price+limits.deviation_points*point)
    require(adverse>0 and math.isfinite(adverse),'Invalid adverse-entry estimate')
    sl,tp=t['sl'],t['tp']
    if long:
        require(sl<bid and tp>ask and bid-sl+1e-10>=sd and tp-bid+1e-10>=sd and tp>adverse,'BUY SL/TP wrong side, too close or TP below adverse-entry estimate')
    else:
        require(sl>ask and tp<bid and sl-ask+1e-10>=sd and ask-tp+1e-10>=sd and tp<adverse,'SELL SL/TP wrong side, too close or TP above adverse-entry estimate')
    kind=api.ORDER_TYPE_BUY if long else api.ORDER_TYPE_SELL
    estimate=api.order_calc_profit(kind,t['symbol'],v,adverse,sl)
    require(type(estimate) in (int,float) and math.isfinite(estimate) and estimate<0,'Cannot calculate valid SL loss in deposit currency')
    risk=abs(estimate)+limits.cost_buffer
    equity=broker_num(ai.equity,'equity'); free=broker_num(ai.margin_free,'free margin')
    budget=equity*limits.risk_pct/100
    require(risk<=budget,'Estimated SL loss + buffers exceeds local equity risk cap')
    margin=api.order_calc_margin(kind,t['symbol'],v,adverse)
    margin=broker_num(margin,'estimated margin')
    require(margin<=free*limits.max_margin_fraction,'Estimated margin exceeds local free-margin cap')
    if demo_portfolio: check_portfolio(ai,limits,existing,risk,margin)
    execution=int(info.trade_exemode); flags=int(info.filling_mode)
    if execution in (api.SYMBOL_TRADE_EXECUTION_REQUEST,api.SYMBOL_TRADE_EXECUTION_INSTANT) or flags&1:
        fill,fill_name=api.ORDER_FILLING_FOK,'FOK'
    elif flags&2:
        fill,fill_name=api.ORDER_FILLING_IOC,'IOC'
    else: raise TradeError('No supported FOK/IOC fill policy; RETURN not used')
    request={'action':api.TRADE_ACTION_DEAL,'symbol':t['symbol'],'volume':v,'type':kind,
        'sl':sl,'tp':tp,'deviation':limits.deviation_points,'magic':MAGIC,
        'comment':'IL5-'+t['proposal_id'].replace('-','')[:20],'type_time':api.ORDER_TIME_GTC,'type_filling':fill}
    # Market execution market orders do not need a price. Deviation is not a guaranteed bound.
    if execution!=api.SYMBOL_TRADE_EXECUTION_MARKET: request['price']=price
    checked=api.order_check(dict(request))
    require(checked is not None and getattr(checked,'retcode',None)==0,
            f"order_check refused or unavailable: {getattr(checked,'retcode',None)} {getattr(checked,'comment','')}")
    # Detect account change around broker check before showing approval.
    connected_account(api,account,path,binding=binding)
    return Preview(dict(t),account,path,limits,price,bid,ask,spread,point,ticksize,sd,risk,equity,budget,margin,free,fill_name,now,request,exposure)

class Journal:
    """Local durable attempt ledger. No auto retry; unresolved result locks future sends."""
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as c, c:
            c.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, state TEXT NOT NULL, utc TEXT NOT NULL, payload TEXT NOT NULL, result TEXT)')
    def connect(self):
        c=sqlite3.connect(self.path,timeout=3); c.execute('PRAGMA synchronous=FULL'); return c
    def check_clear(self):
        with closing(self.connect()) as c:
            require(not c.execute('SELECT id FROM attempts WHERE state IN (?,?,?,?) LIMIT 1',UNRESOLVED).fetchone(),
                'Unresolved previous submission; inspect the MT5 history first')
    def reserve(self,p):
        c=self.connect()
        try:
            c.execute('BEGIN IMMEDIATE')
            require(not c.execute('SELECT id FROM attempts WHERE state IN (?,?,?,?) LIMIT 1',UNRESOLVED).fetchone(),
                'Unresolved previous submission; check MT5 terminal/history before any further trade. No automatic unlock.')
            require(not c.execute('SELECT id FROM attempts WHERE id=?',(p.ticket['proposal_id'],)).fetchone(),'Duplicate proposal ID: never resend')
            c.execute('INSERT INTO attempts VALUES (?,?,?,?,NULL)',(p.ticket['proposal_id'],'SENDING',stamp(utc_now()),json.dumps(p.summary(),ensure_ascii=False,default=str)))
            c.commit()
        finally: c.close()
    def finish(self,ident,state,result):
        with closing(self.connect()) as c, c:
            changed=c.execute('UPDATE attempts SET state=?, result=? WHERE id=? AND state=?',(state,json.dumps(result,ensure_ascii=False,default=str),ident,'SENDING'))
            require(changed.rowcount==1,'Receipt record changed. Check terminal history before continuing.')
    def reconcile(self,ident,note,confirmation):
        require(confirmation==f'RECONCILE {ident}','Manual reconciliation confirmation required')
        require(isinstance(note,str) and 12<=len(note.strip())<=1000,'Record terminal/history evidence in your own words (12-1000 characters)')
        c=self.connect()
        try:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT state,result FROM attempts WHERE id=?',(ident,)).fetchone()
            require(row is not None and row[0] in UNRESOLVED,'No unresolved record for this ID')
            # The operator attests to checking MT5; never claim automated broker verification.
            result={'previous_state':row[0],'previous_result':row[1],'operator_note':note.strip(),'reconciled_at':stamp(utc_now()),'operator_attested_only':True}
            c.execute('UPDATE attempts SET state=?,result=? WHERE id=?',('RECONCILED',json.dumps(result,ensure_ascii=False),ident)); c.commit()
        finally: c.close()
    def lookup(self,ident):
        with closing(self.connect()) as c:
            return c.execute("SELECT state,result FROM attempts WHERE id=?",(ident,)).fetchone()
    def rows(self):
        with closing(self.connect()) as c:
            return c.execute('SELECT id,state,utc,result FROM attempts ORDER BY utc DESC LIMIT 100').fetchall()

def result_summary(r):
    # Only safe local broker result fields, never credentials.
    return {k:getattr(r,k,None) for k in ('retcode','deal','order','volume','price','bid','ask','comment','request_id','retcode_external')}

def classify_done(result,requested):
    # A market request can be acknowledged without a confirmed full deal.
    volume=result.get('volume')
    price=result.get('price')
    deal=result.get('deal')
    if not (type(deal) is int and deal>0 and type(price) in (int,float)
            and math.isfinite(price) and price>0 and type(volume) in (int,float)
            and math.isfinite(volume) and volume>0):
        return 'UNKNOWN'
    if math.isclose(volume,requested,rel_tol=1e-10,abs_tol=1e-12):
        return 'DONE'
    return 'PARTIAL' if volume<requested else 'UNKNOWN'


def check_demo_quote(view,bid,ask,dist):
    """Only for the protected Demo chat route. No moving reference or retry."""
    t,lim=view.ticket,view.limits
    require(view.exposure is not None and t['mode']=='DEMO' and lim.max_volume<=.01,'Portfolio protection')
    buy=t['side']=='BUY'
    price=ask if buy else bid
    require(0<=ask-bid<=lim.max_spread_price+1e-10,'Spread changed after check')
    require(max(abs(price-t['reference_price']),abs(bid-view.bid),abs(ask-view.ask))
            <=lim.max_drift_price+1e-10,'Quote moved beyond approved preview')
    sl,tp=t['sl'],t['tp']
    if buy:
        require(sl<bid and tp>ask and bid-sl+1e-10>=dist and tp-bid+1e-10>=dist,'BUY SL/TP changed after check')
    else:
        require(sl>ask and tp<bid and sl-ask+1e-10>=dist and ask-tp+1e-10>=dist,'SELL SL/TP changed after check')


def send_approved(api,old,ticket,limits,journal,confirmation,now=None,*,binding=None,guard=None,risk_share=1,before_send=None):
    require(not getattr(api,'classroom_only',False),'教學模式不允許送單')
    mode=binding.mode if binding else 'DEMO'
    if binding is not None:
        require(callable(guard),'Approval session required')
        guard()
    require(confirmation==f'{mode} {old.account.login}','Local account confirmation does not match')
    fresh=preview(api,ticket,limits,now,previous=old,binding=binding,demo_portfolio=old.exposure is not None)
    require(0<number(risk_share,'risk_share')<=1 and fresh.risk_estimate<=fresh.risk_budget*risk_share,'Current risk share exceeded')
    # The bounds are unchanged. Reject higher loss or margin even at the same anchor.
    require(fresh.risk_estimate<=old.risk_estimate+1e-8 and fresh.margin<=old.margin+1e-8,
            'Estimated risk or margin increased; preview again')
    require(fresh.filling==old.filling,'Broker filling changed; preview again')
    journal.reserve(fresh)  # Durable claim BEFORE external side effect. Blocks concurrent sends.
    ident=fresh.ticket['proposal_id']
    try:
        # Final account + expiry checks. Account switching can still race the terminal.
        validate_ticket(fresh.ticket,now or utc_now(),mode=mode)
        ai,_,_=connected_account(api,fresh.account,fresh.terminal_path,binding=binding)
        if fresh.exposure is not None:
            current,existing=portfolio_state(api,binding,limits,now or utc_now())
            require(current==fresh.exposure,'Portfolio changed')
            check_portfolio(ai,limits,existing,fresh.risk_estimate,fresh.margin)
        else:
            positions,orders=api.positions_get(),api.orders_get()
            require(positions is not None and orders is not None and not positions and not orders,'Exposure changed after check')
        # Check the last quote again just before submitting. A new, worse entry needs a new preview.
        last_bid,last_ask,_=tick_data(api.symbol_info_tick(fresh.ticket['symbol']),now or utc_now())
        last_price=last_ask if fresh.ticket['side']=='BUY' else last_bid
        require(last_ask-last_bid<=limits.max_spread_price+1e-10,'Spread changed after check')
        require(abs(last_price-fresh.ticket['reference_price'])<=limits.max_drift_price+1e-10,'Quote moved beyond ticket reference')
        require(abs(last_price-old.price)<=limits.max_drift_price+1e-10,'Quote moved beyond approved preview')
        # Stop/target distances can become invalid if bid and ask move independently.
        sl,tp=fresh.ticket['sl'],fresh.ticket['tp']; dist=fresh.stop_distance
        if old.exposure is not None:
            check_demo_quote(old,last_bid,last_ask,dist)
        elif fresh.ticket['side']=='BUY':
            require(last_price<=fresh.price+1e-10 and sl<last_bid and tp>last_ask and last_bid-sl+1e-10>=dist and tp-last_bid+1e-10>=dist,'BUY quote/risk changed after check')
        else:
            require(last_price>=fresh.price-1e-10 and sl>last_ask and tp<last_bid and sl-last_ask+1e-10>=dist and last_ask-tp+1e-10>=dist,'SELL quote/risk changed after check')
        connected_account(api,fresh.account,fresh.terminal_path,binding=binding)
        if binding is not None:
            guard()
            end=now or utc_now()
            validate_ticket(fresh.ticket,end,mode=mode)
            require(0 <= (end-old.checked_at).total_seconds() <= 60,'Preview expired')
        elif guard: guard()
    except Exception as e:
        journal.finish(ident,'BLOCKED',{'error':str(e),'sent':False}); raise
    try:
        if before_send is not None: before_send()
        r=api.order_send(dict(fresh.request))
        if r is None: state='UNKNOWN'; result={'error':'No order_send result; verify terminal/history before doing anything'}
        else:
            result=result_summary(r); code=getattr(r,'retcode',None)
            if code==getattr(api,'TRADE_RETCODE_DONE',10009):
                state=classify_done(result,fresh.ticket['volume'])
            elif code==getattr(api,'TRADE_RETCODE_DONE_PARTIAL',10010): state='PARTIAL'
            elif code==getattr(api,'TRADE_RETCODE_PLACED',10008): state='PLACED'
            # Explicit invalid request/rejection codes, no retries even here.
            elif code in {10004,10006,10013,10014,10015,10016,10017,10018,10019,10021,10022,10030}: state='REJECTED'
            else: state='UNKNOWN'
    except Exception as e:
        state='UNKNOWN'; result={'error':f'order_send raised: {type(e).__name__}; check terminal/history'}
    journal.finish(ident,state,result)
    return {'proposal_id':ident,'state':state,'broker_result':result,
        'notice':'Verify actual trade, volume and SL/TP in MT5 terminal. Do not retry automatically. Estimated loss is not guaranteed.'}
