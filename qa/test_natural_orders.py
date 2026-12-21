"""Synthetic member messages and an in-memory broker. No real account or network."""
import copy
from decimal import Decimal
import unittest
from unittest.mock import patch
import test_openbot_chat
from openbot_chat import instruction
from trade_core import TradeError


class NaturalOrders(unittest.TestCase):
    connect=test_openbot_chat.Chat.connect
    cmd=test_openbot_chat.Chat.cmd
    votes=test_openbot_chat.Chat.votes

    def setUp(self):
        test_openbot_chat.Chat.setUp(self)
        self.item=i=copy.copy(self.symbols['EURUSD.m'])
        i.currency_base,i.currency_profit='GBP','CHF'
        i.name=i.description='GBPCHF'
        self.symbols[i.name]=i

    def rpc(self,text):
        self.f.add(text)
        r=self.g.rpc(dict(jsonrpc='2.0',method='tools/call',id=1,
                          params=dict(name='room_scan',arguments=dict(goal='DIRECT_BUY',mode='DEMO',asset='GBPCHF'))))
        self.assertTrue(r['result']['isError'])
        self.assertIsNone(self.q.pending)
        self.assertIsNone(self.g.local_order)
        return r['result']['content'][0]['text']

    def test_clock_error_is_actionable_not_an_authorization_error(self):
        for code in ('Q05','Q06'):
            with patch.object(self.q,'select',side_effect=TradeError(code+' private detail')):
                msg=self.rpc('幫我買 GBPCHF')
            self.assertIn('BLOCKED '+code,msg)
            self.assertIn('報價',msg)
            self.assertNotIn('authorization',msg)
            self.assertNotIn('private detail',msg)
            self.assertFalse(self.api.sent)

    def meeting(self,text,side='BUY'):
        self.f.add('@[首席投資官](agent:lead) '+text)
        route=side.lower()+('-sized' if '手' in text else '')
        mid=self.cmd(route,'GBPCHF')['meeting']
        self.votes(mid)
        self.assertEqual(self.cmd('tally',mid)['preview_side'],side)
        return mid

    def simulate(self,text,side='BUY',size=.01):
        mid=self.meeting(text,side)
        self.assertEqual(self.cmd('prepare',mid,side,'DEMO')['status'],'AUTO_CHECK_LOCAL')
        view=self.q.pending[0]
        self.g.local_order.validate(self.g,view)
        self.assertEqual(view.ticket['volume'],size)
        self.assertEqual(view.ticket['symbol'],'GBPCHF')
        self.assertEqual(view.ticket['side'],side)
        self.assertTrue(view.ticket['sl']<1.1<view.ticket['tp'] if side=='BUY' else view.ticket['sl']>1.1>view.ticket['tp'])
        self.q.approve_here(view)
        self.assertRaises(TradeError,self.cmd,side.lower(),'GBPCHF')
        self.assertRaises(TradeError,self.cmd,'prepare',mid,side,'DEMO')
        self.assertEqual(len(self.api.sent),1)
        self.assertEqual(self.api.sent[0]['volume'],size)

    def test_sized_route_no_bot_amount(self):
        import desk
        self.f.add('幫我買張GBPCHF 0.01手')
        self.assertRaises(ValueError,desk.request,['buy-sized','GBPCHF','DEMO','0.02'])
        self.assertRaises(TradeError,self.cmd,'buy-sized','GBPCHF','LIVE')
        self.assertTrue(self.cmd('buy-sized','GBPCHF')['chat_authorized'])
        self.assertEqual(self.g.local_order.requested_volume,Decimal('.01'))
        self.assertFalse(self.api.sent)

    def test_no_sized_fallback(self):
        self.f.add('幫我買張GBPCHF')
        self.assertRaises(TradeError,self.cmd,'buy-sized','GBPCHF')
        self.g.chat=None
        self.assertRaises(TradeError,self.cmd,'buy-sized','GBPCHF')
        self.assertIsNone(self.g.local_order)
        self.assertFalse(self.api.sent)

    def test_short_counter(self):
        self.simulate('幫我買張GBPCHF')

    def test_exact_size(self):
        self.simulate('幫我買張GBPCHF 0.01手')

    def test_mixed_language(self):
        self.simulate('幫我BUY GBPCHF 0.01手')

    def test_smaller_step(self):
        self.item.volume_min=self.item.volume_step=.001
        self.simulate('唔該幫我 sell 0.003 手 GBPCHF！','SELL',.003)

    def test_invalid_input_then_new_message(self):
        self.assertIn('I01',self.rpc('幫我買張GBPCHF？'))
        self.assertRaises(TradeError,self.cmd,'buy','GBPCHF')
        self.assertIn('I03',self.rpc('幫我買張GBPCHF 0.02手'))
        self.assertIn('I04',self.rpc('幫我買張GBPCHF 0.005手'))
        self.assertFalse(self.api.sent)
        self.simulate('幫我買張GBPCHF 0.01手')

    def test_no_silent_downsize(self):
        self.item.volume_min=self.item.volume_step=.001
        mid=self.meeting('幫我BUY GBPCHF 0.01手')
        with patch('council_plan.lots',return_value=.005):
            with self.assertRaisesRegex(TradeError,'Requested size mismatch'):
                self.cmd('prepare',mid,'BUY','DEMO')
        self.assertIsNone(self.q.pending)
        self.assertFalse(self.api.sent)

    def test_exact_size_rechecked_before_approval(self):
        mid=self.meeting('幫我買張GBPCHF 0.01手')
        self.cmd('prepare',mid,'BUY','DEMO')
        view=self.q.pending[0]
        view.ticket['volume']=.005
        self.assertRaises(TradeError,self.g.local_order.validate,self.g,view)
        self.assertFalse(self.api.sent)

    def test_reject_unclear(self):
        for text in ['唔好買張GBPCHF','賣張GBPCHF嗎','幫我BUY GBPCHF 0.01手？','BUY GBPCHF 0.01',
                     '買張GBPCHF 0.01手再買黃金','買張GBPCHF 0.01手 0.01手','買 0.01手 GBPCHF 0.01手',
                     '如果升買張GBPCHF','BUY GBPCHF 0手','幫我BUY GBPCHF 0.01000001手',
                     '買張GBPCHF -0.01手','買張GBPCHF 1手','買兩張GBPCHF','買張GBPCHF 0.01手 SL 1',
                     '幫我買張GBPCHF 0.01手 TP 2','買一張一張黃金','BUY NAS1000.01手']:
            with self.subTest(text=text):
                self.assertRaises(TradeError,instruction,text)

    def test_spellings(self):
        for text in ['幫我買張GBPCHF0.01手','麻煩幫我買入 0.01手 GBPCHF','幫我 Buy GBPCHF 0.01 lots',
                     '請幫我買一張 GBPCHF 0.010 手。','買GBPCHF 0.01手']:
            self.assertEqual(instruction(text),('BUY','GBPCHF',Decimal('.01')))
        self.assertEqual(instruction('幫我沽張道指'),('SELL','道指',None))

    def test_prefix_decimal_variants(self):
        for text,side,asset in [('幫我buy 0.01 EURCHF','BUY','EURCHF'),
                               ('請幫我 SELL 0.010 EURCHF.m','SELL','EURCHF.m'),
                               ('買0.01 黃金','BUY','黃金'),('沽 0.01 NAS100','SELL','NAS100'),
                               ('BUY 0.01 EUR/CHF','BUY','EUR/CHF')]:
            with self.subTest(text=text):
                self.assertEqual(instruction(text),(side,asset,Decimal('0.01')))

    def test_prefix_does_not_infer_price_or_condition(self):
        for text in ['幫我buy 0.01 EURCHF？','如果跌就buy 0.01 EURCHF','唔好buy 0.01 EURCHF',
                     'BUY EURCHF 0.01','BUY 0.01 EURCHF @ 0.92','BUY 0.01 EURCHF 0.01手',
                     'BUY 0.01 0.01','BUY 0.01 EURCHF SL 0.92','BUY 0.01 EURCHF 賣黃金',
                     'BUY 0.01 LIVE','BUY 0.01 LIMIT','BUY 0 EURCHF','buy 1 EURCHF',
                     'BUY -0.01 EURCHF','BUY 0.02 EURCHF','BUY 0.000 EURCHF',
                     'BUY 0.01000001 EURCHF','BUY 0.01 1.02 EURCHF','BUY 0.01 EURCHF?']:
            with self.subTest(text=text):
                self.assertRaises(TradeError,instruction,text)
        self.assertEqual(instruction('BUY NAS100'),('BUY','NAS100',None))

    def test_prefix_size_cannot_be_dropped(self):
        self.f.add('幫我sell 0.005 GBPCHF')
        self.assertRaisesRegex(TradeError,'outside broker steps',self.cmd,'sell','GBPCHF')
        self.item.volume_min=self.item.volume_step=.001
        self.f.add('幫我sell 0.005 GBPCHF')
        mid=self.cmd('sell','GBPCHF')['meeting']
        self.votes(mid)
        self.cmd('tally',mid)
        self.cmd('prepare',mid,'SELL','DEMO')
        self.assertEqual(self.q.pending[0].ticket['volume'],.005)
        self.assertEqual(self.g.local_order.requested_volume,Decimal('0.005'))
        self.assertFalse(self.api.sent)

    def test_prefix_no_live_or_nonchat(self):
        from room import parse_local
        self.f.add('幫我buy 0.01 GBPCHF')
        self.assertRaises(TradeError,self.cmd,'buy-sized','GBPCHF','LIVE')
        self.assertRaises(TradeError,parse_local,'LIVE BUY 0.01 GBPCHF','LIVE')
        self.g.chat=None
        self.assertRaises(TradeError,self.cmd,'buy-sized','GBPCHF')
        self.assertFalse(self.api.sent)
