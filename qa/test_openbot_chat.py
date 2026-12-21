"""Synthetic OpenBot records and simulated MT5. Never open a real profile in tests."""
from datetime import datetime, timezone
from pathlib import Path
import json, sqlite3, tempfile, unittest, uuid
from contextlib import closing
import test_market_room
from openbot_chat import CHANNEL, DemoChat, parse_chat
from quick_mcp import ROLES
from trade_core import TradeError


class Fixture:
    def __init__(self,path):
        self.path=Path(path)
        self.owner=str(uuid.uuid4())
        self.seq=0
        self.ch=dict(id='c',name=CHANNEL,leadAgentId='lead',createdAt='today',instructions='demo',
                     archived=False,members=[dict(agentId=x) for x in ['lead','trader',*ROLES]])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript('''CREATE TABLE projection_channels(channel_id,channel_json);
                 CREATE TABLE projection_channel_tasks(channel_id,task_id,task_json);
                 CREATE TABLE projection_channel_messages(channel_id,message_id,sequence,message_json);''')
            db.execute('insert into projection_channels values (?,?)',('c',json.dumps(self.ch)))
        self.add('幫我買黃金')

    def add(self,text,kind='member',owner=None,lead='lead',**kw):
        self.seq+=1
        mid=str(uuid.uuid4())
        v=dict(id=mid,text=text,status='completed',author='user',createdAt=datetime.now(timezone.utc).isoformat())
        v.update(kw)
        m=dict(channelId='c',sequence=self.seq,id=mid,taskId=mid,superseded=False,
               author=dict(kind=kind,id=owner or self.owner),message=v)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('insert into projection_channel_messages values (?,?,?,?)',('c',mid,self.seq,json.dumps(m)))
            db.execute('insert into projection_channel_tasks values (?,?,?)',
                       ('c',mid,json.dumps(dict(ownerAgentId=lead,requestMessageId=mid,state='running'))))


class Chat(unittest.TestCase):
    connect=test_market_room.Multi.connect
    cmd=test_market_room.Multi.cmd

    def setUp(self):
        test_market_room.Multi.setUp(self)
        self.connect(False)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.f=Fixture(Path(tmp.name)/'openbot.db')
        self.g.chat=DemoChat(self.f.path)
        self.g.chat.since-=1  # OpenBot stores milliseconds, Windows clocks can tick in batches.

    def votes(self,mid):
        for r in ROLES:
            self.cmd('brief',r,mid)
            self.cmd('vote',r,mid,'WAIT','evidence '+r,'risk '+r,'gap')

    def buy(self):
        self.f.add('@[首席投資官](agent:lead) 幫我買黃金')
        return self.cmd('buy','XAUUSD')['meeting']

    def test_secretary_direct_address(self):
        for title in ('聯席秘書','首席投資官'):
            self.assertEqual(parse_chat(title+'，幫我沽歐元兌美元'),('SELL','EURUSD'))
        self.f.add('@[聯席秘書](agent:lead) 幫我沽歐元兌美元')
        self.assertEqual(self.cmd('sell','EURUSD')['symbol'],'EURUSD.m')
        self.assertFalse(self.api.sent)

    def test_secretary_mention_rejects_wrong_target_or_ambiguous_text(self):
        tag='@[聯席秘書](agent:lead) '
        for text in ('@[聯席秘書](agent:trader) 買黃金','@[聯席交易官](agent:lead) 買黃金',
                     tag+tag+'買黃金',tag+'可以買黃金嗎？',tag+'唔好買黃金',tag+'買黃金 0.02手'):
            with self.subTest(text=text):
                self.f.add(text)
                self.assertRaises(TradeError,self.cmd,'buy','XAUUSD')
                self.assertIsNone(self.g.local_order)
        self.f.add(tag+'買黃金',lead='other')
        self.assertRaises(TradeError,self.cmd,'buy','XAUUSD')
        self.assertFalse(self.api.sent)

    def test_reject_stale_duplicate_bot_and_question(self):
        for text,options in [('',None),('買黃金',dict(kind='agent')),('買黃金',dict(lead='other')),
                             ('買黃金',dict(replyToMessageId='quoted')),('買黃金',dict(attachments=[1])),
                             ('買黃金',dict(createdAt='2020-01-01T01:00:00Z')),('可以買黃金嗎',{}),
                             ('幫我買黃金？',{}),('如果跌就買黃金',{}),('唔好買黃金',{}),
                             ('買黃金 0.02',{}),('買 EURUSD',{}),('沽黃金',{}),('LIVE 買黃金',{})]:
            if options is not None: self.f.add(text,**options)
            with self.subTest(text=text):
                self.assertRaises(TradeError,self.cmd,'buy','XAUUSD')
                self.assertIsNone(self.g.local_order)
        self.assertFalse(self.api.sent)

    def test_four_wait_one_demo_order(self):
        mid=self.buy()
        self.votes(mid)
        self.assertEqual(self.cmd('tally',mid)['preview_side'],'BUY')
        self.assertEqual(self.cmd('prepare',mid,'BUY','DEMO')['status'],'AUTO_CHECK_LOCAL')
        order=self.g.local_order
        order.validate(self.g,self.q.pending[0])
        self.f.add('取消')
        self.assertRaises(TradeError,order.validate,self.g,self.q.pending[0])
        self.q.cancel()
        self.assertRaises(TradeError,self.cmd,'buy','XAUUSD')
        self.assertFalse(self.api.sent)

    def test_duplicate_and_switch_owner(self):
        mid=self.buy()
        self.votes(mid)
        self.cmd('tally',mid)
        self.cmd('prepare',mid,'BUY','DEMO')
        self.q.cancel()
        self.g.local_order=None
        self.assertRaises(TradeError,self.cmd,'buy','XAUUSD')
        self.f.add('買黃金',owner=str(uuid.uuid4()))
        self.assertRaises(TradeError,self.cmd,'buy','XAUUSD')

    def test_symbol_and_mode(self):
        self.f.add('幫我沽歐元兌美元')
        self.assertRaises(TradeError,self.cmd,'sell','EURUSD','LIVE')
        self.assertEqual(self.cmd('sell','EURUSD')['symbol'],'EURUSD.m')
        self.assertEqual(self.g.local_order.side,'SELL')
        self.assertEqual(parse_chat('請幫我做多比特幣'),('BUY','比特幣'))

    def test_plan_no_auto(self):
        self.f.add('今日黃金行情如何，可以下單嗎？')
        self.cmd('plan','XAUUSD')
        self.assertIsNone(self.g.local_order)

    def test_new_bar_restarts_once(self):
        mid=self.buy()
        self.votes(mid)
        self.g.ballot.base['frames']['M15']['open_time']='2000-01-01 00:00'
        result=self.cmd('tally',mid)
        self.assertEqual(result['status'],'REANALYZE')
        new=result['meeting']
        self.assertNotEqual(mid,new)
        self.assertFalse(self.g.ballot.votes)
        self.assertRaises(TradeError,self.cmd,'prepare',mid,'BUY','DEMO')
        self.votes(new)
        self.cmd('tally',new)
        self.g.ballot.base['frames']['M15']['open_time']='2000-01-01 00:00'
        self.assertRaises(TradeError,self.cmd,'prepare',new,'BUY','DEMO')
        self.assertFalse(self.api.sent)

    def test_new_bar_at_prepare(self):
        mid=self.buy()
        self.votes(mid)
        self.cmd('tally',mid)
        self.g.ballot.base['frames']['M15']['open_time']='2000-01-01 00:00'
        new=self.cmd('prepare',mid,'BUY','DEMO')['meeting']
        self.assertIsNone(self.q.pending)
        self.votes(new)
        self.cmd('tally',new)
        self.assertEqual(self.cmd('prepare',new,'BUY','DEMO')['status'],'AUTO_CHECK_LOCAL')
        self.g.local_order.validate(self.g,self.q.pending[0])
        self.assertFalse(self.api.sent)

    def test_one_ticket_is_not_one_lot(self):
        for text,expected in [('幫我買一張eurusd',('BUY','eurusd')),('幫我買一張 EURUSD',('BUY','EURUSD')),
                              ('麻煩幫我沽一張歐元兌美元',('SELL','EURUSD')),('買入1張黃金',('BUY','黃金')),
                              ('幫我買一筆 BTC',('BUY','BTC')),('幫我做空一單 EUR/USD',('SELL','EUR/USD'))]:
            self.assertEqual(parse_chat(text),expected)
        for text in ['買一手EURUSD','買一張EURUSD?','可以買一張EURUSD嗎','唔好買一張EURUSD',
                     '買兩張EURUSD','買一張一張EURUSD','買一張EURUSD 0.02手','買一張EURUSD再買黃金']:
            self.assertRaises(TradeError,parse_chat,text)

    def gold(self):
        from types import SimpleNamespace as NS
        self.api.account.margin=20.
        self.api.positions=(NS(ticket=111,symbol='XAUUSD',type=0,volume=.01,price_open=2400.,sl=2380.,tp=2440.),)
        base=self.api.order_calc_profit
        self.api.order_calc_profit=lambda k,s,v,e,sl:base(k,s,v,e,sl)*(100 if s=='XAUUSD' else 100000)
        return self.api.positions[0]

    def euro(self):
        self.f.add('@[首席投資官](agent:lead) 幫我買一張eurusd')
        mid=self.cmd('buy','EURUSD')['meeting']
        self.votes(mid)
        self.assertEqual(self.cmd('tally',mid)['preview_side'],'BUY')
        self.assertEqual(self.cmd('prepare',mid,'BUY','DEMO')['status'],'AUTO_CHECK_LOCAL')
        view=self.q.pending[0]
        self.g.local_order.validate(self.g,view)
        return view

    def test_one_euro_order_beside_gold(self):
        p=self.gold()
        view=self.euro()
        self.assertEqual(view.ticket['symbol'],'EURUSD.m')
        self.assertEqual(view.ticket['volume'],.01)
        self.assertNotIn('exposure',view.summary())
        self.q.approve_here(view)
        self.assertEqual(len(self.api.sent),1)
        sent=self.api.sent[0]
        self.assertEqual(sent['symbol'],'EURUSD.m')
        self.assertTrue(0<sent['sl']<1.1<sent['tp'])
        self.assertEqual((p.volume,p.sl,p.tp),(.01,2380.,2440.))
        self.assertRaises(TradeError,self.q.approve_here,view)
        self.assertRaises(TradeError,self.cmd,'buy','EURUSD')
        self.assertEqual(len(self.api.sent),1)

    def test_duplicate_including_broker_suffix(self):
        p=self.gold()
        p.symbol='EURUSD'
        self.assertRaisesRegex(TradeError,'Portfolio duplicate',self.euro)
        self.assertFalse(self.api.sent)

    def test_portfolio_missing_sl(self):
        self.gold().sl=0.
        self.assertRaisesRegex(TradeError,'Portfolio protection',self.euro)
        self.assertFalse(self.api.sent)

    def test_portfolio_sum(self):
        self.gold().sl=2352.
        self.api.account.equity=10000.
        self.assertRaisesRegex(TradeError,'Portfolio limit',self.euro)
        self.assertFalse(self.api.sent)

    def test_portfolio_margin(self):
        self.gold()
        self.api.account.margin=100000.
        self.assertRaisesRegex(TradeError,'Portfolio limit',self.euro)
        self.assertFalse(self.api.sent)

    def test_changed_after_preview(self):
        p=self.gold()
        view=self.euro()
        p.sl+=1.
        self.assertRaisesRegex(TradeError,'Portfolio changed',self.q.approve_here,view)
        self.assertFalse(self.api.sent)

    def test_pending_after_order_check(self):
        self.gold()
        view=self.euro()
        original=self.api.order_check
        def changed(req):
            self.api.orders=(object(),)
            return original(req)
        self.api.order_check=changed
        self.assertRaisesRegex(TradeError,'Portfolio pending',self.q.approve_here,view)
        self.assertFalse(self.api.sent)

    def test_no_relaxation_on_live_or_legacy(self):
        from dataclasses import replace
        from trade_core import portfolio_state,preview,utc_now
        self.gold()
        view=self.euro()
        self.assertRaisesRegex(TradeError,'Existing positions',preview,self.api,view.ticket,self.q.limits,binding=self.b)
        self.assertRaises(TradeError,portfolio_state,self.api,replace(self.b,mode='LIVE'),self.q.limits,utc_now())
        self.assertRaises(TradeError,portfolio_state,self.api,None,self.q.limits,utc_now())
        self.assertFalse(self.api.sent)
