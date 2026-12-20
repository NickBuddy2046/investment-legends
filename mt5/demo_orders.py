"""Broker Demo orders through the normal local review and durable journal only."""
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from classroom import Classroom, PracticeAPI
from trade_core import TradeError, require, connected_account, make_ticket, preview
from demo_feed import adapt, matches_profile
from quick_trade import contract, discover
from council_plan import calculate


class OrderAPI(PracticeAPI):
    classroom_only=False

    def guard(self):
        connected_account(self)

    def account_info(self):
        a=super().account_info()
        ti=self._api.terminal_info()
        require(ti and ti.connected,'MT5 disconnected')
        key=(a.login,a.server,a.currency,ti.path,ti.data_path)
        if not hasattr(self,'_pinned'):
            self._pinned=key
        require(key==self._pinned,'Bound account or terminal changed')
        return a

    @staticmethod
    def wire(request):
        # Optional broker comments are not required. UUIDs stay in the local ledger.
        return {k:v for k,v in request.items() if k!='comment'}

    def order_check(self,request):
        self.guard()
        result=self._api.order_check(self.wire(request))
        if result is None:
            # Read immediately. Subsequent terminal_info/account_info overwrite this.
            last=getattr(self._api,'last_error',lambda:None)()
            code=last[0] if isinstance(last,tuple) and last and type(last[0]) is int else '?'
            msg=str(last[1]).casefold() if isinstance(last,tuple) and len(last)>1 else ''
            field=next((k for k in request if "'"+k+"'" in msg or '"'+k+'"' in msg),'')
            raise TradeError(f'R05 order_check / MT5 API {code} {field} · 未送單，請重連工作台及核對終端')
        self.guard()
        return result

    def order_send(self,request):
        self.guard()
        require(request.get('action')==self.TRADE_ACTION_DEAL and request.get('sl',0)>0
                and request.get('tp',0)>0,'Missing protection')
        return self._api.order_send(self.wire(request))


class DemoAPI(OrderAPI):
    """Original Demo-only adapter. PracticeAPI enforces the account type."""


class ProbeAPI(PracticeAPI):
    """Market and validation functions only. Never exposes order_send."""
    def __init__(self,api,binding):
        super().__init__(api)
        self.binding=binding

    def account_info(self):
        return connected_account(self._api,binding=self.binding)[0]


class DemoDesk(Classroom):
    classroom=False
    demo_orders=True
    api_class=DemoAPI


def probe(desk,b,info,asset):
    """Check both directions via a read-only adapter. No approval or pending ticket."""
    require((b.mode=='DEMO' or (getattr(desk,'workstation',False) and b.mode=='LIVE')) and Path(b.path).resolve()==Path(desk.conn_path).resolve().parent,'Wrong terminal')
    connected_account(desk.api,binding=b)
    desk.journal.check_clear()
    raw=ProbeAPI(desk.api,b)
    selected=discover(raw,b,asset).get(info.name)
    require(selected and contract(selected)==contract(info),'合約規格有變')
    require(info.visible,'請在 MT5 市場報價顯示此合約')
    limits=replace(desk.get_limits(),symbol=info.name).check()
    api=adapt(raw,b,info)
    lines=[info.name+'   ·   雙向券商預檢   ·   沒有送單']
    if matches_profile(b,info):
        lines.append(f'已核實 1 手 = 1 BTC  ·  時差 {api.offset} 秒  ·  M15 已同步')
    for side in ('BUY','SELL'):
        # Read-only only. A moving reference can be re-sampled before a
        # preview exists. No retry of broker errors or approved submissions.
        for attempt in range(3):
            try:
                values=calculate(api,limits,side,dict(method='swing',rr=2,risk_share=.5),True)
                item=make_ticket(info.name,side,**values)
                item['mode']=b.mode
                v=preview(api,item,limits,binding=b)
                break
            except TradeError as exc:
                if attempt==2 or str(exc)!='Price moved beyond approved reference; new ticket needed':
                    raise
        require(v.risk_estimate<=v.risk_budget*.5,'risk share exceeds budget')
        connected_account(desk.api,binding=b)
        lines.append(f"{side}   {item['volume']:g} 手   ·   SL {item['sl']:.12g}   TP {item['tp']:.12g}   ·   order_check 0")
    return '\n'.join(lines+['只測試當刻條件，成交以 MT5 回報為準。','下一步　核對合約 → 啟用此合約 → 選擇預覽方向。'])


def main():
    import MetaTrader5
    root=tk.Tk()
    DemoDesk(root,MetaTrader5)
    root.mainloop()
