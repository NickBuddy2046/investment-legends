"""Release gates for the separate classroom entry, stale previews and receipts."""
import json
import time
import unittest
from pathlib import Path
import test_quick as fixtures
from classroom import PracticeAPI
from guidance import explain, issue, report
from quick_trade import Quick, eligible
from trade_core import TradeError, classify_done, send_approved

ROOT=Path(__file__).resolve().parents[1]


class Gates(unittest.TestCase):
    setUp=fixtures.QuickTests.setUp
    setup_session=fixtures.QuickTests.setup_session
    btc=fixtures.QuickTests.btc
    init=fixtures.QuickTests.init
    args=fixtures.QuickTests.args
    stage=fixtures.QuickTests.stage

    def practice(self):
        self.init()
        self.proxy=PracticeAPI(self.api)
        self.q=Quick(self.proxy,self.b,self.s.limits,self.j,'BTC',self.api.info,'DEMO 123456')
        return self.q.build('BUY',dict(method='swing',rr=2,risk_share=.5))

    def test_classroom_is_preview_only(self):
        v=self.practice()
        self.assertTrue(self.api.checks)
        self.assertRaises(TradeError,self.q.approve_here,v)
        self.assertRaises(TradeError,send_approved,self.proxy,v,v.ticket,self.q.limits,self.j,'DEMO 123456')
        self.assertFalse(self.api.sent or self.j.rows())

    def test_practice_has_no_trade_api(self):
        self.init()
        api=PracticeAPI(self.api)
        for method in ('order_send','login','initialize','shutdown','positions_close','order_modify'):
            self.assertFalse(hasattr(api,method))

    def test_practice_refuses_real(self):
        self.init('LIVE')
        self.assertRaises(TradeError,PracticeAPI(self.api).account_info)
        self.assertRaises(TradeError,Quick,self.api,self.b,self.s.limits,self.j,'BTC',self.api.info,'LIVE 123456',classroom=True)

    def test_classroom_account_switch(self):
        self.practice()
        self.api.account.trade_mode=2
        self.assertRaises(TradeError,self.q.refresh)
        self.assertFalse(self.api.sent)

    def test_demo_no_permission_escalation(self):
        self.practice()
        self.api.terminal.tradeapi_disabled=True
        self.api.account.trade_allowed=False
        self.q.refresh()
        self.assertTrue(self.api.terminal.tradeapi_disabled)
        self.assertFalse(self.api.sent or self.api.account.trade_allowed)

    def test_stamp_and_redaction(self):
        data=report('bad 123456',classroom=True,active=False,plugin=False,
                    scanned='SECRET',previewed=False,cancelled=False)
        self.assertNotIn('123456',data)
        self.assertNotIn('SECRET',data)
        self.assertEqual(json.loads(data)['issue'],'X00')
        for err,code in [('Stale or future tick (61089s)','Q01'),('M15 history stale','Q02'),
                         ('點差超限','Q03'),('價格偏離','Q04'),('minimum lot','R01'),
                         ('unresolved previous','R04'),('帳戶模式不符','A02')]:
            self.assertEqual(issue(err+' 123456'),code)
            self.assertNotIn('123456',explain(code))

    def test_last_scan_wins(self):
        self.init()
        first=self.args()
        latest=self.args()
        self.assertRaises(TradeError,self.q.propose,**first)
        self.assertFalse(self.q.propose(**latest)['submitted'])

    def test_no_drift_in_same_bar(self):
        self.init()
        args=self.args()
        self.api.tick.ask+=5
        self.api.tick.bid+=5
        self.assertRaisesRegex(TradeError,'偏離',self.q.propose,**args)
        self.assertFalse(self.api.sent or self.q.pending)

    def test_refresh_cannot_step_drift(self):
        self.init()
        self.stage()
        self.api.tick.ask+=1.5
        self.api.tick.bid+=1.5
        self.q.refresh()
        self.api.tick.ask+=1.5
        self.api.tick.bid+=1.5
        self.assertRaisesRegex(TradeError,'偏離',self.q.refresh)
        self.assertFalse(self.q.pending or self.api.sent)

    def test_guard_history_revision(self):
        self.init()
        view=self.stage()
        old=self.api.copy_rates_from_pos
        def changed(*args):
            bars=old(*args)
            bars[-1]['close']+=1
            return bars
        self.api.copy_rates_from_pos=changed
        self.assertRaises(TradeError,self.q.approve_here,view)
        self.assertFalse(self.api.sent)

    def test_risk_fraction_rechecked(self):
        self.init()
        view=self.stage()
        self.api.account.equity=view.risk_estimate*1.4*100/self.q.limits.risk_pct
        self.assertRaisesRegex(TradeError,'risk share',self.q.approve_here,view)
        self.assertFalse(self.api.sent)

    def test_known_suffix_not_bypass(self):
        self.init()
        self.api.info.name='BTCUSD.m'
        self.api.info.currency_profit='EUR'
        self.assertFalse(eligible(self.api.info,'BTCUSD.M'))
        self.api.info.currency_profit='USD'
        self.api.info.currency_base=''
        self.assertFalse(eligible(self.api.info,'BTCUSD'))

    def test_done_is_not_always_full(self):
        good=dict(deal=3,price=10.,volume=.1)
        self.assertEqual(classify_done(good,.1),'DONE')
        for update in [dict(price=None),dict(price=0),dict(deal=0,order=3),dict(volume=.11),
                       dict(volume=True),dict(volume=None),dict(volume=float('nan')),dict(volume=0)]:
            self.assertEqual(classify_done(dict(good,**update),.1),'UNKNOWN')
        self.assertEqual(classify_done(dict(good,volume=.04),.1),'PARTIAL')

    def test_done_mismatch_locks_future_orders(self):
        self.init()
        view=self.stage()
        self.api.result.volume=view.ticket['volume']/2
        self.assertEqual(self.q.approve_here(view)['state'],'PARTIAL')
        self.assertRaises(TradeError,self.j.check_clear)
        self.assertEqual(len(self.api.sent),1)

    def test_readonly_pack(self):
        page=(ROOT/'classroom'/'START.html').read_text(encoding='utf8')
        self.assertIn("connect-src 'none'",page)
        for term in ('fetch(','XMLHttpRequest','localStorage','<iframe','<form ','<script src=','order_send('):
            self.assertNotIn(term,page)
        launcher=(ROOT/'Classroom-Windows.cmd').read_text()
        self.assertNotIn('TradeDesk.py',launcher)
        self.assertIn('classroom.py',launcher)

