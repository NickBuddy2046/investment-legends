"""Local meeting ledger. Accept native receipts, never log in or submit orders."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import uuid

ROLES = {
    'buffett': ('Warren Buffett', 'Warren Edward Buffett', 'Buffett', '巴菲特', '巴菲特先生'),
    'livermore': ('Jesse Livermore', 'Jesse L Livermore', 'Livermore', '利佛摩', '利弗莫爾'),
    'dalio': ('Ray Dalio', 'Dalio', '達利歐', '達里奧'),
    'simons': ('Jim Simons', 'James Simons', 'Simons', '西蒙斯')
}
FOCUS = {
    'buffett': '核對標的、資產性質、機會成本及持有論據，不替非企業資產編造估值。',
    'livermore': '核對趨勢、突破、假突破與結構失效條件，只採用已收線資料。',
    'dalio': '分析風險情境、流動性與宏觀資料缺口，不杜撰新聞或利率。',
    'simons': '核對樣本、波幅、交易成本及可驗證性，沒有回測不報勝率。'
}
TEST = {'symbol':'TEST','scenario':'虛構資料，只有三個收市價 100、102、105，沒有成交量、宏觀資料或合約規格。請指出一個不能得出的結論。'}
MAX_AGE = 180


def check(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    check(len(pairs)==len(dict(pairs)), 'Duplicate JSON field')
    return dict(pairs)


def parse(raw):
    check(len(raw)<=262144, 'Input too large')
    return json.loads(raw, object_pairs_hook=unique)


def read(path):
    return parse(sys.stdin.read(262145) if str(path)=='-' else Path(path).read_text('utf-8-sig'))


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',',':'), sort_keys=True)


def save(path, data):
    with path.open('x',encoding='utf8') as f:
        f.write(encode(data))


def key(name):
    return re.sub(r'[\s._·-]+','',unicodedata.normalize('NFKC',name).casefold())


def ident(value):
    check(isinstance(value,str) and str(uuid.UUID(value))==value.lower(), 'Expected native UUID')
    return value.lower()


def match(platform, roster, override=None):
    check(platform in ('openbot','hermes'), 'Unknown host')
    check(roster.get('truncated') is False,'Full untruncated roster required')
    options={}
    for item in roster['bots']:
        i=item['id']
        if platform=='openbot':
            i=ident(i)
        else:
            check(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}',i),'Invalid profile name')
        check(i not in options and isinstance(item['name'],str),'Invalid or duplicate member')
        options[i]=item['name']
    bindings={}
    override=override or {}
    check(not set(override)-set(ROLES),'Unknown role')
    for role, names in ROLES.items():
        hits=[i for i,name in options.items() if key(name) in {key(n) for n in names}]
        if role in override:
            hits=[override[role]] if override[role] in options else []
        check(len(hits)==1, f'{role}: missing or ambiguous. Confirm the actual Bot ID.')
        bindings[role]=hits[0]
    check(len(set(bindings.values()))==4,'Four distinct agents required')
    return {'platform':platform,'members':bindings}


def market(raw, now):
    check(raw.get('fresh') is True and raw['mode'] in ('DEMO','LIVE'),'Fresh, paired market required')
    check(re.fullmatch(r'[A-Za-z0-9._+#-]{1,40}',raw['symbol']),'Bad symbol')
    check(re.fullmatch(r'[A-Za-z0-9_-]{32}',raw['session']),'Session missing')
    tick=raw['tick_at']
    check(isinstance(tick,str) and tick.endswith('Z') and -5<=now-datetime.fromisoformat(tick[:-1]+'+00:00').timestamp()<=15,'Expired tick')
    def num(n):
        check(type(n) in (int,float) and math.isfinite(n) and n>0,'Invalid quote or bar')
        return n
    bid,ask=num(raw['bid']),num(raw['ask'])
    check(ask>=bid and ask-bid<=num(raw['spread_cap'])+1e-10,'Invalid or excessive spread')
    bars=raw['m15']
    selected={k:num(bars[k]) for k in ('low10','high10','low20','high20','atr14','first_close','last_close')}
    check(len(bars['closes'])==14,'Incomplete closes')
    selected['closes']=[num(n) for n in bars['closes']]
    bar=bars['bar_open_utc']
    check(bar.endswith('Z') and 895<=now-datetime.fromisoformat(bar[:-1]+'+00:00').timestamp()<=1805,'Stale M15 bar')
    selected['bar_open_utc']=bar
    drift=raw['drift_cap']
    check(type(drift) in (float,int) and math.isfinite(drift) and drift>=0,'Bad drift limit')
    check(selected['low20']<=selected['low10']<=selected['last_close']<=selected['high10']<=selected['high20']
          and selected['last_close']==selected['closes'][-1],'Inconsistent market structure')
    public={'symbol':raw['symbol'],'bid':bid,'ask':ask,'tick_at':tick,'m15':selected,'tick_size':num(raw['tick_size'])}
    lock=hashlib.sha256(encode([raw['session'],raw['mode'],raw['symbol'],selected,public['tick_size'],raw['spread_cap'],drift]).encode()).hexdigest()
    return public,lock


def prepare(team, snapshot=None, role=None, now=None):
    now=time.time() if now is None else now
    data,lock=(TEST,None) if snapshot is None else market(snapshot,now)
    meeting=str(uuid.uuid4())
    roles=[role] if role else list(ROLES)
    check(set(team['members'])==set(ROLES) and len(set(team['members'].values()))==4,'Invalid team')
    tasks={}
    for r in roles:
        body=(f'只做研究。使用你的 legends-{r} 方法。{FOCUS[r]} 只根據以下資料，不操作工具、不委派、不下單。'
              '若缺少該技能，回覆 MISSING_SKILL。否則只回傳單個 JSON 物件，保留 meeting 和 role，'
              '填寫繁體中文 evidence、risk 和 unknown，各一至兩句，勿加 Markdown。'
              +encode({'meeting':meeting,'role':r,'evidence':'','risk':'','unknown':''})+' 資料 '+encode(data))
        check(len(body.encode('utf-16-le'))<=8000,'Task too long')
        tasks[r]={'botId':team['members'][r],'task':body}
    return dict(meeting=meeting,created=now,team=team,lock=lock,snapshot=data,tasks=tasks)


def message(value, role, meeting):
    reply=parse(value)
    check(isinstance(reply,dict) and set(reply)=={'meeting','role','evidence','risk','unknown'},'Reply shape mismatch')
    check(reply['role']==role and reply['meeting']==meeting, 'Wrong meeting or role')
    for k in ('evidence','risk','unknown'):
        check(isinstance(reply[k],str) and 0<len(reply[k].strip())<=900 and reply[k].strip() not in ('可核對的觀察','主要風險','缺少甚麼及影響','MISSING_SKILL'),'Missing or excessive research text')
    return reply


def started(meeting, receipts):
    out={}
    check(set(receipts)==set(meeting['tasks']),'Missing assigned task')
    for role,t in meeting['tasks'].items():
        r=receipts[role]
        check(r['status']=='queued' and r['botId']==t['botId'],'Wrong recipient or assignment')
        out[role]=ident(r['runId'])
    check(len(set(out.values()))==len(out),'Duplicate Run ID')
    return out


def collect(meeting,runs,results,now=None):
    age=(time.time() if now is None else now)-meeting['created']
    check(0<=age<=300,'Meeting timed out')
    check(set(runs)==set(meeting['tasks'])==set(results),'Incomplete meeting')
    check(len(set(runs.values()))==len(runs),'Duplicate runs')
    validated={}
    for role,run in runs.items():
        item=results[role]
        expected=meeting['tasks'][role]['botId']
        check(item['status']=='completed' and item['botId']==expected and item['runId']==run,'Failed or mismatched receipt')
        validated[role]=dict(botId=expected,runId=run,report=message(item['result'],role,meeting['meeting']))
    return dict(meeting=meeting['meeting'],reports=validated,full_council=set(validated)==set(ROLES),
                fixture=meeting['lock'] is None,source=meeting['team']['platform'],order_authorized=False)


def reuse(meeting,result,team,snapshot,now=None):
    now=time.time() if now is None else now
    check(meeting['team']==team and result['meeting']==meeting['meeting'],'Meeting or team changed')
    check(result['full_council'] and not result['fixture'] and set(result['reports'])==set(ROLES),'Full market council required')
    check(0<=now-meeting['created']<=MAX_AGE,'Research expired')
    for role,entry in result['reports'].items():
        check(entry['botId']==team['members'][role],'Wrong author')
        message(encode(entry['report']),role,result['meeting'])
    check(len({ident(entry['runId']) for entry in result['reports'].values()})==4,'Duplicate runs')
    current,lock=market(snapshot,now)
    check(lock==meeting['lock'],'Account session, mode, symbol or market structure changed')
    for k in ('bid','ask'):
        check(abs(current[k]-meeting['snapshot'][k])<=snapshot['drift_cap']+1e-10,'Quote drifted; reconvene')
    return dict(research=result,current=current,order_authorized=False)


def run_hermes(meeting):
    exe=shutil.which('hermes')
    check(exe and Path(exe).suffix.lower() not in ('.bat','.cmd'),'Native Hermes CLI required')
    def run(item):
        role,t=item
        profile=t['botId']
        check(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,62}',profile),'Invalid profile')
        job=subprocess.run([exe,'-p',profile,'chat','--oneshot','-Q','--query-file','-',
                            '--toolsets','skills','-s','legends-'+role],
                           input=t['task'],capture_output=True,text=True,encoding='utf8',timeout=120)
        check(job.returncode==0,f'{role}: Hermes CLI failed; no automatic retry')
        return role,dict(botId=profile,runId=str(uuid.uuid4()),status='completed',result=job.stdout.strip())
    with ThreadPoolExecutor(max_workers=4) as pool:
        replies=dict(pool.map(run,meeting['tasks'].items()))
    return collect(meeting,{k:v['runId'] for k,v in replies.items()},replies)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dir',type=Path,required=True,help='Private meeting folder outside the skills')
    cmds=parser.add_subparsers(dest='action',required=True)
    pair=cmds.add_parser('pair')
    pair.add_argument('--host',choices=['openbot','hermes'],required=True)
    pair.add_argument('--roster',required=True)
    pair.add_argument('--mapping')
    for cmd in ('prepare','hermes'):
        sub=cmds.add_parser(cmd)
        group=sub.add_mutually_exclusive_group(required=True)
        group.add_argument('--test',action='store_true')
        group.add_argument('--snapshot',help='Private inspect JSON file or - for stdin')
        sub.add_argument('--role',choices=ROLES)
    for cmd in ('started','collect','reuse'):
        sub=cmds.add_parser(cmd)
        sub.add_argument('--id',required=True)
        sub.add_argument('--input',required=True)
    a=parser.parse_args()
    root=a.dir
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=root/'team.json'
    if a.action=='pair':
        data=match(a.host,read(a.roster),read(a.mapping) if a.mapping else None)
        if path.exists():
            check(data==read(path),'Team changed. Verify IDs and pair in a new private folder.')
        else: save(path,data)
        return data
    team=read(path)
    if a.action in ('prepare','hermes'):
        check(team['platform']==('hermes' if a.action=='hermes' else 'openbot'),'Host mismatch')
        m=prepare(team,None if a.test else read(a.snapshot),a.role)
        folder=root/m['meeting']
        folder.mkdir(mode=0o700)
        save(folder/'meeting.json',m)
        if a.action=='prepare':
            return {k:m[k] for k in ('meeting','tasks')}
        result=run_hermes(m)
    else:
        folder=root/ident(a.id)
        m=read(folder/'meeting.json')
        check(m['meeting']==a.id and team==m['team'],'Team or meeting mismatch')
        data=read(a.input)
        if a.action=='reuse':
            return reuse(m,read(folder/'reports.json'),team,data)
        check(team['platform']=='openbot','Only OpenBot uses external receipts')
        if a.action=='started':
            runs=started(m,data)
            save(folder/'runs.json',runs)
            return runs
        result=collect(m,read(folder/'runs.json'),data)
    save(folder/'reports.json',result)
    return result


if __name__=='__main__':
    try:
        print(encode(main()))
    except Exception as e:
        print(encode({'complete':False,'error':str(e) if isinstance(e,ValueError) else type(e).__name__,
                      'order_authorized':False,'auto_retry':False}))
        sys.exit(2)

