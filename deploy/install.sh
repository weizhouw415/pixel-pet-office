#!/bin/bash
# Run as root from a fresh, private staging directory on the designated server.
set -euo pipefail
umask 077
/usr/bin/python3 -Is -c 'import aiohttp'
base=/opt/pixel-office
conf=/etc/pixel-office
if ! id pixel-office >/dev/null 2>&1; then
  useradd -r -M -s /usr/sbin/nologin -d /var/lib/pixel-office pixel-office
fi
install -d -m 755 "$base" "$base/releases" "$conf"
rel="$base/releases/$(date +%Y%m%d%H%M%S)"
mkdir -m 755 "$rel"
for sub in hub clients web deploy; do
  install -d -m 755 "$rel/$sub"
  find "$sub" -maxdepth 1 -type f -exec install -m 644 '{}' "$rel/$sub/" \;
done
if [ ! -e "$conf/fc.json" ]; then
  /usr/bin/python3 -I - <<'FC'
from pathlib import Path
from secrets import token_urlsafe
import json
Path('/etc/pixel-office/fc.json').write_text(json.dumps(dict(device='fc',token=token_urlsafe(32),
    origin='http://127.0.0.1:8769',home='/home/ubuntu/.hermes')))
FC
  chown root:ubuntu "$conf/fc.json"
  chmod 640 "$conf/fc.json"
fi
/usr/bin/python3 -I - <<'HASHES'
from pathlib import Path
from hashlib import sha256
import json, re
cfg = json.loads(Path('verification.local').read_text())
assert set(cfg) == {'read','pair','mac'} and all(re.fullmatch('[a-f0-9]{64}', v) for v in cfg.values())
cfg['fc'] = sha256(('Bearer ' + json.loads(Path('/etc/pixel-office/fc.json').read_text())['token']).encode()).hexdigest()
tmp = Path('/etc/pixel-office/hub.next')
tmp.write_text(json.dumps(cfg))
tmp.replace('/etc/pixel-office/hub.json')
HASHES
chown root:pixel-office "$conf/hub.json"
chmod 640 "$conf/hub.json"
prev=$(readlink "$base/current" || true)
ln -sfn "$rel" "$base/current"
install -m 644 deploy/pixel-office*.service /etc/systemd/system/
install -m 644 clients/voice.service /etc/systemd/system/pixel-office-voice.service
systemctl daemon-reload
systemctl enable pixel-office pixel-office-hermes
sudo -u ubuntu bash "$rel/clients/install-hook.sh" /home/ubuntu/.hermes
systemctl restart pixel-office pixel-office-hermes
if ! curl -fsS --retry 6 --retry-connrefused --retry-delay 1 'http://127.0.0.1:8769/healthz'; then
  if test -n "$prev"; then
    ln -sfn "$prev" "$base/current"
    systemctl restart pixel-office pixel-office-hermes
  fi
  exit 1
fi
systemctl try-restart pixel-office-voice
echo
systemctl is-active pixel-office pixel-office-hermes flag-command-api flag-command-web
echo "$rel"
