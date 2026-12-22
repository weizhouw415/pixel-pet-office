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
backup.mkdir(exist_ok=True)
if (station/'desk_link.py').read_bytes()!=(source/'desk_link.py').read_bytes():
    shutil.copy2(station/'desk_link.py',backup/time.strftime('desk_link-%Y%m%d-%H%M%S.py'))
    shutil.copyfile(source/'desk_link.py',station/'desk_link.next')
    (station/'desk_link.next').replace(station/'desk_link.py')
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
