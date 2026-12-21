"""Local Windows UI using test doubles only."""
import os
import tkinter as tk
from unittest.mock import patch
import unittest
import gui_smoke
from workstation import Workstation
from quick_panel import QuickPanel
import test_quick


class WorkUI(unittest.TestCase):
    setUp=gui_smoke.GUISmoke.setUp

    def panel(self,mode):
        a=self.api
        a.ACCOUNT_TRADE_MODE_REAL=2
        a.terminal.data_path=str(self.dir)
        self.j=self.ui.journal
        test_quick.fixtures.CouncilTests.btc(self,mode)
        test_quick.broker(a)
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.dir)}),patch('classroom.running_terminals',return_value=[str(self.exe)]):
            d=Workstation(tk.Toplevel(self.root),a)
        self.assertEqual(d.limits['symbol'].get(),'')
        d.limits['symbol'].set('BTC')
        d.conn_path=str(self.exe)
        d.limits['max_spread_price'].set('2')
        d.ensure_connection()
        d.root.withdraw()
        self.assertNotIn('demo',d.root.title().lower())
        p=QuickPanel(d)
        self.addCleanup(p.close)
        p.scan()
        self.root.update()
        self.assertTrue(p.w.winfo_ismapped())
        self.assertNotIn('123456',p.badge.cget('text'))
        self.assertIn('3456',p.badge.cget('text'))
        self.assertEqual(p.combo.current(),0,p.status.get())
        p.preflight.invoke()
        self.assertEqual(p.detail.get().count('order_check 0'),2,p.detail.get())
        self.assertFalse(a.sent)
        return p

    def test_workspace_demo(self):
        p=self.panel('DEMO')
        self.assertNotIn('DEMO',p.w.title().upper())
        self.assertNotIn('Demo',p.detail.get())
        self.assertFalse(p.real.winfo_manager())
        with patch('quick_panel.simpledialog.askstring',return_value='DEMO 123456'):
            p.start()
        p.manual('BUY')
        self.assertIsNotNone(p.view,p.status.get())
        self.assertNotIn('DEMO',p.send.cget('text'))
        self.api.account.trade_mode=2
        p.next_health=0
        p.w.after_cancel(p.timer)
        p.poll()
        self.assertTrue(p.lost)
        self.assertIsNone(p.view)
        self.assertFalse(self.api.sent)

    def test_native_room(self):
        import json,sys,subprocess
        from pathlib import Path
        from quick_mcp import ROLES
        p=self.panel('DEMO')
        self.api.tick.ask=self.api.tick.bid+.5
        p.asset.set('')
        p.scan()
        with patch.object(p.w,'clipboard_clear'),patch.object(p.w,'clipboard_append') as copied:
            p.copy_channel()
        self.assertLess(len(copied.call_args.args[0].encode('utf-16-le'))//2,1990)
        self.assertIn('replay-buy',copied.call_args.args[0])
        self.assertIn('desk.py',copied.call_args.args[0])
        self.assertIn('channel_assign',copied.call_args.args[0])
        self.assertNotIn('$env:LOCALAPPDATA',copied.call_args.args[0])
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.dir)}),patch('quick_panel.messagebox.askokcancel',return_value=True):
            p.start(room=True,readonly=True)
            self.assertIsNotNone(p.gateway,p.status.get())
            def cmd(*args):
                script=Path(__file__).resolve().parents[1]/'mt5'/'desk.py'
                r=subprocess.run([sys.executable,'-I','-B',str(script),*args],capture_output=True,timeout=30)
                self.assertEqual(r.returncode,0,r.stdout+r.stderr)
                return json.loads(r.stdout)
            mid=cmd('scan','BTC','DRILL_BUY','DEMO')['meeting']
            for role in ROLES:
                self.assertEqual(cmd('brief',role,mid)['symbol'],'BITCOIN')
                self.assertEqual(cmd('vote',role,mid,'WAIT','evidence '+role,'risk','gap')['received'],role)
            self.assertEqual(cmd('tally',mid)['status'],'EXAMPLE_ONLY')
            self.assertEqual(cmd('prepare',mid,'BUY','DEMO')['status'],'EXAMPLE_ONLY')
            p.w.after_cancel(p.timer)
            p.poll()
            self.assertIsNotNone(p.view,p.status.get())
            self.assertTrue(p.send.instate(['disabled']))
            self.assertIsNone(p.desk.api.enabled_symbol)
            p.ready=0
            p.confirm()
            self.assertFalse(self.api.sent)
            self.assertLessEqual(p.view.ticket['volume'],.01)
            self.assertLess(p.view.ticket['sl'],p.view.price)
            self.assertGreater(p.view.ticket['tp'],p.view.price)
            p.cancel()
            self.assertIsNone(p.view)

    def auto_case(self,mode='DEMO',scenario='success'):
        import desk
        from quick_mcp import IDENTITIES,ROLES
        p=self.panel(mode)
        if scenario=='one_sentence':
            from test_openbot_chat import Fixture
            d=self.dir/'OpenBot'
            d.mkdir(exist_ok=True)
            f=Fixture(d/'openbot.db')
        self.api.tick.ask=self.api.tick.bid+.5
        p.asset.set('')
        p.scan()
        with patch('room.credential',side_effect=lambda role: str(IDENTITIES.index(role[5:]))*43), patch('waitress.create_server'):
            if mode=='LIVE':
                with patch('quick_panel.simpledialog.askstring',return_value='AUTO LIVE 123456'):
                    p.start(room=True,automatic=True)
                self.assertIsNone(p.gateway)
                p.live_opt.set(True)
            with patch('quick_panel.simpledialog.askstring',return_value=mode+' 123456'):
                p.start(room=True,automatic=True)
            self.assertIsNone(p.gateway)
            with patch('quick_panel.simpledialog.askstring',return_value='AUTO '+mode+' 123456'),patch.dict(os.environ,{'APPDATA':str(self.dir)}):
                if scenario=='one_sentence':
                    p.autoroom.invoke()
                    self.assertFalse(p.order_button.winfo_manager())
                else:
                    p.start(room=True,automatic=True)
        g=p.gateway
        self.assertIsNotNone(g,p.status.get())
        def call(*args):
            role,name,params=desk.request(list(args))
            return g.call(name,params,None if role=='cio' else role)
        def poll():
            p.w.after_cancel(p.timer)
            p.poll()
        if scenario=='one_sentence':
            g.chat.since-=1
            f.add('幫我買比特幣')
            with patch.object(p.w,'clipboard_append',side_effect=AssertionError('Clipboard used')):
                mid=call('buy','BTC')['meeting']
        elif scenario=='chat':
            mid=call('buy','BTC')['meeting']
        else:
            with patch.object(p.w,'clipboard_clear'),patch.object(p.w,'clipboard_append') as copied:
                if mode=='LIVE':
                    p.order_text.set('幫我買BTC')
                    p.start_local()
                    self.assertIsNone(g.local_order)
                p.order_text.set(('LIVE ' if mode=='LIVE' else '')+'幫我買BTC')
                p.start_local()
                self.assertIsNotNone(g.local_order,p.status.get())
                mid=g.ballot.meeting
                self.assertIn(mid,copied.call_args.args[0])
                self.assertNotIn('123456',copied.call_args.args[0])
        poll()
        self.assertIn('已配對',p.session_text.get())
        for r in ROLES:
            call('brief',r,mid)
            call('vote',r,mid,'SELL','fact '+r,'too volatile','cost')
        self.assertEqual(call('tally',mid)['status'],'USER_DIRECTED')
        if scenario=='one_sentence':
            import threading,json
            ready=threading.Event()
            replies=[]
            original=g.dispatch
            def observe(name,args,role):
                value=original(name,args,role)
                if name=='room_prepare': ready.set()
                return value
            message=dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(
                name='room_prepare',arguments=dict(meeting=mid,side='BUY',mode=mode)))
            with patch.object(g,'dispatch',side_effect=observe):
                thread=threading.Thread(target=lambda:replies.append(g.rpc(message,'trader')),daemon=True)
                thread.start()
                self.assertTrue(ready.wait(3))
                self.assertFalse(replies)
        else:
            outcome=call('prepare',mid,'BUY',mode)
        self.assertFalse(self.api.sent)
        if scenario=='chat':
            poll()
            self.assertIsNotNone(p.view)
            self.assertFalse(self.api.sent)
            return
        if scenario!='one_sentence': self.assertEqual(outcome['status'],'AUTO_CHECK_LOCAL')
        self.assertEqual(call('receipt',mid)['status'],'VERIFY_MT5')
        view=g.quick.pending[0]
        self.api.result.volume=view.ticket['volume']
        self.api.result.price=view.price
        if scenario=='cancel': p.cancel()
        if scenario=='switch':
            self.api.account.trade_mode=2
            p.next_health=0
        if scenario=='expiry': g.ballot.until=0
        if scenario=='stale': self.api.tick.ask+=500
        if scenario=='reject': self.api.result.retcode=10006
        if scenario=='placed': self.api.result.retcode=10008
        if scenario=='unknown': self.api.result.retcode=10012
        poll()
        poll()
        self.assertIsNone(g.local_order)
        self.assertIsNone(p.desk.api.enabled_symbol)
        if scenario=='one_sentence':
            thread.join(3)
            self.assertFalse(thread.is_alive())
            value=json.loads(replies[0]['result']['content'][0]['text'])
            self.assertEqual(value,call('receipt',mid))
            self.assertEqual(value['status'],'DONE')
            self.assertEqual(value['fill_price'],self.api.result.price)
            self.assertEqual(value['filled_volume'],view.ticket['volume'])
            self.assertEqual(value['requested_sl'],self.api.sent[0]['sl'])
            self.assertEqual(value['requested_tp'],self.api.sent[0]['tp'])
            self.assertNotIn('未送',value['message'])
        if scenario in ('reject','placed','unknown'):
            self.assertEqual(call('receipt',mid)['status'],dict(reject='REJECTED',placed='PLACED',unknown='VERIFY_MT5')[scenario])
            self.assertEqual(len(self.api.sent),1)
            return
        if scenario=='cancel':
            self.assertEqual(call('receipt',mid)['status'],'CANCELLED')
        if scenario in ('success','one_sentence'):
            self.assertEqual(len(self.api.sent),1,p.detail.get())
            self.assertIn('DONE',p.detail.get())
            self.assertIn('too volatile',p.dissent.get())
            self.assertLess(self.api.sent[0]['sl'],view.price)
            self.assertGreater(self.api.sent[0]['tp'],view.price)
        else:
            self.assertFalse(self.api.sent)

    def test_auto_demo(self): self.auto_case()
    def test_auto_openbot_demo(self): self.auto_case(scenario='one_sentence')
    def test_receipt_rejected(self): self.auto_case(scenario='reject')
    def test_receipt_placed(self): self.auto_case(scenario='placed')
    def test_receipt_timeout(self): self.auto_case(scenario='unknown')
    def test_auto_live(self): self.auto_case('LIVE')
    def test_auto_chat(self): self.auto_case(scenario='chat')
    def test_auto_cancel(self): self.auto_case(scenario='cancel')
    def test_auto_switch(self): self.auto_case(scenario='switch')
    def test_auto_expiry(self): self.auto_case(scenario='expiry')
    def test_auto_spread(self): self.auto_case(scenario='stale')

    def test_user_directed_single_confirmation(self):
        from quick_mcp import IDENTITIES, ROLES
        import desk
        p=self.panel('DEMO')
        self.api.tick.ask=self.api.tick.bid+.5
        p.asset.set('')
        p.scan()
        with patch('room.credential',side_effect=lambda role: str(IDENTITIES.index(role[5:]))*43), patch('waitress.create_server'), patch('quick_panel.simpledialog.askstring',return_value='DEMO 123456'):
            p.start(room=True)
        g=p.gateway
        self.assertIsNotNone(g,p.status.get())
        def call(*args):
            role,name,params=desk.request(list(args))
            return g.call(name,params,None if role=='cio' else role)
        mid=call('buy','BTC')['meeting']
        for r in ROLES:
            call('brief',r,mid)
            call('vote',r,mid,'WAIT','fact '+r,'too volatile','cost')
        self.assertEqual(call('tally',mid)['status'],'USER_DIRECTED')
        call('prepare',mid,'BUY','DEMO')
        p.w.after_cancel(p.timer)
        p.poll()
        self.assertIn('too volatile',p.dissent.get())
        p.chart_button.invoke()
        canvas=p.charts.winfo_children()[0]
        self.assertEqual(len(canvas.find_withtag('body')),105)
        self.assertEqual(len(canvas.find_withtag('wick')),105)
        self.assertIs(p.chart_base,g.ballot.base)
        p.charts.destroy()
        self.assertIn('本人指示單',p.dissent.get())
        self.assertFalse(self.api.sent)
        self.assertIsNone(p.desk.api.enabled_symbol)
        self.api.result.volume=p.view.ticket['volume']
        self.api.result.price=p.view.price
        p.ready=0
        p.confirm()
        p.confirm()
        self.assertEqual(len(self.api.sent),1,p.detail.get())
        self.assertEqual(self.api.sent[0]['symbol'],'BITCOIN')
        self.assertIsNone(p.desk.api.enabled_symbol)

    def test_six_roles(self):
        from quick_mcp import IDENTITIES, ROLES
        p=self.panel('DEMO')
        self.assertTrue(p.strict.get())
        p.plugin.set(True)
        with patch('quick_panel.credential',side_effect=lambda role: str(IDENTITIES.index(role))*43), \
             patch('waitress.create_server'), patch('quick_panel.simpledialog.askstring',return_value='DEMO 123456'):
            p.start()
        g=p.gateway
        self.assertIsNotNone(g,p.status.get())
        self.assertTrue(all(b.instate(['disabled']) for b in p.manual_buttons))
        mid=g.call('legends_scan',dict(asset='BTC'))['meeting']
        for r in ROLES:
            g.call('legends_vote',dict(meeting=mid,symbol='BITCOIN',stance='BUY',evidence='case '+r,
                                         risk='spread',unknown='data'),r)
        g.call('legends_tally',dict(meeting=mid))
        g.call('legends_prepare',dict(meeting=mid,symbol='BITCOIN',mode='DEMO',side='BUY',method='swing',
                                      risk_share=.5,rr=2),'trader')
        p.w.after_cancel(p.timer)
        p.poll()
        self.assertIsNotNone(p.view,p.status.get())
        self.assertGreater(p.view.ticket['volume'],0)
        self.assertFalse(self.api.sent)

    def test_workspace_live(self):
        p=self.panel('LIVE')
        self.assertIn('真倉',p.badge.cget('text'))
        self.assertTrue(p.enable.instate(['disabled']))
        with patch('quick_panel.simpledialog.askstring',return_value='DEMO 123456'):
            p.live_opt.set(True)
            p.start()
            self.assertIsNone(p.gateway)
        with patch('quick_panel.simpledialog.askstring',return_value='LIVE 123456'):
            p.start()
        p.manual('SELL')
        self.assertIsNotNone(p.view,p.status.get())
        self.assertIn('真倉',p.send.cget('text'))
        self.assertFalse(self.api.sent)
        p.ready=0
        self.api.result.volume=p.view.ticket['volume']
        self.api.result.price=p.view.price
        p.confirm()
        p.confirm()
        self.assertEqual(len(self.api.sent),1)
        self.assertIn('DONE',p.detail.get())


if __name__=='__main__':
    unittest.main()
