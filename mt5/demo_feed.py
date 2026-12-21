"""Session-local time adapter for validated Alpari Demo contracts.
Only tick and supported bar timestamps are translated. No PC clock or ticket changes.
"""
from types import SimpleNamespace
import time
from trade_core import connected_account, require, tick_data, utc_now
from council_plan import structure
from timeframes import PERIODS

SYMBOL='BITCOIN'
SERVER='Alpari-MT5-Demo'


def matches_profile(binding,i):
    return (binding.mode=='DEMO' and binding.account.server==SERVER and
            getattr(i,'name',None)==SYMBOL and getattr(i,'custom',True) is False and
            i.currency_base=='USD' and i.currency_profit=='USD' and
            getattr(i,'path','')==r'Crypto CFD\BITCOIN' and
            getattr(i,'description','').strip().upper()=='1 LOT = 1 BITCOIN' and
            getattr(i,'trade_calc_mode',None)==4 and not getattr(i,'expiration_time',0) and
            i.trade_contract_size==1 and i.volume_min==i.volume_step==i.trade_tick_size==i.point==.01)


def stamp_ms(tick):
    raw=getattr(tick,'time_msc',0)
    require(type(raw) is int and raw>0 and raw//1000==tick.time,'Q05 invalid quote clock')
    return raw


def sample_offset(read,wall=time.time,elapsed=time.monotonic,sleep=time.sleep):
    # No rounding arbitrary broker timestamps into a fresh quote. Accept only
    # the two known encodings, on a moving feed with bounded arrival lag.
    start=elapsed()
    origin=wall()
    last=None
    count=0
    while elapsed()-start<10:
        stamp=stamp_ms(read())
        now=wall()
        at=elapsed()
        require(abs((now-origin)-(at-start))<2,'Q05 clock changed')
        if at-start>=10: break
        if last is None:
            offset=7200 if -1<=now+7200-stamp/1000<=15 else 0
        lag=now+offset-stamp/1000
        require(-1<=lag<=15,'Q05 quote time not verified')
        require(last is None or stamp>=last,'Q05 clock moved backwards')
        # The first read may be a cached tick. Never time a moving feed from
        # an old quote, or count a repeated read as another observation.
        if lag>5:
            count=0
        elif last!=stamp and lag<=2:
            if not count:
                first,began=stamp,at
            count+=1
            if count>=3 and stamp-first>=1000 and at-began>=1:
                require(abs((stamp-first)/1000-(at-began))<=2,'Q05 inconsistent feed time')
                return offset,stamp
        last=stamp
        sleep(.15)
    require(False,'Q06 need new ticks')


class DemoFeed:
    def __init__(self,api,binding,selected=None):
        self.base=api
        self.binding=binding
        self.instrument=selected.name if selected is not None else SYMBOL
        if selected is not None:
            from quick_trade import contract
            require(binding.mode=='DEMO' and binding.account.server==SERVER,'Q05 unrecognized server')
            self.expected=contract(selected)
        else:
            self.expected=None
        self.check()
        self.offset,self.last=sample_offset(lambda:api.symbol_info_tick(self.instrument))
        self.check()
        self.wall=time.time()
        self.mono=time.monotonic()
        tick_data(self.symbol_info_tick(self.instrument),utc_now())
        structure(self,self.instrument,utc_now())

    def __getattr__(self,key):
        return getattr(self.base,key)

    def check(self):
        connected_account(self.base,binding=self.binding)
        current=self.base.symbol_info(self.instrument)
        if self.expected is None:
            require(matches_profile(self.binding,current),'合約規格有變')
        else:
            from quick_trade import contract
            require(current and not current.custom and contract(current)==self.expected,'合約規格有變')
        if 'wall' in self.__dict__:
            require(abs(time.time()-self.wall-(time.monotonic()-self.mono))<2,'Q05 clock changed')

    def symbol_info_tick(self,symbol):
        require(symbol==self.instrument,'合約規格有變')
        self.check()
        tick=self.base.symbol_info_tick(symbol)
        ms=stamp_ms(tick)
        require(ms>=self.last,'Q05 clock moved backwards')
        adjusted=ms-self.offset*1000
        result=SimpleNamespace(time=adjusted//1000,time_msc=adjusted,bid=tick.bid,ask=tick.ask)
        tick_data(result,utc_now())
        self.last=ms
        return result

    def portfolio_tick(self,symbol):
        # The verified server offset applies on this binding only. Keep the selected
        # instrument's monotonic tick cursor independent of all other contracts.
        self.check()
        tick=self.base.symbol_info_tick(symbol)
        require(tick is not None,'No tick')
        ms=stamp_ms(tick)-self.offset*1000
        return SimpleNamespace(time=ms//1000,time_msc=ms,bid=tick.bid,ask=tick.ask)

    def copy_rates_from_pos(self,symbol,tf,pos,count):
        frame=next((k for k in PERIODS if getattr(self.base,'TIMEFRAME_'+k,None)==tf),None)
        require(symbol==self.instrument and frame and pos==1 and count==21,'Unsupported bar request')
        self.check()
        rows=self.base.copy_rates_from_pos(symbol,tf,pos,count)
        require(rows is not None and len(rows)==count,frame+' history unavailable')
        try:
            bars=[dict(time=int(r['time'])-self.offset,open=r['open'],high=r['high'],low=r['low'],close=r['close']) for r in rows]
        except (KeyError,IndexError,TypeError,ValueError,OverflowError):
            require(False,frame+' incomplete OHLC')
        require(all((r['time']+self.offset)%min(3600,PERIODS[frame])==0 for r in bars),'Q05 misaligned bars')
        return bars

    def order_send(self,request):
        self.check()
        require(not getattr(self.base,'classroom_only',False) and request.get('symbol')==self.instrument,
                'Demo contract mismatch')
        return self.base.order_send(request)


def adapt(api,binding,info):
    return DemoFeed(api,binding) if matches_profile(binding,info) else api
