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
from demo_feed import matches_profile
import readiness
import review_log
from quick_mcp import Gateway, PORT, URL, credential, TEAM, IDENTITIES


class QuickPanel:
    def __init__(self,desk):
        self.desk=desk
        self.workspace=getattr(desk,'workstation',False)
        self.bound=desk.api.binding if self.workspace else None
        self.room_answer=None
        self.room_epoch=-1
        self.shown_example=None
        self.local_room=False
        self.charts=None
        self.automatic=False
        self.session_text=tk.StringVar()
        self.order_text=tk.StringVar()
        self.readonly=False
        self.live_opt=tk.BooleanVar(value=False)
        self.next_health=0
        self.lost=False
        self.demo_orders=getattr(desk,'demo_orders',False)
        self.classroom=getattr(desk,'classroom',False)
        self.code='OK'
        self.previewed=self.cancelled=False
        self.w=w=tk.Toplevel(desk.root)
        w.title('課堂練習  /  Demo 只限預覽' if self.classroom else '四大天王  ·  快速交易  /  本人確認')
        if not self.workspace: w.transient(desk.root)
        w.protocol('WM_DELETE_WINDOW',self.close)
        w.grab_set()
        self.gateway=self.server=self.view=self.binding=None
        self.timer=None
        self.options=[]
        self.asset=tk.StringVar(value=desk.limits['symbol'].get())
        self.live=tk.BooleanVar(value=self.workspace and self.bound.mode=='LIVE')
        self.plugin=tk.BooleanVar()
        self.pick=tk.StringVar()
        self.status=tk.StringVar(value='先掃描。選定代號後只會使用該合約，關閉視窗即停止。')
        self.detail=tk.StringVar(value='課堂練習　·　請完成一次預覽、重算及取消。' if self.classroom else '仍未啟用。只有你在此按確認才會嘗試送單。')
        self.clock=tk.StringVar()
        f=ttk.Frame(w,padding=16)
        f.pack(fill='both',expand=True)
        if self.workspace:
            w.title('四大天王   |   MT5 交易工作台     ·     7.4 RC9.6.3')
            topbar=tk.Frame(f,bg='#102d40',padx=16,pady=12)
            topbar.pack(fill='x',pady=(0,9))
            tk.Label(topbar,text='四大天王   /   MT5',font=('Microsoft JhengHei UI',15,'bold'),bg='#102d40',fg='white').pack(side='left')
            a=self.bound.account
            self.ident=('LIVE 真倉' if self.live.get() else 'Demo')+f'   ·   ••••{str(a.login)[-4:]}   ·   {a.server}'
            self.badge=tk.Label(topbar,text=self.ident,font=('Segoe UI',10,'bold'),bg='#102d40',
                                fg='#ffbaaa' if self.live.get() else '#82e3cf',wraplength=420)
            self.badge.pack(side='right',padx=(16,0))
            if self.live.get():
                self.opt_button=ttk.Checkbutton(f,text='我明白此帳戶使用真實資金，另行啟用本次真倉交易',variable=self.live_opt)
                self.opt_button.pack(anchor='w',pady=4)
        else:
            ttk.Label(f,text='03   核對合約   /   教學模式不送單' if self.classroom else '快速交易  /  先核對券商合約',font=('Segoe UI',15,'bold')).pack(anchor='w')
        ttk.Label(f,text='交易室按每次提問掃描標的。下方輸入欄只供手動預檢或單一合約模式。' if self.workspace else '輸入券商代號、黃金或外匯貨幣對。').pack(anchor='w',pady=4)
        top=ttk.Frame(f); top.pack(fill='x')
        self.entry=ttk.Entry(top,textvariable=self.asset,width=20)
        self.entry.pack(side='left')
        self.real=ttk.Checkbutton(top,text='另行啟用 LIVE 真倉',variable=self.live)
        if self.demo_orders or self.workspace:
            if self.demo_orders: w.title('四大天王  /  DEMO 交易  ·  本人確認後送單')
            self.preflight=ttk.Button(top,text='雙向預檢（不送單）',command=self.check_both)
            self.preflight.pack(side='right')
        if not self.classroom and not self.demo_orders and not self.workspace: self.real.pack(side='left',padx=9)
        self.scanbutton=ttk.Button(top,text='掃描 MT5 帳戶商品',command=self.scan)
        self.scanbutton.pack(side='left')
        if self.workspace:
            self.copy_market=ttk.Button(top,text='複製行情給四席',command=self.copy_snapshot)
            self.copy_market.pack(side='left',padx=7)
        self.combo=ttk.Combobox(f,textvariable=self.pick,state='readonly',width=86 if self.workspace else 78)
        self.combo.pack(fill='x',pady=6)
        if self.workspace:
            roomrow=ttk.Frame(f)
            roomrow.pack(fill='x',pady=(3,6))
            ttk.Label(roomrow,text='OpenBot').pack(side='left')
            ttk.Button(roomrow,text='複製交易室指令',command=self.copy_channel).pack(side='left',padx=6)
            self.linkroom=ttk.Button(roomrow,text='逐單確認',command=lambda:self.start(room=True))
            self.linkroom.pack(side='right')
            self.autoroom=ttk.Button(roomrow,text='本機自動確認' if self.live.get() else 'OpenBot 一句落單',
                                     command=lambda:self.start(room=True,automatic=True,chat=not self.live.get()))
            self.autoroom.pack(side='right',padx=4)
            if self.live.get(): self.autoroom.configure(state='disabled')
            if not self.live.get():
                self.dryroom=ttk.Button(roomrow,text='連接交易室 · 只試算',command=lambda:self.start(room=True,readonly=True))
                self.dryroom.pack(side='right',padx=6)
            else:
                self.linkroom.configure(state='disabled')
            ttk.Label(f,textvariable=self.session_text,foreground='#075a78').pack(anchor='w')
            self.orderbar=ttk.Frame(f)
            self.orderbar.pack(fill='x')
            self.order_hint=ttk.Label(self.orderbar,text='真倉指示例子　LIVE 買入 XAUUSD' if self.live.get() else '本人指示例子　幫我買黃金')
            self.order_entry=ttk.Entry(self.orderbar,textvariable=self.order_text,width=24)
            self.order_button=ttk.Button(self.orderbar,text='授權本單並複製委派',command=self.start_local)
        row=ttk.Frame(f); row.pack(fill='x')
        self.connect=ttk.Checkbutton(row,text='啟用本機 OpenBot MCP',variable=self.plugin)
        self.connect.pack(side='left')
        ttk.Button(row,text='插件設定',command=self.settings).pack(side='left',padx=6)
        self.strict=tk.BooleanVar(value=self.classroom or self.workspace)
        self.gate=ttk.Checkbutton(row,text='六人協作（需 MCP）',variable=self.strict)
        self.gate.pack(side='left')
        ttk.Button(row,text='席位密鑰',command=self.keys).pack(side='left',padx=3)
        self.enable=ttk.Button(row,text='啟用此合約',command=self.start)
        self.enable.pack(side='right')
        if self.workspace and self.live.get():
            self.enable.configure(state='disabled')
            self.live_opt.trace_add('write',self.update_live)
        self.combo.bind('<<ComboboxSelected>>',self.changed)
        self.asset.trace_add('write',self.reset)
        self.live.trace_add('write',self.reset)
        ttk.Label(f,textvariable=self.status,wraplength=625,foreground='#075a78').pack(anchor='w',pady=8)
        local=ttk.Frame(f); local.pack(fill='x')
        ttk.Label(local,text='手動預覽    M15 結構止損    /    2R 目標    /    一半風險預算').pack(side='left')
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
        self.dissent=tk.StringVar()
        self.minder=ttk.Label(box,textvariable=self.dissent,wraplength=608,foreground='#943913')
        self.minder.pack(anchor='w')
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
        self.chart_button=ttk.Button(tools,text='勢位態圖',command=self.chart_review,state='disabled')
        self.chart_button.pack(side='left',padx=3)
        ttk.Button(tools,text='私人覆盤',command=self.history).pack(side='left',padx=4)
        self.seat_status=tk.StringVar(value='核票須啟用 MCP。研究文字及預覽只存本機。')
        ttk.Label(tools,textvariable=self.seat_status,foreground='#086952').pack(side='left')
        self.poll()

    def update_live(self,*_):
        state='normal' if self.live_opt.get() and not self.gateway and not self.lost else 'disabled'
        self.enable.configure(state=state)
        if self.workspace:
            self.linkroom.configure(state=state)
            self.autoroom.configure(state=state)

    def copy_channel(self):
        try:
            import sys
            app=Path(__file__).resolve().parents[1]
            data=(app/'openbot'/'CHANNEL.txt').read_text('utf-8')
            def literal(path):
                return "'"+str(path).replace("'","''")+"'"
            parts=data.splitlines()
            indices=[i for i,line in enumerate(parts) if line.startswith('& "')]
            require(len(indices)==1 and (app/'mt5'/'desk.py').is_file(),'Missing room instructions')
            parts[indices[0]]='& '+literal(sys.executable)+' -I -B '+literal(app/'mt5'/'desk.py')
            text='\n'.join(parts)
            if len(text.encode('utf-16-le'))//2>1990:
                text=data.strip()
            require(len(text.encode('utf-16-le'))//2<1990,'指令過長，請更新交易室。')
            self.w.clipboard_clear()
            self.w.clipboard_append(text)
            self.status.set('已複製本機指令。只貼入私人交易室的頻道設定 → 指令。內容含本機路徑。')
        except Exception as e: self.error(e)

    def copy_snapshot(self):
        try:
            from market_brief import market_brief
            require(not self.gateway and 0<=self.combo.current()<len(self.options),'請掃描並選擇一個合約')
            self.checking()
            text=market_brief(self.desk.api,self.binding,self.manual_query(),self.options[self.combo.current()],self.desk.get_limits())
            self.w.clipboard_clear()
            self.w.clipboard_append(text)
            self.status.set('已複製行情及研究問題。請自行貼到群組，未發送任何訊息。')
            self.detail.set(text)
        except Exception as e:
            self.error(e)
            self.detail.set('未能複製新行情。請勿貼上舊剪貼簿內容。')

    def changed(self,*_):
        if self.workspace and not self.gateway:
            self.detail.set('核對合約後，可先做雙向預檢或複製行情給四席。')
            self.status.set('請核對合約規格與限制。')

    def health(self):
        messagebox.showinfo('連線檢查',readiness.session(self.gateway),parent=self.w)

    def chart_review(self):
        from frame_view import show_frames
        g=self.gateway
        if not g or self.lost: return
        with g.lock:
            data=g.ballot.base if g.ballot else g.quick.review_base if g.quick.pending else None
            if not data or not data.get('frames') or g.quick.closed: return
            if self.charts and self.charts.winfo_exists(): self.charts.destroy()
            self.charts=show_frames(self.w,data)
            self.chart_base=data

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
        role=simpledialog.askstring('選取六人角色','請先停止投影。每個 Bot 只配置自己的一份。輸入下列其中一個名稱\n'+'   /   '.join(IDENTITIES),parent=self.w)
        if not role: return
        role=role.strip().lower()
        if role not in IDENTITIES:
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
        self.changed()
        self.options=[]
        self.pick.set('')
        self.combo.configure(values=())

    def error(self,e):
        self.code=issue(e)
        if self.code=='R03' and 'Stop on wrong side' in str(e):
            self.status.set('R03  ·  現價已越過結構止損位，請等新一根 M15 收線後再分析。未送單。')
            return
        if (self.demo_orders or self.workspace) and self.code=='R05':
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
        if self.strict.get(): return self.keys()
        try:
            if messagebox.askyesno('OpenBot 本機設定',URL+'\n只供同機 Server。單人模式，可查行情及請求預覽。\n在私人畫面顯示 Bearer token？只貼入插件密鑰欄，不要發到對話。',parent=self.w):
                simpledialog.askstring('只供本人複製','下方為插件專用 token。編輯此欄不會更改 token。',initialvalue=credential(),parent=self.w)
            elif not self.gateway and messagebox.askyesno('更換插件密鑰','更換後原有插件要重新安裝。確定更換？',parent=self.w):
                credential(True)
                self.status.set('已更換密鑰')
        except Exception as e: self.error(e)

    def manual_query(self):
        query=self.asset.get().strip()
        if self.workspace:
            from instrument_names import parse_alias
            if parse_alias(query):
                from market_room import resolve
                from quick_trade import contract
                require(self.combo.current()>=0,'請選擇完整合約')
                selected=self.options[self.combo.current()]
                require(any(i.name==selected.name and contract(i)==contract(selected)
                            for i in resolve(self.desk.api,self.binding,query)),'合約規格有變')
                return selected.name
        return query

    def scan(self):
        if self.gateway: return
        self.reset()
        try:
            d=self.desk
            d.ensure_connection()
            require(not (self.classroom or self.demo_orders) or not self.live.get(),'教學模式只接受 Demo')
            b=bind(d.api,'LIVE' if self.live.get() else 'DEMO')
            require(Path(b.path).resolve()==Path(d.conn_path).resolve().parent,'Wrong terminal')
            if self.workspace: require(b==self.bound,'Bound account changed')
            self.binding=b
            if self.workspace and not self.asset.get().strip():
                self.status.set('已連接 MT5。請選擇交易室模式，毋須預選商品。')
                self.detail.set('在交易室向首席投資官提問。支援納指、道指、恒指、原油及外匯。多個合約先揀代號。')
                return
            from instrument_names import parse_alias, CURRENCIES
            query=self.asset.get().strip()
            if self.workspace and parse_alias(query):
                from market_room import resolve
                self.options=resolve(d.api,b,query)
                require(self.options,'找不到符合的券商合約，請核對完整代號。')
            else:
                self.options=list(discover(d.api,b,query).values())
            names=[f'{i.name}  |  {i.currency_base}/{i.currency_profit}  |  合約 {i.trade_contract_size:g}  |  最小 {i.volume_min:g} 手  |  {i.description}' for i in self.options]
            names=[name+'  ·  BTC 規格核對' if matches_profile(b,i) else name for i,name in zip(self.options,names)]
            self.combo.configure(values=names)
            if len(names)==1 and query not in CURRENCIES: self.combo.current(0)
            self.code='OK'
            who='教學 Demo' if self.classroom else f'{b.mode}  ·  {b.account.login}  ·  {b.account.server}'
            self.status.set(('' if self.workspace else who+'  ·  ')+f'找到 {len(names)} 個候選，請核對合約。')
        except Exception as e: self.error(e)

    def checking(self):
        self.status.set('核對最新 Tick 與 M15 時間，約需 1–10 秒。')
        self.w.update_idletasks()

    def check_both(self):
        if not (self.demo_orders or self.workspace) or self.gateway: return
        self.detail.set('只向券商預檢，不建立待確認單。')
        try:
            from demo_orders import probe
            require(0<=self.combo.current()<len(self.options),'請掃描並選擇一個合約')
            i=self.options[self.combo.current()]
            self.checking()
            result=probe(self.desk,self.binding,i,self.manual_query())
            self.status.set(i.name+'  ·  買賣雙向預檢通過，未送單。' if self.workspace else 'Demo  ·  '+i.name+'  ·  雙向 order_check 通過，未送單。')
            self.code='OK'
            self.detail.set(result)
        except Exception as e:
            self.error(e)
            self.detail.set('預檢未完成，未送單。請先核對原因。\n'+str(e))

    def start(self,*,room=False,readonly=False,automatic=False,chat=False):
        if self.gateway: return
        try:
            if not room: require(0<=self.combo.current()<len(self.options),'請掃描並選擇一個合約')
            i=None if room else self.options[self.combo.current()]
            b=self.binding
            limits=self.desk.get_limits()
            if chat:
                from dataclasses import replace
                require(room and automatic and not readonly and not self.classroom and self.workspace
                        and b.mode=='DEMO' and not self.live.get(),'一句落單只支援 Demo')
                limits=replace(limits,max_volume=min(.01,limits.max_volume))
            require(not self.demo_orders or (b.mode=='DEMO' and not self.live.get()),'只接受 Demo')
            if self.workspace:
                self.desk.api.guard()
                require(b==self.bound and self.live_opt.get()==(b.mode=='LIVE'),'Wrong MT5 account type')
            label=f'{b.mode} {b.account.login}'
            notice='真倉交易將使用真實資金，有損失風險。' if self.live.get() else '核對帳戶及本次使用權限。'
            if not room: notice+=('\n准許同機插件讀取此合約行情及請求預覽。' if self.plugin.get() else '\n只在本機手動預覽。')
            require(not room or self.workspace,'Workstation required')
            require(not automatic or (room and not readonly and not self.classroom
                    and b.mode in ('DEMO','LIVE') and not self.lost),'自動確認只限本人啟用的交易室')
            require(not readonly or (room and b.mode=='DEMO'),'Demo rehearsal only')
            if room:
                from room import Room
                from market_room import MarketQuick
                notice+='\n授權同一 Windows 使用者下的本機程式查指定商品五週期匿名行情、投票及要求預覽。\n僅在可信電腦使用，六個角色共用 Windows 身份。'
            strict=room or (self.plugin.get() and self.strict.get())
            if chat:
                notice+='\n只限「四大天王 AI 交易室」內唯一人類發訊者。程式唯讀核對原句、發訊人同任務。\n每次明確講「幫我買黃金」等指示，四票反對仍會按風控自動送一單。\n「買張」或「買一張」都係一筆。可指定 0.01 手，唔填按風控計。全戶合計風險受限，有掛單暫停。\n問句唔會自動落單。換線會重新召集一次，最長六分鐘。按取消預覽可中止。'
            elif automatic:
                notice+='\n自動確認只適用於你在本機輸入並授權的單次買賣指示。\n四席即使全部反對，通過風控後仍會直接送單，不再詢問。\n一般聊天只會分析或預覽。按「取消預覽」可撤回尚未執行的指示。'
            else:
                notice+='\n六人協作，分析單須四席同向。明確指定方向可另作本人指示單，顯示分歧。每張單均須本人確認。' if room else '\n六人協作，四席同向後只准首席交易官請求預覽。手動預覽停用。' if strict else '\n未啟用四席核票。'
            if automatic:
                notice+='\n自動單會向交易室兩位主管回報狀態、實際成交價及手數、要求的止損止盈。'
            notice+='\n最近 200 項研究文字與預覽保存在本機。請勿填寫私隱。'
            if readonly:
                if not messagebox.askokcancel('OpenBot 交易室 · 只試算',
                    f'多標的  ·  按每次提問選合約，可加入市場報價，只分享五週期匿名行情及合約規格。\n只試算，無送單功能。限同機可信任程式。\n指定方向演練不代表研究共識。',parent=self.w): return
                answer=label
            elif self.classroom:
                require(b.mode=='DEMO' and not self.live.get(),'教學模式只接受 Demo')
                if not messagebox.askokcancel('啟用教學預覽',f'只供 Demo 試算，沒有送單功能。\n{i.name} · 合約 {i.trade_contract_size} · {i.currency_profit}\n會加入市場報價。{notice}',parent=self.w): return
                answer=label
            else:
                scope='多標的  ·  涵蓋帳戶內符合條件的合約，每張單須本人核對完整代號。點差與偏離另限 50 points。' if room else f'{i.name}  {i.description}\n合約大小 {i.trade_contract_size} · 報價盈虧幣別 {i.currency_profit}'
                if automatic:
                    scope='只限本機指示的合約及方向。點差與偏離另限 50 points。'
                if chat: scope='只限 Demo。每次一筆市價單。可持有不同品種，同品種限一倉。點差與偏離另限 50 points。'
                expected='AUTO '+label if automatic else label
                action='自動確認已授權指示，不會再等你按確認。' if automatic else '每次本人按確認才送單。'
                answer=simpledialog.askstring(('自動確認' if automatic else '本人啟用')+' · 本次連線',
                f'{notice}\n{label} · {b.account.server} · {b.account.currency}\n{scope}\n'
                f'手數上限 {limits.max_volume} · 風險上限 {limits.risk_pct}%\n點差上限 {limits.max_spread_price} · 偏離上限 {limits.max_drift_price}\n'
                f'會將所選合約加入市場報價。{action}\n配對不設時限。關閉視窗或斷線會停止新單，不會平倉。\n同意請輸入 {expected}',parent=self.w)
                if answer is not None and automatic:
                    require(answer==expected,'請本人核對帳戶及啟用')
                    answer=label
            if answer is None: return
            if not room and matches_profile(b,i): self.checking()
            api=self.desk.api
            if readonly:
                from dataclasses import replace
                from demo_orders import ProbeAPI
                api.lock()
                api=ProbeAPI(api,b)
                limits=replace(limits,max_volume=min(.01,limits.max_volume))
            if room:
                self.desk.api.lock()
                q=MarketQuick(api,b,limits,self.desk.journal,answer,readonly=readonly)
                g=Room(q)
                g.share_receipts=automatic
                if chat:
                    from openbot_chat import DemoChat
                    g.chat=DemoChat()
                self.room_answer=answer if not readonly else None
                self.asset.set('')
            else:
                q=Quick(api,b,limits,self.desk.journal,self.manual_query(),i,answer,classroom=self.classroom or readonly)
                seats={r:credential(role=r) for r in TEAM} if strict else None
                token=credential(role='cio') if strict else (credential() if self.plugin.get() else '')
                g=Gateway(q,token,seats)
            if self.workspace and not readonly and not room:
                self.desk.api.enable(b,i.name,answer,self.live_opt.get())
            if room or self.plugin.get():
                from waitress import create_server
                self.server=create_server(g,host='127.0.0.1',port=PORT,threads=2,clear_untrusted_proxy_headers=False,
                    channel_timeout=15,max_request_body_size=8192,max_request_header_size=8192,expose_tracebacks=False)
                threading.Thread(target=self.server.run,daemon=True).start()
            if self.workspace:
                self.copy_market.configure(state='disabled')
                if self.live.get(): self.opt_button.configure(state='disabled')
            self.local_room=room
            self.automatic=automatic
            self.readonly=readonly
            self.gateway=g
            if self.workspace:
                self.linkroom.configure(state='disabled')
                self.autoroom.configure(state='disabled')
                if automatic and not chat:
                    for item in (self.order_hint,self.order_entry,self.order_button):
                        item.pack(side='left',padx=4,pady=3)
                if hasattr(self,'dryroom'): self.dryroom.configure(state='disabled')
            if readonly: self.send.configure(state='disabled',text='只試算 · 禁止送單')
            if self.demo_orders or self.workspace: self.preflight.configure(state='disabled')
            if strict:
                for button in self.manual_buttons: button.configure(state='disabled')
            for widget in (self.gate,self.connect,self.enable,self.real,self.entry,self.scanbutton,self.combo):
                widget.configure(state='disabled')
            self.code='OK'
            who='教學 Demo' if self.classroom else f'{label} · {b.account.server}'
            self.status.set(('' if self.workspace else who+' · ')+q.symbol+'   /   '+('OpenBot 本機插件已啟動' if self.server else '本機模式'))
            if room:
                self.status.set('多標的   /   OpenBot 交易室已連接 · '+('只試算，無送單功能' if readonly else '須本人最後確認'))
                self.detail.set('等待提問   ·   每輪重新掃描券商合約，毋須重新連線。')
                if chat:
                    self.status.set('已連接首席投資官 · 直接喺 OpenBot 交易室講一句就得。')
                    self.detail.set('「今日納指行情如何？」只分析。多個合約請按提示選擇。\n「幫我買黃金」收齊四票、風控通過就自動落單。\n「幫我買張 EURUSD 0.01手」只按指定手數，一筆最多 0.01 手。')
                elif automatic:
                    self.status.set('自動確認 · 請在上方輸入明確買賣指示，再把委派貼給首席投資官。')
                    self.detail.set('只限本機授權的單次指示。四席反對仍可送單。\n聊天提問不會自動執行。只用可信任的私人頻道。')
                return
            self.detail.set('已啟用，等待預覽。'+(f'  已核對券商時間差 {q.api.offset} 秒。' if matches_profile(b,i) else ''))
        except Exception as e:
            if self.workspace and not self.gateway:
                self.desk.api.lock()
                if self.server:
                    self.server.close()
                    self.server=None
            self.error(e)

    def start_local(self):
        g=self.gateway
        if not g or not self.automatic or self.lost or self.readonly or not self.local_room: return
        with g.lock:
            try:
                require(self.bound==g.quick.b and self.live_opt.get()==(self.bound.mode=='LIVE'),
                        'Wrong MT5 account type')
                text=g.open_local(self.order_text.get())
                try:
                    self.w.clipboard_clear()
                    self.w.clipboard_append(text)
                except Exception:
                    g.local_order=None
                    g.quick.cancel()
                    g.consumed=True
                    raise
                self.order_text.set('')
                self.order_button.configure(state='disabled')
            except Exception as e:
                self.room_epoch=g.quick.epoch
                self.status.set('未新增指示 · '+str(e))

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
        self.dissent.set('')
        self.send.configure(state='disabled',text='等待預覽')
        self.clock.set('')

    def show(self):
        q=self.gateway.quick
        v,rule,expiry=q.pending
        t=v.ticket
        mode=t['mode']
        self.view=v
        self.code='OK'
        self.status.set(('' if self.workspace else ('教學 Demo' if self.classroom else q.b.mode)+' · ')+q.symbol+'   /   預覽已通過本機檢查')
        self.previewed=True
        self.cancelled=False
        self.label.configure(fg='#ad1425' if mode=='LIVE' else '#113d58')
        method='M15 結構' if rule['method']=='swing' else f"ATR × {rule['atr']}"
        who='教學 Demo  ·  無送單功能' if self.classroom else f'{mode}  ·  {v.account.login}  ·  {v.account.server}'
        direction='買入' if t['side']=='BUY' else '賣出'
        self.detail.set(('' if self.workspace else who+'\n')+
            f"{t['symbol']}   {direction} {t['side']}   {t['volume']} 手  ·  市價參考 {v.price:.12g}\n"
            f"合約 {q.signature[4]:g}  ·  最小手數 {q.signature[6]:g}  ·  步進 {q.signature[7]:g}\n"
            f"止損 SL {t['sl']:.12g}     止盈 TP {t['tp']:.12g}   ·   {method}  目標 {rule['rr']:g}R\n"
            f"估算損失 {v.risk_estimate:.2f} {v.account.currency}  /  預算 {v.risk_budget*rule['risk_share']:.2f}\n"
            f"保證金 {v.margin:.2f}  ·  點差 {v.spread:.10g}  ·  偏離上限 {v.limits.max_drift_price:g}\n"
            f"核對時間 {v.checked_at:%H:%M:%S} UTC  ·  尚未送單")
        if self.local_room and self.gateway.goal.startswith('DIRECT_'):
            names=dict(simons='量化',livermore='趨勢',dalio='宏觀',buffett='價值')
            votes=self.gateway.ballot.votes
            warnings=[names[r]+'（'+('觀望' if v['stance']=='WAIT' else '反向')+'）'+v['risk'][:45] for r,v in votes.items() if v['stance']!=t['side']]
            self.dissent.set('本人指示單 · '+('未獲一致支持，請核對風險\n'+'\n'.join(warnings) if warnings else '四席同向'))
            self.status.set('按準備時新報價計算，請核對方向、價格及風險。未送單。' if mode=='DEMO'
                            else '請核對本人指定方向及合約，未送單。')
        if self.readonly:
            prefix='指定方向演練，並非投票建議' if self.gateway.goal.startswith('DRILL_') else '只試算'
            self.status.set(q.symbol+'   /   '+prefix+' · 無送單功能')
        if not self.classroom and not self.readonly:
            action='確認真倉送出' if mode=='LIVE' else '確認送出'
            self.send.configure(state='disabled',text=f"{action} · {direction} {t['symbol']}" if self.workspace else f"確認送出 {mode} {t['side']}")
        self.ready=time.monotonic()+1
        self.w.deiconify()
        self.w.lift()

    def poll(self):
        g=self.gateway
        if self.workspace and not self.lost and time.monotonic()>=self.next_health and (not g or g.lock.acquire(blocking=False)):
            try:
                self.next_health=time.monotonic()+2
                self.desk.api.guard()
            except Exception:
                self.lost=True
                self.session_text.set('配對已停止')
                if self.charts and self.charts.winfo_exists(): self.charts.destroy()
                self.chart_button.configure(state='disabled')
                self.desk.api.lock()
                if g:
                    g.enabled=False
                    if self.local_room:
                        g.finish_execution(g.local_order,cancelled=True)
                        g.local_order=None
                    g.quick.stop()
                self.clear()
                self.badge.configure(text='帳戶連線已失效',fg='#ffbaaa')
                self.status.set('帳戶、權限或連線有變。請結束配對再連接。')
                self.detail.set('已鎖定交易，舊預覽失效。')
                self.enable.configure(state='disabled')
            finally:
                if g: g.lock.release()
        if g and not self.lost and g.lock.acquire(blocking=False):
            try:
                q=g.quick
                ballot=g.ballot
                chart=ballot.base if ballot else q.review_base if q.pending else None
                self.chart_button.configure(state='normal' if chart and 'frames' in chart and not q.closed else 'disabled')
                if self.charts and self.charts.winfo_exists() and (self.chart_base is not chart or q.closed):
                    self.charts.destroy()
                if self.local_room and self.room_epoch!=q.epoch:
                    self.room_epoch=q.epoch
                    self.shown_example=None
                    self.pick.set(q.symbol)
                    self.clear()
                    if self.readonly: self.send.configure(text='只試算 · 禁止送單')
                    if q.symbol:
                        self.status.set(q.symbol+'  /  '+('歷史回放 · 禁止送單' if q.historical else '只試算 · 禁止送單' if self.readonly else '須本人最後確認'))
                        self.detail.set(f'{q.symbol}   ·   合約大小 {q.signature[4]:g}    最小 {q.signature[6]:g} 手    步進 {q.signature[7]:g}\n五週期核票中，可按「勢位態圖」對照本輪 K 線。')
                        if g.local_order:
                            self.status.set(f'已複製 {q.b.mode} {g.local_order.side} {q.symbol} · 請貼給 @首席投資官，勿重送。')
                            if g.chat:
                                phase='已換線，四席重新分析' if g.local_order.refreshed else '已核對本人原句，四席分析中'
                                size=g.local_order.requested_volume
                                sizing=f'{size:f} 手' if size is not None else '按風控計手數'
                                self.status.set(f'{phase} · {g.local_order.side} {q.symbol} · {sizing}，勿重送。')
                            self.detail.set('本單將自動確認，四票反對仍可執行。\n收齊四票及通過風控後送出一次。\n送出前可按「取消預覽」撤回。')
                    else:
                        self.status.set('多標的交易室已連接。請指定本輪標的。')
                        self.detail.set('等候新一輪。沒有待確認工單。')
                if self.local_room and q.example and self.shown_example is not q.example:
                    self.shown_example=q.example
                    sym,side,ts,price,vol,sl,tp=q.example
                    self.detail.set(f'歷史回放    {sym}    {side}    {vol:g} 手\nMT5 原始報價時間   {ts}\n歷史參考 {price:.12g}    止損 {sl:.12g}    止盈 {tp:.12g}\n已收 M15 結構    2R    只作教學，未作券商送單預檢。')
                    self.status.set('歷史回放 · 非即時行情 · 禁止送單')
                    self.previewed=True
                    self.w.lift()
                hint='未啟用四席核票'
                if ballot:
                    left=max(0,int(ballot.until-time.monotonic()))
                    hint='四席核票   '+str(len(ballot.votes))+'/4   ·   '+(str(left)+' 秒' if left else '等待新一輪')
                    if self.local_room and q.example:
                        hint='四席核票 4/4  ·  歷史回放完成'
                    elif self.local_room and ballot.final_id and not q.pending and g.consumed:
                        hint+='   /   '+('僅研究' if g.goal=='RESEARCH' else '已結束')
                        if not g.ready_side and q.symbol:
                            self.detail.set(q.symbol+'  ·  '+('研究完成' if g.goal=='RESEARCH' else '未符合方向或共識條件')+'，沒有待確認工單。')
                    elif ballot.final_id:
                        hint+='   /   '+(ballot.allowed or '觀望')
                        if left and ballot.allowed and 'trader' in g.seats:
                            hint+=' · '+('待本人核對' if q.pending else ('等首席交易官' if q.scans else '請重新分析'))
                self.seat_status.set('覆盤紀錄不完整，請檢查磁碟。' if q.log_failed else hint)
                if g.problem:
                    self.code=g.problem
                    self.status.set(explain(g.problem))
                    g.problem=None
                if self.workspace:
                    kind='只試算' if self.readonly else '自動確認 · 限本機單次授權' if self.automatic else '逐單本人確認'
                    if self.local_room and g.chat: kind='OpenBot 一句落單 · 自動確認'
                    self.session_text.set(f'{kind} ｜ 已配對 · 關閉或斷線即停止新單')
                if self.automatic:
                    if g.local_order and (q.closed or time.monotonic()>=g.local_order.until
                                           or (g.consumed and not q.pending)):
                        g.finish_execution(g.local_order,cancelled=True)
                        g.local_order=None
                        q.cancel()
                        g.consumed=True
                        self.clear()
                        self.detail.set('本輪已停止，未送單。請核對狀態。')
                    self.order_button.configure(state='disabled' if q.closed or g.local_order or q.pending else 'normal')
                if q.closed:
                    q.stop()
                    self.code='P02'
                    self.clear()
                    self.session_text.set('配對已停止 · 不會平倉')
                    self.status.set('請結束配對，重新核對帳戶後啟用。')
                    self.detail.set('已停止或帳戶有變，請結束配對並重新掃描。')
                elif self.automatic and g.local_order and q.pending:
                    self.show()
                    self.submit_locked(g.local_order)
                elif q.pending:
                    if q.pending[0] is not self.view: self.show()
                    left=q.pending[2]-time.monotonic()
                    self.clock.set(f'預覽剩餘 {max(0,int(left))} 秒' if left>0 else '已過期，請重算或取消。')
                    if not self.classroom and not self.readonly: self.send.configure(state='normal' if left>0 and time.monotonic()>=self.ready else 'disabled')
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
            if self.automatic and not self.gateway.local_order and not self.gateway.quick.pending and self.gateway.consumed: return
            if self.view and self.gateway.quick.pending: self.cancelled=True
            if self.local_room:
                self.gateway.finish_execution(self.gateway.local_order,cancelled=True)
                self.gateway.local_order=None
            if self.local_room and self.gateway.chat:
                self.gateway.chat.since=time.time()
            self.gateway.quick.cancel()
            self.clear()
            self.detail.set('已取消預覽。')
            if self.automatic:
                self.status.set('已撤回尚未執行的指示。已送出的交易不受影響。')
            if self.local_room: self.gateway.consumed=True

    def confirm(self):
        if self.classroom or self.readonly or self.lost: return
        if self.workspace and self.live_opt.get()!=(self.bound.mode=='LIVE'): return
        if self.demo_orders and (self.live.get() or not self.gateway or self.gateway.quick.b.mode!='DEMO'): return
        if not self.gateway or not self.view or time.monotonic()<self.ready: return
        with self.gateway.lock:
            if self.local_room and self.gateway.local_order: return
            self.submit_locked()

    def submit_locked(self,order=None):
        shown=self.view
        result=None
        attempting=False
        def mark_attempt():
            nonlocal attempting
            attempting=True
        objections=self.dissent.get()
        self.clear()
        try:
            if order:
                g=self.gateway
                require(self.automatic and self.local_room and not self.readonly and not self.lost
                        and self.bound==g.quick.b and self.live_opt.get()==(self.bound.mode=='LIVE'),
                        '本機授權不符')
                order.validate(g,shown)
                g.local_order=None
                g.quick.record('AUTO ATTEMPT',shown)
            if self.local_room:
                q=self.gateway.quick
                require(q.pending and q.pending[0] is shown and q.symbol==shown.ticket['symbol']
                        and self.pick.get()==q.symbol and not q.classroom and not q.historical and not q.research,'合約規格有變')
                self.desk.api.enable(q.b,q.symbol,self.room_answer,self.live_opt.get())
            try:
                result=self.gateway.quick.approve_here(shown,before_send=mark_attempt)
            finally:
                if self.local_room: self.desk.api.lock()
            state=result['state']
            title={'DONE':'已收到成交回執，請核對持倉與 SL/TP','PARTIAL':'部分成交，未成交餘額勿重送','UNKNOWN':'未能確認結果，請查持倉及歷史','PLACED':'已受理，仍待核對成交','REJECTED':'遭拒絕，請核對回報碼'}.get(state,'請核對紀錄')
            self.code='R04' if state in ('PARTIAL','UNKNOWN','PLACED') else 'OK'
            receipt=result['broker_result']
            t=shown.ticket
            requested=f"{t['symbol']} {t['side']}  ·  送出要求 SL {t['sl']:.12g}  TP {t['tp']:.12g}\n" if order else ''
            self.detail.set(requested+f"{state}  ·  {title}\n回報碼 {receipt.get('retcode')}  ·  成交編號 {receipt.get('deal')}\n回報價 {receipt.get('price')}  ·  手數 {receipt.get('volume')}\n請勿重複送單。")
        except Exception as e:
            self.error(e)
            if not attempting:
                from execution_receipt import stopped
                if order:
                    self.gateway.finish_execution(order,cancelled=True,reason=self.code)
                self.detail.set(stopped(self.code)['message'])
            else:
                self.detail.set('已停止，請先查 MT5 及本機紀錄，切勿重送。\n'+str(e))
        finally:
            if order:
                self.gateway.finish_execution(order,result,shown,cancelled=not attempting)
                self.gateway.local_order=None
                self.dissent.set(objections)
                if self.gateway.quick.pending:
                    self.gateway.quick.stop()
                self.status.set('自動確認已處理一次，請核對下方結果。' if self.code in ('OK','R04') else self.status.get())

    def close(self):
        self.room_answer=None
        if self.timer: self.w.after_cancel(self.timer)
        if self.gateway:
            self.gateway.enabled=False
            with self.gateway.lock:
                if self.local_room:
                    self.gateway.finish_execution(self.gateway.local_order,cancelled=True)
                    self.gateway.local_order=None
                self.gateway.quick.stop()
        if self.workspace: self.desk.api.lock()
        if self.server: self.server.close()
        self.w.destroy()

