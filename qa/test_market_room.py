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
            now=getattr(self,'replay_stamp',int(time.time())-self.age)
            return NS(time=now,time_msc=now*1000,bid=i.price,ask=round(i.price+self.spread*i.point,7))
        a.symbol_info_tick=tick
        def bars(s,tf,pos,n):
            self.assertEqual((pos,n),(1,21))
            a.rates_calls.append((s,tf,pos,n))
            step=a.periods[tf]
            i=self.symbols[s]
            ts=tick(s).time//step*step
            return [dict(time=ts-(n-j)*step,open=i.price,high=i.price+80*i.point,low=i.price-80*i.point,close=i.price) for j in range(n)]
        a.copy_rates_from_pos=bars
        self.connect()

    def connect(self,dry=True):
        a=ProbeAPI(self.api,self.b) if dry else self.api
        self.q=MarketQuick(a,self.b,Limits(),self.j,'DEMO 123456',readonly=dry)
        self.g=Room(self.q,{r:str(j)*43 for j,r in enumerate(IDENTITIES)})

    def cmd(self,*args):
        who,name,p=desk.request(list(args))
        return self.g.call(name,p,None if who=='cio' else who)

    def test_shifted_cache_can_only_enter_calibration(self):
        from unittest.mock import patch
        self.age=-7192
        with patch('market_room.SERVER',self.b.account.server), patch('market_room.DemoFeed',side_effect=TradeError('Q06 need new ticks')) as feed:
            self.assertRaisesRegex(TradeError,'Q06',self.cmd,'research','EURUSD')
            feed.assert_called_once()
            self.age=-7180
            self.assertRaisesRegex(TradeError,'Stale',self.cmd,'research','EURUSD')
            feed.assert_called_once()
        self.assertFalse(self.q.scans or self.q.pending or self.api.sent)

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

    def test_local_intent(self):
        from room import parse_local
        for msg in ['幫我買黃金嗎','可以買黃金','唔好買黃金','若跌買黃金','買黃金 0.1手',
                    '賣出EURUSD?','買EUR//USD','BUY BTC or SELL ETH','LIVE BUY BTC']:
            self.assertRaises(TradeError,parse_local,msg,'DEMO')
        self.assertRaises(TradeError,parse_local,'BUY BTC','LIVE')
        self.assertEqual(parse_local('LIVE 沽出黃金','LIVE'),('SELL','黃金'))
        self.assertEqual(parse_local('SELL EUR/USD','DEMO'),('SELL','EUR/USD'))
        self.assertRaises(TradeError,self.g.open_local,'買黃金')
        self.connect(False)
        self.assertRaises(TradeError,self.g.call,'open_local',dict(text='買黃金'))
        self.assertIsNone(self.g.local_order)
        self.g.open_local('買黃金')
        self.assertEqual(self.g.local_order.symbol,'XAUUSD')
        self.assertRaises(TradeError,self.g.open_local,'賣出EURUSD')
        self.assertRaises(TradeError,self.cmd,'prepare',self.g.ballot.meeting,'BUY','DEMO')
        self.assertFalse(self.api.sent)

    def test_local_ambiguous(self):
        self.connect(False)
        i=copy.copy(self.symbols['XAUUSD'])
        i.name='XAUUSD.m'
        self.symbols[i.name]=i
        self.assertRaises(TradeError,self.g.open_local,'買黃金')
        self.assertIsNone(self.g.local_order)
        self.assertIn('XAUUSD.m',self.g.open_local('買 =XAUUSD.m'))

    def test_trend_position_pattern_and_conflict(self):
        from timeframes import read_frames
        from trade_core import utc_now
        original=self.api.copy_rates_from_pos
        def trending(s,tf,pos,count):
            rows=original(s,tf,pos,count)
            for j,r in enumerate(rows):
                price=2400+j*(-1 if tf==30 else 1)
                r.update(open=price,high=price+.5,low=price-.5,close=price+.1)
            return rows
        self.api.copy_rates_from_pos=trending
        data=read_frames(self.api,'XAUUSD',utc_now())
        self.assertEqual(data['context'],dict(long_D1_H4='UP',short_H1='UP',entry_M30_M15='CONFLICT',aligned=False))
        self.assertEqual(data['frames']['M30']['pattern'],'BREAK_DOWN')
        self.assertEqual(data['frames']['H1']['resistance20'],2419.5)
        self.assertGreater(data['frames']['H1']['close_position_pct'],100)
        self.assertEqual(data['frames']['D1']['pattern'],'BREAK_UP')
        self.assertFalse(self.api.sent)

    def test_stale_or_invalid_chart_rejected(self):
        from timeframes import describe
        from trade_core import utc_now
        rows=self.api.copy_rates_from_pos('XAUUSD',16385,1,21)
        for r in rows: r['time']-=3*3600
        self.assertRaises(TradeError,describe,rows,'H1',utc_now())
        rows=self.api.copy_rates_from_pos('XAUUSD',30,1,21)
        rows[-1]['open']=float('nan')
        self.assertRaises(TradeError,describe,rows,'M30',utc_now())

    def test_weekend_uses_verified_broker_calendar(self):
        from datetime import datetime,timezone
        from timeframes import recent
        monday=datetime(2026,12,21,3,51,tzinfo=timezone.utc)
        friday=datetime(2026,12,18,tzinfo=timezone.utc).timestamp()-7200
        self.assertTrue(recent(friday,monday,86400,7200))
        self.assertFalse(recent(friday,monday,86400,0))
        self.assertFalse(recent(friday-86400,monday,86400,7200))
        self.assertFalse(recent(friday,monday,900,7200))

    def test_five_frames_same_seats(self):
        self.api.chart_timeframe=5
        data=self.cmd('plan','黃金')
        mid=data['meeting']
        self.assertEqual([tf for _,tf,_,_ in self.api.rates_calls],[16408,16388,16385,30,15])
        self.assertEqual(list(data['frames']),['D1','H4','H1','M30','M15'])
        for r in ROLES:
            x=self.cmd('brief',r,mid)
            self.assertEqual(x['frames'],data['frames'])
            self.assertEqual(x['context'],data['context'])
            self.assertFalse(x['context']['aligned'])
        self.assertFalse(self.api.sent)

    def test_long_session_not_long_order(self):
        from unittest.mock import patch
        self.connect(False)
        with patch('time.monotonic',return_value=time.monotonic()+2*86400):
            self.q.check()
            self.assertIn('frames',self.cmd('plan','EURUSD'))
        self.g.ballot.until=0
        self.assertRaises(TradeError,self.cmd,'tally',self.g.ballot.meeting)
        self.assertFalse(self.api.sent)

    def test_broken_higher_frame_blocks_new_order(self):
        original=self.api.copy_rates_from_pos
        for tf in [30,16385,16388,16408]:
            self.connect(False)
            self.api.copy_rates_from_pos=lambda s,k,pos,n:None if k==tf else original(s,k,pos,n)
            self.assertRaises(TradeError,self.g.open_local,'幫我買黃金')
            self.assertFalse(self.g.local_order or self.q.pending or self.api.sent)

    def test_h4_change_after_votes(self):
        mid,i=self.moving()
        self.frozen[16388][0]['open']+=.1
        self.assertRaises(TradeError,self.cmd,'tally',mid)
        self.assertFalse(self.api.sent)

    def test_m30_change_after_preview(self):
        mid,i=self.moving()
        self.cmd('tally',mid)
        self.cmd('prepare',mid,'BUY','DEMO')
        self.frozen[30][0]['open']+=.1
        self.assertRaises(TradeError,self.q.approve_here,self.q.pending[0])
        self.assertFalse(self.api.sent)

    def test_replay_five_frames(self):
        self.age=148517
        x=self.cmd('replay-buy','黃金')
        self.assertEqual(x['bar_clock'],'MT5')
        self.assertEqual(len(x['frames']),5)
        self.assertFalse(self.api.sent)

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
        # A closed-session tick must not move when the test crosses a second.
        self.replay_stamp=int(time.time())-148517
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

    def moving(self,action='buy',vote='WAIT'):
        self.connect(False)
        s='XAUUSD'
        self.frozen={tf:self.api.copy_rates_from_pos(s,tf,1,21) for tf in self.api.periods}
        self.api.copy_rates_from_pos=lambda s=None,tf=15,*args:self.frozen[tf]
        mid=self.cmd(action,s)['meeting']
        for r in ROLES:
            self.cmd('brief',r,mid)
            self.cmd('vote',r,mid,vote,'fact '+r,'risk '+r,'gap')
        return mid,self.symbols[s]

    def test_new_demo_quote_only_at_preparation(self):
        mid,i=self.moving()
        original=copy.deepcopy(self.g.ballot.base)
        deadline=self.g.ballot.until
        i.price+=2
        result=self.cmd('tally',mid)
        self.assertEqual(len(result['objections']),4)
        i.price+=2
        self.cmd('prepare',mid,'BUY','DEMO')
        view=self.q.pending[0]
        self.assertEqual(self.g.ballot.base,original)
        self.assertEqual(self.g.ballot.until,deadline)
        self.assertEqual(view.price,2404.03)
        self.assertAlmostEqual(view.ticket['sl'],2399.19)
        self.assertAlmostEqual(view.ticket['tp'],2413.71)
        self.assertFalse(self.api.sent)
        self.assertRaises(TradeError,self.cmd,'prepare',mid,'BUY','DEMO')
        i.price-=.51
        self.assertRaises(TradeError,self.q.approve_here,view)
        self.assertFalse(self.api.sent)

    def test_fresh_sell_does_not_move_after_preview(self):
        mid,i=self.moving('sell')
        self.cmd('tally',mid)
        i.price-=3
        self.cmd('prepare',mid,'SELL','DEMO')
        self.assertEqual(self.q.pending[0].price,2397)
        i.price+=2
        self.assertRaises(TradeError,self.q.refresh)
        self.assertFalse(self.api.sent or self.q.pending)

    def test_consensus_still_uses_research_price(self):
        mid,i=self.moving('plan','BUY')
        i.price+=2
        self.assertRaises(TradeError,self.cmd,'tally',mid)
        self.assertFalse(self.api.sent or self.q.pending)

    def test_new_demo_quote_keeps_bar_guard(self):
        mid,i=self.moving()
        self.cmd('tally',mid)
        self.api.copy_rates_from_pos()[0]['high']+=1
        self.api.copy_rates_from_pos()[-1]['low']-=1
        self.assertRaises(TradeError,self.cmd,'prepare',mid,'BUY','DEMO')
        self.assertFalse(self.api.sent or self.q.pending)

    def test_new_demo_quote_rejects_stale(self):
        mid,i=self.moving()
        self.cmd('tally',mid)
        self.age=30
        self.assertRaises(TradeError,self.cmd,'prepare',mid,'BUY','DEMO')
        self.assertFalse(self.api.sent or self.q.pending)

    def test_broken_stop_is_not_a_stale_quote(self):
        from guidance import issue
        mid,i=self.moving()
        self.cmd('tally',mid)
        i.price-=3
        with self.assertRaises(TradeError) as ex:
            self.cmd('prepare',mid,'BUY','DEMO')
        self.assertEqual(issue(ex.exception),'R03')
        self.assertFalse(self.api.sent or self.q.pending)
