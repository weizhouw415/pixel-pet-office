#!/bin/bash
set -euo pipefail
cd /etc/caddy
site=/opt/pixel-office/current/deploy/office.caddy
grep -q '^pets\.weizhou\.wang ' "$site"
if grep -q 'pets\.weizhou\.wang' Caddyfile; then echo 'Site already exists'; exit 0; fi
old=Caddyfile.bak.pixel-office-$(date +%Y%m%d%H%M%S)
cp -p Caddyfile "$old"
tmp=$(mktemp ./Caddyfile.XXXXXX)
{ cat "$old"; echo; cat "$site"; } > "$tmp"
chmod --reference="$old" "$tmp"
chown --reference="$old" "$tmp"
caddy validate --config "$tmp" --adapter caddyfile >/dev/null
cmp -s Caddyfile "$old"
mv "$tmp" Caddyfile
if ! systemctl reload caddy; then
  cp -p "$old" Caddyfile
  systemctl reload caddy
  exit 1
fi
systemctl is-active caddy flag-command-api flag-command-web
