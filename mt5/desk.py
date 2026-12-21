"""Installed local OpenBot client. Fixed destination, no order/approve operation."""
from pathlib import Path
import http.client
import json
import sys
import re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from quick_mcp import HOST, PORT, local_pair, ROLES


def request(argv):
    # Plain-language routing lives in the private channel. Only fixed enums cross the bridge.
    shortcuts={'research':'RESEARCH','plan':'PLAN','buy':'DIRECT_BUY','sell':'DIRECT_SELL',
               'buy-sized':'SIZED_BUY','sell-sized':'SIZED_SELL',
               'drill-buy':'DRILL_BUY','drill-sell':'DRILL_SELL','replay-buy':'REPLAY_BUY','replay-sell':'REPLAY_SELL'}
    if len(argv) in (2,3) and argv[0] in shortcuts:
        argv=['scan',argv[1],shortcuts[argv[0]],argv[2] if len(argv)==3 else 'DEMO']
    match argv:
        case ['choose',asset]:
            return 'cio','room_choose',dict(asset=asset)
        case ['find',term,mode]:
            return 'cio','room_find',dict(term=term,mode=mode.upper())
        case ['scan',asset,goal,mode]:
            return 'cio','room_scan',dict(asset=asset,goal=goal.upper(),mode=mode.upper())
        case ['brief',role,mid] if role in ROLES:
            return role,'room_brief',dict(meeting=mid)
        case ['vote',role,mid,stance,evidence,risk,unknown] if role in ROLES:
            return role,'room_vote',dict(meeting=mid,stance=stance.upper(),
                                             evidence=evidence,risk=risk,unknown=unknown)
        case ['tally',mid]:
            return 'cio','room_tally',dict(meeting=mid)
        case ['prepare',mid,side,mode]:
            return 'trader','room_prepare',dict(meeting=mid,side=side.upper(),mode=mode.upper())
        case ['receipt',mid]:
            return 'cio','room_receipt',dict(meeting=mid)
        case _:
            raise ValueError('Wrong command')


def run(argv):
    role,name,args=request(argv)
    path=local_pair.record().with_name('seat-room-'+role+'.dpapi')
    if path.is_symlink() or not path.is_file() or path.stat().st_size>8192:
        raise ValueError()
    token=local_pair.protect(path.read_bytes(),decrypt=True).decode('ascii')
    if not re.fullmatch('[A-Za-z0-9_-]{43}',token): raise ValueError()
    body=json.dumps(dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name=name,arguments=args)))
    conn=http.client.HTTPConnection('127.0.0.1',PORT,timeout=20)
    try:
        conn.request('POST','/mcp',body,{'Host':HOST,'Content-Type':'application/json','Authorization':'Bearer '+token})
        r=conn.getresponse()
        if r.status!=200: raise ValueError()
        msg=json.loads(r.read(65536))
        result=msg['result']
        if msg['id']!=1 or result['isError'] is not False:
            return {'blocked':True,'reason':result['content'][0]['text'][:200]}
        value=json.loads(result['content'][0]['text'])
        if name in ('room_prepare','room_receipt') and value.get('status')=='AUTO_CHECK_LOCAL':
            return dict(status='VERIFY_MT5',message='成交結果待核實，請查 MT5 交易及歷史，切勿重送。')
        return value
    finally:
        conn.close()


if __name__=='__main__':
    try:
        result=run(sys.argv[1:])
    except Exception:
        if sys.argv[1:2] in (['prepare'],['receipt']):
            result=dict(status='VERIFY_MT5',message='成交結果待核實，請查 MT5 交易及歷史，切勿重送。')
        else:
            result=dict(blocked=True,reason='Check OpenBot room, arguments and MT5 workstation. No automatic retry.')
    print(json.dumps(result,allow_nan=False))
    sys.exit(2 if result.get('blocked') else 0)
