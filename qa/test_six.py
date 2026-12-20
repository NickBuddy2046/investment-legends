"""Six authenticated clients on loopback. All broker calls use test doubles."""
import http.client
import json
import threading
import unittest
from wsgiref.simple_server import make_server
import test_studio
from quick_mcp import Gateway, HOST, ROLES
from trade_core import TradeError


class Six(unittest.TestCase):
    def setUp(self):
        f=self.f=test_studio.Studio()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.keys=dict(f.keys,trader='t'*43,cio='c'*43)
        f.g=self.g=Gateway(f.q,self.keys['cio'],dict(f.keys,trader=self.keys['trader']))
        f.mid=self.g.call('legends_scan',dict(asset='BTC'))['meeting']

    def prepare(self,**changes):
        args=dict(meeting=self.f.mid,mode='DEMO',symbol='BITCOIN',side='BUY',method='swing',rr=3,risk_share=.5)
        return self.g.call('legends_prepare',dict(args,**changes),'trader')

    def test_loopback(self):
        with make_server('127.0.0.1',0,self.g) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                def rpc(seat,name=None,**args):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=4)
                    body=dict(jsonrpc='2.0',id=1,method='tools/call' if name else 'tools/list',
                              params=dict(name=name,arguments=args))
                    conn.request('POST','/mcp',json.dumps(body),{'Content-Type':'application/json',
                        'Host':HOST,'Authorization':'Bearer '+self.keys[seat]})
                    response=conn.getresponse()
                    raw=response.read()
                    conn.close()
                    self.assertEqual(response.status,200)
                    data=json.loads(raw)['result']
                    if not name: return [s['name'] for s in data['tools']]
                    self.assertFalse(data['isError'],data)
                    return json.loads(data['content'][0]['text'])
                for r in ROLES: self.assertEqual(rpc(r),['legends_vote'])
                self.assertEqual(rpc('cio'),['legends_scan','legends_tally'])
                self.assertEqual(rpc('trader'),['legends_prepare'])
                scan=rpc('cio','legends_scan',asset='BTC')
                mid=self.f.mid=scan['meeting']
                for r in ROLES:
                    self.assertEqual(rpc(r,'legends_vote',meeting=mid,symbol='BITCOIN',stance='BUY',
                        evidence='case '+r,risk='spread',unknown='data')['received'],r)
                result=rpc('cio','legends_tally',meeting=mid)
                self.assertNotIn('scan_id',result)
                self.assertEqual(result['meeting'],mid)
                preview=rpc('trader','legends_prepare',meeting=mid,symbol='BITCOIN',side='BUY',method='swing',
                            mode='DEMO',rr=3,risk_share=.5)
                self.assertEqual(preview['status'],'LOCAL_PREVIEW_ONLY')
                self.assertFalse(preview['submitted'])
                self.assertRaises(TradeError,self.prepare)
                self.assertTrue(self.f.q.pending)
                self.assertFalse(self.f.api.sent)
            finally:
                server.shutdown()
                thread.join()

    def test_roles(self):
        for r in [None,*ROLES,'trader']:
            for name in ['legends_preview','order_send','confirm','approve_here']:
                self.assertRaises(TradeError,self.g.call,name,{},r)
        self.assertRaises(TradeError,Gateway,self.f.q,self.keys['cio'],dict(self.f.keys,trader=self.keys['cio']))
        self.assertRaises(TradeError,self.prepare)
        self.f.vote('simons')
        self.assertEqual(self.f.tally()['status'],'INCOMPLETE')
        self.assertRaises(TradeError,self.prepare)

    def test_mismatch_and_expiry(self):
        self.f.complete()
        for args in [dict(side='SELL'),dict(mode='LIVE'),dict(symbol='BTCUSD'),dict(meeting='m'*24)]:
            self.assertRaises(TradeError,self.prepare,**args)
        self.g.ballot.until=0
        self.assertRaises(TradeError,self.prepare)
        self.assertFalse(self.f.q.pending)

    def test_split(self):
        self.assertEqual(self.f.complete('SELL')['status'],'WAIT')
        self.assertRaises(TradeError,self.prepare)
        self.assertFalse(self.f.api.sent)
