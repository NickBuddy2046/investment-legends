"""No trading terminal. Reproduce the stale BTC quote and 3R conversation."""
import re, time, unittest, uuid
from types import SimpleNamespace as NS
from test_link import Links
from link_gateway import Session, LOCAL, bind
from trade_core import Limits, utc_now
from council_plan import btc_symbols


class CouncilTests(unittest.TestCase):
    unlock=Links.unlock
    call=Links.call
    setUp=Links.setUp
    setup_session=Links.setup_session

    def btc(self,mode='DEMO',enabled=True):
        a=self.api
        a.info.volume_min=.01
        a.info.trade_tick_size=.5
        a.symbol_info=lambda s:a.info
        a.symbols_get=lambda:[NS(name=s) for s in ('BITCOIN','BTCUSD.m','BITCOIN_i','BCHUSD','BITCOIN CASH','GBTC','BTCO')]
        a.tick.bid=47099.
        a.tick.ask=47100.
        a.order_calc_profit=lambda k,s,v,entry,sl:v*(sl-entry)*(1 if k==0 else -1)
        a.order_calc_margin=lambda k,s,v,entry:1000*v
        a.account.trade_mode=0 if mode=='DEMO' else 2
        end=int(time.time())
        a.copy_rates_from_pos=lambda s,tf,pos,count:[
            dict(time=end//a.periods[tf]*a.periods[tf]-(count-i)*a.periods[tf],open=47100.,high=47120.,low=47080.,close=47100.) for i in range(count)]
        self.s=Session(a,bind(a,mode),Limits(symbol='BITCOIN',max_volume=1.,max_spread_price=2.,max_drift_price=2.),
                       self.j,LOCAL,mode+' 123456',council=enabled)
        self.s.enabled=True
        self.d=dict(mode=mode,side='BUY',symbol='BITCOIN',session=self.s.id,proposal_id=str(uuid.uuid4()),
                    rule=dict(sl=47000,rr=3,volume=.1))

    def plan(self):
        status,r=self.call('/api/plan',self.d)
        self.assertEqual(status,200,r)
        self.path=r['confirm_url'][len(self.origin):]
        self.assertFalse(self.api.sent)
        return r['estimate']

    def test_3r_fixed_size(self):
        self.btc(enabled=False)
        self.assertEqual(self.plan(),dict(symbol='BITCOIN',side='BUY',sl=47000,tp=47400,volume=.1,reference_price=47100))
        self.assertEqual(self.api.checks[0]['tp'],47400)

    def test_wrong_symbol_not_substituted(self):
        self.btc()
        self.d['symbol']='BTCUSD.m'
        self.assertEqual(self.call('/api/plan',self.d)[0],400)
        self.assertFalse(self.api.sent)

    def test_61089_seconds(self):
        self.btc()
        self.api.tick.time_msc-=61089000
        status,r=self.call('/api/inspect')
        self.assertEqual(status,200)
        self.assertFalse(r['fresh'])
        self.assertNotIn('ask',r)
        self.assertGreater(r['age_seconds'],61080)
        self.assertEqual(btc_symbols(self.api),['BITCOIN','BITCOIN_i','BTCUSD.m'])
        self.assertEqual(self.call('/api/plan',self.d)[0],400)
        self.assertFalse(self.s.items or self.api.sent or self.api.checks)

    def test_auto_size(self):
        self.btc()
        self.d['rule']=dict(method='atr',atr=2,rr=3,risk_share=.5)
        v=self.plan()
        self.assertEqual((v['sl'],v['tp'],v['volume']),(47020,47340,.29))

    def test_margin_cap(self):
        self.btc()
        self.api.account.margin_free=500
        self.d['rule']=dict(method='swing',rr=3)
        self.assertEqual(self.plan()['volume'],.12)

    def test_auto_sell_live_fake(self):
        self.btc('LIVE')
        self.d.update(side='SELL',rule=dict(method='swing',rr=2))
        v=self.plan()
        self.assertEqual((v['sl'],v['tp']),(47120.5,47056))
        self.assertEqual(self.call(self.path,{'password':self.s.password})[0],200)
        self.assertFalse(self.api.sent)

    def test_auto_not_enabled(self):
        self.btc(enabled=False)
        self.d['rule']=dict(method='swing',rr=3)
        self.assertEqual(self.call('/api/plan',self.d)[0],400)

    def test_minimum_too_large(self):
        self.btc()
        self.api.account.equity=100.
        self.d['rule']=dict(sl=47000,rr=3)
        self.assertEqual(self.call('/api/plan',self.d)[0],400)
        self.assertFalse(self.api.sent)

    def test_bad_values(self):
        self.btc()
        for rule in (dict(sl=47000,rr=3,risk_share=2),dict(sl=47000,rr=3,volume=2),
                     dict(sl=47000,rr=3,method='atr'),dict(method='swing',rr=0),
                     dict(sl=47000,tp=47300,rr=3),dict(sl=47000,rr=True),
                     dict(sl=47000,rr=3,approved=True),dict(sl=47000.3,rr=3)):
            self.d['rule']=rule
            self.assertEqual(self.call('/api/plan',self.d)[0],400)
        self.assertFalse(self.api.sent)

    def test_stale_bars(self):
        self.btc()
        self.api.copy_rates_from_pos=lambda *a:None
        self.d['rule']=dict(method='swing',rr=2)
        self.assertEqual(self.call('/api/plan',self.d)[0],400)

    def test_changed_before_confirmation(self):
        self.btc()
        self.plan()
        self.api.tick.ask+=10
        self.api.tick.bid+=10
        _,page=self.call(self.path,{'password':self.s.password})
        self.assertIn('47440',page)
        nonce=re.search('name="nonce" value="([^"]+)"',page)[1]
        self.api.tick.ask+=10
        self.api.tick.bid+=10
        _,page=self.call(self.path,dict(action='refresh',nonce=nonce))
        self.assertIn('47480',page)
        self.assertEqual(self.call(self.path,dict(action='approve-DEMO',nonce=nonce))[0],400)
        self.assertFalse(self.api.sent)
        once=dict(action='approve-DEMO',nonce=re.search('name="nonce" value="([^"]+)"',page)[1])
        self.assertEqual(self.call(self.path,once)[0],200)
        self.assertEqual(self.call(self.path,once)[0],400)
        self.assertEqual(len(self.api.sent),1)
        self.assertEqual(self.api.sent[0]['tp'],47480)

    def test_changed_after_preview(self):
        self.btc()
        self.plan()
        self.unlock()
        self.api.tick.ask+=50
        self.api.tick.bid+=50
        code,page=self.call(self.path,self.confirm)
        self.assertEqual(code,200)
        self.assertIn('已重新計算',page)
        self.assertEqual(self.call(self.path,self.confirm)[0],400)
        self.assertFalse(self.api.sent)

del Links

