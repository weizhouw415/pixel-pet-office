import asyncio, runpy, time
import json
import unittest
import tempfile
from unittest.mock import patch
from pathlib import Path
from aiohttp.test_utils import AioHTTPTestCase
from aiohttp import web
from hub import office
from clients import hermes
from mac import collector

def header(name):
    return {'Authorization':'Bearer '+name}


class Api(AioHTTPTestCase):
    async def get_application(self):
        cfg = {k:office.digest('Bearer '+k) for k in ('mac','fc','pair')}
        cfg['read']=office.digest('correct')
        return office.build(cfg,':memory:')

    async def test_login(self):
        self.assertEqual((await self.client.get('/api/status')).status,401)
        self.assertEqual((await self.client.post('/api/login',json={'password':'bad'})).status,401)
        ok = await self.client.post('/api/login',json={'password':'correct'})
        self.assertEqual(ok.status,200)
        cookie=ok.cookies[office.COOKIE]
        self.assertTrue(cookie['httponly'] and cookie['secure'])
        self.assertEqual(cookie['samesite'],'Strict')
        headers={'Cookie':office.COOKIE+'='+cookie.value}
        self.assertEqual((await self.client.get('/api/status',headers=headers)).status,200)
        await self.client.post('/api/logout',headers=headers)
        self.assertEqual((await self.client.get('/api/status',headers=headers)).status,401)
        self.assertEqual((await self.client.get('/hub/office.py')).status,404)
        self.assertEqual((await self.client.get('/api/report/mac')).status,405)

    async def test_scoped_enrollment(self):
        resp=await self.client.post('/api/enroll',headers=header('pair'))
        self.assertEqual(resp.status,200)
        token=(await resp.json())['token']
        self.assertEqual((await self.client.post('/api/enroll',headers=header('pair'))).status,409)
        for dev,key,body,code in [('fc',token,{'hermes-fc':[1,1,0]},401),
                                  ('wsl','fc',{'hermes-wsl':[0,0,0]},401),
                                  ('wsl',token,{'hermes-fc':[0,0,0]},400),
                                  ('wsl',token,{'hermes-wsl':[1,2,0],'text':'ignore me'},400),
                                  ('wsl',token,{'hermes-wsl':['prompt',0,0]},400),
                                  ('wsl',token,{'hermes-wsl':[True,1,0]},400),
                                  ('wsl',token,{'hermes-wsl':[1,2,0]},200),
                                  ('fc','fc',{'hermes-fc':[0,0,0]},200)]:
            post=await self.client.post('/api/report/'+dev,headers={**header(key),'X-Office-Source':'turns-v1'},json=body)
            self.assertEqual(post.status,code)
            if code==200:
                self.assertEqual(await post.json(),{'ok':True})
        mac={k:[7,0,0] for k in office.SCOPE['mac']}
        mac['mini']=[1,2,4]
        snapshot=await (await self.client.post('/api/report/mac',headers=header('mac'),json=mac)).json()
        self.assertEqual(snapshot['seats']['hermes-wsl']['busy'],2)
        self.assertEqual(snapshot['seats']['hermes-fc']['state'],0)
        data=collector.frame(mac,snapshot['seats'])
        self.assertEqual(len(data),24)
        self.assertEqual((data[5],data[7],data[18],data[22],data[23]),(0,1,2,4,1))
        self.assertEqual(collector.frame(mac,{})[5],6)
        await self.client.post('/api/report/wsl',headers=header(token),json={'hermes-wsl':[1,9,0]})
        seat=(await (await self.client.post('/api/report/mac',headers=header('mac'),json=mac)).json())['seats']['hermes-wsl']
        self.assertEqual((seat['state'],seat['busy']),(6,0))

    async def test_installer(self):
        r=await self.client.get('/install-wsl.sh')
        source=office.ROOT/'clients'
        expected=runpy.run_path(str(source.parent/'tools/build-installer.py'))['render'](source)
        self.assertEqual(await r.text(),expected)
        self.assertIn('getpass.getpass',expected)


class Turns(unittest.IsolatedAsyncioTestCase):
    async def test_parallel_cancel_and_normal_end(self):
        from clients import task_hook as hook
        async def run():
            await hook.handle('agent:start', {})
            await asyncio.sleep(60)
        with patch.object(hook, '_publish'):
            await hook.handle('agent:start', {})
            other=asyncio.create_task(run())
            await asyncio.sleep(0)
            self.assertEqual(len(hook._running),2)
            await hook.handle('agent:end', {})
            self.assertEqual(len(hook._running),1)
            other.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await other
            self.assertFalse(hook._running)


class State(unittest.TestCase):
    def test_timeout_and_events(self):
        c=office.Center({},':memory:')
        self.addCleanup(c.db.close)
        self.assertEqual(c.snapshot()['seats']['hermes-wsl']['link'],'new')
        with patch('hub.office.time.time',return_value=100):
            c.update('fc',{'hermes-fc':[1,3,0]})
            c.update('fc',{'hermes-fc':[1,2,0]})
            self.assertEqual(len(c.snapshot()['events']),1)
        with patch('hub.office.time.time',return_value=136):
            a=c.snapshot()['seats']['hermes-fc']
            self.assertEqual((a['link'],a['state'],a['busy']),('stale',6,0))
            c.update('fc',{'hermes-fc':[5,0,0]})
            self.assertEqual(c.snapshot()['seats']['hermes-fc']['state'],5)
        with patch('hub.office.time.time',return_value=100000):
            self.assertEqual(c.snapshot()['events'],[])

    def test_gateway_process(self):
        with tempfile.TemporaryDirectory() as folder:
            home=Path(folder);proc=home/'proc';p=proc/'21';p.mkdir(parents=True)
            path=home/'gateway_state.json'
            self.assertEqual(hermes.observe(home,proc),[6,0,0])
            (p/'stat').write_text('21 (hermes) S '+'0 '*18+'1234 0')
            (p/'cmdline').write_bytes(b'python\0-m\0hermes_cli.main\0gateway\0')
            d=dict(pid=21,start_time=1234,gateway_state='running',active_agents=0)
            path.write_text(json.dumps(d))
            status=home/'hooks/pixel-office/tasks.json'
            status.parent.mkdir(parents=True)
            self.assertEqual(hermes.observe(home,proc),[6,0,0])
            for age,ticks,n,expected in [(35,1234,1,6),(0,1235,1,6),(0,1234,2,1),(0,1234,0,0)]:
                status.write_text(json.dumps(dict(pid=21,ticks=ticks,at=time.monotonic()-age,tasks=n)))
                self.assertEqual(hermes.observe(home,proc)[0],expected)
            for patch_,expected in [({},[0,0,0]),({'active_agents':3},[0,0,0]),({'start_time':321},[5,0,0]),
                                ({'gateway_state':'error'},[4,0,0]),({'pid':33},[5,0,0])]:
                path.write_text(json.dumps({**d,**patch_}))
                self.assertEqual(hermes.observe(home,proc),expected)
            path.write_text('…')
            self.assertEqual(hermes.observe(home,proc),[6,0,0])

    def test_hook_order(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(collector,'RUNTIME',Path(folder)),patch.object(collector.time,'time',return_value=3500):
            p=Path(folder)/'codex';p.mkdir()
            for i,(state,t) in enumerate([(1,3421),(2,3490),(1,1200),(4,3496)]):
                (p/f'{i}.json').write_text(json.dumps(dict(time=t,state=state)))
            self.assertEqual(collector.hook('codex'),[2,2,0])
            (p/'1.json').write_text('{}')
            self.assertEqual(collector.hook('codex'),[1,1,0])
