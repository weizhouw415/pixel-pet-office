#!/usr/bin/env bash
set -euo pipefail
umask 077
test "$(uname -s)" = Linux || { echo "请在 WSL 的 Linux 终端中运行。"; exit 1; }
command -v python3 >/dev/null || { echo "需要 python3"; exit 1; }
dir="$HOME/.local/share/pixel-office"
mkdir -p "$dir" "$HOME/.config/pixel-office"
chmod 700 "$dir" "$HOME/.config/pixel-office"
cat > "$dir/hermes.py.next" <<'OFFICE_REPORTER'
#!/usr/bin/env python3
"""Observe a local gateway. Confirmed speech runs in an optional worker."""
import argparse
import fcntl
import getpass
import http.client
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

ORIGIN = 'https://pets.weizhou.wang'
DIRECT = 'http://127.0.0.1:8769'
CONFIG = Path.home()/'.config/pixel-office/hermes.json'


def observe(home, proc=Path('/proc')):
    try:
        d = json.loads((home/'gateway_state.json').read_text())
        pid = int(d['pid'])
        if pid < 1:
            return [5, 0, 0]
        p = proc/str(pid)
        try:
            fields = (p/'stat').read_text().rsplit(')', 1)[1].split()
            if fields[0] in ('Z','X') or (d.get('start_time') and int(d['start_time']) != int(fields[19])):
                return [5, 0, 0]
            args = (p/'cmdline').read_bytes().split(b'\0')
            if not any(b'hermes' in a.lower() for a in args) or b'gateway' not in args:
                return [6, 0, 0]
        except (FileNotFoundError, ProcessLookupError):
            return [5, 0, 0]
        state = d.get('gateway_state')
        if state in ('error','failed','crashed'):
            return [4, 0, 0]
        if state in ('stopped','exited'):
            return [5, 0, 0]
        snapshot = json.loads((home/'hooks/pixel-office/tasks.json').read_text())
        if (snapshot['pid'] != pid or snapshot['ticks'] != int(fields[19])
                or not 0 <= time.monotonic() - snapshot['at'] <= 30):
            return [6, 0, 0]
        count = snapshot['tasks']
        if state != 'running' or type(count) is not int or count < 0:
            return [6, 0, 0]
        return [int(count > 0), min(count, 254), 0]
    except (OSError, KeyError, ValueError, IndexError, TypeError, AttributeError):
        return [6, 0, 0]


def post(origin, route, token, data):
    url = urlsplit(origin)
    if origin not in (DIRECT, ORIGIN):
        raise ValueError('Unknown status center')
    conn = (http.client.HTTPSConnection if url.scheme == 'https' else http.client.HTTPConnection)(
        url.hostname, url.port, timeout=6)
    try:
        conn.request('POST', '/api/' + route, json.dumps(data,ensure_ascii=False).encode(),
                     {'Authorization': 'Bearer ' + token, 'Content-Type':'application/json', 'X-Office-Source':'turns-v1'})
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError('HTTP ' + str(res.status))
        return json.loads(res.read(16384))
    finally:
        conn.close()


def enroll(path):
    if path.exists():
        print('已配对，将沿用当前设备凭据。')
        return
    home = Path(os.environ.get('HERMES_HOME', '~/.hermes')).expanduser().resolve()
    if not home.is_dir():
        sys.exit('未找到 Hermes 目录。请在运行 Hermes 的用户下安装，或设置 HERMES_HOME。')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    code = getpass.getpass('请输入一次性 WSL 配对码（输入不回显） ').strip()
    try:
        cfg = dict(origin=ORIGIN, home=str(home), device='wsl', token=post(ORIGIN, 'enroll', code, {})['token'])
    except (OSError, RuntimeError, ValueError, http.client.HTTPException) as exc:
        sys.exit('配对失败，请检查网络及配对码。' + str(exc))
    with path.open('x') as f:
        json.dump(cfg, f)
    print('已绑定一楼 pupu（WSL）。')


class VoiceChat:
    """Allow only the last board conversation on this specific worker."""
    def __init__(self, exe, directory, home):
        self.exe, self.directory, self.home = exe, directory, home
        self.handle = self.session = None

    def run(self, task):
        import re
        import secrets
        import subprocess
        command=[self.exe,'chat','--cli','-Q']
        if task.get('session') is not None:
            if not self.session or task['session'] != self.handle:
                return dict(reply='上一段会话已过期，请重新开始。')
            command+=['--resume',self.session]
        self.handle=self.session=None
        result=subprocess.run(command+['--query='+task['text']],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            env=dict(os.environ,HERMES_HOME=self.home),cwd=self.directory,timeout=570)
        if result.returncode or not result.stdout.strip():
            return dict(reply='Hermes 未返回结果，请在目标设备检查。')
        raw=result.stdout.strip()
        reply=dict(reply=raw[:2700].decode('utf8','ignore')+('（回复过长，已截断）' if len(raw)>2700 else ''))
        ids=re.findall(rb'(?m)^session_id:[ \t]*([a-zA-Z0-9][a-zA-Z0-9_-]{5,95})[ \t\r]*$',result.stderr)
        if ids:
            self.session=ids[-1].decode('ascii')
            self.handle=secrets.token_hex(16)
            reply['session']=self.handle
        return reply


def voice_worker(cfg):
    """Only run the fixed Hermes chat entrypoint. No arbitrary command transport."""
    import shutil
    import subprocess
    directory = Path.home()/'.local/share/pixel-office/voice'
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    paths = [Path.home()/'.local/bin/hermes',Path(cfg['home'])/'hermes-agent/venv/bin/hermes',
             Path(cfg['home'])/'hermes-agent/.venv/bin/hermes']
    exe = shutil.which('hermes') or next((str(p) for p in paths if os.access(p,os.X_OK)),None)
    if not exe:
        sys.exit('未找到 Hermes CLI，无法接收语音。')
    def call(data):
        return post(cfg['origin'], 'voice/'+cfg['device'], cfg['token'], data)
    chat=VoiceChat(exe,directory,cfg['home'])
    while True:
        try:
            task=call({'op':'take','resume':True})
            if task.get('id'):
                try:
                    response=chat.run(task)
                except (OSError,ValueError,subprocess.TimeoutExpired):
                    response=dict(reply='Hermes 未返回结果，请在目标设备检查。')
                call(dict(op='finish',id=task['id'],**response))
        except (OSError,ValueError,RuntimeError,http.client.HTTPException):
            time.sleep(5)
        time.sleep(3)


def run(path, once=False):
    cfg = json.loads(path.read_text())
    device = cfg['device']
    if device not in ('wsl','fc'):
        sys.exit('Invalid device')
    if not once:
        lock = (Path(os.environ.get('RUNTIME_DIRECTORY', str(path.parent)))/'reporter.lock').open('a')
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
    last, next_send, failing = None, 0, False
    while True:
        current = observe(Path(cfg['home']))
        if current != last or time.monotonic() >= next_send:
            try:
                post(cfg['origin'], 'report/'+device, cfg['token'], {'hermes-'+device: current})
                if once or failing:
                    print('已上报。Hermes 状态', ['空闲','工作中','待确认','已完成','异常','离线','未知'][current[0]], flush=True)
                failing = False
                last, next_send = current, time.monotonic()+10
            except (OSError, RuntimeError, ValueError, http.client.HTTPException):
                if not failing:
                    print('暂时无法上报，将自动重试。', file=sys.stderr, flush=True)
                failing = True
                if once:
                    return 1
                time.sleep(5)
        if once:
            return 0
        time.sleep(1)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--enroll', action='store_true')
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--voice-worker', action='store_true')
    args = parser.parse_args()
    if args.voice_worker:
        sys.exit(voice_worker(json.loads(args.config.read_text())))
    if args.enroll:
        enroll(args.config)
    sys.exit(run(args.config, args.once))

OFFICE_REPORTER
python3 -m py_compile "$dir/hermes.py.next"
mv "$dir/hermes.py.next" "$dir/hermes.py"
cat > "$dir/task_hook.py" <<'OFFICE_FILE'
"""Hermes runs both events inline in the message handler's asyncio task."""
import asyncio
import json
import os
import time
from pathlib import Path

_path = Path(__file__).resolve().parent / 'tasks.json'
_running = set()
_timer = None


def _publish():
    global _timer
    if _timer is not None:
        _timer.cancel()
    _timer = asyncio.get_running_loop().call_later(10, _publish)
    try:
        ticks = int(Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
        data = dict(pid=os.getpid(), ticks=ticks, at=time.monotonic(), tasks=len(_running))
        tmp = _path.with_suffix('.next')
        tmp.write_text(json.dumps(data))
        tmp.replace(_path)
    except (OSError, IndexError, ValueError):
        # Fail closed on the observer side when the heartbeat expires.
        pass


def _finish(task):
    if task in _running:
        _running.remove(task)
        _publish()


async def handle(event_type, context):
    # Never read the message, response or session identifiers.
    task = asyncio.current_task()
    if event_type == 'gateway:startup':
        _publish()
    elif event_type == 'agent:start' and task not in _running:
        _running.add(task)
        task.add_done_callback(_finish)  # includes cancellation and early returns
        _publish()
    elif event_type == 'agent:end':
        task.remove_done_callback(_finish)
        _finish(task)
OFFICE_FILE
cat > "$dir/HOOK.yaml" <<'OFFICE_FILE'
name: pixel_office
description: Publish anonymous in-flight gateway turn counts locally
events: ["gateway:startup", "agent:start", "agent:end"]
OFFICE_FILE
cat > "$dir/install-hook.sh" <<'OFFICE_FILE'
#!/bin/bash
set -eu
umask 077
src=$(dirname "$0")
dest="$1/hooks/pixel-office"
mkdir -p "$dest"
chmod 700 "$dest"
for file in handler.py HOOK.yaml; do
  input=$file
  if [ "$file" = handler.py ]; then input=task_hook.py; fi
  install -m 600 "$src/$input" "$dest/$file.next"
  mv "$dest/$file.next" "$dest/$file"
done
OFFICE_FILE

config="$HOME/.config/pixel-office/hermes.json"
home="${HERMES_HOME:-$HOME/.hermes}"
if [ -f "$config" ]; then
  home=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["home"])' "$config")
fi
test -d "$home" || { echo "找不到 Hermes 目录"; exit 1; }
bash "$dir/install-hook.sh" "$home"
python3 "$dir/hermes.py" --enroll --once </dev/tty
# Stop only our old nohup reporter, which otherwise keeps the lock on upgrades.
python3 - "$dir" <<'STOP'
import os, signal, sys
from pathlib import Path
for pid in Path('/proc').glob('[0-9]*'):
    try:
        if (pid/'cwd').resolve() == Path(sys.argv[1]).resolve() and (pid/'cmdline').read_bytes() == b'python3\0./hermes.py\0':
            os.kill(int(pid.name), signal.SIGTERM)
    except OSError:
        pass
STOP
if command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
  mkdir -p "$HOME/.config/systemd/user"
  cat > "$HOME/.config/systemd/user/pixel-office.service" <<'UNIT'
[Unit]
Description=Pixel Office - Hermes status
After=network.target
[Service]
Type=simple
ExecStart=/usr/bin/env python3 "%h/.local/share/pixel-office/hermes.py"
Restart=on-failure
RestartSec=10
UMask=0077
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
  systemctl --user daemon-reload
  systemctl --user enable pixel-office.service
  systemctl --user restart pixel-office.service
  systemctl --user is-active pixel-office.service
else
  cat > "$dir/start" <<'START'
#!/bin/sh
cd "$HOME/.local/share/pixel-office" || exit
nohup python3 ./hermes.py </dev/null >>report.log 2>&1 &
START
  chmod 700 "$dir/start"
  line='[ ! -x "$HOME/.local/share/pixel-office/start" ] || "$HOME/.local/share/pixel-office/start" # pixel-office'
  profile="$HOME/.profile"
  if [ -f "$HOME/.bash_profile" ]; then profile="$HOME/.bash_profile"; fi
  if [ "$(basename "$SHELL")" = zsh ]; then profile="$HOME/.zprofile"; fi
  grep -Fqx "$line" "$profile" 2>/dev/null || printf '\n%s\n' "$line" >> "$profile"
  "$dir/start"
  echo "未启用用户 systemd，已安装登录时启动。"
fi
echo "状态采集已接入。首次安装状态插件后，请在任务结束时重启网关。"
if [ "${1:-}" = --voice ]; then
  if ! systemctl --user show-environment >/dev/null 2>&1; then
    echo "没有用户 systemd，运行 python3 $dir/hermes.py --voice-worker 接收语音任务。"
    exit 1
  fi
  cat > "$HOME/.config/systemd/user/pixel-office-voice.service" <<'UNIT'
[Unit]
Description=Pixel Office confirmed Hermes voice requests
[Service]
ExecStart=/usr/bin/python3 "%h/.local/share/pixel-office/hermes.py" --voice-worker
Restart=on-failure
RestartSec=15
UMask=0077
NoNewPrivileges=true
[Install]
WantedBy=default.target
UNIT
  systemctl --user daemon-reload
  systemctl --user enable pixel-office-voice
  systemctl --user restart pixel-office-voice
  sleep 1
  systemctl --user is-active --quiet pixel-office-voice || {
    echo "语音接收端未启动，请检查 Hermes CLI 和 journalctl --user -u pixel-office-voice -n 10"
    exit 1
  }
  echo "已开启 WSL Hermes 语音任务。"
fi
