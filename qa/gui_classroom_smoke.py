"""Real Windows Tk and mock terminal. No broker or model connection."""
import os
import unittest
from unittest.mock import patch
import gui_smoke
import test_quick
from classroom import Classroom, QuickPanel


class ClassroomUI(unittest.TestCase):
    setUp=gui_smoke.GUISmoke.setUp

    def test_preview_cancel_no_trade(self):
        self.api.terminal.data_path=str(self.dir)
        self.j=self.ui.journal
        test_quick.fixtures.CouncilTests.btc(self)
        test_quick.broker(self.api)
        self.api.terminal.tradeapi_disabled=True
        with patch.dict(os.environ,{'LOCALAPPDATA':str(self.dir)}),patch('classroom.running_terminals',return_value=[str(self.exe)]):
            # Use a separate application window, as in the classroom launcher.
            import tkinter as tk
            win=tk.Toplevel(self.root)
            c=Classroom(win,self.api)
            self.assertEqual(c.path.get(),str(self.exe))
            c.limits['max_spread_price'].set('2')
            c.conn_path=str(self.exe)
            panel=QuickPanel(c)
            self.addCleanup(panel.close)
            panel.scan()
            self.assertEqual(panel.combo.current(),0)
            self.assertFalse(panel.real.winfo_manager())
            self.assertFalse(panel.send.winfo_manager())
            self.assertNotIn('123456',panel.status.get())
            with patch('quick_panel.messagebox.askokcancel',return_value=True):
                panel.start()
            self.assertTrue(panel.gateway.quick.classroom,panel.status.get())
            panel.manual('BUY')
            self.assertIsNotNone(panel.view,panel.status.get())
            self.assertNotIn('123456',panel.detail.get())
            panel.refresh()
            panel.ready=0
            panel.confirm()
            self.assertIsNotNone(panel.view)
            panel.cancel()
            self.assertTrue(panel.previewed and panel.cancelled)
            self.assertFalse(self.api.sent)
            self.assertTrue(self.api.terminal.tradeapi_disabled)


if __name__=='__main__':
    unittest.main()

