"""Single-process status relay. All agent identity and freshness decisions live here."""
from hashlib import sha256
import asyncio
import json
import os
import secrets
import re
import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path
from aiohttp import web

ROOT = Path(__file__).resolve().parents[1]
ORDER = "codex workbuddy mini gemini agy hermes-fc kimi hermes-wsl claude qwen doubao".split()
SCOPE = {"fc": {"hermes-fc"}, "wsl": {"hermes-wsl"},
         "mac": set(ORDER) - {"hermes-fc", "hermes-wsl"}}
# Distinguish liveness-only (7) from positively idle (0) and uncertain (6).
TTL, SESSION = 35, 7 * 86400
COOKIE = "__Host-office"


def digest(value):
    # Only high-entropy, randomly generated credentials are accepted.
    return sha256(value.encode('ascii')).hexdigest()


class Center:
    def __init__(self, cfg, path):
        self.cfg = cfg
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS latest(id TEXT PRIMARY KEY, state INTEGER, busy INTEGER,
            total INTEGER, seen INTEGER, changed INTEGER);
        CREATE TABLE IF NOT EXISTS events(id TEXT,state INTEGER,at INTEGER);
        CREATE TABLE IF NOT EXISTS enrolled(device TEXT PRIMARY KEY, token TEXT);
        """)
        self.jobs, self.listeners = {}, {}
        self.supports_resume = {}
        self.sessions = {}
        self.failures = defaultdict(deque)

    def update(self, device, batch, *, legacy=False):
        if type(batch) is not dict or set(batch) != SCOPE[device]:
            raise web.HTTPBadRequest()
        for key, v in batch.items():
            if type(v) is not list or len(v) != 3 or any(type(n) is not int or not 0 <= n <= 254 for n in v):
                raise web.HTTPBadRequest()
            if v[0] > 7 or (key != "mini" and v[2]) or (v[0] not in (1, 2) and v[1]):
                raise web.HTTPBadRequest()
        now = int(time.time())
        with self.db:
            for key, (state, busy, total) in batch.items():
                if legacy and state in (0, 1):
                    state, busy = 6, 0
                prev = self.db.execute("select state,seen,changed from latest where id=?", (key,)).fetchone()
                transition = not prev or prev[0] != state or prev[1] < now - TTL
                if transition:
                    self.db.execute("insert into events values(?,?,?)", (key, state, now))
                self.db.execute("replace into latest values(?,?,?,?,?,?)",
                                (key, state, busy, total, now, now if transition else prev[2]))
            self.db.execute("delete from events where at<? or rowid<=(select max(rowid)-512 from events)", (now-86400,))

    def snapshot(self):
        now = int(time.time())
        seats = {key: dict(state=6, busy=0, total=0, link="new", seen=None, changed=None) for key in ORDER}
        for key, state, busy, total, seen, changed in self.db.execute("select * from latest"):
            if key not in seats:
                continue
            live = 0 <= now - seen <= TTL
            seats[key].update(state=state if live else 6, busy=busy if live else 0, total=total if live else 0,
                              link="live" if live else "stale", seen=seen, changed=changed)
        events = list(self.db.execute("select * from events where at>=? order by rowid desc limit 40", (now-86400,)))
        return dict(now=now, seats=seats, events=events)

    def check(self, request, secret, value):
        # Caddy overwrites the client IP. Bound the number of failure queues.
        ip = request.headers.get("X-Real-IP", request.remote)
        if len(self.failures) >= 2048 and ip not in self.failures:
            ip = "other"
        times = self.failures[ip]
        while times and times[0] < time.monotonic() - 60:
            times.popleft()
        match = secret and isinstance(value, str) and value.isascii() and secrets.compare_digest(secret, digest(value))
        if not match:
            if len(times) >= 12:
                raise web.HTTPTooManyRequests()
            times.append(time.monotonic())
            raise web.HTTPUnauthorized()

    async def voice(self, r):
        """One in-memory job per destination. Delivery claims a job exactly once."""
        actor = r.match_info['actor']
        secret = self.cfg.get(actor)
        if actor == 'wsl':
            row = self.db.execute("select token from enrolled where device='wsl'").fetchone()
            secret = row[0] if row else None
        self.check(r, secret, r.headers.get('Authorization'))
        data = await body(r)
        if type(data) is not dict:
            raise web.HTTPBadRequest()
        target = data.get('target') if actor == 'mac' else actor
        if target not in ('fc', 'wsl'):
            raise web.HTTPBadRequest()
        now = time.monotonic()
        job = self.jobs.get(target)
        if job and now >= job['expires']:
            del self.jobs[target]
            job = None
        op = data.get('op')
        if actor == 'mac' and op == 'ready':
            return web.json_response(dict(online=now-self.listeners.get(target,-100) <= 12,
                                          busy=bool(job),resume=self.supports_resume.get(target,False)))
        session=data.get('session')
        if session is not None and (type(session) is not str or not re.fullmatch('[a-f0-9]{32}',session)):
            raise web.HTTPBadRequest()
        if actor == 'mac' and op == 'submit':
            text = data.get('text')
            if not isinstance(text,str) or not text.strip() or "\0" in text or not valid_size(text,2500):
                raise web.HTTPBadRequest()
            if job:
                raise web.HTTPConflict()
            if now-self.listeners.get(target,-100) > 12:
                raise web.HTTPServiceUnavailable()
            job = dict(id=secrets.token_hex(16),state='new',text=text,expires=now+20)
            if session is not None:
                if not self.supports_resume.get(target):
                    raise web.HTTPServiceUnavailable()
                job['session']=session
            self.jobs[target] = job
            return web.json_response({'id':job['id']})
        if actor != 'mac' and op == 'take':
            self.listeners[target] = now
            self.supports_resume[target]=data.get('resume') is True
            if not job or job['state'] != 'new':
                return web.json_response({})
            if 'session' in job and not self.supports_resume[target]:
                raise web.HTTPConflict()
            job.update(state='running',expires=now+620)
            payload=dict(id=job['id'],text=job.pop('text'))
            if 'session' in job:payload['session']=job.pop('session')
            return web.json_response(payload)
        if not job or data.get('id') != job['id']:
            raise web.HTTPNotFound()
        if actor != 'mac' and op == 'finish' and job['state']=='running':
            reply = data.get('reply')
            if not isinstance(reply,str) or not valid_size(reply,3000):
                raise web.HTTPBadRequest()
            if session is not None:job['session']=session
            job.update(state='done',reply=reply,expires=now+45)
            return web.json_response({'ok':True})
        if actor == 'mac' and op == 'result':
            if job['state']=='done':
                del self.jobs[target]
                return web.json_response({k:job[k] for k in ('reply','session') if k in job})
            return web.json_response({'state':job['state']})
        raise web.HTTPBadRequest()

    async def report(self, r):
        device = r.match_info['device']
        if device == "wsl":
            row = self.db.execute("select token from enrolled where device='wsl'").fetchone()
            secret = row[0] if row else None
        else:
            secret = self.cfg[device]
        self.check(r, secret, r.headers.get("Authorization"))
        legacy = device in ('fc', 'wsl') and r.headers.get('X-Office-Source') != 'turns-v1'
        self.update(device, await body(r), legacy=legacy)
        # Only the Mac, which feeds the display, needs the response snapshot.
        return web.json_response(self.snapshot() if device == 'mac' else {"ok": True})

    async def enroll(self, r):
        self.check(r, self.cfg['pair'], r.headers.get("Authorization"))
        if self.db.execute("select 1 from enrolled where device='wsl'").fetchone():
            raise web.HTTPConflict(text='Already paired')
        token = secrets.token_urlsafe(32)
        with self.db:
            self.db.execute("insert into enrolled values('wsl',?)", (digest("Bearer " + token),))
        return web.json_response({"token": token})

    async def login(self, r):
        payload = await body(r)
        self.check(r, self.cfg['read'], payload.get("password") if isinstance(payload, dict) else None)
        self.sessions = {k: v for k, v in self.sessions.items() if v > time.time()}
        if len(self.sessions) >= 32:
            del self.sessions[next(iter(self.sessions))]
        token = secrets.token_urlsafe(32)
        self.sessions[token] = time.time() + SESSION
        response = web.json_response(self.snapshot())
        response.set_cookie(COOKIE, token, max_age=SESSION, secure=True, httponly=True, samesite="Strict", path="/")
        return response

    async def logout(self, r):
        self.sessions.pop(r.cookies.get(COOKIE), None)
        response = web.json_response({"ok": True})
        response.set_cookie(COOKIE, '', max_age=0, secure=True, httponly=True, samesite="Strict", path="/")
        return response

    async def status(self, r):
        if self.sessions.get(r.cookies.get(COOKIE), 0) <= time.time():
            raise web.HTTPUnauthorized()
        return web.json_response(self.snapshot())


def valid_size(text, limit):
    try:
        return len(text.encode()) <= limit
    except UnicodeError:
        return False


async def body(r):
    if r.content_type != 'application/json' or r.headers.get('Content-Encoding'):
        raise web.HTTPUnsupportedMediaType()
    try:
        return await r.json()
    except (ValueError, UnicodeError, RecursionError):
        raise web.HTTPBadRequest() from None


def build(cfg, db):
    api = Center(cfg, db)
    app = web.Application(client_max_size=4096, handler_args={"auto_decompress": False})
    async def cleanup_jobs(_):
        async def prune():
            while True:
                await asyncio.sleep(5)
                for key, job in list(api.jobs.items()):
                    if job['expires'] <= time.monotonic():
                        del api.jobs[key]
        task = asyncio.create_task(prune())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    app.cleanup_ctx.append(cleanup_jobs)
    app.router.add_post('/api/voice/{actor:mac|fc|wsl}', api.voice)
    app.router.add_post('/api/login', api.login)
    app.router.add_post('/api/logout', api.logout)
    app.router.add_post('/api/enroll', api.enroll)
    app.router.add_get('/api/status', api.status)
    app.router.add_post('/api/report/{device:fc|mac|wsl}', api.report)

    async def static(r):
        name = r.path.lstrip('/') or 'index.html'
        path = ROOT / ('clients' if name == 'install-wsl.sh' else 'web') / name
        if not path.is_file():
            raise web.HTTPNotFound()
        return web.Response(body=path.read_bytes(), content_type={
            'js':'text/javascript', 'html':'text/html', 'css':'text/css',
            'svg':'image/svg+xml', 'sh':'text/plain'
        }[path.suffix[1:]], charset='utf-8')

    async def health(r):
        return web.json_response({"ok": True})

    async def cleanup(app):
        api.db.close()

    app.on_cleanup.append(cleanup)
    app.router.add_get('/healthz', health)
    for asset in ('', 'style.css', 'app.js', 'art.js', 'icon.svg', 'install-wsl.sh'):
        app.router.add_get('/' + asset, static)
    return app


if __name__ == '__main__':
    config = json.loads(Path(os.environ.get('OFFICE_CONFIG', '/etc/pixel-office/hub.json')).read_text())
    web.run_app(build(config, os.environ.get('OFFICE_DB','/var/lib/pixel-office/status.sqlite3')),
                host='127.0.0.1', port=int(os.environ.get("PORT", 8769)), access_log=None)
