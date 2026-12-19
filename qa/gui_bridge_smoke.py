"""Actual GUI + HTTP relay, FakeMT5 only. No real trades or external network."""
from pathlib import Path
import json, secrets, sys, tempfile, threading, time, unittest
from unittest.mock import patch
import gc
import tkinter as tk
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'mt5'),str(ROOT/'bridge'),str(ROOT/'qa')]
from test_trade import FakeMT5
from trade_core import make_ticket, utc_now
from relay import Store, Server
from client import Client
import TradeDesk as deskmod
import bridge_panel

class GUIBridge(unittest.TestCase):
    def setUp(self):
        gc.collect()  # collect previous Tk widgets on the UI thread
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name)
        self.root=tk.Tk(); self.addCleanup(self.destroy)
        self.api=FakeMT5(); self.api.terminal.path=str(self.path); self.exe=self.path/'terminal64.exe'; self.exe.touch(); self.refresh_tick()
        self.state=patch.object(deskmod,'STATE_DIR',self.path/'local'); self.state.start(); self.addCleanup(self.state.stop)
        self.ui=deskmod.Desk(self.root,self.api); self.ui.path.set(str(self.exe)); self.ui.connect(); self.root.update()
        self.token=secrets.token_urlsafe(32); self.desk_token=secrets.token_urlsafe(32); self.server=Server(('127.0.0.1',0),Store(self.path/'relay.sqlite3','XAUUSD'),self.token,self.desk_token)
        self.thread=threading.Thread(target=lambda:self.server.serve_forever(poll_interval=.01),daemon=True); self.thread.start(); self.addCleanup(self.close_server)
        self.base='http://127.0.0.1:'+str(self.server.server_port); self.client=Client(self.base,self.token); self.panel=self.ui.bridge; self.panel.open(); self.panel.url.set(self.base); self.panel.token.set(self.desk_token)
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True): self.panel.start()
        self.wait(lambda:not self.panel.busy and self.client.call('GET','/v1/status')['usable_quote']); self.client.pairing_id=self.panel.client.pairing_id; self.assertEqual(self.api.sent,[])
    def destroy(self):
        try: self.ui.close()
        except (AttributeError,tk.TclError):
            try: self.root.destroy()
            except tk.TclError: pass
    def close_server(self):
        if hasattr(self,'panel'): self.panel.stop()
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2)
    def refresh_tick(self):
        t=utc_now(); self.api.tick.time_msc=int(t.timestamp()*1000); self.api.tick.time=int(t.timestamp())
    def wait(self,predicate):
        until=time.monotonic()+4
        while time.monotonic()<until:
            self.root.update()
            if predicate(): return
            time.sleep(.03)
        self.fail('GUI/HTTP cycle timed out')
    def sync(self):
        self.wait(lambda:not self.panel.busy); self.refresh_tick()
        if self.panel.timer is not None: self.root.after_cancel(self.panel.timer); self.panel.timer=None
        self.panel.cycle(); self.wait(lambda:not self.panel.busy)
    def draft(self):
        t=make_ticket('XAUUSD','BUY',.01,2290,2320,2300.2); self.client.call('POST','/v1/proposals',t); self.sync(); self.assertEqual(self.panel.pending,t); self.assertFalse(self.api.sent); return t
    def state_of(self,t): return self.client.call('GET','/v1/proposals/'+t['proposal_id'])['state']
    def test_end_to_end_ui_preview_approve_receipt(self):
        t=self.draft()
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True): self.panel.load()
        self.assertEqual(json.loads(self.ui.ticket.get('1.0','end-1c')),t); self.assertFalse(self.api.sent)
        self.refresh_tick(); self.ui.preview_clicked(); self.assertIsNotNone(self.ui.p); self.assertFalse(self.api.sent); self.ui.confirm.set('DEMO 123456')
        with patch.object(deskmod.messagebox,'askyesno',return_value=True),patch.object(deskmod.messagebox,'showinfo'),patch.object(deskmod.messagebox,'showerror') as e:
            self.ui.send_clicked(); e.assert_not_called()
        self.assertEqual(len(self.api.sent),1); self.sync(); self.assertEqual(self.state_of(t),'DONE'); self.assertEqual(len(self.api.sent),1)
    def test_decline_and_no_trade(self):
        t=self.draft()
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True): self.panel.load(); self.panel.decline()
        self.sync(); self.assertEqual(self.state_of(t),'DECLINED'); self.assertFalse(self.api.sent); self.assertIsNone(self.panel.pending)
        self.ui.put_ticket(t)
        with patch.object(deskmod.messagebox,'showerror') as e: self.ui.preview_clicked(); e.assert_called_once()
        self.assertFalse(self.api.sent)
    def test_real_account_switch_stops_sync(self):
        self.api.account.trade_mode=2; self.sync(); self.assertFalse(self.panel.running); self.assertFalse(self.api.sent)
if __name__=='__main__': unittest.main(verbosity=2)
