"""Generate credentials locally once. Emit only verification hashes to the deploy pipe."""
from pathlib import Path
import os, json, secrets
from hashlib import sha256
os.umask(0o077)
root = Path.home()/'Library/Application Support/PixelOffice'
root.mkdir(mode=0o700, exist_ok=True)
if any((root/name).exists() for name in ('mac.json','接入信息.txt','verification.local')):
    raise SystemExit('Already initialized')
with (root/'mac.json').open('x') as f:
    cfg = {name:secrets.token_urlsafe(size) for name,size in [('mac',32),('read',18),('pair',15)]}
    json.dump({'token':cfg['mac']}, f)

(root/'接入信息.txt').write_text(f"""像素办公室    https://pets.weizhou.wang/

网页访问密码
{cfg['read']}

另一台 Windows 的 WSL 终端中，用运行 Hermes 的 Linux 用户执行
curl -fsSL https://pets.weizhou.wang/install-wsl.sh | bash

WSL 一次性配对码
{cfg['pair']}

配对码只能绑定一楼 pupu（WSL）。用过后不能再次配对。
两项凭据均请保密，勿粘贴到聊天或公开仓库。
""")
digests = {k:sha256((('' if k == 'read' else 'Bearer ') + v).encode()).hexdigest() for k,v in cfg.items()}
(root/'verification.local').write_text(json.dumps(digests))

