#!/usr/bin/env python3
"""Local interactive desktop. No CLI send switch or remote execution endpoint. Optional loopback relay."""
import json
import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from trade_core import (Limits, Journal, TradeError, require, load_ticket, make_ticket, preview, send_approved)
from snapshot import export_market
from bridge_panel import BridgePanel, ReceiptCache
from council_plan import btc_symbols, diagnostics
from discovery import running_terminals, visible_gold_symbols

STATE_DIR=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'InvestmentLegends'

class Desk:
    def __init__(self,root,api):
        self.root=root; self.api=api; self.p=None; self.conn_path=None; self.journal=Journal(STATE_DIR/'demo-attempts.sqlite3'); self.bridge_cache=ReceiptCache(STATE_DIR/'bridge-receipts.sqlite3'); self.bridge=BridgePanel(self,self.bridge_cache,STATE_DIR/'relay')
        root.title('Investment Legends v7.4 RC9 | MT5 Trade Desk')
        root.geometry('1050x790'); root.minsize(870,650)
        outer=ttk.Frame(root,padding=14); outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='MT5 Trade Desk · 對話確認連結 / 本機 Demo',font=('Segoe UI',17,'bold')).pack(anchor='w')
        ttk.Label(outer,text='連接終端後設定風控，再選「對話確認連結」。預設 Demo，真倉須另行啟用。下方 JSON 及舊版配對只限 Demo。',wraplength=920).pack(anchor='w',pady=(4,10))
        terminal=ttk.LabelFrame(outer,text='1 / 專用 MT5 終端 · 請核對帳戶及伺服器',padding=8); terminal.pack(fill='x')
        self.path=tk.StringVar(); self.account=tk.StringVar(value='Not connected / 未連接')
        ttk.Entry(terminal,textvariable=self.path).pack(side='left',fill='x',expand=True)
        ttk.Button(terminal,text='偵測已開啟 MT5',command=self.find_terminal).pack(side='left',padx=5)
        ttk.Button(terminal,text='手動選擇 exe',command=self.pick_terminal).pack(side='left',padx=5)
        ttk.Button(terminal,text='連接 / 檢查',command=self.connect_clicked).pack(side='left')
        info_row=ttk.Frame(outer); info_row.pack(fill='x',pady=(5,5))
        ttk.Label(info_row,textvariable=self.account,wraplength=490).pack(side='left',fill='x',expand=True)
        self.link=None
        ttk.Button(info_row,text='快速交易 · 掃描合約',command=self.open_quick).pack(side='right',padx=3)
        ttk.Button(info_row,text='對話確認連結 · Demo / LIVE',command=self.open_link).pack(side='right',padx=4)
        ttk.Button(info_row,text='舊版 Demo 配對',command=self.bridge.open).pack(side='right')
        split=ttk.Panedwindow(outer,orient='horizontal'); split.pack(fill='both',expand=True,pady=(3,5))
        left=ttk.Frame(split,padding=(0,0,8,0)); right=ttk.Frame(split); split.add(left,weight=1); split.add(right,weight=1)
        lim=ttk.LabelFrame(left,text='2 / 本地風控（範例預設，請核對合約及幣別）',padding=8); lim.pack(fill='x')
        defaults=Limits(); self.limits={}
        fields=[('symbol','確切券商代號'),('max_volume','最大 lots'),('risk_pct','Equity 風險上限 % (≤2)'),('max_spread_price','最大點差（價格單位）'),('max_drift_price','最大偏離（價格單位）'),('deviation_points','送單 deviation（points）'),('cost_buffer','額外成本緩衝（帳戶幣別）'),('max_margin_fraction','Free margin 使用比例 (≤0.5)')]
        for i,(k,label) in enumerate(fields):
            var=tk.StringVar(value=str(getattr(defaults,k))); self.limits[k]=var
            ttk.Label(lim,text=label).grid(row=i,column=0,sticky='w',pady=2)
            ttk.Entry(lim,textvariable=var,width=18).grid(row=i,column=1,sticky='ew',padx=(6,0))
        ttk.Button(lim,text='搜尋黃金代號',command=self.find_gold).grid(row=len(fields),column=0,sticky='ew',pady=(5,0))
        ttk.Button(lim,text='BTC 報價診斷 / 選擇',command=self.find_btc).grid(row=len(fields),column=1,sticky='ew',pady=(5,0))
        lim.columnconfigure(1,weight=1)
        row=ttk.Frame(left); row.pack(fill='x',pady=7)
        ttk.Button(row,text='匯出行情 JSON（無帳戶資料）',command=self.snapshot_clicked).pack(side='left')
        ttk.Button(row,text='本地建立工單',command=self.local_ticket).pack(side='left',padx=5)
        tframe=ttk.LabelFrame(left,text='3 / 工單 JSON（AI 或手動；不等於批准）',padding=5); tframe.pack(fill='both',expand=True)
        ttk.Button(tframe,text='匯入 JSON',command=self.import_ticket).pack(anchor='w',pady=(0,4))
        self.ticket=tk.Text(tframe,height=12,wrap='word',font=('Consolas',10)); ts=ttk.Scrollbar(tframe,orient='vertical',command=self.ticket.yview); self.ticket.configure(yscrollcommand=ts.set); ts.pack(side='right',fill='y'); self.ticket.pack(fill='both',expand=True)
        pframe=ttk.LabelFrame(right,text='4 / 預覽、風控與券商回執',padding=5); pframe.pack(fill='both',expand=True)
        o=ttk.Frame(pframe); o.pack(fill='both',expand=True); self.output=tk.Text(o,height=20,wrap='word',font=('Consolas',10),state='disabled'); osb=ttk.Scrollbar(o,orient='vertical',command=self.output.yview); self.output.configure(yscrollcommand=osb.set); osb.pack(side='right',fill='y'); self.output.pack(fill='both',expand=True)
        ttk.Button(pframe,text='預覽 / order_check（不送單）',command=self.preview_clicked).pack(fill='x',pady=5)
        ttk.Label(pframe,text='閱讀完整預覽後，輸入 DEMO 加空格再加上本機帳號。',wraplength=420).pack(anchor='w')
        self.confirm=tk.StringVar(); ttk.Entry(pframe,textvariable=self.confirm).pack(fill='x',pady=3)
        self.send_button=ttk.Button(pframe,text='確認並送出 DEMO 市價單',command=self.send_clicked,state='disabled'); self.send_button.pack(fill='x',pady=4)
        ttk.Button(pframe,text='查看本地送單紀錄',command=self.show_journal).pack(fill='x')
        ttk.Button(pframe,text='人工核對後解除未確認狀態',command=self.reconcile).pack(fill='x',pady=(4,0))
        ttk.Label(outer,text='止損估算不等於最大可能損失；成交價、滑點、跳空及成本可能超出估算。不可自動重送。',wraplength=960).pack(anchor='w',pady=(3,0))
        root.protocol('WM_DELETE_WINDOW',self.close)
    def open_quick(self):
        try:
            from quick_panel import QuickPanel
            require(not self.link and not self.bridge.running and not self.bridge.busy,'請先停止其他配對')
            self.ensure_connection()
            self.invalidate()
            panel=QuickPanel(self)
            self.root.wait_window(panel.w)
        except Exception as e: self.error(e)
    def open_link(self):
        try:
            from link_panel import Panel
            self.link=Panel(self)
            self.root.wait_window(self.link.w)
        except Exception as e: self.error(e)
        finally: self.link=None
    def log(self,text):
        self.output.configure(state='normal'); self.output.delete('1.0','end'); self.output.insert('1.0',text); self.output.configure(state='disabled')
    def invalidate(self):
        self.p=None; self.confirm.set(''); self.send_button.configure(state='disabled')
    def error(self,e):
        self.invalidate(); self.log('BLOCKED / 未送單或需核對回執\n'+str(e)); messagebox.showerror('請核對',str(e),parent=self.root)
    def choose_local(self,title,items,callback):
        w=tk.Toplevel(self.root); w.title(title); w.transient(self.root); w.geometry('740x300')
        frame=ttk.Frame(w,padding=12); frame.pack(fill='both',expand=True)
        ttk.Label(frame,text='請親自選擇正確的專用 MT5 終端／券商代號。',wraplength=685).pack(anchor='w')
        box=tk.Listbox(frame,exportselection=False,height=8); sb=ttk.Scrollbar(frame,orient='horizontal',command=box.xview); box.configure(xscrollcommand=sb.set)
        box.pack(fill='both',expand=True,pady=5); sb.pack(fill='x')
        for item in items: box.insert('end',item)
        if len(items)==1: box.selection_set(0)
        def choose():
            sel=box.curselection()
            if not sel: return
            callback(items[sel[0]]); w.destroy()
        ttk.Button(frame,text='選用（不會自動登入或下單）',command=choose).pack(anchor='e',pady=5)
    def find_terminal(self):
        items=running_terminals()
        if not items: messagebox.showinfo('未偵測到','先開啟專用 MT5；或手動選擇 terminal64.exe。',parent=self.root); return
        def picked(p): self.bridge.stop(); self.invalidate(); self.path.set(p)
        self.choose_local('已開啟的 MT5 終端',items,picked)
    def find_btc(self):
        try:
            require(not self.bridge.running,'先停止舊版配對')
            self.ensure_connection()
            choices={}
            for symbol in btc_symbols(self.api):
                d=diagnostics(self.api,symbol)
                if d['fresh']:
                    detail=f"最新 {d['age_seconds']} 秒 · 點差 {d['spread']} · 最小 {d['minimum']} 手"
                elif not d['visible']:
                    detail='未加入市場報價，選取後訂閱'
                else:
                    detail=f"未通過報價檢查 · 上次 UTC {d['tick_at']} · 相差 {d['age_seconds']} 秒"
                choices[symbol+'   |   '+detail]=symbol
            require(choices,'此終端未找到 BTC / XBT / BITCOIN 代號，請核對券商規格和伺服器。')
            def pick(label):
                try:
                    self.ensure_connection()
                    symbol=choices[label]
                    require(self.api.symbol_select(symbol,True),'無法加入市場報價')
                    self.invalidate(); self.limits['symbol'].set(symbol)
                    d=diagnostics(self.api,symbol)
                    if not d['fresh']:
                        self.log(f"{symbol} 上次報價 UTC {d['tick_at']}，相差 {d['age_seconds']} 秒。請核對商品規格的交易時段、MT5 連線及 Windows 時鐘，待報價更新再檢查。")
                    else:
                        self.log(f"{symbol} · Bid {d['bid']} / Ask {d['ask']} · 點差 {d['spread']} · 最小 {d['minimum']} 手 / 步進 {d['step']}。請核對合約、最大手數、點差及偏離，系統不會自動調高限制。")
                except Exception as e: self.error(e)
            self.choose_local('BTC 候選 · 請核對合約、幣別與交易時間，不會自動切換',list(choices),pick)
        except Exception as e: self.error(e)
    def find_gold(self):
        try:
            require(not self.bridge.running,'停止 Bridge 才能改配對商品')
            self.ensure_connection(); ai=self.api.account_info()
            require(ai is not None and ai.trade_mode in (self.api.ACCOUNT_TRADE_MODE_DEMO,getattr(self.api,'ACCOUNT_TRADE_MODE_REAL',2)),'Unsupported account type')
            items=visible_gold_symbols(self.api)
            if not items: messagebox.showinfo('未找到黃金代號','請先在 MT5 Market Watch 加入券商的黃金商品。',parent=self.root); return
            def picked(symbol): self.invalidate(); self.limits['symbol'].set(symbol)
            self.choose_local('Market Watch 黃金候選（核對合約）',items,picked)
        except Exception as e: self.error(e)
    def pick_terminal(self):
        p=filedialog.askopenfilename(title='Select dedicated MT5 terminal64.exe',filetypes=[('MT5 executable','*.exe')]);
        if p: self.bridge.stop(); self.path.set(p); self.invalidate()
    def connect(self):
        p=Path(self.path.get().strip().strip('"'))
        require(p.is_file() and p.name.lower()=='terminal64.exe','Please select exact terminal64.exe on Windows')
        self.api.shutdown(); self.conn_path=None
        require(self.api.initialize(str(p)),'MT5 initialize failed; open correct terminal and log in locally')
        self.conn_path=str(p)
        ai=self.api.account_info(); ti=self.api.terminal_info()
        require(ai is not None and ti is not None and ti.connected,'MT5 account not connected')
        require(Path(ti.path).resolve()==p.parent.resolve(),'MT5 returned a different terminal directory; stop and select the correct terminal')
        mode='DEMO' if ai.trade_mode==self.api.ACCOUNT_TRADE_MODE_DEMO else ('LIVE 真倉 · 未啟用' if ai.trade_mode==getattr(self.api,'ACCOUNT_TRADE_MODE_REAL',2) else 'BLOCKED')
        self.account.set(f'{mode} | Local account {ai.login} | {ai.server} | {ai.currency} | {ti.path}')
        return ai
    def connect_clicked(self):
        try: self.bridge.stop(); self.invalidate(); self.connect(); self.log('已連線。請設定正確商品及風控，再選「對話確認連結」。下方 JSON 操作只限 Demo。')
        except Exception as e: self.error(e)
    def ensure_connection(self):
        require(self.conn_path is not None and Path(self.conn_path)==Path(self.path.get().strip().strip('"')),'Connect to selected terminal first')
        require(self.api.terminal_info() is not None,'MT5 disconnected; connect again')
    def get_limits(self):
        values={k:v.get().strip() for k,v in self.limits.items()}
        try: x=Limits(symbol=values['symbol'],max_volume=float(values['max_volume']),risk_pct=float(values['risk_pct']),
                max_spread_price=float(values['max_spread_price']),max_drift_price=float(values['max_drift_price']),
                deviation_points=int(values['deviation_points']),cost_buffer=float(values['cost_buffer']),max_margin_fraction=float(values['max_margin_fraction']))
        except ValueError as e: raise TradeError('Local limits must be valid numeric fields') from e
        return x.check()
    def put_ticket(self,data):
        self.invalidate(); self.ticket.delete('1.0','end'); self.ticket.insert('1.0',json.dumps(data,ensure_ascii=False,indent=2))
    def import_ticket(self):
        file=filedialog.askopenfilename(filetypes=[('Order JSON','*.json')]);
        if not file: return
        try:
            require(Path(file).stat().st_size<=16384,'Order JSON exceeds 16 KB')
            data=load_ticket(Path(file).read_text(encoding='utf-8-sig')); self.put_ticket(data); self.log('Ticket imported. This is NOT approval.')
        except Exception as e: self.error(e)
    def local_ticket(self):
        win=tk.Toplevel(self.root); win.title('Create user-selected DEMO ticket'); win.transient(self.root); win.grab_set()
        fields={}; ttk.Label(win,text='自行選擇所有欄位；不由 AI 或工具決定買賣。',padding=8).grid(row=0,column=0,columnspan=2,sticky='w')
        for i,(k,txt,default) in enumerate([('symbol','Symbol',self.limits['symbol'].get()),('side','Side BUY / SELL',''),('volume','Volume lots',''),('sl','SL price',''),('tp','TP price',''),('reference_price','Reference Ask (BUY) / Bid (SELL)','')],1):
            ttk.Label(win,text=txt,padding=4).grid(row=i,column=0,sticky='w'); v=tk.StringVar(value=default); fields[k]=v; ttk.Entry(win,textvariable=v,width=25).grid(row=i,column=1,padx=8,pady=4)
        def save():
            try:
                a={k:v.get().strip() for k,v in fields.items()}
                for k in ('volume','sl','tp','reference_price'): a[k]=float(a[k])
                data=make_ticket(**a); self.put_ticket(data); self.log('Local ticket created. Preview before expiry; no order sent.'); win.destroy()
            except Exception as e: messagebox.showerror('Check fields',str(e),parent=win)
        ttk.Button(win,text='建立 5 分鐘工單',command=save).grid(row=7,column=0,columnspan=2,pady=10)
    def snapshot_clicked(self):
        try:
            self.ensure_connection(); data=export_market(self.api,self.limits['symbol'].get().strip()); p=filedialog.asksaveasfilename(defaultextension='.json',initialfile='market-snapshot.json',filetypes=[('Market JSON','*.json')]);
            if p:
                # User selected the file using OS save dialog; overwrite confirmation handled by dialog.
                Path(p).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8'); self.log('Market data exported (no account ID, equity, credentials or holdings).\n'+json.dumps({k:v for k,v in data.items() if k!='bars'},ensure_ascii=False,indent=2))
        except Exception as e: self.error(e)
    def preview_clicked(self):
        try:
            self.invalidate(); self.ensure_connection()
            ticket=load_ticket(self.ticket.get('1.0','end-1c')); self.bridge.check_ticket(ticket); limits=self.get_limits()
            self.p=preview(self.api,ticket,limits)
            self.log('PREVIEW ONLY — NO ORDER SENT\nReview all fields, account, volume, SL/TP and estimated loss.\n'+json.dumps(self.p.summary(),ensure_ascii=False,indent=2))
            self.send_button.configure(state='normal')
        except Exception as e: self.error(e)
    def send_clicked(self):
        try:
            self.ensure_connection(); require(self.p is not None,'Preview required')
            old=self.p; ticket=load_ticket(self.ticket.get('1.0','end-1c')); self.bridge.check_ticket(ticket); limits=self.get_limits(); confirm=self.confirm.get()
            require(ticket==old.ticket and limits==old.limits,'Ticket or limits changed; preview again')
            require(confirm==f'DEMO {old.account.login}','Type exact DEMO account confirmation shown in preview')
            # Deliberate local human confirmation; no automation endpoint exists.
            if not messagebox.askyesno('最後確認 / DEMO only',f'Account {old.account.login} ({old.account.server})\n{ticket["side"]} {ticket["volume"]} lots {ticket["symbol"]}\nSL {ticket["sl"]}, TP {ticket["tp"]}\nEst. loss {old.risk_estimate:.2f} {old.account.currency} (not guaranteed).\nSubmit exactly one Demo market request?',parent=self.root):
                self.invalidate(); return
            self.bridge.check_ticket(ticket)
            self.invalidate()
            result=send_approved(self.api,old,ticket,limits,self.journal,confirm)
            self.log(json.dumps(result,ensure_ascii=False,indent=2,default=str)); messagebox.showinfo('Broker result',result['state']+' — check actual trades and SL/TP in MT5. Do not retry automatically.',parent=self.root)
        except Exception as e: self.error(e)
    def show_journal(self):
        try: self.log('LOCAL ONLY — do not upload account info without redaction.\n'+json.dumps(self.journal.rows(),ensure_ascii=False,indent=2))
        except Exception as e: self.error(e)
    def reconcile(self):
        self.invalidate()
        if not messagebox.askyesno('人工核對 — 非自動確認', '只在已於 MT5 歷史及持倉核對成交、剩餘委託、SL/TP 及未完成請求後，才可解除阻塞。若仍不確定，請按否。原工單永不重送。',parent=self.root): return
        ident=simpledialog.askstring('Proposal ID','輸入本地紀錄內完整 proposal_id',parent=self.root)
        if not ident: return
        note=simpledialog.askstring('Terminal evidence','記錄你親自核對的交易歷史／倉位結果（最少12字元）',parent=self.root)
        if not note: return
        confirmation=simpledialog.askstring('Final attestation','輸入 RECONCILE '+ident,parent=self.root)
        if not confirmation: return
        try: self.journal.reconcile(ident.strip(),note,confirmation); self.show_journal()
        except Exception as e: self.error(e)
    def close(self):
        if getattr(self,"link",None): self.link.shutdown()
        self.bridge.close()
        try: self.api.shutdown()
        finally: self.root.destroy()

def main():
    root=tk.Tk()
    try:
        import MetaTrader5 as api
        Desk(root,api); root.mainloop()
    except Exception as e:
        messagebox.showerror('Trade Desk could not start',str(e),parent=root); root.destroy(); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
