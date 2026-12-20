"""Windows Tk + loopback plugin + fake MT5 end-to-end."""
import os
import json
import time
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import gui_smoke
from quick_panel import QuickPanel
from quick_mcp import credential, local_pair
from test_quick import broker
import test_council_plan as fixtures


class QuickUI(unittest.TestCase):
    setUp=gui_smoke.GUISmoke.setUp

    def test_desktop(self):
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.dir)}):
            self.api.terminal.data_path=str(self.dir)
            self.j=self.ui.journal
            fixtures.CouncilTests.btc(self)
            broker(self.api)
            self.ui.limits['max_spread_price'].set('2')
            p=QuickPanel(self.ui)
            self.addCleanup(p.close)
            p.asset.set('BTC')
            p.scan()
            self.assertEqual(p.combo.current(),0,p.status.get())
            p.plugin.set(True)
            with patch('quick_panel.simpledialog.askstring',return_value='DEMO 123456'):
                p.start()
            self.assertIsNotNone(p.gateway,p.status.get())
            self.assertNotIn(credential().encode(),local_pair.record().with_name('quick-preview.dpapi').read_bytes())
            src=Path(__file__).resolve().parents[1]/'skills/legends-execution/scripts/quick_client.py'
            def call(*params):
                res=subprocess.run([sys.executable,str(src),*params],capture_output=True,timeout=12)
                self.assertEqual(res.returncode,0,res.stdout+res.stderr)
                return json.loads(res.stdout)
            scan=call('scan','--asset','BTC')
            reply=call('preview','--mode','DEMO','--scan-id',scan['scan_id'],'--symbol','BITCOIN','--side','BUY',
                       '--method','swing','--rr','2','--risk-share','0.5')
            self.assertFalse(reply['submitted'])
            time.sleep(.25)
            self.root.update()
            self.assertIn('BITCOIN',p.detail.get())
            self.assertFalse(self.api.sent)
            p.refresh()
            self.assertFalse(self.api.sent)
            p.cancel()
            self.assertIsNone(p.view)
            p.manual('SELL')
            self.assertIsNotNone(p.view,p.status.get())
            time.sleep(1.1)
            self.root.update()
            p.send.invoke()
            p.send.invoke()
            self.assertEqual(len(self.api.sent),1,p.detail.get())
            self.assertIn('DONE',p.detail.get())


if __name__=='__main__':
    unittest.main()

