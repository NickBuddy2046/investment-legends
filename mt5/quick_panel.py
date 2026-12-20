"""Local-only review. No browser, approval URL or remote confirmation."""
from pathlib import Path
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from trade_core import require
from guidance import issue, explain, report
from link_gateway import bind
from quick_trade import Quick, discover
from roundtable import ROLES
from demo_feed import matches_profile
import readiness
import review_log
from quick_mcp import Gateway, PORT, URL, credential


class QuickPanel:
    def __init__(self,desk):
        self.desk=desk
        self.demo_orders=getattr(desk,'demo_orders',False)
        self.classroom=getattr(desk,'classroom',False)
        self.code='OK'
        self.previewed=self.cancelled=False
        self.w=w=tk.Toplevel(desk.root)
        w.title('課堂練習  /  Demo 只限預覽' if self.classroom else '四大天王  ·  快速交易  /  本人確認')
        w.transient(desk.root)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.grab_set()
        self.gateway=self.server=self.view=self.binding=None
        self.timer=None
        self.options=[]
        self.asset=tk.StringVar(value=desk.limits['symbol'].get())
        self.live=tk.BooleanVar()
        self.plugin=tk.BooleanVar()
        self.pick=tk.StringVar()
        self.status=tk.StringVar(value='先掃描。選定代號後只會使用該合約，關閉視窗即停止。')
        self.detail=tk.StringVar(value='課堂練習　·　請完成一次預覽、重算及取消。' if self.classroom else '仍未啟用。只有你在此按確認才會嘗試送單。')
        self.clock=tk.StringVar()
        f=ttk.Frame(w,padding=16)
        f.pack(fill='both',expand=True)
        ttk.Label(f,text='03   核對合約   /   教學模式不送單' if self.classroom else '快速交易  /  先核對券商合約',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(f,text='輸入 BTC、黃金、外匯貨幣對，其他商品請用完整券商代號。').pack(anchor='w',pady=4)
        top=ttk.Frame(f); top.pack(fill='x')
        self.entry=ttk.Entry(top,textvariable=self.asset,width=20)
        self.entry.pack(side='left')
        self.real=ttk.Checkbutton(top,text='另行啟用 LIVE 真倉',variable=self.live)
        if self.demo_orders:
            w.title('四大天王  /  DEMO 交易  ·  本人確認後送單')
            self.preflight=ttk.Button(top,text='雙向預檢（不送單）',command=self.check_both)
            self.preflight.pack(side='right')
        if not self.classroom and not self.demo_orders: self.real.pack(side='left',padx=9)
        self.scanbutton=ttk.Button(top,text='掃描 MT5 帳戶商品',command=self.scan)
        self.scanbutton.pack(side='left')
        self.combo=ttk.Combobox(f,textvariable=self.pick,state='readonly',width=78)
        self.combo.pack(fill='x',pady=6)
        row=ttk.Frame(f); row.pack(fill='x')
        self.connect=ttk.Checkbutton(row,text='啟用本機 OpenBot MCP',variable=self.plugin)
        self.connect.pack(side='left')
        ttk.Button(row,text='插件設定',command=self.settings).pack(side='left',padx=6)
        self.strict=tk.BooleanVar(value=self.classroom)
        self.gate=ttk.Checkbutton(row,text='插件四席核票',variable=self.strict)
        self.gate.pack(side='left')
        ttk.Button(row,text='席位密鑰',command=self.keys).pack(side='left',padx=3)
        self.enable=ttk.Button(row,text='啟用此合約',command=self.start)
        self.enable.pack(side='right')
        self.asset.trace_add('write',self.reset)
        self.live.trace_add('write',self.reset)
        ttk.Label(f,textvariable=self.status,wraplength=625,foreground='#075a78').pack(anchor='w',pady=8)
        local=ttk.Frame(f); local.pack(fill='x')
        ttk.Label(local,text='手動預覽用 M15 結構止損、2R、已核准風險預算的一半').pack(side='left')
        self.manual_buttons=[]
        for side in ('BUY','SELL'):
            button=ttk.Button(local,text=side+' 預覽',command=lambda s=side:self.manual(s))
            button.pack(side='left',padx=3)
            self.manual_buttons.append(button)
        box=ttk.LabelFrame(f,text='本機預覽  /  以 MT5 回執為準',padding=12)
        box.pack(fill='both',expand=True,pady=8)
        self.label=tk.Label(box,textvariable=self.detail,font=('Segoe UI',11,'bold'),anchor='w',
                            wraplength=605,justify='left',height=8)
        self.label.pack(anchor='w',fill='x')
        ttk.Label(box,textvariable=self.clock).pack(anchor='w')
        row=ttk.Frame(f); row.pack(fill='x')
        ttk.Button(row,text='結束配對',command=self.close).pack(side='left')
        ttk.Button(row,text='取消預覽',command=self.cancel).pack(side='left',padx=5)
        ttk.Button(row,text='按最新價格重算',command=self.refresh).pack(side='left')
        self.send=ttk.Button(row,text='等待預覽',command=self.confirm,state='disabled',takefocus=False)
        if not self.classroom: self.send.pack(side='right')
        ttk.Button(row,text='複製排錯摘要',command=self.copy_report).pack(side='right',padx=3)
        ttk.Label(f,text='滑點、跳空及交易成本可能令實際損失高於估算。請勿授權 AI 操作此視窗。').pack(anchor='w',pady=5)
        tools=ttk.Frame(f)
        tools.pack(fill='x')
        ttk.Button(tools,text='連線檢查',command=self.health).pack(side='left')
        ttk.Button(tools,text='私人覆盤',command=self.history).pack(side='left',padx=4)
        self.seat_status=tk.StringVar(value='核票須啟用 MCP。研究文字及預覽只存本機。')
        ttk.Label(tools,textvariable=self.seat_status,foreground='#086952').pack(side='left')
        self.poll()

    def health(self):
        messagebox.showinfo('連線檢查',readiness.session(self.gateway),parent=self.w)

    def history(self):
        try:
            require(self.gateway,'請先啟用合約')
            review_log.review(self.w,self.gateway.quick)
        except Exception as e:
            self.error(e)

    def keys(self):
        if self.gateway:
            messagebox.showinfo('席位設定','請先結束配對，在私人畫面設定。',parent=self.w)
            return
        role=simpledialog.askstring('選取研究席位','請先停止投影。每個 Bot 只配置自己的一份。輸入下列其中一個名稱\n'+'   /   '.join(ROLES),parent=self.w)
        if not role: return
        role=role.strip().lower()
        if role not in ROLES:
            messagebox.showwarning('未選席位','請核對英文名稱。',parent=self.w)
            return
        try:
            if messagebox.askyesno('私人畫面',URL+'\n顯示 '+role+' 專用密鑰？只填入該席位的插件連線，勿貼入聊天。',parent=self.w):
                simpledialog.askstring(role,'只供本人複製，不要共用。',initialvalue=credential(role=role),parent=self.w)
            elif messagebox.askyesno('重設密鑰','確定重設 '+role+'？原有插件須重新設定。',parent=self.w):
                credential(True,role)
        except Exception as e:
            self.error(e)

    def reset(self,*args):
        self.options=[]
        self.pick.set('')
        self.combo.configure(values=())

    def error(self,e):
        self.code=issue(e)
        if self.demo_orders and self.code=='R05':
            self.status.set(str(e))
            return
        self.status.set(explain(self.code) if self.classroom or self.code!='X00' else 'X00  ·  '+str(e))

    def copy_report(self):
        g=self.gateway
        data=report(self.code,classroom=self.classroom,active=g and not g.quick.closed,
                    plugin=self.server is not None,scanned=self.options,previewed=self.previewed,cancelled=self.cancelled)
        self.w.clipboard_clear()
        self.w.clipboard_append(data)
        messagebox.showinfo('排錯摘要已複製','只含版本、步驟及錯誤碼。請核對後才分享。\n'+data,parent=self.w)

    def settings(self):
        try:
            if messagebox.askyesno('OpenBot 本機設定',URL+'\n只供同機 Server。只授權主持人查行情及請求預覽。\n在私人畫面顯示 Bearer token？只貼入插件密鑰欄，不要發到對話。',parent=self.w):
                simpledialog.askstring('只供本人複製','下方為插件專用 token。編輯此欄不會更改 token。',initialvalue=credential(),parent=self.w)
            elif not self.gateway and messagebox.askyesno('更換插件密鑰','更換後原有插件要重新安裝。確定更換？',parent=self.w):
                credential(True)
                self.status.set('已更換密鑰')
        except Exception as e: self.error(e)

    def scan(self):
        if self.gateway: return
        self.reset()
        try:
            d=self.desk
            d.ensure_connection()
            require(not (self.classroom or self.demo_orders) or not self.live.get(),'教學模式只接受 Demo')
            b=bind(d.api,'LIVE' if self.live.get() else 'DEMO')
            require(Path(b.path).resolve()==Path(d.conn_path).resolve().parent,'Wrong terminal')
            self.binding=b
            items=discover(d.api,b,self.asset.get())
            self.options=list(items.values())
            names=[f'{i.name}  |  {i.currency_base}/{i.currency_profit}  |  合約 {i.trade_contract_size:g}  |  最小 {i.volume_min:g} 手  |  {i.description}' for i in self.options]
            names=[name+'  ·  BTC 規格核對' if matches_profile(b,i) else name for i,name in zip(self.options,names)]
            self.combo.configure(values=names)
            if len(names)==1: self.combo.current(0)
            self.code='OK'
            who='教學 Demo' if self.classroom else f'{b.mode}  ·  {b.account.login}  ·  {b.account.server}'
            self.status.set(f'{who}  ·  找到 {len(names)} 個候選，請核對合約。')
        except Exception as e: self.error(e)

    def checking(self):
        self.status.set('核對最新 Tick 與 M15 時間，約需 1–10 秒。')
        self.w.update_idletasks()

    def check_both(self):
        if not self.demo_orders or self.gateway: return
        self.detail.set('只向券商預檢，不建立待確認單。')
        try:
            from demo_orders import probe
            require(0<=self.combo.current()<len(self.options),'請掃描並選擇一個合約')
            i=self.options[self.combo.current()]
            self.checking()
            result=probe(self.desk,self.binding,i,self.asset.get())
            self.status.set('Demo  ·  '+i.name+'  ·  雙向 order_check 通過，未送單。')
            self.code='OK'
            self.detail.set(result)
        except Exception as e:
            self.error(e)
            self.detail.set('預檢未完成，未送單。請先核對原因。\n'+str(e))

    def start(self):
        if self.gateway: return
        try:
            require(0<=self.combo.current()<len(self.options),'請掃描並選擇一個合約')
            i=self.options[self.combo.current()]
            b=self.binding
            limits=self.desk.get_limits()
            require(not self.demo_orders or (b.mode=='DEMO' and not self.live.get()),'只接受 Demo')
            label=f'{b.mode} {b.account.login}'
            notice='真實資金有損失風險。' if self.live.get() else '只限 Demo。'
            notice+=('\n准許同機插件讀取此合約行情及請求預覽。' if self.plugin.get() else '\n只在本機手動預覽。')
            strict=self.plugin.get() and self.strict.get()
            notice+='\n核票開啟，須四席同向。手動預覽停用。' if strict else '\n未啟用四席核票。'
            notice+='\n最近 200 項研究文字與預覽保存在本機。請勿填寫私隱。'
            if self.classroom:
                require(b.mode=='DEMO' and not self.live.get(),'教學模式只接受 Demo')
                if not messagebox.askokcancel('啟用教學預覽',f'只供 Demo 試算，沒有送單功能。\n{i.name} · 合約 {i.trade_contract_size} · {i.currency_profit}\n會加入市場報價。{notice}',parent=self.w): return
                answer=label
            else:
                answer=simpledialog.askstring('本人啟用 · 最長 8 小時',
                f'{notice}\n{label} · {b.account.server} · {b.account.currency}\n{i.name}  {i.description}\n合約大小 {i.trade_contract_size} · 報價盈虧幣別 {i.currency_profit}\n'
                f'手數上限 {limits.max_volume} · 風險上限 {limits.risk_pct}%\n點差上限 {limits.max_spread_price} · 偏離上限 {limits.max_drift_price}\n'
                f'會將所選合約加入市場報價。每次本人按確認才送單。\n同意請輸入 {label}',parent=self.w)
            if answer is None: return
            if matches_profile(b,i): self.checking()
            q=Quick(self.desk.api,b,limits,self.desk.journal,self.asset.get(),i,answer,classroom=self.classroom)
            seats={r:credential(role=r) for r in ROLES} if strict else None
            g=Gateway(q,credential() if self.plugin.get() else '',seats)
            if self.plugin.get():
                from waitress import create_server
                self.server=create_server(g,host='127.0.0.1',port=PORT,threads=2,clear_untrusted_proxy_headers=False,
                    channel_timeout=15,max_request_body_size=8192,max_request_header_size=8192,expose_tracebacks=False)
                threading.Thread(target=self.server.run,daemon=True).start()
            self.gateway=g
            if self.demo_orders: self.preflight.configure(state='disabled')
            if strict:
                for button in self.manual_buttons: button.configure(state='disabled')
            for widget in (self.gate,self.connect,self.enable,self.real,self.entry,self.scanbutton,self.combo):
                widget.configure(state='disabled')
            self.code='OK'
            who='教學 Demo' if self.classroom else f'{label} · {b.account.server}'
            self.status.set(f'{who} · {q.symbol}  |  '+(URL if self.server else '本機模式'))
            self.detail.set('已啟用，等待預覽。'+(f'  已核對券商時間差 {q.api.offset} 秒。' if matches_profile(b,i) else ''))
        except Exception as e: self.error(e)

    def manual(self,side):
        try:
            require(self.gateway,'請先啟用合約')
            with self.gateway.lock:
                q=self.gateway.quick
                require(q.pending is None,'已有待核對預覽')
                require(not q.ballot,'四席核票模式停用手動預覽')
                q.build(side,dict(method='swing',rr=2,risk_share=.5))
                self.show()
        except Exception as e: self.error(e)

    def clear(self):
        self.view=None
        self.send.configure(state='disabled',text='等待預覽')
        self.clock.set('')

    def show(self):
        q=self.gateway.quick
        v,rule,expiry=q.pending
        t=v.ticket
        mode=t['mode']
        self.view=v
        self.code='OK'
        self.status.set(('教學 Demo' if self.classroom else q.b.mode)+' · '+q.symbol+'   /   預覽已通過本機檢查')
        self.previewed=True
        self.cancelled=False
        self.label.configure(fg='#ad1425' if mode=='LIVE' else '#113d58')
        method='M15 結構' if rule['method']=='swing' else f"ATR × {rule['atr']}"
        who='教學 Demo  ·  無送單功能' if self.classroom else f'{mode}  ·  {v.account.login}  ·  {v.account.server}'
        self.detail.set(who+'\n'
            f"{t['symbol']}   {t['side']}   {t['volume']} 手  ·  市價參考 {v.price:.12g}\n"
            f"SL {t['sl']:.12g}     TP {t['tp']:.12g}   ·   {method}  目標 {rule['rr']:g}R\n"
            f"估算損失 {v.risk_estimate:.2f} {v.account.currency}  /  預算 {v.risk_budget*rule['risk_share']:.2f}\n"
            f"保證金 {v.margin:.2f}  ·  點差 {v.spread:.10g}  ·  偏離上限 {v.limits.max_drift_price:g}\n"
            f"核對時間 {v.checked_at:%H:%M:%S} UTC  ·  尚未送單")
        if not self.classroom: self.send.configure(state='disabled',text=f"確認送出 {mode} {t['side']}")
        self.ready=time.monotonic()+1
        self.w.deiconify()
        self.w.lift()

    def poll(self):
        g=self.gateway
        if g and g.lock.acquire(blocking=False):
            try:
                q=g.quick
                ballot=g.ballot
                hint='未啟用四席核票'
                if ballot:
                    left=max(0,int(ballot.until-time.monotonic()))
                    hint='四席核票   '+str(len(ballot.votes))+'/4   ·   '+(str(left)+' 秒' if left else '等待新一輪')
                    if ballot.final_id:
                        hint+='   /   '+(ballot.allowed or '觀望')
                self.seat_status.set('覆盤紀錄不完整，請檢查磁碟。' if q.log_failed else hint)
                if g.problem:
                    self.code=g.problem
                    self.status.set(explain(g.problem))
                    g.problem=None
                if q.closed or time.monotonic()>=q.deadline:
                    q.stop()
                    self.code='P02'
                    self.clear()
                    self.detail.set('已停止或帳戶有變，請結束配對並重新掃描。')
                elif q.pending:
                    if q.pending[0] is not self.view: self.show()
                    left=q.pending[2]-time.monotonic()
                    self.clock.set(f'預覽剩餘 {max(0,int(left))} 秒' if left>0 else '已過期，請重算或取消。')
                    if not self.classroom: self.send.configure(state='normal' if left>0 and time.monotonic()>=self.ready else 'disabled')
            finally: g.lock.release()
        self.timer=self.w.after(200,self.poll)

    def refresh(self):
        if not self.gateway or not self.view: return
        with self.gateway.lock:
            self.clear()
            try:
                self.gateway.quick.refresh()
                self.show()
            except Exception as e:
                self.error(e)
                self.detail.set('舊預覽已失效，請重新掃描及分析。')

    def cancel(self):
        if not self.gateway: return
        with self.gateway.lock:
            if self.view and self.gateway.quick.pending: self.cancelled=True
            self.gateway.quick.cancel()
            self.clear()
            self.detail.set('已取消預覽。')

    def confirm(self):
        if self.classroom: return
        if self.demo_orders and (self.live.get() or not self.gateway or self.gateway.quick.b.mode!='DEMO'): return
        if not self.gateway or not self.view or time.monotonic()<self.ready: return
        with self.gateway.lock:
            shown=self.view
            self.clear()
            try:
                result=self.gateway.quick.approve_here(shown)
                state=result['state']
                title={'DONE':'已收到成交回執，請核對持倉與 SL/TP','PARTIAL':'部分成交，未成交餘額勿重送','UNKNOWN':'未能確認結果，請查持倉及歷史','PLACED':'已受理，仍待核對成交','REJECTED':'遭拒絕，請核對回報碼'}.get(state,'請核對紀錄')
                self.code='R04' if state in ('PARTIAL','UNKNOWN','PLACED') else 'OK'
                receipt=result['broker_result']
                self.detail.set(f"{state}  ·  {title}\n回報碼 {receipt.get('retcode')}  ·  成交編號 {receipt.get('deal')}\n回報價 {receipt.get('price')}  ·  手數 {receipt.get('volume')}\n請勿重複送單。")
            except Exception as e:
                self.error(e)
                self.detail.set('已停止，請先查 MT5 及本機紀錄，切勿重送。\n'+str(e))

    def close(self):
        if self.timer: self.w.after_cancel(self.timer)
        if self.gateway:
            self.gateway.enabled=False
            with self.gateway.lock: self.gateway.quick.stop()
        if self.server: self.server.close()
        self.w.destroy()

