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
