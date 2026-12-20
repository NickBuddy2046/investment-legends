"""Private local study log. Never modifies or resolves the order ledger."""
from contextlib import closing
import json
import sqlite3
from trade_core import stamp, utc_now


def path(q):
    return q.journal.path.with_name('study-class.sqlite3' if q.classroom else 'study-desk.sqlite3')


def write(q,event,view=None,rule=None):
    record=dict(utc=stamp(utc_now()),mode=q.b.mode,symbol=q.symbol,event=event,
                seats=q.ballot.votes if q.ballot else {})
    ref=''
    if view:
        t=view.ticket
        ref=t['proposal_id']
        record.update(side=t['side'],entry=view.price,sl=t['sl'],tp=t['tp'],volume=t['volume'],
                      rule=rule,risk=view.risk_estimate,currency=view.account.currency)
    with closing(sqlite3.connect(path(q),timeout=.2)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS study (ref TEXT, data TEXT)')
        db.execute('INSERT INTO study VALUES (?,?)',(ref,json.dumps(record,ensure_ascii=False,allow_nan=False)))
        db.execute('DELETE FROM study WHERE rowid <= (SELECT rowid FROM study ORDER BY rowid DESC LIMIT 1 OFFSET 199)')


def entries(q):
    if not path(q).exists():
        return []
    with closing(sqlite3.connect(path(q).resolve().as_uri()+'?mode=ro',uri=True,timeout=.5)) as db:
        rows=db.execute('SELECT ref,data FROM study ORDER BY rowid DESC LIMIT 200').fetchall()
    result=[]
    for ref,data in rows:
        d=json.loads(data)
        if ref and not q.classroom:
            receipt=q.journal.lookup(ref)
            if receipt:
                d['state']=receipt[0]
                raw=json.loads(receipt[1] or '{}')
                d['receipt']={k:raw.get(k) for k in ('retcode','price','volume')}
        result.append(d)
    return result


def review(parent,q):
    import tkinter as tk
    from tkinter import ttk, messagebox
    if not messagebox.askokcancel('私人覆盤','會顯示這個 Windows 使用者跨帳戶的本機紀錄及研究文字。請先停止投影。',parent=parent):
        return
    rows=entries(q)
    if not rows:
        return messagebox.showinfo('覆盤','尚無本機速覽紀錄。',parent=parent)
    win=tk.Toplevel(parent)
    win.title('四大天王   /   私人覆盤')
    win.transient(parent)
    win.grab_set()
    f=ttk.Frame(win,padding=16)
    f.pack(fill='both',expand=True)
    ttk.Label(f,text='決策覆盤   /   最近 200 項',font=('Segoe UI',16,'bold')).pack(anchor='w')
    ttk.Label(f,text='按 UTC 排序，跨帳戶。只記本機快速預覽及核票。成交與盈虧請另查 MT5。').pack(anchor='w',pady=6)
    pick=ttk.Combobox(f,state='readonly',width=74,values=[
        f"{d['utc']}   {d['mode']}   {d['symbol']}   {d['event']}   {d.get('state','')}" for d in rows])
    pick.pack(fill='x')
    text=tk.Text(f,width=75,height=18,wrap='word',font=('Segoe UI',11),padx=13,pady=12,
                 bg='#10283e',fg='#e8f5f6',relief='flat')
    scroll=ttk.Scrollbar(f,command=text.yview)
    scroll.pack(side='right',fill='y',pady=8)
    text.configure(yscrollcommand=scroll.set)
    text.pack(fill='both',expand=True,pady=8)
    def show(*_):
        d=rows[pick.current()]
        lines=[f"{d['mode']}   /   {d['symbol']}   ·   {d['event']}"]
        if 'side' in d:
            r=d['rule']
            lines+=[f"{d['side']}   參考 {d['entry']}   SL {d['sl']}   TP {d['tp']}   {d['volume']} 手",
                    f"{r['method']} {r.get('atr','')}   {r['rr']}R   預算比例 {r['risk_share']:.0%}   估算損失 {d['risk']:.2f} {d['currency']}"]
            if 'state' in d:
                a=d['receipt']
                lines+=[f"本機回執 {d['state']}   代碼 {a['retcode']}   回報價 {a['price']}   手數 {a['volume']}"]
            else:
                lines+=['無對應送單紀錄。不能據此判斷券商狀態。']
        if not d['seats']:
            lines+=['本次沒有四席核票紀錄。']
        for role,v in d['seats'].items():
            lines+=['',role.upper()+'   /   '+v['stance'],'觀察   '+v['evidence'],'風險   '+v['risk'],'欠缺   '+v['unknown']]
        lines+=['','覆盤問題   哪項證據最薄弱？甚麼情況會令原來判斷失效？']
        text.configure(state='normal')
        text.delete('1.0','end')
        text.insert('1.0','\n'.join(lines))
        text.configure(state='disabled')
    pick.bind('<<ComboboxSelected>>',show)
    pick.current(0)
    show()
    win.protocol('WM_DELETE_WINDOW',lambda:(win.destroy(),parent.grab_set()))
