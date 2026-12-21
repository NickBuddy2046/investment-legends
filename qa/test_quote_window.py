"""Run the panel submission path with synthetic ticks, a local fixture and no terminal."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
import test_natural_orders
from quick_panel import QuickPanel
from trade_core import TradeError


class QuoteWindow(unittest.TestCase):
    connect=test_natural_orders.NaturalOrders.connect
    cmd=test_natural_orders.NaturalOrders.cmd
    votes=test_natural_orders.NaturalOrders.votes
    meeting=test_natural_orders.NaturalOrders.meeting

    def setUp(self):
        test_natural_orders.NaturalOrders.setUp(self)
        self.g.share_receipts=True

    def prepare(self,side='BUY'):
        self.side=side
        self.mid=self.meeting('幫我'+side+' GBPCHF 0.01手',side)
        self.cmd('prepare',self.mid,side,'DEMO')
        self.view=self.q.pending[0]
        self.order=self.g.local_order
        self.tick=self.api.symbol_info_tick
        self.api.result.price=self.view.price

    def move(self,points):
        def moved(sym):
            t=self.tick(sym)
            t.bid+=self.item.point*points
            t.ask+=self.item.point*points
            return t
        self.api.symbol_info_tick=moved

    def run_panel(self):
        p=QuickPanel.__new__(QuickPanel)
        p.gateway=self.g
        p.automatic=p.local_room=p.workspace=True
        p.readonly=p.lost=p.classroom=p.demo_orders=False
        p.bound=self.b
        p.room_answer='DEMO 123456'
        p.view=self.view
        p.desk=NS(api=Mock())
        for k in ('dissent','live_opt','pick','status','send','detail','clock'):
            setattr(p,k,Mock())
        p.live_opt.get.return_value=False
        p.pick.get.return_value=self.view.ticket['symbol']
        p.submit_locked(self.order)
        p.desk.api.lock.assert_called_once()
        self.assertIsNone(self.g.local_order)
        self.assertIsNone(self.q.pending)
        self.assertRaises(TradeError,self.cmd,'prepare',self.mid,self.side,'DEMO')
        return self.cmd('receipt',self.mid)

    def success(self):
        self.assertEqual(self.run_panel()['status'],'DONE')
        self.assertEqual(len(self.api.sent),1)
        for key in ('symbol','volume','sl','tp'):
            self.assertEqual(self.api.sent[0][key],self.view.ticket[key])

    def test_one_point_worse_buy(self):
        self.prepare()
        self.spread+=1
        self.success()

    def test_sell_worse_during_broker_check(self):
        self.prepare('SELL')
        check=self.api.order_check
        def change(req):
            self.move(-2)
            return check(req)
        self.api.order_check=change
        self.success()

    def test_exact_drift_limit(self):
        self.prepare()
        self.move(50)
        self.success()

    def test_drift_limit_exceeded(self):
        self.prepare()
        self.move(51)
        r=self.run_panel()
        self.assertEqual(r['status'],'CANCELLED')
        self.assertIn('Q04',r['message'])
        self.assertIn('未送單',r['message'])
        self.assertFalse(self.api.sent)

    def test_no_rolling_drift_after_check(self):
        self.prepare()
        self.move(40)
        check=self.api.order_check
        def change(req):
            self.move(60)
            return check(req)
        self.api.order_check=change
        self.assertIn('Q04',self.run_panel()['message'])
        self.assertFalse(self.api.sent)
        self.assertEqual(self.j.lookup(self.view.ticket['proposal_id'])[0],'BLOCKED')

    def test_stop_distance_changed(self):
        self.prepare()
        self.item.trade_stops_level=90
        self.move(-2)
        self.assertIn('R03',self.run_panel()['message'])
        self.assertFalse(self.api.sent)

    def test_margin_increase_still_blocked(self):
        self.prepare()
        self.api.order_calc_margin=lambda *args:self.view.margin+1
        self.assertIn('R01',self.run_panel()['message'])
        self.assertFalse(self.api.sent)

    def test_risk_increase_still_blocked(self):
        self.prepare()
        self.api.order_calc_profit=lambda *args:-3
        self.assertIn('R01',self.run_panel()['message'])
        self.assertFalse(self.api.sent)

    def test_no_broker_data_in_error(self):
        self.prepare()
        self.api.checked=NS(retcode=999,comment='secret data')
        r=self.run_panel()
        self.assertNotIn('secret',str(r))
        self.assertEqual(r['status'],'CANCELLED')
        self.assertFalse(self.api.sent)

    def test_transport_exception_not_cancelled(self):
        self.prepare()
        self.api.send_exception=OSError('timeout')
        self.assertEqual(self.run_panel()['status'],'VERIFY_MT5')
        self.assertEqual(len(self.api.sent),1)

    def test_missing_receipt_after_send(self):
        self.prepare()
        self.j.finish=Mock(side_effect=OSError('disk'))
        self.assertEqual(self.run_panel()['status'],'VERIFY_MT5')
        self.assertEqual(len(self.api.sent),1)

    def test_stale_price(self):
        self.prepare()
        self.age=30
        self.assertIn('Q01',self.run_panel()['message'])
        self.assertFalse(self.api.sent)

    def test_spread_exceeded(self):
        self.prepare()
        self.spread=51
        self.assertIn('Q03',self.run_panel()['message'])
        self.assertFalse(self.api.sent)

    def test_drift_on_last_guard(self):
        self.prepare()
        read=self.api.symbol_info_tick
        calls=[]
        def tick(symbol):
            calls.append(symbol)
            t=read(symbol)
            if len(calls)>=5:
                t.bid+=.00051
                t.ask+=.00051
            return t
        self.api.symbol_info_tick=tick
        self.assertIn('Q04',self.run_panel()['message'])
        self.assertEqual(len(calls),5)
        self.assertFalse(self.api.sent)

    def test_plain_preview_still_strict(self):
        self.g.chat=None
        mid=self.meeting('幫我買張GBPCHF')
        self.cmd('prepare',mid,'BUY','DEMO')
        v=self.q.pending[0]
        self.assertIsNone(v.exposure)
        self.spread+=1
        self.assertRaisesRegex(TradeError,'Quote/risk changed',self.q.approve_here,v)
        self.assertFalse(self.api.sent)

    def test_eurchf_member_prefix_to_receipt(self):
        self.check_eurchf_receipt('首席投資官')

    def test_eurchf_secretary_to_receipt(self):
        self.check_eurchf_receipt('聯席秘書')

    def test_audchf_secretary_to_receipt(self):
        self.check_eurchf_receipt('聯席秘書','AUD','幫我BUY')

    def check_eurchf_receipt(self,title,base='EUR',verb='幫我buy'):
        from decimal import Decimal
        from copy import copy
        item=copy(self.item)
        item.currency_base=base
        item.name=item.description=base+'CHF'
        self.symbols[item.name]=item
        self.f.add('@['+title+'](agent:lead) '+verb+' 0.01 '+item.name)
        self.side='BUY'
        self.mid=self.cmd('buy-sized',item.name)['meeting']
        self.votes(self.mid)
        self.assertEqual(self.cmd('tally',self.mid)['preview_side'],'BUY')
        self.assertEqual(self.cmd('prepare',self.mid,'BUY','DEMO')['status'],'AUTO_CHECK_LOCAL')
        self.view=self.q.pending[0]
        self.order=self.g.local_order
        self.assertEqual(self.order.requested_volume,Decimal('0.01'))
        self.assertEqual(self.view.ticket['volume'],.01)
        self.assertEqual(self.view.ticket['symbol'],item.name)
        self.assertEqual(self.view.ticket['side'],'BUY')
        self.spread+=1
        self.api.result.price=self.view.price+item.point
        self.assertLess(self.view.ticket['sl'],self.api.result.price)
        self.assertGreater(self.view.ticket['tp'],self.api.result.price)
        self.success()
        self.assertRaises(TradeError,self.cmd,'buy-sized',item.name)
        self.assertEqual(len(self.api.sent),1)
