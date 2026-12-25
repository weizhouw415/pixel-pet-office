"""Install the local status worker and a backward-compatible DeskLink extension."""
from pathlib import Path
import os, plistlib, shutil, subprocess, sys, time
home=Path.home()
source=Path(__file__).resolve().parent
base=home/'Library/Application Support/PixelOffice'
station=base.parent/'PixelPetStation'
launcher=home/'Library/LaunchAgents/local.pixel-office.plist'
domain='gui/'+str(os.getuid())
os.umask(0o077)
assert (base/'mac.json').is_file() and (station/'desk_link.py').is_file()
for name in ('collector.py','desk_link.py'):
    compile((source/name).read_text(),name,'exec')
backup=base/'backups'
backup.mkdir(mode=0o700,exist_ok=True)
app=station/'ble-helper/PixelPet Bluetooth.app'
binary=app/'Contents/MacOS/PixelPetBluetooth'
modules={p:station/('bridge.py' if p.name=='pixel_station_bridge.py' else p.name)
         for p in source.glob('*.py') if p.name in ('pixel_station_bridge.py','codex_limits.py','desk_link.py','seat_usage.py',
             'screen_dialog.py','office_voice.py','voice_pipeline.py')}
for module in modules:
    compile(module.read_text(),module.name,'exec')
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    from label_app import package
    package(station,source)
    for swift in ('PixelPetBluetooth','GlyphRaster'):
        subprocess.run(['swiftc','-O',str(source/(swift+'.swift')),'-o',str(tmp/swift)],check=True)
    saved=backup/time.strftime('voice-%Y%m%d-%H%M%S')
    saved.mkdir(mode=0o700)
    shutil.copytree(app,saved/app.name)
    for current,dest in modules.items():
        if dest.exists():shutil.copy2(dest,saved/dest.name)
    shutil.copy2(tmp/'PixelPetBluetooth',binary)
    subprocess.run(['codesign','--force','--sign','-',str(app)],check=True)
    for helper in ('GlyphRaster',):
        if (station/helper).exists():shutil.copy2(station/helper,saved/helper)
        shutil.copy2(tmp/helper,station/helper)
    for current,dest in modules.items():
        shutil.copyfile(current,dest.with_suffix('.next'))
        dest.with_suffix('.next').replace(dest)
    subprocess.run(['launchctl','kickstart','-k',domain+'/local.pixel-pet-station'],check=True)
worker=base/'collector.py'
changed=not worker.exists() or worker.read_bytes()!=(source/'collector.py').read_bytes()
if changed:
    shutil.copyfile(source/'collector.py', base/'collector.next')
    (base/'collector.next').replace(worker)
plist=dict(Label='local.pixel-office',RunAtLoad=True,KeepAlive=True,ThrottleInterval=10,
           ProgramArguments=[sys.executable,'-B',str(base/'collector.py')],WorkingDirectory=str(base),
           StandardErrorPath=str(base/'collector.log'))
label=domain+'/local.pixel-office'
def loaded():
    return subprocess.run(['launchctl','print',label],stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode==0

contents=plistlib.dumps(plist)
if loaded() and launcher.is_file() and launcher.read_bytes()==contents:
    if changed:
        subprocess.run(['launchctl','kickstart','-k',label],check=True)
    print('Pixel Office collector is loaded.')
else:
    if loaded():
        subprocess.run(['launchctl','bootout',label],check=True)
    launcher.write_bytes(contents)
    # macOS may keep the previous label registered briefly after bootout.
    for delay in (0.3,0.8,1.5,3):
        time.sleep(delay)
        result=subprocess.run(['launchctl','bootstrap',domain,str(launcher)],capture_output=True)
        if result.returncode==0:
            break
    else:
        sys.exit(result.stderr.decode(errors='replace'))
