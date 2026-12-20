"""Windows Tk regression using only FakeMT5."""
import os
import unittest
from unittest.mock import patch
import tkinter as tk
import gui_smoke
import test_quick
from demo_orders import DemoDesk
from quick_panel import QuickPanel
from demo_feed import SERVER


class BrokerUI(unittest.TestCase):
    setUp=gui_smoke.GUISmoke.setUp

    def test_demo_session(self):
        a=self.api
        a.terminal.data_path=str(self.dir)
        self.j=self.ui.journal
        test_quick.fixtures.CouncilTests.btc(self)
        test_quick.broker(a)
        a.account.server=SERVER
        i=a.info
        i.currency_base='USD'
        i.path=r'Crypto CFD\BITCOIN'
        i.description='1 LOT = 1 BITCOIN'
        i.trade_tick_size=.01
        i.trade_calc_mode=4
        import time
        from types import SimpleNamespace
        def tick(s):
            ts=int(time.time()*1000)
            return SimpleNamespace(time_msc=ts,time=ts//1000,bid=47099.,ask=47100.)
        a.symbol_info_tick=tick
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.dir)}),patch('classroom.running_terminals',return_value=[str(self.exe)]):
            d=DemoDesk(tk.Toplevel(self.root),a)
            d.conn_path=str(self.exe)
            d.limits['max_spread_price'].set('2')
            p=QuickPanel(d)
            self.addCleanup(p.close)
            p.scan()
            self.assertEqual(p.combo.current(),0)
            self.assertFalse(p.real.winfo_manager())
            self.assertTrue(p.send.winfo_manager())
            p.preflight.invoke()
            self.assertIn('order_check 通過',p.status.get(),p.detail.get())
            self.assertFalse(p.gateway or a.sent)
            with patch('quick_panel.simpledialog.askstring',return_value='DEMO 123456'):
                p.start()
            self.assertIsNotNone(p.gateway,p.status.get())
            p.manual('BUY')
            self.assertIsNotNone(p.view,p.status.get())
            self.assertFalse(a.sent)
            p.ready=0
            a.result.volume=p.view.ticket['volume']
            a.result.price=p.view.price
            p.confirm()
            p.confirm()
            self.assertEqual(len(a.sent),1)
            self.assertIn('DONE',p.detail.get())


if __name__=='__main__':
    unittest.main()
