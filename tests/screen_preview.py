"""Build the real UI for a desktop LVGL 8.4 display and exercise its touch callbacks."""
import concurrent.futures
import os
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
fw=root/'firmware/PetStation'
lv=Path(os.environ.get('LVGL_DIR',root.parent/'board_apps/vendor/arduino-libraries/lvgl')).resolve()
work=Path(sys.argv[1]).resolve()
work.mkdir(exist_ok=True,parents=True)
(work/'obj80').mkdir(exist_ok=True)
assert (lv/'lvgl.h').is_file()
for header in ('Arduino.h','esp_random.h'):
    (work/header).write_text('// Hardware stubs are in screen_preview.cpp\n')
def run(*cmd,timeout=90):
    subprocess.run(cmd,cwd=work,check=True,timeout=timeout)
def compile_c(f):
    o=work/'obj80'/(f.name+'.o')
    if not o.exists() or o.stat().st_mtime<f.stat().st_mtime:
        run(os.getenv('CC','cc'),'-DLV_CONF_SKIP','-DLV_MEM_SIZE=81920','-I',lv,'-O1','-c',f,'-o',o)
    return o
sources=[*(lv/'src').rglob('*.c'),*[fw/p for p in ('pet_text_font.c','pet_font.c','pet_small_font.c')]]
assert len(set(p.name for p in sources))==len(sources)
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    objects=list(pool.map(compile_c,sources))
src=(fw/'PetStation.ino').read_text()
def part(start,end):
    return src[src.index(start):src.index(end,src.index(start))]
# Include the UI from the sketch without the Arduino BLE and microphone stack.
(work/'screen.inc').write_text(part('extern "C" const lv_font_t pet_font;','#define PET_SERVICE_UUID')+
    part('static lv_obj_t *dialog_panel=', 'static void dialog_action(')+
    'static void dialog_action(lv_event_t *){}\n'+
    part('static lv_obj_t *dialog_button(', 'static void receive_dialog(')+
    part('static void update_battery()', 'void loop()'))
run(os.getenv('CXX','c++'),'-DLV_CONF_SKIP','-DLV_MEM_SIZE=81920','-I',work,'-I',lv,'-I',fw,'-std=c++17','-O1',
    root/'tests/screen_preview.cpp',*objects,'-o','screens')
run('./screens',timeout=10)
