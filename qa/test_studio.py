"""Simulated broker. Seat isolation, freshness, UI state and study records."""
import io
import json
import unittest
from unittest.mock import patch
import test_quick
from quick_mcp import Gateway, HOST
from roundtable import ROLES
from trade_core import TradeError
from review_log import entries
import readiness


class Studio(unittest.TestCase):
    init=test_quick.QuickTests.init
    btc=test_quick.QuickTests.btc
    setup_session=test_quick.QuickTests.setup_session

    def setUp(self):
        test_quick.QuickTests.setUp(self)
        self.init()
        self.keys={role:role[0]*43 for role in ROLES}
        self.g=Gateway(self.q,'x'*43,self.keys)
        self.scan=self.g.call('legends_scan',dict(asset='BTC'))
        self.mid=self.scan['meeting']

    def vote(self,r,side='BUY',**params):
        args=dict(meeting=self.mid,symbol='BITCOIN',stance=side,evidence='evidence '+r,risk='spread',unknown='data')
        return self.g.call('legends_vote',dict(args,**params),r)

    def tally(self):
        return self.g.call('legends_tally',dict(meeting=self.mid))

    def complete(self,first='BUY'):
        for i,r in enumerate(ROLES):
            self.vote(r,'BUY' if i else first)
        return self.tally()

    def proposal(self,result):
        return dict(mode='DEMO',side='BUY',symbol='BITCOIN',method='swing',rr=3,risk_share=.5,scan_id=result['scan_id'])

    def test_transport_isolation(self):
        def request(token,method='tools/list',params=None):
            data=json.dumps(dict(jsonrpc='2.0',method=method,id=1,params=params or {})).encode()
            env=dict(HTTP_HOST=HOST,REMOTE_ADDR='127.0.0.1',HTTP_AUTHORIZATION='Bearer '+token,PATH_INFO='/mcp',
                     REQUEST_METHOD='POST',CONTENT_TYPE='application/json',CONTENT_LENGTH=str(len(data)))
            env['wsgi.input']=io.BytesIO(data)
            code=[]
            raw=b''.join(self.g(env,lambda s,h:code.append(s)))
            return json.loads(raw)['result'] if raw else code[0]
        self.assertIn('403',request('no'))
        self.assertEqual([t['name'] for t in request('x'*43)['tools']],['legends_scan','legends_tally','legends_preview'])
        for key in self.keys.values():
            self.assertEqual([t['name'] for t in request(key)['tools']],['legends_vote'])
            self.assertTrue(request(key,'tools/call',dict(name='legends_scan',arguments=dict(asset='BTC')))['isError'])
        self.assertEqual(self.g.seen,set(ROLES)|{'chair'})
        self.assertRaises(TradeError,Gateway,self.q,'x'*43,dict(self.keys,simons='x'*43))
        self.assertRaises(TradeError,self.g.call,'legends_vote',{})
        self.assertFalse(self.api.sent)

    def test_quorum(self):
        self.assertNotIn('scan_id',self.scan)
        self.assertRaises(TradeError,self.q.build,'BUY',dict(method='swing',rr=2,risk_share=.5))
        self.vote('simons')
        self.assertRaises(TradeError,self.vote,'simons')
        self.assertRaises(TradeError,self.vote,'dalio',evidence='evidence simons')
        self.assertRaises(TradeError,self.vote,'dalio',symbol='BTCUSD')
        self.assertRaises(TradeError,self.vote,'dalio',risk='MISSING_SKILL')
        self.assertEqual(self.tally()['missing'],list(ROLES[:3]))
        self.assertFalse(self.q.pending)

    def test_abstain(self):
        self.assertNotIn('scan_id',self.complete('WAIT'))
        self.assertEqual(entries(self.q)[0]['event'],'VOTE WAIT')
        self.assertFalse(self.q.scans)

    def test_disagree(self):
        self.assertEqual(self.complete('SELL')['status'],'WAIT')
        self.assertRaises(TradeError,self.tally)

    def test_ttl_and_replay(self):
        self.g.call('legends_scan',dict(asset='BTC'))
        self.assertRaises(TradeError,self.vote,'simons')
        self.mid=self.g.ballot.meeting
        self.g.ballot.until=0
        self.assertRaises(TradeError,self.vote,'simons')
        self.assertRaises(TradeError,self.tally)

    def test_price_changed(self):
        self.api.tick.ask+=3
        self.api.tick.bid+=3
        self.assertRaisesRegex(TradeError,'偏離',self.complete)
        self.assertFalse(self.q.pending)

    def test_anchor(self):
        self.api.tick.ask+=1
        self.api.tick.bid+=1
        args=self.proposal(self.complete())
        self.api.tick.ask+=2
        self.api.tick.bid+=2
        self.assertRaisesRegex(TradeError,'偏離',self.g.call,'legends_preview',args)

    def test_receipt(self):
        args=self.proposal(self.complete())
        self.assertRaises(TradeError,self.g.call,'legends_preview',dict(args,side='SELL'))
        self.g.call('legends_preview',args)
        self.assertFalse(self.api.sent)
        view=self.q.refresh()
        self.assertEqual(self.q.pending[2]<=self.g.ballot.until,True)
        self.api.result.volume=view.ticket['volume']
        self.api.result.price=view.price
        self.q.approve_here(view)
        log=entries(self.q)
        self.assertEqual(log[0]['state'],'DONE')
        self.assertEqual(len(log[0]['seats']),4)
        self.assertNotIn('123456',str(log))
        self.assertNotIn(self.mid,str(log))
        self.assertRaises(TradeError,self.g.call,'legends_preview',args)
        self.assertEqual(len(self.api.sent),1)

    def test_cancel(self):
        args=self.proposal(self.complete())
        self.g.call('legends_preview',args)
        self.q.cancel()
        self.assertEqual(entries(self.q)[0]['event'],'CANCEL')
        self.assertRaises(TradeError,self.g.call,'legends_preview',args)
        self.assertFalse(self.api.sent)

    def test_expiry_after_preview(self):
        self.g.call('legends_preview',self.proposal(self.complete()))
        self.g.ballot.until=0
        self.assertRaises(TradeError,self.q.approve_here,self.q.pending[0])
        self.assertFalse(self.api.sent)

    def test_readiness(self):
        self.vote('dalio')
        info=readiness.session(self.g)
        self.assertIn('dalio',info)
        self.assertNotIn('123456',info)
        self.assertNotIn('x'*43,info)
        self.assertEqual(self.mid,self.g.ballot.meeting)
        self.api.tick.time-=61089
        self.api.tick.time_msc=self.api.tick.time*1000
        self.assertIn('Q01',readiness.session(self.g))
        self.assertFalse(self.api.sent)

    def test_disk_problem(self):
        with patch('review_log.write',side_effect=OSError):
            self.complete()
        self.assertIn('寫入失敗',readiness.session(self.g))
        self.assertFalse(self.api.sent)
