import io, json, re, sys, tempfile, unittest, uuid, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode
from test_trade import FakeMT5
from link_gateway import Session, bind, LOCAL, TUNNEL, check_origin
from trade_core import Journal, TradeError, Limits, utc_now, validate_ticket

class Links(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.j=Journal(Path(self.temp.name)/'ledger.sqlite3')
        self.api=FakeMT5(); self.api.ACCOUNT_TRADE_MODE_REAL=2
        self.api.terminal.data_path='local'
        self.api.tick.time_msc=int(utc_now().timestamp()*1000)
        self.setup_session()
    def setup_session(self,mode='DEMO'):
        self.api.account.trade_mode=2 if mode=='LIVE' else 0
        self.origin=LOCAL if mode=='DEMO' else 'https://desk.example.org'
        self.s=Session(self.api,bind(self.api,mode),Limits(),self.j,self.origin,mode+' 123456')
        self.s.enabled=True
        self.d=dict(symbol='XAUUSD',volume=.01,side='BUY',sl=2290,tp=2320,reference_price=2300.2,
            session=self.s.id,mode=mode,proposal_id=str(uuid.uuid4()))
    def call(self,path,data=None,auth=None,origin=None,host=None):
        web=path.startswith('/review/')
        raw=b'' if data is None else (urlencode(data).encode() if web else json.dumps(data).encode())
        e=dict(REMOTE_ADDR='127.0.0.1',PATH_INFO=path,HTTP_HOST=host or self.origin.split('//')[1],REQUEST_METHOD='GET' if data is None else 'POST',
               CONTENT_TYPE='application/x-www-form-urlencoded' if web else 'application/json',CONTENT_LENGTH=str(len(raw)),
               HTTP_ORIGIN=origin or self.origin)
        e['wsgi.input']=io.BytesIO(raw)
        if auth is not None or not web: e['HTTP_AUTHORIZATION']='Bearer '+(self.s.token if auth is None else auth)
        out=[]; result=b''.join(self.s(e,lambda code,h:out.append(code))).decode()
        return int(out[0][:3]),result if web else json.loads(result)
    def draft(self):
        status,r=self.call('/api/draft',self.d); self.assertEqual(status,200,r)
        self.path=r['confirm_url'][len(self.origin):]
        return r
    def unlock(self):
        status,r=self.call(self.path,dict(password=self.s.password))
        self.assertEqual(status,200,r)
        self.assertIn('123456',r)
        self.confirm=dict(nonce=re.search('name="nonce" value="([^"]+)"',r)[1],action='approve-'+self.s.mode)
    def receipt(self):
        return self.call('/api/receipt/'+self.d['proposal_id'])[1]
    def prepare(self):
        self.draft(); self.unlock()
    def test_quote_redacted(self):
        status,r=self.call('/api/quote'); self.assertEqual(status,200)
        self.assertEqual(r['mode'],'DEMO'); self.assertNotIn('123456',str(r))
        self.assertEqual(self.call('/api/market')[0],200)
    def test_local_live_end_to_end_mock(self):
        self.setup_session('LIVE')
        self.origin=LOCAL
        self.s=Session(self.api,self.s.b,Limits(),self.j,LOCAL,'LIVE 123456')
        self.s.enabled=True; self.d['session']=self.s.id
        self.prepare()
        self.assertFalse(self.api.sent)
        self.assertEqual(self.call(self.path,self.confirm)[0],200)
        self.assertEqual(self.receipt()['state'],'DONE')
        self.assertEqual(self.call(self.path,self.confirm)[0],400)
        self.assertEqual(len(self.api.sent),1)
    def test_no_forwarded_or_non_loopback_clients(self):
        for k,v in [('REMOTE_ADDR','192.168.1.2'),('HTTP_FORWARDED','host=example.com'),('HTTP_X_FORWARDED_FOR','8.8.8.8'),('HTTP_CF_CONNECTING_IP','1.1.1.1')]:
            e={'REMOTE_ADDR':'127.0.0.1','HTTP_HOST':LOCAL.split('//')[1],'PATH_INFO':'/health','REQUEST_METHOD':'GET',k:v}
            with self.assertRaises(TradeError): self.s.route(e)
    def test_link_crawlers(self):
        r=self.draft(); self.assertNotIn(self.s.password,str(r))
        for _ in range(4):
            code,html=self.call(self.path); self.assertEqual(code,200)
            self.assertNotIn('123456',html); self.assertNotIn('nonce',html)
        self.assertEqual(self.receipt()['state'],'PENDING'); self.assertFalse(self.api.sent)
    def test_demo_buy(self):
        self.prepare(); self.assertFalse(self.api.sent)
        self.assertEqual(self.call(self.path,self.confirm)[0],200)
        self.assertEqual(self.receipt()['state'],'DONE'); self.assertEqual(len(self.api.sent),1)
        self.assertEqual(self.call(self.path,self.confirm)[0],400)
        self.assertEqual(self.call('/api/draft',self.d)[0],400)
        self.assertEqual(len(self.api.sent),1)
    def test_live_sell_simulation(self):
        self.setup_session('LIVE'); self.d.update(side='SELL',reference_price=2300,sl=2310,tp=2280)
        self.prepare(); self.assertFalse(self.api.sent)
        self.assertEqual(self.call(self.path,self.confirm)[0],200)
        self.assertEqual(self.api.sent[0]['type'],1); self.assertEqual(self.api.sent[0]['sl'],2310)
        self.assertEqual(self.receipt()['state'],'DONE')
    def test_live_separate_activation(self):
        self.setup_session('LIVE')
        with self.assertRaises(TradeError): Session(self.api,self.s.b,Limits(),self.j,self.origin,'DEMO 123456')
        with self.assertRaises(TradeError): bind(self.api,'DEMO')
        check_origin(LOCAL,'LIVE')
        for origin in [TUNNEL,'http://localhost:18766','http://192.168.1.2:18766','https://temp.trycloudflare.com','http://desk.example.org','https://x.com/a','https://a:b@x.com']:
            with self.assertRaises(TradeError): check_origin(origin,'LIVE')
        self.assertEqual(self.call('/api/draft',dict(self.d,mode='DEMO'))[0],400)
        self.assertFalse(self.api.sent)
    def test_legacy_rejects_live(self):
        self.setup_session('LIVE'); self.draft()
        with self.assertRaises(TradeError): validate_ticket(self.s.items[self.d['proposal_id']].ticket)
    def test_cancel(self):
        self.prepare(); self.call(self.path,dict(self.confirm,action='cancel'))
        self.assertEqual(self.receipt()['state'],'CANCELLED')
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
    def test_invalid_session_and_mode(self):
        for bad in [dict(session='x'),dict(mode='LIVE'),dict(symbol='GOLD'),dict(sl=0),dict(tp=1),dict(volume=.02),dict(approved=True),dict(risk_pct=2)]:
            self.assertEqual(self.call('/api/draft',dict(self.d,**bad))[0],400)
        self.assertFalse(self.api.sent)
    def test_ai_cannot_unlock_or_approve(self):
        self.draft()
        for data in [dict(password=self.s.token),dict(nonce='x',action='approve-DEMO')]:
            self.assertEqual(self.call(self.path,data)[0],400)
        self.assertEqual(self.call(self.path,dict(password=self.s.password),auth=self.s.token)[0],400)
        self.assertEqual(self.call('/api/approve',self.d)[0],400); self.assertFalse(self.api.sent)
    def test_password_lockout(self):
        self.draft()
        for _ in range(5): self.call(self.path,dict(password='wrong'))
        self.assertTrue(self.s.closed.is_set()); self.assertFalse(self.api.sent)
    def test_host_origin_token(self):
        self.assertEqual(self.call('/api/quote',auth='invalid')[0],400)
        self.assertEqual(self.call('/api/quote',host='attacker.example')[0],400)
        self.prepare()
        self.assertEqual(self.call(self.path,self.confirm,origin='https://other.example')[0],400)
        self.assertFalse(self.api.sent)
    def test_redisplay_revokes_old_nonce(self):
        self.prepare(); old=self.confirm; self.unlock()
        self.assertEqual(self.call(self.path,old)[0],400); self.assertFalse(self.api.sent)
    def test_expired(self):
        self.prepare(); self.s.items[self.d['proposal_id']].expires=0
        self.assertEqual(self.call(self.path,self.confirm)[0],400)
        self.assertEqual(self.receipt()['state'],'EXPIRED'); self.assertFalse(self.api.sent)
    def test_stale_preview(self):
        self.prepare(); self.s.items[self.d['proposal_id']].preview_until=0
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
    def test_mode_changed(self):
        self.prepare(); self.api.account.trade_mode=2
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
    def test_account_changed(self):
        self.setup_session('LIVE'); self.prepare(); self.api.account.login+=1
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
    def test_terminal_changed(self):
        self.prepare(); self.api.terminal.data_path+='x'
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
    def test_risk_change(self):
        self.prepare(); self.api.tick.ask+=1
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
        self.assertEqual(self.receipt()['state'],'BLOCKED')
    def test_concurrent(self):
        self.prepare()
        with ThreadPoolExecutor(3) as pool:
            codes=list(pool.map(lambda _:self.call(self.path,self.confirm)[0],range(3)))
        self.assertEqual(sorted(codes),[200,400,400]); self.assertEqual(len(self.api.sent),1)
    def test_unknown_no_retry(self):
        self.prepare(); self.api.result=None
        self.call(self.path,self.confirm)
        self.assertEqual(self.receipt()['state'],'UNKNOWN')
        self.call(self.path,self.confirm); self.assertEqual(len(self.api.sent),1)
        self.assertEqual(self.call('/api/draft',dict(self.d,proposal_id=str(uuid.uuid4())))[0],400)
    def test_kill(self):
        self.prepare(); self.s.stop()
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
    def test_live_fails_on_late_switch(self):
        self.setup_session('LIVE'); self.prepare(); reserve=self.j.reserve
        def change(p):
            reserve(p); self.api.account.server='Other'
        self.j.reserve=change
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
        self.assertEqual(self.j.lookup(self.d['proposal_id'])[0],'BLOCKED')
    def test_stop_during_check(self):
        self.prepare(); original=self.api.order_check
        def stop(r):
            self.s.stop(); return original(r)
        self.api.order_check=stop
        self.assertEqual(self.call(self.path,self.confirm)[0],400); self.assertFalse(self.api.sent)
