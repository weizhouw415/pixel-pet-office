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
        self.assertEqual(await self.post('mac','mac',200,op='ready',target='fc'),dict(online=True,busy=False,resume=False))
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


    async def test_follow_up(self):
        key='c'*32
        await self.post('fc','fc',200,op='take',resume=True)
        job=await self.post('mac','mac',200,op='submit',target='fc',text='hello')
        await self.post('fc','fc',200,op='take',resume=True)
        await self.post('fc','fc',200,op='finish',reply='world',session=key,**job)
        result=await self.post('mac','mac',200,op='result',target='fc',**job)
        self.assertEqual(result['session'],key)
        await self.post('mac','mac',200,op='submit',target='fc',text='again',session=key)
        await self.post('fc','fc',409,op='take')
        resumed=await self.post('fc','fc',200,op='take',resume=True)
        self.assertEqual(resumed['session'],key)
        self.assertEqual(resumed['text'],'again')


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
        usage.next=usage.next_menu=float('inf')
        usage.cache={2:(seat_usage.time.monotonic(),seat_usage.windows(1,44,None,23))}
        pkt=next(usage.packets(lambda x:x))
        self.assertEqual(len(pkt),21)
        self.assertEqual(struct.unpack('<5B4I',pkt)[:6],(24,2,1,44,255,23))

    def test_routes(self):
        with patch.object(office_voice,'remote',return_value=('ok',None)) as send:
            for target in (4,5):
                office_voice.dispatch(target,'消息',Path.cwd(),None)
                send.assert_called_with(target,'消息',None)
        with self.assertRaises(ValueError):
            office_voice.dispatch(99,'测试',Path.cwd(),None)

    def test_expired_quota_clears_display(self):
        usage=seat_usage.SeatUsage()
        usage.next=usage.next_menu=float('inf')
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

    def test_worker_binds_native_session(self):
        from clients.hermes import VoiceChat
        from subprocess import CompletedProcess
        worker=VoiceChat('hermes',Path.cwd(),'/tmp/test-office')
        result=CompletedProcess([],0,b'hello',b'\nsession_id: 20260701_101010_789adc\n')
        with patch('subprocess.run',return_value=result) as run:
            first=worker.run(dict(text='start'))
            self.assertNotIn('--resume',run.call_args.args[0])
            self.assertNotIn('session',worker.run(dict(text='unrelated',session='3'*32)))
            self.assertEqual(run.call_count,1)
            follow=worker.run(dict(text='next',session=first['session']))
            self.assertNotEqual(first['session'],follow['session'])
            self.assertEqual(run.call_args.args[0][-3:],['--resume','20260701_101010_789adc','--query=next'])
            worker.run(dict(text='new'))
            self.assertNotIn('--resume',run.call_args.args[0])

    def test_workbuddy_menu_and_cache(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, patch.object(seat_usage,'ROOT',Path(tmp)):
            Path(tmp,'runtime').mkdir()
            with patch.object(seat_usage,'run',return_value='6 积分余额 1,230.04 刷新 购买积分\n6 领取 50 积分'):
                seen=seat_usage.visible()[6]
            seat_usage.save_points(6,seen)
            self.assertEqual(dict(seat_usage.recent_points())[6][5],123004)
            with patch.object(seat_usage.time,'time',return_value=seen[3]+86401):
                self.assertEqual(dict(seat_usage.recent_points()),{})

    def test_glyph_packets(self):
        import base64
        from mac import screen_dialog as ui
        from subprocess import CompletedProcess
        tile=base64.b64encode(bytes([12])+bytes(64)).decode()
        with patch.object(ui.subprocess,'run',return_value=CompletedProcess([],0,json.dumps({'ω':tile}).encode())):
            body,frames=ui.render_reply('好 (ωω)',9,5)
        self.assertEqual(body,'好 (\ue000\ue000)')
        self.assertEqual(len(frames),1)
        self.assertEqual(struct.unpack('<BIBHH',base64.b64decode(frames[0])[:10]),(5,9,5,0,65))
        self.assertFalse(ui.supported('ω'))

    def test_desktop_limits(self):
        from datetime import datetime
        line='更新时间：刚刚 当前用量 已使用 0% 重置时间：15:29 每周限额 已使用 24% 重置时间：12月25日14:29 剩余点数：0'
        now=datetime(2026,12,23,12)
        limits=seat_usage.gemini_limits(line,now)
        self.assertEqual(limits[:3],[4,100,76])
        self.assertEqual(datetime.fromtimestamp(limits[4]),datetime(2026,12,25,14,29))
        self.assertIsNone(seat_usage.gemini_limits(line.replace('刚刚','1309 分钟前'),now))
        with patch.object(seat_usage,'read_labels',return_value='8 已用上下文长度：17%\n8 KimiLimits 总使用量 22.6% 查看明细 2099-01-06 16:48 后重置\n9 积分余额 1,234.56'):
            rows=seat_usage.visible()
        self.assertEqual(rows[8][:3],[4,77,255])
        self.assertEqual(rows[9][5],123456)

    def test_workbuddy_and_qwen_realtime_auth(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp, patch.object(seat_usage,'ROOT',Path(tmp)):
            rt=Path(tmp,'runtime');rt.mkdir()
            (rt/'seat-auth.json').write_text(json.dumps({
                'workbuddy':{'token':'wb-tok','domain':'www.workbuddy.cn'},
                'qwen':{'token':'qw-tok','base_url':'https://qwen.example'},
            }))
            wb_resp={'data':{'Packages':[
                {'PackageCode':'p1','CycleRemainCapacity':'1200.50'},
                {'PackageCode':'p2','CycleRemainCapacity':300.25},
                {'PackageCode':'p3','CycleRemainCapacity':-5},
            ]}}
            with patch.object(seat_usage,'http_json',return_value=wb_resp) as post:
                rows=seat_usage.workbuddy()
            self.assertEqual(rows[6][0],2)
            self.assertEqual(rows[6][5],150075)
            self.assertEqual(post.call_args.args[0],'https://www.workbuddy.cn/billing/meter/get-user-resource-summary')
            self.assertEqual(post.call_args.args[2]['Authorization'],'Bearer wb-tok')

            with patch.object(seat_usage,'run',return_value=json.dumps({'data':{'availableCredits':'2100.00'}})) as run_cmd:
                rows=seat_usage.qwen()
            self.assertEqual(rows[9][5],210000)
            args=run_cmd.call_args.args[0]
            self.assertEqual(args[1:],['user','balance','-o','json'])
            self.assertNotIn('qw-tok',args)

    def test_balance_missing_is_not_zero(self):
        with patch.object(seat_usage,'seat_auth',return_value={'token':'test-only'}):
            for payload in ({'data':{'Packages':[]}}, {'data':{'Packages':[{}]}},
                            {'code':403,'data':{'Packages':[{'CycleRemainCapacity':123}]}}):
                with patch.object(seat_usage,'http_json',return_value=payload):
                    self.assertEqual(seat_usage.workbuddy(),{})
            with patch.object(seat_usage,'http_json',return_value={'data':{'Packages':[{'CycleRemainCapacity':0}]}}):
                self.assertEqual(seat_usage.workbuddy()[6][5],0)
        with patch.object(seat_usage,'run',return_value='{"error":"expired","balance":0}'):
            self.assertEqual(seat_usage.qwen(),{})
        with patch.object(seat_usage,'read_labels',return_value='6 积分余额 1,2.3\n9 积分余额 0.00'):
            data=seat_usage.visible()
            self.assertNotIn(6,data)
            self.assertEqual(data[9][5],0)

    def test_no_credentials_needed_and_no_custom_token_destination(self):
        for config in ({},{'token':'example','domain':'other.invalid'}):
            with patch.dict(seat_usage.os.environ,{},clear=True),patch.object(seat_usage,'seat_auth',return_value=config),patch.object(seat_usage,'http_json') as post:
                self.assertEqual(seat_usage.workbuddy(),{})
                post.assert_not_called()

    def test_app_auto_read_arguments_and_locked_status(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp,patch.object(seat_usage,'ROOT',Path(tmp)),patch.object(seat_usage,'run') as run:
            root=Path(tmp)
            (root/'Pixel Office Usage.app').mkdir()
            (root/'runtime').mkdir()
            response=root/'runtime/label-result'
            response.write_text("locked")
            with self.assertRaises(OSError):
                seat_usage.read_labels()
            def report(*args):
                tmp=response.with_suffix('.next')
                tmp.write_text(response.read_text())
                tmp.replace(response)
            run.side_effect=report
            usage=seat_usage.SeatUsage()
            usage.refresh((seat_usage.visible,))
            self.assertEqual((root/'runtime/seat-labels.status').read_text(),'locked')
            self.assertEqual(usage.cache,{})
            self.assertEqual(run.call_args.args[0][-3:],['--args','--balance-6','--balance-9'])
            response.write_text("ok\n6 积分余额 1,203.78\n9 积分余额 14")
            usage.refresh((seat_usage.visible,))
            self.assertEqual(usage.due(),[])
            self.assertEqual(usage.cache[6][1][5],120378)
            self.assertEqual(usage.cache[9][1][5],1400)
            usage.next=usage.next_menu=float('inf')
            packets=[struct.unpack('<5B4I',raw) for raw in usage.packets(lambda t:t)]
            self.assertEqual([(r[1],r[2],r[7]) for r in packets],[(6,2,120378),(9,2,1400)])

    def test_balance_freshness_and_source_precedence(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp,patch.object(seat_usage,'ROOT',Path(tmp)),patch.object(seat_usage.time,'time',return_value=2000) as wall,patch.object(seat_usage.time,'monotonic',return_value=1) as timer:
            (Path(tmp)/'runtime').mkdir()
            usage=seat_usage.SeatUsage()
            def menu(text):
                with patch.object(seat_usage,'read_labels',return_value=text):
                    usage.refresh((seat_usage.visible,))
            menu('6 积分余额 23.01')
            self.assertEqual(usage.due(),[])
            timer.return_value=62
            wall.return_value=2061
            menu('6 积分余额 23.01')
            self.assertEqual(usage.cache[6][1][3],2000)
            usage.refresh((lambda:{9:seat_usage.points(90)},))
            menu('9 积分余额 12.00')
            self.assertEqual(usage.cache[9][1][5],9000)
            timer.return_value=302
            self.assertEqual(usage.due(),[6,9])
            menu('')
            wall.return_value=2400
            timer.return_value=370
            menu('9 积分余额 0.00')
            self.assertEqual(usage.cache[9][1][5],0)
            self.assertEqual(dict(seat_usage.recent_points())[6][3],2000)
            wall.return_value=88401
            self.assertNotIn(6,dict(seat_usage.recent_points()))

    def test_upgrade_keeps_working_reader_until_authorized(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp,patch.object(seat_usage,'ROOT',Path(tmp)):
            root=Path(tmp)
            app=root/'Pixel Office Usage.app'
            update=root/'updates'/app.name
            app.mkdir()
            update.mkdir(parents=True)
            (root/'runtime').mkdir()
            denied=seat_usage.subprocess.CalledProcessError(77,str(update))
            with patch.object(seat_usage,'app_labels',side_effect=[denied,'old','old','new']) as read:
                self.assertEqual(seat_usage.read_labels(),'old')
                self.assertEqual(seat_usage.read_labels(),'old')
                with patch.object(seat_usage.time,'time',return_value=seat_usage.time.time()+61):
                    self.assertEqual(seat_usage.read_labels(),'new')
                self.assertEqual([c.args[0] for c in read.call_args_list],[update,app,app,update])
                self.assertFalse((root/'runtime/usage-update.status').exists())
            (root/'runtime/no-auto-balance').touch()
            self.assertEqual(seat_usage.SeatUsage().due(),[])
