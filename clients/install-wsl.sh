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
"""Observe a local Hermes gateway. No commands, chat content or log uploads."""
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
        count = d.get('active_agents')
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
        conn.request('POST', '/api/' + route, json.dumps(data),
                     {'Authorization': 'Bearer ' + token, 'Content-Type':'application/json'})
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError('HTTP ' + str(res.status))
        return json.loads(res.read(2048))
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
        time.sleep(2)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, default=CONFIG)
    parser.add_argument('--enroll', action='store_true')
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    if args.enroll:
        enroll(args.config)
    sys.exit(run(args.config, args.once))

OFFICE_REPORTER
python3 -m py_compile "$dir/hermes.py.next"
mv "$dir/hermes.py.next" "$dir/hermes.py"
python3 "$dir/hermes.py" --enroll --once </dev/tty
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
echo "办公室已接入 https://pets.weizhou.wang/ 。只上报网关状态和活跃数量。"
