"""Windows settings providers. No change is performed during discovery."""
import ctypes as C
import struct, platform, socket, time, secrets, statistics
from pathlib import Path
import json, os
WIN=platform.system()=='Windows'

def user32():
    if not WIN: raise RuntimeError('This control is available on Windows only.')
    u=C.WinDLL('user32',use_last_error=True)
    u.SystemParametersInfoW.argtypes=[C.c_uint,C.c_uint,C.c_void_p,C.c_uint]
    u.SystemParametersInfoW.restype=C.c_int
    return u

def spi(action,param=0,pointer=None,flags=0):
    if not user32().SystemParametersInfoW(action,param,pointer,flags):
        raise OSError(C.get_last_error(),f'Windows rejected setting 0x{action:X}')

def read_int(action):
    value=C.c_uint();spi(action,0,C.byref(value));return value.value

INPUT_FIELDS={'pointer':(0x70,0x71,1,20),'scroll':(0x68,0x69,0,0xffffffff),'repeat':(0xA,0xB,0,31),'delay':(0x16,0x17,0,3)}

def read_input(key):
    if key in INPUT_FIELDS:return read_int(INPUT_FIELDS[key][0])
    if key=='accel':
        values=(C.c_int*3)();spi(3,0,C.byref(values));return list(values)
    if key=='double':return user32().GetDoubleClickTime()
    if key=='primary':return int(bool(user32().GetSystemMetrics(23)))
    raise ValueError('Unknown setting')

def write_input(key,value):
    if key in INPUT_FIELDS:
        _,action,lo,hi=INPUT_FIELDS[key]
        if type(value) is not int or not lo<=value<=hi:raise ValueError('Invalid setting value')
        if key=='pointer':spi(action,0,C.c_void_p(value),3)
        else:spi(action,value,None,3)
    elif key=='accel':
        if not isinstance(value,list) or len(value)!=3 or any(type(x) is not int or not 0<=x<=65535 for x in value) or value[2] not in (0,1,2):raise ValueError('Invalid acceleration values')
        arr=(C.c_int*3)(*value);spi(4,0,C.byref(arr),3)
    elif key=='double':
        if type(value) is not int or not 100<=value<=5000:raise ValueError('Invalid double-click time')
        spi(0x20,value,None,3)
    elif key=='primary':
        if value not in (0,1):raise ValueError('Invalid primary button')
        spi(0x21,value,None,3)
    else:raise ValueError('Unknown setting')
    if read_input(key)!=value:raise RuntimeError('Windows did not confirm the new value.')

class ChangeJournal:
    def __init__(self,path,read=read_input,write=write_input):self.path=Path(path);self.read=read;self.write=write
    def entries(self):return json.loads(self.path.read_text()) if self.path.exists() else {}
    def save(self,entries):
        self.path.parent.mkdir(parents=True,exist_ok=True);tmp=self.path.with_suffix('.tmp');tmp.write_text(json.dumps(entries));os.replace(tmp,self.path)
    def apply(self,key,value):
        entries=self.entries();old=self.read(key)
        if old==value:return
        if key not in entries:entries[key]=old;self.save(entries)
        try:self.write(key,value)
        except Exception:
            try:self.write(key,old)
            except Exception:pass
            raise
    def undo(self,key):
        entries=self.entries()
        if key not in entries:raise ValueError('No original value saved.')
        self.write(key,entries[key]);del entries[key];self.save(entries)

# DEVMODEW fixed Windows layout, including the display union. No driver-private bytes.
class DevMode(C.Structure):
    _fields_=[('name',C.c_uint16*32),('spec',C.c_uint16),('driver',C.c_uint16),('size',C.c_uint16),('extra',C.c_uint16),('fields',C.c_uint32),('union',C.c_int32*4),('color',C.c_int16),('duplex',C.c_int16),('yres',C.c_int16),('tt',C.c_int16),('collate',C.c_int16),('form',C.c_uint16*32),('logpixels',C.c_uint16),('bits',C.c_uint32),('width',C.c_uint32),('height',C.c_uint32),('flags',C.c_uint32),('hz',C.c_uint32),('tail',C.c_uint32*8)]

def display_mode(index=-1):
    u=user32();u.EnumDisplaySettingsW.argtypes=[C.c_wchar_p,C.c_uint,C.POINTER(DevMode)];u.EnumDisplaySettingsW.restype=C.c_int
    d=DevMode();d.size=C.sizeof(d)
    return d if u.EnumDisplaySettingsW(None,index & 0xffffffff,C.byref(d)) else None

def mode_key(d):return (d.width,d.height,d.hz,d.bits)
def modes():
    current=display_mode()
    if current is None:raise RuntimeError('No primary display mode reported.')
    found={}
    for i in range(4096):
        d=display_mode(i)
        if d is None:break
        if d.bits==current.bits and d.union[2]==current.union[2] and d.hz>1:found[mode_key(d)]=d
    found[mode_key(current)]=current
    return current,found

def set_display(d,flags=0):
    u=user32();u.ChangeDisplaySettingsW.argtypes=[C.POINTER(DevMode),C.c_uint];u.ChangeDisplaySettingsW.restype=C.c_long
    # Change only the four selected mode fields, not topology/orientation.
    d=DevMode.from_buffer_copy(d);d.fields=0x5c0000
    result=u.ChangeDisplaySettingsW(C.byref(d),flags)
    if result!=0:raise RuntimeError(f'Display driver returned {result}. No success confirmed.')

def audio_endpoint():
    if not WIN:raise RuntimeError('Windows audio only.')
    from pycaw.pycaw import AudioUtilities
    device=AudioUtilities.GetSpeakers()
    return device,device.EndpointVolume

def dns_probe(server, name='example.com', timeout=1.5):
    tx=secrets.randbelow(65536)
    data=struct.pack('!6H',tx,0x100,1,0,0,0)+b''.join(bytes([len(p)])+p.encode('ascii') for p in name.split('.'))+b'\0'+struct.pack('!HH',1,1)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.settimeout(timeout);s.connect((server,53));start=time.perf_counter();s.send(data);r=s.recv(4096);elapsed=(time.perf_counter()-start)*1000
    if len(r)<12:raise RuntimeError('Short DNS response')
    ident,flags,qd,an,_,_=struct.unpack('!6H',r[:12])
    if ident!=tx or not flags&0x8000 or flags&0x0200 or flags&15 or not an:raise RuntimeError('No usable DNS answer')
    return elapsed

def dns_comparison():
    result={}
    for name,server in [('Cloudflare','1.1.1.1'),('Google','8.8.8.8'),('Quad9','9.9.9.9')]:
        values=[]
        for host in ('example.com','example.org','example.net'):
            try:values.append(dns_probe(server,host))
            except (OSError,RuntimeError):pass
        result[name]=(statistics.median(values) if values else None,len(values))
    return result
