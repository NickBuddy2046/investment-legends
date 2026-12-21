"""Dedicated Demo practice entry. No order submission, no legacy gateway, no LIVE."""
from pathlib import Path
import os
import tkinter as tk
from tkinter import ttk, filedialog
from discovery import running_terminals
from guidance import explain, issue
from trade_core import Limits, Journal, require, TradeError
from quick_panel import QuickPanel


class PracticeAPI:
    """Only the market, estimation and preflight operations needed by the panel."""
    classroom_only=True
    METHODS=frozenset('terminal_info symbols_get symbol_select symbol_info symbol_info_tick copy_rates_from_pos positions_get orders_get order_calc_profit order_calc_margin order_check'.split())

    def __init__(self,api):
        self._api=api

    def account_info(self):
        account=self._api.account_info()
        require(account is not None and account.trade_mode==self._api.ACCOUNT_TRADE_MODE_DEMO,'教學模式只接受 Demo')
        return account

    def __getattr__(self,name):
        if name in self.METHODS:
            def checked(*args,**kwargs):
                self.account_info()
                result=getattr(self._api,name)(*args,**kwargs)
                self.account_info()
                return result
            return checked
        if name.isupper() and not name.startswith('_'):
            value=getattr(self._api,name)
            if type(value) is int:
                return value
        raise AttributeError(name)


class Classroom:
    workstation=False
    classroom=True
    demo_orders=False
    api_class=PracticeAPI

    def __init__(self,root,api):
        self.root=root
        self.terminal=api
        self.api=self.api_class(api)
        self.conn_path=None
        self.journal=Journal(Path(os.environ['LOCALAPPDATA'])/'InvestmentLegends'/'demo-attempts.sqlite3')
        root.title('四大天王   |   MT5 交易工作台     ·     7.4 RC9.5.2' if self.workstation else 'Investment Legends   /   Demo 交易   ·   7.4 RC9.5.2' if self.demo_orders else 'Investment Legends   /   課堂練習   ·   7.4 RC9.5.2')
        root.protocol('WM_DELETE_WINDOW',self.close)
        outer=ttk.Frame(root,padding=22)
        outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='四大天王    /    MT5 交易工作台' if self.workstation else '01    核對 Demo 終端',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(outer,text='01     選擇已登入的 MT5 終端' if self.workstation else 'Demo 交易  ·  本人確認後送到券商模擬伺服器，拒絕真倉' if self.demo_orders else '課堂模式  ·  只做預覽，沒有送單功能',foreground='#9e4412' if self.demo_orders else '#006451',font=('Segoe UI',11,'bold')).pack(anchor='w',pady=6)
        ttk.Label(outer,text='Demo 一句落單可分品種持倉。其他模式須空倉。請勿保留掛單。' if self.workstation else '先自行開啟並登入獨立、空倉的 MT5 Demo，再選擇已開啟的終端。').pack(anchor='w')
        row=ttk.Frame(outer)
        row.pack(fill='x',pady=8)
        self.path=tk.StringVar()
        self.paths=ttk.Combobox(row,textvariable=self.path,state='readonly',width=50)
        self.paths.pack(side='left',expand=True,fill='x')
        ttk.Button(row,text='重新偵測',command=self.detect).pack(side='left',padx=5)
        ttk.Button(row,text='選擇 exe',command=self.browse).pack(side='left')
        ttk.Separator(outer).pack(fill='x',pady=10)
        ttk.Label(outer,text='02     設定交易上限' if self.workstation else '02    設定 Demo 交易限制' if self.demo_orders else '02    設定試算限制',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(outer,text='手數、止損及目標價可自動試算。請先核對券商合約的單位和限制。' if self.workstation else '範例只供運算練習。每個合約的價格單位及最小手數可能不同。').pack(anchor='w',pady=6)
        form=ttk.Frame(outer)
        form.pack(fill='x')
        self.limits={}
        for j,(key,name,seed) in enumerate([('symbol','手動標的（可留空）' if self.workstation else '標的','' if self.workstation else 'BTC'),('risk_pct','淨值風險上限 %','0.5'),('max_volume','最大手數','0.01'),('max_spread_price','最大點差（價格）','0.50'),('max_drift_price','最大偏離（價格）','0.50'),('cost_buffer','成本緩衝（帳戶幣別）','1.00')]):
            v=self.limits[key]=tk.StringVar(value=seed)
            col=j%2*2
            ttk.Label(form,text=name).grid(row=j//2,column=col,sticky='w',pady=4)
            ttk.Entry(form,width=12,textvariable=v).grid(row=j//2,column=col+1,padx=(8,22),sticky='we')
        ttk.Label(outer,text='保證金上限為可用額的 25%　·　偏離估算另計 10 points').pack(anchor='w',pady=6)
        ttk.Button(outer,text='連接 MT5    →    交易室可隨時轉換標的' if self.workstation else '連接 Demo 並核對合約  →',command=self.open).pack(fill='x',pady=10)
        self.msg=tk.StringVar(value='不需要提供密碼。投影前請關閉 MT5 帳戶及插件密鑰畫面。')
        ttk.Label(outer,textvariable=self.msg,wraplength=590,foreground='#065b65').pack(anchor='w')
        self.detect()

    def detect(self):
        try:
            paths=running_terminals()
            self.paths.configure(values=paths)
            self.path.set(paths[0] if len(paths)==1 else '')
            if not paths: self.msg.set(explain('A03'))
            elif len(paths)>1: self.msg.set('偵測到多個終端，請核對使用中的終端。')
            else: self.msg.set('已找到一個終端，請核對路徑。')
        except Exception: self.msg.set(explain('A03'))

    def browse(self):
        path=filedialog.askopenfilename(parent=self.root,title='選擇已開啟的 MT5',filetypes=[('MT5','terminal64.exe')])
        if path: self.path.set(path)

    def get_limits(self):
        try:
            # The exact contract is set only after the broker roster is checked.
            return Limits(**{k:float(v.get()) for k,v in self.limits.items() if k!='symbol'}).check()
        except (ValueError,TradeError):
            raise TradeError('risk cap')

    def ensure_connection(self):
        require(self.conn_path and self.api.terminal_info().connected,'MT5 disconnected')

    def open(self):
        try:
            self.get_limits()
            path=Path(self.path.get())
            require(path.is_file() and path.name.lower()=='terminal64.exe','MT5 not connected')
            require(path.resolve() in [Path(p).resolve() for p in running_terminals()],'MT5 not connected')
            require(self.terminal.initialize(str(path)),'MT5 initialize failed')
            self.conn_path=str(path)
            self.ensure_connection()
            require(Path(self.api.terminal_info().path).resolve()==path.resolve().parent,'Wrong terminal')
            if self.workstation:
                self.root.withdraw()
            panel=QuickPanel(self)
            panel.scan()
            self.root.wait_window(panel.w)
            self.msg.set('已結束配對。請在 MT5 核對持倉及回執。' if self.demo_orders or self.workstation else '本次配對已結束，沒有送單功能。')
        except Exception as e:
            self.msg.set(explain(issue(e)))
        finally:
            if self.workstation: self.root.deiconify()
            self.conn_path=None
            self.terminal.shutdown()
            self.api=self.api_class(self.terminal)

    def close(self):
        self.terminal.shutdown()
        self.root.destroy()


if __name__=='__main__':
    import MetaTrader5
    root=tk.Tk()
    Classroom(root,MetaTrader5)
    root.mainloop()

