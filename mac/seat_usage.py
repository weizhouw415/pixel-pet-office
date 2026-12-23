"""Account-only usage. No inference from message counts, tokens or context windows."""
from datetime import datetime,timedelta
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


def gemini_limits(label, now=None):
    # Gemini Desktop reports usage, independently of Gemini CLI and Antigravity.
    now=now or datetime.now()
    updated=re.search(r'更新时间[：:]\s*(刚刚|\d+\s*分钟前)',label)
    if not updated:return
    age=0 if updated[1]=='刚刚' else int(re.match(r'\d+',updated[1])[0])
    if age>10:return
    current,sep,weekly=label.partition('每周限额')
    if not sep or '当前用量' not in current:return
    def read(section, seconds):
        used=re.search(r'已使用\s*([\d.]+)\s*%',section)
        reset=re.search(r'重置时间[：:]\s*(?:(\d+)月\s*(\d+)日\s*)?(\d+):(\d+)',section)
        if not used or not reset:return None,0
        base=now-timedelta(minutes=age)
        stamp=base.replace(hour=int(reset[3]),minute=int(reset[4]),second=0,microsecond=0)
        if reset[1]:
            stamp=stamp.replace(month=int(reset[1]),day=int(reset[2]))
            if stamp<base and stamp.month==1 and base.month==12:stamp=stamp.replace(year=base.year+1)
        elif stamp<base:stamp+=timedelta(days=1)
        if not 0<(stamp-now).total_seconds()<=seconds:return None,0
        return 100-float(used[1]),int(stamp.timestamp())
    a,x=read(current,86400)
    b,y=read(weekly,8*86400)
    if a is not None or b is not None:return windows(4,a,b,x,y)


def limits_path(slot):
    return ROOT/'runtime'/('gemini-limits.json' if slot==7 else 'kimi-limits.json')


def save_limits(row,slot=7):
    path=limits_path(slot)
    tmp=path.with_suffix('.tmp')
    with os.fdopen(os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w') as out:
        json.dump([int(time.time()),*row[1:5]],out)
    tmp.replace(path)


def recent_limits(slot=7):
    try:
        stamp,a,b,x,y=json.loads(limits_path(slot).read_text())
        if all(type(n) is int for n in (stamp,a,b,x,y)) and 0<=time.time()-stamp<3600:
            return windows(4,a if a!=255 and x>time.time() else None,b if b!=255 and y>time.time() else None,x,y)
    except (ValueError,OSError,TypeError):pass


def read_labels():
    app=ROOT/'Pixel Office Usage.app'
    if not app.is_dir():return run([str(ROOT/'SeatLabels')],40)
    response=ROOT/'runtime'/'label-result'
    before=time.time()
    run(['/usr/bin/open','-g','-j','-W',str(app)],40)
    if response.stat().st_mtime<before-1:raise OSError('No current label report')
    status,_,labels=response.read_text().partition('\n')
    if status!='ok':raise subprocess.CalledProcessError(77,str(app))
    return labels


def visible():
    output={}
    pairs={}
    for row in read_labels().splitlines():
        seat,_,label=row.partition(' ')
        if not seat.isdigit() or int(seat) not in (1,6,7,8,9,10): continue
        i=int(seat)
        if i==8 and label.startswith('KimiLimits '):
            m=re.search(r'总使用量\s*([0-9.]+)%\s*查看明细\s*(?:Kimi\s*)?(\d{4}-\d{2}-\d{2} \d{1,2}:\d{2})\s*后重置',label)
            if m:
                reset=int(datetime.strptime(m[2],'%Y-%m-%d %H:%M').timestamp())
                if reset>time.time():output[8]=windows(4,100-float(m[1]),None,reset)
            continue
        if i==7 and label.startswith('GeminiLimits '):
            limits=gemini_limits(label)
            if limits:output[7]=limits
            continue
        if i==6:
            label=re.sub(r'\s*刷新\s*购买积分$','',label).strip()
        match=re.fullmatch(r'(可用积分|剩余积分|积分余额|积分|Credits)\s*[:：]?\s*([0-9,.]+)\s*(?:积分|分|点|credits)?',label,re.I)
        if match and i in (6,9):
            output[i]=points(match[2])
            output[i][3]=int(time.time())
        match=re.fullmatch(r'(当前周期|5\s*小时|5h|本周|周额度|Weekly|Pro|Flash|剩余额度|可用额度)\s*[:：]?\s*(?:剩余|可用|Remaining)?\s*([0-9.]+)\s*%',label,re.I)
        if match and (re.search('剩余|可用|remaining',label,re.I)):
            key=match[1].lower()
            kind=3 if key in ('pro','flash') else 1 if key.startswith('5') else 4
            pair=pairs.setdefault(i,[4,None,None])
            if kind!=4:pair[0]=kind
            pair[2 if key in ('flash','本周','周额度','weekly') else 1]=float(match[2])
    for i,args in pairs.items():output[i]=windows(*args)
    return output


# Only numeric account snapshots are retained. The board always shows the
# observation timestamp beside a cached point balance.
def save_points(slot,row):
    if slot not in (6,9) or row[0]!=2 or not row[3]:return
    path=ROOT/'runtime'/('points-%d.json'%slot)
    tmp=path.with_suffix('.tmp')
    with os.fdopen(os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600),'w') as out:
        json.dump([row[3],row[5]],out)
    tmp.replace(path)


def recent_points():
    for slot in (6,9):
        try:
            stamp,cents=json.loads((ROOT/'runtime'/('points-%d.json'%slot)).read_text())
            if (type(stamp) is int and 0<=time.time()-stamp<86400 and
                    type(cents) is int and 0<=cents<UNKNOWN):
                yield slot,[2,255,255,stamp,0,cents,UNKNOWN]
        except (ValueError,OSError,TypeError):pass


class SeatUsage:
    def __init__(self):
        self.cache={i:(time.monotonic(),row) for i,row in recent_points()}
        for slot in (7,8):
            limits=recent_limits(slot)
            if limits:
                self.cache[slot]=(limits_path(slot).stat().st_mtime-time.time()+time.monotonic(),limits)
        self.next=0
        self.thread=None
        self.menu_thread=None
        self.next_menu=0

    def refresh(self,sources=(agy,qwen,visible)):
        for source in sources:
            try:
                for i,row in source().items():
                    if i in (7,8) and row[0]==4:save_limits(row,i)
                    if row[0]==2:
                        if not row[3]:row[3]=int(time.time())
                        save_points(i,row)
                    self.cache[i]=(time.monotonic(),row)
                if source==visible:self.record_access("ok")
            except subprocess.CalledProcessError as exc:
                if source==visible:self.record_access("permission" if exc.returncode==77 else "error")
            except (OSError,subprocess.SubprocessError,ValueError,TypeError,KeyError,AttributeError,ArithmeticError):
                continue

    def record_access(self,state):
        try:
            path=ROOT/'runtime'/'seat-labels.status'
            if not path.exists() or path.read_text()!=state:path.write_text(state)
        except OSError:pass

    def packets(self,local_epoch):
        now=time.monotonic()
        if now>=self.next_menu and (not self.menu_thread or not self.menu_thread.is_alive()):
            self.next_menu=now+9
            self.menu_thread=threading.Thread(target=self.refresh,args=((visible,),),daemon=True)
            self.menu_thread.start()
        if now>=self.next and (not self.thread or not self.thread.is_alive()):
            self.next=now+90
            self.thread=threading.Thread(target=self.refresh,args=((agy,qwen),),daemon=True)
            self.thread.start()
        for slot,(seen,row) in list(self.cache.items()):
            cached=row[0]==2 and row[3] and 0<=time.time()-row[3]<86400
            if slot in (7,8) and row[0]==4 and now-seen<3600:
                row=row.copy()
                for n in (1,2):
                    if row[n+2]<=time.time():row[n],row[n+2]=255,0
                cached=row[1:3]!=[255,255]
                if not cached:row[0]=0
            if (row[0]==2 and row[3] and not cached) or (now-seen>=145 and not cached):
                yield struct.pack('<5B4I',0x18,slot,0,255,255,0,0,UNKNOWN,UNKNOWN)
                continue
            kind,a,b,x,y,balance,cards=row
            yield struct.pack('<5B4I',0x18,slot,kind,a,b,local_epoch(x),local_epoch(y),balance,cards)
