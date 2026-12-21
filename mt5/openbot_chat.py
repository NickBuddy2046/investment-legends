"""Opt-in, same-user Demo adapter. An OpenBot projection is NOT a live trading credential."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import time
from trade_core import TradeError, require

CHANNEL='四大天王 AI 交易室'
STOP='未能核對交易室本人指令，已停止。'


@dataclass(frozen=True)
class Request:
    seq: int
    message: str
    task: str
    created: float
    text: str


def parse_chat(text):
    # Only a complete imperative is actionable. Never search for a buy/sell substring.
    from room import parse_local
    require(isinstance(text,str) and 0<len(text)<=96 and all(c.isprintable() for c in text),STOP)
    text=text.strip()
    text=re.sub(r'^首席投資官[，, ]+','',text)
    text=re.sub(r'^(?:麻煩|請你|請|唔該) *(?:幫我)? *(?=買|賣|沽|做多|做空|做空倉|開多|開空)','',text)
    text=re.sub(r'^(?:幫我)?(?:做多|開多)','買入',text)
    text=re.sub(r'^(?:幫我)?(?:做空|開空)','賣出',text)
    # A single ticket is not a lot. Accept one counter only, never discard sizing.
    text=re.sub(r'^((?:請)?(?:幫我)?(?:買入|賣出|買|賣|沽出|沽)) *(?:一|1) *(?:張|筆|單) *',r'\1',text)
    for alias,sym in [('歐元兌美元','EURUSD'),('歐元兑美元','EURUSD'),('欧元兑美元','EURUSD')]:
        if text.rstrip('。！!').endswith(alias):
            text=text.replace(alias,sym)
    side,asset=parse_local(text,'DEMO')
    require(not re.fullmatch('(?i:BUY|SELL|NOW|LIVE|DEMO|LIMIT|STOP|MARKET)',asset),STOP)
    return side,asset


class DemoChat:
    """The panel owns this cursor. Nothing from a tool call sets sender, room or text."""
    def __init__(self,path=None):
        self.path=Path(path) if path else Path(os.environ['APPDATA'])/'OpenBot'/'openbot.db'
        self.binding=None
        self.used=set()
        self.floor=self.latest().seq
        self.since=time.time()

    def latest(self):
        try:
            require(self.path.is_file() and not self.path.is_symlink(),STOP)
            uri=self.path.absolute().as_uri()+'?mode=ro'
            with closing(sqlite3.connect(uri,uri=True,timeout=.4)) as db:
                db.execute('PRAGMA query_only=ON')
                db.execute('PRAGMA trusted_schema=OFF')
                db.execute('BEGIN')
                rows=db.execute("""SELECT channel_id,channel_json FROM projection_channels
                    WHERE json_extract(channel_json,'$.name')=? LIMIT 2""",(CHANNEL,)).fetchall()
                require(len(rows)==1,STOP)
                cid,raw=rows[0]
                ch=json.loads(raw)
                lead=ch['leadAgentId']
                members=tuple(sorted(x['agentId'] for x in ch['members']))
                require(ch['id']==cid and ch['archived'] is False and lead in members
                        and len(set(members))==len(members)==6,STOP)
                authors=db.execute("""SELECT DISTINCT json_extract(message_json,'$.author.id')
                    FROM projection_channel_messages WHERE channel_id=?
                    AND json_extract(message_json,'$.author.kind')='member' LIMIT 2""",(cid,)).fetchall()
                require(len(authors)==1,'只支援已有本人發言嘅單人私人交易室。')
                owner=authors[0][0]
                require(re.fullmatch(r'[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}',owner),STOP)
                binding=(cid,owner,lead,members,ch['createdAt'],ch['instructions'])
                require(self.binding in (None,binding),STOP)
                seq,mid,raw=db.execute("""SELECT sequence,message_id,message_json FROM projection_channel_messages
                    WHERE channel_id=? AND json_extract(message_json,'$.author.kind')='member'
                    ORDER BY sequence DESC LIMIT 1""",(cid,)).fetchone()
                m=json.loads(raw)
                v=m['message']
                require(m['author']['id']==owner and m['channelId']==cid and m['id']==mid==v['id']
                        and m['sequence']==seq and type(seq) is int and v['author']=='user',STOP)
                if self.binding is None:
                    self.binding=binding
                    return Request(seq,mid,'',0,'')
                require(m['superseded'] is False and not m.get('deleted') and v['status']=='completed'
                        and not any(v.get(k) for k in ('replyToMessageId','attachments','editedAt','itemType','deleted'))
                        and not m.get('editedAt'),STOP)
                task=json.loads(db.execute("""SELECT task_json FROM projection_channel_tasks
                    WHERE channel_id=? AND task_id=?""",(cid,m['taskId'])).fetchone()[0])
                require(task['ownerAgentId']==lead and task['requestMessageId']==mid
                        and task['state'] not in ('cancelled','canceled','failed','paused'),STOP)
                dt=datetime.fromisoformat(v['createdAt'].replace('Z','+00:00'))
                require(dt.tzinfo is not None,STOP)
                text=v['text'].removeprefix('@[首席投資官](agent:'+lead+') ')
                return Request(seq,mid,m['taskId'],dt.timestamp(),text)
        except TradeError:
            raise
        except Exception:
            raise TradeError(STOP) from None

    def _take_new(self,q):
        require(q.b.mode=='DEMO' and not q.classroom and q.limit_template.max_volume<=.01,STOP)
        req=self.latest()
        require(req.seq>self.floor and req.message not in self.used and req.created>=self.since
                and 0<=time.time()-req.created<=60,'只接受啟用後一分鐘內嘅新指令。')
        self.floor=req.seq
        self.used.add(req.message)
        return req

    def choose(self,q,asked):
        from instrument_names import parse_alias
        req=self._take_new(q)
        alias=parse_alias(asked)
        require(alias and alias[1] and req.text.strip() in ('揀'+asked,'揀 '+asked),'只可由本人指定完整合約。')
        book=q.book.refresh()
        self.verify(req)
        item,choices=book.decide(asked,remember=True)
        if choices is not None:
            return choices
        return dict(status='SELECTED',symbol=item.name,submitted=False,
                    message='今次連線已選 '+item.name+'。只選合約，沒有下單。')

    def claim(self,q,side,asked):
        from instrument_names import parse_alias
        req=self._take_new(q)
        direction,asset=parse_chat(req.text)
        require(direction==side,'買賣方向不符。')
        book=q.book.refresh()
        original,choices=book.decide(asset)
        if choices is not None:
            return None,choices
        agent,_=book.decide(asked)
        require(agent and original.name==agent.name,'代號唔一致或有多個選擇，請指定券商完整代號。')
        # Only a verified human phrase with the actual contract can set a preference.
        alias=parse_alias(asset)
        if alias and alias[1]:
            self.verify(req)
            book.decide(asset,remember=True)
        return req,original.name

    def verify(self,req):
        require(self.latest()==req and req.seq==self.floor and req.message in self.used
                and 0<=time.time()-req.created<=360,'指令已改變、被撤回或逾時，未送單。')
