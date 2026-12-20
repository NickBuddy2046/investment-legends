"""Offline broker and transport tests. Never connects to MetaTrader."""
import copy
import io
import json
import time
import unittest
import test_council_plan as fixtures
from trade_core import TradeError
from link_gateway import bind
from quick_trade import Quick, discover, eligible
from quick_mcp import Gateway, HOST, VERSION


def broker(api):
    api.info.name='BITCOIN'
    api.info.currency_base='BTC'
    api.info.currency_profit='USD'
    api.info.trade_contract_size=1.
    api.info.trade_calc_mode=2
    api.info.custom=False
    api.info.description='Bitcoin vs US Dollar'
    api.symbols_get=lambda:[api.info]


class QuickTests(unittest.TestCase):
    setUp=fixtures.CouncilTests.setUp
    setup_session=fixtures.CouncilTests.setup_session
    btc=fixtures.CouncilTests.btc

    def init(self,mode='DEMO'):
        self.btc(mode)
        broker(self.api)
        self.b=bind(self.api,mode)
        self.q=Quick(self.api,self.b,self.s.limits,self.j,'BTC',self.api.info,mode+' 123456')
        self.g=Gateway(self.q,'x'*43)

    def args(self):
        data=self.g.call('legends_scan',dict(asset='BTC'))
        return dict(mode=self.b.mode,scan_id=data['scan_id'],symbol=data['symbol'],side='BUY',method='swing',rr=2,risk_share=.5)

    def stage(self):
        self.g.call('legends_preview',self.args())
        return self.q.pending[0]

    def test_variants(self):
        self.init()
        i=copy.copy(self.api.info)
        for name in ['BITCOIN','BITCOIN_i','BTCUSD.m','BTCUSD#','XBTUSD','BTCUSDpro','mBTCUSD','a.BTCUSD']:
            i.name=name
            self.assertTrue(eligible(i,'BTCUSD'),name)
        for name in ['BTCUSDT','BCHUSD','BITCOIN.CASH','GBTC','BTCUSD_ETF','BTCUSDJPY','BTCJPY','BITCOIN-CASH']:
            i.name=name
            self.assertFalse(eligible(i,'BTCUSD'),name)
        i.name='BTCUSD.m'
        for field,value in [('currency_profit','EUR'),('custom',True),('description','Bitcoin Cash'),
                            ('currency_base','BCH'),('expiration_time',15),('trade_calc_mode',32)]:
            bad=copy.copy(i)
            setattr(bad,field,value)
            self.assertFalse(eligible(bad,'BTCUSD'),field)

    def test_gold_fx_and_exact(self):
        self.init()
        for query,name,base,quote in [('黃金','GOLD.r','XAU','USD'),('XAUUSD','XAUUSD+','XAU','USD'),
                                     ('EUR/USD','EURUSDm','EUR','USD'),('US30.cash','US30.cash','USD','USD')]:
            i=self.api.info
            i.name,i.currency_base,i.currency_profit=name,base,quote
            i.description='Spot'
            self.assertEqual(list(discover(self.api,self.b,query)),[name])

    def test_tied_names_never_switched(self):
        self.init()
        other=copy.copy(self.api.info)
        other.name='BTCUSD.m'
        self.api.symbols_get=lambda:[other,self.api.info]
        self.assertEqual(len(discover(self.api,self.b,'BTC')),2)
        self.assertEqual(self.q.scan('BTC')['symbol'],'BITCOIN')
        self.api.symbols_get=lambda:[other]
        self.assertRaises(TradeError,self.q.scan,'BTC')
        self.assertTrue(self.q.closed)

    def test_stale_or_wrong(self):
        self.init()
        self.assertRaises(TradeError,self.q.scan,'GOLD')
        self.api.tick.time_msc-=61089000
        self.assertRaises(TradeError,self.q.scan,'BTC')
        self.assertFalse(self.api.sent)

    def test_trade_mode(self):
        self.init()
        self.api.info.trade_mode=self.api.SYMBOL_TRADE_MODE_SHORTONLY
        self.assertEqual(self.q.scan('BTC')['sides'],['SELL'])
        self.assertRaises(TradeError,self.stage)
        self.api.info.order_mode=1
        self.assertRaises(TradeError,self.q.scan,'BTC')

    def test_account_changed(self):
        self.init()
        v=self.stage()
        self.api.account.login+=1
        self.assertRaises(TradeError,self.q.approve_here,v)
        self.assertTrue(self.q.closed)
        self.assertFalse(self.api.sent)

    def test_contract_changed(self):
        self.init()
        v=self.stage()
        self.api.info.trade_contract_size=100
        self.assertRaises(TradeError,self.q.approve_here,v)
        self.assertFalse(self.api.sent)

    def test_stale_scan(self):
        self.init()
        args=self.args()
        key=args['scan_id']
        self.q.scans[key]=(time.monotonic()-181,self.q.scans[key][1])
        self.assertRaises(TradeError,self.q.propose,**args)
        self.assertFalse(self.q.pending)

    def test_replay(self):
        self.init()
        args=self.args()
        self.assertFalse(self.g.call('legends_preview',args)['submitted'])
        self.assertRaises(TradeError,self.g.call,'legends_preview',args)
        self.q.cancel()
        self.assertRaises(TradeError,self.g.call,'legends_preview',args)
        self.assertFalse(self.api.sent)

    def test_refresh_invalidate(self):
        self.init()
        old=self.stage()
        self.q.refresh()
        self.assertRaises(TradeError,self.q.approve_here,old)
        self.q.cancel()
        self.assertFalse(self.api.sent)

    def test_preview_timeout(self):
        self.init()
        v=self.stage()
        self.q.pending=(v,self.q.pending[1],time.monotonic()-1)
        self.assertRaises(TradeError,self.q.approve_here,v)
        self.assertFalse(self.api.sent)

    def test_demo_once(self):
        self.init()
        v=self.stage()
        self.assertFalse(self.api.sent)
        self.api.result.volume=v.ticket['volume']
        self.api.result.price=v.price
        self.assertEqual(self.q.approve_here(v)['state'],'DONE')
        self.assertRaises(TradeError,self.q.approve_here,v)
        self.assertEqual(len(self.api.sent),1)
        self.assertEqual(self.api.sent[0]['symbol'],'BITCOIN')

    def test_fake_live_requires_activation(self):
        self.init('LIVE')
        self.assertRaises(TradeError,Quick,self.api,self.b,self.s.limits,self.j,'BTC',self.api.info,'DEMO 123456')
        v=self.stage()
        self.assertFalse(self.api.sent)
        self.assertEqual(v.ticket['mode'],'LIVE')
        self.api.result.volume=v.ticket['volume']
        self.api.result.price=v.price
        self.assertEqual(self.q.approve_here(v)['state'],'DONE')

    def test_plugin_cannot_approve_or_change_lots(self):
        self.init()
        args=self.args()
        for action in ('approve','send','unlock','approve_here','refresh'):
            self.assertRaises(TradeError,self.g.call,action,args)
        for extra in [dict(mode="LIVE"),dict(approved=True),dict(volume=10),dict(risk_share=2),dict(rr=True),dict(symbol='BTCUSD.m')]:
            self.assertRaises(TradeError,self.g.call,'legends_preview',dict(args,**extra))
        self.assertFalse(self.api.sent or self.q.pending)

    def test_transport(self):
        self.init()
        def request(method,params=None,**overrides):
            data=json.dumps(dict(jsonrpc='2.0',method=method,id=4,params=params or {})).encode()
            env=dict(HTTP_HOST=HOST,REMOTE_ADDR='127.0.0.1',HTTP_AUTHORIZATION='Bearer '+'x'*43,PATH_INFO='/mcp',
                     REQUEST_METHOD='POST',CONTENT_TYPE='application/json',CONTENT_LENGTH=str(len(data)))
            env['wsgi.input']=io.BytesIO(data)
            code=[]
            raw=b''.join(self.g(dict(env,**overrides),lambda status,h:code.append(status)))
            return code[0],json.loads(raw) if raw else {}
        for extra in [dict(HTTP_HOST='example.com'),dict(REMOTE_ADDR='1.2.3.4'),dict(HTTP_AUTHORIZATION=''),
                      dict(HTTP_ORIGIN='http://localhost'),dict(HTTP_X_FORWARDED_FOR='127.0.0.1'),dict(PATH_INFO='/approve')]:
            self.assertTrue(request('tools/list',**extra)[0].startswith('403'))
        self.assertEqual(request('initialize')[1]['result']['protocolVersion'],VERSION)
        self.assertEqual(len(request('tools/list')[1]['result']['tools']),2)
        value=request('tools/call',dict(name='legends_scan',arguments=dict(asset='BTC')))[1]
        self.assertNotIn('123456',str(value))
        self.assertIn('BITCOIN',str(value))
        self.assertTrue(request('tools/call',dict(name='approve',arguments={}))[1]['result']['isError'])
        self.assertFalse(self.api.sent)

