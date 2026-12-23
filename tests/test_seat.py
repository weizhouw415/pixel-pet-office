from pathlib import Path
import json
import struct
import unittest
from unittest.mock import patch
from aiohttp.test_utils import AioHTTPTestCase
from hub import office
from mac import seat_usage,office_voice


class Voice(AioHTTPTestCase):
    async def get_application(self):
        cfg={k:office.digest('Bearer '+k) for k in ('fc','pair','mac')}
        return office.build(cfg,':memory:')

    async def post(self,actor,key,status,**data):
        url='/api/'+('voice/'+actor if actor else 'enroll')
        r=await self.client.post(url,json=data,headers={'Authorization':'Bearer '+key})
        self.assertEqual(r.status,status)
        if status==200:return await r.json()

    async def test_isolation(self):
        wsl=(await self.post('','pair',200))['token']
        await self.post('mac',wsl,401,op='submit',target='fc',text='wrong')
        await self.post('mac','mac',503,op='submit',target='fc',text='offline')
        self.assertEqual(await self.post('fc','fc',200,op='take'),{})
        self.assertEqual(await self.post('mac','mac',200,op='ready',target='fc'),dict(online=True,busy=False))
        await self.post('mac','mac',400,op='submit',target='fc',text='a\0b')
        job=await self.post('mac','mac',200,op='submit',target='fc',text='你好')
        await self.post('mac','mac',409,op='submit',target='fc',text='again')
        self.assertEqual(await self.post('wsl',wsl,200,op='take',target='fc'),{})
        self.assertEqual(await self.post('fc','fc',200,op='take'),dict(job,text='你好'))
        self.assertEqual(await self.post('fc','fc',200,op='take'),{})
        await self.post('wsl',wsl,404,op='finish',reply='bad',**job)
        await self.post('fc','fc',200,op='finish',reply='收到',**job)
        answer=await self.post('mac','mac',200,op='result',target='fc',**job)
        self.assertEqual(answer,{'reply':'收到'})
        await self.post('mac','mac',404,op='result',target='fc',**job)


class Seats(unittest.TestCase):
    def test_points_and_remaining(self):
        with patch.object(seat_usage,'run',return_value='6 可用积分 1,234.50\n8 本周 65%\n9 积分余额 0\n7 Pro 剩余 43%'):
            d=seat_usage.visible()
        self.assertEqual(d[6][5],123450)
        self.assertEqual(d[9][5],0)
        self.assertEqual(d[7][1],43)
        self.assertNotIn(8,d)

    def test_quota_wire(self):
        usage=seat_usage.SeatUsage()
        usage.next=float('inf')
        usage.cache={2:(seat_usage.time.monotonic(),seat_usage.windows(1,44,None,23))}
        pkt=next(usage.packets(lambda x:x))
        self.assertEqual(len(pkt),21)
        self.assertEqual(struct.unpack('<5B4I',pkt)[:6],(24,2,1,44,255,23))

    def test_routes(self):
        with patch.object(office_voice,'remote',return_value=('ok',None)) as send:
            for target in (4,5):
                office_voice.dispatch(target,'消息',Path.cwd(),None)
                send.assert_called_with(target,'消息')
        with self.assertRaises(ValueError):
            office_voice.dispatch(99,'测试',Path.cwd(),None)

    def test_expired_quota_clears_display(self):
        usage=seat_usage.SeatUsage()
        usage.next=float('inf')
        usage.cache={9:(seat_usage.time.monotonic()-151,seat_usage.points(200))}
        pkt=next(usage.packets(lambda x:x))
        self.assertEqual(struct.unpack('<5B4I',pkt),(24,9,0,255,255,0,0,0xffffffff,0xffffffff))

    def test_agent_groups(self):
        groups=[dict(name=name,buckets=[dict(window='5h',remaining_fraction=remaining)])
                for name,remaining in [('Gemini Models',.45),('Claude and GPT models',0)]]
        with patch.object(seat_usage,'run',return_value=json.dumps(dict(command=dict(data=dict(groups=groups))))):
            rows=seat_usage.agy()
        self.assertEqual(rows[2][1:3],[45,255])
        self.assertEqual(rows[11][1:3],[0,255])
        self.assertNotIn(7,rows)

    def test_draft_only(self):
        with patch.object(office_voice.subprocess,'run') as run:
            for target,app in [(8,'Kimi'),(9,'QwenWorkCN'),(10,'DoubaoWork')]:
                run.reset_mock()
                office_voice.dispatch(target,'草稿',Path.cwd(),None)
                self.assertEqual([call.args[0] for call in run.call_args_list],
                                 [['/usr/bin/open','-a',app],['/usr/bin/pbcopy']])
                self.assertEqual(run.call_args.kwargs['input'],'草稿'.encode())

    def test_confirmation_and_cancel(self):
        from mac import screen_dialog
        import base64
        for seat in range(11):
            for choice in (0,1):
                def send(frames):
                    data=base64.b64decode(frames[0])
                    self.assertEqual((data[0],data[5]),(1,seat))
                    screen_dialog.accept_event(base64.b64encode(data[1:5]+bytes([choice])))
                    return True
                with patch.object(screen_dialog,'_sender',send):
                    self.assertEqual(screen_dialog.show(1,seat,'测试',timeout=.1),choice)
