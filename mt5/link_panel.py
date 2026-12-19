"""Windows-only setup for the independent approval channel."""
import json, queue, threading, time
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler
from link_gateway import LOCAL, Session, bind, check_origin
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
        w.title('Investment Legends · 對話確認連結'); w.geometry('740x615')
        w.protocol('WM_DELETE_WINDOW',self.close)
        f=ttk.Frame(w,padding=16); f.pack(fill='both',expand=True)
        ttk.Label(f,text='AI 工單  /  本人確認  /  MT5 市價開倉',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(f,text='先核對主畫面上的商品及風控。啟動後鎖定帳戶、終端、商品及風控，最長 8 小時。關閉視窗會停止接單，已送出的交易不會撤回。',wraplength=690).pack(anchor='w',pady=7)
        self.live=tk.BooleanVar(value=False)
        self.real=ttk.Checkbutton(f,text='另行啟用 LIVE 真倉（涉及真實資金，必須使用自己管理的固定 HTTPS）',variable=self.live)
        self.real.pack(anchor='w')
        self.kind=tk.StringVar(value='quick')
        for key,label in [('quick','雲端 Demo 測試 · 自動建立臨時 Cloudflare Tunnel（須已安裝 cloudflared）'),('local','同一台 Windows 測試 · 僅 Demo，瀏覽器亦要在此機開啟'),('fixed','固定 HTTPS · 將專用網域反向代理至 http://127.0.0.1:8766，保留原 Host')]:
            ttk.Radiobutton(f,text=label,variable=self.kind,value=key).pack(anchor='w',pady=2)
        self.url=tk.StringVar(); ttk.Entry(f,textvariable=self.url).pack(fill='x',pady=3)
        self.button=ttk.Button(f,text='核對 MT5 及啟動配對',command=self.start); self.button.pack(fill='x',pady=6)
        self.status=tk.StringVar(value='未啟動。AI 只能查行情、建立草案及讀取精簡回執。')
        ttk.Label(f,textvariable=self.status,wraplength=690,foreground='#155e58').pack(anchor='w',pady=6)
        self.values=[]
        for label in ('LEGENDS_LINK_URL','LEGENDS_DRAFT_TOKEN（只存 AI secret）','本人確認密碼（不要給 AI）'):
            row=ttk.Frame(f); row.pack(fill='x',pady=4)
            ttk.Label(row,text=label,width=36).pack(side='left')
            v=tk.StringVar(); self.values.append(v)
            ttk.Entry(row,textvariable=v,state='readonly',show='*' if len(self.values)>1 else '').pack(side='left',expand=True,fill='x')
            ttk.Button(row,text='顯示',command=lambda a=label,b=v:self.show(a,b)).pack(side='left')
        ttk.Label(f,text='只把前兩項放入 AI 的安全設定。第三項只在本人核實網域後輸入確認頁。不要截圖或貼入對話。更換帳戶前請停止配對。',wraplength=690).pack(anchor='w',pady=5)
        ttk.Button(f,text='立即停止接單並關閉',command=self.close).pack(fill='x',pady=4)
        self.timer=w.after(250,self.poll)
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
            require(mode=='DEMO' or kind=='fixed','真倉必須選固定 HTTPS')
            self.desk.ensure_connection()
            b=bind(self.desk.api,mode); limits=self.desk.get_limits()
            require(Path(b.path).resolve()==Path(self.desk.conn_path).resolve().parent,'Wrong terminal')
            origin=self.url.get().strip().rstrip('/') if kind=='fixed' else LOCAL
            if kind=='fixed': require(origin.startswith('https://'),'請輸入完整 HTTPS 網址')
            check_origin(origin,mode)
            a=b.account
            label=f'{mode} {a.login}'
            warning='真實資金可能損失。' if mode=='LIVE' else '只限模擬帳戶。'
            response=simpledialog.askstring('本機啟用授權',f'{warning}\n{label} · {a.server} · {a.currency}\n{limits.symbol} · 上限 {limits.max_volume} lots · 風險 {limits.risk_pct}%\n{origin if kind!="quick" else "臨時公開 HTTPS 測試"}\n僅使用可信專用網域。代理服務可接觸行情、帳戶預覽及批准資料。\n每次在連結頁親自確認後，電腦會自動送單。\n如你獲授權分享行情及同意以上設定，請輸入 {label}',parent=self.w)
            if response is None: return
            s=Session(self.desk.api,b,limits,self.desk.journal,origin,response)
            self.session=s
            server=create_server(s,host='127.0.0.1',port=8766,threads=3,connection_limit=24,
                channel_timeout=20,max_request_body_size=4096,max_request_header_size=8192,expose_tracebacks=False)
            self.server=server
            threading.Thread(target=server.run,daemon=True).start()
            tunnel=self.tunnel=QuickTunnel() if kind=='quick' else None
            if tunnel: tunnel.start(LOCAL)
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
            self.busy=False; s.enabled=True
            for v,val in zip(self.values,[s.origin,s.token,s.password]): v.set(val)
        if s and s.enabled and s.lock.acquire(False):
            try:
                s.guard(); s.check_account(); s.expire()
                if self.tunnel: require(self.tunnel.process.poll() is None,'Tunnel closed')
                last=next(reversed(s.items.values()),None)
                state=last.state if last else '等待工單'
                self.status.set(f'{s.mode} 已啟動 · {s.b.account.login} · {s.symbol} · {state} · 剩餘 {max(0,int(s.deadline-time.monotonic()))} 秒')
            except Exception:
                s.stop()
            finally: s.lock.release()
        if s and s.closed.is_set():
            self.shutdown(); messagebox.showwarning('已停止接單','連線中斷、帳戶變更、驗證失敗或配對到期。請先核對 MT5。',parent=self.w); self.close(); return
        self.timer=self.w.after(1000,self.poll)
    def shutdown(self):
        s=self.session
        if s: s.stop()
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
