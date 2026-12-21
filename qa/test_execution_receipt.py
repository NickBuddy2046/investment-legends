"""Synthetic broker responses only. Neither the account nor a broker is needed."""
import unittest
from unittest.mock import patch
from execution_receipt import ExecutionReceipt,public_result
from trade_core import TradeError
import test_room


class Receipts(unittest.TestCase):
    def setUp(self):
        self.r=ExecutionReceipt('x'*24)
        self.t=dict(volume=.01,sl=3643.72,tp=3707.17)
        self.b=dict(retcode=10009,price=3664.69,volume=.01,deal=123456,comment='private',order=789,login='test')
        self.res=dict(state='DONE',broker_result=self.b,proposal_id='private')

    def test_filtered_and_bound(self):
        self.r.finish(self.res,self.t)
        correct=self.r.read('x'*24)
        self.assertEqual(set(correct),{'status','message','fill_price','filled_volume','requested_sl','requested_tp'})
        self.assertEqual(correct['status'],'DONE')
        self.assertNotIn('123456',str(correct))
        self.assertNotIn('private',str(correct))
        self.assertEqual(self.r.read('z'*24)['status'],'VERIFY_MT5')
        self.r.finish(cancelled=True)
        self.assertEqual(self.r.read('x'*24),correct)
        self.r.expires=0
        self.assertEqual(self.r.read('x'*24)['status'],'VERIFY_MT5')

    def test_slow_result_is_never_a_negative_ack(self):
        with patch('execution_receipt.WAIT_SECONDS',.005):
            interim=self.r.read('x'*24,wait=True)
        self.assertEqual(interim['status'],'VERIFY_MT5')
        self.assertNotIn('未送',str(interim))
        self.r.finish(self.res,self.t)
        self.assertEqual(self.r.read('x'*24)['status'],'DONE')

    def test_partial_is_not_done(self):
        for code in (10009,10010):
            self.b.update(volume=.004,retcode=code)
            self.res.update(state='PARTIAL')
            value=public_result(self.res,self.t)
            self.assertEqual(value['status'],'PARTIAL')
            self.assertEqual(value['filled_volume'],.004)
            self.assertIn('切勿重送',value['message'])

    def test_unconfirmed_or_invalid(self):
        for override in [dict(deal=0),dict(volume=0),dict(price=float('nan')),dict(retcode=10008),
                         dict(price=-1),dict(volume=.009),dict(retcode=10010),dict(volume=.02)]:
            value=public_result(dict(state='DONE',broker_result={**self.b,**override}),self.t)
            self.assertEqual(value['status'],'VERIFY_MT5')
            self.assertNotIn('fill_price',value)

    def test_access(self):
        f=test_room.DeskTest()
        self.addCleanup(f.doCleanups)
        f.setUp()
        g=f.g
        args=dict(meeting='x'*24)
        self.assertRaises(TradeError,g.call,'room_receipt',args)
        g.share_receipts=True
        g.receipt=self.r
        self.r.finish(self.res,self.t)
        for role in ('simons','dalio','livermore','buffett'):
            self.assertRaises(TradeError,g.call,'room_receipt',args,role)
        for role in (None,'trader'):
            self.assertEqual(g.call('room_receipt',args,role)['status'],'DONE')
            self.assertRaises(TradeError,g.call,'room_receipt',dict(args,side='BUY'),role)
        self.assertFalse(g.quick.pending)
        self.assertFalse(g.quick.api.sent)

    def test_client_uses_read_only_command(self):
        import desk
        mid='e'*24
        self.assertEqual(desk.request(['receipt',mid]),('cio','room_receipt',dict(meeting=mid)))
        self.assertRaises(ValueError,desk.request,['receipt',mid,'BUY','DEMO'])

    def test_cancellation_is_terminal(self):
        self.r.finish(cancelled=True)
        self.r.finish(self.res,self.t)
        self.assertEqual(self.r.read('x'*24)['status'],'CANCELLED')
