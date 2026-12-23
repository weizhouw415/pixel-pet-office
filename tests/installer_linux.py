"""Linux-only integration test. Use a temporary home, PTY, loopback hub and fake user manager."""
import asyncio
import json
import os
import pty
import select
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from aiohttp import web, ClientSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1]) if '__file__' in globals() and __file__!='<stdin>' else os.getcwd())
from hub.office import build, digest


def install(pipeline, env, first):
    pid, fd = pty.fork()
    if pid == 0:
        os.execve('/bin/bash', ['bash','-c',pipeline], env)
    buf, sent = b'',False
    try:
        deadline = time.monotonic()+15
        while time.monotonic() < deadline:
            if select.select([fd],[],[],1)[0]:
                try:
                    received=os.read(fd,2048)
                except OSError:
                    break
                if not received:
                    break
                buf+=received
                if '配对码'.encode() in buf and not sent:
                    os.write(fd,b'ephemeral-test-code\n')
                    sent=True
        else:
            os.kill(pid,15)
            raise TimeoutError('Installer stalled')
    finally:
        os.close(fd)
        code=os.waitpid(pid,0)[1]
    assert code==0,buf[-450:].decode(errors='replace')
    assert sent==first
    assert '已上报'.encode() in buf


async def test():
    cfg={'pair':digest('Bearer ephemeral-test-code'), 'mac':digest('Bearer test-only'),'read':digest('demo'),'fc':digest('Bearer fc')}
    runner=web.AppRunner(build(cfg,':memory:'))
    await runner.setup()
    site=web.TCPSite(runner,'127.0.0.1',0)
    await site.start()
    url='http://127.0.0.1:'+str(runner.addresses[0][1])
    try:
        with tempfile.TemporaryDirectory(prefix='office-wsl-test-') as tmp:
            home=Path(tmp)
            gateway=home/'.hermes'
            gateway.mkdir()
            mock=home/'bin';mock.mkdir()
            ctl=mock/'systemctl'
            ctl.write_text('#!/bin/sh\necho "$@" >> "$HOME/actions"\n')
            ctl.chmod(0o700)
            env=dict(HOME=tmp,SHELL='/bin/bash',LANG='C.UTF-8',PATH=str(mock)+':/usr/bin:/bin')
            script=Path('clients/install-wsl.sh').read_text()
            # Only the routing constants change. The real service, code and enrollment are untouched.
            script=script.replace('https://pets.weizhou.wang',url).replace('http://127.0.0.1:8769',url)
            (home/'installer').write_text(script)
            sleeper=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)','hermes_cli.main','gateway'])
            try:
                ticks=int(Path('/proc',str(sleeper.pid),'stat').read_text().split()[21])
                for n in [2,0]:
                    state=dict(pid=sleeper.pid, start_time=ticks, gateway_state='running',active_agents=5)
                    (gateway/'gateway_state.json').write_text(json.dumps(state))
                    status=gateway/'hooks/pixel-office/tasks.json'
                    status.parent.mkdir(parents=True,exist_ok=True)
                    status.write_text(json.dumps(dict(pid=sleeper.pid,ticks=ticks,at=time.monotonic(),tasks=n)))
                    flags='' if n==2 else ' -s -- --voice'
                    await asyncio.to_thread(install,'cat "$HOME/installer" | bash'+flags,env,n==2)
                    voice=home/'.config/systemd/user/pixel-office-voice.service'
                    assert voice.exists()==(n==0)
                    if n==0:
                        assert '--voice-worker' in voice.read_text()
                        assert 'restart pixel-office-voice' in (home/'actions').read_text()
                    assert (status.parent/'handler.py').read_bytes()==Path('clients/task_hook.py').read_bytes()
                    f=home/'.config/pixel-office/hermes.json'
                    assert f.stat().st_mode&0o077==0
                    assert 'ephemeral-test-code' not in f.read_text()
                    assert 'restart pixel-office.service' in (home/'actions').read_text()
                    assert (home/'.config/systemd/user/pixel-office.service').is_file()
                    async with ClientSession() as client:
                        response=await client.post(url+'/api/login',json={'password':'demo'})
                        seat=(await response.json())['seats']['hermes-wsl']
                        assert seat['busy']==n and seat['state']==int(n>0) and seat['link']=='live'
            finally:
                sleeper.terminate();sleeper.wait()
    finally:
        await runner.cleanup()
    print('Linux PTY OK: first enrollment, secret mode, service generation, reinstall without code, busy -> idle.')


if __name__=='__main__':
    asyncio.run(test())
