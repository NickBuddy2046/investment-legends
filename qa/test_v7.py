"""v7 improvements: real HTTP/TLS loopback + simulated broker, no external trades."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from datetime import timedelta
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bridge'),str(ROOT/'mt5'),str(ROOT)]
from managed import ManagedRelay, load_config, validate_config, QuickTunnel, verify_origin
from relay import Store, Server, TradeError
from client import Client, BridgeError, doctor, begin_pairing
from trade_core import make_ticket, utc_now
from snapshot import export_market
from test_trade import FakeMT5
from discovery import visible_gold_symbols
import install
spec=importlib.util.spec_from_file_location('publisher_v7',ROOT/'github/publish.py'); publisher=importlib.util.module_from_spec(spec); spec.loader.exec_module(publisher)


class ManagedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)
    def relay(self,port=0):
        r=ManagedRelay(self.path,port); self.addCleanup(r.stop); return r
    def fresh(self):
        api=FakeMT5(); now=utc_now(); api.tick.time=int(now.timestamp()); api.tick.time_msc=int(now.timestamp()*1000)
        return api,now,export_market(api,'XAUUSD',now)
    def publish(self,r):
        api,now,snap=self.fresh(); desk=Client(r.url,r.config['desk_token']); r.test_pairing=begin_pairing(desk,'XAUUSD'); desk.call('POST','/v1/desk/snapshot',snap); return api,now
    def test_new_config(self):
        d=load_config(self.path,'XAUUSD'); self.assertEqual(len({d[k] for k in ('ai_token','desk_token','research_token')}),3); self.assertEqual(d,load_config(self.path,'XAUUSD'))
    def test_v6_config_migration(self):
        d={'symbol':'XAUUSD','ai_token':secrets.token_urlsafe(32),'desk_token':secrets.token_urlsafe(32)}; (self.path/'private-config.json').write_text(json.dumps(d)); n=load_config(self.path,'XAUUSD'); self.assertTrue(all(n[k]==d[k] for k in d)); self.assertEqual(n,load_config(self.path,'XAUUSD'))
    def test_wrong_symbol_preserves_config(self):
        d=load_config(self.path,'XAUUSD'); p=self.path/'private-config.json'; old=p.read_bytes()
        with self.assertRaises(TradeError): load_config(self.path,'XAUUSD.r')
        self.assertEqual(p.read_bytes(),old)
    def test_duplicate_token_refused(self):
        d=load_config(self.path,'XAUUSD'); d['research_token']=d['ai_token']
        with self.assertRaises(TradeError): validate_config(d,'XAUUSD')
    def test_managed_start_stop(self):
        r=self.relay(); r.start('XAUUSD'); self.assertTrue(r.url.startswith('http://127.0.0.1:')); c=Client(r.url,r.config['research_token']); self.assertEqual(doctor(c)['state'],'DESK_OFFLINE'); self.publish(r); self.assertEqual(doctor(c)['state'],'MARKET_READY'); r.stop(); self.assertEqual(doctor(c)['state'],'RELAY_UNAVAILABLE')
    def test_read_scope_server(self):
        r=self.relay(); r.start('XAUUSD'); api,now=self.publish(r); c=Client(r.url,r.config['research_token']); t=make_ticket('XAUUSD','BUY',.01,2290,2320,2300.2,now)
        for method,path,data in [('POST','/v1/proposals',t),('GET','/v1/proposals/'+t['proposal_id'],None),('GET','/v1/desk/inbox',None),('POST','/v1/desk/snapshot',{}),('POST','/v1/execute',t)]:
            with self.subTest(path=path),self.assertRaisesRegex(BridgeError,'HTTP 403'): c.call(method,path,data)
        self.assertFalse(api.sent)
    def test_independent_research_roles(self):
        r=self.relay(); r.start('XAUUSD'); self.publish(r)
        for role in ('legends-buffett','legends-livermore','legends-dalio','legends-simons'):
            exe=ROOT/'skills'/role/'scripts/market_client.py'; env={**os.environ,'LEGENDS_BRIDGE_URL':r.url,'LEGENDS_RESEARCH_TOKEN':r.config['research_token'],'LEGENDS_AI_TOKEN':r.config['ai_token']}
            with self.subTest(role=role):
                res=subprocess.run([sys.executable,str(exe),'doctor'],env=env,capture_output=True,text=True); self.assertEqual(res.returncode,0,res.stderr); self.assertEqual(json.loads(res.stdout)['state'],'MARKET_READY'); self.assertNotIn(r.config['research_token'],res.stdout+res.stderr)
                res=subprocess.run([sys.executable,str(exe),'market'],env=env,capture_output=True,text=True); self.assertEqual(res.returncode,0); self.assertEqual(json.loads(res.stdout)['snapshot']['symbol'],'XAUUSD')
                res=subprocess.run([sys.executable,str(exe),'draft'],env=env,capture_output=True,text=True); self.assertNotEqual(res.returncode,0)
    def test_no_specialist_fallback_to_draft_token(self):
        r=self.relay(); r.start('XAUUSD'); self.publish(r); exe=ROOT/'skills/legends-buffett/scripts/market_client.py'; env={**os.environ,'LEGENDS_BRIDGE_URL':r.url,'LEGENDS_RESEARCH_TOKEN':'','LEGENDS_AI_TOKEN':r.config['ai_token']}; p=subprocess.run([sys.executable,str(exe),'doctor'],env=env,capture_output=True,text=True); self.assertEqual(p.returncode,2); self.assertEqual(json.loads(p.stdout)['state'],'CONFIG_OR_RESPONSE_ERROR')
    def test_doctor_stale(self):
        r=self.relay(); r.start('XAUUSD'); api,now,snap=self.fresh(); api.tick.time_msc-=60000; api.tick.time-=60; snap=export_market(api,'XAUUSD',now); desk=Client(r.url,r.config['desk_token']); begin_pairing(desk,'XAUUSD'); desk.call('POST','/v1/desk/snapshot',snap); self.assertEqual(doctor(Client(r.url,r.config['research_token']))['state'],'STALE_QUOTE')
    def test_doctor_auth_failure(self):
        r=self.relay(); r.start('XAUUSD'); report=doctor(Client(r.url,secrets.token_urlsafe(32))); self.assertEqual(report['state'],'AUTH_FAILED'); self.assertEqual(report['http_status'],401)
    def test_relay_restart_preserves_history_but_invalidates_draft(self):
        r=self.relay(); r.start('XAUUSD'); _,now=self.publish(r); t=make_ticket('XAUUSD','BUY',.01,2290,2320,2300.2,now); Client(r.url,r.config['ai_token'],r.test_pairing).call('POST','/v1/proposals',t); cfg=dict(r.config); r.stop(); r.start('XAUUSD'); self.assertEqual(r.config,cfg); self.assertEqual(doctor(Client(r.url,cfg['research_token']))['state'],'DESK_OFFLINE'); history=Client(r.url,cfg['ai_token']).call('GET','/v1/proposals/'+t['proposal_id']); self.assertEqual(history['ticket'],t); self.assertEqual(history['state'],'PAIRING_ENDED_NO_RECEIPT')
    def test_rotate_keeps_ledger_and_invalidates_old_token(self):
        r=self.relay(); r.start('XAUUSD'); _,now=self.publish(r); t=make_ticket('XAUUSD','BUY',.01,2290,2320,2300.2,now); old=dict(r.config); Client(r.url,old['ai_token'],r.test_pairing).call('POST','/v1/proposals',t)
        with self.assertRaises(TradeError): r.rotate('XAUUSD')
        r.stop(); r.rotate('XAUUSD'); r.start('XAUUSD'); self.assertNotEqual(r.config['ai_token'],old['ai_token']); self.assertEqual(doctor(Client(r.url,old['research_token']))['state'],'AUTH_FAILED'); self.assertEqual(Client(r.url,r.config['ai_token']).call('GET','/v1/proposals/'+t['proposal_id'])['ticket'],t)
    def test_port_conflict_fails_closed(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); s.listen(); r=self.relay(s.getsockname()[1]);
            with self.assertRaises(OSError): r.start('XAUUSD')
            self.assertIsNone(r.server)
    def test_visible_gold_candidates(self):
        api=SimpleNamespace(symbols_get=lambda:[SimpleNamespace(name='XAUUSD.r',visible=True),SimpleNamespace(name='GOLD',visible=True),SimpleNamespace(name='GOLD.m',visible=False),SimpleNamespace(name='EURUSD',visible=True)]); self.assertEqual(visible_gold_symbols(api),['GOLD','XAUUSD.r'])
    def test_remote_plain_http_rejected(self):
        r=self.relay(); r.start('XAUUSD');
        with self.assertRaisesRegex(BridgeError,'HTTPS'): verify_origin(r.url,r.server.instance_id,r.config['research_token'],'XAUUSD')
    @unittest.skipIf(os.name=='nt','POSIX executable fixture only')
    def test_quick_tunnel_process_lifecycle(self):
        p=self.path/'cloudflared'; p.write_text('#!'+sys.executable+'\nimport time\nprint("| https://test-pair.trycloudflare.com |", flush=True)\ntime.sleep(30)\n'); p.chmod(0o755); q=QuickTunnel(exe=p); self.addCleanup(q.stop); q.start('http://127.0.0.1:8765'); proc=q.process; self.assertEqual(q.wait_url(3),'https://test-pair.trycloudflare.com'); q.stop(); self.assertIsNotNone(proc.poll())
    @unittest.skipIf(os.name=='nt','POSIX executable fixture only')
    def test_quick_tunnel_rejects_lookalike(self):
        p=self.path/'cloudflared'; p.write_text('#!'+sys.executable+'\nprint("https://bad.trycloudflare.com.evil.example", flush=True)\n'); p.chmod(0o755); q=QuickTunnel(exe=p); self.addCleanup(q.stop); q.start('http://127.0.0.1:8765');
        with self.assertRaises(BridgeError): q.wait_url(3)


@unittest.skipUnless(shutil.which('openssl'),'openssl needed for local TLS fixture')
class TLSProofTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); p=Path(self.tmp.name); self.cert=p/'cert.pem'; key=p/'test.key'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',str(key),'-out',str(self.cert),'-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost,IP:127.0.0.1','-addext','basicConstraints=critical,CA:TRUE'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.token=secrets.token_urlsafe(32); self.store=Store(p/'state.sqlite3','XAUUSD'); self.server=Server(('127.0.0.1',0),self.store,secrets.token_urlsafe(32),secrets.token_urlsafe(32),self.token)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.load_cert_chain(self.cert,key); self.server.socket=ctx.wrap_socket(self.server.socket,server_side=True); self.thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.05},daemon=True); self.thread.start(); self.addCleanup(self.stop); self.url='https://localhost:'+str(self.server.server_port)
    def stop(self): self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2)
    def test_tls_success(self):
        with patch.dict(os.environ,{'SSL_CERT_FILE':str(self.cert)}): self.assertEqual(verify_origin(self.url,self.server.instance_id,self.token,'XAUUSD'),self.url)
    def test_wrong_instance_does_not_send_auth(self):
        with patch.dict(os.environ,{'SSL_CERT_FILE':str(self.cert)}),patch.object(self.server,'allowed',wraps=self.server.allowed) as allowed:
            with self.assertRaisesRegex(BridgeError,'does not point'): verify_origin(self.url,'different',self.token,'XAUUSD')
            allowed.assert_not_called()
    def test_untrusted_cert_blocked(self):
        with self.assertRaises(BridgeError): verify_origin(self.url,self.server.instance_id,self.token,'XAUUSD')


class ReleaseTests(unittest.TestCase):
    def setUp(self): self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.p=Path(self.tmp.name)
    def sample(self):
        root=self.p/'source'; root.mkdir(); names=['README.md','install.py','bridge/relay.py']
        for n in names:
            f=root/n; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(n+'\n')
        (root/'SHA256SUMS.txt').write_text(''.join(hashlib.sha256((root/n).read_bytes()).hexdigest()+'  '+n+'\n' for n in names)); return root
    def test_reproducible_zip(self):
        root=self.sample(); a=self.p/'a.zip'; b=self.p/'b.zip'; h=publisher.build(root,self.p/'s1',a); h2=publisher.build(root,self.p/'s2',b); self.assertEqual(h,h2); self.assertEqual(a.read_bytes(),b.read_bytes())
    @unittest.skipUnless(shutil.which('git'),'git needed for checkout fixture')
    def test_update_accepts_only_exact_tracked_content(self):
        r=self.sample(); h=publisher.sha256(r/'SHA256SUMS.txt'); subprocess.run(['git','init','-q','-b','main',str(r)],check=True); subprocess.run(['git','add','--all'],cwd=r,check=True); subprocess.run(['git','-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','test'],cwd=r,check=True)
        self.assertEqual(len(publisher.verify_existing_checkout(r,h)),4)
        with self.assertRaises(ValueError): publisher.verify_existing_checkout(r,'0'*64)
        (r/'README.md').write_text('modified')
        with self.assertRaises(ValueError): publisher.verify_existing_checkout(r,h)
    def test_v6_upgrade_backup(self):
        dest=self.p/'skills/legends-council'; dest.mkdir(parents=True); (dest/'SKILL.md').write_text('old'); old=install.files_hash(dest); src=ROOT/'skills/legends-council'; expected=install.files_hash(src)
        self.assertIn('v6 backup',install.install_one(src,dest,expected,upgrade_candidates={'v6':old})); self.assertTrue(any((self.p/'investment-legends-v6-backups').rglob('SKILL.md')))
    def test_prior_manifest_anchor(self): self.assertEqual(publisher.sha256(ROOT/'github/v6-package-SHA256SUMS.txt'),publisher.PREVIOUS_MANIFEST_SHA)
    def test_package_refuses_secret_path(self):
        r=self.sample(); f=r/'private-config.json'; f.write_text('{}'); p=r/'SHA256SUMS.txt'; p.write_text(p.read_text()+publisher.sha256(f)+'  private-config.json\n');
        with self.assertRaises(ValueError): publisher.verified_paths(r)
