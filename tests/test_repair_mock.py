"""Exercise the local recovery helper with a simulated serial device. No board writes."""
import contextlib
import io
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

try:
    from tools import repair_display as repair
except ModuleNotFoundError as exc:
    if exc.name != "serial":
        raise
    raise unittest.SkipTest("Mac desktop bridge serial helper not installed") from exc


class RepairTest(unittest.TestCase):
    def simulate(self, mismatch=False):
        calls=[]
        def call(argv,**kwargs):
            if argv[0]=='launchctl':
                calls.append(argv[1])
                return SimpleNamespace(returncode=0)
            self.assertEqual(argv[4],'/dev/test')
            calls.append(argv[7])
            if argv[7]=='flash-id':
                kwargs['stdout'].write('probe')
            if argv[7]=='write-flash':
                kwargs['stdout'].write('Hash of data verified.')
            return SimpleNamespace(returncode=int(mismatch and argv[7]=='verify-flash'))

        def binary(path,size=None):
            if path.name=='station-original.bin':
                data=bytearray(0x10100)
                data[0x8040:0x804c]=bytes.fromhex('aa5000100000010000003300')
                data[0x10000:0x1000c]=b'\xe9PET_DISPLAY'
                return data
            return b'\xe9PET_RGB565,'

        with TemporaryDirectory() as folder, contextlib.ExitStack() as stack:
            root=Path(folder)
            (root/'device-info.txt').write_text('probe')
            for name,value in [('ESP',root),('BRIDGE',root),('BACKUP',root),('verify_file',binary)]:
                stack.enter_context(patch.object(repair,name,value))
            stack.enter_context(patch.object(repair,'find_device',return_value='/dev/test'))
            stack.enter_context(patch.object(repair,'identifier',return_value='test'))
            stack.enter_context(patch.object(repair,'loaded',side_effect=[True,False]))
            stack.enter_context(patch.object(repair,'check_screen',return_value=True))
            stack.enter_context(patch.object(repair.time,'sleep'))
            stack.enter_context(patch.object(repair.os,'umask'))
            stack.enter_context(patch.object(repair.subprocess,'run',call))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            if mismatch:
                with self.assertRaises(RuntimeError):
                    repair.main()
            else:
                repair.main()
        return calls

    def test_normal(self):
        self.assertEqual(self.simulate(),['bootout','flash-id','verify-flash','write-flash','bootstrap'])

    def test_mismatch(self):
        self.assertEqual(self.simulate(mismatch=True),['bootout','flash-id','verify-flash','bootstrap'])


if __name__=='__main__':
    unittest.main()
