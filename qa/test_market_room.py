import copy,time,unittest
from types import SimpleNamespace as NS
import test_studio
from room import Room
from quick_mcp import IDENTITIES, ROLES
from trade_core import TradeError, Limits
from demo_orders import ProbeAPI
from market_room import MarketQuick
import desk


class Multi(unittest.TestCase):
    def setUp(self):
        f=test_studio.Studio()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.api=a=f.api
        self.b=f.b
        self.j=f.j
        self.symbols={}
        for sym,base,p,point,size in [('BITCOIN','BTC',47100,.01,1),('EURUSD.m','EUR',1.1,.00001,100000),('XAUUSD','XAU',2400,.01,100),('US30.cash','USD',36500,.1,1)]:
            i=copy.copy(a.info)
            i.name=sym
            i.currency_base=base
            i.description=sym
            i.point=i.trade_tick_size=point
            i.trade_contract_size=size
            i.price=p
            self.symbols[sym]=i
        a.symbols_get=lambda:list(self.symbols.values())
        a.symbol_info=self.symbols.get
        self.age=0
        self.spread=3
        def tick(s):
            i=self.symbols[s]
            now=int(time.time())-self.age
            return NS(time=now,time_msc=now*1000,bid=i.price,ask=round(i.price+self.spread*i.point,7))
        a.symbol_info_tick=tick
        def bars(s,tf,pos,n):
            self.assertEqual((tf,pos,n),(15,1,21))
            i=self.symbols[s]
            ts=tick(s).time//900*900
            return [dict(time=ts-(n-j)*900,high=i.price+80*i.point,low=i.price-80*i.point,close=i.price) for j in range(n)]
        a.copy_rates_from_pos=bars
        self.connect()

    def connect(self,dry=True):
        a=ProbeAPI(self.api,self.b) if dry else self.api
        self.q=MarketQuick(a,self.b,Limits(),self.j,'DEMO 123456',readonly=dry)
        self.g=Room(self.q,{r:str(j)*43 for j,r in enumerate(IDENTITIES)})

    def cmd(self,*args):
        who,name,p=desk.request(list(args))
        return self.g.call(name,p,None if who=='cio' else who)

    def meet(self,action,asset,sym,bias='WAIT'):
        data=self.cmd(action,asset)
        self.assertEqual(data['symbol'],sym)
        mid=data['meeting']
        for r in ROLES:
            snapshot=self.cmd('brief',r,mid)
            self.assertEqual(snapshot['symbol'],sym)
            self.assertEqual(snapshot['m15'],data['m15'])
            self.cmd('vote',r,mid,bias,'fact '+r,'risk '+r,'gap')
        return self.cmd('tally',mid)

    def test_change_without_repair(self):
        for asset,symbol in [('BTC','BITCOIN'),('EUR/USD','EURUSD.m'),('黃金','XAUUSD'),('US30.cash','US30.cash')]:
            self.assertIsNone(self.meet('research',asset,symbol,'BUY')['preview_side'])
        self.assertFalse(self.api.sent)

    def test_plan_question_is_not_buy(self):
        x=self.meet('plan','黃金','XAUUSD')
        self.assertIsNone(x['preview_side'])
        self.assertRaises(TradeError,self.cmd,'prepare',x['meeting'],'BUY','DEMO')
        self.assertFalse(self.q.pending)

    def test_direct_dissent_and_pending(self):
        self.connect(False)
        x=self.meet('sell','EURUSD','EURUSD.m')
        self.assertEqual(len(x['objections']),4)
        self.assertEqual(x['status'],'USER_DIRECTED')
        self.assertEqual(x['preview_side'],'SELL')
        self.assertRaises(TradeError,self.cmd,'prepare',x['meeting'],'BUY','DEMO')
        self.cmd('prepare',x['meeting'],'SELL','DEMO')
        self.assertLessEqual(self.q.limits.max_drift_price,.0005)
        self.assertRaises(TradeError,self.cmd,'plan','黃金')
        self.assertEqual(self.q.pending[0].ticket['symbol'],'EURUSD.m')
        self.q.cancel()
        self.cmd('plan','XAUUSD')
        self.assertRaises(TradeError,self.cmd,'prepare',x['meeting'],'SELL','DEMO')
        self.assertFalse(self.api.sent)

    def test_two_replays(self):
        self.age=148517
        for query,name in [('EURUSD','EURUSD.m'),('黃金','XAUUSD')]:
            self.assertRaises(TradeError,self.cmd,'plan',query)
            x=self.meet('replay-buy',query,name)
            self.assertEqual(x['status'],'HISTORICAL_REPLAY_ONLY')
            self.cmd('prepare',x['meeting'],'BUY','DEMO')
            self.assertEqual(self.q.example[0],name)
            self.assertFalse(self.q.pending)
            self.assertRaises(TradeError,self.q.approve_here,None)
            self.assertRaises(TradeError,self.q.build,'BUY',{})
        self.assertFalse(self.api.sent or self.api.checks)
        self.connect(False)
        self.assertRaises(TradeError,self.cmd,'replay-buy','EURUSD')

    def test_ambiguity_and_exact(self):
        i=copy.copy(self.symbols['EURUSD.m'])
        i.name='EURUSD'
        self.symbols[i.name]=i
        self.assertEqual(self.cmd('find','EUR','DEMO')['count'],2)
        self.assertEqual(self.cmd('plan','EURUSD')['status'],'AMBIGUOUS')
        self.assertEqual(self.cmd('plan','NO_SUCH_SYMBOL')['status'],'NOT_FOUND')
        self.assertEqual(self.q.symbol,'')
        self.assertEqual(self.cmd('plan','=EURUSD')['symbol'],'EURUSD')
        self.assertRaises(TradeError,self.cmd,'plan','BTC')

    def test_zero_defaults(self):
        self.assertRaises(TradeError,self.cmd,'research',' ')
        self.assertRaises(TradeError,self.cmd,'buy','EURUSD','LIVE')
        self.assertFalse(self.q.symbol)
        self.api.account.login+=1
        self.assertRaises(TradeError,self.cmd,'plan','XAUUSD')
        self.assertFalse(self.api.sent)

    def test_over_cap(self):
        self.spread=70
        self.assertRaises(TradeError,self.cmd,'buy','EURUSD')
        self.assertFalse(self.q.symbol)
        self.assertEqual(self.cmd('research','EURUSD')['sides'],[])

    def test_contract_change(self):
        x=self.meet('buy','黃金','XAUUSD')
        self.symbols['XAUUSD'].trade_contract_size=1
        self.assertRaises(TradeError,self.cmd,'prepare',x['meeting'],'BUY','DEMO')
        self.assertFalse(self.q.pending or self.api.sent)
