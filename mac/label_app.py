"""Package the read-only quota helper so macOS grants access to it alone."""
from pathlib import Path
import hashlib
import os
import plistlib
import shutil
import subprocess
import tempfile
import time

APP='Pixel Office Usage.app'


def package(station,source):
    src=source/'SeatLabels.swift'
    fingerprint=hashlib.sha256(src.read_bytes()).hexdigest()
    dest=station/APP
    info=dest/'Contents/Info.plist'
    if info.exists() and plistlib.loads(info.read_bytes()).get('SourceHash')==fingerprint:
        if subprocess.run(['codesign','--verify',str(dest)]).returncode==0:return
    with tempfile.TemporaryDirectory(dir=station) as tmp:
        app=Path(tmp)/APP
        binary=app/'Contents/MacOS/SeatLabels'
        binary.parent.mkdir(parents=True)
        subprocess.run(['swiftc','-O',str(src),'-o',str(binary)],check=True)
        meta=dict(CFBundleIdentifier='local.pixel-office.usage',CFBundleName='Pixel Office Usage',
                  CFBundleExecutable='SeatLabels',CFBundlePackageType='APPL',LSUIElement=True,
                  CFBundleShortVersionString='1.0',CFBundleVersion='1',SourceHash=fingerprint,
                  NSAccessibilityUsageDescription='仅在本机读取已打开的账户用量和剩余积分，同步到你的桌面小板。')
        (app/'Contents/Info.plist').write_bytes(plistlib.dumps(meta))
        subprocess.run(['codesign','--force','--sign','-',str(app)],check=True)
        if dest.exists():
            backup=station.parent/'PixelOffice/backups'/time.strftime('labels-%Y%m%d-%H%M%S')
            backup.mkdir(parents=True,mode=0o700)
            shutil.move(str(dest),str(backup/APP))
        app.replace(dest)


if __name__=='__main__':
    os.umask(0o077)
    package(Path.home()/'Library/Application Support/PixelPetStation',Path(__file__).resolve().parent)
