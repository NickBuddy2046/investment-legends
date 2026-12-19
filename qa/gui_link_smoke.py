"""Offline integration: real Windows Tk + Waitress + AI client + FakeMT5 only."""
import json, os, re, sys, time, unittest, urllib.parse, urllib.request, subprocess
from unittest.mock import patch
from pathlib import Path
import gui_smoke
from link_panel import Panel
from link_gateway import LOCAL

class LinkGUI(unittest.TestCase):
    setUp=gui_smoke.GUISmoke.setUp
    def test_local_link_flow(self):
        self.root.withdraw()
        self.api.terminal.data_path=str(self.dir)
        p=Panel(self.ui); self.addCleanup(p.close)
        p.w.withdraw(); p.kind.set('local')
        with patch('link_panel.simpledialog.askstring',return_value='DEMO 123456'),patch('link_panel.messagebox.showerror',side_effect=AssertionError),patch('link_panel.messagebox.showwarning',side_effect=AssertionError):
            p.start()
            until=time.monotonic()+6
            while p.busy and time.monotonic()<until:
                self.root.update(); time.sleep(.02)
            self.assertTrue(p.session.enabled)
        url,token,pw=[v.get() for v in p.values]
        self.assertEqual(url,LOCAL)
        client=Path(__file__).resolve().parents[1]/'skills/legends-execution/scripts/link_client.py'
        def cli(*args):
            env=dict(os.environ,LEGENDS_LINK_URL=url,LEGENDS_DRAFT_TOKEN=token)
            r=subprocess.run([sys.executable,str(client),*args],env=env,capture_output=True,text=True,timeout=10)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr); return json.loads(r.stdout)
        quote=cli('quote')
        draft=cli('draft','--session',quote['session'],'--mode','DEMO','--symbol','XAUUSD','--side','BUY','--volume','.01','--sl','2290','--tp','2320','--reference-price',str(quote['ask']))
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def visit(data=None):
            req=urllib.request.Request(draft['confirm_url'],data=urllib.parse.urlencode(data).encode() if data else None,headers={'Origin':url})
            with opener.open(req,timeout=5) as r: return r.read().decode()
        self.assertIn('password',visit()); page=visit({'password':pw})
        self.assertIn('123456',page); self.assertFalse(self.api.sent)
        self.assertEqual(cli('receipt',draft['proposal_id'])['state'],'PENDING')
        nonce=re.search('name="nonce" value="([^"]+)"',page)[1]
        self.assertIn('DONE',visit({'nonce':nonce,'action':'approve-DEMO'}))
        self.assertEqual(cli('receipt',draft['proposal_id'])['state'],'DONE')
        self.assertEqual(len(self.api.sent),1)
if __name__=='__main__': unittest.main()
