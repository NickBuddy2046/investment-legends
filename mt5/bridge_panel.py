"""Opt-in Windows desk connector. Only local UI may approve/send orders.
Networking runs in a worker thread; Tk and broker access stay on UI thread.
"""
from contextlib import closing
import json
import math
from pathlib import Path
import queue
import sqlite3
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'bridge'))
from client import Client, BridgeError, begin_pairing, valid_pairing
from managed import ManagedRelay, QuickTunnel, verify_origin, STATE
from trade_core import require, load_ticket, validate_ticket, utc_now
from snapshot import export_market

class ReceiptCache:
    """Tracks remote IDs and receipt outbox without storing token or account information."""
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.db()) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS remote (origin TEXT NOT NULL,id TEXT NOT NULL,ticket TEXT NOT NULL,receipt TEXT,synced INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(origin,id))')
            if 'pairing_id' not in {r[1] for r in c.execute('PRAGMA table_info(remote)')}:
                c.execute('ALTER TABLE remote ADD COLUMN pairing_id TEXT')
    def db(self):
        c=sqlite3.connect(self.path,timeout=3); c.execute('PRAGMA synchronous=FULL'); return c
    def remember(self,origin,ticket,pairing_id):
        require(valid_pairing(pairing_id),'Missing remote pairing identity')
        ident=ticket['proposal_id']; raw=json.dumps(ticket,sort_keys=True,allow_nan=False)
        with closing(self.db()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            rows=c.execute('SELECT origin,ticket,pairing_id FROM remote WHERE id=?',(ident,)).fetchall()
            require(all(o==origin and json.loads(t)==ticket and pair==pairing_id for o,t,pair in rows),'Remote proposal ID belongs to an old pairing or different draft')
            c.execute('INSERT OR IGNORE INTO remote(origin,id,ticket,pairing_id) VALUES (?,?,?,?)',(origin,ident,raw,pairing_id))
    def check_ticket(self,ticket,origin=None,pairing_id=None):
        ident=ticket['proposal_id']
        with closing(self.db()) as c:
            for bound_origin,raw,receipt,bound_pair in c.execute('SELECT origin,ticket,receipt,pairing_id FROM remote WHERE id=?',(ident,)):
                require(json.loads(raw)==ticket,'Remote draft changed; ask for a new proposal ID')
                require(receipt is None,'Remote draft already handled; never reuse this ID')
                require(valid_pairing(pairing_id) and bound_pair==pairing_id and bound_origin==origin,'Remote draft belongs to an ended or different pairing; request a new draft')
    def is_remote(self,ident):
        with closing(self.db()) as c: return c.execute('SELECT 1 FROM remote WHERE id=? LIMIT 1',(ident,)).fetchone() is not None
    def known(self,origin,ident):
        with closing(self.db()) as c: return c.execute('SELECT receipt,synced FROM remote WHERE origin=? AND id=?',(origin,ident)).fetchone()
    def has_declined(self,ident):
        with closing(self.db()) as c:
            return any(json.loads(row[0])['state']=='DECLINED' for row in c.execute('SELECT receipt FROM remote WHERE id=? AND receipt IS NOT NULL',(ident,)))
    def record(self,origin,receipt):
        ident=receipt['proposal_id']; raw=json.dumps(receipt,sort_keys=True,allow_nan=False)
        with closing(self.db()) as c,c:
            row=c.execute('SELECT receipt FROM remote WHERE origin=? AND id=?',(origin,ident)).fetchone()
            require(row is not None,'Unknown remote proposal')
            if row[0] is not None:
                require(json.loads(row[0])==receipt,'Receipt already recorded; do not alter or resend trade')
            else: c.execute('UPDATE remote SET receipt=? WHERE origin=? AND id=?',(raw,origin,ident))
    def mark_synced(self,origin,ident):
        with closing(self.db()) as c,c: c.execute('UPDATE remote SET synced=1 WHERE origin=? AND id=? AND receipt IS NOT NULL',(origin,ident))
    def recover(self,origin,journal):
        """Only redacted broker result fields from the local durable journal. Never call broker."""
        with closing(self.db()) as c:
            ids=[r[0] for r in c.execute('SELECT id FROM remote WHERE origin=? AND receipt IS NULL',(origin,))]
        for ident in ids:
            row=journal.lookup(ident)
            if row is not None:
                self.record(origin,redacted(ident,row[0],row[1]))
    def pending(self,origin):
        with closing(self.db()) as c:
            return [json.loads(r[0]) for r in c.execute('SELECT receipt FROM remote WHERE origin=? AND synced=0 AND receipt IS NOT NULL ORDER BY rowid LIMIT 5',(origin,))]


def redacted(ident,state,result_json):
    try: result=json.loads(result_json) if result_json else {}
    except (ValueError,TypeError): result={}
    if not isinstance(result,dict): result={}
    if state in ('SENDING','RECONCILED') or state not in ('DONE','PARTIAL','PLACED','UNKNOWN','REJECTED','BLOCKED'): state='UNKNOWN'
    ret=result.get('retcode'); ret=ret if type(ret) is int and 0<=ret<=2**31-1 else None
    out={'proposal_id':ident,'state':state,'retcode':ret,'price':None,'volume':None}
    for k in ('price','volume'):
        n=result.get(k)
        try:
            if type(n) in (int,float) and math.isfinite(n) and n>=0: out[k]=n
        except OverflowError: pass
    if state=='DONE' and not (ret==10009 and out['price'] and out['volume']): out['state']='UNKNOWN'
    return out


def exchange(client,snapshot,receipts):
    """HTTP only; no terminal, order_send, or Tk access."""
    errors=[]; synced=[]; ticket=None; inbox_ok=False; published=False
    if snapshot is not None:
        try:
            result=client.call('POST','/v1/desk/snapshot',snapshot)
            if result.get('ok') is not True or result.get('pairing_id')!=client.pairing_id: raise BridgeError('Snapshot not accepted in current pairing')
            published=True
        except BridgeError as e: errors.append(str(e))
    for receipt in receipts:
        try:
            result=client.call('POST','/v1/desk/receipt',receipt)
            if result.get('receipt')!=receipt: raise BridgeError('Receipt not confirmed')
            synced.append(receipt['proposal_id'])
        except BridgeError as e: errors.append(str(e)); break
    try:
        r=client.call('GET','/v1/desk/inbox'); ticket=r['ticket']; inbox_ok=True
        if r.get('pairing_id')!=client.pairing_id: raise BridgeError('Inbox pairing mismatch')
        if ticket is not None and not isinstance(ticket,dict): raise BridgeError('Invalid inbox')
    except (BridgeError,KeyError) as e: errors.append('Inbox unavailable'); inbox_ok=False; ticket=None
    return {'ticket':ticket,'inbox_ok':inbox_ok,'published':published,'synced':synced,'errors':errors}

class BridgePanel:
    def __init__(self,desk,cache,managed_state=STATE):
        self.desk=desk; self.cache=cache; self.win=None; self.client=None; self.running=False; self.busy=False
        self.pending=None; self.q=queue.Queue(); self.generation=0; self.timer=None
        self.managed=ManagedRelay(managed_state); self.tunnel=None; self.remote_url=None
        self.pair_timer=None; self.pair_q=queue.Queue(); self.pair_busy=False; self.pair_dialog=None; self.paired_identity=None; self.last_sync=None
    def open(self):
        if self.win is not None:
            self.win.lift(); return
        self.win=tk.Toplevel(self.desk.root); self.win.title('Investment Legends | MT5 Bridge (DEMO)'); self.win.geometry('795x600'); self.win.minsize(720,530)
        outer=ttk.Frame(self.win,padding=12); outer.pack(fill='both',expand=True)
        ttk.Label(outer,text='AI ↔ MT5 雲端連接',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(outer,text='只同步行情及 Demo 工單／精簡回執。請確認券商授權分享行情。沒有遠端批准、帳戶資料或真倉執行。',wraplength=675).pack(anchor='w',pady=5)
        auto=ttk.LabelFrame(outer,text='推薦 / 本機一鍵配對',padding=6); auto.pack(fill='x',pady=(4,8))
        r=ttk.Frame(auto); r.pack(fill='x')
        ttk.Button(r,text='啟動本機配對',command=self.start_managed).pack(side='left')
        ttk.Button(r,text='臨時雲端測試',command=self.quick_pair).pack(side='left',padx=4)
        ttk.Button(r,text='固定 HTTPS 配對',command=self.fixed_pair).pack(side='left',padx=4)
        r2=ttk.Frame(auto); r2.pack(fill='x',pady=(5,0))
        ttk.Button(r2,text='顯示 AI 連接設定',command=self.show_pair).pack(side='left')
        ttk.Button(r2,text='輪換本機配對憑證',command=self.rotate_pairing).pack(side='left',padx=4)
        ttk.Button(r2,text='切換帳戶 / 商品',command=self.switch_context).pack(side='left',padx=4)
        self.pair_status=tk.StringVar(value='未配對；先連接專用 Demo，再點啟動本機配對。')
        ttk.Label(auto,textvariable=self.pair_status,wraplength=710).pack(anchor='w',pady=(5,0))
        ttk.Label(outer,text='進階 / 手動 Relay URL（同機可用 http://127.0.0.1:8765；遠端必須 HTTPS）').pack(anchor='w')
        self.url=tk.StringVar(value='http://127.0.0.1:8765'); ttk.Entry(outer,textvariable=self.url).pack(fill='x',pady=3)
        ttk.Label(outer,text='DESK Token（只在本機輸入，不交給 AI；本次會話記憶）').pack(anchor='w')
        self.token=tk.StringVar(); ttk.Entry(outer,textvariable=self.token,show='*').pack(fill='x',pady=3)
        buttons=ttk.Frame(outer); buttons.pack(fill='x',pady=5)
        self.start_button=ttk.Button(buttons,text='手動開始同步',command=self.start); self.start_button.pack(side='left')
        ttk.Button(buttons,text='停止',command=self.stop).pack(side='left',padx=5)
        self.status=tk.StringVar(value='未連接'); ttk.Label(outer,textvariable=self.status,wraplength=675).pack(anchor='w',pady=6)
        self.inbox=tk.Text(outer,height=8,wrap='word',state='disabled'); self.inbox.pack(fill='both',expand=True)
        b=ttk.Frame(outer); b.pack(fill='x',pady=5)
        self.load_button=ttk.Button(b,text='載入工單至本機預覽',command=self.load,state='disabled'); self.load_button.pack(side='left')
        self.decline_button=ttk.Button(b,text='拒絕工單（不下單）',command=self.decline,state='disabled'); self.decline_button.pack(side='left',padx=5)
        self.win.protocol('WM_DELETE_WINDOW',self.close)
    def show_pending(self,ticket):
        self.pending=ticket
        if self.win is None: return
        self.inbox.configure(state='normal'); self.inbox.delete('1.0','end'); self.inbox.insert('1.0',json.dumps(ticket,ensure_ascii=False,indent=2) if ticket else '暫無有效工單。'); self.inbox.configure(state='disabled')
        for b in (self.load_button,self.decline_button): b.configure(state='normal' if ticket else 'disabled')
    def identity(self):
        self.desk.ensure_connection()
        ai=self.desk.api.account_info(); ti=self.desk.api.terminal_info()
        require(ai is not None and ai.trade_mode==self.desk.api.ACCOUNT_TRADE_MODE_DEMO,'Bridge requires dedicated Demo terminal')
        require(ti is not None and ti.connected and Path(ti.path).resolve()==Path(self.desk.conn_path).parent.resolve(),'Terminal path changed/disconnected')
        symbol=self.desk.limits['symbol'].get().strip()
        return (int(ai.login),str(ai.server),str(ai.currency),str(Path(self.desk.conn_path).resolve()),str(getattr(ti,'data_path','')),symbol)
    def verify_identity(self):
        require(self.running and self.paired_identity==self.identity(),'Demo account, terminal or symbol changed; stop and re-pair')
    def snapshot(self):
        identity=self.identity()
        if self.paired_identity is not None: require(identity==self.paired_identity,'Demo account, terminal or symbol changed; stop and re-pair')
        snap=export_market(self.desk.api,identity[-1])
        require(self.identity()==identity,'Demo context changed during market capture')
        return snap
    def check_ticket(self,ticket):
        if self.cache.is_remote(ticket['proposal_id']):
            self.verify_identity()
            require(self.client is not None and self.last_sync is not None and time.monotonic()-self.last_sync<=20,'Bridge not synchronized; reconnect and request a new draft if pairing ended')
            self.cache.check_ticket(ticket,self.client.base,self.client.pairing_id)
            # Revalidate with the relay immediately before preview/load/approval. Never use a cached
            # inbox to authorize a draft if the relay changed or went offline.
            inbox=self.client.call('GET','/v1/desk/inbox')
            require(inbox.get('pairing_id')==self.client.pairing_id and inbox.get('ticket')==ticket,'Draft no longer active in this pairing; inspect history and request a fresh draft')
            self.verify_identity()
        else: self.cache.check_ticket(ticket)
    def clear_remote_editor(self):
        self.desk.invalidate()
        try: t=json.loads(self.desk.ticket.get('1.0','end-1c'))
        except ValueError: return
        if isinstance(t,dict) and isinstance(t.get('proposal_id'),str) and self.cache.is_remote(t['proposal_id']):
            self.desk.ticket.delete('1.0','end')
    def switch_context(self):
        # Native Desk already has terminal picker, connect button and exact symbol selector.
        if not messagebox.askyesno('切換帳戶 / 商品','停止現有配對，令舊草案失效並保留紀錄。請回主視窗連接新 Demo、選確切商品，再啟動本機配對；如有變更會自動換 token。確認？',parent=self.win): return
        self.stop(); self.win.destroy(); self.win=None; self.desk.root.lift()
        self.desk.log('配對已停止。請連接正確 Demo、選擇確切券商商品，再開啟一鍵配對。舊工單不能帶到新配對。')
    def start(self):
        if self.running or self.busy: return
        try:
            identity=self.identity(); self.snapshot(); client=Client(self.url.get().strip(),self.token.get().strip())
            if not messagebox.askyesno('啟用行情同步','將匿名行情（含 Bid/Ask 與 K 線）及精簡 Demo 回執發往這個 Relay。新配對會使原有待審工單失效；外部 Relay 帳戶切換時需自行輪換憑證。確認你信任此服務且有權分享券商數據？\n這不會授權遠端下單。',parent=self.win): return
            require(self.identity()==identity,'Demo context changed during confirmation')
            self.start_client(client)
        except Exception as e: messagebox.showerror('Bridge 未啟用',str(e),parent=self.win)
    def start_client(self,client):
        identity=self.identity()
        begin_pairing(client,identity[-1])
        try: require(self.identity()==identity,'Demo context changed during pairing')
        except Exception:
            try: client.call('POST','/v1/desk/unpair',{})
            except BridgeError: pass
            raise
        self.clear_remote_editor(); self.paired_identity=identity; self.last_sync=None
        self.client=client; self.token.set(''); self.running=True; self.generation+=1
        self.start_button.configure(state='disabled'); self.status.set('正在連接'); self.cycle()

    def start_managed(self):
        if self.running or self.busy or self.managed.server is not None: return
        try:
            identity=self.identity(); snap=self.snapshot()
            if not messagebox.askyesno('啟動 / 切換個人 Relay',f'Demo {identity[0]} | {identity[1]} | {identity[2]}\n商品：{identity[-1]}\n每次重新配對舊待審工單失效；帳戶、終端或商品改變時換新 token，保留交易與工單紀錄。確認有權分享券商行情？沒有遠端送單。',parent=self.win): return
            require(self.identity()==identity,'Demo context changed during confirmation')
            base=self.managed.start(snap['symbol'],identity=identity,allow_switch=True); self.url.set(base)
            self.pair_status.set('本機配對已啟動。AI 在另一部機／雲端需另選 HTTPS。')
            self.start_client(Client(base,self.managed.config['desk_token']))
            self.pair_status.set('配對已啟動；舊待審工單失效。請核對 AI 連接設定（切換帳戶／商品後更新 token）。')
        except Exception as e:
            self.managed.stop(); self.pair_status.set('啟動失敗；檢查 Demo、商品、port 8765 和本機設定。')
            messagebox.showerror('配對未啟動',str(e),parent=self.win)

    def check_managed(self):
        require(self.running and self.managed.server is not None,'請先啟動本機配對')
        require(not self.pair_busy,'正在驗證 HTTPS，請勿重複操作')

    def quick_pair(self):
        try:
            self.check_managed()
            if self.tunnel is not None: raise BridgeError('停止同步後再開新的臨時 Tunnel')
            if not messagebox.askyesno('臨時雲端測試（非正式服務）','將個人 Relay 經 Cloudflare 臨時 HTTPS 公開；API 仍需獨立 token，任何人可接觸公開端點。網址會變、無 uptime 保證，只供 Demo 測試。確認使用官方 cloudflared、信任供應商且有權分享行情？',parent=self.win): return
            self.tunnel=QuickTunnel(); self.tunnel.start(self.managed.url)
            self.begin_pair(tunnel=self.tunnel)
        except Exception as e:
            if self.tunnel is not None and not self.pair_busy and not self.remote_url:
                self.tunnel.stop(); self.tunnel=None
            messagebox.showerror('臨時 HTTPS 未啟用',str(e),parent=self.win)

    def fixed_pair(self):
        try:
            self.check_managed()
            require(self.tunnel is None,'請停止同步後再切換固定 Tunnel')
            url=simpledialog.askstring('已設定的固定 HTTPS','輸入你自己已設定、指向此電腦 127.0.0.1:8765 的 HTTPS origin。不是自動建立 DNS。',parent=self.win)
            if not url: return
            if not messagebox.askyesno('核對 HTTPS','確認這是你自己控制且信任的 HTTPS origin；將先核對 Relay instance，再以只讀 token 驗證。',parent=self.win): return
            self.begin_pair(url=url.strip())
        except Exception as e: messagebox.showerror('固定 HTTPS 未啟用',str(e),parent=self.win)

    def begin_pair(self,url=None,tunnel=None):
        self.pair_busy=True; self.remote_url=None; self.pair_status.set('正在驗證 HTTPS 與個人 Relay；尚未配對。')
        cfg=self.managed.config; ident=self.managed.server.instance_id; g=self.generation
        events=self.pair_q
        def work():
            try:
                base=tunnel.wait_url() if tunnel is not None else url
                last=None
                for _ in range(6 if tunnel is not None else 1):
                    try:
                        verified=verify_origin(base,ident,cfg['research_token'],cfg['symbol'])
                        events.put((g,verified,None)); return
                    except BridgeError as e:
                        last=e
                        if tunnel is not None and tunnel.process is not None and tunnel.process.poll() is None: time.sleep(1)
                        else: break
                raise last or BridgeError('HTTPS verification failed')
            except Exception:
                events.put((g,None,'HTTPS 未通過驗證。請核對 Tunnel、DNS、TLS、路由及網路。'))
        threading.Thread(target=work,daemon=True).start(); self.pair_timer=self.desk.root.after(150,self.consume_pair)

    def consume_pair(self):
        self.pair_timer=None
        if not self.running or not self.pair_busy or self.win is None: return
        try:
            while True:
                g,url,error=self.pair_q.get_nowait()
                if g==self.generation: break
        except queue.Empty:
            self.pair_timer=self.desk.root.after(150,self.consume_pair); return
        self.pair_busy=False
        if error:
            if self.tunnel is not None: self.tunnel.stop(); self.tunnel=None
            self.pair_status.set(error); return
        self.remote_url=url
        if self.pair_dialog is not None:
            try: self.pair_dialog.destroy()
            except tk.TclError: pass
            self.pair_dialog=None
        self.pair_status.set(('臨時 HTTPS 已核對（僅測試）' if self.tunnel is not None else '固定 HTTPS 已核對')+'；請在 AI 的 secret 設定填入連接資料，再執行 doctor。')
        self.show_pair()

    def show_pair(self):
        try:
            self.check_managed()
            if self.pair_dialog is not None and self.pair_dialog.winfo_exists(): self.pair_dialog.lift(); return
            w=tk.Toplevel(self.win); self.pair_dialog=w; w.title('AI 配對資料 / Private'); w.geometry('710x400'); w.transient(self.win)
            frame=ttk.Frame(w,padding=15); frame.pack(fill='both',expand=True)
            ttk.Label(frame,text='只在自己的 AI Secret / Environment 設定填入。不要將 token 貼到聊天、截圖、repo 或命令列。',wraplength=665).pack(anchor='w',pady=(0,10))
            cfg=self.managed.config; url=self.remote_url or self.managed.url
            if not self.remote_url: ttk.Label(frame,text='目前是本機 origin；雲端／WSL／容器不能直接使用。',wraplength=665).pack(anchor='w')
            for key,value,secret in [('LEGENDS_BRIDGE_URL',url,False),('LEGENDS_RESEARCH_TOKEN',cfg['research_token'],True),('LEGENDS_AI_TOKEN（選用：草案專員）',cfg['ai_token'],True)]:
                ttk.Label(frame,text=key).pack(anchor='w',pady=(8,0)); row=ttk.Frame(frame); row.pack(fill='x')
                var=tk.StringVar(value=value); ent=ttk.Entry(row,textvariable=var,show='*' if secret else '',state='readonly'); ent.pack(side='left',fill='x',expand=True)
                if secret:
                    ttk.Button(row,text='顯示/隱藏',command=lambda e=ent:e.configure(show='' if e.cget('show') else '*')).pack(side='left',padx=3)
                def copy(v=value,is_secret=secret):
                    if is_secret and not messagebox.askyesno('複製敏感值','剪貼簿可被其他程式讀取。只貼到 AI 的 secret 設定，完成後自行清除剪貼簿。確認？',parent=w): return
                    w.clipboard_clear(); w.clipboard_append(v)
                ttk.Button(row,text='複製',command=copy).pack(side='left')
            ttk.Label(frame,text='預設只需要 URL + RESEARCH_TOKEN。只有你需要 Demo 工單交接才配置 AI_TOKEN；永遠不要把 DESK Token 交給 AI。重開 AI 後執行 doctor。',wraplength=665).pack(anchor='w',pady=12)
            ttk.Button(frame,text='完成',command=w.destroy).pack(anchor='e')
        except Exception as e: messagebox.showerror('配對資料未就緒',str(e),parent=self.win)

    def rotate_pairing(self):
        try:
            require(not self.running and not self.busy and self.managed.server is None,'先停止本機配對及任何獨立 Relay，再輪換憑證')
            symbol=self.desk.limits['symbol'].get().strip()
            if not messagebox.askyesno('輪換所有憑證','確認已停止所有 Relay。將使原有三組 token 失效，保留所有本機交易／工單記錄；之後需重新配對 AI。',parent=self.win): return
            self.managed.rotate(symbol,identity=self.identity()); self.pair_status.set('憑證已輪換。重新啟動本機配對並更新 AI secret。')
        except Exception as e: messagebox.showerror('未輪換',str(e),parent=self.win)

    def stop(self):
        client=self.client; managed=self.managed.server is not None
        self.running=False; self.generation+=1; self.client=None; self.paired_identity=None; self.last_sync=None; self.show_pending(None)
        self.clear_remote_editor()
        self.pair_busy=False; self.remote_url=None
        if self.pair_timer is not None:
            try: self.desk.root.after_cancel(self.pair_timer)
            except tk.TclError: pass
            self.pair_timer=None
        if self.pair_dialog is not None:
            try: self.pair_dialog.destroy()
            except tk.TclError: pass
            self.pair_dialog=None
        if self.tunnel is not None:
            self.tunnel.stop(); self.tunnel=None
        if client is not None and not managed:
            try: client.call('POST','/v1/desk/unpair',{})
            except BridgeError: pass  # remote unreachable: local guard still invalidates; next pair fences old session
        self.managed.stop()
        if self.win is not None: self.pair_status.set('已停止本機配對；舊工單不可預覽。本機 ledger 保留。')
        if self.timer is not None:
            try: self.desk.root.after_cancel(self.timer)
            except tk.TclError: pass
            self.timer=None
        # In-flight request may finish, but cannot trigger a trade. A late response is ignored.
        self.busy=False
        if self.win is not None: self.status.set('已停止同步；雲端行情將標示過時。'); self.start_button.configure(state='normal')
    def close(self):
        self.stop()
        if self.win is not None: self.win.destroy(); self.win=None
    def cycle(self):
        if not self.running or self.win is None: return
        self.timer=None
        try:
            client=self.client; origin=client.base; snapshot=self.snapshot()
            self.cache.recover(origin,self.desk.journal); receipts=self.cache.pending(origin)
        except Exception as e:
            self.stop(); self.status.set('已停止：'+str(e)); return
        g=self.generation; self.busy=True; events=self.q
        def work():
            try: data=exchange(client,snapshot,receipts)
            except Exception: data={'ticket':None,'inbox_ok':False,'published':False,'synced':[],'errors':['Bridge I/O failure']}
            events.put((g,data))
        threading.Thread(target=work,daemon=True).start(); self.timer=self.desk.root.after(150,self.consume)
    def consume(self):
        self.timer=None
        if not self.running or self.win is None: return
        data=None
        while True:
            try: g,r=self.q.get_nowait()
            except queue.Empty: break
            if g==self.generation: data=r
        if data is None:
            self.timer=self.desk.root.after(150,self.consume); return
        self.busy=False
        try:
            self.verify_identity(); origin=self.client.base
            for ident in data['synced']: self.cache.mark_synced(origin,ident)
            self.last_sync=time.monotonic() if data['inbox_ok'] and data['published'] else None
            ticket=data['ticket'] if self.last_sync is not None else None
            if ticket is not None:
                ticket=validate_ticket(ticket)
                require(ticket['symbol']==self.desk.limits['symbol'].get().strip(),'Paired symbol differs from desk symbol')
                ident=ticket['proposal_id']; self.cache.remember(origin,ticket,self.client.pairing_id)
                if self.cache.known(origin,ident)[0] is not None or self.desk.journal.lookup(ident) is not None: ticket=None
            self.show_pending(ticket)
            if self.last_sync is None: self.clear_remote_editor()
            self.status.set(('行情已同步' if data['published'] else '行情未同步')+' | '+('Inbox OK' if data['inbox_ok'] else 'Inbox unavailable')+(' | '+'; '.join(data['errors']) if data['errors'] else ''))
        except Exception as e:
            self.stop(); self.status.set('工單未載入，配對已停止：'+str(e)); return
        self.timer=self.desk.root.after(7500,self.cycle)
    def load(self):
        try:
            require(self.running and self.pending is not None,'No pending draft')
            t=validate_ticket(self.pending); ident=t['proposal_id']
            self.check_ticket(t); require(self.desk.journal.lookup(ident) is None,'Already handled')
            if not messagebox.askyesno('載入草案（不是批准）','將雲端工單載入主視窗，取代目前工單？仍需檢查所有參數並親自批准。',parent=self.win): return
            self.check_ticket(t); require(self.pending==t,'Inbox changed during confirmation')
            self.desk.put_ticket(t); self.desk.log('BRIDGE DRAFT LOADED — NO ORDER SENT. Preview and confirm locally.'); self.desk.root.lift()
        except Exception as e: messagebox.showerror('未載入',str(e),parent=self.win)
    def decline(self):
        try:
            require(self.running and self.pending is not None,'No pending draft')
            t=self.pending; self.check_ticket(t); ident=t['proposal_id']; require(self.desk.journal.lookup(ident) is None,'Already attempted; inspect local journal')
            if not messagebox.askyesno('拒絕雲端工單','拒絕此 ID，並於下次同步回報？不會下單。',parent=self.win): return
            self.check_ticket(t); require(self.pending==t,'Inbox changed during confirmation')
            self.cache.record(self.client.base,{'proposal_id':ident,'state':'DECLINED','retcode':None,'price':None,'volume':None})
            try: current=json.loads(self.desk.ticket.get('1.0','end-1c'))
            except ValueError: current={}
            if isinstance(current,dict) and current.get('proposal_id')==ident:
                self.desk.invalidate(); self.desk.ticket.delete('1.0','end')
            self.show_pending(None); self.status.set('已在本機拒絕，待同步回執。')
        except Exception as e: messagebox.showerror('未拒絕',str(e),parent=self.win)
