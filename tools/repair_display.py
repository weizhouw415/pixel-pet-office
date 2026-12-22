#!/usr/bin/env python3
"""One-time upgrade of the paired Pixel Office S3 from the initial display build."""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import time

HOME = Path.home()
APP = HOME/'Library/Application Support/PixelOffice'
BACKUP = APP/'backups'
BRIDGE = HOME/'Library/LaunchAgents/local.pixel-pet-station.plist'
DOMAIN = 'gui/'+str(os.getuid())
ESP = HOME/'Library/Arduino15/packages/esp32/tools/esptool_py/5.3.1/esptool'
sys.path.insert(0,str(APP.parent/'PixelPetStation/vendor'))
import serial
from serial.tools.list_ports import comports


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def identifier(info):
    match = re.search(r'MAC:\s+([0-9a-fA-F:]{17})', info)
    require(match and 'Detected flash size: 16MB' in info and 'ESP32-S3' in info, '设备型号或 Flash 容量不匹配。')
    return match[1].lower()


def verify_file(path, size=None):
    digest = path.with_suffix('.sha256').read_text().split()[0]
    data = path.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest and (not size or len(data)==size),
            '文件校验失败，请保留原始备份。')
    return data


def find_device(saved, seconds):
    until = time.monotonic()+seconds
    while time.monotonic() < until:
        for d in comports():
            if (d.vid,d.pid)==(0x303a,0x1001) and (d.serial_number or '').lower()==saved:
                return d.device
        time.sleep(1)
    raise RuntimeError('没有发现与备份匹配的小板。请重新插好 USB 数据线，轻点屏幕后再试。')


def check_screen(saved):
    port=find_device(saved,15)
    time.sleep(5)
    last=''
    with serial.Serial(port,115200,timeout=.2,write_timeout=2) as s:
        for _ in range(10):
            s.write(b'\nOFFICE?\n')
            end=time.monotonic()+.85
            while time.monotonic()<end:
                line=s.readline().strip()
                if re.fullmatch(br'PET_RGB565,[0-9A-F,]+',line):
                    last=line.decode('ascii')
                    if last=='PET_RGB565,0,65152,21E8,952E,D3C8':
                        print(last)
                        return True
    print('未收到完整的送屏校验结果。',last)
    return False


def loaded():
    return subprocess.run(['launchctl','print',DOMAIN+'/local.pixel-pet-station'],
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0


def main():
    os.umask(0o077)
    original=verify_file(BACKUP/'station-original.bin',16777216)
    require(original[0x10000]==0xe9 and b'PET_DISPLAY' in original[0x10000:0x340000] and
            original[0x8040:0x804c]==bytes.fromhex('aa5000100000010000003300'),
            '原始固件的应用分区不匹配。')
    before=BACKUP/'office-before-rgb565.bin'
    fix=BACKUP/'office-rgb565.bin'
    verify_file(before)
    data=verify_file(fix)
    require(len(data)<=0x330000 and data[:1]==b'\xe9' and b'PET_RGB565,' in data,'修复固件不完整。')
    saved=identifier((BACKUP/'device-info.txt').read_text())
    require(ESP.exists() and BRIDGE.exists(),'缺少板卡工具或桌面桥。')
    print('正在查找小板。请用 USB 数据线接好并轻点屏幕唤醒。',flush=True)
    find_device(saved,60)
    print('已找到配对的小板。请保持连接，完成前不要拔线。',flush=True)
    was_loaded=loaded()
    if was_loaded:
        subprocess.run(['launchctl','bootout',DOMAIN+'/local.pixel-pet-station'],check=True)
    def run(action,*args):
        cmd=[str(ESP),'--chip','esp32s3','--port',find_device(saved,15),'--baud','921600',action,*args]
        with (BACKUP/('display-'+action+'.log')).open('w') as log:
            result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=160)
        require(result.returncode==0,'小板操作未通过，详情见私有日志 display-'+action+'.log')
        return (BACKUP/('display-'+action+'.log')).read_text()
    try:
        time.sleep(1)
        require(identifier(run('flash-id'))==saved,'小板硬件标识不对。')
        print('正在比对上一版固件。',flush=True)
        time.sleep(2)
        run('verify-flash','0x10000',str(before))
        print('原始备份、硬件标识和旧版固件均匹配。正在更新应用分区。',flush=True)
        time.sleep(2)
        log=run('write-flash','0x10000',str(fix))
        require('Hash of data verified' in log,'未能确认写入结果。')
        print('固件写入校验通过，正在检查屏幕缓冲区。',flush=True)
        require(check_screen(saved),'写入成功，请回到办公室首页检查实物颜色。')
        print('送屏缓冲区校验通过。名牌应为深绿色，桌面应为暖木色。')
    finally:
        if was_loaded:
            for wait in (.5,1,2,3):
                time.sleep(wait)
                if loaded() or subprocess.run(['launchctl','bootstrap',DOMAIN,str(BRIDGE)],capture_output=True).returncode==0:
                    print('原桌面桥已恢复。')
                    break
            else:
                print('请检查 local.pixel-pet-station 服务。',file=sys.stderr)


if __name__=='__main__':
    try:
        main()
    except (OSError,RuntimeError,subprocess.SubprocessError,serial.SerialException) as e:
        sys.exit(str(e))
