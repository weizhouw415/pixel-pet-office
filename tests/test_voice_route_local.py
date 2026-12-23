"""No microphone, CLI or credentials required to exercise session routing."""
import base64
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


class Routing(unittest.TestCase):
    def test_resume_flag_is_explicit_and_seat_bound(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(
            sys, 'path', [str(Path(__file__).resolve().parents[1]/'mac'),*sys.path]
        ):
            try:
                import voice_pipeline as pipeline
            except ModuleNotFoundError as exc:
                if exc.name=='audioop':self.skipTest('Run on the Mac bridge Python with audioop')
                raise
            root=Path(tmp)
            (root/'runtime').mkdir()
            def show(mode,seat,text,**kwargs):
                if mode==1:return 1
                if mode==2:
                    self.assertTrue(kwargs['resumable'])
                    return 3
            model=SimpleNamespace(transcribe=lambda *a,**k:([SimpleNamespace(text='你好')],None))
            speech=SimpleNamespace(WhisperModel=lambda *a,**k:model)
            recording=base64.b64encode(bytes([71])*1200)
            with patch.dict(sys.modules,{'faster_whisper':speech}), patch.object(pipeline,'ROOT',root), \
                 patch.object(pipeline,'SESSIONS',{}), patch.object(pipeline.screen_dialog,'show',side_effect=show), \
                 patch.object(pipeline,'dispatch',return_value=('收到','session-one')) as dispatch:
                pipeline.run_voice(5,recording)
                self.assertEqual(dispatch.call_args.args[3],None)
                with patch('builtins.print') as log:
                    pipeline.run_voice(128+4,recording)
                    log.assert_called_once_with('语音任务未完成:', 'RuntimeError',flush=True)
                self.assertEqual(dispatch.call_count,1)
                pipeline.run_voice(128+5,recording)
                self.assertEqual(dispatch.call_args.args[3],'session-one')
                pipeline.run_voice(5,recording)
                self.assertEqual(dispatch.call_args.args[3],None)
                self.assertEqual(dispatch.call_count,3)
