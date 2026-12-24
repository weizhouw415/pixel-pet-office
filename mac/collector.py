#!/usr/bin/env python3
"""Read aggregate status only. A network outage never stalls the local LCD bridge."""
import http.client
import json
import os
import sqlite3
import subprocess
import threading
import time
from contextlib import closing
from pathlib import Path

HOME = Path.home()
BASE = HOME/'Library/Application Support/PixelOffice'
RUNTIME = HOME/'Library/Application Support/PixelPetStation/runtime'
HOST = 'pets.weizhou.wang'
ROSTER = 'codex workbuddy mini gemini agy hermes-fc kimi hermes-wsl claude qwen doubao'.split()
UNKNOWN = [6, 0, 0]
OFF = [5, 0, 0]
ONLINE = [7, 0, 0]


def dbfile(name):
    path = HOME/name
    # Immutable for closed databases, allowing live WAL readers when one exists.
    options = '?mode=ro' if Path(str(path)+'-wal').exists() else '?mode=ro&immutable=1'
    db = sqlite3.connect(path.as_uri()+options, uri=True, timeout=.2)
    db.execute('pragma query_only=1')
    return closing(db)


def hook(name):
    active = []
    now = time.time()
    for path in (RUNTIME/name).glob('*.json'):
        try:
            if now-path.stat().st_mtime>1860:
                continue
            data = json.loads(path.read_text())
            age = now-float(data['time'])
            state = int(data['state'])
            if name == 'codex' and data.get('event') == 'Interrupt':
                state = 0
            if 0 <= age <= (30 if state in (3,4) else 1800):
                active.append(state)
        except (ValueError, OSError, KeyError, TypeError):
            continue
    state = next((s for s in (2,1,4,3) if s in active), 0)
    return [state, min(254, active.count(1)+active.count(2)), 0]


def mini():
    config = dict(row.split('=',1) for row in (HOME/'.mini-harness/data/local.env').read_text().splitlines() if '=' in row)
    c = http.client.HTTPConnection('127.0.0.1', 8000, timeout=1.5)
    try:
        c.request('GET','/v1/workers',headers={'Authorization':'Bearer '+config['HARNESS_API_TOKEN']})
        res = c.getresponse()
        if res.status != 200:
            return UNKNOWN
        workers = [w for w in json.load(res) if w.get('connected')]
    except ConnectionRefusedError:
        return OFF
    finally:
        c.close()
    busy = sum(bool(w.get('run_id')) and not w.get('releasing') for w in workers)
    with dbfile('.mini-harness/data/runs.sqlite3') as db:
        waiting = db.execute("SELECT COUNT(*) FROM runs WHERE status='awaiting_approval'").fetchone()[0]
        finished = db.execute("SELECT status FROM runs WHERE status IN ('completed','failed') "
                              "AND julianday(updated_at) >= julianday('now','-30 seconds') ORDER BY updated_at DESC LIMIT 1").fetchone()
    state = 2 if waiting else 1 if busy else 5 if not workers else 0
    if not state and finished:
        state = 3 if finished[0]=='completed' else 4
    return [state, min(254,busy+waiting), min(254,len(workers))]


def workbuddy():
    # Hooks report interactive state. Preserve database tracking for automation.
    events = hook('workbuddy')
    if events[0] in (2, 1, 4, 3):
        return events
    with dbfile('.workbuddy/workbuddy.db') as db:
        n = db.execute('SELECT count(*) FROM automation_runtime_state WHERE running=1').fetchone()[0]
        n += db.execute("SELECT count(*) FROM sessions WHERE deleted_at IS NULL "
                        "AND lower(status) IN ('running','processing') AND updated_at>?",
                        (int((time.time()-1800)*1000),)).fetchone()[0]
        return [1,min(254,n),0] if n else [0,0,0]


def antigravity():
    with dbfile('.gemini/antigravity/conversation_summaries.db') as db:
        recent = db.execute("SELECT count(*) FROM conversation_summaries WHERE killed=0 "
                            "AND status='CASCADE_RUN_STATUS_RUNNING' AND julianday(last_modified_time)>julianday('now','-30 minutes')").fetchone()[0]
        latest = db.execute("SELECT status FROM conversation_summaries WHERE killed=0 ORDER BY last_modified_time DESC LIMIT 1").fetchone()
    if recent:
        return [1,min(recent,254),0]
    return [0,0,0] if latest and latest[0]=='CASCADE_RUN_STATUS_IDLE' else ONLINE


def kimi():
    f = HOME/'Library/Application Support/kimi-desktop/kimi-agent/conversation-statuses.json'
    statuses = list(json.loads(f.read_text()).values())
    n = statuses.count('running')
    if time.time()-f.stat().st_mtime > 1800 and n:
        return ONLINE
    return [1,min(254,n),0] if n else [0,0,0] if statuses and all(s=='completed' for s in statuses) else ONLINE


def qwen():
    with dbfile('.qwenworkcn/host-agent-responses.db') as db:
        n = db.execute("SELECT count(*) FROM desk_turns WHERE status IN ('running','processing') "
                       "AND (julianday(updated_at)>julianday('now','-30 minutes') OR "
                       "(typeof(updated_at) IN ('integer','real') AND updated_at>?))",
                       (int((time.time()-1800)*1000),)).fetchone()[0]
        return [1,min(254,n),0] if n else ONLINE


def collect():
    running = subprocess.check_output(['/bin/ps','-ax','-o','comm='],text=True,timeout=3)
    tasks = {'mini':(None,mini),'codex':(None,lambda:hook('codex')),'claude':(None,lambda:hook('claude')),
             'workbuddy':('WorkBuddy',workbuddy),'gemini':('Gemini',None),'agy':('Antigravity',antigravity),
             'kimi':('Kimi',kimi),'qwen':('QwenWorkCN',qwen),'doubao':('DoubaoWork',None)}
    out = {}
    for name,(app,task) in tasks.items():
        if app and '/'+app+'.app/Contents/MacOS/' not in running:
            out[name]=OFF
            continue
        try:
            out[name]=task() if task else ONLINE
        except (OSError, ValueError, TypeError, KeyError, AttributeError, sqlite3.Error, http.client.HTTPException):
            out[name]=ONLINE if app else UNKNOWN
    return out


def exchange(local, token):
    c = http.client.HTTPSConnection(HOST,timeout=5)
    try:
        c.request('POST','/api/report/mac',json.dumps(local),
                  {'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        res = c.getresponse()
        if res.status != 200:
            raise ValueError(res.status)
        return json.loads(res.read(65536))
    finally:
        c.close()


def frame(local, remote):
    values, counts = [], []
    for key in ROSTER:
        if key in local:
            s,n,_ = local[key]
        else:
            v=remote.get(key,{})
            s,n=v.get('state',6),v.get('busy',0)
            if v.get('link')=='new':
                s=8  # Unpaired. Distinct from a stale metric.
        values.append(s)
        counts.append(n)
    return values + counts + [local['mini'][2], int(bool(remote))]


def run():
    token=json.loads((BASE/'mac.json').read_text())['token']
    os.umask(0o077)
    RUNTIME.mkdir(parents=True,exist_ok=True)
    local,cache={},(0,{})
    signal=threading.Event()

    def sync():
        nonlocal cache
        while True:
            signal.wait(5)
            signal.clear()
            if not local:
                continue
            try:
                remote=exchange(local,token)
                cache=(time.monotonic(),remote)
            except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
                cache=(0,{})

    threading.Thread(target=sync,daemon=True).start()
    while True:
        snapshot=collect()
        if snapshot!=local:
            local=snapshot
            signal.set()
        path=RUNTIME/'office.json'
        tmp=path.with_suffix('.tmp')
        received,remote=cache
        # DNS resolution may outlast the socket deadline. Expire old remote states locally.
        fresh = remote if time.monotonic()-received<=15 else {}
        tmp.write_text(json.dumps(frame(local,fresh.get('seats',{}))))
        events = fresh.get('events', [])
        event_tmp=(RUNTIME/'office-events.tmp')
        event_tmp.write_text(json.dumps(events[:40]))
        event_tmp.replace(RUNTIME/'office-events.json')
        tmp.replace(path)
        time.sleep(2)


if __name__=='__main__':
    run()
