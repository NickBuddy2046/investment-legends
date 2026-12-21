"""Select a fresh contract for each meeting. No default symbol or cross-meeting authority."""
from dataclasses import replace
from datetime import datetime,timezone
from decimal import Decimal
import re
import time
from council_plan import lots, snap
from timeframes import read_frames
from demo_feed import SERVER, DemoFeed, matches_profile
from instrument_names import ALIASES, CURRENCIES, FAMILIES, candidates, classify, parse_alias
from quick_trade import FX, Quick, canonical, eligible, contract, group
from trade_core import require, connected_account, valid_symbol, broker_num


def name_ok(s):
    return (isinstance(s,str) and s==s.strip() and 0<len(s)<=40
            and re.fullmatch(r'[\w.#+@&() $%/:\-]+',s) and any(c.isalnum() for c in s))


def roster(api,b):
    connected_account(api,binding=b)
    items=api.symbols_get()
    require(items is not None,'商品清單讀取失敗')
    result={}
    for i in items:
        if getattr(i,'custom',True) or not name_ok(i.name): continue
        require(i.name not in result,'Ambiguous contract')
        result[i.name]=i
    connected_account(api,binding=b)
    return result


class BrokerBook:
    """One bound connection, rebuilt for each request. No global or disk preferences."""
    def __init__(self,api,b):
        self.api,self.binding=api,b
        self.preferences={}
        self.refresh()

    def refresh(self):
        current=roster(self.api,self.binding)
        groups={}
        for i in current.values():
            code=classify(i)
            if code:
                groups.setdefault(code,[]).append(i)
                if code in ('WTI','BRENT'):
                    groups.setdefault('OIL',[]).append(i)
        self.items,self.groups=current,groups
        return self

    def all_for(self,word):
        if word in CURRENCIES:
            c=CURRENCIES[word]
            return [i for i in self.items.values() if c in (i.currency_base,i.currency_profit)
                    and i.currency_base in FX and i.currency_profit in FX and i.currency_base!=i.currency_profit
                    and eligible(i,i.currency_base+i.currency_profit)]
        code=ALIASES[word]
        if code in FAMILIES or code=='OIL':
            return self.groups.get(code,[])
        return raw_matches(self.items,self.binding,code)

    def decide(self,text,*,remember=False):
        text=text.strip()
        alias=parse_alias(text)
        if not alias:
            hits=raw_matches(self.items,self.binding,text)
            return (hits[0],None) if len(hits)==1 else (None,candidates(hits,text))
        word,symbol=alias
        hits=self.all_for(word)
        if word in CURRENCIES:
            return None,candidates(hits,word)
        if not hits:
            if ALIASES[word] in self.preferences:
                self.preferences[ALIASES[word]]=None,None
            return None,candidates(hits,word)
        key=ALIASES[word]
        if symbol or key in self.preferences:
            snapshot=tuple(sorted((contract(i),i.trade_mode,i.order_mode) for i in hits))
            if symbol:
                chosen=next((i for i in hits if i.name==symbol),None)
                require(chosen,'代號唔一致，請核對券商合約。')
                if remember:
                    self.preferences[key]=(snapshot,symbol)
                return chosen,None
            old,choice=self.preferences[key]
            if old!=snapshot:
                self.preferences[key]=None,None
                return None,candidates(hits,word,'券商候選或合約有變，請重新指定「'+word+'=完整代號」。')
            return self.items[choice],None
        if len(hits)!=1:
            return None,candidates(hits,word)
        return hits[0],None


def lookup(api,b,query):
    term=query.strip()
    require(name_ok(term),'Missing instrument')
    book=BrokerBook(api,b)
    if term in ALIASES or term in CURRENCIES:
        hits=[i.name for i in book.all_for(term)]
    else:
        hits=[s for s in book.items if term.casefold() in s.casefold()]
    return dict(status='NAMES_ONLY',names=sorted(hits,key=str.casefold)[:20],count=len(hits),submitted=False)


def resolve(api,b,query):
    book=BrokerBook(api,b)
    alias=parse_alias(query.strip())
    if alias:
        word,symbol=alias
        return [i for i in book.all_for(word) if not symbol or i.name==symbol]
    return raw_matches(book.items,b,query)


def raw_matches(items,b,query):
    text=query.strip()
    exact=text.startswith('=')
    if exact: text=text[1:]
    require(name_ok(text),'Missing instrument')
    if exact:
        return [items[text]] if text in items else []
    direct=[i for s,i in items.items() if s.casefold()==text.casefold()]
    if not valid_symbol(text.replace('/','')) and text not in ('黃金','白銀','比特幣','黄金','白银','比特币'):
        return direct
    asset=canonical({'黄金':'黃金','白银':'白銀','比特币':'比特幣'}.get(text,text))
    if not group(asset): return direct
    found=[]
    for i in items.values():
        if not valid_symbol(i.name): continue
        match=eligible(i,asset) or (asset=='BTCUSD' and matches_profile(b,i))
        if (asset in ('XAUUSD','XAGUSD') and b.mode=='DEMO' and b.account.server==SERVER
            and i.name==asset and i.currency_base==i.currency_profit=='USD'
            and not getattr(i,'expiration_time',0) and i.trade_calc_mode in (0,2,3,4,5)):
            match=True
        if match: found.append(i)
    # A literal name with unrelated metadata cannot silently redirect an alias.
    if direct and not all(i in found for i in direct):
        return direct+[i for i in found if i not in direct] if found else []
    return found


class MarketQuick(Quick):
    def __init__(self,api,binding,limits,journal,answer,*,readonly):
        require(answer==f'{binding.mode} {binding.account.login}','請本人核對帳戶及啟用')
        require(not readonly or (binding.mode=='DEMO' and getattr(api,'classroom_only',False)),'Demo only')
        self.source=self.api=api
        self.book=BrokerBook(api,binding)
        self.b,self.journal,self.classroom=binding,journal,readonly
        self.limit_template=(replace(limits,max_volume=min(.01,limits.max_volume)) if readonly else limits).check()
        self.closed=self.log_failed=False
        self.scans={}
        self.pending=self.ballot=None
        self.epoch=0
        self.unselect()
        self.check()

    def unselect(self):
        require(not self.pending,'已有待核對預覽')
        self.symbol=self.asset=''
        self.signature=self.example=None
        self.historical=self.research=False
        self.api=self.source
        self.scans.clear()
        if self.ballot: self.ballot.clear()
        self.epoch+=1

    def select(self,query,goal):
        self.check()
        self.unselect()
        i,choices=self.book.refresh().decide(query)
        if choices is not None: return choices
        self.research=goal=='RESEARCH'
        self.historical=goal.startswith('REPLAY_')
        if self.historical:
            require(self.classroom and self.b.mode=='DEMO','Historical replay requires read-only Demo')
        if not self.research:
            require(valid_symbol(i.name),'Exact broker symbol not supported for trading')
        self.asset=self.symbol=i.name
        self.signature=contract(i)
        point=broker_num(i.point,'point')
        lim=self.limit_template
        # In price units, never reuse a large CFD tolerance on a small FX quote.
        self.limits=replace(lim,symbol=i.name,max_spread_price=min(lim.max_spread_price,point*50),
                            max_drift_price=min(lim.max_drift_price,point*50))
        if not self.research: self.limits.check()
        self.verify()
        if not i.visible:
            require(self.source.symbol_select(i.name,True),'未能加入市場報價')
        if not self.historical and self.b.mode=='DEMO' and self.b.account.server==SERVER:
            tick=self.source.symbol_info_tick(i.name)
            require(tick,'No tick returned from MT5')
            age=time.time()-tick.time
            # A cached +02 quote only starts sampling. DemoFeed must still
            # verify three distinct recent observations before market access.
            shifted=-1<=age+7200<=15
            require(-5<=age<=15 or shifted,'Stale or future tick')
            if matches_profile(self.b,i) or shifted:
                self.api=DemoFeed(self.source,self.b,i)
        self.check()

    def verify(self,side=None):
        self.check()
        require(self.symbol,'Missing instrument')
        i=self.api.symbol_info(self.symbol)
        require(i and not i.custom and contract(i)==self.signature,'合約規格有變')
        if not self.research:
            modes={'BUY':self.api.SYMBOL_TRADE_MODE_LONGONLY,'SELL':self.api.SYMBOL_TRADE_MODE_SHORTONLY}
            allowed=[self.api.SYMBOL_TRADE_MODE_FULL]+[v for k,v in modes.items() if side in (None,k)]
            require(i.trade_mode in allowed and int(i.order_mode)&49==49,'合約權限或此方向不符')
        self.check()
        return i

    def scan(self,asset):
        require(asset==self.symbol and asset,'未獲本機授權')
        import secrets
        data=self.market()
        key=secrets.token_urlsafe(18)
        self.scans.clear()
        self.scans[key]=(time.monotonic(),data)
        return dict(data,scan_id=key)

    def market(self,side=None):
        if not self.historical:
            data=super().market(side)
            if self.research: data['sides']=[]
            return data
        require(self.classroom and self.b.mode=='DEMO','Historical replay unavailable')
        i=self.verify(side)
        tick=self.api.symbol_info_tick(i.name)
        require(tick and i.visible and 15<time.time()-tick.time<7*86400,'Historical replay needs a recent closed session')
        bid,ask=broker_num(tick.bid,'bid'),broker_num(tick.ask,'ask')
        require(0<=ask-bid<=self.limits.max_spread_price+1e-10,'點差超限')
        # Preserve the unadjusted MT5 timestamps. No live clock is changed.
        when=datetime.fromtimestamp(tick.time,timezone.utc)
        data=read_frames(self.api,i.name,when,replay=True)
        self.check()
        return dict(symbol=i.name,asset=i.name,source='HISTORICAL_REPLAY_ONLY',bid=bid,ask=ask,
                    tick_mt5=when.strftime('%Y-%m-%d %H:%M:%S'),tick_size=i.trade_tick_size,
                    contract_size=i.trade_contract_size,profit_currency=i.currency_profit,
                    minimum=i.volume_min,step=i.volume_step,**data,
                    sides=[k for k,v in [('BUY',self.api.SYMBOL_TRADE_MODE_LONGONLY),
                                         ('SELL',self.api.SYMBOL_TRADE_MODE_SHORTONLY)]
                           if i.trade_mode in (self.api.SYMBOL_TRADE_MODE_FULL,v)])

    def replay_example(self,mid,side):
        require(self.historical and self.classroom and self.b.mode=='DEMO' and not self.pending,
                'Historical replay unavailable')
        snap0=self.market(side)
        require(snap0==self.ballot.base and side in snap0['sides'],'Historical replay changed')
        buy=side=='BUY'
        price=snap0['ask' if buy else 'bid']
        size=Decimal(str(snap0['tick_size']))
        floor=Decimal(str(snap0['m15']['low10' if buy else 'high10']))
        sl=snap(floor-size if buy else floor+size,size,not buy)
        require(0<sl<snap0['bid'] if buy else sl>snap0['ask'],'Stop on wrong side')
        ref=Decimal(str(price))
        tp=snap(ref+2*(ref-Decimal(str(sl))),size,buy)
        require(tp>0,'Invalid TP')
        vol=lots(self.api,self.limits,self.verify(side),buy,price,sl,.5)
        self.ballot.check(mid)
        self.example=(self.symbol,side,snap0['tick_mt5'],price,vol,sl,tp)
        return dict(status='HISTORICAL_REPLAY_ONLY',symbol=self.symbol,side=side,
                    tick_mt5=snap0['tick_mt5'],submitted=False)

    def cancel(self):
        super().cancel()
        self.unselect()

    def build(self,*args,**kwargs):
        require(not self.historical and not self.research,'Historical replay cannot create tickets')
        return super().build(*args,**kwargs)

    def approve_here(self,displayed,*,before_send=None):
        require(not self.historical and not self.research,'Historical replay cannot be submitted')
        return super().approve_here(displayed,before_send=before_send)
