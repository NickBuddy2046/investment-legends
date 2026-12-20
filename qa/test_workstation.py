"""No MT5 process. Simulate both account types, switches, and broker failures."""
from pathlib import Path
from types import SimpleNamespace as NS
import unittest
import test_quick
from workstation import WorkAPI
from demo_orders import probe, ProbeAPI
from quick_trade import Quick
from quick_mcp import Gateway
from trade_core import TradeError
from market_brief import market_brief


class WorkspaceTests(unittest.TestCase):
    btc=test_quick.QuickTests.btc
    setup_session=test_quick.QuickTests.setup_session

    def setUp(self):
        test_quick.QuickTests.setUp(self)

    def start(self,mode='DEMO'):
        test_quick.QuickTests.init(self,mode)
        self.api.account.server='PrivateBroker'
        self.w=WorkAPI(self.api)
        self.w.guard()
        self.b=self.w.binding
        self.assertEqual(self.b.mode,mode)
        self.d=NS(api=self.w,workstation=True,get_limits=lambda:self.s.limits,journal=self.j,
                  conn_path=str(Path(self.b.path)/'terminal64.exe'))

    def test_demo_no_submission(self):
        self.start()
        self.assertEqual(probe(self.d,self.b,self.api.info,'BTC').count('order_check 0'),2)
        self.assertIsNone(self.w.enabled_symbol)
        self.assertFalse(self.api.sent)

    def test_live_locked_and_safe_probe(self):
        self.start('LIVE')
        self.assertFalse(hasattr(ProbeAPI(self.w,self.b),'order_send'))
        self.assertEqual(probe(self.d,self.b,self.api.info,'BTC').count('order_check 0'),2)
        for value,allow in [('DEMO 123456',True),('LIVE 123456',False),('LIVE 111111',True)]:
            self.assertRaises(TradeError,self.w.enable,self.b,'BITCOIN',value,allow)
            self.assertRaises(TradeError,self.w.order_send,dict(symbol='BITCOIN',action=1,sl=1,tp=2))
        self.assertFalse(self.api.sent or self.j.rows())

    def test_contest_fails_closed(self):
        self.start()
        self.api.account.trade_mode=1
        self.assertRaises(TradeError,WorkAPI(self.api).guard)

    def test_demo_switch_or_revert_does_not_rearm(self):
        self.start()
        self.w.enable(self.b,'BITCOIN','DEMO 123456',False)
        self.api.account.trade_mode=2
        self.assertRaises(TradeError,self.w.guard)
        self.api.account.trade_mode=0
        self.assertRaises(TradeError,self.w.guard)
        self.assertIsNone(self.w.enabled_symbol)

    def test_restricted_market_summary(self):
        self.start()
        text=market_brief(self.w,self.b,'BTC',self.api.info,self.s.limits)
        for k in ('123456','PrivateBroker','scan_id','10000.0','token','LIVE','DEMO'):
            self.assertNotIn(k,text)
        self.assertIn('BITCOIN',text)
        self.assertIn('M15',text)
        self.assertFalse(self.api.sent or self.api.checks)
        self.api.tick.time_msc-=60000
        self.assertRaises(TradeError,market_brief,self.w,self.b,'BTC',self.api.info,self.s.limits)

    def stage(self):
        self.start('LIVE')
        ack='LIVE 123456'
        self.w.enable(self.b,'BITCOIN',ack,True)
        q=Quick(self.w,self.b,self.s.limits,self.j,'BTC',self.api.info,ack)
        g=Gateway(q,'x'*43)
        scan=g.call('legends_scan',dict(asset='BTC'))
        args=dict(mode='LIVE',scan_id=scan['scan_id'],symbol='BITCOIN',side='SELL',method='swing',rr=2,risk_share=.5)
        self.assertRaises(TradeError,g.call,'legends_preview',dict(args,mode='DEMO'))
        self.assertRaises(TradeError,g.call,'order_send',args)
        self.assertFalse(g.call('legends_preview',args)['submitted'])
        v=q.pending[0]
        self.assertFalse(self.api.sent)
        self.api.result.volume=v.ticket['volume']
        self.api.result.price=v.price
        return q,v

    def test_live_fake_broker_only_after_confirmation(self):
        q,v=self.stage()
        self.assertEqual(q.approve_here(v)['state'],'DONE')
        self.assertRaises(TradeError,q.approve_here,v)
        self.assertEqual(len(self.api.sent),1)
        self.assertEqual(self.api.sent[0],self.api.checks[-1])
        self.assertTrue(self.api.sent[0]['sl']>v.price>self.api.sent[0]['tp'])

    def test_live_account_change_after_display(self):
        q,v=self.stage()
        self.api.account.login+=1
        self.assertRaises(TradeError,q.approve_here,v)
        self.assertFalse(self.api.sent)

    def test_live_unknown_not_retried(self):
        q,v=self.stage()
        self.api.result=None
        self.assertEqual(q.approve_here(v)['state'],'UNKNOWN')
        self.assertRaises(TradeError,q.approve_here,v)
        self.assertEqual(len(self.api.sent),1)
