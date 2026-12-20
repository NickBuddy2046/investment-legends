"""Windows-only setup for the independent approval channel."""
import json, queue, threading, time, sys, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler
from link_gateway import LOCAL, TUNNEL, Session, bind, check_origin
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills'/'legends-execution'/'scripts'))
import local_pair
from trade_core import require, TradeError
from managed import QuickTunnel

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def verify(s):
    opener=build_opener(ProxyHandler({}),NoRedirect())
    for attempt in range(8):
        if s.closed.is_set(): return
        try:
            with opener.open(s.origin+'/health',timeout=4) as r:
                if json.loads(r.read(1024)).get('instance')==s.id: return
        except Exception: pass
        if attempt<7: s.closed.wait(1)
    raise TradeError('無法核對 HTTPS 端點。請檢查網域、TLS、Host 及 Tunnel 路由。')

class Panel:
    def __init__(self,desk):
        self.desk=desk; self.server=None; self.tunnel=None; self.session=None
        self.events=queue.Queue(); self.busy=False
        desk.bridge.close(); desk.invalidate(); desk.ensure_connection()
        w=self.w=tk.Toplevel(desk.root); w.transient(desk.root); w.grab_set()
        w.title('Investment Legends · 對話確認連結'); w.geometry('750x675')
        w.protocol('WM_DELETE_WINDOW',self.close)
        f=ttk.Frame(w,padding=16); f.pack(fill='both',expand=True)
        ttk.Label(f,text='AI 工單  /  本人確認  /  MT5 市價開倉',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(f,text='先核對主畫面上的商品及風控。啟動後鎖定帳戶、終端、商品及風控，最長 8 小時。關閉視窗會停止接單，已送出的交易不會撤回。',wraplength=690).pack(anchor='w',pady=7)
        self.live=tk.BooleanVar(value=False)
        self.real=ttk.Checkbutton(f,text='另行啟用 LIVE 真倉（涉及真實資金，每次配對須重新啟用）',variable=self.live)
        self.real.pack(anchor='w')
        self.council=tk.BooleanVar(value=False)
        ttk.Checkbutton(f,text='四大天王試算 · 允許按市場結構或波幅計止損、按本地風控計手數，每筆仍需本人確認',variable=self.council).pack(anchor='w')
        self.kind=tk.StringVar(value='local')
        for key,label in [('local','本機自動配對（推薦）· 同一 Windows 用戶的 AI 及 MT5，免填網址、免設 HTTPS'),('quick','進階 · 雲端 Demo 測試，須安裝 cloudflared'),('fixed','固定 HTTPS · 將專用網域反向代理至 http://127.0.0.1:8766，保留原 Host')]:
            ttk.Radiobutton(f,text=label,variable=self.kind,value=key).pack(anchor='w',pady=2)
        self.url=tk.StringVar(); url_entry=ttk.Entry(f,textvariable=self.url)
        url_entry.pack(fill='x',pady=3)
        self.button=ttk.Button(f,text='核對 MT5 及啟動配對',command=self.start); self.button.pack(fill='x',pady=6)
        self.status=tk.StringVar(value='未啟動。AI 只能查行情、建立草案及讀取精簡回執。')
        ttk.Label(f,textvariable=self.status,wraplength=690,foreground='#155e58').pack(anchor='w',pady=6)
        self.values=[]; self.auto_rows=[]
        for label in ('LEGENDS_LINK_URL','LEGENDS_DRAFT_TOKEN（只存 AI secret）','本人確認密碼（不要給 AI）'):
            row=ttk.Frame(f); row.pack(fill='x',pady=4)
            self.auto_rows.append(row)
            ttk.Label(row,text=label,width=36).pack(side='left')
            v=tk.StringVar(); self.values.append(v)
            ttk.Entry(row,textvariable=v,state='readonly',show='*' if len(self.values)>1 else '').pack(side='left',expand=True,fill='x')
            ttk.Button(row,text='顯示',command=lambda a=label,b=v:self.show(a,b)).pack(side='left')
        self.help=tk.StringVar()
        ttk.Label(f,textvariable=self.help,wraplength=690).pack(anchor='w',pady=5)
        row=ttk.Frame(f); row.pack(fill='x',pady=3)
        self.review=ttk.Button(row,text='在本機瀏覽器開啟待確認工單',state='disabled',command=self.open_review)
        self.review.pack(side='left',fill='x',expand=True)
        self.cancel=ttk.Button(row,text='取消待確認工單',state='disabled',command=self.cancel_pending)
        self.cancel.pack(side='right',padx=5)
        def select(*_):
            local=self.kind.get()=='local'
            if self.kind.get()=='fixed': url_entry.pack(before=self.button,fill='x',pady=3)
            else: url_entry.pack_forget()
            for row in self.auto_rows[:2]:
                if local: row.pack_forget()
                else: row.pack(before=self.auto_rows[2],fill='x',pady=4)
            self.help.set('本機模式 · 啟動後可請 AI 查報價。待確認時按「顯示」查看 8 位確認碼，只在本機 127.0.0.1:18766 的工單頁輸入。不要將確認碼交給 AI。' if local else '雲端模式 · 前兩項存入 AI 的安全設定。第三項只在本人核實網域後輸入確認頁。')
        self.kind.trace_add('write',select); select()
        ttk.Button(f,text='立即停止接單並關閉',command=self.close).pack(fill='x',pady=4)
        self.timer=w.after(250,self.poll)
    def cancel_pending(self):
        s=self.session
        if not s or not s.lock.acquire(False): return
        try:
            s.expire()
            for item in s.items.values():
                if item.state=='PENDING':
                    item.state='CANCELLED'; item.nonce=''
        finally: s.lock.release()
    def open_review(self):
        s=self.session
        if not s or not s.local or not s.lock.acquire(False): return
        try:
            s.guard(); s.expire()
            key=next((x.link for x in s.items.values() if x.state=='PENDING'),None)
        except TradeError: return
        finally: s.lock.release()
        if key: webbrowser.open(LOCAL+'/review/'+key)
    def show(self,label,v):
        if not v.get(): return
        box=tk.Toplevel(self.w); box.transient(self.w); box.title(label)
        ttk.Label(box,text=label,padding=10).pack()
        entry=ttk.Entry(box,textvariable=v,width=62,state='readonly'); entry.pack(padx=15)
        ttk.Button(box,text='關閉',command=box.destroy).pack(pady=8)
        box.grab_set(); box.protocol('WM_DELETE_WINDOW',box.destroy)
        box.after(30000,box.destroy); self.w.wait_window(box)
        if self.w.winfo_exists(): self.w.grab_set()
    def start(self):
        if self.busy or self.session: return
        try:
            from waitress import create_server
            mode='LIVE' if self.live.get() else 'DEMO'; kind=self.kind.get()
            require(kind in ('local','fixed','quick') and (mode=='DEMO' or kind!='quick'),'真倉請選本機或固定 HTTPS')
            self.desk.ensure_connection()
            b=bind(self.desk.api,mode); limits=self.desk.get_limits()
            require(Path(b.path).resolve()==Path(self.desk.conn_path).resolve().parent,'Wrong terminal')
            origin=self.url.get().strip().rstrip('/') if kind=='fixed' else (LOCAL if kind=='local' else TUNNEL)
            if kind=='fixed': require(origin.startswith('https://'),'請輸入完整 HTTPS 網址')
            check_origin(origin,mode)
            a=b.account
            label=f'{mode} {a.login}'
            warning='真實資金可能損失。' if mode=='LIVE' else '只限模擬帳戶。'
            notice='只限同一電腦。會授權同一 Windows 用戶的程式查行情和建立草案。請勿讓 AI 操控確認頁或工作台。' if kind=='local' else '僅使用可信專用網域。代理服務可接觸行情、帳戶預覽及批准資料。'
            council=self.council.get()
            notice+='\n四大天王試算'+('已開啟。AI 可選擇止損方式、目標倍數及風險份額。' if council else '已關閉。')
            notice+=f' 點差上限 {limits.max_spread_price} / 偏離 {limits.max_drift_price}（價格差額）'
            response=simpledialog.askstring('本機啟用授權',f'{warning}\n{label} · {a.server} · {a.currency}\n{limits.symbol} · 上限 {limits.max_volume} lots · 風險 {limits.risk_pct}%\n{origin if kind!="quick" else "臨時公開 HTTPS 測試"}\n{notice}\n每次在連結頁親自確認後，電腦會自動送單。\n如你獲授權分享行情及同意以上設定，請輸入 {label}',parent=self.w)
            if response is None: return
            s=Session(self.desk.api,b,limits,self.desk.journal,origin,response,council=council)
            self.session=s
            server=create_server(s,host='127.0.0.1',port=18766 if s.local else 8766,threads=3,clear_untrusted_proxy_headers=not s.local,connection_limit=24,
                channel_timeout=20,max_request_body_size=4096,max_request_header_size=8192,expose_tracebacks=False)
            self.server=server
            threading.Thread(target=server.run,daemon=True).start()
            tunnel=self.tunnel=QuickTunnel() if kind=='quick' else None
            if tunnel: tunnel.start(TUNNEL)
            self.button.configure(state='disabled'); self.busy=True
            for c in self.real.master.winfo_children():
                if isinstance(c,(ttk.Checkbutton,ttk.Radiobutton,ttk.Entry)): c.configure(state='disabled')
            self.status.set('正在驗證端點，暫不接受工單…')
            def run():
                try:
                    if tunnel:
                        s.origin=tunnel.wait_url(); check_origin(s.origin,s.mode)
                    verify(s); self.events.put('OK')
                except Exception as ex: self.events.put(str(ex))
            threading.Thread(target=run,daemon=True).start()
        except Exception as ex:
            self.shutdown()
            messagebox.showerror('未啟動',str(ex),parent=self.w)
            if self.busy: self.close()
    def poll(self):
        s=self.session
        if s and self.busy and not self.events.empty():
            msg=self.events.get_nowait()
            if msg!='OK':
                self.shutdown(); messagebox.showerror('配對失敗',msg,parent=self.w); self.close(); return
            if s.local:
                try:
                    require(local_pair.LOCAL==LOCAL,'Local origin mismatch')
                    local_pair.save(s.id,s.token)
                except Exception:
                    self.shutdown()
                    messagebox.showerror('未啟動','無法建立此 Windows 使用者的本機配對。請檢查本機資料夾權限及 Windows DPAPI。',parent=self.w)
                    self.close(); return
            self.busy=False; s.enabled=True
            for v,val in zip(self.values,[s.origin,'' if s.local else s.token,s.password]): v.set(val)
        if s and s.enabled and s.lock.acquire(False):
            try:
                s.guard(); s.check_account(); s.expire()
                if self.tunnel: require(self.tunnel.process.poll() is None,'Tunnel closed')
                last=next(reversed(s.items.values()),None)
                state=last.state if last else '等待工單'
                self.cancel.configure(state='normal' if state=='PENDING' else 'disabled')
                self.review.configure(state='normal' if s.local and state=='PENDING' else 'disabled')
                self.status.set(f'{s.mode} 已啟動 · {s.b.account.login} · {s.symbol} · {state} · 剩餘 {max(0,int(s.deadline-time.monotonic()))} 秒')
            except Exception:
                s.stop()
            finally: s.lock.release()
        if s and s.closed.is_set():
            self.shutdown(); messagebox.showwarning('已停止接單','連線中斷、帳戶變更、驗證失敗或配對到期。請先核對 MT5。',parent=self.w); self.close(); return
        self.timer=self.w.after(1000,self.poll)
    def shutdown(self):
        s=self.session
        if s:
            s.stop()
            if s.local: local_pair.clear(s.id)
        if self.tunnel: self.tunnel.stop(); self.tunnel=None
        if self.server:
            self.server.close(); self.server.task_dispatcher.shutdown(); self.server=None
        if s:
            with s.lock: s.password=s.token=''
        self.session=None
        for v in self.values: v.set('')
    def close(self):
        self.w.after_cancel(self.timer); self.shutdown()
        self.w.destroy()
