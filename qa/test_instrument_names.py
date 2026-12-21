"""Broker dictionary regression tests. Fake MT5 and temporary synthetic OpenBot only."""
import copy
import unittest
import test_openbot_chat
from market_room import BrokerBook
from openbot_chat import parse_chat
from trade_core import TradeError


class Names(unittest.TestCase):
    setUp=test_openbot_chat.Chat.setUp
    connect=test_openbot_chat.Chat.connect
    cmd=test_openbot_chat.Chat.cmd

    def add(self,name,quote='USD',base='USD',**kwargs):
        i=copy.copy(self.symbols['US30.cash'])
        i.name=i.description=name
        i.currency_profit,i.currency_base=quote,base
        for k,v in kwargs.items(): setattr(i,k,v)
        self.symbols[name]=i
        return i

    def test_index_and_spot(self):
        for term,sym,quote in [('納指','USTEC.m','USD'),('恒指','HK50','HKD'),('道指','US30.cash','USD'),
                                ('日經','JP225','JPY'),('標普500','SPX500','USD'),('德指','GER40','EUR'),
                                ('美油','XTIUSD','USD'),('布油','UKOIL','USD')]:
            self.add(sym,quote)
            self.assertEqual(self.cmd('find',term,'DEMO')['names'],[sym])
            self.assertEqual(self.q.book.refresh().decide(term)[0].name,sym)
        self.assertEqual(self.cmd('research','原油')['status'],'AMBIGUOUS')
        self.assertFalse(self.api.sent)

    def test_unrelated_symbols(self):
        for name,args in [('FAKE.NAS100',{}),('NAS100',dict(description='Nasdaq ETF')),
                         ('NAS100x',{}),('NAS100.cash',dict(description='Dow Jones Industrial Average')),('USTEC',dict(expiration_time=1)),('US100',dict(quote='JPY')),
                         ('NAS100.m',dict(path='Futures')),('NAS100.pro',dict(custom=True))]:
            self.add(name,**args)
        self.assertEqual(self.cmd('plan','納指')['status'],'NOT_FOUND')
        self.assertIsNone(self.g.local_order)

    def test_single_currency_never_means_buy_base(self):
        self.add('USDJPY.m','JPY')
        self.f.add('買日圓')
        result=self.cmd('buy','USDJPY.m')
        self.assertEqual(result['names'],['USDJPY.m'])
        self.assertNotIn('meeting',result)
        self.assertIsNone(self.g.local_order)
        self.assertEqual(self.cmd('research','日圓兌美元')['status'],'NOT_FOUND')
        self.assertEqual(self.cmd('research','美元兌日圓')['symbol'],'USDJPY.m')

    def test_fx(self):
        self.add('GBPJPY','JPY','GBP')
        self.add('GBPUSD.m','USD','GBP')
        self.add('USDCAD','CAD')
        self.assertEqual(self.cmd('find','英鎊','DEMO')['names'],['GBPJPY','GBPUSD.m'])
        self.assertEqual(self.q.book.refresh().decide('美加')[0].name,'USDCAD')
        self.assertEqual(self.cmd('research','鎊美')['symbol'],'GBPUSD.m')

    def test_only_verified_selection(self):
        self.add('NAS100')
        self.add('USTEC')
        self.f.add('幫我買一張納指')
        self.assertEqual(self.cmd('buy','=USTEC')['status'],'AMBIGUOUS')
        self.assertIsNone(self.g.local_order)
        self.assertFalse(self.q.book.preferences)
        self.f.add('揀納指=USTEC',kind='agent')
        self.assertRaises(TradeError,self.cmd,'choose','納指=USTEC')
        self.f.add('揀納指=USTEC')
        self.assertRaises(TradeError,self.cmd,'choose','納指=NAS100')
        self.f.add('揀納指=USTEC')
        selected=self.cmd('choose','納指=USTEC')
        self.assertEqual(selected['status'],'SELECTED')
        self.assertFalse(selected['submitted'])
        self.assertIsNone(self.g.local_order)
        self.assertRaises(TradeError,self.cmd,'choose','納指=USTEC')
        self.f.add('幫我買一張納指')
        self.assertEqual(self.cmd('buy','納指')['symbol'],'USTEC')
        self.assertFalse(self.api.sent)

    def test_explicit_contract_and_direction(self):
        self.add('XTIUSD')
        self.add('XBRUSD')
        self.f.add('賣原油=XBRUSD')
        self.assertRaises(TradeError,self.cmd,'sell','XTIUSD')
        self.f.add('賣原油=XBRUSD')
        self.assertEqual(self.cmd('sell','原油=XBRUSD')['symbol'],'XBRUSD')
        self.assertEqual(self.q.book.decide('原油')[0].name,'XBRUSD')
        self.assertEqual(self.q.book.decide('美油')[0].name,'XTIUSD')
        self.assertFalse(self.api.sent)

    def test_expiry(self):
        self.add('USTEC')
        i=self.add('NAS100')
        self.f.add('揀納指=NAS100')
        self.cmd('choose','納指=NAS100')
        self.assertIsNone(BrokerBook(self.api,self.b).decide('納指')[0])
        i.trade_contract_size*=2
        self.assertIsNone(self.q.book.refresh().decide('納指')[0])
        i.trade_contract_size/=2
        self.assertIsNone(self.q.book.refresh().decide('納指')[0])
        del self.symbols['NAS100']
        self.assertIsNone(self.q.book.refresh().decide('納指')[0])

    def test_no_escalation(self):
        for text in ['買納指嗎','唔好買道指','買納指=US100;exit','買原油=WTI?','買日圓=USDJPY','揀道指=US30.cash']:
            self.assertRaises(TradeError,parse_chat,text)
        self.f.add('買道指=EURUSD.m')
        self.assertRaises(TradeError,self.cmd,'buy','EURUSD.m')
        self.assertRaises(TradeError,self.g.call,'room_choose',dict(asset='道指=US30.cash'),'trader')
        self.g.chat=None
        self.assertRaises(TradeError,self.cmd,'choose','道指=US30.cash')
        self.assertFalse(self.api.sent)

    def test_general_ticker(self):
        self.add('ABC.42')
        self.assertEqual(self.cmd('research','=ABC.42')['symbol'],'ABC.42')
        self.assertFalse(self.api.sent)
