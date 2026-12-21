"""All orders use FakeMT5. Never import or initialize an external terminal."""
import copy
from pathlib import Path
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
import test_quick
from trade_core import TradeError
from quick_trade import Quick, discover
from demo_orders import DemoAPI,probe
from demo_feed import matches_profile, sample_offset,SERVER
from link_gateway import bind


class DemoOrders(unittest.TestCase):
    btc=test_quick.QuickTests.btc
    setup_session=test_quick.QuickTests.setup_session

    def setUp(self):
        test_quick.QuickTests.setUp(self)
        test_quick.QuickTests.init(self)
        a=self.api
        a.account.server=SERVER
        i=a.info
        i.currency_base='USD'
        i.path=r'Crypto CFD\BITCOIN'
        i.description='1 LOT = 1 BITCOIN'
        i.trade_tick_size=.01
        i.trade_calc_mode=4
        self.proxy=DemoAPI(a)
        self.b=bind(self.proxy,'DEMO')
        self.offset=7200
        def tick(_):
            ms=int((time.time()+self.offset)*1000)
            return NS(time=ms//1000,time_msc=ms,bid=47099.,ask=47100.)
        a.symbol_info_tick=tick
        def bars(s,tf,pos,n):
            step=a.periods[tf]
            end=(int(time.time())+self.offset)//step*step
            return [dict(time=end-(n-j)*step,open=47100.,high=47120.,low=47080.,close=47100.) for j in range(n)]
        a.copy_rates_from_pos=bars
        self.d=NS(api=self.proxy,get_limits=lambda:self.s.limits,journal=self.j,
                  conn_path=str(Path(self.b.path)/'terminal64.exe'))

    def quick(self):
        return Quick(self.proxy,self.b,self.s.limits,self.j,'BTC',self.api.info,'DEMO 123456')

    def test_exact_demo_only(self):
        for s in ['BTC','BITCOIN','BTCUSD']:
            self.assertIn('BITCOIN',discover(self.proxy,self.b,s))
        for k,v in [('path','Crypto CFD'),('name','BITCOIN.m'),('custom',True),('description','BTC ETF'),
                    ('currency_profit','USDT'),('trade_calc_mode',0),('expiration_time',123),('trade_contract_size',10)]:
            i=copy.copy(self.api.info)
            setattr(i,k,v)
            self.assertFalse(matches_profile(self.b,i))
        self.assertFalse(matches_profile(NS(mode='LIVE'),self.api.info))
        self.api.account.server='Other'
        self.assertRaises(TradeError,discover,self.api,bind(self.api,'DEMO'),'BTC')

    def test_live_switch(self):
        self.api.account.trade_mode=2
        self.assertRaises(TradeError,self.proxy.account_info)
        self.assertRaises(TradeError,self.proxy.order_send,dict(action=1,sl=1,tp=3))
        self.assertFalse(self.api.sent)

    def test_account_change(self):
        self.api.account.login+=1
        self.assertRaises(TradeError,self.proxy.order_send,dict(action=1,sl=1,tp=3))
        self.assertFalse(self.api.sent)

    def test_moving_ticks_and_recheck(self):
        q=self.quick()
        self.assertEqual(q.api.offset,7200)
        v=q.build('BUY',dict(method='swing',rr=2,risk_share=.5))
        self.assertFalse(self.api.sent)
        self.api.result.volume=v.ticket['volume']
        self.api.result.price=v.price
        self.assertEqual(q.approve_here(v)['state'],'DONE')
        self.assertRaises(TradeError,q.approve_here,v)
        self.assertEqual(len(self.api.sent),1)

    def test_probe_no_send(self):
        result=probe(self.d,self.b,self.api.info,'BTC')
        self.assertEqual(result.count('order_check 0'),2)
        self.assertFalse(self.api.sent or self.j.rows())

    def test_demo_wire_identical_and_no_comment(self):
        req=dict(action=1,symbol='BITCOIN',volume=.01,type=0,sl=1.,tp=3.,comment='IL5-abc')
        with patch.object(self.api,'order_check',return_value=NS(retcode=0)) as c, patch.object(self.api,'order_send') as send:
            self.proxy.order_check(req)
            self.proxy.order_send(req)
            self.assertEqual(c.call_args,send.call_args)
            self.assertEqual(c.call_args.args[0],{k:v for k,v in req.items() if k!='comment'})
            self.assertIn('comment',req)

    def test_api_failure_sanitized_never_retried(self):
        with patch.object(self.api,'order_check',return_value=None) as c, patch.object(self.api,'last_error',create=True,return_value=(-2,"Invalid 'symbol' private")):
            with self.assertRaises(TradeError) as err:
                probe(self.d,self.b,self.api.info,'BTC')
            self.assertIn('MT5 API -2 symbol',str(err.exception))
            self.assertNotIn('private',str(err.exception))
            self.assertEqual(c.call_count,1)
            self.assertFalse(self.api.sent or self.j.rows())

    def test_read_only_drift_is_bounded(self):
        with patch('demo_orders.preview',side_effect=TradeError('Price moved beyond approved reference; new ticket needed')) as call:
            self.assertRaises(TradeError,probe,self.d,self.b,self.api.info,'BTC')
            self.assertEqual(call.call_count,3)
            self.assertFalse(self.api.sent or self.j.rows())

    def test_reject_drift_after_preview(self):
        q=self.quick()
        v=q.build('SELL',dict(method='swing',rr=2,risk_share=.5))
        self.offset=0
        self.assertRaises(TradeError,q.approve_here,v)
        self.assertFalse(self.api.sent)

    def test_bad_m15(self):
        self.api.copy_rates_from_pos=lambda *a:[dict(time=0,high=1,low=1,close=1)]*21
        self.assertRaises(TradeError,self.quick)
        self.assertFalse(self.api.sent)

    def test_missing_trading_permission(self):
        self.api.terminal.tradeapi_disabled=True
        self.assertRaises(TradeError,probe,self.d,self.b,self.api.info,'BTC')
        self.assertFalse(self.api.checks or self.api.sent)

    def calibration_series(self,series,wall_jump=0):
        clock=[0]
        def read():
            stamp=next(ms for at,ms in reversed(series) if at<=clock[0])
            ms=17200000+stamp
            return NS(time_msc=ms,time=ms//1000)
        def wait(sec): clock[0]+=round(sec*1000)
        return sample_offset(read,lambda:10000+clock[0]/1000+(wall_jump if clock[0]>=900 else 0),
                             lambda:clock[0]/1000,wait)

    def test_audchf_cached_first_tick(self):
        # Irregular arrivals. The initial cached quote predates the observation window.
        self.assertEqual(self.calibration_series([(0,-2110),(1050,940),(2550,2460),(3300,3150)]),
                         (7200,17203150))

    def test_quiet_start_needs_three_fresh_ticks(self):
        self.assertEqual(self.calibration_series([(0,-4300),(3000,2920),(3600,3500),(4800,4700)]),
                         (7200,17204700))
        for series in ([(0,-4400)],[(0,-3000),(2100,2000),(3600,3500)],[(0,0),(300,180),(600,330)]):
            self.assertRaisesRegex(TradeError,'Q06',self.calibration_series,series)

    def test_clock_jump_and_backwards_are_not_rebased(self):
        self.assertRaisesRegex(TradeError,'Q05',self.calibration_series,[(0,0),(300,-1)])
        self.assertRaisesRegex(TradeError,'Q05',self.calibration_series,[(0,0),(300,300),(1500,1500)],3)
        self.assertRaisesRegex(TradeError,'Q05',self.calibration_series,[(0,0),(300,1500)])

    def test_calibration(self):
        def simulate(offset,frozen=False):
            t=[0.]
            def read():
                ms=int((10000+offset+(0 if frozen else t[0]))*1000)
                return NS(time_msc=ms,time=ms//1000)
            def wait(sec): t[0]+=sec
            return sample_offset(read,lambda:10000+t[0],lambda:t[0],wait)[0]
        self.assertEqual(simulate(0),0)
        self.assertEqual(simulate(7200),7200)
        for delta in (-61089,-3600,3600,7206,7184):
            self.assertRaises(TradeError,simulate,delta)
        self.assertRaises(TradeError,simulate,7200,True)
