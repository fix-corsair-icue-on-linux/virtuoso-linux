import fcntl
import os, select, time, subprocess, re
from pathlib import Path

def device():
    for p in Path('/sys/class/hidraw').glob('hidraw*'):
        if ':1.4/0003:1B1C:0A44.' in str(p.resolve()):
            return '/dev/'+p.name
    raise OSError('Wireless receiver disconnected')

class Receiver:
    def __enter__(self):
        self.lock=open(Path.home()/'.config/virtuoso/receiver.lock','a')
        try:
            fcntl.flock(self.lock,fcntl.LOCK_EX)
            self.fd=os.open(device(),os.O_RDWR|os.O_NONBLOCK)
        except Exception:
            self.lock.close()
            raise
        return self
    def __exit__(self,*args):
        os.close(self.fd)
        self.lock.close()
    def exchange(self,body):
        for _ in range(32):
            if not select.select([self.fd],[],[],0)[0]:break
            os.read(self.fd,64)
        packet=(b'\x02\x09'+body).ljust(64,b'\0')
        if os.write(self.fd,packet)!=64:raise OSError('Incomplete USB write')
        end=time.monotonic()+3.0
        while select.select([self.fd],[],[],max(0,end-time.monotonic()))[0]:
            data=os.read(self.fd,64)
            if not data:break
            if len(data)>=8 and data[:3]==bytes([1,1,body[0]]):
                if data[3]:raise OSError(f'Headset rejected {body[:2].hex()} (status {data[3]})')
                return int.from_bytes(data[4:8],'little')
        raise OSError('No reply from headset')
    def get(self,key):
        return self.exchange(bytes([2,key]))
    def settings(self):
        for _ in range(3):
            ms=self.get(14)
            enabled=self.get(13)
            brightness=self.get(2)
            if (60000<=ms<=5400000 and ms%60000==0 and enabled in (0,1)
                    and brightness<=1000 and self.get(14)==ms):
                return dict(bright=round(brightness/10),sleep=bool(enabled),minutes=ms//60000)
            time.sleep(.2)
        raise OSError('Invalid standby or brightness reply. Previous settings kept.')
    def set(self,key,value):
        self.exchange(bytes([1,key,0])+value.to_bytes(4,'little'))
    def battery(self):
        raw=self.get(15)
        if raw>1000:raise OSError('Invalid battery report')
        try:charge=self.get(16)
        except OSError:charge=None
        return raw/10,charge
    def update(self,changes):
        if not changes:return
        mode=self.get(3)
        if mode not in (1,2):raise OSError('Unknown headset mode')
        if mode==1:self.set(3,2)
        try:
            for k,v in changes.items():
                self.set(k,v)
                if self.get(k)!=v:raise OSError('Headset did not retain the setting')
        finally:
            if mode==1:self.set(3,1)

def mixer(changes=None):
    for p in Path('/proc/asound').glob('card*/usbid'):
        if p.read_text().strip().lower()=='1b1c:0a44':
            card=p.parent.name[4:]
            break
    else:raise OSError('Wireless mixer unavailable')
    result={}
    for key,name in [('side','Switch'),('volume','Volume')]:
        write=changes is not None and key in changes
        command=['amixer','-c',card,'cset' if write else 'cget','name=Headset Playback '+name]
        if write:command.append(str(int(changes[key])))
        text=subprocess.check_output(command,text=True,timeout=2)
        value=re.search(r': values=(\w+)',text)[1]
        result[key]=value=='on' if key=='side' else int(value)
    return result
