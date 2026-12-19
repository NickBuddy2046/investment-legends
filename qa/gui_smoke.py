"""UI integration smoke on a mocked broker. Never imports or calls MetaTrader5."""
from pathlib import Path
import os, sys, tempfile, json, unittest
from unittest.mock import patch
import gc
import tkinter as tk
ROOT=Path(__file__).resolve().parent.parent
sys.path[:0]=[str(ROOT/'mt5'),str(ROOT/'qa')]
from test_trade import FakeMT5
import TradeDesk as deskmod
from trade_core import make_ticket,utc_now

class GUISmoke(unittest.TestCase):
    def setUp(self):
        gc.collect()  # collect previous Tk widgets on the UI thread
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.dir=Path(self.tmp.name); self.root=tk.Tk(); self.addCleanup(self.root.destroy)
        self.api=FakeMT5(); t=utc_now(); self.api.tick.time_msc=int(t.timestamp()*1000); self.api.tick.time=int(t.timestamp())
        self.api.terminal.path=str(self.dir); self.exe=self.dir/'terminal64.exe'; self.exe.touch()
        self.statepatch=patch.object(deskmod,'STATE_DIR',self.dir/'state'); self.statepatch.start(); self.addCleanup(self.statepatch.stop)
        self.ui=deskmod.Desk(self.root,self.api); self.root.update(); self.ui.path.set(str(self.exe)); self.ui.connect(); self.root.update()
    def prepare(self):
        self.ui.put_ticket(make_ticket('XAUUSD','BUY',.01,2290.,2320.,2300.2)); self.ui.preview_clicked(); self.root.update()
    def test_preview_requires_confirmation_and_cancel_no_send(self):
        self.prepare(); self.assertIsNotNone(self.ui.p); self.assertEqual(str(self.ui.send_button.cget('state')),'normal'); self.assertFalse(self.api.sent)
        self.ui.confirm.set('DEMO 123456')
        with patch.object(deskmod.messagebox,'askyesno',return_value=False): self.ui.send_clicked()
        self.assertFalse(self.api.sent); self.assertIsNone(self.ui.p)
    def test_ui_send_fake_broker(self):
        self.prepare(); self.ui.confirm.set('DEMO 123456')
        with patch.object(deskmod.messagebox,'askyesno',return_value=True),patch.object(deskmod.messagebox,'showinfo'),patch.object(deskmod.messagebox,'showerror') as error:
            self.ui.send_clicked(); error.assert_not_called()
        self.assertEqual(len(self.api.sent),1); self.assertIn('DONE',self.ui.output.get('1.0','end')); self.assertIsNone(self.ui.p)
    def test_ui_real_account_no_preview(self):
        self.api.account.trade_mode=2
        with patch.object(deskmod.messagebox,'showerror') as error:
            self.prepare(); error.assert_called_once()
        self.assertFalse(self.api.sent); self.assertIsNone(self.ui.p)
    def test_ui_changed_ticket_no_send(self):
        self.prepare(); self.ui.confirm.set('DEMO 123456'); text=json.loads(self.ui.ticket.get('1.0','end-1c')); text['tp']=2330.; self.ui.ticket.delete('1.0','end'); self.ui.ticket.insert('1.0',json.dumps(text))
        with patch.object(deskmod.messagebox,'showerror') as error,patch.object(deskmod.messagebox,'askyesno') as ask:
            self.ui.send_clicked(); error.assert_called_once(); ask.assert_not_called()
        self.assertFalse(self.api.sent)
    def test_ui_snapshot_export(self):
        p=self.dir/'market.json'
        with patch.object(deskmod.filedialog,'asksaveasfilename',return_value=str(p)),patch.object(deskmod.messagebox,'showerror') as error:
            self.ui.snapshot_clicked(); error.assert_not_called()
        data=json.loads(p.read_text()); self.assertNotIn('server',data); self.assertEqual(len(data['bars']),4); self.assertFalse(self.api.sent)
    def test_window_layout_initial(self):
        self.root.update_idletasks(); self.root.update(); self.assertGreaterEqual(self.root.winfo_width(),870); self.assertTrue(self.ui.send_button.winfo_ismapped()); self.assertTrue(self.ui.output.winfo_ismapped()); self.assertTrue(self.ui.ticket.winfo_ismapped())

if __name__=='__main__': unittest.main(verbosity=2)
