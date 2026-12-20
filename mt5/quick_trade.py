"""Broker discovery and one local preview at a time. No network approval method."""
from dataclasses import replace
import re
import secrets
import time
import uuid
from council_plan import structure, calculate
from trade_core import (SCHEMA, require, valid_symbol, broker_num,
                        connected_account, preview, send_approved, tick_data, utc_now, stamp)
from datetime import timedelta

ALIASES={'BTC':'BTCUSD','BITCOIN':'BTCUSD','XBT':'BTCUSD','XBTUSD':'BTCUSD','比特幣':'BTCUSD',
         '黃金':'XAUUSD','GOLD':'XAUUSD','XAU':'XAUUSD','白銀':'XAGUSD','SILVER':'XAGUSD','XAG':'XAGUSD'}
ROOTS={'BTCUSD':('BTCUSD','XBTUSD','BITCOIN','BTC','XBT'),
       'XAUUSD':('XAUUSD','GOLD'),'XAGUSD':('XAGUSD','SILVER')}
FX='USD EUR GBP JPY CAD AUD NZD CHF HKD SGD CNH NOK SEK MXN ZAR TRY PLN'.split()


def canonical(q):
    require(isinstance(q,str) and 0<len(q.strip())<=40,'請填寫標的')
    value=q.strip().upper().replace('/','')
    result=ALIASES.get(value,value)
    require(valid_symbol(result),'請使用券商代號')
    return result


def group(asset):
    return asset in ROOTS or (len(asset)==6 and asset[:3] in FX and asset[3:] in FX)


def eligible(i,asset):
    name=getattr(i,'name',None)
    if not valid_symbol(name) or getattr(i,'custom',True):
        return False
    if not group(asset):
        return name.upper()==asset
    base=str(i.currency_base).upper()
    quote=str(i.currency_profit).upper()
    if quote!=asset[3:] or (base and ALIASES.get(base,base) not in (asset,asset[:3])):
        return False
    meta=' '.join(str(getattr(i,k,'')) for k in ('name','description','path','category')).upper()
    if re.search(r'BITCOIN[\s._-]*CASH|BCH|ETF|ETN|FUTUR|OPTIONS?|PERPETUAL|INVERSE|EQUITIES|STOCKS?|TRUST|MINERS?|USDT|USDC',meta):
        return False
    if getattr(i,'expiration_time',0) or getattr(i,'trade_calc_mode',-1) not in (0,2,3,4,5):
        return False
    stems='|'.join(ROOTS.get(asset,(asset,)))
    # Require unambiguous separators for arbitrary broker affixes. Never substring-match.
    return bool(re.fullmatch(r'(?:[A-Z0-9]{1,10}[._+#-]|[mM])?(?:'+stems+r')(?:[._+#-][A-Z0-9]{0,12}|[MR]|PRO|MINI|MICRO|STD)?',name.upper()))


def contract(i):
    return (i.name,i.currency_base,i.currency_profit,i.trade_calc_mode,
            broker_num(i.trade_contract_size,'contract size'),broker_num(i.trade_tick_size,'tick size'),
            broker_num(i.volume_min,'minimum lots'),broker_num(i.volume_step,'lot step'),
            i.volume_max,i.point,getattr(i,'path',''),getattr(i,'description',''),getattr(i,'expiration_time',0))


def discover(api,binding,query):
    connected_account(api,binding=binding)
    asset=canonical(query)
    symbols=api.symbols_get()
    require(symbols is not None,'券商商品清單讀取失敗')
    found={}
    for i in symbols:
        if not eligible(i,asset):
            continue
        if i.trade_mode not in (api.SYMBOL_TRADE_MODE_FULL,api.SYMBOL_TRADE_MODE_LONGONLY,api.SYMBOL_TRADE_MODE_SHORTONLY) or int(i.order_mode)&49!=49:
            continue
        require(i.name not in found,'券商代號重複，請核對終端')
        found[i.name]=i
    connected_account(api,binding=binding)
    require(found,'找不到符合幣別且可市價開倉並附 SL/TP 的商品。請查 MT5 規格及完整代號。')
    return found


class Quick:
    def __init__(self,api,binding,limits,journal,asset,selected,activation):
        require(activation==f'{binding.mode} {binding.account.login}','請本人核對帳戶及啟用')
        self.api,self.b,self.journal=api,binding,journal
        self.asset=canonical(asset)
        self.signature=contract(selected)
        self.symbol=selected.name
        self.limits=replace(limits,symbol=self.symbol).check()
        self.deadline=time.monotonic()+8*3600
        self.closed=False
        self.scans={}
        self.pending=None
        self.verify()
        if not api.symbol_info(self.symbol).visible:
            require(api.symbol_select(self.symbol,True),'未能加入市場報價')
        self.verify()

    def stop(self):
        self.closed=True
        self.pending=None
        self.scans.clear()

    def check(self):
        require(not self.closed and time.monotonic()<self.deadline,'已停止或過期，請重新啟用')
        try:
            connected_account(self.api,binding=self.b)
        except Exception:
            self.stop()
            raise

    def verify(self,side=None):
        self.check()
        try:
            found=discover(self.api,self.b,self.asset)
            i=self.api.symbol_info(self.symbol)
            require(self.symbol in found and i and contract(found[self.symbol])==self.signature==contract(i),
                    '合約或規格有變，請重新掃描及啟用')
            self.check()
        except Exception:
            self.stop()
            raise
        if side:
            require(side in ('BUY','SELL'),'方向錯誤')
            allowed=(self.api.SYMBOL_TRADE_MODE_FULL,self.api.SYMBOL_TRADE_MODE_LONGONLY if side=='BUY' else self.api.SYMBOL_TRADE_MODE_SHORTONLY)
            require(i.trade_mode in allowed and int(i.order_mode)&49==49,'此方向或附加止損止盈不可用')
        return i

    def market(self,side=None):
        i=self.verify(side)
        require(i.visible,'請先在 MT5 市場報價顯示已選代號')
        bars=structure(self.api,self.symbol,utc_now())
        bid,ask,tick=tick_data(self.api.symbol_info_tick(self.symbol),utc_now())
        require(ask-bid<=self.limits.max_spread_price+1e-10,'點差超限，暫停預覽')
        self.check()
        return dict(symbol=self.symbol,asset=self.asset,bid=bid,ask=ask,tick_at=stamp(tick),
                    tick_size=i.trade_tick_size,contract_size=i.trade_contract_size,
                    profit_currency=i.currency_profit,minimum=i.volume_min,step=i.volume_step,
                    sides=[s for s,k in [('BUY',self.api.SYMBOL_TRADE_MODE_LONGONLY),('SELL',self.api.SYMBOL_TRADE_MODE_SHORTONLY)]
                           if i.trade_mode in (self.api.SYMBOL_TRADE_MODE_FULL,k)],m15=bars)

    def scan(self,asset):
        require(canonical(asset) in (self.asset,self.symbol.upper()),'標的未獲本機授權，請重新掃描及配對')
        data=self.market()
        now=time.monotonic()
        self.scans={k:v for k,v in self.scans.items() if now-v[0]<180}
        require(len(self.scans)<32,'請稍後再掃描')
        key=secrets.token_urlsafe(18)
        self.scans[key]=(now,data)
        return dict(data,scan_id=key)

    def build(self,side,rule,expected=None):
        current=self.market(side)
        if expected is not None:
            require(expected['m15']==current['m15'],'已換線，請重新分析')
        self.journal.check_clear()
        now=utc_now()
        values=calculate(self.api,self.limits,side,rule,True)
        ticket=dict(values,schema=SCHEMA,intent='USER_SELECTED',symbol=self.symbol,side=side,
                    mode=self.b.mode,proposal_id=str(uuid.uuid4()),created_at=stamp(now),
                    expires_at=stamp(now+timedelta(minutes=1)))
        view=preview(self.api,ticket,self.limits,binding=self.b)
        require(view.risk_estimate<=view.risk_budget*rule['risk_share'],'超出指定風險預算')
        self.check()
        self.scans.clear()
        self.bar=current['m15']['bar_open_utc']
        require(structure(self.api,self.symbol,utc_now())['bar_open_utc']==self.bar,'已換線，請重新分析')
        self.pending=(view,rule,time.monotonic()+60)
        return view

    def propose(self,scan_id,symbol,side,method,rr,risk_share,mode,atr=None):
        require(mode==self.b.mode,'帳戶模式不符')
        require(self.pending is None,'已有待核對預覽')
        require(symbol==self.symbol and scan_id in self.scans,'代號不符或掃描已失效')
        created,old=self.scans.pop(scan_id)
        require(time.monotonic()-created<180,'行情已過期，請重新分析')
        require(method in ('swing','atr') and (method=='atr')==(atr is not None),'請核對止損算法')
        rule=dict(method=method,rr=rr,risk_share=risk_share)
        if atr is not None: rule['atr']=atr
        self.build(side,rule,old)
        return dict(status='LOCAL_PREVIEW_ONLY',symbol=symbol,side=side,submitted=False)

    def cancel(self):
        self.pending=None
        self.scans.clear()

    def refresh(self):
        require(self.pending,'沒有預覽')
        view,rule,_=self.pending
        self.cancel()
        require(structure(self.api,self.symbol,utc_now())['bar_open_utc']==self.bar,'已換線，請重新分析')
        return self.build(view.ticket['side'],rule)

    def approve_here(self,displayed):
        require(self.pending and self.pending[0] is displayed,'請重新核對預覽')
        view,rule,expiry=self.pending
        self.cancel()
        def guard():
            self.check()
            require(time.monotonic()<expiry,'預覽已過期')
            i=self.api.symbol_info(self.symbol)
            require(i and contract(i)==self.signature,'合約規格有變')
        guard()
        self.verify(view.ticket['side'])
        require(structure(self.api,self.symbol,utc_now())['bar_open_utc']==self.bar,'已換線，請重新分析')
        return send_approved(self.api,view,view.ticket,self.limits,self.journal,
                             f'{self.b.mode} {self.b.account.login}',binding=self.b,guard=guard)

