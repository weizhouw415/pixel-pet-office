"""Fixed destinations for board-confirmed transcripts. No shell interpretation."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

BASE = Path.home()/'Library/Application Support/PixelOffice'
DESKTOP = {8:'Kimi', 9:'QwenWorkCN', 10:'DoubaoWork',6:'WorkBuddy',7:'Gemini',2:'Antigravity'}
BUDDY = Path('/Applications/WorkBuddy.app/Contents/Resources/app.asar.unpacked/cli/dist/codebuddy-lite-wb.mjs')


def request(path, data=None, mini=False):
    if mini:
        cfg = Path.home()/'.mini-harness/data/local.env'
        token = dict(line.split('=',1) for line in cfg.read_text().splitlines() if '=' in line)['HARNESS_API_TOKEN']
        conn = http.client.HTTPConnection('127.0.0.1',8000,timeout=8)
    else:
        token = json.loads((BASE/'mac.json').read_text())['token']
        conn = http.client.HTTPSConnection('pets.weizhou.wang',timeout=8)
    try:
        conn.request('GET' if data is None else 'POST',path,
                     json.dumps(data,ensure_ascii=False).encode() if data is not None else None,
                     {'Authorization':'Bearer '+token,'Content-Type':'application/json'})
        res = conn.getresponse()
        if res.status==503:
            raise RuntimeError('目标 Hermes 语音服务未连接，请检查接收端。')
        if res.status==409:
            raise RuntimeError('该工位还有任务在处理，请稍后重试。')
        if not 200<=res.status<300:
            raise RuntimeError('请求未完成，请在目标设备确认状态。')
        return json.loads(res.read(65536))
    finally:
        conn.close()


def remote(page,text,session=None):
    target={4:'fc',5:'wsl'}[page]
    def call(op,**kw):
        return request('/api/voice/mac',dict(target=target,op=op,**kw))
    ident=call('submit',text=text,session=session)['id']
    deadline=time.monotonic()+620
    while time.monotonic()<deadline:
        time.sleep(2)
        result=call('result',id=ident)
        if 'reply' in result:
            return result['reply'],result.get('session')
    raise RuntimeError('等待超时，请在目标设备检查任务。')


def desktop(page,text):
    # Hand off a draft only. Never simulate Enter or type into an unverified window.
    name=DESKTOP[page]
    subprocess.run(['/usr/bin/open','-a',name],check=True,timeout=10)
    subprocess.run(['/usr/bin/pbcopy'],input=text.encode(),check=True,timeout=5,
                   env=dict(os.environ,LANG='en_US.UTF-8'))
    return name+' 已打开。文字已复制到 Mac 剪贴板，请在目标对话粘贴并发送。',None


def dispatch(page,text,workspace,session):
    if page in (4,5):
        return remote(page,text,session)
    if page==3:
        task=request('/v1/runs',dict(task=text,approval_mode='manual',route_by_tool=True),mini=True)
        if not task.get('id'):
            raise RuntimeError('Mini Harness 没有返回任务编号。')
        return 'Mini Harness 已接收任务。需要确认时请在控制台处理。',None
    if page in (8,9,10):
        return desktop(page,text)
    if page==2:
        cmd=[str(Path.home()/'.local/bin/agy'),'--output-format','json','--disable-slash-commands']
        if session:cmd+=['--conversation',session]
        cmd+=['--print='+text]
    elif page==7:
        cmd=['gemini','--output-format','json']
        if session:cmd+=['--resume',session]
        cmd+=['--prompt='+text]
    elif page==6:
        if not BUDDY.exists():
            raise RuntimeError('未找到 WorkBuddy 命令行。')
        cmd=['node',str(BUDDY),'-p','--output-format','json']
        if session:cmd+=['--resume',session]
    else:
        raise ValueError('未知工位')
    result=subprocess.run(cmd,input=text if page==6 else '',text=True,cwd=workspace,
                          capture_output=True,timeout=600)
    if result.returncode:
        raise RuntimeError('助手未完成任务，请检查对应命令行的登录状态。')
    try:
        data=json.loads(result.stdout)
        if data.get('error') or data.get('is_error'):raise ValueError
        answer=data.get('response') or data.get('result')
        ident=data.get('conversation_id') or data.get('session_id') or data.get('sessionId') or data.get('conversationId')
        if not isinstance(answer,str) or not answer.strip():raise ValueError
    except (ValueError,AttributeError):
        raise RuntimeError('没有收到有效回复，请在应用中确认任务状态。')
    return answer,ident if isinstance(ident,str) and ident else None
