"""One local MT5 workspace. Account type comes from MT5, never from a chat."""
import tkinter as tk
from classroom import Classroom
from demo_orders import OrderAPI
from link_gateway import bind
from trade_core import connected_account, require


class WorkAPI(OrderAPI):
    def __init__(self,api):
        super().__init__(api)
        self.binding=None
        self.enabled_symbol=None
        self.invalid=False

    def account_info(self):
        require(not self.invalid,'Bound account changed; reconnect')
        try:
            if self.binding is None:
                a=self._api.account_info()
                require(a is not None and type(a.trade_mode) is int,'MT5 unavailable')
                if a.trade_mode==self._api.ACCOUNT_TRADE_MODE_DEMO:
                    mode='DEMO'
                elif a.trade_mode==getattr(self._api,'ACCOUNT_TRADE_MODE_REAL',None):
                    mode='LIVE'
                else:
                    require(False,'Unsupported contest account')
                self.binding=bind(self._api,mode)
            return connected_account(self._api,binding=self.binding)[0]
        except Exception:
            self.lock()
            self.invalid=True
            raise

    def guard(self):
        self.account_info()

    def lock(self):
        self.enabled_symbol=None

    def enable(self,binding,symbol,answer,live_opt_in):
        self.lock()
        self.guard()
        require(binding==self.binding and live_opt_in is (binding.mode=='LIVE'),
                'Wrong MT5 account type or missing live opt-in')
        require(answer==f'{binding.mode} {binding.account.login}','Local account confirmation does not match')
        self.enabled_symbol=symbol

    def order_send(self,request):
        require(self.enabled_symbol and request.get('symbol')==self.enabled_symbol,
                'Local account confirmation does not match')
        return super().order_send(request)


class Workstation(Classroom):
    workstation=True
    classroom=False
    api_class=WorkAPI


def main():
    import MetaTrader5
    root=tk.Tk()
    Workstation(root,MetaTrader5)
    root.mainloop()


if __name__=='__main__':
    main()
