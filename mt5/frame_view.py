"""Render the exact closed bars held by the meeting. Never access the terminal."""
from datetime import datetime,timezone
import tkinter as tk
from timeframes import TREND,FORM

ROLES={'D1':'長線方向','H4':'長線型態','H1':'短線位置','M30':'入市區域','M15':'入市時機'}


def show_frames(parent,data):
    w=tk.Toplevel(parent)
    w.title('勢位態圖  ·  '+data['symbol'])
    w.transient(parent)
    w.resizable(False,False)
    clock=data['bar_clock']
    h=min(107,max(74,(w.winfo_screenheight()-200)//5))
    canvas=tk.Canvas(w,width=800,height=5*h+110,bg='#f4f7fa',highlightthickness=0)
    canvas.pack()
    def label(x,y,text,size=10,color='#19334c',bold=False):
        return canvas.create_text(x,y,anchor='w',text=text,fill=color,
                                  font=('Microsoft JhengHei UI',size,'bold' if bold else 'normal'))
    history=clock=='MT5'
    title='歷史回放 · 禁止送單' if history else '本輪快照 · 非即時圖'
    timestamp=data.get('tick_mt5') or data['tick_at']
    label(15,19,data['symbol']+'   '+title,12,'#173968',True)
    label(455,19,f'{timestamp}   {clock}',10)
    label(15,44,'每列 21 根已收 K 線，虛線為之前 20 根高低位。移到 K 線上可核對開、高、低、收。',10)
    status=label(15,5*h+87,'深綠為升、橙紅為跌。各列獨立價格刻度，時間均為開盤時間。',10,'#0d5864',True)
    for j,(name,role) in enumerate(ROLES.items()):
        f=data['frames'][name]
        bars=f['ohlc']
        y=59+j*h
        canvas.create_rectangle(10,y,790,y+h-4,outline='',fill='white')
        label(20,y+15,name+'  '+role,10,'#1b446e',True)
        label(20,y+h*.49,TREND[f['trend']]+' · '+FORM[f['pattern']],9)
        label(20,y+h-18,f['open_time'],9,'#526b80')
        high=max(r[2] for r in bars)
        low=min(r[3] for r in bars)
        def px(price):
            return y+8+(high-price)/(high-low)*(h-20)
        for value in (f['support20'],f['resistance20']):
            canvas.create_line(188,px(value),609,px(value),fill='#889bab',dash=(3,4))
        for i,(ts,o,high_i,low_i,c) in enumerate(bars):
            x=198+i*20
            color='#08785f' if c>o else '#c24123' if c<o else '#526b80'
            canvas.create_line(x,px(high_i),x,px(low_i),fill=color,width=1,tags='wick')
            top,bottom=sorted((px(o),px(c)))
            canvas.create_rectangle(x-5,top,x+5,max(top+1,bottom),fill=color,outline='',tags='body')
        label(626,y+15,f"前高   {f['resistance20']:.10g}",9)
        label(626,y+h*.49,f"收市   {f['last_close']:.10g}",10,'#174471',True)
        label(626,y+h-18,f"前低   {f['support20']:.10g}",9)
    def hover(e):
        i,j=(e.x-188)//20,(e.y-59)//h
        if not (0<=i<21 and 0<=j<5): return
        name=list(ROLES)[j]
        ts,o,high,low,c=data['frames'][name]['ohlc'][i]
        when=datetime.fromtimestamp(ts,timezone.utc).strftime('%Y-%m-%d %H:%M')
        canvas.itemconfigure(status,text=f'{name}  {when} {clock}    開 {o:.10g}    高 {high:.10g}    低 {low:.10g}    收 {c:.10g}')
    canvas.bind('<Motion>',hover)
    w.bind('<Escape>',lambda e:w.destroy())
    return w
