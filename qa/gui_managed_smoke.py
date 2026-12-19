"""GUI + embedded personal relay, simulated MT5. No external tunnel or broker."""
from pathlib import Path
import json, sys, tempfile, time, unittest
from unittest.mock import patch
import gc
import tkinter as tk
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'mt5'),str(ROOT/'bridge'),str(ROOT/'qa')]
from test_trade import FakeMT5
from trade_core import utc_now, make_ticket
from client import Client, doctor, BridgeError, begin_pairing
import TradeDesk as deskmod
import bridge_panel

class ManagedGUI(unittest.TestCase):
    def setUp(self):
        gc.collect()  # collect previous Tk widgets on the UI thread
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.path=Path(self.tmp.name); self.root=tk.Tk(); self.addCleanup(self.destroy)
        self.api=FakeMT5(); self.api.terminal.path=str(self.path); self.exe=self.path/'terminal64.exe'; self.exe.touch(); self.refresh()
        patcher=patch.object(deskmod,'STATE_DIR',self.path/'state'); patcher.start(); self.addCleanup(patcher.stop)
        self.desk=deskmod.Desk(self.root,self.api); self.desk.path.set(str(self.exe)); self.desk.connect(); self.root.update()
        self.panel=self.desk.bridge; self.panel.managed.port=0; self.panel.open(); self.root.update()
    def destroy(self):
        if hasattr(self,'desk'):
            try: self.desk.close()
            except tk.TclError: pass
    def refresh(self):
        t=utc_now(); self.api.tick.time_msc=int(t.timestamp()*1000); self.api.tick.time=int(t.timestamp())
    def wait(self,fn):
        until=time.monotonic()+5
        while time.monotonic()<until:
            self.root.update()
            if fn(): return
            time.sleep(.025)
        self.fail('GUI operation timed out')
    def start(self):
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True),patch.object(bridge_panel.messagebox,'showerror') as e:
            self.panel.start_managed(); e.assert_not_called()
        self.wait(lambda:not self.panel.busy); self.assertTrue(self.panel.running); cfg=self.panel.managed.config; self.assertIsNotNone(cfg); self.ai=Client(self.panel.managed.url,cfg['ai_token'],self.panel.client.pairing_id); self.read=Client(self.panel.managed.url,cfg['research_token']); self.assertEqual(doctor(self.read)['state'],'MARKET_READY')
    def sync(self):
        self.wait(lambda:not self.panel.busy); self.refresh()
        if self.panel.timer is not None: self.root.after_cancel(self.panel.timer); self.panel.timer=None
        self.panel.cycle(); self.wait(lambda:not self.panel.busy)
    def test_managed_approve_and_receipt(self):
        self.start(); self.assertEqual(self.panel.token.get(),''); t=make_ticket('XAUUSD','BUY',.01,2290.,2320.,2300.2); self.ai.call('POST','/v1/proposals',t); self.sync(); self.assertEqual(self.panel.pending,t); self.assertFalse(self.api.sent)
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True): self.panel.load()
        self.refresh(); self.desk.preview_clicked(); self.desk.confirm.set('DEMO 123456')
        with patch.object(deskmod.messagebox,'askyesno',return_value=True),patch.object(deskmod.messagebox,'showinfo'),patch.object(deskmod.messagebox,'showerror') as e:
            self.desk.send_clicked(); e.assert_not_called()
        self.sync(); self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['state'],'DONE'); self.assertEqual(len(self.api.sent),1)
    def test_start_cancel_no_relay(self):
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=False): self.panel.start_managed()
        self.assertFalse(self.panel.running); self.assertIsNone(self.panel.managed.server); self.assertFalse(self.api.sent)
    def test_non_demo_managed_refused(self):
        self.api.account.trade_mode=2
        with patch.object(bridge_panel.messagebox,'showerror') as e: self.panel.start_managed(); e.assert_called_once()
        self.assertIsNone(self.panel.managed.server); self.assertFalse(self.api.sent)
    def test_stop_closes_relay_and_dialog(self):
        self.start(); self.panel.show_pair(); self.root.update(); self.assertTrue(self.panel.pair_dialog.winfo_exists()); self.panel.stop(); self.assertIsNone(self.panel.managed.server); self.assertIsNone(self.panel.pair_dialog); self.assertEqual(doctor(self.read)['state'],'RELAY_UNAVAILABLE'); self.assertFalse(self.api.sent)
    def test_symbol_change_stops_sync(self):
        self.start(); self.desk.limits['symbol'].set('XAUUSD.r'); self.sync(); self.assertFalse(self.panel.running); self.assertIsNone(self.panel.managed.server); self.assertFalse(self.api.sent)
    def test_demo_account_change_stops_pairing(self):
        self.start(); self.api.account.login=999999; self.sync(); self.assertFalse(self.panel.running); self.assertIsNone(self.panel.managed.server); self.assertFalse(self.api.sent)
    def test_reconnect_stops_pairing(self):
        self.start(); self.desk.connect_clicked(); self.assertFalse(self.panel.running); self.assertIsNone(self.panel.managed.server); self.assertFalse(self.api.sent)
    def test_verified_pair_refreshes_dialog(self):
        self.start(); self.panel.show_pair(); old=self.panel.pair_dialog; self.panel.pair_busy=True
        # Simulate successful verifier handoff; actual TLS verifier exercised by test_v7.
        self.panel.pair_q.put((self.panel.generation,'https://example.invalid',None)); self.panel.consume_pair(); self.root.update(); self.assertFalse(old.winfo_exists()); self.assertIsNot(old,self.panel.pair_dialog); self.assertEqual(self.panel.remote_url,'https://example.invalid'); self.assertFalse(self.api.sent)
    def test_pairing_controls_mapped(self):
        self.assertTrue(self.panel.start_button.winfo_ismapped()); self.assertTrue(self.panel.inbox.winfo_ismapped()); self.assertTrue(self.panel.load_button.winfo_ismapped()); self.assertTrue(self.panel.decline_button.winfo_ismapped())
    def draft_and_load(self):
        t=make_ticket('XAUUSD','BUY',.01,2290.,2320.,2300.2); self.ai.call('POST','/v1/proposals',t); self.sync()
        self.assertEqual(self.panel.pending,t)
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True): self.panel.load()
        self.assertEqual(json.loads(self.desk.ticket.get('1.0','end-1c')),t); return t
    def test_rc2_account_change_cannot_preview_loaded_draft_before_next_poll(self):
        self.start(); t=self.draft_and_load(); self.api.account.login=999999
        with patch.object(deskmod.messagebox,'showerror') as e: self.desk.preview_clicked(); e.assert_called_once()
        self.assertIsNone(self.desk.p); self.assertFalse(self.api.sent)
        self.sync(); self.assertFalse(self.panel.running); self.assertEqual(self.desk.ticket.get('1.0','end-1c'),'')
        self.refresh(); self.start(); self.assertIsNone(self.panel.pending)
        self.desk.put_ticket(t)
        with patch.object(deskmod.messagebox,'showerror') as e: self.desk.preview_clicked(); e.assert_called_once()
        self.assertIsNone(self.desk.p); self.assertFalse(self.api.sent)
    def test_rc2_account_change_during_confirmation_blocked(self):
        self.start(); self.draft_and_load(); self.refresh(); self.desk.preview_clicked(); self.desk.confirm.set('DEMO 123456')
        def switched(*args,**kwargs): self.api.account.login=999999; return True
        with patch.object(deskmod.messagebox,'askyesno',side_effect=switched),patch.object(deskmod.messagebox,'showerror') as e: self.desk.send_clicked(); e.assert_called_once()
        self.assertFalse(self.api.sent); self.assertIsNone(self.desk.p)
    def test_rc2_explicit_switch_to_broker_suffix(self):
        self.start(); old=dict(self.panel.managed.config); t=self.draft_and_load()
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=False): self.panel.switch_context()
        self.assertTrue(self.panel.running)
        with patch.object(bridge_panel.messagebox,'askyesno',return_value=True): self.panel.switch_context()
        self.assertFalse(self.panel.running); self.assertIsNone(self.panel.win)
        self.desk.limits['symbol'].set('XAUUSD.r'); self.api.symbol_info=lambda s:self.api.info if s=='XAUUSD.r' else None
        self.panel.open(); self.refresh(); self.start()
        self.assertEqual(self.read.call('GET','/v1/status')['symbol'],'XAUUSD.r'); self.assertIsNone(self.panel.pending)
        self.assertNotEqual(old['ai_token'],self.panel.managed.config['ai_token'])
        self.assertEqual(self.ai.call('GET','/v1/proposals/'+t['proposal_id'])['state'],'PAIRING_ENDED_NO_RECEIPT')
        new=make_ticket('XAUUSD.r','BUY',.01,2290.,2320.,2300.2); self.ai.call('POST','/v1/proposals',new); self.sync(); self.assertEqual(self.panel.pending,new); self.assertFalse(self.api.sent)
    def test_rc2_remote_repair_after_local_preview_blocks_approval(self):
        self.start(); self.draft_and_load(); self.refresh(); self.desk.preview_clicked(); self.assertIsNotNone(self.desk.p)
        self.desk.confirm.set('DEMO 123456'); alternate=Client(self.panel.managed.url,self.panel.managed.config['desk_token']); begin_pairing(alternate,'XAUUSD')
        with patch.object(deskmod.messagebox,'showerror') as e,patch.object(deskmod.messagebox,'askyesno') as confirm: self.desk.send_clicked(); e.assert_called_once(); confirm.assert_not_called()
        self.assertFalse(self.api.sent)
    def test_rc2_late_response_from_prior_generation_ignored(self):
        self.start(); old_generation=self.panel.generation; t=self.draft_and_load(); self.panel.stop(); self.refresh(); self.start()
        self.panel.q.put((old_generation,{'ticket':t,'inbox_ok':True,'published':True,'synced':[],'errors':[]})); self.sync()
        self.assertIsNone(self.panel.pending); self.assertFalse(self.api.sent)
    def test_rc2_network_failure_after_preview_blocks_approval(self):
        self.start(); self.draft_and_load(); self.refresh(); self.desk.preview_clicked(); self.assertIsNotNone(self.desk.p)
        self.desk.confirm.set('DEMO 123456')
        with patch.object(self.panel.client,'call',side_effect=BridgeError('network unavailable')),patch.object(deskmod.messagebox,'showerror') as e,patch.object(deskmod.messagebox,'askyesno') as ask: self.desk.send_clicked(); e.assert_called_once(); ask.assert_not_called()
        self.assertFalse(self.api.sent); self.assertIsNone(self.desk.p)
if __name__=='__main__': unittest.main(verbosity=2)
