"""Offline integration: real Windows Tk + Waitress + AI client + FakeMT5 only."""
import json, os, re, sys, time, unittest, urllib.parse, urllib.request, subprocess
from unittest.mock import patch
from pathlib import Path
import gui_smoke
from link_panel import Panel, local_pair
from link_gateway import LOCAL

class LinkGUI(unittest.TestCase):
    setUp=gui_smoke.GUISmoke.setUp
    def test_local_demo(self): self.exercise('DEMO')
    def test_local_live_simulated(self): self.exercise('LIVE')
    def exercise(self,mode):
        profile=patch.dict(os.environ,{'LOCALAPPDATA':str(self.dir)})
        profile.start(); self.addCleanup(profile.stop)
        self.api.ACCOUNT_TRADE_MODE_REAL=2
        if mode=='LIVE': self.api.account.trade_mode=2
        self.root.withdraw()
        self.api.terminal.data_path=str(self.dir)
        p=Panel(self.ui); self.addCleanup(p.close)
        p.w.withdraw()
        self.assertEqual(p.kind.get(),'local'); self.assertFalse(p.live.get())
        self.assertFalse(p.auto_rows[1].winfo_manager())
        with patch('link_panel.simpledialog.askstring',return_value=mode+' 123456'),patch('link_panel.messagebox.showerror',side_effect=AssertionError),patch('link_panel.messagebox.showwarning',side_effect=AssertionError):
            if mode=='LIVE': p.live.set(True)
            self.assertFalse(p.council.get())
            p.council.set(True)
            p.start()
            until=time.monotonic()+6
            while p.busy and time.monotonic()<until:
                self.root.update(); time.sleep(.02)
            self.assertTrue(p.session.enabled)
        url,token,pw=[v.get() for v in p.values]
        self.assertEqual(url,LOCAL); self.assertFalse(token)
        self.assertRegex(pw,r'^[0-9]{8}$')
        self.assertEqual(local_pair.load(),(p.session.id,p.session.token))
        self.assertNotIn(p.session.token.encode(),local_pair.record().read_bytes())
        client=Path(__file__).resolve().parents[1]/'skills/legends-execution/scripts/link_client.py'
        def cli(*args):
            env=dict(os.environ,LEGENDS_LINK_URL='https://unused.example.org',LEGENDS_DRAFT_TOKEN='unused')
            r=subprocess.run([sys.executable,str(client),*args],env=env,capture_output=True,text=True,timeout=10)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr); return json.loads(r.stdout)
        quote=cli('quote')
        self.assertEqual(quote['mode'],mode)
        self.assertTrue(cli('inspect')['council'])
        plan=cli('plan','--session',quote['session'],'--mode',mode,'--symbol','XAUUSD','--side','BUY','--sl','2290','--rr','3')
        self.assertEqual(plan['estimate']['tp'],2330.8)
        self.assertEqual(plan['estimate']['volume'],.01)
        p.cancel_pending()
        self.assertEqual(cli('receipt',plan['proposal_id'])['state'],'CANCELLED')
        self.assertFalse(self.api.sent)
        draft=cli('draft','--session',quote['session'],'--mode',mode,'--symbol','XAUUSD','--side','BUY','--volume','.01','--sl','2290','--tp','2320','--reference-price',str(quote['ask']))
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def visit(data=None):
            req=urllib.request.Request(draft['confirm_url'],data=urllib.parse.urlencode(data).encode() if data else None,headers={'Origin':url})
            with opener.open(req,timeout=5) as r: return r.read().decode()
        with patch('link_panel.webbrowser.open') as op:
            p.open_review()
            op.assert_called_once_with(draft['confirm_url'])
        with self.assertRaises(urllib.error.HTTPError):
            req=urllib.request.Request(LOCAL+'/health',headers={'X-Forwarded-For':'192.168.1.2'})
            opener.open(req,timeout=3)
        self.assertIn('password',visit()); page=visit({'password':pw})
        self.assertIn('123456',page); self.assertFalse(self.api.sent)
        self.assertEqual(cli('receipt',draft['proposal_id'])['state'],'PENDING')
        nonce=re.search('name="nonce" value="([^"]+)"',page)[1]
        self.assertIn('DONE',visit({'nonce':nonce,'action':'approve-'+mode}))
        self.assertEqual(cli('receipt',draft['proposal_id'])['state'],'DONE')
        self.assertEqual(len(self.api.sent),1)
        p.shutdown()
        self.assertFalse(local_pair.record().exists())
        self.assertEqual(subprocess.run([sys.executable,str(client),'quote'],capture_output=True,timeout=6).returncode,2)
if __name__=='__main__': unittest.main()
