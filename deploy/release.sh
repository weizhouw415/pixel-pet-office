#!/bin/bash
# Deploy only this project. Existing Caddy sites stay untouched on normal updates.
set -euo pipefail
cd "$(dirname "$0")/.."
keys="$HOME/Library/Application Support/PixelOffice"
test -s "$keys/verification.local"
python3 tools/build-installer.py
bash -n clients/install-wsl.sh
COPYFILE_DISABLE=1 tar --no-xattrs --exclude='__pycache__' --exclude='*.pyc' -czf - \
  hub clients web deploy -C "$keys" verification.local | \
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes TencentHermes 'set -eu
stage=$(mktemp -d /tmp/pixel-office.XXXXXX)
cd "$stage"
tar -xzf -
sudo -n bash deploy/install.sh'
curl -fsS --max-time 12 https://pets.weizhou.wang/healthz
