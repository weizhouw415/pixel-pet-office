"""Account-only usage. No inference from message counts, tokens or context windows."""
from datetime import datetime
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import threading
import time

HOME = Path.home()
ROOT = Path(__file__).resolve().parent
UNKNOWN = 0xffffffff


def run(args, seconds=25):
    return subprocess.run(args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=seconds, check=True,
                          cwd=ROOT).stdout.decode()


def windows(kind,a=None,b=None,x=0,y=0):
    def percentage(value):
        if value is None:return 255
        if not 0 <= value <= 100: raise ValueError()
        return round(value)
    return [kind,percentage(a),percentage(b),x,y,UNKNOWN,UNKNOWN]


def agy():
    data=json.loads(run([str(HOME/'.local/bin/agy'),'usage','--json']))
    groups={}
    for group in data['command']['data']['groups']:
        slot={'Gemini Models':2,'Claude and GPT models':11}.get(group['name'])
        if slot is None:continue
        buckets={item['window']:item for item in group['buckets']}
        pct,reset=[],[]
        for key in ('5h','weekly'):
            entry=buckets.get(key,{})
            remaining=entry.get('remaining_fraction')
            pct.append(None if remaining is None else 100*remaining)
            iso=entry.get('reset_time')
            reset.append(int(datetime.fromisoformat(iso.replace('Z','+00:00')).timestamp()) if iso else 0)
        if any(v is not None for v in pct):groups[slot]=windows(1,*pct,*reset)
    return groups


def points(value):
    cents=Decimal(str(value).replace(',',''))*100
    if not cents.is_finite() or not 0<=cents<UNKNOWN:raise ValueError()
    return [2,255,255,0,0,int(cents),UNKNOWN]


def qwen():
    data=json.loads(run([str(HOME/'.qwenworkcn/bin/qwenwork'),'user','balance','-o','json'],10))
    obj=data.get('data',data)
    for key in ('availableCredits','available_credits','availablePoints','available_points','points','credits','balance'):
        if isinstance(obj.get(key),(str,int,float)):
            return {9:points(obj[key])}
    return {}


def visible():
    output={}
    pairs={}
    for row in run([str(ROOT/'SeatLabels')],40).splitlines():
        seat,_,label=row.partition(' ')
        if not seat.isdigit() or int(seat) not in (1,6,7,8,9,10): continue
        i=int(seat)
        match=re.fullmatch(r'(可用积分|剩余积分|积分余额|积分|Credits)\s*[:：]?\s*([0-9,.]+)\s*(?:积分|分|点|credits)?',label,re.I)
        if match and i in (6,9):
            output[i]=points(match[2])
        match=re.fullmatch(r'(当前周期|5\s*小时|5h|本周|周额度|Weekly|Pro|Flash|剩余额度|可用额度)\s*[:：]?\s*(?:剩余|可用|Remaining)?\s*([0-9.]+)\s*%',label,re.I)
        if match and (re.search('剩余|可用|remaining',label,re.I)):
            key=match[1].lower()
            kind=3 if key in ('pro','flash') else 1 if key.startswith('5') else 4
            pair=pairs.setdefault(i,[4,None,None])
            if kind!=4:pair[0]=kind
            pair[2 if key in ('flash','本周','周额度','weekly') else 1]=float(match[2])
    for i,args in pairs.items():output[i]=windows(*args)
    return output


class SeatUsage:
    def __init__(self):
        self.cache={}
        self.next=0
        self.thread=None

    def refresh(self):
        for source in (agy,qwen,visible):
            try:
                for i,row in source().items():
                    self.cache[i]=(time.monotonic(),row)
            except (OSError,subprocess.SubprocessError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError):
                continue

    def packets(self,local_epoch):
        now=time.monotonic()
        if now>=self.next and (not self.thread or not self.thread.is_alive()):
            self.next=now+90
            self.thread=threading.Thread(target=self.refresh,daemon=True)
            self.thread.start()
        for slot,(seen,row) in list(self.cache.items()):
            if now-seen>=145:
                yield struct.pack('<5B4I',0x18,slot,0,255,255,0,0,UNKNOWN,UNKNOWN)
                continue
            kind,a,b,x,y,balance,cards=row
            yield struct.pack('<5B4I',0x18,slot,kind,a,b,local_epoch(x),local_epoch(y),balance,cards)
