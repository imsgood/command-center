"""COMMAND CENTER / ASCENSION 4.0 Foundation Preview."""
import foundation_native as fn
import intelligence as ia
import release_tools as rt
import csv
import stat
import heapq
import uuid
import random
import tkinter.font as tkfont
import datetime
import json
import math
import os
import platform
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from collections import deque
from pathlib import Path
try:
    import psutil
except ImportError:
    print('Install the dependency: python -m pip install psutil')
    raise SystemExit(1)

WIN = platform.system() == 'Windows'
BASE = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'PCCommandCenterAscension'
BG='#000000'; SIDE='#050505'; CARD='#131313'; LINE='#292929'; TEXT='#f4f4f4'; MUTED='#a7a7a7'; CYAN='#8bdfff'; VIOLET='#b7a7ff'; GREEN='#7ff0bf'; AMBER='#ffd48a'; RED='#ff8fa1'
GIB=1024**3
ACCENTS={'Glacier': '#53ddf5', 'Amethyst': '#b39bff', 'Emerald': '#55dba4', 'Solar': '#ffcc78', 'Rose': '#ff8194'}
VERSION='4.0.0'
HUD_METRICS={'fps':'Live FPS','cpu':'CPU','gpu':'GPU','ram':'RAM','temp':'GPU temp','vram':'VRAM','ping':'Last ping avg'}
DEFAULT_GAMES=[{'name':'Fortnite','exe':'FortniteClient-Win64-Shipping.exe','profile':'Gaming','duration':30},{'name':'Roblox','exe':'RobloxPlayerBeta.exe','profile':'Gaming','duration':30},{'name':'Minecraft Bedrock','exe':'Minecraft.Windows.exe','profile':'Balanced','duration':30}]

def validated_game(name,exe,profile,duration):
    name=name.strip();exe=exe.strip()
    if not name or len(name)>60:raise ValueError('Enter a game name (1–60 characters).')
    if not re.fullmatch(r'[A-Za-z0-9_. -]{1,120}\.exe',exe,re.I):raise ValueError('Enter a process name ending in .exe, not a file path.')
    if profile not in ('Gaming','Balanced','Quiet') or duration not in (15,30,60,120):raise ValueError('Choose a valid profile and duration.')
    return dict(name=name,exe=exe,profile=profile,duration=duration)

def clamp_number(value,lo,hi,default):
    try:
        n=float(value);return min(hi,max(lo,n)) if math.isfinite(n) else default
    except (ValueError,TypeError):return default



def duration(seconds):
    seconds=max(0,int(seconds))
    days,seconds=divmod(seconds,86400)
    hours,seconds=divmod(seconds,3600)
    minutes,seconds=divmod(seconds,60)
    return (f'{days}d ' if days else '')+f'{hours:02}:{minutes:02}:{seconds:02}'


def summarize_session(rows):
    result={}
    for key in ('cpu','gpu','ram','gpu_temp','vram','clock'):
        values=[r[key] for r in rows if r.get(key) is not None]
        result[key]={'mean':sum(values)/len(values),'peak':max(values),'count':len(values)} if values else {'mean':None,'peak':None,'count':0}
    return result



def run_cmd(args, timeout=12):
    return subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=timeout, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0) if WIN else 0)


def ps(script, timeout=15):
    if not WIN: raise RuntimeError('Windows storage and route providers are unavailable on this OS.')
    r=run_cmd(['powershell.exe','-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "+script],timeout)
    if r.returncode: raise RuntimeError((r.stderr or r.stdout or 'PowerShell query failed').strip()[:500])
    return r.stdout.strip()


def gpu_query():
    exe=shutil.which('nvidia-smi')
    if not exe and WIN:
        p=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'NVIDIA Corporation'/'NVSMI'/'nvidia-smi.exe'
        if p.exists(): exe=str(p)
    if not exe: return None
    r=run_cmd([exe,'--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total','--format=csv,noheader,nounits'],5)
    if r.returncode or not r.stdout.strip(): return None
    row=next(csv.reader(r.stdout.splitlines(),skipinitialspace=True))
    if len(row)!=5: return None
    def num(x):
        try: return float(x)
        except ValueError: return None
    return dict(zip(('name','load','temp','used','total'),[row[0].strip()]+[num(x.strip()) for x in row[1:]]))


def disk_health():
    raw=ps("@{physical=@(Get-PhysicalDisk | ForEach-Object { [pscustomobject]@{name=$_.FriendlyName; media=[string]$_.MediaType; health=[string]$_.HealthStatus; status=(@($_.OperationalStatus | ForEach-Object { [string]$_ }) -join ', '); size=$_.Size} }); virtual=@(Get-VirtualDisk | ForEach-Object { [pscustomobject]@{name=$_.FriendlyName; health=[string]$_.HealthStatus; status=(@($_.OperationalStatus | ForEach-Object { [string]$_ }) -join ', '); resiliency=$_.ResiliencySettingName} })} | ConvertTo-Json -Depth 5 -Compress")
    return json.loads(raw)


def risk(d):
    h=str(d.get('health','')).lower(); s=str(d.get('status','')).lower()
    if h=='unhealthy' or any(x in s for x in ('failed','io error','i/o error','lost communication')): return 'CRITICAL'
    if h=='warning' or any(x in s for x in ('degraded','predictive','error')): return 'WARNING'
    if h=='healthy' and s in ('ok','online'): return 'HEALTHY (reported)'
    return 'UNKNOWN / CHECK'


def ping_once(host):
    args=['ping','-n','1','-w','1200',host] if WIN else ['ping','-c','1','-W','2',host]
    try:
        r=run_cmd(args,4)
        if r.returncode: return None
        m=re.search(r'time\s*([=<])\s*([\d.,]+)\s*ms',r.stdout,re.I)
        if not m: return None
        return .5 if m.group(1)=='<' else float(m.group(2).replace(',','.'))
    except (OSError,subprocess.TimeoutExpired,ValueError): return None


def stats(samples):
    good=[x for x in samples if x is not None]
    return {'avg':sum(good)/len(good) if good else None,'min':min(good) if good else None,'max':max(good) if good else None,'jitter':sum(abs(b-a) for a,b in zip(good,good[1:]))/(len(good)-1) if len(good)>1 else None,'loss':100*(len(samples)-len(good))/len(samples) if samples else None}


def rate(old,new,dt): return max(0,(new-old)/max(dt,.001))
def human_rate(n): return f'{n/1024**2:.2f} MiB/s' if n>=1024**2 else f'{n/1024:.1f} KiB/s'
def fmt(x,unit='',digits=0): return 'Unavailable' if x is None else f'{x:.{digits}f}{unit}'


def rounded_points(x1,y1,x2,y2,r=16):
    r=max(0,min(r,(x2-x1)/2,(y2-y1)/2))
    return [x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1]


class Starfield(tk.Canvas):
    """A layout container with real canvas stars in its exposed background."""
    def __init__(self,parent,count=100,speed=0.55,**kw):
        super().__init__(parent,bg=kw.pop('bg',BG),highlightthickness=0,bd=0,width=kw.pop('width',1),height=kw.pop('height',1),**kw)
        self.count=count; self.speed=speed; self.stars=[]; self.extent=(0,0)
        self.bind('<Configure>', self._regen)
        self.after(90,self.animate)
    def _regen(self,event=None):
        w=max(1,self.winfo_width()); h=max(1,self.winfo_height())
        if (w,h)==self.extent:return
        self.extent=(w,h); self.delete('star'); self.stars=[]
        density=getattr(self.winfo_toplevel(),'star_density',100)/100; n=int(min(self.count,max(3,int(w*h/2300)))*density)
        for _ in range(n):
            x=random.uniform(0,w); y=random.uniform(0,h); r=random.choice((.8,1,1,1.3)); shade=random.choice(('#888888','#aaaaaa','#dddddd','#ffffff'))
            item=self.create_oval(x-r,y-r,x+r,y+r,fill=shade,outline='',tags='star')
            self.stars.append([item,x,y,r,random.uniform(-.18,.18),random.uniform(.15,self.speed)])
    def animate(self):
        if self.winfo_viewable():
            enabled=getattr(self.winfo_toplevel(),'stars_enabled',True)
            self.itemconfigure('star',state='normal' if enabled else 'hidden')
            if enabled and not getattr(self.winfo_toplevel(),'reduce_motion',False):
                w,h=self.extent
                for star in self.stars:
                    item,x,y,r,dx,dy=star; motion=getattr(self.winfo_toplevel(),'star_motion',1); x=(x+dx*motion)%max(w,1); y=(y+dy*motion)%max(h,1); star[1:3]=[x,y]
                    self.coords(item,x-r,y-r,x+r,y+r)
        # Hidden pages no longer wake at animation speed.
        self.after(140 if self.winfo_viewable() and enabled and not getattr(self.winfo_toplevel(),'reduce_motion',False) else 750,self.animate)


def round_window(root):
    if not WIN:return
    try:
        import ctypes
        from ctypes import wintypes
        root.update_idletasks()
        user=ctypes.windll.user32; user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]; user.GetAncestor.restype=wintypes.HWND
        hwnd=user.GetAncestor(root.winfo_id(),2)
        dwm=ctypes.windll.dwmapi.DwmSetWindowAttribute
        dwm.argtypes=[wintypes.HWND,wintypes.DWORD,ctypes.c_void_p,wintypes.DWORD]; dwm.restype=ctypes.c_long
        for attr,value in [(33,2),(20,1)]:
            v=ctypes.c_int(value); dwm(hwnd,attr,ctypes.byref(v),ctypes.sizeof(v))
    except Exception: pass


def motion_allowed(widget):
    root=widget._root()
    return getattr(root,'profile','Balanced')!='Quiet' and not getattr(root,'game_mode_saved',None) and not getattr(root,'reduce_motion',False)


def blend(a,b,t):
    return '#'+''.join(f'{round(int(a[i:i+2],16)*(1-t)+int(b[i:i+2],16)*t):02x}' for i in (1,3,5))


def shape_popup(window,width,height):
    """Windows borderless popup clipping; the canvas is the cross-platform fallback."""
    if not WIN:return
    try:
        import ctypes as C
        from ctypes import wintypes as W
        u=C.windll.user32;g=C.windll.gdi32
        u.GetAncestor.argtypes=[W.HWND,W.UINT];u.GetAncestor.restype=W.HWND
        u.SetWindowRgn.argtypes=[W.HWND,W.HANDLE,W.BOOL];u.SetWindowRgn.restype=C.c_int
        g.CreateRoundRectRgn.argtypes=[C.c_int]*6;g.CreateRoundRectRgn.restype=W.HANDLE
        g.DeleteObject.argtypes=[W.HANDLE];g.DeleteObject.restype=W.BOOL
        hwnd=u.GetAncestor(window.winfo_id(),2);region=g.CreateRoundRectRgn(0,0,width+1,height+1,28,28)
        if region and not u.SetWindowRgn(hwnd,region,True):g.DeleteObject(region)
    except (OSError,AttributeError,tk.TclError):pass


def wheel_steps(e):
    if getattr(e,'num',None)==4:return -1
    if getattr(e,'num',None)==5:return 1
    delta=getattr(e,'delta',0)
    return -delta/(120 if WIN or abs(delta)>=120 else 1)


class SmoothScroll:
    """Pixel scroll with a short eased landing; no idle animation loop."""
    def __init__(self,canvas):
        self.canvas=canvas;self.job=None;self.target=None;canvas.configure(yscrollincrement=1)
        canvas.bind('<Destroy>',lambda e:self.cancel(),add='+')
    def cancel(self):
        if self.job:
            try:self.canvas.after_cancel(self.job)
            except tk.TclError:pass
        self.job=None;self.target=None
    def extent(self):
        c=self.canvas;region=c.tk.splitlist(c.cget('scrollregion'))
        total=max(1,float(region[3])-float(region[1])) if len(region)==4 else 1
        return total,max(0,total-c.winfo_height())
    def direct(self,*args):
        self.cancel();self.canvas.yview(*args)
    def wheel(self,steps):
        c=self.canvas;total,maximum=self.extent();current=c.yview()[0]*total
        target=max(0,min(maximum,(self.target if self.target is not None else current)+steps*92));self.cancel();self.target=target;t0=time.monotonic()
        def tick():
            self.job=None
            if not c.winfo_exists():return
            total,maximum=self.extent();goal=min(maximum,target);t=min(1,(time.monotonic()-t0)/.22) if motion_allowed(c) else 1
            pos=current+(goal-current)*(1-(1-t)**3);c.yview_moveto(max(0,min(maximum,pos))/total)
            if t<1 and maximum>0:self.job=c.after(16,tick)
            else:self.target=None
        tick()


class RoundedScrollbar(tk.Canvas):
    """Slim, keyboard-accessible thumb; dragging bypasses easing."""
    def __init__(self,parent,command):
        super().__init__(parent,bg=parent.cget('bg'),width=14,highlightthickness=0,bd=0,takefocus=1)
        self.command=command;self.first=0.;self.last=1.;self.drag=None;self.hot=False
        self.bind('<Configure>',lambda e:self.paint());self.bind('<Enter>',lambda e:self.hover(True));self.bind('<Leave>',lambda e:self.hover(False));self.bind('<FocusIn>',lambda e:self.paint());self.bind('<FocusOut>',lambda e:self.paint());self.bind('<Button-1>',self.press);self.bind('<B1-Motion>',self.move);self.bind('<ButtonRelease-1>',self.release)
        self.bind('<Up>',lambda e:self.key(-1));self.bind('<Down>',lambda e:self.key(1));self.bind('<Prior>',lambda e:self.key(-1,'pages'));self.bind('<Next>',lambda e:self.key(1,'pages'));self.bind('<Home>',lambda e:self.jump(0));self.bind('<End>',lambda e:self.jump(1))
    def set(self,first,last):self.first=float(first);self.last=float(last);self.paint()
    def geometry_thumb(self):
        track=max(1,self.winfo_height()-12);size=min(track,max(30,track*(self.last-self.first)));span=max(0,track-size);start=6+span*self.first/max(1e-8,1-(self.last-self.first));return start,size,span
    def paint(self):
        self.delete('all');h=self.winfo_height();x=self.winfo_width()/2
        if self.last-self.first>=.999 or h<16:return
        start,size,_=self.geometry_thumb();self.create_line(x,6,x,h-6,fill='#202020',width=4,capstyle='round');self.create_line(x,start+4,x,start+size-4,fill='#858585' if self.hot or self.drag is not None or self.focus_get() is self else '#545454',width=7,capstyle='round')
    def hover(self,on):self.hot=on;self.paint()
    def press(self,e):
        self.focus_set();start,size,span=self.geometry_thumb()
        if span<=0:return 'break'
        self.drag=e.y-start if start<=e.y<=start+size else size/2;self.move(e);return 'break'
    def move(self,e):
        if self.drag is None:return 'break'
        _,_,span=self.geometry_thumb()
        if span>0:self.command('moveto',max(0,min(1,(e.y-6-self.drag)/span))*(1-(self.last-self.first)))
        return 'break'
    def release(self,e):self.drag=None;self.paint();return 'break'
    def key(self,delta,unit='units'):self.command('scroll',delta*(40 if unit=='units' else 1),unit);return 'break'
    def jump(self,f):self.command('moveto',f);return 'break'


class FluidCombo(tk.Canvas):
    """Canvas selector with keyboard access and animated, scrollable popup."""
    def __init__(self,parent,values=(),state='readonly',width=24,font=None,textvariable=None,**kw):
        super().__init__(parent,bg=parent.cget('bg'),highlightthickness=0,bd=0,width=max(76,width*9+28),height=48,takefocus=1,cursor='hand2',**kw)
        self.items=tuple(map(str,values));self.mode=state;self.var=textvariable if textvariable is not None else tk.StringVar(master=self);self.font=font or ('Segoe UI',11);self.popup=None;self._animation=None;self.hot=False
        self.trace=self.var.trace_add('write',lambda *_:self.draw())
        self.bind('<Configure>',lambda e:self.draw());self.bind('<FocusIn>',lambda e:self.draw());self.bind('<FocusOut>',lambda e:self.draw());self.bind('<Enter>',lambda e:self.hover(True));self.bind('<Leave>',lambda e:self.hover(False));self.bind('<Button-1>',self.toggle);self.bind('<Return>',self.toggle);self.bind('<space>',self.toggle);self.bind('<Down>',self.toggle);self.bind('<Escape>',lambda e:self.dismiss());self.bind('<Unmap>',lambda e:self.dismiss(False));self.bind('<Destroy>',self.cleanup)
    def hover(self,on):self.hot=on;self.draw()
    def cleanup(self,e):
        if e.widget is self:
            self.dismiss(False)
            try:self.var.trace_remove('write',self.trace)
            except tk.TclError:pass
    def get(self):return self.var.get()
    def set(self,value):self.var.set(str(value))
    def current(self,index=None):
        if index is not None:self.set(self.items[index]);return
        return self.items.index(self.get()) if self.get() in self.items else -1
    def cget(self,key):
        if key=='values':return self.items
        if key=='state':return self.mode
        return super().cget(key)
    def config(self,cnf=None,**kw):
        if cnf:kw.update(cnf)
        if 'values' in kw:self.items=tuple(map(str,kw.pop('values')));self.dismiss(False)
        if 'state' in kw:self.mode=kw.pop('state');self.dismiss(False)
        if 'font' in kw:self.font=kw.pop('font')
        if kw:super().config(**kw)
        self.draw()
    configure=config
    def draw(self):
        if not self.winfo_exists():return
        self.delete('all');w=max(2,self.winfo_width());h=max(2,self.winfo_height());active=self.mode!='disabled';accent=ACCENTS.get(getattr(self.winfo_toplevel(),'accent_name','Glacier'),GREEN)
        self.create_polygon(rounded_points(1,1,w-2,h-2,15),smooth=True,fill='#202522' if self.hot and active else '#171717',outline=accent if active and (self.popup or self.focus_get()==self) else '#383838')
        text=self.get() or 'Choose an option';f=tkfont.Font(root=self,font=self.font);limit=max(10,w-49)
        if f.measure(text)>limit:
            while len(text)>1 and f.measure(text+'…')>limit:text=text[:-1]
            text+='…'
        self.create_text(15,h/2,text=text,anchor='w',font=self.font,fill=TEXT if active else MUTED)
        cy=h/2;dy=-1 if self.popup and not getattr(self,'_closing',False) else 1;self.create_line(w-27,cy-3*dy,w-21,cy+3*dy,w-15,cy-3*dy,fill=MUTED,width=2,capstyle='round',joinstyle='round')
    def toggle(self,event=None):
        if self.popup:self.dismiss();return 'break'
        if self.mode=='disabled' or not self.items:return 'break'
        # In-window overlay: no native popup, forced focus, window region or input grab.
        root=self.winfo_toplevel();previous=getattr(root,'_fluid_open',None)
        if previous and previous is not self:previous.dismiss(False)
        root.update_idletasks();rw=root.winfo_width();rh=root.winfo_height()
        if rw<100 or rh<100:return 'break'
        self._row=40;self._pad=9
        x0=self.winfo_rootx()-root.winfo_rootx();y0=self.winfo_rooty()-root.winfo_rooty()
        below=y0+self.winfo_height()+4;above=y0-4
        space_down=rh-below-6;space_up=above-6
        self._direction=1 if space_down>=min(7,len(self.items))*self._row+18 or space_down>=space_up else -1
        space=max(space_down,space_up);self._visible=min(7,len(self.items),max(1,int((space-18)//40)))
        height=self._visible*self._row+18
        f=tkfont.Font(root=self,font=self.font);width=min(rw-12,max(220,min(600,max(f.measure(item) for item in self.items)+72)))
        x=max(6,min(x0,rw-width-6));y=max(6,min(below if self._direction==1 else above-height,rh-height-6))
        p=tk.Frame(root,bg='#171717',bd=0,highlightthickness=0);self.popup=p;root._fluid_open=self;self._closing=False;self._popup_root=root;self._root_hooks=[]
        self._geom=(width,height,x,y);self._index=max(0,self.current());self._hover=-1;self._offset=float(max(0,min(self._index,len(self.items)-self._visible)));self._wheel_target=self._offset;self._wheel_job=None
        c=tk.Canvas(p,bg='#171717',highlightthickness=0,bd=0,takefocus=1);c.pack(fill='both',expand=True);self._menu=c
        c.bind('<Motion>',self.menu_motion);c.bind('<Leave>',lambda e:self.menu_leave());c.bind('<Button-1>',self.menu_click)
        for key in ('Up','Down','Home','End','Prior','Next'):c.bind('<'+key+'>',self.menu_key)
        c.bind('<Return>',lambda e:self.choose(self._index));c.bind('<space>',lambda e:self.choose(self._index));c.bind('<Escape>',lambda e:self.dismiss());c.bind('<Tab>',lambda e:self.dismiss(False));c.bind('<Shift-Tab>',lambda e:self.dismiss(False))
        for sequence in ('<MouseWheel>','<Button-4>','<Button-5>'):c.bind(sequence,self.menu_wheel)
        def outside(e):
            w=e.widget
            while w is not None:
                if w is p or w is self:return
                w=getattr(w,'master',None)
            self.dismiss(False)
        def resized(e):
            if e.widget is root:self.dismiss(False)
        for seq,callback in (('<ButtonPress-1>',outside),('<MouseWheel>',outside),('<Button-4>',outside),('<Button-5>',outside),('<Configure>',resized),('<Escape>',lambda e:self.dismiss(False))):
            self._root_hooks.append((seq,root.bind(seq,callback,add='+')))
        p.place(x=x,y=y,width=width,height=height);p.lift();self.paint_menu();c.focus_set();self.draw();self.animate_popup(True);return 'break'
    def paint_menu(self):
        c=self._menu;w,h,_,_=self._geom;accent=ACCENTS.get(getattr(self._root(),'accent_name','Glacier'),GREEN);c.delete('all');c.create_polygon(rounded_points(1,1,w-2,h-2,16),smooth=True,fill='#191919',outline='#424242')
        scroll=len(self.items)>self._visible;right=w-(17 if scroll else 8);font=tkfont.Font(root=self,font=self.font)
        first=int(self._offset);fraction=self._offset-first
        # Round rows; draw only visible options. Top and bottom masks keep the frame clean.
        for i in range(first,min(len(self.items),first+self._visible+1)):
            top=self._pad+(i-first-fraction)*self._row;bottom=top+self._row
            if bottom<=self._pad or top>=h-self._pad:continue
            y1=max(self._pad,top+2);y2=min(h-self._pad,bottom-2)
            if y2>y1 and (i==self._index or i==self._hover or self.items[i]==self.get()):
                c.create_polygon(rounded_points(8,y1,right,y2,10),smooth=True,fill=blend('#202020',accent,.16) if i==self._index or self.items[i]==self.get() else '#303030',outline=accent if i==self._index else '')
            mid=top+self._row/2
            if not self._pad+font.metrics('linespace')/2<=mid<=h-self._pad-font.metrics('linespace')/2:continue
            label=self.items[i];limit=max(12,right-52)
            if font.measure(label)>limit:
                while len(label)>1 and font.measure(label+'…')>limit:label=label[:-1]
                label+='…'
            c.create_text(20,mid,text=label,font=self.font,fill=TEXT,anchor='w')
            if self.items[i]==self.get():c.create_line(right-24,mid,right-19,mid+5,right-11,mid-5,fill=accent,width=2,capstyle='round',joinstyle='round')
        if scroll:
            track=h-2*self._pad;thumb=max(24,track*self._visible/len(self.items));pos=self._pad+(track-thumb)*self._offset/(len(self.items)-self._visible)
            c.create_line(w-9,self._pad+3,w-9,h-self._pad-3,fill='#292929',width=4,capstyle='round');c.create_line(w-9,pos+3,w-9,pos+thumb-3,fill='#696969',width=5,capstyle='round')
    def menu_hit(self,e):
        w,h,_,_=self._geom
        if not (8<=e.x<w-17 and self._pad<=e.y<h-self._pad):return -1
        i=int(self._offset+(e.y-self._pad)/self._row);return i if i<len(self.items) else -1
    def menu_motion(self,e):
        i=self.menu_hit(e)
        if i!=self._hover:self._hover=i;self.paint_menu()
    def menu_leave(self):
        self._hover=-1
        if self.popup and not self._closing:self.paint_menu()
    def menu_click(self,e):
        if self._closing:return 'break'
        w,h,_,_=self._geom
        if not (0<=e.x<w and 0<=e.y<h):self.dismiss();return 'break'
        if e.x>=w-17 and len(self.items)>self._visible:
            self.menu_scroll((e.y-self._pad)/max(1,h-2*self._pad)*(len(self.items)-self._visible),absolute=True);return 'break'
        i=self.menu_hit(e)
        if i>=0:self.choose(i)
        return 'break'
    def menu_key(self,e):
        if self._closing:return 'break'
        key=e.keysym;last=len(self.items)-1
        self._index=0 if key=='Home' else last if key=='End' else max(0,min(last,self._index+{'Up':-1,'Down':1,'Prior':-self._visible,'Next':self._visible}[key]))
        self.menu_scroll(min(self._index,max(self._index-self._visible+1,self._offset)),absolute=True);self.paint_menu();return 'break'
    def menu_wheel(self,e):
        if not self._closing:self.menu_scroll(wheel_steps(e)*2)
        return 'break'
    def menu_scroll(self,delta,absolute=False):
        target=delta if absolute else self._wheel_target+delta;self._wheel_target=max(0,min(len(self.items)-self._visible,target))
        if self._wheel_job:
            self.after_cancel(self._wheel_job);self._wheel_job=None
        start=self._offset;t0=time.monotonic()
        def tick():
            self._wheel_job=None
            if not self.popup or self._closing:return
            t=min(1,(time.monotonic()-t0)/.16) if motion_allowed(self) else 1
            self._offset=start+(self._wheel_target-start)*(1-(1-t)**3);self.paint_menu()
            if t<1:self._wheel_job=self.after(16,tick)
        tick()
    def choose(self,index):
        if not self.popup or self._closing:return 'break'
        value=self.items[index];self.dismiss(False);self.set(value);self.event_generate('<<ComboboxSelected>>',when='tail');return 'break'
    def animate_popup(self,opening):
        # Animate a short slide only; selection and dismissal always unblock immediately.
        p=self.popup
        if not p:return
        if not opening:self.dismiss(False);return
        if not motion_allowed(self):return
        width,height,x,y=self._geom;start=time.monotonic()
        def tick():
            self._animation=None
            if self.popup is not p:return
            t=min(1,(time.monotonic()-start)/.16);shift=round(self._direction*7*(1-t)**3)
            p.place_configure(y=max(0,y-shift))
            if t<1:self._animation=self.after(16,tick)
        tick()
    def dismiss(self,animate=True):
        p=self.popup
        if not p:return 'break'
        self.popup=None;root=self._popup_root
        if getattr(root,'_fluid_open',None) is self:root._fluid_open=None
        for seq,ident in self._root_hooks:
            try:root.unbind(seq,ident)
            except tk.TclError:pass
        self._root_hooks=[]
        for name in ('_animation','_wheel_job'):
            job=getattr(self,name,None)
            if job:
                try:self.after_cancel(job)
                except tk.TclError:pass
                setattr(self,name,None)
        try:
            restore=root.focus_get() is getattr(self,'_menu',None);p.destroy()
            if restore and self.winfo_viewable():self.focus_set()
        except tk.TclError:pass
        try:self.draw()
        except tk.TclError:pass
        return 'break'


class EditableProcess(tk.Frame):
    def __init__(self,parent):
        super().__init__(parent,bg=BG);self.var=tk.StringVar(master=self)
        self.entry=tk.Entry(self,textvariable=self.var,bg='#171717',fg=TEXT,insertbackground=TEXT,relief='flat',font=('Segoe UI',11),highlightthickness=1,highlightbackground=LINE);self.entry.pack(side='left',fill='both',expand=True,ipady=6)
        self.selector=FluidCombo(self,values=['FortniteClient-Win64-Shipping.exe','RobloxPlayerBeta.exe','Minecraft.Windows.exe'],width=9);self.selector.set('Games');self.selector.pack(side='right',padx=(5,0));self.selector.bind('<<ComboboxSelected>>',lambda e:self.set(self.selector.get()))
    def get(self):return self.var.get()
    def set(self,value):self.var.set(value);self.selector.set('Games')


class RoundButton(tk.Canvas):
    def __init__(self,parent,text,command,primary=False,width=0):
        self.font=tkfont.Font(family='Segoe UI',size=12,weight='bold')
        super().__init__(parent,bg=parent.cget('bg'),highlightthickness=0,bd=0,height=48,width=max(110,width,self.font.measure(text)+36),cursor='hand2',takefocus=1)
        self.command=command; self.primary=primary; self.enabled=True; self._text=text; self.cc_primary=primary
        self.fill=ACCENTS['Glacier'] if primary else '#151515'; self.fg=BG if primary else TEXT; self.hover=False; self.hover_level=0.; self.press_level=0.; self.anim=None
        self.bind('<Configure>',lambda e:self.draw()); self.bind('<Enter>',lambda e:self.set_hover(True)); self.bind('<Leave>',lambda e:self.set_hover(False)); self.bind('<ButtonPress-1>',self.press); self.bind('<ButtonRelease-1>',self.release); self.bind('<Return>',self.click); self.bind('<space>',self.click); self.bind('<FocusIn>',lambda e:self.draw()); self.bind('<FocusOut>',lambda e:self.draw())
    def click(self,event=None):
        if self.enabled and (event is None or event.type!=tk.EventType.ButtonRelease or (0<=event.x<self.winfo_width() and 0<=event.y<self.winfo_height())):self.command()
    def press(self,event):
        if self.enabled:self.press_level=1.;self.draw()
    def release(self,event):
        self.press_level=0.;self.draw();self.click(event)
    def set_hover(self,on):
        self.hover=on
        if self.anim:
            try:self.after_cancel(self.anim)
            except tk.TclError:pass
        target=float(on);start=self.hover_level;ts=time.monotonic()
        def step():
            t=min(1,(time.monotonic()-ts)/.14) if motion_allowed(self) else 1
            self.hover_level=start+(target-start)*(1-(1-t)**3);self.draw();self.anim=self.after(16,step) if t<1 else None
        step()
    def draw(self):
        self.delete('all'); w=max(2,self.winfo_width()); h=max(2,self.winfo_height())
        fill=blend(self.fill,'#ffffff' if self.primary else '#363636',self.hover_level*.32) if self.enabled else '#0e0e0e'
        inset=1+2*self.press_level;self.create_polygon(rounded_points(inset,inset,w-inset-1,h-inset-1,16),smooth=True,fill=fill,outline=TEXT if self.focus_get()==self else blend(LINE,'#555555',self.hover_level),width=1)
        self.create_text(w/2,h/2,text=self._text,fill=self.fg if self.enabled else MUTED,font=self.font)
    def config(self, **kw):
        if 'text' in kw:
            self._text=kw.pop('text'); kw['width']=max(110,self.font.measure(self._text)+32)
        if 'state' in kw:self.enabled=(kw.pop('state')!='disabled')
        if 'bg' in kw:self.fill=kw.pop('bg')
        if 'fg' in kw:self.fg=kw.pop('fg')
        super().config(**kw); self.draw()
    configure=config


class Card(tk.Canvas):
    def __init__(self,parent,title,accent=CYAN):
        super().__init__(parent,bg=parent.cget('bg') if 'bg' in parent.keys() else BG,highlightthickness=0,bd=0,height=158,width=1)
        self.accent=accent; self.percent=None; self.title=title
        self.inner=tk.Frame(self,bg=CARD)
        self.win=self.create_window(0,0,anchor='nw',window=self.inner)
        tk.Label(self.inner,text=title,bg=CARD,fg=MUTED,font=('Segoe UI',10,'bold')).pack(anchor='w')
        self.value=tk.Label(self.inner,text='—',bg=CARD,fg=accent,font=('Segoe UI',22,'bold')); self.value.pack(anchor='w',pady=(5,0))
        self.detail=tk.Label(self.inner,text='',bg=CARD,fg=MUTED,font=('Segoe UI',10),anchor='w',justify='left',wraplength=155); self.detail.pack(fill='x',anchor='w')
        self.bar=tk.Canvas(self.inner,height=6,bg=CARD,highlightthickness=0,bd=0); self.bar.pack(fill='x',pady=(12,0))
        self.bind('<Configure>',lambda e:self.paint()); self.bar.bind('<Configure>',lambda e:self.paint_bar())
    def set(self,val,detail='',pct=None):
        self.value.config(text=val); self.detail.config(text=detail); self.percent=pct; self.paint()
    def paint(self):
        self.delete('panel')
        w=max(1,self.winfo_width()); h=max(1,self.winfo_height())
        self.create_polygon(rounded_points(1,1,w-2,h-2,26), smooth=True, fill=CARD, outline=LINE, width=1, tags='panel')
        # tiny stars
        for sx,sy,sz in (((18,16,1.2),(w-28,20,1),(w-40,h-24,1),(26,h-28,1.5)) if getattr(self.winfo_toplevel(),'stars_enabled',True) else ()):
            self.create_oval(sx-sz,sy-sz,sx+sz,sy+sz,fill='#f8f8f8',outline='',tags='panel')
        self.coords(self.win,18,12); self.itemconfigure(self.win,width=max(60,w-36),height=max(60,h-24)); self.detail.config(wraplength=max(60,w-35)); self.tag_lower('panel'); self.paint_bar()
    def paint_bar(self):
        self.bar.delete('all'); bw=max(40,self.bar.winfo_width()); self.bar.create_rectangle(0,0,bw,5,fill=LINE,width=0)
        if self.percent is not None:
            self.bar.create_rectangle(0,0,bw*max(0,min(100,self.percent))/100,5,fill=self.accent,width=0)


class Graph(tk.Canvas):
    def __init__(self,parent,series,colors,limit=100):
        super().__init__(parent,bg=BG,highlightthickness=0,bd=0,height=190)
        self.series=series; self.colors=colors; self.limit=limit; self.bind('<Configure>',lambda e:self.paint())
    def paint(self):
        self.delete('all'); w=self.winfo_width(); h=self.winfo_height()
        self.create_polygon(rounded_points(1,1,w-2,h-2,26), smooth=True, fill=CARD, outline=LINE, width=1)
        # star accents
        for sx,sy,sz in (((20,18,1),(w-26,18,1.3),(w-40,36,0.9),(30,h-22,1.1),(w-62,h-30,0.8)) if getattr(self.winfo_toplevel(),'stars_enabled',True) else ()):
            self.create_oval(sx-sz,sy-sz,sx+sz,sy+sz,fill='#ffffff',outline='')
        x0=42; x1=max(x0+1,w-12); y0=12; y1=max(y0+1,h-19)
        for i in range(5):
            y=y0+(y1-y0)*i/4; self.create_line(x0,y,x1,y,fill=LINE); self.create_text(x0-7,y,text=f'{self.limit*(4-i)/4:g}',anchor='e',fill=MUTED,font=('Segoe UI',8))
        for values,color in zip(self.series,self.colors):
            pts=[]; n=max(1,values.maxlen-1)
            for j,v in enumerate(values):
                x=x1-(len(values)-1-j)*(x1-x0)/n
                if v is None:
                    if len(pts)>=4:self.create_line(*pts,fill=color,width=2)
                    pts=[]; continue
                y=y1-(y1-y0)*max(0,min(self.limit,v))/self.limit; pts.extend((x,y))
            if len(pts)>=4:self.create_line(*pts,fill=color,width=2)
            elif len(pts)==2:self.create_oval(pts[0]-2,pts[1]-2,pts[0]+2,pts[1]+2,fill=color,outline='')
        self.create_text(x1,h-7,text='latest',anchor='e',fill=MUTED,font=('Segoe UI',8))


def frame_summary(values):
    xs=[v for v in values if math.isfinite(v) and v>0]
    if not xs:return None
    ordered=sorted(xs); n=len(xs); worst=ordered[-max(1,math.ceil(n*.01)):]
    def percentile(p):
        index=(n-1)*p; lo=int(index); hi=min(n-1,lo+1); return ordered[lo]+(ordered[hi]-ordered[lo])*(index-lo)
    return {'fps':1000/(sum(xs)/n),'low':1000/(sum(worst)/len(worst)),'p99':percentile(.99),'median':percentile(.5),'count':n,'seconds':sum(xs)/1000,'slow':sum(v>16.667 for v in xs)/n*100}


def read_frames(path):
    groups={}; total=0
    if Path(path).stat().st_size>200*1024**2:raise ValueError('Capture exceeds 200 MiB. Export a shorter capture.')
    with open(path,encoding='utf-8-sig',newline='') as file:
        reader=csv.DictReader(file); names={n.strip().lower():n for n in reader.fieldnames or []}
        metric=names.get('msbetweenpresents')
        if not metric:raise ValueError('Need a PresentMon CSV with MsBetweenPresents (legacy/v1 metrics).')
        for row in reader:
            try:v=float(row[metric]); valid=math.isfinite(v) and v>0
            except (ValueError,TypeError,KeyError):continue
            if not valid:continue
            key=' | '.join(str(row.get(names.get(k,''),'') or '?') for k in ('application','processid','swapchainaddress'))
            groups.setdefault(key,[]).append(v); total+=1
            if total>1000000:raise ValueError('Capture exceeds one million intervals. Export a shorter capture.')
    if not groups:raise ValueError('No valid frame intervals in capture.')
    return dict(sorted(groups.items(),key=lambda item:len(item[1]),reverse=True))


# Storage scanning: metadata only; never follow junctions, symlinks or mount points.
def safe_scan_path(path):
    p=Path(os.path.abspath(path))
    if WIN and p.drive.casefold()!=os.environ.get('SystemDrive','C:').casefold():
        raise ValueError('Only the Windows system drive is allowed in this release.')
    if p==Path(p.anchor):raise ValueError('Choose a specific folder, not a whole drive.')
    if any(part.casefold()=='corex' for part in p.parts):raise ValueError('COREX is excluded.')
    for part in [*reversed(p.parents),p]:
        st=part.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400:raise ValueError('Junctions and symbolic links are excluded.')
    if not p.is_dir():raise ValueError('Choose a folder.')
    return p


def scan_folder(path,cancel,progress=lambda x:None,max_entries=200000,max_seconds=40):
    root=safe_scan_path(path); device=root.stat().st_dev; start=time.monotonic(); stack=[root]; files=[]; folders={}; total=0; count=0; skipped=0; entries=0; partial=False
    while stack and not partial:
        directory=stack.pop()
        try:
            with os.scandir(directory) as iterator:
                for item in iterator:
                    if cancel.is_set() or entries>=max_entries or time.monotonic()-start>=max_seconds:
                        partial=True; break
                    entries+=1
                    try:
                        st=item.stat(follow_symlinks=False)
                        if st.st_dev!=device or stat.S_ISLNK(st.st_mode) or getattr(st,'st_file_attributes',0)&0x400 or item.name.casefold()=='corex':skipped+=1;continue
                        if stat.S_ISDIR(st.st_mode):stack.append(Path(item.path));continue
                        if not stat.S_ISREG(st.st_mode):continue
                        size=st.st_size; total+=size; count+=1; relative=Path(item.path).relative_to(root); key=relative.parts[0] if len(relative.parts)>1 else '(files in selected folder)'; folders[key]=folders.get(key,0)+size
                        entry=(size,item.path)
                        if len(files)<100:heapq.heappush(files,entry)
                        elif entry>files[0]:heapq.heapreplace(files,entry)
                    except OSError:skipped+=1
                    if entries%2000==0:progress((count,total,skipped))
        except OSError:skipped+=1
    return {'root':str(root),'files':sorted(files,reverse=True),'folders':sorted(((v,k) for k,v in folders.items()),reverse=True)[:100],'count':count,'bytes':total,'skipped':skipped,'partial':partial,'seconds':time.monotonic()-start}


GUID_RE=re.compile(r'\b[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}\b')
POWER_BACKUP=BASE/'power_restore.json'

def power_command(*args):
    if not WIN:raise RuntimeError('Windows power plans are unavailable on this OS.')
    exe=Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'powercfg.exe'
    result=run_cmd([str(exe),*args],10)
    if result.returncode:raise RuntimeError((result.stderr or result.stdout or 'Power plan command failed.').strip()[:350])
    return result.stdout

def active_power():
    match=GUID_RE.search(power_command('/getactivescheme'))
    if not match:raise RuntimeError('Unable to identify active power plan.')
    return match.group().lower()

def parse_power(text):
    plans={}
    for line in text.splitlines():
        m=GUID_RE.search(line)
        if m:plans[m.group().lower()]=line[m.end():].strip().rstrip('*').strip().strip('()') or m.group()
    return plans

def power_state():return active_power(),parse_power(power_command('/list'))

def set_power(target,restore=False):
    current,plans=power_state()
    if restore:
        if not POWER_BACKUP.exists():raise ValueError('No saved restore point.')
        saved=json.loads(POWER_BACKUP.read_text()); target=saved['original']
    if target not in plans:raise ValueError('The requested plan is not installed.')
    if not restore and current==target:return current,plans
    if not restore and not POWER_BACKUP.exists():
        BASE.mkdir(parents=True,exist_ok=True); tmp=POWER_BACKUP.with_suffix('.tmp'); tmp.write_text(json.dumps({'original':current})); os.replace(tmp,POWER_BACKUP)
    power_command('/setactive',target)
    if active_power()!=target:raise RuntimeError('Windows did not confirm the requested power plan; restore point retained.')
    if restore:POWER_BACKUP.unlink()
    return target,plans


def capture_args(exe,process,seconds,output,session):
    if not re.fullmatch(r'[A-Za-z0-9_. -]{1,120}\.exe',process,re.I):raise ValueError('Enter the exact game executable name, ending in .exe.')
    if seconds not in (15,30,60,120):raise ValueError('Select a supported capture duration.')
    return [str(exe),'--process_name',process,'--delay','5','--timed',str(seconds),'--terminate_after_timed','--v1_metrics','--no_console_stats','--no_track_input','--session_name',session,'--output_file',str(output)]


class LiveFrameReader:
    def __init__(self):self.header=None;self.groups={}
    def consume(self,line,now):
        try:row=next(csv.reader([line]))
        except (csv.Error,StopIteration):return
        names=[v.strip().lower() for v in row]
        if 'msbetweenpresents' in names:self.header={n:i for i,n in enumerate(names)};return
        if not self.header:return
        try:
            v=float(row[self.header['msbetweenpresents']]);key=tuple(row[self.header[n]] for n in ('application','processid','swapchainaddress'))
            if math.isfinite(v) and v>0:
                if key not in self.groups and len(self.groups)>=64:return
                self.groups.setdefault(key,deque(maxlen=2000)).append((now,v))
        except (ValueError,IndexError,KeyError):pass
    def fps(self,now):
        windows=[[v for t,v in q if now-t<=2] for q in self.groups.values()]
        vals=max(windows,key=len,default=[])
        return 1000*len(vals)/sum(vals) if len(vals)>=2 else None


def capture_frames(exe,process,seconds,live=lambda v:None):
    if not WIN:raise RuntimeError('PresentMon capture is Windows-only.')
    exe=Path(exe)
    if not exe.is_file() or exe.suffix.lower()!='.exe':raise ValueError('Select the official PresentMon console executable.')
    BASE.mkdir(parents=True,exist_ok=True);folder=BASE/'captures';folder.mkdir(exist_ok=True)
    token=uuid.uuid4().hex[:12];output=folder/f'capture_{time.strftime("%Y%m%d_%H%M%S")}_{token}.csv';session='CommandCenter_'+token
    args=capture_args(exe,process,seconds,output,session)[:-2]+['--output_stdout'];errfile=output.with_suffix('.log');reader=LiveFrameReader();deadline=time.monotonic()+seconds+35;pending=b''
    with output.open('wb') as dest,errfile.open('wb') as err:
        proc=subprocess.Popen(args,stdout=dest,stderr=err,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            with output.open('rb') as stream:
                while proc.poll() is None:
                    now=time.monotonic()
                    if now>deadline:raise TimeoutError('Capture timed out.')
                    chunk=stream.read(1024*1024);pending+=chunk
                    lines=pending.split(b'\n');pending=lines.pop()
                    for line in lines:reader.consume(line.decode('utf-8-sig',errors='replace').strip(),now)
                    if chunk:live(reader.fps(now))
                    time.sleep(.4)
        except BaseException:
            proc.kill();proc.wait()
            try:run_cmd([str(exe),'--session_name',session,'--terminate_existing_session'],8)
            except Exception:pass
            raise
    if proc.returncode:raise RuntimeError('PresentMon failed. Check console version, process and ETW permissions. '+errfile.read_text(errors='replace')[-400:])
    return {'groups':read_frames(output),'path':str(output)}



def diagnostic_findings(hist, snap, health, net=None):
    """Heuristics, not a benchmark or a definitive bottleneck diagnosis."""
    out=[]
    def add(level,title,detail):out.append((level,title,detail))
    def recent(v):return [x for x in list(v)[-15:] if isinstance(x,(int,float)) and math.isfinite(x)]
    cpu,gpu,ram=map(recent,hist)
    def sustained(v,t):return len(v)>=8 and sum(x>=t for x in v)/len(v)>=.8
    if sustained(cpu,90) and len(gpu)>=8 and sum(gpu)/len(gpu)<80:
        add('CHECK','Possible CPU limit','CPU was at least 90% in most recent samples while GPU load was lower. Verify in a game benchmark; caps, engine limits and background tasks can look similar.')
    elif sustained(gpu,95):add('CHECK','High GPU utilization','GPU load was at least 95% in most recent samples. This can be normal during uncapped gaming; compare frame times at different graphics settings.')
    if sustained(ram,85):add('CHECK','Memory pressure','RAM usage stayed above 85%. Check memory consumers and paging before assuming an upgrade is needed.')
    g=snap.get('gpu') or {}; temp=g.get('temp')
    if isinstance(temp,(int,float)) and temp>=85:add('CHECK','High GPU temperature','Latest GPU reading is at least 85 °C. Check cooling and your GPU manufacturer’s limits; this alone does not establish throttling.')
    if isinstance(g.get('used'),(int,float)) and isinstance(g.get('total'),(int,float)) and g['total']>0 and g['used']/g['total']>=.95:add('CHECK','VRAM nearly full','Latest reported VRAM allocation is at least 95%. Allocation alone does not prove stuttering.')
    disk=snap.get('system_drive') or {}
    if isinstance(disk.get('free_gib'),(int,float)) and disk['free_gib']<20:add('CHECK','Low system drive space','Less than 20 GiB free. Review Storage Analyzer; no files are automatically removed.')
    if health is None:add('UNKNOWN','Drive health unverified','Windows storage health data is missing. Do not assume all disks are healthy.')
    else:
        for d in health.get('physical',[]):
            status=risk(d)
            if status=='CRITICAL':add('URGENT','Physical drive fault',str(d.get('name','Drive'))+' reports a fault. Avoid writes and prioritize backups.')
            elif status!='HEALTHY (reported)':add('CHECK','Drive status needs review',str(d.get('name','Drive'))+': '+status)
        if not health.get('physical'):add('UNKNOWN','No physical drive data','The provider returned no physical drives.')
    if net and len(net)>=10:
        z=stats(net)
        if z['loss']>=10:add('CHECK','Public ping missing replies',f"{z['loss']:.0f}% of recent public probes had no measured reply. ICMP filtering is possible; compare gateway and public results.")
        if z['jitter'] is not None and z['jitter']>=15:add('CHECK','Variable latency','Average variation between adjacent public replies is at least 15 ms. Compare idle and loaded tests.')
    if len(cpu)<8:add('UNKNOWN','More samples needed','Collect at least eight telemetry samples before interpreting sustained CPU load.')
    if len(gpu)<8:add('UNKNOWN','GPU evidence incomplete','NVIDIA readings are missing or insufficient for a sustained-load assessment.')
    if not out:add('INFO','No threshold triggered','Recent samples did not trigger these checks. This is not a guarantee of good performance or hardware health.')
    return out


def model_catalog(data):
    result=[]
    for item in data.get('models',[]) if isinstance(data,dict) else []:
        if not isinstance(item,dict):continue
        name=item.get('name') or item.get('model');size=item.get('size',0)
        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,120}',name) or 'cloud' in name.lower() or item.get('remote_model') or item.get('remote_host'):continue
        if not isinstance(size,(int,float)) or size<=0:continue
        result.append((name,size))
    return sorted(set(result),key=lambda x:(x[1],x[0]))


def discover_models():
    import http.client
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=5)
    try:
        conn.request('GET','/api/tags');r=conn.getresponse()
        if r.status!=200:raise RuntimeError(f'Ollama returned HTTP {r.status}')
        return model_catalog(json.loads(r.read(2*1024*1024)))
    finally:conn.close()


def cpu_consumers():
    procs=[]
    for p in psutil.process_iter(['pid','name']):
        try:p.cpu_percent(None);procs.append(p)
        except (psutil.Error,OSError):pass
    time.sleep(1.0);rows=[]
    for p in procs:
        try:rows.append((p.pid,p.info.get('name') or '?',p.cpu_percent(None)/max(1,psutil.cpu_count() or 1),p.memory_info().rss/1024**2))
        except (psutil.Error,OSError):pass
    return sorted(rows,key=lambda x:x[2],reverse=True)[:12]


def adapter_inventory():
    if not WIN:raise RuntimeError('Adapter driver settings require Windows.')
    script="""$a=@(Get-NetAdapter | Select-Object Name,InterfaceDescription,Status,LinkSpeed,ifIndex,@{n="Guid";e={[string]$_.InterfaceGuid}},HardwareInterface); $p=@(Get-NetAdapterAdvancedProperty -Name '*' -ErrorAction SilentlyContinue | Select-Object Name,DisplayName,DisplayValue,RegistryKeyword,RegistryValue); $d=@(Get-DnsClientServerAddress -AddressFamily IPv4 | Select-Object InterfaceAlias,ServerAddresses); @{adapters=$a;properties=$p;dns=$d} | ConvertTo-Json -Depth 5 -Compress"""
    return json.loads(ps(script,25))


def interrupt_property(guid, target=None, expected=None):
    # Only a physical adapter and exact standardized NDIS keyword, never wildcards in writes.
    if not WIN:raise RuntimeError('Windows only.')
    guid=str(uuid.UUID(str(guid).strip('{}')))
    if target is not None and (target not in ('0','1') or expected not in ('0','1')):raise ValueError('Unsupported setting value.')
    script="""$a=@(Get-NetAdapter -Physical | Where-Object { [guid]$_.InterfaceGuid -eq [guid]'GUID' }); if($a.Count -ne 1){throw 'Physical adapter not found.'}; $p=@(Get-NetAdapterAdvancedProperty -Name '*' -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $a[0].Name -and $_.RegistryKeyword -eq '*InterruptModeration' }); if($p.Count -ne 1){throw 'Standard Interrupt Moderation property unavailable.'}; $v=@($p[0].RegistryValue); if($v.Count -ne 1 -or $v[0] -notin @('0','1')){throw 'Unsupported driver value.'}; """.replace('GUID',guid)
    if target is not None:
        script+=f"if([string]$v[0] -ne '{expected}'){{throw 'Adapter setting changed since it was read; refresh and review.'}}; Set-NetAdapterAdvancedProperty -InputObject $p[0] -RegistryValue '{target}' -Confirm:$false; "
        script+="""$p=@(Get-NetAdapterAdvancedProperty -Name '*' -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $a[0].Name -and $_.RegistryKeyword -eq '*InterruptModeration' }); if($p.Count -ne 1){throw 'Could not verify setting; use restore if needed.'}; $v=@($p[0].RegistryValue); """
    script+="@{name=$a[0].Name; value=[string]$v[0]} | ConvertTo-Json -Compress"
    result=json.loads(ps(script,35));value=result.get('value')
    if value not in ('0','1') or (target is not None and value!=target):raise RuntimeError('Driver setting could not be verified; saved original retained.')
    return result


def moderation_backup():return BASE/'interrupt_moderation_backup.json'


def change_moderation(guid=None,restore=False):
    path=moderation_backup()
    if restore:
        record=json.loads(path.read_text(encoding='utf-8'));guid=str(uuid.UUID(record['guid']));original=record['original']
        if original not in ('0','1'):raise ValueError('Invalid backup value.')
        now=interrupt_property(guid)
        if now['value']!=original:interrupt_property(guid,original,now['value'])
        path.unlink();return 'Original interrupt moderation value restored.'
    if path.exists():raise RuntimeError('Restore the previous adapter experiment before starting another.')
    guid=str(uuid.UUID(str(guid).strip('{}')));now=interrupt_property(guid)
    if now['value']=='0':return 'Interrupt moderation is already disabled. No change made.'
    BASE.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as f:json.dump({'guid':guid,'original':now['value'],'name':now['name']},f);f.flush();os.fsync(f.fileno())
    interrupt_property(guid,'0',now['value']);return 'Driver reports interrupt moderation disabled. Compare a benchmark; restore if CPU load, ping or stability worsen.'


def adapter_hint(name,value):
    n=str(name).lower();v=str(value).lower()
    if 'speed' in n and 'duplex' in n:return 'Auto negotiation is normally best. If link is 100 Mbps, check cable and router port; do not force 1 Gbps.'
    if 'interrupt moderation' in n:return 'Test one setting at a time: disabling can lower adapter batching delay but increase CPU load.'
    if 'energy efficient' in n or 'green ethernet' in n:return 'If link instability is suspected, compare idle/loaded tests before and after a manual change; power use may rise.'
    if 'roaming' in n:return 'Lower roaming can help stationary Wi-Fi clients; may worsen roaming between access points.'
    if 'preferred band' in n:return '5 GHz/6 GHz can reduce congestion near the router; 2.4 GHz often reaches farther.'
    return 'Driver-specific option. Keep the current value unless you have a documented reason and a way to restore it.'


def local_ai(model,question,context):
    # No subprocess, no tools, no file contents, no model management, no remote hosts.
    import http.client
    if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,120}',model) or 'cloud' in model.lower():raise ValueError('Enter an installed local model name (not a cloud model).')
    payload={'model':model,'stream':False,'messages':[{'role':'system','content':'You are a read-only PC telemetry explainer. Be cautious, distinguish possible causes from proven facts. Do not suggest unsafe tweaks or claim to execute actions. Missing readings are unknown.'},{'role':'user','content':question[:1500]+'\nSelected telemetry and heuristic findings: '+json.dumps(context)}],'options':{'num_predict':350}}
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=75)
    try:
        conn.request('POST','/api/chat',body=json.dumps(payload),headers={'Content-Type':'application/json'})
        resp=conn.getresponse(); data=json.loads(resp.read(1024*1024))
        if resp.status!=200:raise RuntimeError(str(data.get('error','Local model request failed'))[:300])
        answer=data.get('message',{}).get('content','').strip()
        if not answer:raise RuntimeError('The local model returned no text.')
        return answer
    finally:conn.close()


class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('COMMAND CENTER | INFINITY'); self.geometry(f'{min(1360,self.winfo_screenwidth()-40)}x{min(940,self.winfo_screenheight()-90)}'); self.minsize(1000,680); self.configure(bg=BG)
        self.q=queue.Queue(); self.stop=threading.Event(); self.busy=set(); self.ping_active=False; self.samples=[]; self.last_gpu=None; self.health=None; self.last_snapshot={}; self.net_prev=None; self.history=[deque(maxlen=90) for _ in range(3)]; self.ping_history=deque(maxlen=60); self.profile='Balanced'; self.interval=2000; self.page='Overview'; self.pages={}; self.nav={}; self.graphs=[]; self.settings={}; self.last_storage=None
        self.scan_cancel=threading.Event(); self.scan_paths={}; self.power_choices={}; self.presentmon=None; self.capture_end=None; self.accent_name='Glacier'; self.stars_enabled=True; self.frame_groups={}; self.session_rows=[]; self.recording=False; self.session_start=None; self.session_elapsed=0; self.last_cores=[]; self.last_clock=None; self.last_gpu_time=None; self.storage_checked=0; self.games=[dict(g) for g in DEFAULT_GAMES]; self.benchmarks=[]; self.custom_accent='#eeeeee'; self.star_density=100; self.star_motion=1; self.hud=None; self.hud_alpha=90; self.hud_position=[30,30]; self.hud_metrics=list(HUD_METRICS); self.live_fps=None; self.live_fps_at=0; self.watch_token=0; self.watch_active=False; self.watch_public=deque(maxlen=120); self.watch_gateway=deque(maxlen=120); self.watch_events=[]; self.watch_gateway_host=None; self.game_mode_saved=None; self.widget_names=['CPU LOAD','GPU LOAD','MEMORY','SYSTEM DRIVE']; self.ai_selected=''; self.ai_models=[]; self.load_prefs(); self.setup_style(); self.make_ui(); self.after(100,lambda:round_window(self)); self.protocol('WM_DELETE_WINDOW',self.close)
        psutil.cpu_percent(None); psutil.cpu_percent(None,percpu=True); self.after(250,self.collect); self.after(100,self.poll); self.after(350,self.refresh_health); self.after(450,self.refresh_storage); self.after(700,self.refresh_identity)
    def load_prefs(self):
        try:
            data=json.loads((BASE/'settings.json').read_text()); self.stars_enabled=bool(data.get('stars',True)); self.profile=data.get('profile','Balanced'); self.profile=self.profile if self.profile in ('Gaming','Balanced','Quiet') else 'Balanced'; self.interval={'Gaming':1000,'Balanced':2000,'Quiet':5000}[self.profile]; self.accent_name=data.get('accent','Glacier'); self.accent_name=self.accent_name if self.accent_name in ACCENTS else 'Glacier'
            color=data.get('custom_accent','#eeeeee');self.custom_accent=color if isinstance(color,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',color) else '#eeeeee';ACCENTS['Custom']=self.custom_accent
            if data.get('accent')=='Custom':self.accent_name='Custom'
            self.star_density=clamp_number(data.get('star_density'),25,150,100);self.star_motion=clamp_number(data.get('star_motion'),0,2,1);self.hud_alpha=clamp_number(data.get('hud_alpha'),55,100,90)
            pos=data.get('hud_position');self.hud_position=[int(clamp_number(v,0,10000,30)) for v in pos] if isinstance(pos,list) and len(pos)==2 else [30,30]
            metrics=data.get('hud_metrics');self.hud_metrics=[k for k in HUD_METRICS if k in metrics] if isinstance(metrics,list) else list(HUD_METRICS)
            self.presentmon=data.get('presentmon') if isinstance(data.get('presentmon'),str) else None
            if isinstance(data.get('games'),list):
                self.games=[]
                for item in data['games'][:100]:
                    try:self.games.append(validated_game(**item))
                    except (TypeError,ValueError,AttributeError):pass
            if isinstance(data.get('benchmarks'),list):
                self.benchmarks=[b for b in data['benchmarks'][:100] if isinstance(b,dict) and isinstance(b.get('date'),str) and isinstance(b.get('game'),str) and all(isinstance(b.get(k),(int,float)) and math.isfinite(b[k]) and b[k]>0 for k in ('fps','low','p99'))]
        except (OSError,ValueError,AttributeError,TypeError): pass
        ACCENTS['Custom']=self.custom_accent
        try:
            self.ai_selected=data.get('ai_selected','') if isinstance(data.get('ai_selected'),str) else ''; widgets=data.get('dashboard_widgets'); self.widget_names=[n for n in self.widget_names if n in widgets] if isinstance(widgets,list) else self.widget_names
        except (NameError,AttributeError):pass
    def save_prefs(self):
        try: BASE.mkdir(parents=True,exist_ok=True); tmp=BASE/'settings.tmp';tmp.write_text(json.dumps({'profile':self.game_mode_saved[0] if self.game_mode_saved else self.profile,'accent':self.accent_name,'stars':self.game_mode_saved[1] if self.game_mode_saved else self.stars_enabled,'games':self.games,'benchmarks':self.benchmarks,'custom_accent':self.custom_accent,'star_density':self.star_density,'star_motion':self.star_motion,'hud_alpha':self.hud_alpha,'hud_position':self.hud_position,'hud_metrics':self.hud_metrics,'presentmon':self.presentmon,'dashboard_widgets':self.widget_names,'ai_selected':self.ai_selected}));os.replace(tmp,BASE/'settings.json')
        except OSError as e: self.status.config(text=f'Preference save failed: {e}')
    def setup_style(self):
        st=ttk.Style(self); st.theme_use('clam'); st.configure('Vertical.TScrollbar',background='#303030',troughcolor=BG,arrowcolor=MUTED,bordercolor=BG,lightcolor='#303030',darkcolor='#303030'); st.configure('Treeview',background=CARD,fieldbackground=CARD,foreground=TEXT,rowheight=35,borderwidth=0,font=('Segoe UI',11)); st.configure('Treeview.Heading',background=SIDE,foreground=MUTED,font=('Segoe UI',10,'bold'),relief='flat'); st.map('Treeview',background=[('selected','#28425b')]); st.configure('TCombobox',fieldbackground=CARD,background=LINE,foreground=TEXT,arrowcolor=CYAN); st.map('TCombobox',fieldbackground=[('readonly',CARD)],foreground=[('readonly',TEXT)])
    def label(self,parent,text,size=11,color=MUTED,bg=BG,**kw):
        label=tk.Label(parent,text=text,font=('Segoe UI',size+1),fg=color,bg=bg,**kw); label.cc_accent=color==CYAN; return label
    def btn(self,parent,text,cmd,primary=False):
        b=RoundButton(parent,text,cmd,primary=primary); b.cc_primary=primary; return b
    def make_ui(self):
        self.groups={'Home':['Overview','Intelligence','Hardware','Reports'],'Gaming':['Performance','Game hub','Frame lab','Session lab','Gaming profiles','Overlay','Optimize'],'Connection':['Network','Network watch','Adapter settings'],'Storage':['Storage health','Storage analyzer'],'Assistant':['Assistant'],'Preferences':['Appearance','Personalize']}
        self.group_buttons={}; self.nav={}
        side=Starfield(self,count=48,bg=SIDE,width=224); side.pack(side='left',fill='y'); side.pack_propagate(False)
        self.label(side,'✦  COMMAND',18,CYAN,SIDE).pack(anchor='w',padx=20,pady=(28,0)); self.label(side,'     C E N T E R',11,TEXT,SIDE).pack(anchor='w',padx=20,pady=(0,10)); self.label(side,'I N F I N I T Y   /   2.5',10,MUTED,SIDE).pack(anchor='w',padx=22,pady=(0,30))
        for group,pages in self.groups.items():
            b=RoundButton(side,group,lambda n=pages[0]:self.show(n)); b.config(height=52); b.pack(fill='x',padx=16,pady=6); self.group_buttons[group]=b
        self.label(side,'LOCAL BY DESIGN\nNo background PC tweaks',10,MUTED,SIDE,justify='left').pack(side='bottom',anchor='w',padx=20,pady=24)
        main=Starfield(self,count=130); main.pack(side='left',fill='both',expand=True,padx=28,pady=22)
        top=tk.Frame(main,bg=BG); top.pack(fill='x'); self.heading=self.label(top,'',28,TEXT); self.heading.pack(side='left'); self.clock=self.label(top,'',10,MUTED); self.clock.pack(side='right')
        self.subnav=tk.Frame(main,bg=BG);self.subnav.pack(fill='x',pady=(12,14))
        self.status=self.label(main,'Initializing telemetry…',10,MUTED,anchor='w'); self.status.pack(side='bottom',fill='x',pady=(10,0))
        holder=tk.Frame(main,bg=BG);holder.pack(fill='both',expand=True)
        self.viewport=Starfield(holder,count=100);self.viewport.pack(side='left',fill='both',expand=True)
        self.page_scroller=SmoothScroll(self.viewport);sb=RoundedScrollbar(holder,command=self.page_scroller.direct);sb._cc_scroller=self.page_scroller;sb.pack(side='right',fill='y');self.viewport.config(yscrollcommand=sb.set)
        self.host=tk.Frame(self.viewport,bg=BG);self.host_window=self.viewport.create_window(0,0,window=self.host,anchor='nw')
        self.viewport.bind('<Configure>',lambda e:self.fit_page(),add='+')
        self.bind_all('<MouseWheel>',self.scroll_page,add='+');self.bind_all('<Button-4>',self.scroll_page,add='+');self.bind_all('<Button-5>',self.scroll_page,add='+')
        for group,pages in self.groups.items():
            for name in pages:self.pages[name]=Starfield(self.host,count=120)
        self.overview(); self.hardware(); self.network(); self.storage(); self.profiles(); self.sessions(); self.frame_lab(); self.analyzer(); self.optimize(); self.appearance(); self.reports(); self.game_hub(); self.overlay_page(); self.personalize(); self.intelligence_page(); self.watch_page(); self.assistant_page(); self.performance_page();self.adapter_page(); self.update_widgets(); self.show('Overview'); self.apply_accent(self.accent_name,save=False);self.after(300,self.layout_tick)
    def fit_page(self):
        if not hasattr(self,'host_window') or self.page not in self.pages:return
        w=max(1,self.viewport.winfo_width());h=max(1,self.viewport.winfo_height());want=max(h,self.pages[self.page].winfo_reqheight()+16)
        size=(w,want)
        if getattr(self,'page_extent',None)!=size:
            self.page_extent=size; self.viewport.itemconfigure(self.host_window,width=w,height=want);self.viewport.configure(scrollregion=(0,0,w,want))
    def layout_tick(self):
        if not self.stop.is_set():self.fit_page();self.after(300,self.layout_tick)
    def scroll_page(self,e):
        # Keep text, tables and sliders independent; wheel over a closed selector scrolls its page.
        if isinstance(e.widget,(tk.Text,ttk.Treeview,tk.Scale,ttk.Combobox,tk.Listbox,ttk.Scrollbar)):return
        w=e.widget
        while w is not None:
            scroller=getattr(w,'_cc_scroller',None)
            if scroller:scroller.wheel(wheel_steps(e));return 'break'
            if w is self.viewport:
                self.page_scroller.wheel(wheel_steps(e));return 'break'
            w=getattr(w,'master',None)
    def show(self,n):
        for p in self.pages.values(): p.pack_forget()
        self.pages[n].pack(fill='both',expand=True,padx=8,pady=8); self.heading.config(text=n.title()); self.page=n
        group=next(k for k,v in self.groups.items() if n in v)
        for b in self.subnav.winfo_children():b.destroy()
        self.nav={}
        for j in range(4):self.subnav.columnconfigure(j,weight=0)
        for i,name in enumerate(self.groups[group]):
            b=RoundButton(self.subnav,name.title(),lambda x=name:self.show(x));b.config(height=39);b.grid(row=i//4,column=i%4,padx=(0,8),pady=4,sticky='ew');self.subnav.columnconfigure(i%4,weight=1);self.nav[name]=b
        for k,b in self.group_buttons.items():b.config(bg='#222222' if k==group else '#101010',fg=ACCENTS[self.accent_name] if k==group else MUTED)
        for k,b in self.nav.items(): b.config(bg=LINE if k==n else SIDE,fg=ACCENTS[self.accent_name] if k==n else MUTED)
        self.page_scroller.cancel();self.viewport.yview_moveto(0);self.after_idle(self.fit_page)
        if n=='Session lab':self.update_session()
        if n=='Hardware':self.draw_cores()
        if n=='Network':self.refresh_adapters()
        if n=='Optimize':self.refresh_power()
        if n=='Intelligence':self.refresh_intelligence()
        if n=='Network watch':self.refresh_watch()
        if n=='Performance':self.update_performance_mode()
    def section(self,p,title,sub):
        self.label(p,title,17,TEXT).pack(anchor='w',pady=(16,4)); self.label(p,sub,11,MUTED,wraplength=850,justify='left').pack(anchor='w',pady=(0,15))
    def overview(self):
        p=self.pages['Overview']; banner=Starfield(p,count=65,bg=BG); banner.pack(fill='x',pady=(0,12)); self.label(banner,'SYSTEM TELEMETRY   /   LIVE',10,CYAN,BG).pack(anchor='w',padx=16,pady=(12,0)); self.label(banner,'Your PC at a glance',22,TEXT,BG).pack(anchor='w',padx=16); self.overview_meta=self.label(banner,'Initializing sensors…',10,MUTED,BG); self.overview_meta.pack(anchor='w',padx=16,pady=(4,14)); row=tk.Frame(p,bg=BG); row.pack(fill='x'); self.cards={}; self.dashboard_row=row
        for i,(name,color) in enumerate([('CPU LOAD',CYAN),('GPU LOAD',VIOLET),('MEMORY',GREEN),('SYSTEM DRIVE',AMBER)]):
            row.columnconfigure(i,weight=1,uniform='stats'); c=Card(row,name,color); c.grid(row=0,column=i,sticky='nsew',padx=(0,8 if i<3 else 0)); self.cards[name]=c
        self.overview_legend=self.label(p,'PERFORMANCE TIMELINE   /   CPU • GPU • RAM    |    last 90 samples (%)',11,TEXT,anchor='w'); self.overview_legend.pack(fill='x',pady=(15,7)); g=Graph(p,self.history,[CYAN,VIOLET,GREEN]); g.pack(fill='both',expand=True); self.graphs.append(g)
        self.alert=tk.Label(p,text='Storage health check pending…',fg=AMBER,bg=CARD,font=('Segoe UI',11,'bold'),anchor='w',justify='left',wraplength=740,padx=15,pady=13); self.alert.pack(fill='x',pady=(12,0))
        r=tk.Frame(p,bg=BG); r.pack(fill='x',pady=(12,0)); self.btn(r,'Check storage health',lambda:(self.show('Storage health'),self.refresh_health())).pack(side='left'); self.btn(r,'Network diagnostics',lambda:self.show('Network')).pack(side='left',padx=8); self.btn(r,'Record session',lambda:self.show('Session lab')).pack(side='left')
    def tree(self,p,cols,height=8):
        t=ttk.Treeview(p,columns=[x[0] for x in cols],show='headings',height=height)
        for key,name,width in cols: t.heading(key,text=name); t.column(key,width=width,minwidth=55,stretch=True)
        t.pack(fill='both',expand=True); return t
    def hardware(self):
        p=self.pages['Hardware']; self.section(p,'Hardware details','Detected from your system, never estimated.'); self.hw=self.label(p,'Waiting for telemetry…',12,TEXT,CARD,anchor='w',justify='left',padx=16,pady=14,wraplength=760); self.hw.pack(fill='x')
        self.hw_extra=self.label(p,'Device details pending…',10,MUTED,CARD,anchor='w',justify='left',padx=16,pady=8,wraplength=780); self.hw_extra.pack(fill='x',pady=(4,0)); self.btn(p,'Refresh device details',self.refresh_identity).pack(anchor='w',pady=4)
        self.section(p,'Logical CPU activity','Each bar shows the latest measured utilization for one logical processor.'); self.core_canvas=tk.Canvas(p,bg=CARD,height=94,highlightbackground=LINE,highlightthickness=1); self.core_canvas.pack(fill='x'); self.core_canvas.bind('<Configure>',lambda e:self.draw_cores()); self.section(p,'Top memory consumers','Read-only process list; no processes are terminated.'); self.proc=self.tree(p,[('pid','PID',75),('name','Process',280),('ram','Memory (MiB)',130)],9); self.btn(p,'Refresh processes',self.refresh_processes).pack(anchor='w',pady=10)
    def network(self):
        p=self.pages['Network']; self.section(p,'Connection monitor','Live aggregate adapter traffic, including virtual adapters.'); r=tk.Frame(p,bg=BG); r.pack(fill='x'); self.netlabel=self.label(r,'Waiting…',13,TEXT); self.netlabel.pack(side='left'); self.adapter_label=self.label(p,'Adapter details pending…',10,MUTED,wraplength=820,justify='left',anchor='w'); self.adapter_label.pack(fill='x',pady=(5,0)); self.btn(p,'Refresh adapters',self.refresh_adapters).pack(anchor='w',pady=4)
        self.section(p,'Latency test','Ten ICMP probes; public DNS latency is not Fortnite server ping.'); r=tk.Frame(p,bg=BG); r.pack(fill='x'); self.target=FluidCombo(r,state='readonly',values=['1.1.1.1','8.8.8.8','Default gateway'],width=20); self.target.current(0); self.target.pack(side='left'); self.pingbtn=self.btn(r,'Start test',self.start_ping,True); self.pingbtn.pack(side='left',padx=10)
        self.pingtext=self.label(p,'No test yet.',12,TEXT,anchor='w',justify='left',wraplength=750); self.pingtext.pack(fill='x',pady=10); self.pg=Graph(p,[self.ping_history],[CYAN],100); self.pg.pack(fill='both',expand=True); self.graphs.append(self.pg); self.pingnote=self.label(p,'Graph: latency (ms); missing probes are gaps.',10,MUTED); self.pingnote.pack(anchor='w',pady=8); self.route_btn=self.btn(p,'Trace route to 1.1.1.1',self.trace_route); self.route_btn.pack(anchor='w'); self.route_text=tk.Text(p,height=5,bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat',font=('Consolas',9),wrap='none'); self.route_text.pack(fill='x',pady=(5,0)); self.route_text.insert('1.0','On-demand trace • up to 12 hops • no DNS lookup.'); self.route_text.config(state='disabled')
    def storage(self):
        p=self.pages['Storage health']; self.section(p,'Physical devices','Windows-reported health from the storage provider. A healthy virtual disk does not prove its physical drive is healthy.'); self.disk_table=self.tree(p,[('name','Physical device',210),('media','Media',70),('health','Assessment',145),('status','Reported status',230)],5)
        self.disk_table.tag_configure('CRITICAL',foreground=RED); self.disk_table.tag_configure('WARNING',foreground=AMBER)
        self.section(p,'Storage Spaces','Virtual disk status and resiliency, reported separately.'); self.virtual_table=self.tree(p,[('name','Virtual disk',210),('health','Health',120),('status','Status',150),('res','Resiliency',110)],3)
        self.disk_note=self.label(p,'Health checks read provider metadata only. No repair, format or disk stress tests.',10,MUTED,wraplength=750,justify='left'); self.disk_note.pack(anchor='w',pady=10); self.healthbtn=self.btn(p,'Refresh drive health',self.refresh_health,True); self.healthbtn.pack(anchor='w')
    def profiles(self):
        p=self.pages['Gaming profiles']; self.section(p,'Dashboard refresh profiles','These change Command Center sampling only. They do not modify Windows, Fortnite or GPU settings.'); self.profile_label=self.label(p,'',14,CYAN); self.profile_label.pack(anchor='w',pady=8)
        for name,desc in [('Gaming','1 second · more responsive graphs'),('Balanced','2 seconds · default monitoring'),('Quiet','5 seconds · lower monitoring overhead')]:
            r=tk.Frame(p,bg=CARD,padx=16,pady=13); r.pack(fill='x',pady=5); self.label(r,name,14,TEXT,CARD).pack(side='left'); self.label(r,desc,10,MUTED,CARD).pack(side='left',padx=15); self.btn(r,'Apply',lambda n=name:self.apply(n)).pack(side='right')
        self.profile_label.config(text='Active profile: '+self.profile)
        self.section(p,'Session lab','Record hardware telemetry before and after changing game settings. This does not measure FPS or input latency.'); self.btn(p,'Open Session lab',lambda:self.show('Session lab')).pack(anchor='w')
    def draw_cores(self):
        c=self.core_canvas; c.delete('all'); w=c.winfo_width(); h=c.winfo_height()
        if not self.last_cores:
            c.create_text(12,20,text='Waiting for CPU samples…',fill=MUTED,anchor='w'); return
        # Display up to 32 logical CPUs; the full set remains in the telemetry snapshot.
        values=self.last_cores[:32]; n=len(values); cols=min(8,n); rows=math.ceil(n/cols); cell=(w-20)/cols
        if rows>2: c.configure(height=rows*42+10)
        for i,v in enumerate(values):
            x=10+(i%cols)*cell; y=9+(i//cols)*42
            c.create_text(x,y,text=f'CPU {i}',fill=MUTED,anchor='nw',font=('Segoe UI',8))
            c.create_text(x+cell-10,y,text=f'{v:.0f}%',fill=TEXT,anchor='ne',font=('Segoe UI',8,'bold'))
            c.create_rectangle(x,y+19,x+cell-10,y+25,fill=LINE,width=0)
            c.create_rectangle(x,y+19,x+(cell-10)*max(0,min(100,v))/100,y+25,fill=ACCENTS[self.accent_name],width=0)
    def sessions(self):
        p=self.pages['Session lab']; self.section(p,'Performance session','Record sampled CPU, GPU, memory, GPU temperature, VRAM and CPU clock. Compare sessions after changing a game setting. No FPS capture.')
        banner=tk.Frame(p,bg=CARD,padx=16,pady=12,highlightbackground=LINE,highlightthickness=1); banner.pack(fill='x')
        self.session_state=self.label(banner,'READY TO RECORD',12,CYAN,CARD); self.session_state.pack(anchor='w')
        self.session_timer=self.label(banner,'00:00:00',29,TEXT,CARD); self.session_timer.pack(anchor='w')
        self.session_count=self.label(banner,'0 samples',10,MUTED,CARD); self.session_count.pack(anchor='w')
        r=tk.Frame(p,bg=BG); r.pack(fill='x',pady=12)
        self.record_btn=self.btn(r,'Start recording',self.toggle_record,True); self.record_btn.pack(side='left')
        self.csv_btn=self.btn(r,'Export CSV',self.export_session); self.csv_btn.pack(side='left',padx=8); self.csv_btn.config(state='disabled')
        self.section(p,'Session summary','Sampled average and peak values; not continuous sensor maxima. Missing GPU readings are excluded.')
        self.session_table=self.tree(p,[('metric','Metric',180),('mean','Average',120),('peak','Peak',120),('count','Samples',90)],6)
        self.session_note=self.label(p,'Recording stays in memory until exported. Maximum 7,200 samples per recording.',10,MUTED,wraplength=750,justify='left'); self.session_note.pack(anchor='w',pady=10)
        self.update_session()
    def toggle_record(self):
        if self.recording:
            self.end_record(); return
        if self.session_rows and not messagebox.askyesno('Start a new recording','Replace the previous in-memory recording? Export it first if you want to keep it.'): return
        self.session_rows=[]; self.session_start=time.monotonic(); self.session_elapsed=0; self.recording=True; self.record_btn.config(text='Stop recording'); self.csv_btn.config(state='disabled'); self.session_note.config(text='Recording locally in memory. You can switch pages or minimize the window.'); self.update_session()
    def end_record(self,limit=False):
        self.recording=False; self.session_elapsed=time.monotonic()-self.session_start if self.session_start is not None else 0
        self.record_btn.config(text='Start recording'); self.csv_btn.config(state='normal' if self.session_rows else 'disabled'); self.session_note.config(text='Sample limit reached. Export to keep this recording.' if limit else 'Recording stopped. Export CSV to keep it.'); self.update_session()
    def update_session(self):
        elapsed=time.monotonic()-self.session_start if self.recording else self.session_elapsed
        self.session_state.config(text='● RECORDING' if self.recording else ('RECORDING COMPLETE' if self.session_rows else 'READY TO RECORD'),fg=GREEN if self.recording else ACCENTS[self.accent_name]); self.session_timer.config(text=duration(elapsed)); self.session_count.config(text=f'{len(self.session_rows):,} samples  •  {self.profile} monitoring profile')
        self.session_table.delete(*self.session_table.get_children()); data=summarize_session(self.session_rows)
        for key,label,unit in [('cpu','CPU utilization','%'),('gpu','GPU utilization','%'),('ram','Memory utilization','%'),('gpu_temp','GPU temperature',' °C'),('vram','VRAM used',' MiB'),('clock','CPU clock',' MHz')]:
            d=data[key]; self.session_table.insert('','end',values=(label,fmt(d['mean'],unit,1),fmt(d['peak'],unit,1),d['count']))
    def export_session(self):
        if self.recording or not self.session_rows:return
        path=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='command_center_session_'+time.strftime('%Y%m%d_%H%M%S')+'.csv',filetypes=[('CSV recording','*.csv')])
        if not path:return
        try:
            with open(path,'w',encoding='utf-8',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=['timestamp','elapsed_s','cpu','gpu','ram','gpu_temp','vram','clock']); writer.writeheader(); writer.writerows(self.session_rows)
            self.session_note.config(text='Exported: '+path)
        except OSError as e:messagebox.showerror('Export failed',str(e))
    def appearance(self):
        p=self.pages['Appearance']; self.section(p,'Signature accents','Choose a live accent for navigation, CPU telemetry, primary buttons and session indicators. Other sensors keep their own colors.')
        self.accent_buttons={}
        for name,color in ACCENTS.items():
            if name=='Custom':continue
            r=tk.Frame(p,bg=CARD,padx=15,pady=9,highlightbackground=LINE,highlightthickness=1); r.pack(fill='x',pady=4)
            tk.Frame(r,bg=color,width=30,height=30).pack(side='left',padx=(0,12)); self.label(r,name,13,TEXT,CARD).pack(side='left'); b=self.btn(r,'Select',lambda n=name:self.apply_accent(n)); b.pack(side='right'); self.accent_buttons[name]=b
        self.section(p,'Motion and window','F11 toggles fullscreen. Escape exits fullscreen. Disable stars to reduce UI animation while gaming.'); self.star_btn=self.btn(p,'Stars: ON' if self.stars_enabled else 'Stars: OFF',self.toggle_stars); self.star_btn.pack(anchor='w',pady=(0,6))
        self.btn(p,'Toggle fullscreen',self.toggle_fullscreen).pack(anchor='w'); self.bind('<F11>',lambda e:self.toggle_fullscreen()); self.bind('<Escape>',lambda e:self.attributes('-fullscreen',False))
    def toggle_stars(self):
        self.stars_enabled=not self.stars_enabled; self.star_btn.config(text='Stars: ON' if self.stars_enabled else 'Stars: OFF'); self.save_prefs()
        for card in list(self.cards.values())+list(self.frame_cards.values()):card.paint()
        for graph in self.graphs+[self.frame_graph]:graph.paint()
    def toggle_fullscreen(self):self.attributes('-fullscreen',not bool(self.attributes('-fullscreen')))
    def apply_accent(self,name,save=True):
        if name not in ACCENTS:return
        old=ACCENTS[self.accent_name]; self.accent_name=name; color=ACCENTS[name]
        # Only retheme widgets using the previous primary accent, not warning colors.
        # Exclude explicitly semantic sensor cards and fixed accent swatches.
        def walk(w):
            for child in w.winfo_children():
                if isinstance(child,(tk.Button,RoundButton)) and getattr(child,'cc_primary',False):child.config(bg=color)
                elif isinstance(child,tk.Label) and getattr(child,'cc_accent',False):child.config(fg=color)
                walk(child)
        walk(self)
        cpu=self.cards['CPU LOAD']; cpu.accent=color; cpu.value.config(fg=color); cpu.paint(); self.graphs[0].colors[0]=color; self.graphs[0].paint(); self.frame_graph.colors[0]=color; self.frame_graph.paint(); self.pg.colors[0]=color; self.pg.paint()
        for key,b in self.nav.items():b.config(fg=color if key==self.page else MUTED)
        for key,b in self.group_buttons.items():b.config(fg=color if self.page in self.groups[key] else MUTED)
        for key,b in self.accent_buttons.items():b.config(text='Selected' if key==name else 'Select',state='disabled' if key==name else 'normal')
        self.draw_cores(); self.update_session()
        if save:self.save_prefs()
    def frame_lab(self):
        p=self.pages['Frame lab']; self.section(p,'Frame analysis','Capture real presentation intervals with the official PresentMon console executable, or import its v1 CSV. Results after recording; the optional HUD shows arriving live FPS during capture.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.capture_target=EditableProcess(r);self.capture_target.set('FortniteClient-Win64-Shipping.exe');self.capture_target.pack(side='left',fill='x',expand=True);self.capture_length=FluidCombo(r,state='readonly',values=[15,30,60,120],width=5);self.capture_length.set('30');self.capture_length.pack(side='left',padx=6);self.capture_btn=self.btn(r,'Record FPS',self.start_capture,True);self.capture_btn.pack(side='left');self.btn(r,'Select PresentMon',self.choose_presentmon).pack(side='left',padx=6)
        self.capture_note=self.label(p,'Capture duration in seconds • 5-second start delay • choose the official console EXE.',9,MUTED,anchor='w',wraplength=780,justify='left');self.capture_note.pack(fill='x',pady=5)
        r=tk.Frame(p,bg=BG); r.pack(fill='x'); self.frame_import_btn=self.btn(r,'Import capture CSV',self.import_frames,True); self.frame_import_btn.pack(side='left'); self.frame_selector=FluidCombo(r,state='readonly',width=43); self.frame_selector.pack(side='left',fill='x',expand=True,padx=8); self.frame_selector.bind('<<ComboboxSelected>>',lambda e:self.update_frames())
        row=tk.Frame(p,bg=BG); row.pack(fill='x',pady=12); self.frame_cards={}
        for i,(n,c) in enumerate([('AVERAGE FPS',CYAN),('1% LOW FPS',VIOLET),('P99 FRAME TIME',AMBER)]):
            row.columnconfigure(i,weight=1,uniform='frames'); card=Card(row,n,c); card.grid(row=0,column=i,sticky='nsew',padx=(0,8)); self.frame_cards[n]=card
        self.frame_note=self.label(p,'No capture imported. Use PresentMon to record a game and export a CSV with MsBetweenPresents.',10,MUTED,wraplength=800,justify='left',anchor='w'); self.frame_note.pack(fill='x',pady=5)
        self.frame_series=deque(maxlen=240); self.frame_graph=Graph(p,[self.frame_series],[CYAN],40); self.frame_graph.pack(fill='both',expand=True); self.frame_caption=self.label(p,'Frame times (ms) • up to 240 sampled intervals • lower is better.',10,MUTED,anchor='w'); self.frame_caption.pack(fill='x',pady=8)
    def import_frames(self):
        if {'capture','frames'}&self.busy:return
        path=filedialog.askopenfilename(filetypes=[('CSV capture','*.csv')]);
        if not path:return
        self.frame_import_btn.config(state='disabled'); self.frame_note.config(text='Reading capture…'); self.task('frames',lambda:read_frames(path))
    def update_frames(self):
        values=self.frame_groups.get(self.frame_selector.get(),[]); result=frame_summary(values); self.frame_series.clear()
        if not result:
            for card in self.frame_cards.values():card.set('—')
            self.frame_graph.paint(); return
        self.frame_cards['AVERAGE FPS'].set(fmt(result['fps'],'',1),'1000 / mean interval'); self.frame_cards['1% LOW FPS'].set(fmt(result['low'],'',1),'Slowest 1% mean interval'); self.frame_cards['P99 FRAME TIME'].set(fmt(result['p99'],' ms',2),'99th percentile interval')
        step=max(1,math.ceil(len(values)/240)); self.frame_series.extend(values[::step]); self.frame_graph.limit=max(20,math.ceil(max(self.frame_series)/10)*10); self.frame_graph.paint(); self.frame_caption.config(text=f"{result['count']:,} intervals • {result['seconds']:.1f} s summed • median {result['median']:.2f} ms • {result['slow']:.1f}% above 16.67 ms. Graph subsampled.")

    def analyzer(self):
        p=self.pages['Storage analyzer']; self.section(p,'Storage intelligence','Read-only folder scan on the Windows system drive. No deletion, file contents, junction traversal or whole-drive scans. D: and S: are blocked.')
        r=tk.Frame(p,bg=BG); r.pack(fill='x'); self.scan_btn=self.btn(r,'Choose folder & scan',self.choose_scan,True); self.scan_btn.pack(side='left'); self.scan_cancel_btn=self.btn(r,'Cancel scan',self.scan_cancel.set); self.scan_cancel_btn.pack(side='left',padx=8); self.scan_cancel_btn.config(state='disabled')
        self.scan_note=self.label(p,'Choose Downloads or another specific C: folder. Scans stop after 40 seconds or 200,000 entries.',10,MUTED,anchor='w',wraplength=780,justify='left'); self.scan_note.pack(fill='x',pady=8)
        self.scan_total=self.label(p,'No scan yet',20,TEXT); self.scan_total.pack(anchor='w')
        self.section(p,'Largest folders','Logical file sizes, not guaranteed reclaimable space; hard links and compression can affect totals.')
        self.scan_table=self.tree(p,[('folder','Immediate folder',340),('size','Size (GiB)',110)],5)
        self.section(p,'Largest files','Review these yourself. This tool never deletes anything.')
        self.file_table=self.tree(p,[('path','File path',520),('size','Size (MiB)',110)],6)
        self.btn(p,'Copy selected file path',self.open_scan_file).pack(anchor='w',pady=8)
    def choose_scan(self):
        if 'scan' in self.busy:return
        path=filedialog.askdirectory(initialdir=os.environ.get('USERPROFILE',str(Path.home())),mustexist=True)
        if not path:return
        try:root=safe_scan_path(path)
        except Exception as e:messagebox.showerror('Scan blocked',str(e));return
        self.scan_cancel.clear(); self.scan_btn.config(state='disabled'); self.scan_cancel_btn.config(state='normal'); self.scan_note.config(text='Scanning '+str(root)+' …'); self.scan_table.delete(*self.scan_table.get_children()); self.file_table.delete(*self.file_table.get_children()); self.scan_paths={}
        self.task('scan',lambda:scan_folder(root,self.scan_cancel,lambda x:self.q.put(('scan_progress',x,None))))
    def open_scan_file(self):
        selected=self.file_table.selection()
        if not selected:return
        path=self.scan_paths.get(selected[0]);
        if not path:return
        try:
            folder=safe_scan_path(Path(path).parent)
            self.clipboard_clear();self.clipboard_append(str(path));self.scan_note.config(text='Copied path: '+str(path))
        except Exception as e:messagebox.showerror('Unable to open',str(e))
    def optimize(self):
        p=self.pages['Optimize']; self.section(p,'Optimization control','No automatic tweaks, registry edits, game file changes or fake FPS gains. Apply only a plan you explicitly approve; restore the original plan at any time.')
        self.power_note=self.label(p,'Refresh to read available Windows power plans.',11,MUTED,anchor='w',wraplength=780,justify='left'); self.power_note.pack(fill='x',pady=8)
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.power_select=FluidCombo(r,state='readonly',width=36);self.power_select.pack(side='left',fill='x',expand=True);self.power_refresh=self.btn(r,'Refresh plans',self.refresh_power);self.power_refresh.pack(side='left',padx=8)
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=8);self.power_apply=self.btn(r,'Apply selected plan',self.apply_power,True);self.power_apply.pack(side='left');self.power_restore=self.btn(r,'Restore original',self.restore_power);self.power_restore.pack(side='left',padx=8)
        self.power_apply.config(state='disabled');self.power_restore.config(state='disabled')
        self.section(p,'Reduce monitoring overhead','Quiet mode samples every five seconds. Stars can be disabled separately. Neither changes your game or Windows.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.btn(r,'Quiet monitoring',lambda:self.apply('Quiet')).pack(side='left');self.btn(r,'Balanced monitoring',lambda:self.apply('Balanced')).pack(side='left',padx=8);self.btn(r,'Appearance',lambda:self.show('Appearance')).pack(side='left')
        self.section(p,'Evidence before changes','Use Session Lab and Frame Lab to compare the same game scenario before and after. A higher-power plan may increase heat and power without improving FPS.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.btn(r,'Open Frame Lab',lambda:self.show('Frame lab')).pack(side='left');self.btn(r,'Open Session Lab',lambda:self.show('Session lab')).pack(side='left',padx=8)
        self.section(p,'Built-in PC controls','Open the internal settings pages. Unsupported settings are clearly identified.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.btn(r,'Gaming preferences',lambda:self.open_settings('ms-settings:gaming-gamemode')).pack(side='left');self.btn(r,'Graphics',lambda:self.open_settings('ms-settings:display-advancedgraphics')).pack(side='left',padx=8);self.btn(r,'Startup apps',lambda:self.open_settings('ms-settings:startupapps')).pack(side='left')
    def open_settings(self,uri):
        if WIN:
            try:os.startfile(uri)
            except OSError as e:messagebox.showerror('Settings unavailable',str(e))
        else:messagebox.showinfo('Windows only','This shortcut requires Windows.')
    def power_busy(self):
        return bool({'power','power_change'}&self.busy)
    def power_disable(self):
        for b in (self.power_refresh,self.power_apply,self.power_restore):b.config(state='disabled')
    def refresh_power(self):
        if self.power_busy():return
        self.power_disable();self.task('power',power_state)
    def apply_power(self):
        if self.power_busy():return
        target=self.power_choices.get(self.power_select.get())
        if not target:return
        if not messagebox.askyesno('Apply power plan','Switch to '+self.power_select.get()+'? This may increase power and heat. The original plan will be saved locally before any change.'):return
        self.power_disable(); self.task('power_change',lambda:set_power(target))
    def restore_power(self):
        if self.power_busy():return
        if not messagebox.askyesno('Restore original','Restore the power plan saved before your first change?'):return
        self.power_disable();self.task('power_change',lambda:set_power(None,True))
    def choose_presentmon(self):
        path=filedialog.askopenfilename(title='Select official PresentMon console executable',filetypes=[('Windows executable','*.exe')])
        if path:self.presentmon=path;self.save_prefs();self.capture_note.config(text='Selected '+Path(path).name+' • 5 seconds to switch to your game.')
    def start_capture(self):
        if not WIN: self.capture_note.config(text='Live game capture requires Windows. CSV import still works.');return
        if {'capture','frames'}&self.busy:return
        if not self.presentmon:self.choose_presentmon()
        if not self.presentmon:return
        target=self.capture_target.get().strip();seconds=int(self.capture_length.get())
        try:capture_args(self.presentmon,target,seconds,'dummy.csv','test')
        except ValueError as e:messagebox.showerror('Capture settings',str(e));return
        if not messagebox.askyesno('Record game performance','Run the selected PresentMon console executable for a timed capture? Switch to the running game within five seconds. No game injection.'):return
        self.capture_btn.config(state='disabled');self.frame_import_btn.config(state='disabled');self.capture_note.config(text=f'Recording {target}: {seconds}s, after a 5s delay. Results appear when finished.');self.capture_end=time.monotonic()+5+seconds;self.capture_tick();self.live_fps=None;self.live_fps_at=0;self.task('capture',lambda:capture_frames(self.presentmon,target,seconds,lambda v:self.q.put(('live_fps',v,None))))
    def capture_tick(self):
        if not self.capture_end:return
        seconds=max(0,math.ceil(self.capture_end-time.monotonic()));self.capture_btn.config(text=f'Capture: {seconds}s' if seconds else 'Processing…');self.after(500,self.capture_tick)


    def game_hub(self):
        p=self.pages['Game hub']; self.section(p,'Your game library','Saved game profiles configure Command Center only. Select a game to prepare its capture target and sampling profile.')
        self.game_table=self.tree(p,[('name','Game',160),('exe','Process executable',260),('profile','Sampling',90),('duration','Capture (s)',90)],5)
        self.game_table.bind('<<TreeviewSelect>>',lambda e:self.select_game())
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=(10,4))
        self.game_name=tk.Entry(r,bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat',width=19);self.game_name.pack(side='left',padx=(0,8));self.game_exe=tk.Entry(r,bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat');self.game_exe.pack(side='left',fill='x',expand=True)
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=4)
        self.game_profile=FluidCombo(r,state='readonly',values=['Gaming','Balanced','Quiet'],width=12);self.game_profile.set('Gaming');self.game_profile.pack(side='left');self.game_duration=FluidCombo(r,state='readonly',values=[15,30,60,120],width=6);self.game_duration.set('30');self.game_duration.pack(side='left',padx=8)
        self.btn(r,'Save profile',self.save_game,True).pack(side='left');self.btn(r,'Remove',self.remove_game).pack(side='left',padx=5);self.btn(r,'Apply profile',self.use_game).pack(side='left')
        self.game_note=self.label(p,'Enter a display name and an exact .exe process name above.',10,MUTED,wraplength=760,justify='left');self.game_note.pack(anchor='w',pady=5)
        self.section(p,'Benchmark history','Most recent saved captures; choose two rows to compare. Compare the same game and comparable conditions.')
        self.bench_table=self.tree(p,[('date','Date',140),('game','Process',210),('fps','FPS',75),('low','1% low',75),('p99','P99 ms',75)],4);self.bench_table.configure(selectmode='extended')
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=5);self.btn(r,'Compare selected',self.compare_bench).pack(side='left');self.btn(r,'Save Frame Lab result',self.save_bench).pack(side='left',padx=6);self.btn(r,'Open Frame Lab',lambda:self.show('Frame lab')).pack(side='left')
        self.bench_note=self.label(p,'No comparison selected.',10,MUTED,wraplength=760,justify='left');self.bench_note.pack(anchor='w');self.refresh_games()
    def refresh_games(self):
        self.game_table.delete(*self.game_table.get_children())
        for i,g in enumerate(self.games):self.game_table.insert('','end',iid=str(i),values=(g['name'],g['exe'],g['profile'],g['duration']))
        self.bench_table.delete(*self.bench_table.get_children())
        for i,b in enumerate(self.benchmarks):self.bench_table.insert('','end',iid=str(i),values=(b['date'],b['game'],f"{b['fps']:.1f}",f"{b['low']:.1f}",f"{b['p99']:.2f}"))
    def selected_game(self):
        ids=self.game_table.selection();return int(ids[0]) if ids else None
    def select_game(self):
        i=self.selected_game()
        if i is None:return
        g=self.games[i]
        for widget,val in [(self.game_name,g['name']),(self.game_exe,g['exe'])]:widget.delete(0,'end');widget.insert(0,val)
        self.game_profile.set(g['profile']);self.game_duration.set(str(g['duration']))
    def save_game(self):
        try:g=validated_game(self.game_name.get(),self.game_exe.get(),self.game_profile.get(),int(self.game_duration.get()))
        except (ValueError,TypeError) as e:self.game_note.config(text=str(e));return
        i=next((i for i,x in enumerate(self.games) if x['name'].casefold()==g['name'].casefold()),None)
        if i is None:
            if len(self.games)>=100:self.game_note.config(text='Profile limit reached. Remove an old profile first.');return
            self.games.append(g)
        else:self.games[i]=g
        self.save_prefs();self.refresh_games();self.game_note.config(text='Saved '+g['name'])
    def remove_game(self):
        i=self.selected_game()
        if i is not None and messagebox.askyesno('Remove profile','Remove this local profile? No game files will be changed.'):
            self.games.pop(i);self.save_prefs();self.refresh_games()
    def use_game(self):
        i=self.selected_game()
        if i is None:self.game_note.config(text='Select a saved game first.');return
        if {'capture','frames'}&self.busy:self.game_note.config(text='Finish the current frame operation first.');return
        g=self.games[i];self.apply(g['profile']);self.capture_target.set(g['exe']);self.capture_length.set(str(g['duration']));self.show('Frame lab')
    def save_bench(self):
        key=self.frame_selector.get();summary=frame_summary(self.frame_groups.get(key,[]))
        if not summary:self.bench_note.config(text='Import or record a frame capture first.');return
        self.benchmarks.insert(0,{'date':datetime.datetime.now().strftime('%Y-%m-%d %H:%M'),'game':key.split(' | ')[0],'stream':key,**summary});self.benchmarks=self.benchmarks[:100];self.save_prefs();self.refresh_games();self.bench_note.config(text='Benchmark saved locally.')
    def compare_bench(self):
        ids=self.bench_table.selection()
        if len(ids)!=2:self.bench_note.config(text='Select exactly two benchmark rows (Ctrl+click).');return
        newer,older=[self.benchmarks[int(i)] for i in sorted(ids,key=int)]
        warning='Different process names; comparison may not be meaningful. ' if newer['game'].casefold()!=older['game'].casefold() else ''
        self.bench_note.config(text=warning+f"Older → newer: FPS {older['fps']:.1f} → {newer['fps']:.1f} ({newer['fps']-older['fps']:+.1f}) • 1% low {newer['low']-older['low']:+.1f} FPS • P99 {newer['p99']-older['p99']:+.2f} ms.")
    def overlay_page(self):
        p=self.pages['Overlay'];self.section(p,'Performance HUD','A separate, always-on-top desktop window. Use borderless/windowed games. No injection, hooks or anti-cheat bypass. Exclusive fullscreen may hide it.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=8);self.btn(r,'Show HUD',self.open_overlay,True).pack(side='left');self.btn(r,'Hide HUD',self.hide_overlay).pack(side='left',padx=8);self.btn(r,'Open Frame Lab',lambda:self.show('Frame lab')).pack(side='left')
        self.section(p,'HUD metrics','Select the readings you want. FPS is live only during a timed PresentMon capture with incoming data; otherwise it shows unavailable.')
        self.metric_vars={}
        for key,label in HUD_METRICS.items():
            var=tk.BooleanVar(value=key in self.hud_metrics);self.metric_vars[key]=var
            tk.Checkbutton(p,text=label,variable=var,command=self.set_hud_metrics,bg=BG,fg=TEXT,selectcolor=CARD,activebackground=BG,activeforeground=TEXT,anchor='w').pack(fill='x',pady=2)
        self.section(p,'Window opacity','Drag the HUD title to move it. Close it using ×. Opacity is cosmetic, not click-through.')
        self.hud_alpha_var=tk.DoubleVar(value=self.hud_alpha);tk.Scale(p,from_=55,to=100,resolution=5,orient='horizontal',variable=self.hud_alpha_var,command=self.change_alpha,bg=BG,fg=TEXT,highlightthickness=0,troughcolor=LINE,length=260).pack(anchor='w')
    def set_hud_metrics(self):
        self.hud_metrics=[k for k,v in self.metric_vars.items() if v.get()];self.save_prefs();self.paint_overlay()
    def change_alpha(self,value):
        self.hud_alpha=float(value);self.save_prefs()
        if self.hud and self.hud.winfo_exists():
            try:self.hud.attributes('-alpha',self.hud_alpha/100)
            except tk.TclError:pass
    def open_overlay(self):
        if self.hud and self.hud.winfo_exists():self.hud.deiconify();self.hud.lift();return
        w=tk.Toplevel(self);self.hud=w;w.title('Command Center HUD');w.configure(bg=LINE);w.overrideredirect(True);w.attributes('-topmost',True)
        try:w.attributes('-alpha',self.hud_alpha/100)
        except tk.TclError:pass
        x,y=self.hud_position;sw,sh=self.winfo_screenwidth(),self.winfo_screenheight();w.geometry(f'+{min(max(0,x),max(0,sw-285))}+{min(max(0,y),max(0,sh-270))}')
        shell=tk.Frame(w,bg=CARD,padx=12,pady=8);shell.pack(fill='both',expand=True,padx=1,pady=1)
        top=tk.Frame(shell,bg=CARD);top.pack(fill='x');title=self.label(top,'✦  PERFORMANCE HUD',10,ACCENTS[self.accent_name],CARD);title.pack(side='left');tk.Button(top,text='×',command=self.hide_overlay,bg=CARD,fg=TEXT,relief='flat',bd=0,padx=7).pack(side='right')
        def start(e):self.hud_drag=(e.x_root-w.winfo_x(),e.y_root-w.winfo_y())
        def move(e):
            x=max(0,min(e.x_root-self.hud_drag[0],max(0,sw-w.winfo_width())));y=max(0,min(e.y_root-self.hud_drag[1],max(0,sh-w.winfo_height())));w.geometry(f'+{x}+{y}');self.hud_position=[x,y]
        for widget in (title,top):widget.bind('<ButtonPress-1>',start);widget.bind('<B1-Motion>',move);widget.bind('<ButtonRelease-1>',lambda e:self.save_prefs())
        self.hud_text=self.label(shell,'',13,TEXT,CARD,justify='left',anchor='w',width=24);self.hud_text.pack(fill='x',pady=(8,2));self.paint_overlay();w.protocol('WM_DELETE_WINDOW',self.hide_overlay)
    def hide_overlay(self):
        if self.hud and self.hud.winfo_exists():self.hud.destroy()
        self.hud=None
    def paint_overlay(self):
        if not self.hud or not self.hud.winfo_exists():return
        s=self.last_snapshot;g=s.get('gpu') or {};fps=self.live_fps if 'capture' in self.busy and time.monotonic()-self.live_fps_at<3 else None
        values={'fps':fmt(fps,' FPS',1),'cpu':fmt(s.get('cpu_percent'),'%'),'gpu':fmt(g.get('load'),'%'),'ram':fmt(s.get('memory_percent'),'%'),'temp':fmt(g.get('temp'),' °C'),'vram':fmt(g.get('used'),' MiB'),'ping':fmt(stats(self.samples)['avg'],' ms',1)}
        self.hud_text.config(text='\n'.join(f'{HUD_METRICS[k]}   {values[k]}' for k in self.hud_metrics) or 'No metrics selected')
    def personalize(self):
        p=self.pages['Personalize'];self.section(p,'Make the Void yours','Your custom accent, star density and drift speed are saved locally. The background stays pure black.')
        self.custom_sample=tk.Label(p,text='CUSTOM ACCENT',bg=self.custom_accent,fg=BG,padx=20,pady=12);self.custom_sample.pack(anchor='w',pady=6)
        self.btn(p,'Choose custom color',self.choose_custom,True).pack(anchor='w',pady=4)
        self.section(p,'Starfield density','Change the number of tiny stars in exposed background areas.')
        self.density_var=tk.DoubleVar(value=self.star_density);tk.Scale(p,from_=25,to=150,resolution=25,orient='horizontal',variable=self.density_var,command=self.change_motion,bg=BG,fg=TEXT,highlightthickness=0,troughcolor=LINE,length=300).pack(anchor='w')
        self.section(p,'Starfield drift','Adjust movement speed from still to fast. The Appearance tab can disable stars completely.')
        self.motion_var=tk.DoubleVar(value=self.star_motion);tk.Scale(p,from_=0,to=2,resolution=.25,orient='horizontal',variable=self.motion_var,command=self.change_motion,bg=BG,fg=TEXT,highlightthickness=0,troughcolor=LINE,length=300).pack(anchor='w')
        self.btn(p,'Reset starfield',self.reset_motion).pack(anchor='w',pady=10)
        self.section(p,'Overview widgets','Choose which telemetry cards appear on the overview. All sensors remain available elsewhere.')
        row=tk.Frame(p,bg=BG);row.pack(fill='x');self.widget_vars={}
        for name in self.cards:
            var=tk.BooleanVar(value=name in self.widget_names); self.widget_vars[name]=var;tk.Checkbutton(row,text=name,variable=var,command=self.change_widgets,bg=BG,fg=TEXT,selectcolor=CARD,activebackground=BG,activeforeground=TEXT).pack(side='left')
    def choose_custom(self):
        from tkinter import colorchooser
        _,color=colorchooser.askcolor(color=self.custom_accent,parent=self,title='Choose accent')
        if color:self.custom_accent=color;ACCENTS['Custom']=color;self.custom_sample.config(bg=color);self.apply_accent('Custom')
    def change_motion(self,value=None):
        self.star_density=float(self.density_var.get());self.star_motion=float(self.motion_var.get())
        def walk(w):
            for child in w.winfo_children():
                if isinstance(child,Starfield):child.extent=(0,0);child._regen()
                walk(child)
        walk(self);self.save_prefs()
    def reset_motion(self):
        self.density_var.set(100);self.motion_var.set(1);self.change_motion()

    def update_widgets(self):
        for name,card in self.cards.items():
            if name in self.widget_names:card.grid()
            else:card.grid_remove()
        for i,name in enumerate(self.cards):self.dashboard_row.columnconfigure(i,weight=1 if name in self.widget_names else 0)
    def change_widgets(self):
        self.widget_names=[n for n,v in self.widget_vars.items() if v.get()];self.update_widgets();self.save_prefs()
    def text_area(self,p):
        frame=tk.Frame(p,bg=CARD);frame.pack(fill='both',expand=True)
        t=tk.Text(frame,bg=CARD,fg=TEXT,insertbackground=TEXT,wrap='word',relief='flat',bd=0,padx=12,pady=10,font=('Segoe UI',11),height=10,state='disabled'); t.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(frame,command=t.yview);sb.pack(side='right',fill='y');t.config(yscrollcommand=sb.set);return t
    def put_text(self,w,text):
        w.config(state='normal');w.delete('1.0','end');w.insert('1.0',text);w.config(state='disabled')
    def intelligence_page(self):
        p=self.pages['Intelligence'];self.section(p,'SYSTEM INTELLIGENCE','Evidence-based checks on recent samples. These are possible issues, not verified bottlenecks or guaranteed FPS gains.')
        self.intel_text=self.text_area(p)
        self.btn(p,'Refresh analysis',self.refresh_intelligence,True).pack(anchor='w',pady=8)
        self.section(p,'Gaming mode','Temporarily select Quiet sampling and disable stars. Restore your previous settings in one click. Windows power plans remain separately approved in Optimize.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.mode_btn=self.btn(r,'Enable gaming mode',self.toggle_gaming_mode,True);self.mode_btn.pack(side='left');self.btn(r,'Power plan controls',lambda:self.show('Optimize')).pack(side='left',padx=8)
        self.mode_label=self.label(p,'Gaming mode inactive',10,MUTED);self.mode_label.pack(anchor='w',pady=5)
    def findings(self):return diagnostic_findings(self.history,self.last_snapshot,self.health,self.watch_public)
    def refresh_intelligence(self):
        self.put_text(self.intel_text,'\n\n'.join(f'{a}  /  {b}\n{c}' for a,b,c in self.findings()))
    def toggle_gaming_mode(self):
        if self.game_mode_saved:self.end_gaming_mode();return
        self.game_mode_saved=(self.profile,self.stars_enabled);self.apply('Quiet');self.stars_enabled=False;self.star_btn.config(text='Stars: OFF');self.mode_btn.config(text='Restore normal mode');self.mode_label.config(text='Gaming mode active • Quiet profile • Stars off')
    def end_gaming_mode(self):
        if not self.game_mode_saved:return
        profile,stars=self.game_mode_saved;self.game_mode_saved=None;self.stars_enabled=stars;self.star_btn.config(text='Stars: ON' if stars else 'Stars: OFF');self.apply(profile);self.mode_btn.config(text='Enable gaming mode');self.mode_label.config(text='Gaming mode inactive')
    def watch_page(self):
        p=self.pages['Network watch'];self.section(p,'NETWORK WATCH','Opt-in rolling test: one public ICMP probe and, when available, one gateway probe per cycle. Not Fortnite server ping. Stops when you close the app.')
        r=tk.Frame(p,bg=BG);r.pack(fill='x');self.watch_btn=self.btn(r,'Start monitoring',self.toggle_watch,True);self.watch_btn.pack(side='left');self.btn(r,'Export CSV',self.export_watch).pack(side='left',padx=8)
        self.watch_state=self.label(p,'Idle • public target 1.1.1.1',11,MUTED);self.watch_state.pack(anchor='w',pady=8)
        self.watch_summary=self.label(p,'No samples yet.',11,TEXT,anchor='w',justify='left');self.watch_summary.pack(fill='x',pady=8)
        self.watch_graph=Graph(p,[self.watch_public,self.watch_gateway],[CYAN,GREEN],100);self.watch_graph.pack(fill='both',expand=True)
        self.label(p,'CYAN: public   GREEN: gateway   •   Last 120 cycles; missing replies appear as gaps.',10,MUTED).pack(anchor='w',pady=6)
    def toggle_watch(self):
        if self.watch_active:
            self.watch_active=False;self.watch_token+=1;self.watch_btn.config(text='Start monitoring');self.watch_state.config(text='Stopped • retained samples');return
        self.watch_active=True;self.watch_token+=1;token=self.watch_token;self.watch_public.clear();self.watch_gateway.clear();self.watch_events=[];self.watch_gateway_host=None;self.watch_btn.config(text='Stop monitoring');self.watch_state.config(text='Starting monitoring…');self.refresh_watch()
        def run():
            import ipaddress
            gateway=None
            if WIN:
                try:gateway=str(ipaddress.IPv4Address(ps("$r=Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Where-Object {$_.NextHop -ne '0.0.0.0'} | Sort-Object @{Expression={$_.RouteMetric + $_.InterfaceMetric}} | Select-Object -First 1; $r.NextHop")))
                except Exception:pass
            while not self.stop.is_set() and self.watch_active and self.watch_token==token:
                pub=ping_once('1.1.1.1');local=ping_once(gateway) if gateway else None
                self.q.put(('watch_result',(token,gateway,pub,local,datetime.datetime.now().astimezone().isoformat(timespec='seconds')),None))
                for _ in range(10):
                    if self.stop.wait(.5) or not self.watch_active or self.watch_token!=token:return
        threading.Thread(target=run,daemon=True).start()
    def refresh_watch(self):
        def desc(samples):
            z=stats(samples);return f"avg {fmt(z['avg'],' ms',1)} | missing {fmt(z['loss'],'%',1)} | variation {fmt(z['jitter'],' ms',1)}"
        self.watch_summary.config(text='PUBLIC  '+desc(self.watch_public)+'\nGATEWAY  '+(desc(self.watch_gateway) if self.watch_gateway_host else 'Unavailable / not discovered'))
        self.watch_graph.limit=max(100,50*math.ceil(max([v for v in list(self.watch_public)+list(self.watch_gateway) if v is not None]+[1])/50));self.watch_graph.paint()
    def export_watch(self):
        if not self.watch_events:messagebox.showinfo('Network watch','No samples to export.');return
        path=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='network_watch.csv',filetypes=[('CSV','*.csv')]);
        if not path:return
        try:
            with open(path,'w',newline='',encoding='utf-8') as f:
                w=csv.writer(f);w.writerow(['timestamp','public_ms','gateway_ms','gateway']);w.writerows(self.watch_events)
        except OSError as e:messagebox.showerror('Export failed',str(e))
    def assistant_page(self):
        p=self.pages['Assistant'];self.section(p,'Your PC, explained','Start with instant diagnostics. Optional local AI can explain your readings in plain English; it has no system-control tools.')
        r=tk.Frame(p,bg=CARD,padx=16,pady=14);r.pack(fill='x',pady=(0,12));self.label(r,'1   Connect your own local Ollama',14,TEXT,CARD).pack(anchor='w');self.ai_status=self.label(r,'Offline assistant ready • No AI connection required',11,MUTED,CARD,wraplength=810,justify='left');self.ai_status.pack(anchor='w',pady=(6,10));row=tk.Frame(r,bg=CARD);row.pack(fill='x');self.ai_detect=self.btn(row,'Find installed models',self.detect_models,True);self.ai_detect.pack(side='left');self.btn(row,'Ollama setup guide',self.ai_guide).pack(side='left',padx=10)
        self.label(r,'2   Choose a model (smallest downloads listed first)',12,TEXT,CARD).pack(anchor='w',pady=(15,6));self.ai_model=FluidCombo(r,state='readonly',font=('Segoe UI',12));self.ai_model.pack(fill='x',ipady=5);self.ai_model.bind('<<ComboboxSelected>>',lambda e:self.select_ai());self.ai_model_map={}
        self.section(p,'3   Ask a question','Choose a suggested question or type your own. AI inference can compete with games for CPU/GPU resources.')
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(0,12))
        for q,label in [('What might be limiting my FPS?','Low FPS'),('Why might my ping spike?','High ping'),('What can I safely improve?','PC upgrades')]:self.btn(row,label,lambda q=q:self.set_ai_question(q)).pack(side='left',padx=(0,8))
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(0,10));self.ai_question=tk.Entry(row,bg=CARD,fg=TEXT,insertbackground=TEXT,font=('Segoe UI',13),relief='flat');self.ai_question.pack(side='left',fill='x',expand=True,ipady=12);self.ai_question.insert(0,'What might be limiting my performance?');self.ai_question.bind('<Return>',lambda e:self.ask_ai());self.ai_btn=self.btn(row,'Ask AI',self.ask_ai,True);self.ai_btn.pack(side='left',padx=(12,0));self.ai_btn.config(state='disabled')
        self.btn(p,'Explain readings without AI',self.explain_readings).pack(anchor='w',pady=(0,12));self.ai_text=self.text_area(p);self.put_text(self.ai_text,'Welcome! Use the offline explanation now, or connect to your own Ollama service to ask custom questions. No files are read or commands executed by the model.')
    def ai_guide(self):
        if messagebox.askyesno('Local AI setup','Install Ollama separately from its official site, then start it and install a small local chat model in your own Ollama environment. Do not use a service belonging to COREX. Return here and click Find installed models. Open the official download page?'):
            import webbrowser;webbrowser.open('https://ollama.com/download')
    def set_ai_question(self,q):self.ai_question.delete(0,'end');self.ai_question.insert(0,q);self.ai_question.focus_set()
    def detect_models(self):
        if 'ai_models' in self.busy or 'assistant' in self.busy:return
        if not messagebox.askyesno('Connect local AI','Query the installed model list at 127.0.0.1:11434? Only proceed if this is your own Ollama service and not COREX’s dedicated service. No models will be installed or changed.'):return
        self.ai_detect.config(state='disabled');self.ai_btn.config(state='disabled');self.ai_status.config(text='Finding local models…');self.task('ai_models',discover_models)
    def select_ai(self):
        self.ai_selected=self.ai_model_map.get(self.ai_model.get(),'');self.ai_btn.config(state='normal' if self.ai_selected and 'assistant' not in self.busy else 'disabled');self.save_prefs()
    def explain_readings(self):
        self.after_idle(lambda:self.viewport.yview_moveto(1) if self.page=='Assistant' and not hasattr(self,'boost_canvas') else None)
        self.put_text(self.ai_text,'OFFLINE RULE-BASED EXPLANATION\n\n'+'\n\n'.join(f'{b}: {c}' for a,b,c in self.findings())+'\n\nRecord a representative match in Frame Lab before changing settings.')
    def ask_ai(self):
        if 'assistant' in self.busy or 'ai_models' in self.busy:return
        model=self.ai_model_map.get(self.ai_model.get());question=self.ai_question.get().strip()
        if not model or not question:messagebox.showinfo('Local AI','Find installed models, select one and type a question.');return
        if not messagebox.askyesno('Local AI request','Send this question and selected hardware readings to your local Ollama model? Inference can affect game performance.'):return
        snap=self.last_snapshot;g=snap.get('gpu') or {};context={'cpu_percent':snap.get('cpu_percent'),'ram_percent':snap.get('memory_percent'),'gpu_load':g.get('load'),'gpu_temp':g.get('temp'),'system_free_gib':(snap.get('system_drive') or {}).get('free_gib'),'checks':[(a,b) for a,b,c in self.findings()]};self.ai_btn.config(state='disabled');self.ai_detect.config(state='disabled');self.put_text(self.ai_text,'Waiting for the local model…');self.task('assistant',lambda:local_ai(model,question,context))

    def tool_row(self,p,title,detail,actions):
        frame=tk.Frame(p,bg=CARD,padx=18,pady=16);frame.pack(fill='x',pady=7);self.label(frame,title,15,TEXT,CARD).pack(anchor='w');self.label(frame,detail,11,MUTED,CARD,wraplength=830,justify='left').pack(anchor='w',pady=(5,12));row=tk.Frame(frame,bg=CARD);row.pack(fill='x')
        for title,callback in actions:self.btn(row,title,callback).pack(side='left',padx=(0,8))
        return frame
    def performance_page(self):
        p=self.pages['Performance'];self.section(p,'Gaming performance center','Start with a repeatable benchmark, change one setting, then compare. No universal FPS or zero-delay guarantees.')
        frame=self.tool_row(p,'01  Gaming mode','Reduce this app’s own sampling and star animation while playing. Restore the previous settings with one click.',[]);self.perf_mode=self.label(frame,'Normal monitoring',11,CYAN,CARD);self.perf_mode.pack(anchor='w',pady=(0,8));self.perf_btn=self.btn(frame,'Enable gaming mode',self.performance_toggle,True);self.perf_btn.pack(anchor='w')
        self.tool_row(p,'02  Power and graphics','Choose an existing power plan or inspect gaming preferences. Driver-specific changes are not supported in this preview.',[('Power plans',lambda:self.show('Optimize')),('Gaming preferences',lambda:self.open_settings('ms-settings:gaming-gamemode')),('Monitor',lambda:self.show('Display controls'))])
        self.tool_row(p,'03  Display and input','Check refresh rate, display mode, mouse settings and background capture. Refresh rate does not increase rendered FPS; test in-game latency settings such as Reflex where supported.',[('Display',lambda:self.open_settings('ms-settings:display')),('Mouse',lambda:self.open_settings('ms-settings:mousetouchpad')),('Capture FPS',lambda:self.show('Frame lab'))])
        self.tool_row(p,'04  Background load','Find processes competing for CPU and memory. Read-only: no automatic process termination, service disabling or game process modification.',[('Sample CPU usage',self.refresh_cpu_consumers),('Startup apps',lambda:self.open_settings('ms-settings:startupapps')),('View running apps',self.refresh_cpu_consumers)]);self.cpu_note=self.label(p,'Press Sample CPU usage for a one-second sample.',11,MUTED);self.cpu_note.pack(anchor='w',pady=8);self.cpu_table=self.tree(p,[('pid','PID',65),('name','Process',250),('cpu','Total CPU %',125),('ram','RAM MiB',110)],6)
        self.tool_row(p,'05  Measure the result','Compare frame-time captures under the same map, scene and FPS cap. Frame times are not end-to-end input latency.',[('Frame Lab',lambda:self.show('Frame lab')),('Game Hub',lambda:self.show('Game hub')),('Network Watch',lambda:self.show('Network watch'))])
    def update_performance_mode(self):
        active=bool(self.game_mode_saved);self.perf_mode.config(text='Gaming mode active • stars off • 5s sampling' if active else 'Normal monitoring');self.perf_btn.config(text='Restore normal mode' if active else 'Enable gaming mode')
    def performance_toggle(self):self.toggle_gaming_mode();self.update_performance_mode()
    def refresh_cpu_consumers(self):
        if 'cpu_consumers' in self.busy:return
        self.cpu_note.config(text='Sampling process CPU activity…');self.task('cpu_consumers',cpu_consumers)
    def launch_native(self,name):
        if not WIN:messagebox.showinfo('Windows only','This control requires Windows.');return
        if name not in ('taskmgr.exe','ncpa.cpl','devmgmt.msc'):return
        try:os.startfile(name)
        except OSError as e:messagebox.showerror('Unable to open',str(e))
    def adapter_page(self):
        p=self.pages['Adapter settings'];self.section(p,'Wi-Fi & Ethernet control center','Inspect actual driver settings, link speed and DNS. Use native Windows dialogs or the optional supported adapter experiment below. Nothing is applied automatically.')
        self.tool_row(p,'Connection settings','Inspect adapter status below or run a connection test. Driver property changes remain disabled in this preview.',[('Connection tests',lambda:self.show('Network lab pro')),('Network details',lambda:self.show('Network'))])
        self.tool_row(p,'Driver properties','Read adapter driver properties below. Do not force speed/duplex or disable every offload.',[('Read adapter inventory',self.read_adapter_inventory)])
        self.section(p,'Adapter inventory','Inspect reported adapter properties. Select an adapter to see details.')
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(0,10));self.adapter_select=FluidCombo(row,state='readonly',font=('Segoe UI',12));self.adapter_select.pack(side='left',fill='x',expand=True);self.adapter_select.bind('<<ComboboxSelected>>',lambda e:self.render_adapter());self.adapter_refresh=self.btn(row,'Read adapters',self.read_adapter_inventory,True);self.adapter_refresh.pack(side='left',padx=10);self.adapter_data={}
        self.adapter_info=self.label(p,'Click Read adapters to begin.',11,MUTED,wraplength=850,justify='left');self.adapter_info.pack(anchor='w',pady=(0,12))
        self.driver_table=self.tree(p,[('setting','Driver setting',330),('value','Current value',260)],9);self.driver_table.bind('<<TreeviewSelect>>',lambda e:self.driver_hint());self.driver_note=self.label(p,'Select a row for guidance.',11,MUTED,wraplength=830,justify='left');self.driver_note.pack(anchor='w',pady=12)
        panel=self.tool_row(p,'Optional latency experiment','On supported physical adapters only, try disabling standardized Interrupt Moderation. This can reduce packet batching delay but increase CPU load or worsen performance. Windows may restart the adapter; do not use during a match. Requires admin rights; no automatic elevation.',[])
        self.mod_status=self.label(panel,'No experiment active.' if not moderation_backup().exists() else 'Saved original available: restore before another experiment.',11,MUTED,CARD,wraplength=830,justify='left');self.mod_status.pack(anchor='w',pady=(0,10));row=tk.Frame(panel,bg=CARD);row.pack(fill='x');self.mod_apply=self.btn(row,'Try lower batching',self.apply_moderation);self.mod_apply.pack(side='left',padx=(0,10));self.mod_restore=self.btn(row,'Restore original',self.restore_moderation);self.mod_restore.pack(side='left');self.update_mod_buttons()
        self.tool_row(p,'Validate connection changes','Compare gateway versus internet latency. A 100 Mbps link may be enough for games, but a cable/port issue can be worth checking. DNS changes do not directly lower established game-server ping.',[('Network Watch',lambda:self.show('Network watch')),('Ping and trace',lambda:self.show('Network')),('Export settings',self.export_adapter)])
    def update_mod_buttons(self):
        saved=moderation_backup().exists();busy='moderation' in self.busy
        self.mod_apply.config(state='normal' if WIN and not saved and not busy and self.selected_mod_adapter() else 'disabled');self.mod_restore.config(state='normal' if WIN and saved and not busy else 'disabled')
    def selected_mod_adapter(self):
        name=self.adapter_select.get();a=next((a for a in self.adapter_data.get('adapters',[]) if a.get('Name')==name and a.get('HardwareInterface') is True and a.get('Guid')),None)
        if not a:return None
        props=[p for p in self.adapter_data.get('properties',[]) if p.get('Name')==name and p.get('RegistryKeyword')=='*InterruptModeration']
        return a if len(props)==1 else None
    def apply_moderation(self):
        a=self.selected_mod_adapter()
        if not a or 'moderation' in self.busy or moderation_backup().exists():return
        if not messagebox.askyesno('Adapter latency experiment',f"Disable Interrupt Moderation for {a['Name']}? This may briefly disconnect the network and increase CPU load. Original value will be saved before the change. Continue?"):return
        self.mod_status.config(text='Checking and applying selected adapter setting…');self.task('moderation',lambda:change_moderation(a['Guid']));self.update_mod_buttons()
    def restore_moderation(self):
        if 'moderation' in self.busy or not moderation_backup().exists():return
        if not messagebox.askyesno('Restore adapter','Restore the saved original adapter setting? A brief network disconnect is possible.'):return
        self.mod_status.config(text='Restoring original adapter value…');self.task('moderation',lambda:change_moderation(restore=True));self.update_mod_buttons()
    def read_adapter_inventory(self):
        if 'adapter_inventory' in self.busy:return
        self.adapter_refresh.config(state='disabled');self.adapter_info.config(text='Reading Windows adapter metadata…');self.task('adapter_inventory',adapter_inventory)
    def render_adapter(self):
        name=self.adapter_select.get();a=next((a for a in self.adapter_data.get('adapters',[]) if a.get('Name')==name),None);self.driver_table.delete(*self.driver_table.get_children())
        self.update_mod_buttons()
        if not a:return
        dns=next((d.get('ServerAddresses',[]) for d in self.adapter_data.get('dns',[]) if d.get('InterfaceAlias')==name),[]);self.adapter_info.config(text=f'{a.get("InterfaceDescription")}  •  {a.get("Status")}  •  Link {a.get("LinkSpeed")}\nIPv4 DNS: '+', '.join(map(str,dns or [])))
        for item in self.adapter_data.get('properties',[]):
            if item.get('Name')==name:self.driver_table.insert('','end',values=(item.get('DisplayName') or '',item.get('DisplayValue') or ''))
        self.driver_note.config(text='Select a row for guidance. Missing properties depend on driver and permissions.')
    def driver_hint(self):
        sel=self.driver_table.selection()
        if sel:
            v=self.driver_table.item(sel[0],'values');self.driver_note.config(text=adapter_hint(*v))
    def export_adapter(self):
        if not self.adapter_data:messagebox.showinfo('Adapter settings','Read adapters first.');return
        path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='adapter_settings.json',filetypes=[('JSON snapshot','*.json')])
        if path:
            try:Path(path).write_text(json.dumps(self.adapter_data,indent=2),encoding='utf-8')
            except OSError as e:messagebox.showerror('Export failed',str(e))

    def reports(self):
        p=self.pages['Reports']; self.section(p,'Diagnostic snapshot','Export the most recent readings, network results and drive status to a local JSON file. No upload or account connection.'); self.btn(p,'Export snapshot',self.export,True).pack(anchor='w',pady=10); self.report_note=self.label(p,'Reports may contain process-independent device names and hardware information.',11,MUTED,wraplength=700,justify='left'); self.report_note.pack(anchor='w')
    def apply(self,n):
        if self.game_mode_saved and n!='Quiet':self.end_gaming_mode()
        self.profile=n; self.interval={'Gaming':1000,'Balanced':2000,'Quiet':5000}[n]; self.profile_label.config(text='Active profile: '+n); self.save_prefs()
    def task(self,key,fn):
        if key in self.busy:return
        self.busy.add(key)
        def go():
            try: self.q.put((key,fn(),None))
            except Exception as e: self.q.put((key,None,str(e)))
        threading.Thread(target=go,daemon=True).start()
    def refresh_identity(self):
        def get():
            if not WIN:return {'cpu':platform.processor() or platform.machine(),'board':'Windows provider unavailable','os':platform.platform()}
            return json.loads(ps("$c=Get-CimInstance Win32_Processor | Select-Object -First 1; $b=Get-CimInstance Win32_BaseBoard | Select-Object -First 1; $o=Get-CimInstance Win32_OperatingSystem; @{cpu=$c.Name; board=($b.Manufacturer+' '+$b.Product); os=$o.Caption} | ConvertTo-Json -Compress"))
        self.task('identity',get)
    def refresh_adapters(self):
        def get():
            rows=[]
            for name,d in psutil.net_if_stats().items():
                if d.isup:rows.append((name,d.speed,d.mtu))
            return rows
        self.task('adapters',get)
    def trace_route(self):
        if not WIN:
            self.set_route_text('Windows tracert is unavailable on this OS.'); return
        self.route_btn.config(state='disabled'); self.set_route_text('Tracing route…')
        self.task('route',lambda:run_cmd(['tracert','-d','-h','12','-w','700','1.1.1.1'],40).stdout)
    def set_route_text(self,text):
        self.route_text.config(state='normal'); self.route_text.delete('1.0','end'); self.route_text.insert('1.0',text); self.route_text.config(state='disabled')
    def refresh_health(self):
        if 'health' in self.busy:return
        self.healthbtn.config(state='disabled'); self.disk_note.config(text='Reading Windows storage health…'); self.task('health',disk_health)
    def refresh_storage(self):
        self.storage_checked=time.monotonic(); self.task('storage',lambda:psutil.disk_usage(os.environ.get('SystemDrive','C:')+'\\' if WIN else '/'))
    def refresh_processes(self):
        def get():
            rows=[]
            for pr in psutil.process_iter(['pid','name','memory_info']):
                try:
                    d=pr.info; rows.append((d['pid'],d['name'] or '?',d['memory_info'].rss/1024**2 if d['memory_info'] else 0))
                except (psutil.Error,AttributeError):pass
            return sorted(rows,key=lambda x:x[2],reverse=True)[:12]
        self.task('proc',get)
    def start_ping(self):
        if self.ping_active:return
        host=self.target.get(); self.last_ping_host=None; self.samples=[]; self.ping_history.clear(); self.ping_active=True; self.pingbtn.config(state='disabled'); self.pingtext.config(text='Starting test…')
        def test():
            try:
                dest=host
                if host=='Default gateway':
                    dest=ps("$r=Get-NetRoute -DestinationPrefix '0.0.0.0/0' | Where-Object {$_.NextHop -ne '0.0.0.0'} | Sort-Object @{Expression={$_.RouteMetric + $_.InterfaceMetric}} | Select-Object -First 1; $r.NextHop")
                    import ipaddress
                    dest=str(ipaddress.IPv4Address(dest))
                for i in range(10):
                    if self.stop.is_set():break
                    self.q.put(('ping_sample',(dest,ping_once(dest)),None)); self.stop.wait(.35)
                self.q.put(('ping_done',None,None))
            except Exception as e:self.q.put(('ping_done',None,str(e)))
        threading.Thread(target=test,daemon=True).start()
    def collect(self):
        if self.stop.is_set():return
        try:
            cpu=psutil.cpu_percent(None); mem=psutil.virtual_memory(); net=psutil.net_io_counters(); now=time.monotonic(); g=(self.last_gpu or {}) if self.last_gpu_time is not None and now-self.last_gpu_time<max(12,self.interval/1000*3) else {}; load=g.get('load')
            self.cards['CPU LOAD'].set(fmt(cpu,'%'),f'{psutil.cpu_count(logical=True)} logical threads',cpu); self.cards['MEMORY'].set(fmt(mem.percent,'%'),f'{mem.used/GIB:.1f} / {mem.total/GIB:.1f} GiB',mem.percent)
            self.cards['GPU LOAD'].set(fmt(load,'%'),g.get('name','NVIDIA telemetry pending / unavailable'),load)
            self.history[0].append(cpu); self.history[1].append(load); self.history[2].append(mem.percent)
            if net and self.net_prev:
                t,old=self.net_prev; down=rate(old.bytes_recv,net.bytes_recv,now-t); up=rate(old.bytes_sent,net.bytes_sent,now-t); self.netlabel.config(text=f'↓ {human_rate(down)}     ↑ {human_rate(up)}')
            if net:self.net_prev=(now,net)
            self.last_snapshot={'cpu_percent':cpu,'memory_percent':mem.percent,'memory_total_gib':round(mem.total/GIB,2),'gpu':g or None,'system_drive':self.last_storage,'collected_at':time.strftime('%Y-%m-%d %H:%M:%S')}
            freq=psutil.cpu_freq(); self.last_clock=freq.current if freq else None; self.last_cores=psutil.cpu_percent(None,percpu=True); self.last_snapshot['logical_cpu_percent']=self.last_cores; self.last_snapshot['cpu_clock_mhz']=self.last_clock; self.last_snapshot['uptime_seconds']=max(0,int(time.time()-psutil.boot_time())); self.overview_meta.config(text=f'UPTIME  {duration(self.last_snapshot["uptime_seconds"])}   •   {self.profile.upper()} PROFILE   •   GPU {fmt(g.get("temp")," °C")}'); self.hw.config(text=f'{platform.system()} {platform.release()}  •  {platform.machine()}\nCPU: {os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor() or "Name unavailable"}\nThreads: {psutil.cpu_count()}   |   Clock: {fmt(freq.current if freq else None," MHz")}\nGPU: {g.get("name","Unavailable")}   |   Temperature: {fmt(g.get("temp")," °C")}\nVRAM: {fmt(g.get("used")," MiB")} / {fmt(g.get("total")," MiB")}\nRAM: {mem.used/GIB:.1f} / {mem.total/GIB:.1f} GiB')
            self.clock.config(text=time.strftime('%a  %H:%M:%S')); self.status.config(text=f'Live sampling • {self.interval/1000:g}s interval • {self.profile} profile • Local only')
            if self.page=='Overview':self.graphs[0].paint()
            if self.page=='Intelligence':self.refresh_intelligence()
            self.task('gpu',gpu_query)
            if self.page=='Hardware':self.refresh_processes(); self.draw_cores()
            if self.recording:
                self.session_rows.append({'timestamp':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'elapsed_s':round(now-self.session_start,3),'cpu':cpu,'gpu':load,'ram':mem.percent,'gpu_temp':g.get('temp'),'vram':g.get('used'),'clock':self.last_clock})
                if len(self.session_rows)>=7200:self.end_record(limit=True)
                elif self.page=='Session lab':self.update_session()
            if now-self.storage_checked>=30:self.refresh_storage()
        except Exception as e:self.status.config(text='Telemetry error: '+str(e))
        self.after(self.interval,self.collect)
    def poll(self):
        if self.stop.is_set():return
        while True:
            try:k,v,e=self.q.get_nowait()
            except queue.Empty:break
            self.busy.discard(k)
            if k=='watch_result':
                token,gateway,pub,local,stamp=v
                if token==self.watch_token and self.watch_active:
                    self.watch_gateway_host=gateway;self.watch_public.append(pub);self.watch_gateway.append(local);self.watch_events.append((stamp,pub,local,gateway));self.watch_events=self.watch_events[-7200:];self.watch_state.config(text=f'Monitoring • {len(self.watch_public)} recent cycles • {gateway or "gateway unavailable"}');self.refresh_watch()
            elif k=='ai_models':
                self.ai_detect.config(state='normal');self.ai_models=v or [];self.ai_model_map={f'{name}  |  {size/GIB:.2f} GiB on disk':name for name,size in self.ai_models};self.ai_model.config(values=list(self.ai_model_map));self.ai_model.set(next((k for k,n in self.ai_model_map.items() if n==self.ai_selected),next(iter(self.ai_model_map),'')));self.select_ai();self.ai_status.config(text=('Connection unavailable: '+e+'. Open Ollama setup guide or use offline explanations.') if e else f'{len(self.ai_models)} local model(s) found. '+('Choose a model below.' if self.ai_models else 'Install a local chat model in your own Ollama environment first.'))
            elif k=='assistant':
                self.ai_detect.config(state='normal');self.ai_btn.config(state='normal' if self.ai_selected else 'disabled');self.put_text(self.ai_text,'Local AI unavailable: '+e if e else 'LOCAL MODEL RESPONSE — verify suggestions\n\n'+v);self.after_idle(lambda:self.viewport.yview_moveto(1) if self.page=='Assistant' and not hasattr(self,'boost_canvas') else None)
            elif k=='cpu_consumers':
                self.cpu_table.delete(*self.cpu_table.get_children());self.cpu_note.config(text='Sample failed: '+e if e else 'Latest one-second sample • CPU normalized across logical processors.')
                for pid,name,cpu,ram in v or []:self.cpu_table.insert('','end',values=(pid,name,f'{cpu:.1f}',f'{ram:.1f}'))
            elif k=='moderation':
                self.mod_status.config(text='Adapter change failed: '+e+' • If backup exists, use Restore original. Administrator permission may be required.' if e else v);self.update_mod_buttons();self.read_adapter_inventory()
            elif k=='adapter_inventory':
                self.adapter_refresh.config(state='normal');self.adapter_data=v or {};self.adapter_select.config(values=[a['Name'] for a in self.adapter_data.get('adapters',[]) if a.get('Name')]);self.adapter_select.set(next(iter(self.adapter_select.cget('values')),''));self.driver_table.delete(*self.driver_table.get_children());self.adapter_info.config(text='Adapter query failed: '+e if e else 'No adapter data reported.');self.render_adapter()

            elif k=='live_fps':self.live_fps=v;self.live_fps_at=time.monotonic();self.paint_overlay()
            elif k=='identity':
                self.hw_extra.config(text='Device information unavailable: '+e if e else f'{v.get("cpu")}  •  {v.get("board")}\n{v.get("os")}'); self.device_identity=v
            elif k=='adapters':self.adapter_label.config(text='Adapter query failed: '+e if e else ('Active adapters:  '+'  |  '.join(f'{n}: {speed if speed>0 else "unknown"}'+(' Mbps' if speed>0 else '') for n,speed,mtu in v) if v else 'No active adapters reported'))
            elif k=='route':
                self.route_btn.config(state='normal'); self.set_route_text(e or v or 'No output.'); self.route_text.see('end')
            elif k=='scan_progress':
                count,size,skipped=v;self.scan_total.config(text=f'{size/GIB:.2f} GiB  •  {count:,} files scanned')
            elif k=='scan':
                self.scan_btn.config(state='normal'); self.scan_cancel_btn.config(state='disabled')
                if e:self.scan_note.config(text='Scan failed: '+e)
                else:
                    self.scan_total.config(text=f"{v['bytes']/GIB:.2f} GiB  •  {v['count']:,} files")
                    self.scan_note.config(text=f"{'Partial scan' if v['partial'] else 'Scan complete'} • {v['skipped']:,} skipped • {v['seconds']:.1f}s • {v['root']}")
                    for size,name in v['folders']:self.scan_table.insert('','end',values=(name,f'{size/GIB:.3f}'))
                    for size,path in v['files']:
                        iid=self.file_table.insert('','end',values=(path,f'{size/1024**2:.2f}'));self.scan_paths[iid]=path
            elif k in ('power','power_change'):
                self.power_refresh.config(state='normal');self.power_restore.config(state='normal' if WIN and POWER_BACKUP.exists() else 'disabled')
                if e:self.power_note.config(text='Power control unavailable: '+e);self.power_apply.config(state='disabled')
                else:
                    active,plans=v;self.power_choices={f'{name} | {guid}':guid for guid,name in plans.items()};self.power_select.config(values=list(self.power_choices));self.power_select.set(next((key for key,value in self.power_choices.items() if value==active),''));self.power_note.config(text='Active: '+plans.get(active,active)+(' • Original plan saved for restore.' if POWER_BACKUP.exists() else ' • No pending restore.'));self.power_apply.config(state='normal')
            elif k=='capture':
                self.live_fps=None;self.live_fps_at=0;self.paint_overlay();self.capture_end=None;self.capture_btn.config(state='normal',text='Record FPS');self.frame_import_btn.config(state='normal')
                if e:self.capture_note.config(text='Capture failed: '+e)
                else:
                    self.frame_groups=v['groups'];self.frame_selector.config(values=list(self.frame_groups));self.frame_selector.set(next(iter(self.frame_groups),''));self.frame_note.config(text='Captured game presentation intervals. Select the appropriate process and swap chain.');self.capture_note.config(text='Saved: '+v['path']);self.update_frames()
            elif k=='frames':
                self.frame_import_btn.config(state='normal'); self.frame_groups=v or {}; self.frame_selector.config(values=list(self.frame_groups)); self.frame_note.config(text=e or 'Select a capture stream. Presented frames are not necessarily displayed frames.'); self.frame_selector.set(next(iter(self.frame_groups),'')); self.update_frames()
            elif k=='gpu':self.last_gpu=v; self.last_gpu_time=time.monotonic() if v else None
            elif k=='storage':
                if v:
                    self.last_storage={'free_gib':round(v.free/GIB,2),'total_gib':round(v.total/GIB,2),'used_percent':v.percent}; self.cards['SYSTEM DRIVE'].set(f'{v.free/GIB:.1f} GiB',f'{v.percent:.1f}% used',v.percent)
                else:self.cards['SYSTEM DRIVE'].set('Unavailable',e or '')
            elif k=='proc':
                self.proc.delete(*self.proc.get_children())
                for pid,name,ram in v or []:self.proc.insert('','end',values=(pid,name,f'{ram:.1f}'))
            elif k=='health':
                self.healthbtn.config(state='normal'); self.health=v; self.disk_table.delete(*self.disk_table.get_children()); self.virtual_table.delete(*self.virtual_table.get_children())
                if e:
                    self.alert.config(text='Drive health unavailable — not a clean bill of health.',fg=AMBER); self.disk_note.config(text='Provider error: '+e); continue
                disks=v.get('physical',[]); bad=[]
                for d in disks:
                    a=risk(d); self.disk_table.insert('','end',values=(d.get('name'),d.get('media'),a,d.get('status')),tags=(a,));
                    if a=='CRITICAL':bad.append(d.get('name','Drive'))
                for d in v.get('virtual',[]):self.virtual_table.insert('','end',values=(d.get('name'),d.get('health'),d.get('status'),d.get('resiliency')))
                if bad:self.alert.config(text='CRITICAL STORAGE ALERT: '+', '.join(bad)+' • Stop writing to affected drives; prioritize backups.',fg=RED)
                elif not disks or any(risk(d)!='HEALTHY (reported)' for d in disks):self.alert.config(text='Storage health incomplete or warning reported. Review Storage health.',fg=AMBER)
                else:self.alert.config(text='No physical drive fault reported. This does not guarantee drive integrity.',fg=GREEN)
                self.disk_note.config(text='Checked '+time.strftime('%H:%M:%S')+' • Provider status only; Simple Storage Spaces have no redundancy.')
            elif k=='ping_sample':
                host,x=v; self.samples.append(x); self.ping_history.append(x); s=stats(self.samples); self.pg.limit=max(100,50*int(math.ceil(max([z for z in self.samples if z is not None]+[1])/50))); self.pg.paint(); self.pingtext.config(text=f'{host}  •  {len(self.samples)}/10 probes\nAverage {fmt(s["avg"]," ms",1)}   |   Min {fmt(s["min"]," ms",1)}   |   Max {fmt(s["max"]," ms",1)}\nLoss / no measured reply {fmt(s["loss"],"%",1)}   |   Avg adjacent reply variation {fmt(s["jitter"]," ms",1)}'); self.last_ping_host=host
            elif k=='ping_done':self.ping_active=False; self.pingbtn.config(state='normal'); self.pingnote.config(text='Test error: '+e if e else 'Test complete • No reply can also mean ICMP is blocked. Graph gaps are unmeasured probes.')
        self.paint_overlay();self.after(100,self.poll)
    def export(self):
        path=filedialog.asksaveasfilename(defaultextension='.json',initialfile='command_center_report.json',filetypes=[('JSON report','*.json')]);
        if not path:return
        data={'version':VERSION,'telemetry':self.last_snapshot,'storage_health':self.health,'network':{'host':getattr(self,'last_ping_host',None),'samples_ms':self.samples,'summary':stats(self.samples)},'profile':self.profile,'session_summary':summarize_session(self.session_rows),'session_samples':len(self.session_rows)}
        try:Path(path).write_text(json.dumps(data,indent=2),encoding='utf-8'); self.report_note.config(text='Saved: '+path)
        except OSError as e:messagebox.showerror('Export failed',str(e))
    def close(self):
        if 'moderation' in self.busy:messagebox.showinfo('Adapter operation','Allow the current adapter operation to finish before closing.');return
        if self.power_busy() and 'power_change' in self.busy:messagebox.showinfo('Power operation','Wait for the current power-plan operation to finish.');return
        if 'capture' in self.busy:messagebox.showinfo('Recording active','Allow the timed PresentMon capture to finish before closing.');return
        self.watch_active=False;self.scan_cancel.set();self.stop.set();self.destroy()


# INFINITY additions: no process injection, no unattended Windows mutations.
def connection_assessment(public, gateway, gateway_known):
    p=stats(public); g=stats(gateway)
    if len(public)<8: return None,'Collect at least eight probe cycles.'
    if p['avg'] is None: return None,'No public ICMP replies; connectivity or ICMP filtering is possible.'
    score=round(max(0,100-min(60,p['loss']*2)-min(40,(p['jitter'] or 0)*2)))
    if gateway_known and len(gateway)>=8:
        if g['avg'] is None: detail='Gateway is not answering ICMP; location of the problem is uncertain.'
        elif g['loss']>=10 or (g['jitter'] or 0)>8: detail='Gateway replies are unstable. Check local connection, cable, Wi-Fi or gateway ICMP handling.'
        elif p['loss']>=10 or (p['jitter'] or 0)>15: detail='Gateway replies are steadier than public replies. Investigate upstream congestion/routing or ICMP handling.'
        else: detail='Recent probes are relatively consistent; this does not prove game-server stability.'
    else: detail='Gateway unavailable; cannot distinguish local from upstream conditions.'
    return score,detail


def choose_running_game(games,names):
    names={n.casefold() for n in names if isinstance(n,str)}
    return next((g for g in games if g['exe'].casefold() in names),None)


def ai_stream(model,messages,cancel,emit,mode='Fast',metrics=None):
    import http.client
    if not re.fullmatch(r'[A-Za-z0-9_.:/-]{1,120}',model) or 'cloud' in model.lower():raise ValueError('Choose an installed local model.')
    limits={'Instant':(96,1024),'Fast':(192,2048),'Balanced':(384,3072),'Advanced':(640,4096)}
    tokens,ctx=limits.get(mode,limits['Fast']);payload={'model':model,'stream':True,'messages':messages,'options':{'num_predict':tokens,'num_ctx':ctx},'keep_alive':'2m'}
    if model.startswith(('qwen3:','qwen3.5:')):payload['think']=False
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=30)
    result=[]; size=0
    try:
        if cancel.is_set():return ''
        conn.request('POST','/api/chat',body=json.dumps(payload),headers={'Content-Type':'application/json'})
        resp=conn.getresponse()
        if resp.status!=200:raise RuntimeError('Local API returned HTTP '+str(resp.status))
        while not cancel.is_set():
            line=resp.readline(1024*1024)
            if not line:break
            data=json.loads(line)
            if data.get('error'):raise RuntimeError(str(data['error'])[:300])
            part=data.get('message',{}).get('content','')
            if isinstance(part,str) and part:
                size+=len(part)
                if size>30000:raise RuntimeError('Response length limit reached.')
                if cancel.is_set():break
                result.append(part);emit(part)
            if data.get('done'):
                if metrics is not None and data.get('eval_duration',0)>0:metrics(data.get('eval_count',0)*1e9/data['eval_duration'])
                break
        if not result and not cancel.is_set():raise RuntimeError('No text returned. Try a different local chat model.')
        return ''.join(result)
    finally:conn.close()


def primary_refresh():
    if not WIN:return 'Unavailable on this OS'
    try:
        import ctypes
        from ctypes import wintypes
        user=ctypes.windll.user32;gdi=ctypes.windll.gdi32
        user.GetDC.argtypes=[wintypes.HWND];user.GetDC.restype=wintypes.HDC
        user.ReleaseDC.argtypes=[wintypes.HWND,wintypes.HDC];gdi.GetDeviceCaps.argtypes=[wintypes.HDC,ctypes.c_int]
        dc=user.GetDC(None)
        if not dc:return 'Unavailable'
        try:hz=gdi.GetDeviceCaps(dc,116)
        finally:user.ReleaseDC(None,dc)
        return f'{hz} Hz (OS reported)' if hz>1 else 'Unavailable / default refresh'
    except Exception:return 'Unavailable'


class InfinityApp(App):
    def __init__(self):
        self.infinity_path=BASE/'infinity.json';self.inf={};self.inf_queue=queue.Queue();self.auto_owned=False;self.auto_watch_owned=False;self.auto_record_owned=False;self.running_game=None;self.misses=0;self.game_scan=False;self.ai_running=False;self.ai_cancel=threading.Event();self.chat=[];self.alerts_seen={};self.reaction_token=0;self.reaction_state='idle';self.reaction_values=[];self.motion_times=[];self.motion_start=None
        try:self.inf=json.loads(self.infinity_path.read_text());assert isinstance(self.inf,dict)
        except (OSError,ValueError,AssertionError):self.inf={}
        super().__init__();self.title('COMMAND CENTER | INFINITY');self.after(500,self.infinity_tick);self.after(500,self.game_detection_tick)
    def save_infinity(self):
        self.inf.update(auto=bool(self.auto_var.get()),watch=bool(self.auto_net.get()),record=bool(self.auto_record.get()),alerts=bool(self.alert_var.get()),quick=[v.get() for v in self.quick_vars]);
        try:BASE.mkdir(parents=True,exist_ok=True);tmp=self.infinity_path.with_suffix('.tmp');tmp.write_text(json.dumps(self.inf,indent=2));os.replace(tmp,self.infinity_path)
        except OSError as e:self.status.config(text='Infinity settings save failed: '+str(e))
    def make_ui(self):
        super().make_ui()
        extra={'Home':['Quick actions','Alerts'],'Gaming':['Smart boost','Latency lab','Benchmark lab'],'Connection':['Connection intelligence'],'Preferences':['Restore center']}
        for group,names in extra.items():
            self.groups[group].extend(names)
            for name in names:self.pages[name]=Starfield(self.host,count=100)
        self.auto_var=tk.BooleanVar(value=bool(self.inf.get('auto',False)));self.auto_net=tk.BooleanVar(value=bool(self.inf.get('watch',False)));self.auto_record=tk.BooleanVar(value=bool(self.inf.get('record',False)));self.alert_var=tk.BooleanVar(value=bool(self.inf.get('alerts',False)))
        self.quick_page();self.boost_page();self.latency_page();self.benchmark_page();self.connection_page();self.restore_page();self.alert_page()
        self.tool_row(self.pages['Overview'],'INFINITY  /  Quick access','Start with the tools you use most. Customize shortcuts in Quick actions.',[('Quick actions',lambda:self.show('Quick actions')),('Smart boost',lambda:self.show('Smart boost')),('Latency lab',lambda:self.show('Latency lab'))])
        self.show('Overview');self.apply_accent(self.accent_name,save=False)
    def show(self,n):
        super().show(n)
        if n=='Benchmark lab':self.refresh_benchmarks()
        elif n=='Restore center':self.refresh_restore()
        elif n=='Connection intelligence':self.refresh_connection()
    def check(self,p,text,var,command):
        w=tk.Checkbutton(p,text=text,variable=var,command=command,bg=BG,fg=TEXT,activebackground=BG,activeforeground=TEXT,selectcolor=CARD,font=('Segoe UI',12),anchor='w');w.pack(fill='x',pady=7);return w
    def quick_page(self):
        p=self.pages['Quick actions'];self.section(p,'Make it yours','Choose four shortcuts. All selections save locally.');choices=['Smart boost','Frame lab','Network watch','Latency lab','Assistant','Restore center','Storage analyzer','Adapter settings','Benchmark lab','Intelligence','Overlay','Performance'];defaults=['Smart boost','Frame lab','Network watch','Assistant'];saved=self.inf.get('quick',defaults);saved=saved if isinstance(saved,list) and len(saved)==4 else defaults;self.quick_vars=[]
        for i in range(4):
            row=tk.Frame(p,bg=CARD,padx=18,pady=14);row.pack(fill='x',pady=7);v=tk.StringVar(value=saved[i] if saved[i] in choices else defaults[i]);self.quick_vars.append(v);self.label(row,f'0{i+1}',14,CYAN,CARD).pack(side='left',padx=(0,16));c=FluidCombo(row,textvariable=v,state='readonly',values=choices,font=('Segoe UI',12));c.pack(side='left',fill='x',expand=True,ipady=6);c.bind('<<ComboboxSelected>>',lambda e:self.save_infinity());self.btn(row,'Open',lambda v=v:self.show(v.get()),True).pack(side='right',padx=(12,0))
    def boost_page(self):
        p=self.pages['Smart boost'];self.section(p,'Smart Game Boost','Opt in to exact process-name detection from Game Hub. No automatic Windows changes. The boost restores the app’s normal profile when your game exits.');self.boost_status=self.label(p,'Ready',20,CYAN,wraplength=760,justify='left');self.boost_status.pack(anchor='w',pady=12);self.check(p,'Automatically detect saved games (every 5 seconds)',self.auto_var,self.auto_changed);self.check(p,'Start Network Watch with automatic boost (public ICMP probes)',self.auto_net,self.save_infinity);self.check(p,'Record hardware telemetry with automatic boost (in memory)',self.auto_record,self.save_infinity);row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=12);self.btn(row,'Manual gaming mode',self.manual_boost,True).pack(side='left');self.btn(row,'Manage game profiles',lambda:self.show('Game hub')).pack(side='left',padx=8);self.section(p,'What boost does','Quiet sampling, disabled star motion, optional diagnostics. The configured game capture target is prepared, but PresentMon recording is still manual. Power plan and adapter changes remain separately approved.');self.btn(p,'Restore center',lambda:self.show('Restore center')).pack(anchor='w')
    def auto_changed(self):
        if not self.auto_var.get():self.finish_auto()
        self.save_infinity()
    def apply(self,n):
        if self.auto_owned and n!='Quiet' and self.game_mode_saved:
            self.auto_var.set(False);self.finish_auto();self.save_infinity()
        super().apply(n)
    def toggle_gaming_mode(self):
        if self.auto_owned:
            self.auto_var.set(False);self.finish_auto();self.save_infinity();return
        super().toggle_gaming_mode()
    def toggle_watch(self):
        if self.auto_watch_owned:self.auto_watch_owned=False
        super().toggle_watch()
    def toggle_record(self):
        if self.auto_record_owned:self.auto_record_owned=False
        super().toggle_record()
    def manual_boost(self):
        if self.auto_owned:self.auto_var.set(False);self.finish_auto();self.save_infinity()
        else:self.performance_toggle()
    def game_detection_tick(self):
        if self.stop.is_set():return
        if self.auto_var.get() and not self.game_scan:
            self.game_scan=True;games=[dict(g) for g in self.games]
            def work():
                try:self.inf_queue.put(('game',choose_running_game(games,(p.info.get('name') for p in psutil.process_iter(['name']))),None))
                except Exception as e:self.inf_queue.put(('game',None,str(e)))
            threading.Thread(target=work,daemon=True).start()
        self.after(5000,self.game_detection_tick)
    def detected(self,game,error=None):
        self.game_scan=False
        if not self.auto_var.get():return
        if error:self.boost_status.config(text='Process detection unavailable: '+error);return
        if game:
            self.misses=0;new_game=self.running_game!=game['name'];self.running_game=game['name']
            if not self.game_mode_saved and not self.auto_owned:
                self.toggle_gaming_mode();self.auto_owned=True
                if self.auto_net.get() and not self.watch_active:self.toggle_watch();self.auto_watch_owned=True
                if self.auto_record.get() and not self.recording and not self.session_rows:self.toggle_record();self.auto_record_owned=self.recording
            if new_game and not {'capture','frames'}&self.busy:self.capture_target.set(game['exe']);self.capture_length.set(str(game['duration']))
        else:
            self.misses+=1
            if self.misses>=2:self.finish_auto();self.running_game=None
    def finish_auto(self):
        if self.auto_owned and self.game_mode_saved:self.end_gaming_mode()
        if self.auto_watch_owned and self.watch_active:self.toggle_watch()
        if self.auto_record_owned and self.recording:self.end_record()
        self.auto_owned=self.auto_watch_owned=self.auto_record_owned=False;self.running_game=None;self.misses=0;self.update_performance_mode()
    def latency_page(self):
        p=self.pages['Latency lab'];self.section(p,'Latency Lab','Measure application-level input events and reaction time. Neither test measures USB polling directly or end-to-end input latency.');self.section(p,'Reaction time','Click the target after it turns green. Five trials are enough for a rough practice average.');self.react=tk.Canvas(p,height=155,bg=CARD,highlightthickness=0);self.react.pack(fill='x');self.react.bind('<Configure>',lambda e:self.draw_reaction());self.react.bind('<Button-1>',lambda e:self.reaction_click());self.reaction_note=self.label(p,'Click the target to start.',12,MUTED);self.reaction_note.pack(anchor='w',pady=8);self.btn(p,'Reset trials',self.reset_reaction).pack(anchor='w');self.section(p,'Mouse event delivery','Start a five-second test, then continuously move your mouse around inside the test area. Tk/Windows may coalesce events; the result is not your mouse’s hardware polling rate.');self.motion_pad=tk.Canvas(p,height=135,bg=CARD,highlightthickness=1,highlightbackground=LINE);self.motion_pad.pack(fill='x');self.motion_pad.bind('<Configure>',lambda e:self.motion_pad.create_text(e.width/2,40,text='Move mouse here during test',fill=MUTED,tags='hint') if not self.motion_pad.find_withtag('hint') else self.motion_pad.coords('hint',e.width/2,40));self.motion_pad.bind('<Motion>',self.motion_event);self.motion_note=self.label(p,'Ready',12,MUTED);self.motion_note.pack(anchor='w',pady=8);self.btn(p,'Start 5-second test',self.start_motion,True).pack(anchor='w');self.section(p,'Display and frame pacing','Read your actual refresh rate in Command Center. Use Frame Lab for measured presentation intervals.');row=tk.Frame(p,bg=BG);row.pack(fill='x');self.btn(row,'Advanced display',lambda:self.open_settings('ms-settings:display-advanced')).pack(side='left');self.btn(row,'Frame Lab',lambda:self.show('Frame lab')).pack(side='left',padx=8);self.refresh_note=self.label(p,'Primary display refresh: '+primary_refresh(),11,MUTED);self.refresh_note.pack(anchor='w',pady=10);self.btn(p,'Refresh display reading',lambda:self.refresh_note.config(text='Primary display refresh: '+primary_refresh())).pack(anchor='w')
    def draw_reaction(self):
        c=self.react;c.delete('all');w=c.winfo_width();h=c.winfo_height();color={'idle':'#151515','wait':'#352020','go':'#176b48'}[self.reaction_state];c.create_polygon(rounded_points(2,2,w-2,h-2,20),smooth=True,fill=color,outline=LINE);c.create_text(w/2,h/2,text={'idle':'CLICK TO START','wait':'WAIT FOR GREEN','go':'CLICK NOW'}[self.reaction_state],fill=TEXT,font=('Segoe UI',20,'bold'))
    def reset_reaction(self):self.reaction_token+=1;self.reaction_values=[];self.reaction_state='idle';self.draw_reaction();self.reaction_note.config(text='Click the target to start.')
    def reaction_click(self):
        if self.reaction_state=='idle':
            self.reaction_state='wait';self.reaction_token+=1;t=self.reaction_token;self.draw_reaction();self.after(random.randint(1500,4500),lambda:self.reaction_go(t));return
        if self.reaction_state=='wait':self.reaction_note.config(text='Too early. Try again.')
        else:
            ms=(time.perf_counter()-self.reaction_at)*1000;self.reaction_values.append(ms);self.reaction_note.config(text=f'Last {ms:.0f} ms  |  Average {sum(self.reaction_values)/len(self.reaction_values):.0f} ms  |  {len(self.reaction_values)} trials')
        self.reaction_state='idle';self.reaction_token+=1;self.draw_reaction()
    def reaction_go(self,t):
        if t!=self.reaction_token or self.reaction_state!='wait':return
        self.reaction_state='go';self.draw_reaction();self.react.update_idletasks();self.reaction_at=time.perf_counter()
    def start_motion(self):
        if self.motion_start is not None:return
        self.motion_times=[];self.motion_start=time.perf_counter();self.motion_note.config(text='Recording… move continuously inside the area.');self.after(5000,self.finish_motion)
    def motion_event(self,e):
        if self.motion_start is not None and time.perf_counter()-self.motion_start<=5:self.motion_times.append(time.perf_counter())
    def finish_motion(self):
        n=len(self.motion_times);self.motion_start=None;self.motion_note.config(text=f'{n} delivered events / 5 seconds ≈ {n/5:.1f} events/s. Not hardware Hz.' if n else 'No mouse motion received. Repeat inside the test area.')
    def benchmark_page(self):
        p=self.pages['Benchmark lab'];self.section(p,'Benchmark archive','Compare identical scenes and game settings. Presented frames are not necessarily displayed frames. Existing saved captures appear here.');self.bench_filter=tk.StringVar(value='All');row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=8);self.bench_combo=FluidCombo(row,state='readonly',textvariable=self.bench_filter);self.bench_combo.pack(side='left',ipady=5);self.bench_combo.bind('<<ComboboxSelected>>',lambda e:self.refresh_benchmarks());self.btn(row,'Save current capture',self.archive_capture,True).pack(side='left',padx=8);self.btn(row,'Export CSV',self.export_benchmarks).pack(side='left');self.archive=self.tree(p,[('date','Date',160),('game','Process',240),('fps','Avg FPS',90),('low','1% low',90),('p99','P99 ms',85)],8);self.archive.configure(selectmode='extended');self.btn(p,'Compare two selected',self.compare_archive).pack(anchor='w',pady=8);self.archive_note=self.label(p,'Ctrl+click two rows to compare.',12,MUTED,wraplength=800,justify='left');self.archive_note.pack(anchor='w',pady=10)
    def refresh_benchmarks(self):
        choices=['All']+sorted(set(b['game'] for b in self.benchmarks));self.bench_combo.config(values=choices)
        if self.bench_filter.get() not in choices:self.bench_filter.set('All')
        self.archive.delete(*self.archive.get_children())
        for i,b in enumerate(self.benchmarks):
            if self.bench_filter.get() in ('All',b['game']):self.archive.insert('','end',iid=str(i),values=(b['date'],b['game'],f"{b['fps']:.1f}",f"{b['low']:.1f}",f"{b['p99']:.2f}"))
    def archive_capture(self):self.save_bench();self.refresh_benchmarks();self.archive_note.config(text=self.bench_note.cget('text'))
    def compare_archive(self):
        ids=self.archive.selection()
        if len(ids)!=2:self.archive_note.config(text='Choose exactly two rows.');return
        a,b=[self.benchmarks[int(i)] for i in sorted(ids,key=int)];self.archive_note.config(text=('Different game processes — comparison may be misleading.\n' if a['game'].casefold()!=b['game'].casefold() else '')+f"Older → newer: average FPS {b['fps']:.1f} → {a['fps']:.1f} ({(a['fps']/b['fps']-1)*100:+.1f}%)\n1% low {a['low']-b['low']:+.1f} FPS  |  P99 {a['p99']-b['p99']:+.2f} ms. Compare repeatable conditions.")
    def export_benchmarks(self):
        path=filedialog.asksaveasfilename(defaultextension='.csv',initialfile='benchmark_archive.csv',filetypes=[('CSV','*.csv')]);
        if path:
            try:
                with open(path,'w',newline='',encoding='utf-8') as f:
                    w=csv.DictWriter(f,fieldnames=['date','game','fps','low','p99','count','seconds'],extrasaction='ignore');w.writeheader();w.writerows(self.benchmarks)
            except OSError as e:messagebox.showerror('Export failed',str(e))
    def connection_page(self):
        p=self.pages['Connection intelligence'];self.section(p,'Connection intelligence','Consistency score based on recent public ICMP missing replies and variation only; not a speed test, game-server ping or service-quality rating.');self.connection_score=self.label(p,'— / 100',28,CYAN);self.connection_score.pack(anchor='w',pady=10);self.connection_detail=self.label(p,'Start Network Watch first.',13,TEXT,wraplength=800,justify='left');self.connection_detail.pack(anchor='w',pady=10);self.connection_links=self.label(p,'Adapter link speeds not checked.',12,MUTED,wraplength=800,justify='left');self.connection_links.pack(anchor='w',pady=10);self.tool_row(p,'Investigate','Compare gateway and public probe readings, inspect driver settings, and verify negotiated link speed.',[('Network Watch',lambda:self.show('Network watch')),('Adapter settings',lambda:self.show('Adapter settings')),('Refresh adapters',self.refresh_links)]);self.btn(p,'Open route tracing',lambda:self.show('Network')).pack(anchor='w',pady=8)
    def refresh_links(self):
        try:
            lines=[f'{n}: {s.speed} Mbps'+(' — check cable/port if 100 Mbps is unexpected' if s.speed==100 else '') for n,s in psutil.net_if_stats().items() if s.isup and s.speed>0];self.connection_links.config(text='\n'.join(lines) or 'No negotiated link speeds reported.')
        except Exception as e:self.connection_links.config(text='Adapter readings unavailable: '+str(e))
    def refresh_connection(self):
        score,detail=connection_assessment(self.watch_public,self.watch_gateway,bool(self.watch_gateway_host));self.connection_score.config(text='— / 100' if score is None else f'{score} / 100');self.connection_detail.config(text=detail);self.refresh_links()
    def restore_page(self):
        p=self.pages['Restore center'];self.section(p,'Restore center','Only changes made through supported Command Center controls have restore data. Native Windows settings changed outside this app are not tracked.');self.restore_state=self.label(p,'Checking saved restore points…',13,TEXT,wraplength=800,justify='left');self.restore_state.pack(anchor='w',pady=12);self.tool_row(p,'Gaming mode','End automated boost and return to the original app settings.',[('Restore app mode',self.restore_app_mode)]);self.tool_row(p,'Windows power plan','Restore saved original power plan with confirmation.',[('Restore power plan',self.restore_power),('Power controls',lambda:self.show('Optimize'))]);self.tool_row(p,'Network experiment','Restore the saved Interrupt Moderation value; adapter may briefly disconnect.',[('Restore adapter',self.restore_moderation),('Adapter settings',lambda:self.show('Adapter settings'))]);self.btn(p,'Refresh restore status',self.refresh_restore).pack(anchor='w');self.section(p,'Recent change outcomes','Local history of supported power-plan and adapter operations in INFINITY. Older backups remain available.');self.restore_history=self.text_area(p);self.render_restore_history()
    def render_restore_history(self):
        rows=self.inf.get('changes',[]);rows=rows if isinstance(rows,list) else [];self.put_text(self.restore_history,'\n'.join(str(r) for r in rows[-30:]) or 'No recorded operations.')
    def task(self,key,fn):
        if key not in ('power_change','moderation'):return super().task(key,fn)
        def logged():
            try:
                result=fn();self.inf_queue.put(('change',key+' completed',None));return result
            except Exception:
                self.inf_queue.put(('change',key+' failed — check restore status',None));raise
        return super().task(key,logged)
    def restore_app_mode(self):
        self.auto_var.set(False);self.finish_auto();self.end_gaming_mode();self.update_performance_mode();self.save_infinity();self.refresh_restore()
    def refresh_restore(self):self.restore_state.config(text=f"App gaming mode: {'ACTIVE' if self.game_mode_saved else 'off'}\nPower plan backup: {'available' if POWER_BACKUP.exists() else 'none'}\nAdapter backup: {'available' if moderation_backup().exists() else 'none'}")
    def alert_page(self):
        p=self.pages['Alerts'];self.section(p,'Smart alerts','Optional in-app alerts from recent telemetry. No background notification service or external uploads.');self.check(p,'Enable in-app alerts',self.alert_var,self.save_infinity);self.alert_text=self.text_area(p);self.put_text(self.alert_text,'No alerts recorded.');self.btn(p,'Clear alert history',self.clear_alerts).pack(anchor='w',pady=10)
    def clear_alerts(self):self.alerts_seen={};self.put_text(self.alert_text,'Alert history cleared.')
    def assistant_page(self):
        super().assistant_page();p=self.pages['Assistant'];row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=10,before=self.ai_text.master);self.ai_stop=self.btn(row,'Stop response',self.stop_ai);self.ai_stop.pack(side='left');self.ai_stop.config(state='disabled');self.btn(row,'New conversation',self.new_chat).pack(side='left',padx=8);self.btn(row,'Copy setup command',self.copy_model_setup).pack(side='left');self.label(p,'Stop cancels further displayed text; the local request may take time to exit. Chat history stays in memory only.',10,MUTED,wraplength=800,justify='left').pack(anchor='w')
    def copy_model_setup(self):
        if messagebox.askyesno('Optional local model','Copy “ollama pull qwen2.5:1.5b” for use in your own separate Ollama environment? This only copies a command. Do not run it against a dedicated COREX service. Model download uses disk space.'):
            self.clipboard_clear();self.clipboard_append('ollama pull qwen2.5:1.5b');self.ai_status.config(text='Command copied. Run only in your own Ollama environment, then Find installed models.')
    def new_chat(self):
        if self.ai_running:return
        self.chat=[];self.put_text(self.ai_text,'New conversation. Choose your model and ask a question.')
    def select_ai(self):
        old=self.ai_selected;super().select_ai()
        if old!=self.ai_selected:self.chat=[]
        if self.ai_running:self.ai_btn.config(state='disabled')
    def detect_models(self):
        if not self.ai_running:super().detect_models()
    def explain_readings(self):
        if not self.ai_running:super().explain_readings()
    def ask_ai(self):
        if self.ai_running or 'ai_models' in self.busy:return
        model=self.ai_model_map.get(self.ai_model.get());question=self.ai_question.get().strip()[:1500]
        if not model or not question:messagebox.showinfo('Local AI','Find installed models and enter a question.');return
        if not messagebox.askyesno('Local AI request','Send this question, recent conversation and selected telemetry to your own local Ollama service? Inference can affect gaming performance.'):return
        snap=self.last_snapshot;g=snap.get('gpu') or {};context={'cpu':snap.get('cpu_percent'),'ram':snap.get('memory_percent'),'gpu':g.get('load'),'temperature':g.get('temp'),'checks':[(a,b) for a,b,c in self.findings()]};messages=[{'role':'system','content':'Read-only PC telemetry assistant. Explain uncertainty, do not claim to execute actions or guarantee improvements. Current selected telemetry: '+json.dumps(context)}]+self.chat[-12:]+[{'role':'user','content':question}];self.chat.append({'role':'user','content':question});self.ai_running=True;self.ai_cancel=threading.Event();cancel=self.ai_cancel;self.ai_btn.config(state='disabled');self.ai_detect.config(state='disabled');self.ai_model.config(state='disabled');self.ai_stop.config(state='normal');self.put_text(self.ai_text,'\n\n'.join(('YOU: ' if x['role']=='user' else 'NOVA: ')+x['content'] for x in self.chat[-12:])+'\n\nNOVA: ');self.ai_question.delete(0,'end');self.ai_status.config(text='Generating locally…');self.after_idle(lambda:self.viewport.yview_moveto(1) if self.page=='Assistant' and not hasattr(self,'boost_canvas') else None)
        def work():
            try:self.inf_queue.put(('ai_done',ai_stream(model,messages,cancel,lambda part:self.inf_queue.put(('ai_chunk',part,None))),None))
            except Exception as e:self.inf_queue.put(('ai_done','',str(e)))
        threading.Thread(target=work,daemon=True).start()
    def stop_ai(self):self.ai_cancel.set();self.ai_stop.config(state='disabled');self.ai_status.config(text='Stopping display; waiting for local request to exit…')
    def append_ai(self,text):self.ai_text.config(state='normal');self.ai_text.insert('end',text);self.ai_text.see('end');self.ai_text.config(state='disabled')
    def infinity_tick(self):
        if self.stop.is_set():return
        while True:
            try:k,v,e=self.inf_queue.get_nowait()
            except queue.Empty:break
            if k=='game':self.detected(v,e)
            elif k=='change':
                rows=self.inf.get('changes',[]);rows=rows if isinstance(rows,list) else [];self.inf['changes']=(rows+[time.strftime('%Y-%m-%d %H:%M:%S')+'  '+v])[-100:];self.save_infinity();self.render_restore_history()
            elif k=='ai_chunk' and not self.ai_cancel.is_set():self.append_ai(v)
            elif k=='ai_done':
                stopped=self.ai_cancel.is_set();self.ai_running=False;self.ai_btn.config(state='normal' if self.ai_selected else 'disabled');self.ai_detect.config(state='normal');self.ai_model.config(state='readonly');self.ai_stop.config(state='disabled');self.ai_status.config(text='Stopped' if stopped else 'Error: '+e if e else 'Response complete • verify suggestions')
                if stopped:self.append_ai('\n[Stopped]')
                elif e:self.append_ai('\n[Error: '+e+']')
                else:self.chat.append({'role':'assistant','content':v});self.chat=self.chat[-12:]
        if not hasattr(self,'boost_canvas'):self.boost_status.config(text=('Automatic boost: '+str(self.running_game) if self.auto_owned else 'Manual gaming mode active' if self.game_mode_saved else 'Watching saved games' if self.auto_var.get() else 'Ready — manual mode'))
        if self.page=='Connection intelligence':
            score,detail=connection_assessment(self.watch_public,self.watch_gateway,bool(self.watch_gateway_host));self.connection_score.config(text='— / 100' if score is None else f'{score} / 100');self.connection_detail.config(text=detail)
        if self.page=='Restore center':self.refresh_restore()
        if self.alert_var.get():
            changed=False
            for severity,title,detail in self.findings():
                if severity.upper() in ('CHECK','URGENT','WARNING','CRITICAL','CAUTION') and title not in self.alerts_seen:self.alerts_seen[title]=(time.strftime('%H:%M:%S'),severity,detail);changed=True
            if changed:self.put_text(self.alert_text,'\n\n'.join(f'{stamp}  {level}  {title}\n{detail}' for title,(stamp,level,detail) in self.alerts_seen.items()))
        self.after(500,self.infinity_tick)
    def close(self):
        if {'moderation','power_change','capture'}&self.busy:return super().close()
        self.ai_cancel.set();self.finish_auto();super().close()

class Panel(tk.Canvas):
    """Rounded surface with an actual auto-sized content area."""
    def __init__(self,parent,pad=20):
        super().__init__(parent,bg=parent.cget('bg'),bd=0,highlightthickness=0,width=1,height=1)
        self.pad=pad;self.body=tk.Frame(self,bg=CARD);self.window=self.create_window(pad,pad,anchor='nw',window=self.body)
        self.bind('<Configure>',self.layout);self.body.bind('<Configure>',self.layout)
    def layout(self,event=None):
        w=max(1,self.winfo_width());h=max(1,self.body.winfo_reqheight()+2*self.pad)
        if int(self.cget('height'))!=h:self.config(height=h)
        self.itemconfigure(self.window,width=max(1,w-2*self.pad));self.delete('surface');self.create_polygon(rounded_points(1,1,w-2,h-2,20),smooth=True,fill=CARD,outline=LINE,tags='surface');self.tag_lower('surface')

class ShortcutTile(RoundButton):
    def draw(self):
        self.delete('all');w=max(2,self.winfo_width());h=max(2,self.winfo_height());self.create_polygon(rounded_points(1,1,w-2,h-2,24),smooth=True,fill='#202020' if self.hover else CARD,outline=TEXT if self.focus_get()==self else LINE)
        slot,_,name=self._text.partition('  •  ');icon={'Smart Boost':'ϟ','Frame Lab':'▥','Network Watch':'⌁','Assistant':'✦','Latency Lab':'◎','Restore Center':'↶','Storage Analyzer':'▤','Adapter Settings':'⌘','Benchmark Lab':'▥','Intelligence':'✦','Overlay':'▣','Performance':'ϟ'}.get(name,'✦')
        self.create_text(22,20,anchor='nw',text=icon,font=('Segoe UI Symbol',23),fill=TEXT);self.create_text(22,60,anchor='nw',text=name,font=('Segoe UI',15,'bold'),fill=TEXT);self.create_text(22,90,anchor='nw',text='Shortcut '+slot.lstrip('0'),font=('Segoe UI',10),fill=MUTED);self.create_text(w-22,20,anchor='ne',text='›',font=('Segoe UI',20),fill=MUTED)

class GenesisApp(InfinityApp):
    """GENESIS presentation layer: original telemetry and safety logic are retained."""
    def __init__(self):
        self.disclosures=[];super().__init__();self.title('COMMAND CENTER | GENESIS');self.after(100,self.visual_tick)
    def setup_style(self):
        super().setup_style();s=ttk.Style(self)
        s.map('Vertical.TScrollbar',background=[('disabled','#202020'),('active','#454545'),('!active','#303030')],arrowcolor=[('disabled','#505050'),('!disabled','#888888')]);s.configure('Vertical.TScrollbar',troughcolor='#090909',bordercolor=BG,lightcolor='#303030',darkcolor='#303030',arrowsize=12)
        s.configure('Treeview',rowheight=42,font=('Segoe UI',11),background=CARD,fieldbackground=CARD,foreground=TEXT,bordercolor=LINE,lightcolor=CARD,darkcolor=CARD)
        s.configure('Treeview.Heading',background='#1b1b1b',foreground=TEXT,padding=8,relief='flat');s.map('Treeview',background=[('selected','#343434')],foreground=[('selected',TEXT)])
        s.configure('TCombobox',padding=8,fieldbackground='#171717',background='#222222',bordercolor=LINE,lightcolor=LINE,darkcolor=LINE,arrowcolor=TEXT,foreground=TEXT,selectbackground='#222222',selectforeground=TEXT)
        s.map('TCombobox',fieldbackground=[('readonly','#171717')],foreground=[('readonly',TEXT)],selectbackground=[('readonly','#171717')],selectforeground=[('readonly',TEXT)])
        self.option_add('*TCombobox*Listbox.background','#171717');self.option_add('*TCombobox*Listbox.foreground',TEXT);self.option_add('*TCombobox*Listbox.selectBackground','#343434');self.option_add('*TCombobox*Listbox.selectForeground',TEXT)
    def panel(self,parent,pad=20,**pack):
        c=Panel(parent,pad);c.pack(**({'fill':'x','pady':(0,14)}|pack));return c.body
    def text_area(self,p):
        b=self.panel(p,10);t=tk.Text(b,bg=CARD,fg=TEXT,insertbackground=TEXT,wrap='word',relief='flat',bd=0,padx=10,pady=8,font=('Segoe UI',12),height=5,state='disabled',spacing1=4,spacing3=6);t.pack(side='left',fill='both',expand=True)
        sb=ttk.Scrollbar(b,command=t.yview);sb.pack(side='right',fill='y');t.config(yscrollcommand=sb.set);return t
    def section(self,p,title,sub):
        a=self.label(p,title,18,TEXT);a.pack(anchor='w',pady=(20,5));a.gen_section=True
        b=self.label(p,sub,11,MUTED,wraplength=850,justify='left');b.pack(anchor='w',pady=(0,14));b.gen_description=True
    def tool_row(self,p,title,detail,actions):
        b=self.panel(p,22);self.label(b,title,16,TEXT,CARD).pack(anchor='w');self.label(b,detail,11,MUTED,CARD,wraplength=760,justify='left').pack(anchor='w',pady=(6,14));row=tk.Frame(b,bg=CARD);row.pack(fill='x')
        for title,callback in actions:self.btn(row,title,callback).pack(side='left',padx=(0,10))
        return b
    def disclosure(self,p,title):
        box=tk.Frame(p,bg=BG);box.pack(fill='x',pady=(4,12));clip=tk.Canvas(box,bg=BG,highlightthickness=0,bd=0,height=1);body=tk.Frame(clip,bg=BG);win=clip.create_window(0,0,window=body,anchor='nw');state=[False];timer=[None]
        def fit(e=None):
            clip.itemconfigure(win,width=max(1,clip.winfo_width()))
            if state[0] and timer[0] is None:clip.configure(height=max(1,body.winfo_reqheight()+12))
        clip.bind('<Configure>',fit);body.bind('<Configure>',fit)
        def toggle():
            state[0]=not state[0];button.config(text=('−  ' if state[0] else '+  ')+title)
            if timer[0] is not None:
                try:box.after_cancel(timer[0])
                except tk.TclError:pass
                timer[0]=None
            if state[0] and not clip.winfo_ismapped():clip.pack(fill='x');clip.configure(height=1);clip.update_idletasks()
            start=max(1,clip.winfo_height());target=max(1,body.winfo_reqheight()+12) if state[0] else 1;ts=time.monotonic()
            def step():
                t=min(1,(time.monotonic()-ts)/.22) if motion_allowed(box) else 1
                clip.configure(height=max(1,round(start+(target-start)*(1-(1-t)**3))))
                if t<1:timer[0]=box.after(16,step)
                else:
                    timer[0]=None
                    if not state[0]:clip.pack_forget()
                    else:fit()
                    self.after_idle(self.fit_page)
            timer[0]='starting';step()
        button=self.btn(box,'+  '+title,toggle);button.pack(fill='x');return body
    def fold_existing(self,p,first,title):
        """Keep widgets and callbacks, hide a contiguous advanced section until requested."""
        children=list(p.pack_slaves());start=children.index(first);items=children[start:];saved=[]
        for w in items:
            info=w.pack_info();info.pop('in',None);saved.append((w,info));w.pack_forget()
        state=[False]
        def toggle():
            state[0]=not state[0];button.config(text=('−  ' if state[0] else '+  ')+title)
            if state[0]:
                for w,info in saved:w.pack(**info)
            else:
                for w,_ in saved:w.pack_forget()
            self.after_idle(self.fit_page)
        button=self.btn(p,'+  '+title,toggle);button.pack(fill='x',pady=12);self.disclosures.append((button,toggle))
    def make_ui(self):
        super().make_ui()
        # Keep the old data widgets, remove the redundant second shortcut section.
        for w in list(self.pages['Overview'].pack_slaves()):
            if isinstance(w,Panel):w.destroy()
        self.groups['Gaming'].remove('Smart boost');self.groups['Gaming'].insert(0,'Smart boost')
        for w in self.group_buttons['Home'].master.winfo_children():
            if isinstance(w,tk.Label) and 'I N F I N I T Y' in w.cget('text'):w.config(text='G E N E S I S  /  3.4')
        # Simplify secondary controls without discarding them.
        for name,heading,title in [('Hardware','Top memory consumers','Process details'),('Network','Latency test','Ping and route tools'),('Game hub','Benchmark history','Benchmark history'),('Storage analyzer','Largest files','Individual files'),('Latency lab','Mouse event delivery','Mouse and display tests'),('Optimize','Reduce monitoring overhead','More monitoring controls')]:
            p=self.pages[name];target=next((w for w in p.pack_slaves() if getattr(w,'gen_section',False) and w.cget('text')==heading),None)
            if target:self.fold_existing(p,target,title)
        # Every retained page gets the same spacing, readable type and dark native controls.
        for p in self.pages.values():
            self.polish(p)
        self.show('Overview');self.apply_accent(self.accent_name,save=False);
        for name,b in self.profile_tiles.items():b.config(text='Active' if name==self.profile else 'Select',state='disabled' if name==self.profile else 'normal')
    def polish(self,root):
        for w in root.winfo_children():
            if isinstance(w,tk.Text):w.configure(font=('Segoe UI',12),highlightthickness=0,spacing1=3,spacing3=4)
            elif isinstance(w,tk.Entry) and not isinstance(w,ttk.Widget):w.configure(font=('Segoe UI',12),highlightthickness=1,highlightbackground=LINE,highlightcolor=MUTED)
            elif isinstance(w,tk.Checkbutton):w.configure(font=('Segoe UI',12),highlightthickness=0,padx=6,pady=5)
            elif isinstance(w,tk.Scale):w.configure(font=('Segoe UI',11),activebackground='#555555',sliderrelief='flat')
            elif isinstance(w,(ttk.Combobox,FluidCombo)):w.configure(font=('Segoe UI',11))
            self.polish(w)
    def show(self,n):
        if n not in self.pages:return
        # One compact selector instead of a wall of tabs.
        for p in self.pages.values():p.pack_forget()
        self.pages[n].pack(fill='both',expand=True,padx=12,pady=8);self.heading.config(text=n.title());self.page=n
        group=next(k for k,v in self.groups.items() if n in v)
        for b in self.subnav.winfo_children():b.destroy()
        self.nav={};self.label(self.subnav,group.upper(),10,MUTED).pack(side='left',padx=(0,12))
        choices=self.groups[group];display={v.title():v for v in choices};selector=FluidCombo(self.subnav,state='readonly',values=list(display),width=26,font=('Segoe UI',12));selector.set(n.title());selector.pack(side='left',ipady=3);selector.bind('<<ComboboxSelected>>',lambda e:self.show(display[selector.get()]))
        self.btn(self.subnav,'Find a tool',self.tool_library).pack(side='right')
        for k,b in self.group_buttons.items():b.config(bg='#242424' if k==group else '#101010',fg=ACCENTS[self.accent_name] if k==group else MUTED)
        self.page_scroller.cancel();self.viewport.yview_moveto(0);self.after_idle(self.fit_page)
        callbacks={'Session lab':self.update_session,'Hardware':self.draw_cores,'Network':self.refresh_adapters,'Optimize':self.refresh_power,'Intelligence':self.refresh_intelligence,'Network watch':self.refresh_watch,'Performance':self.update_performance_mode,'Benchmark lab':self.refresh_benchmarks,'Restore center':self.refresh_restore,'Connection intelligence':self.refresh_connection}
        if n in callbacks:callbacks[n]()
        if n=='Smart boost' and hasattr(self,'boost_canvas'):self.draw_boost()
    def tool_library(self):
        w=tk.Toplevel(self);w.title('Find a tool');w.configure(bg=BG);w.geometry('480x540');w.transient(self);round_window(w);query=tk.StringVar();entry=tk.Entry(w,textvariable=query,bg=CARD,fg=TEXT,insertbackground=TEXT,font=('Segoe UI',15),relief='flat');entry.pack(fill='x',padx=20,pady=18,ipady=10)
        lst=tk.Listbox(w,bg=CARD,fg=TEXT,selectbackground='#343434',font=('Segoe UI',12),relief='flat',highlightthickness=0,activestyle='none');lst.pack(fill='both',expand=True,padx=20,pady=(0,10));matches=[]
        def update(*args):
            matches[:]=[n for group in self.groups.values() for n in group if query.get().casefold() in n.casefold()];lst.delete(0,'end')
            for n in matches:lst.insert('end',n.title())
            if matches:lst.selection_set(0)
        def go(e=None):
            if lst.curselection():n=matches[lst.curselection()[0]];w.destroy();self.show(n)
        query.trace_add('write',update);update();lst.bind('<Double-Button-1>',go);lst.bind('<Return>',go);entry.bind('<Return>',go);self.btn(w,'Open selected tool',go,True).pack(fill='x',padx=20,pady=(0,20));entry.focus_set()
    def boost_page(self):
        p=self.pages['Smart boost'];hero=self.panel(p,22);self.boost_canvas=tk.Canvas(hero,bg=CARD,height=265,bd=0,highlightthickness=0,takefocus=1,cursor='hand2');self.boost_canvas.pack(fill='x');self.boost_canvas.bind('<Configure>',lambda e:self.draw_boost());self.boost_canvas.bind('<ButtonRelease-1>',self.boost_click);self.boost_canvas.bind('<space>',self.boost_click);self.boost_canvas.bind('<Return>',self.boost_click)
        self.boost_status=self.label(hero,'READY TO BOOST',22,TEXT,CARD);self.boost_status.pack(pady=(0,3));self.boost_hint=self.label(hero,'Click the energy symbol to activate',11,MUTED,CARD);self.boost_hint.pack(pady=(0,18));row=tk.Frame(hero,bg=CARD);row.pack(fill='x');self.boost_values=[]
        for i,name in enumerate(('Monitoring','Animations','Status')):
            row.columnconfigure(i,weight=1,uniform='boost');f=tk.Frame(row,bg='#171717',padx=10,pady=12);f.grid(row=0,column=i,sticky='ew',padx=5);self.label(f,name,10,MUTED,'#171717').pack();v=self.label(f,'—',13,TEXT,'#171717');v.pack(pady=(5,0));self.boost_values.append(v)
        b=self.disclosure(p,'Boost preferences');self.check(b,'Automatically detect saved games',self.auto_var,self.auto_changed);self.check(b,'Start Network Watch with automatic boost',self.auto_net,self.save_infinity);self.check(b,'Record telemetry with automatic boost',self.auto_record,self.save_infinity);self.label(b,'Boost changes Command Center only. Windows power and adapter controls require separate approval.',11,MUTED,wraplength=760,justify='left').pack(anchor='w',pady=10)
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=8);self.btn(row,'Game profiles',lambda:self.show('Game hub')).pack(side='left');self.btn(row,'Restore center',lambda:self.show('Restore center')).pack(side='left',padx=10)
    def boost_click(self,event=None):
        c=self.boost_canvas
        if event is not None and event.type==tk.EventType.ButtonRelease and math.hypot(event.x-c.winfo_width()/2,event.y-c.winfo_height()/2)>90:return
        self.manual_boost();self.draw_boost()
    def draw_boost(self):
        c=self.boost_canvas;w=c.winfo_width();h=c.winfo_height();x=w/2;y=h/2;active=bool(self.game_mode_saved);color=GREEN if active else '#eeeeee';c.delete('all');phase=(time.monotonic()%3)/3
        if self.stars_enabled:
            rng=random.Random(21)
            for _ in range(100):
                sx=rng.random()*w;sy=rng.random()*h;r=rng.choice((.55,.8,1.1));c.create_oval(sx-r,sy-r,sx+r,sy+r,fill=rng.choice(('#666666','#999999','#dddddd')),outline='')
        for i,r in enumerate((80,94,108,122)):
            shade=('#3a7658','#2d5441','#204031','#172d23')[i] if active else ('#656565','#383838','#272727','#202020')[i];c.create_oval(x-r,y-r,x+r,y+r,outline=shade,width=2)
        if active:c.create_oval(x-80-phase*40,y-80-phase*40,x+80+phase*40,y+80+phase*40,outline='#244b37')
        c.create_oval(x-79,y-79,x+79,y+79,fill='#14251d' if active else '#171717',outline=color,width=2);c.create_polygon(x+8,y-57,x-43,y+8,x-4,y+8,x-11,y+57,x+44,y-12,x+4,y-12,fill=color,outline='')
        self.boost_status.config(text='BOOST ACTIVE' if active else 'READY TO BOOST',fg=color);self.boost_hint.config(text='Click the energy symbol to restore' if active else 'Click the energy symbol to activate')
        for v,value in zip(self.boost_values,(self.profile,'Active' if self.stars_enabled else 'Paused','Gaming' if active else 'Watching' if self.auto_var.get() else 'Standby')):v.config(text=value,fg=color)
    def connection_page(self):
        p=self.pages['Connection intelligence'];b=self.panel(p);self.connection_score=self.label(b,'— / 100',10,MUTED,CARD);self.connection_score.pack_forget();self.gauge=tk.Canvas(b,bg=CARD,height=245,highlightthickness=0);self.gauge.pack(fill='x');self.gauge.bind('<Configure>',lambda e:self.draw_connection());row=tk.Frame(b,bg=CARD);row.pack(fill='x');self.conn_cards=[]
        for i,name in enumerate(('Gateway latency','Public latency','Missing replies','Variation')):
            row.columnconfigure(i%2,weight=1,uniform='conn');card=Card(row,name,TEXT);card.configure(height=112);card.grid(row=i//2,column=i%2,padx=5,pady=5,sticky='ew');self.conn_cards.append(card)
        self.connection_detail=self.label(b,'Start Network Watch first.',12,TEXT,CARD,wraplength=760,justify='left');self.connection_detail.pack(anchor='w',pady=(14,3));self.label(b,'Consistency of recent ICMP probes, not game-server ping.',10,MUTED,CARD).pack(anchor='w')
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=10);self.btn(r,'Network Watch',lambda:self.show('Network watch'),True).pack(side='left');self.btn(r,'Adapter settings',lambda:self.show('Adapter settings')).pack(side='left',padx=10)
        b=self.disclosure(p,'Link speeds and route tools');self.connection_links=self.label(b,'No adapter data.',12,MUTED,wraplength=760,justify='left');self.connection_links.pack(anchor='w',pady=8);self.btn(b,'Refresh adapters',self.refresh_links).pack(anchor='w');self.btn(b,'Ping and route tracing',lambda:self.show('Network')).pack(anchor='w',pady=8)
    def draw_connection(self):
        c=self.gauge;w=c.winfo_width();x=w/2;y=118;r=91;score,_=connection_assessment(self.watch_public,self.watch_gateway,bool(self.watch_gateway_host));c.delete('all');bbox=(x-r,y-r,x+r,y+r);c.create_arc(*bbox,start=-45,extent=270,style='arc',outline='#303030',width=15)
        if score is not None:c.create_arc(*bbox,start=225,extent=-270*score/100,style='arc',outline=GREEN if score>=75 else AMBER if score>=45 else RED,width=15)
        c.create_text(x,y-6,text='—' if score is None else str(score),fill=TEXT,font=('Segoe UI',44,'bold'));c.create_text(x,y+37,text='CONSISTENCY / 100',fill=MUTED,font=('Segoe UI',11));c.create_text(x,225,text='Collect at least 8 probe cycles' if score is None else 'Recent public probe consistency',fill=MUTED,font=('Segoe UI',11))
        public=stats(self.watch_public);gateway=stats(self.watch_gateway)
        vals=(fmt(gateway['avg'],' ms',1) if self.watch_gateway_host else '—',fmt(public['avg'],' ms',1),fmt(public['loss'],'%',1),fmt(public['jitter'],' ms',1))
        for card,value in zip(self.conn_cards,vals):
            if card.value.cget('text')!=value:card.set(value)
    def quick_page(self):
        p=self.pages['Quick actions'];choices=['Smart boost','Frame lab','Network watch','Latency lab','Assistant','Restore center','Storage analyzer','Adapter settings','Benchmark lab','Intelligence','Overlay','Performance'];defaults=['Smart boost','Frame lab','Network watch','Assistant'];saved=self.inf.get('quick',defaults);saved=saved if isinstance(saved,list) and len(saved)==4 else defaults;self.quick_vars=[];self.quick_tiles=[]
        self.section(p,'Your workspace','Open your favorite tools with one click.');grid=tk.Frame(p,bg=BG);grid.pack(fill='x',pady=8)
        for i in range(4):
            v=tk.StringVar(value=saved[i] if saved[i] in choices else defaults[i]);self.quick_vars.append(v);grid.columnconfigure(i%2,weight=1,uniform='quick');tile=ShortcutTile(grid,('0'+str(i+1)+'  •  '+v.get().title()),lambda v=v:self.show(v.get()));tile.configure(height=125);tile.grid(row=i//2,column=i%2,sticky='ew',padx=6,pady=6);self.quick_tiles.append(tile)
        b=self.disclosure(p,'Customize shortcuts')
        for i,v in enumerate(self.quick_vars):
            row=tk.Frame(b,bg=BG);row.pack(fill='x',pady=6);self.label(row,f'Slot {i+1}',11,MUTED).pack(side='left',padx=(0,14));c=FluidCombo(row,textvariable=v,state='readonly',values=choices);c.pack(side='left',fill='x',expand=True);c.bind('<<ComboboxSelected>>',lambda e,i=i:self.update_quick(i))
    def update_quick(self,i):self.quick_tiles[i].config(text=f'0{i+1}  •  '+self.quick_vars[i].get().title());self.save_infinity()
    def benchmark_page(self):
        p=self.pages['Benchmark lab'];b=self.panel(p);self.label(b,'Before / after',17,TEXT,CARD).pack(anchor='w');self.bench_plot=tk.Canvas(b,bg=CARD,height=185,highlightthickness=0);self.bench_plot.pack(fill='x',pady=8);self.bench_plot.bind('<Configure>',lambda e:self.draw_bench());self.bench_pair=None
        self.archive_note=self.label(b,'Select two saved captures to compare.',11,MUTED,CARD,wraplength=760,justify='left');self.archive_note.pack(anchor='w')
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=8);self.bench_filter=tk.StringVar(value='All');self.bench_combo=FluidCombo(row,state='readonly',textvariable=self.bench_filter,width=16);self.bench_combo.pack(side='left');self.bench_combo.bind('<<ComboboxSelected>>',lambda e:self.refresh_benchmarks());self.btn(row,'Save current capture',self.archive_capture,True).pack(side='left',padx=8);self.btn(row,'Export CSV',self.export_benchmarks).pack(side='left')
        self.archive=self.tree(p,[('date','Date',155),('game','Process',220),('fps','Avg FPS',85),('low','1% low',85),('p99','P99 ms',85)],5);self.archive.configure(selectmode='extended');self.archive.bind('<<TreeviewSelect>>',lambda e:self.compare_archive() if len(self.archive.selection())==2 else self.clear_bench_preview());self.btn(p,'Compare two selected',self.compare_archive).pack(anchor='w',pady=10)
    def compare_archive(self):
        super().compare_archive();ids=self.archive.selection();self.bench_pair=tuple(self.benchmarks[int(i)] for i in sorted(ids,key=int,reverse=True)) if len(ids)==2 else None;self.draw_bench()
    def clear_bench_preview(self):
        self.bench_pair=None;self.archive_note.config(text='Select two saved captures to compare.');self.draw_bench()
    def draw_bench(self):
        c=self.bench_plot;w=c.winfo_width();c.delete('all')
        if not self.bench_pair:c.create_text(w/2,85,text='No comparison selected',fill=MUTED,font=('Segoe UI',18));return
        a,b=self.bench_pair;diff=(b['fps']/a['fps']-1)*100;ms=1000/a['fps']-1000/b['fps'];c.create_text(12,15,text='FPS CHANGE',anchor='nw',fill=MUTED,font=('Segoe UI',10));c.create_text(12,38,text=f'{diff:+.1f}%',anchor='nw',fill=GREEN if diff>=0 else RED,font=('Segoe UI',23,'bold'));c.create_text(w/2,15,text='FRAME DURATION SAVED',anchor='nw',fill=MUTED,font=('Segoe UI',10));c.create_text(w/2,38,text=f'{ms:+.2f} ms',anchor='nw',fill=TEXT,font=('Segoe UI',23,'bold'))
        for i,(name,item,col) in enumerate((('Before',a,'#777777'),('After',b,CYAN))):
            y=107+i*38;c.create_text(10,y+10,text=name,anchor='w',fill=TEXT,font=('Segoe UI',11));end=82+(max(10,w-182))*item['fps']/max(a['fps'],b['fps']);c.create_polygon(rounded_points(82,y,end,y+21,7),smooth=True,fill=col,outline='');c.create_text(w-8,y+10,text=f"{item['fps']:.1f} FPS",anchor='e',fill=TEXT,font=('Segoe UI',11))
    def assistant_page(self):
        p=self.pages['Assistant'];b=self.panel(p,18);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.label(r,'✦  COMMAND AI',16,TEXT,CARD).pack(side='left');self.btn(r,'New chat',self.new_chat).pack(side='right');self.ai_status=self.label(b,'Offline assistant ready',10,MUTED,CARD,wraplength=760,justify='left');self.ai_status.pack(anchor='w',pady=8);row=tk.Frame(b,bg=CARD);row.pack(fill='x');self.ai_model=FluidCombo(row,state='readonly',font=('Segoe UI',12));self.ai_model.pack(side='left',fill='x',expand=True);self.ai_model.set('Find installed models to begin');self.ai_model.bind('<<ComboboxSelected>>',lambda e:self.select_ai());self.ai_model_map={};self.ai_detect=self.btn(row,'Find models',self.detect_models);self.ai_detect.pack(side='left',padx=(10,0))
        self.ai_text=self.text_area(p);self.ai_text.configure(height=8,spacing1=7,spacing3=10);self.put_text(self.ai_text,'COMMAND AI\n\nHow can I help your PC?\n\nChoose a local model or use instant offline diagnostics.');self.ai_text.tag_configure('user',foreground=TEXT,background='#282828',lmargin1=38,lmargin2=38,rmargin=16,spacing1=10,spacing3=10);self.ai_text.tag_configure('assistant',foreground=TEXT,background='#171717',lmargin1=12,lmargin2=12,rmargin=24,spacing1=10,spacing3=10)
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(0,12))
        for q,label in [('What might be limiting my FPS?','Low FPS'),('Why might my ping spike?','High ping'),('What can I safely improve?','PC upgrades')]:self.btn(row,label,lambda q=q:self.set_ai_question(q)).pack(side='left',padx=(0,10))
        b=self.panel(p,12);row=tk.Frame(b,bg=CARD);row.pack(fill='x');self.ai_question=tk.Entry(row,bg='#171717',fg=TEXT,insertbackground=TEXT,font=('Segoe UI',13),relief='flat');self.ai_question.pack(side='left',fill='x',expand=True,ipady=12);self.ai_question.insert(0,'What might be limiting my FPS?');self.ai_question.bind('<Return>',lambda e:self.ask_ai());self.ai_btn=self.btn(row,'Send',self.ask_ai,True);self.ai_btn.pack(side='left',padx=8);self.ai_btn.config(state='disabled');self.ai_stop=self.btn(row,'Stop',self.stop_ai);self.ai_stop.pack(side='left');self.ai_stop.config(state='disabled')
        row=tk.Frame(p,bg=BG);row.pack(fill='x');self.btn(row,'Explain without AI',self.explain_readings).pack(side='left');b=self.disclosure(p,'Local model setup and privacy');self.btn(b,'Ollama setup guide',self.ai_guide).pack(anchor='w');self.btn(b,'Copy setup command',self.copy_model_setup).pack(anchor='w',pady=8);self.label(b,'Only use your own Ollama service. AI reads selected telemetry, not files, and cannot execute commands. Inference may compete with games. Stop cancels display; the request may take time to exit. Chat is kept in memory.',11,MUTED,wraplength=760,justify='left').pack(anchor='w')
    def put_text(self,w,text):
        super().put_text(w,text)
        if w is getattr(self,'ai_text',None):
            w.config(state='normal');pos='1.0';role='assistant'
            for line in text.splitlines(True):
                if line.startswith('YOU:'):role='user'
                elif line.startswith('NOVA:'):role='assistant'
                end=f'{pos}+{len(line)}c';w.tag_add(role,pos,end);pos=w.index(end)
            w.config(state='disabled');w.see('end')
    def append_ai(self,text):
        self.ai_text.config(state='normal');self.ai_text.insert('end',text,'assistant');self.ai_text.see('end');self.ai_text.config(state='disabled')
    def overlay_page(self):
        p=self.pages['Overlay'];b=self.panel(p);self.label(b,'HUD preview',16,TEXT,CARD).pack(anchor='w');self.hud_preview=self.label(b,'Waiting for telemetry…',14,TEXT,'#171717',justify='left',padx=28,pady=20);self.hud_preview.pack(anchor='center',pady=12);r=tk.Frame(b,bg=CARD);r.pack();self.btn(r,'Show HUD',self.open_overlay,True).pack(side='left');self.btn(r,'Hide HUD',self.hide_overlay).pack(side='left',padx=10);self.btn(r,'Frame Lab',lambda:self.show('Frame lab')).pack(side='left');self.label(b,'Borderless / windowed games • separate desktop window',10,MUTED,CARD).pack(pady=(12,0));b=self.panel(p);self.label(b,'Visible metrics',15,TEXT,CARD).pack(anchor='w');grid=tk.Frame(b,bg=CARD);grid.pack(fill='x',pady=10);self.metric_vars={}
        for i,(key,label) in enumerate(HUD_METRICS.items()):
            v=tk.BooleanVar(value=key in self.hud_metrics);self.metric_vars[key]=v;grid.columnconfigure(i%3,weight=1);tk.Checkbutton(grid,text=label,variable=v,command=self.set_hud_metrics,bg=CARD,fg=TEXT,selectcolor='#292929',activebackground=CARD,activeforeground=TEXT,anchor='w').grid(row=i//3,column=i%3,sticky='w',pady=5)
        self.label(b,'Opacity',13,TEXT,CARD).pack(anchor='w');self.hud_alpha_var=tk.DoubleVar(value=self.hud_alpha);tk.Scale(b,from_=55,to=100,resolution=5,orient='horizontal',variable=self.hud_alpha_var,command=self.change_alpha,bg=CARD,fg=TEXT,highlightthickness=0,troughcolor=LINE,length=330).pack(anchor='w');self.label(b,'Drag the HUD title to reposition. FPS requires an active capture. Not click-through.',10,MUTED,CARD,wraplength=760,justify='left').pack(anchor='w',pady=5)
    def intelligence_page(self):
        p=self.pages['Intelligence'];self.section(p,'System check','Live findings from recent readings.');self.finding_box=tk.Frame(p,bg=BG);self.finding_box.pack(fill='x');self.last_findings=None;self.btn(p,'Refresh analysis',self.refresh_intelligence,True).pack(anchor='w',pady=8);b=self.disclosure(p,'Gaming mode and power controls');self.mode_btn=self.btn(b,'Enable gaming mode',self.toggle_gaming_mode,True);self.mode_btn.pack(anchor='w');self.mode_label=self.label(b,'Gaming mode inactive',11,MUTED);self.mode_label.pack(anchor='w',pady=8);self.btn(b,'Power plan controls',lambda:self.show('Optimize')).pack(anchor='w')
    def refresh_intelligence(self):
        data=self.findings()
        if data==self.last_findings:return
        self.last_findings=data
        for w in self.finding_box.winfo_children():w.destroy()
        for level,title,detail in data:
            b=self.panel(self.finding_box,18);color=RED if level.upper() in ('URGENT','CRITICAL') else AMBER if level.upper() in ('CHECK','CAUTION','WARNING') else GREEN;self.label(b,level.upper(),10,color,CARD).pack(anchor='w');self.label(b,title,16,TEXT,CARD).pack(anchor='w',pady=(4,6));self.label(b,detail,12,MUTED,CARD,wraplength=760,justify='left').pack(anchor='w')
    def profiles(self):
        p=self.pages['Gaming profiles'];self.profile_label=self.label(p,'Active profile: '+self.profile,14,CYAN);self.profile_label.pack(anchor='w',pady=(8,16));self.profile_tiles={}
        for name,desc in [('Gaming','1 second • most responsive readings'),('Balanced','2 seconds • everyday monitoring'),('Quiet','5 seconds • lower monitoring overhead')]:
            b=self.panel(p,20);r=tk.Frame(b,bg=CARD);r.pack(fill='x');left=tk.Frame(r,bg=CARD);left.pack(side='left',fill='x',expand=True);self.label(left,name,17,TEXT,CARD).pack(anchor='w');self.label(left,desc,11,MUTED,CARD).pack(anchor='w',pady=(6,0));button=self.btn(r,'Select',lambda n=name:self.apply(n));button.pack(side='right');self.profile_tiles[name]=button
        self.label(p,'Profiles change only the app’s sampling rate.',11,MUTED).pack(anchor='w',pady=8);self.btn(p,'Session lab',lambda:self.show('Session lab')).pack(anchor='w')
    def apply(self,n):
        super().apply(n)
        if hasattr(self,'profile_tiles'):
            for name,b in self.profile_tiles.items():b.config(text='Active' if name==self.profile else 'Select',state='disabled' if name==self.profile else 'normal')
    def hardware(self):
        p=self.pages['Hardware'];b=self.panel(p);self.hw_extra=self.label(b,'Device details pending…',14,TEXT,CARD,anchor='w',justify='left',wraplength=760);self.hw_extra.pack(fill='x');self.hw=self.label(b,'Waiting for telemetry…',11,MUTED,CARD,anchor='w',justify='left',wraplength=760);self.hw.pack(fill='x',pady=(12,0));self.btn(b,'Refresh device details',self.refresh_identity).pack(anchor='w',pady=(12,0));b=self.panel(p);self.label(b,'Logical CPU activity',16,TEXT,CARD).pack(anchor='w',pady=(0,10));self.core_canvas=tk.Canvas(b,bg=CARD,height=100,highlightthickness=0);self.core_canvas.pack(fill='x');self.core_canvas.bind('<Configure>',lambda e:self.draw_cores());d=self.disclosure(p,'Top memory consumers');self.proc=self.tree(d,[('pid','PID',75),('name','Process',280),('ram','Memory (MiB)',130)],6);self.btn(d,'Refresh processes',self.refresh_processes).pack(anchor='w',pady=10)
    def storage(self):
        p=self.pages['Storage health'];self.drive_cards=tk.Frame(p,bg=BG);self.drive_cards.pack(fill='x');self.last_drive_render=None;self.disk_note=self.label(p,'Checking drive health…',11,MUTED,wraplength=780,justify='left');self.disk_note.pack(anchor='w',pady=(6,14));self.healthbtn=self.btn(p,'Refresh drive health',self.refresh_health,True);self.healthbtn.pack(anchor='w');b=self.disclosure(p,'Physical and virtual drive details');self.section(b,'Physical devices','Provider-reported health, not a guarantee of disk integrity.');self.disk_table=self.tree(b,[('name','Physical device',210),('media','Media',70),('health','Assessment',145),('status','Reported status',230)],5);self.disk_table.tag_configure('CRITICAL',foreground=RED);self.disk_table.tag_configure('WARNING',foreground=AMBER);self.section(b,'Storage Spaces','Virtual disk health does not prove physical drive health.');self.virtual_table=self.tree(b,[('name','Virtual disk',210),('health','Health',120),('status','Status',150),('res','Resiliency',110)],3);self.draw_drives()
    def draw_drives(self):
        state=(self.health,self.disk_note.cget('text'))
        if state==self.last_drive_render:return
        self.last_drive_render=state
        for w in self.drive_cards.winfo_children():w.destroy()
        drives=(self.health or {}).get('physical',[])
        if not drives:
            b=self.panel(self.drive_cards);self.label(b,'Drive health not available',18,TEXT,CARD).pack(anchor='w');self.label(b,'Refresh the Windows storage provider to check physical devices.',11,MUTED,CARD,wraplength=760).pack(anchor='w',pady=(8,0))
        for drive in drives:
            b=self.panel(self.drive_cards);status=risk(drive);color=RED if status=='CRITICAL' else GREEN if status=='HEALTHY (reported)' else AMBER;self.label(b,status,11,color,CARD).pack(anchor='w');self.label(b,str(drive.get('name','Drive')),18,TEXT,CARD).pack(anchor='w',pady=(4,5));self.label(b,str(drive.get('media','Unknown'))+'  •  '+str(drive.get('status','Unknown')),11,MUTED,CARD,wraplength=760,justify='left').pack(anchor='w');
            if status=='CRITICAL':self.label(b,'Avoid writes and prioritize backups.',12,RED,CARD).pack(anchor='w',pady=(8,0))
    def watch_page(self):
        p=self.pages['Network watch'];b=self.panel(p);self.label(b,'Connection monitoring',17,TEXT,CARD).pack(anchor='w');self.watch_state=self.label(b,'Idle • public target 1.1.1.1',11,MUTED,CARD);self.watch_state.pack(anchor='w',pady=8);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.watch_btn=self.btn(r,'Start monitoring',self.toggle_watch,True);self.watch_btn.pack(side='left');self.btn(r,'Export CSV',self.export_watch).pack(side='left',padx=10);self.watch_summary=self.label(b,'No samples yet.',12,TEXT,CARD,anchor='w',justify='left');self.watch_summary.pack(fill='x',pady=(16,0));self.watch_graph=Graph(p,[self.watch_public,self.watch_gateway],[CYAN,GREEN],100);self.watch_graph.configure(height=250);self.watch_graph.pack(fill='x',pady=8);self.label(p,'Blue: public   •   Green: gateway   •   Missing replies are gaps.',11,MUTED).pack(anchor='w',pady=8);self.btn(p,'Connection analysis',lambda:self.show('Connection intelligence')).pack(anchor='w');self.label(p,'ICMP latency is not game-server ping. Monitoring stops on close.',10,MUTED).pack(anchor='w',pady=8)
    def reports(self):
        p=self.pages['Reports'];self.tool_row(p,'Export a diagnostic report','Save hardware readings, drive status and network results locally as JSON.',[('Export snapshot',self.export)]);self.report_note=self.label(p,'Device names and hardware information may appear in the report.',11,MUTED,wraplength=760,justify='left');self.report_note.pack(anchor='w',pady=10)
    def visual_tick(self):
        if self.stop.is_set():return
        if self.page=='Smart boost':self.draw_boost()
        if self.page=='Connection intelligence':self.draw_connection()
        if self.page=='Storage health':self.draw_drives()
        if self.page=='Overlay':
            s=self.last_snapshot;g=s.get('gpu') or {};fps=self.live_fps if 'capture' in self.busy and time.monotonic()-self.live_fps_at<3 else None;vals={'fps':fmt(fps,' FPS',1),'cpu':fmt(s.get('cpu_percent'),'%'),'gpu':fmt(g.get('load'),'%'),'ram':fmt(s.get('memory_percent'),'%'),'temp':fmt(g.get('temp'),' °C'),'vram':fmt(g.get('used'),' MiB'),'ping':fmt(stats(self.samples)['avg'],' ms',1)};self.hud_preview.config(text='✦  PERFORMANCE HUD\n\n'+'\n'.join(f'{HUD_METRICS[k]:<15} {vals[k]}' for k in self.hud_metrics))
        self.after(250,self.visual_tick)



RELEASE_PAGE = 'https://github.com/imsgood/command-center/releases'
RELEASE_API = 'https://api.github.com/repos/imsgood/command-center/releases?per_page=100'
COMMUNITY_URL = 'https://discord.gg/dWDMVJJNxw'

def release_version(tag):
    # Accept the project's numeric release tags; pre-release flag is separate.
    match = re.fullmatch(r'v?(\d{1,5})\.(\d{1,5})\.(\d{1,5})', str(tag))
    return tuple(map(int, match.groups())) if match else None

def available_release(rows, current=VERSION):
    if not isinstance(rows,list): raise ValueError('Unexpected GitHub response')
    candidates=[]
    for row in rows:
        if not isinstance(row,dict) or row.get('draft'): continue
        ver=release_version(row.get('tag_name'))
        if ver and ver>release_version(current):
            candidates.append((ver, bool(row.get('prerelease'))))
    return max(candidates, key=lambda v:(v[0], not v[1])) if candidates else None

def fetch_release():
    import urllib.request
    req=urllib.request.Request(RELEASE_API,headers={'Accept':'application/vnd.github+json','User-Agent':'CommandCenter/'+VERSION})
    with urllib.request.urlopen(req,timeout=10) as res:
        raw=res.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError('Release response too large')
    return available_release(json.loads(raw))

def safe_bug_report(page, exception_types=()):
    # Deliberately exclude hostnames, IPs, file paths, process lists and AI history.
    return '\n'.join(['COMMAND CENTER — bug report', 'Version: '+VERSION,
        'Platform: '+platform.system()+' '+platform.release()+' / '+platform.machine(),
        'Page: '+str(page), 'Recent UI error types: '+(', '.join(exception_types) or 'None recorded'),
        '', 'What happened:', '', 'Steps to reproduce:', '', 'Expected result:', ''])

class AccessibilityApp(GenesisApp):
    def __init__(self):
        self.access_path=BASE/'accessibility.json';self.access_queue=queue.Queue();self.ui_errors=deque(maxlen=10);self.checking_release=False
        self.first_install=not (BASE/'settings.json').exists() and not (BASE/'infinity.json').exists()
        try:self.access_seen=bool(json.loads(self.access_path.read_text()).get('guide_seen'))
        except (OSError,ValueError,AttributeError):self.access_seen=False
        super().__init__();self.title('COMMAND CENTER | GENESIS 3.4');self.after(250,self.access_tick)
        if self.first_install and not self.access_seen and '--ui-test' not in sys.argv:self.after(650,lambda:self.show('Getting started') if self.page=='Overview' else None)
    def make_ui(self):
        super().make_ui();self.groups['Preferences'].append('Getting started');p=Starfield(self.host,count=100);self.pages['Getting started']=p
        hero=self.panel(p,24);self.label(hero,'✦  Welcome to GENESIS 3.4',24,TEXT,CARD).pack(anchor='w');self.label(hero,'Your PC. Under your command.',13,MUTED,CARD).pack(anchor='w',pady=(6,16));self.btn(hero,'Start using Command Center',self.complete_guide,True).pack(anchor='w')
        self.tool_row(p,'01  /  Understand your PC','See live hardware measurements. No system settings are changed.',[('Open Overview',lambda:self.show('Overview'))])
        self.tool_row(p,'02  /  Game with less app overhead','Smart Boost reduces Command Center monitoring and animation overhead. Click again to restore.',[('Open Smart Boost',lambda:self.show('Smart boost'))])
        self.tool_row(p,'03  /  Diagnose your connection','Measure public and gateway ICMP consistency. This is not game-server ping.',[('Open Network Watch',lambda:self.show('Network watch'))])
        b=self.tool_row(p,'04  /  Optional tools','Ollama is optional for local AI. PresentMon is optional for FPS capture. Neither is installed automatically.',[('Assistant',lambda:self.show('Assistant')),('Frame Lab',lambda:self.show('Frame lab'))])
        b=self.panel(p,22);self.label(b,'Version & updates',17,TEXT,CARD).pack(anchor='w');self.release_status=self.label(b,'Installed: '+VERSION+' • checks are manual',11,MUTED,CARD,wraplength=700,justify='left');self.release_status.pack(anchor='w',pady=10);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.release_button=self.btn(r,'Check for updates',self.check_updates,True);self.release_button.pack(side='left');self.btn(r,'View releases',lambda:self.open_link(RELEASE_PAGE)).pack(side='left',padx=10)
        b=self.tool_row(p,'Help & feedback','Copy a minimal bug-report template. Review it before posting in Discord. Nothing is uploaded automatically.',[('Copy bug report',self.copy_bug_report),('Open Discord',lambda:self.open_link(COMMUNITY_URL))]);self.bug_status=self.label(b,'',10,MUTED,CARD);self.bug_status.pack(anchor='w',pady=(8,0))
        self.polish(p);self.apply_accent(self.accent_name,save=False)
    def complete_guide(self):
        try:
            BASE.mkdir(parents=True,exist_ok=True);tmp=self.access_path.with_suffix('.tmp');tmp.write_text(json.dumps({'guide_seen':True}),encoding='utf-8');os.replace(tmp,self.access_path);self.access_seen=True
        except OSError:messagebox.showwarning('Preferences','The guide preference could not be saved. Your existing settings are unchanged.')
        self.show('Overview')
    def open_link(self,url):
        import webbrowser
        try:
            if not webbrowser.open(url):messagebox.showinfo('Open in your browser',url)
        except Exception:messagebox.showinfo('Open in your browser',url)
    def check_updates(self):
        if self.checking_release:return
        self.checking_release=True;self.release_button.config(state='disabled');self.release_status.config(text='Checking public GitHub releases…')
        def work():
            try:self.access_queue.put((fetch_release(),None))
            except Exception as e:self.access_queue.put((None,type(e).__name__))
        threading.Thread(target=work,daemon=True).start()
    def access_tick(self):
        if self.stop.is_set():return
        try:
            result,error=self.access_queue.get_nowait();self.checking_release=False;self.release_button.config(state='normal')
            if error:msg='Update check unavailable ('+error+'). Open releases to check manually.'
            elif result:
                ver,beta=result;msg='New '+('beta ' if beta else '')+'release: '+'.'.join(map(str,ver))+'. Open releases to review and download.'
            else:msg='No newer numeric release found. Installed: '+VERSION
            self.release_status.config(text=msg)
        except queue.Empty:pass
        self.after(500,self.access_tick)
    def copy_bug_report(self):
        self.clipboard_clear();self.clipboard_append(safe_bug_report(self.page,self.ui_errors));self.bug_status.config(text='Copied. Review the report and remove any private details you add.')
    def report_callback_exception(self,exc,value,tb):
        self.ui_errors.append(exc.__name__)
        # Keep the app alive and provide a visible error without exposing private paths.
        if hasattr(self,'status'):self.status.config(text='A tool encountered an error. Open Preferences > Getting started to report it.')
        else:super().report_callback_exception(exc,value,tb)
    def destroy(self):
        # Cancel Tk timers before widget destruction (including hidden starfields).
        # Cancel in Tcl without deleting registered commands; widget teardown owns those.
        try:
            for timer in self.tk.splitlist(self.tk.call('after','info')):
                self.tk.call('after','cancel',timer)
        except tk.TclError:pass
        super().destroy()
    def visual_tick(self):
        # Retain responsive direct-click feedback; throttle decorative redraws in Quiet mode.
        if self.stop.is_set():return
        if self.profile=='Quiet' and self.page=='Smart boost':
            self.draw_boost();self.after(1000,self.visual_tick)
        else:super().visual_tick()



MODEL_LIBRARY = [
 ('gemma3:270m','Instant','Simple questions'),('qwen2.5:0.5b','Fast','Quick everyday help'),
 ('gemma3:1b','Fast','Lightweight general help'),('qwen2.5:1.5b','Balanced','More detailed answers'),
 ('qwen3.5:0.8b','Balanced','Compact newer model'),('llama3.2:1b','Balanced','General chat'),
 ('qwen2.5:3b','Advanced','More memory and processing'),('qwen3:0.6b','Fast','Compact chat'),
 ('qwen3:1.7b','Balanced','General reasoning'),('qwen2.5-coder:0.5b','Fast','Small coding assistant'),
 ('smollm2:135m','Instant','Very small; limited answer quality'),('smollm2:360m','Fast','Compact general chat'),('smollm2:1.7b','Balanced','Larger compact chat'),('granite3.2:2b','Balanced','Instruction following'),('gemma2:2b','Balanced','General chat')]

def pull_local_model(model,cancel,emit):
    import http.client
    if model not in {m[0] for m in MODEL_LIBRARY}:raise ValueError('Model is not in the library.')
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=45)
    try:
        conn.request('POST','/api/pull',body=json.dumps({'model':model,'stream':True}),headers={'Content-Type':'application/json'})
        res=conn.getresponse()
        if res.status!=200:raise RuntimeError('Ollama returned HTTP '+str(res.status))
        while not cancel.is_set():
            line=res.readline(1024*1024)
            if not line:break
            data=json.loads(line)
            if data.get('error'):raise RuntimeError(str(data['error'])[:240])
            total=data.get('total',0);done=data.get('completed',0);status=str(data.get('status','Downloading'))
            emit(status+(f' • {done/total:.0%}' if total else ''))
            if status=='success':return True
        if cancel.is_set():return False
        raise RuntimeError('Download ended without confirmation.')
    finally:conn.close()

class FluidityApp(AccessibilityApp):
    def __init__(self):
        self.model_events=queue.Queue();self.pulling=False;self.pull_cancel=threading.Event();self.ai_consent=False;self.last_speed=None;self.model_window=None;self.reduce_motion=False;self.saved_ai_mode='Fast'
        try:
            prefs=json.loads((BASE/'fluidity.json').read_text());self.reduce_motion=bool(prefs.get('reduce_motion'));self.saved_ai_mode=prefs.get('mode','Fast')
            if self.saved_ai_mode not in tuple(ia.MODES)+('Fast','Balanced','Advanced'):self.saved_ai_mode='Auto'
        except (OSError,ValueError,AttributeError):pass
        super().__init__();self.after(150,self.model_tick)
    def make_ui(self):
        super().make_ui();b=self.panel(self.pages['Appearance'],20);self.label(b,'Motion preferences',16,TEXT,CARD).pack(anchor='w');self.label(b,'Disable decorative control animations. Smart Boost also disables them.',11,MUTED,CARD).pack(anchor='w',pady=8);self.motion_btn=self.btn(b,'Reduce motion: '+('ON' if self.reduce_motion else 'OFF'),self.toggle_motion);self.motion_btn.pack(anchor='w')
    def toggle_motion(self):
        self.reduce_motion=not self.reduce_motion;self.motion_btn.config(text='Reduce motion: '+('ON' if self.reduce_motion else 'OFF'));self.save_fluidity()
    def save_fluidity(self):
        try:
            BASE.mkdir(parents=True,exist_ok=True);tmp=BASE/'fluidity.tmp';tmp.write_text(json.dumps({'reduce_motion':self.reduce_motion,'mode':self.ai_mode.get()}),encoding='utf-8');os.replace(tmp,BASE/'fluidity.json')
        except OSError:pass
    def assistant_page(self):
        super().assistant_page();p=self.pages['Assistant'];top=self.ai_model.master.master
        row=tk.Frame(top,bg=CARD);row.pack(fill='x',pady=(15,0));self.label(row,'Response mode',11,MUTED,CARD).pack(side='left',padx=(0,12));self.ai_mode=FluidCombo(row,values=('Instant','Fast','Balanced','Advanced'),width=15);self.ai_mode.set(self.saved_ai_mode);self.ai_mode.bind('<<ComboboxSelected>>',lambda e:self.save_fluidity());self.ai_mode.pack(side='left');self.library_btn=self.btn(row,'Model library',self.open_models);self.library_btn.pack(side='right');self.ai_speed=self.label(top,'Speed: measured after a completed response',10,MUTED,CARD);self.ai_speed.pack(anchor='w',pady=(12,0))
        self.ai_question.config(highlightthickness=0,bd=0);self.ai_text.config(height=12)
    def open_models(self):
        if self.model_window and self.model_window.winfo_exists():self.model_window.lift();return
        w=tk.Toplevel(self);self.model_window=w;w.title('COMMAND AI / Model library');w.configure(bg=BG);w.geometry('740x680');w.minsize(600,520);w.transient(self);self.after(100,lambda:round_window(w) if w.winfo_exists() else None)
        header=tk.Frame(w,bg=BG,padx=24,pady=18);header.pack(fill='x');self.label(header,'✦  Model library',23,TEXT).pack(anchor='w');self.label(header,'Choose a local model. Smaller models typically respond faster.',11,MUTED,wraplength=650).pack(anchor='w',pady=8)
        outer=tk.Frame(w,bg=BG);outer.pack(fill='both',expand=True,padx=24);canvas=tk.Canvas(outer,bg=BG,bd=0,highlightthickness=0);canvas.pack(side='left',fill='both',expand=True);canvas._cc_scroller=SmoothScroll(canvas);sb=RoundedScrollbar(outer,command=canvas._cc_scroller.direct);sb._cc_scroller=canvas._cc_scroller;sb.pack(side='right',fill='y');canvas.config(yscrollcommand=sb.set);body=tk.Frame(canvas,bg=BG);item=canvas.create_window(0,0,anchor='nw',window=body);body.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')));canvas.bind('<Configure>',lambda e:canvas.itemconfigure(item,width=e.width));self.model_rows=[]
        for tag,mode,desc in MODEL_LIBRARY:
            b=self.panel(body,14);r=tk.Frame(b,bg=CARD);r.pack(fill='x');l=tk.Frame(r,bg=CARD);l.pack(side='left',fill='x',expand=True);self.label(l,tag,13,TEXT,CARD).pack(anchor='w');self.label(l,mode+'  •  '+desc,10,MUTED,CARD).pack(anchor='w',pady=(4,0));btn=self.btn(r,'Install',lambda t=tag:self.install_model(t));btn.pack(side='right');self.model_rows.append((tag,btn))
        foot=tk.Frame(w,bg=CARD,padx=20,pady=12);foot.pack(fill='x');self.pull_status=self.label(foot,'Downloads use your own local Ollama service.',11,MUTED,CARD,wraplength=650,justify='left');self.pull_status.pack(anchor='w',pady=(0,8));self.btn(foot,'Refresh installed',self.detect_models).pack(side='left');self.btn(foot,'Stop download',self.stop_pull).pack(side='right');self.refresh_model_rows()
    def refresh_model_rows(self):
        if not self.model_window or not self.model_window.winfo_exists():return
        installed={x[0] for x in self.ai_models}
        for tag,btn in self.model_rows:
            label='Select' if tag in installed else 'Install';enabled=not (self.pulling or self.ai_running)
            if btn._text!=label or btn.enabled!=enabled:btn.config(text=label,state='normal' if enabled else 'disabled')
    def install_model(self,tag):
        if self.pulling or self.ai_running or 'ai_models' in self.busy:return
        for label,name in self.ai_model_map.items():
            if name==tag:self.ai_model.set(label);self.select_ai();self.model_window.destroy();return
        if not messagebox.askyesno('Download local model','Download '+tag+' using your own Ollama service on 127.0.0.1:11434? This uses disk space and internet data. Do not use a dedicated COREX service.',parent=self.model_window):return
        self.pulling=True;self.pull_cancel=threading.Event();cancel=self.pull_cancel;self.ai_btn.config(state='disabled');self.ai_detect.config(state='disabled');self.refresh_model_rows();self.pull_status.config(text='Starting '+tag+'…')
        def work():
            try:self.model_events.put(('done',pull_local_model(tag,cancel,lambda v:self.model_events.put(('progress',v)))))
            except Exception as e:self.model_events.put(('error',str(e)[:300]))
        threading.Thread(target=work,daemon=True).start()
    def stop_pull(self):
        if self.pulling:self.pull_cancel.set();self.pull_status.config(text='Stopping client download; Ollama may take time to stop.')
    def model_tick(self):
        if self.stop.is_set():return
        while True:
            try:k,v=self.model_events.get_nowait()
            except queue.Empty:break
            if k=='speed':self.last_speed=v;self.ai_speed.config(text=f'Last generation: {v:.1f} tokens/sec (Ollama reported)')
            elif k=='progress':
                if self.model_window and self.model_window.winfo_exists():self.pull_status.config(text=v)
            else:
                self.pulling=False;self.ai_detect.config(state='normal');self.ai_btn.config(state='normal' if self.ai_selected else 'disabled');msg=('Model installed. Refresh installed models.' if v else 'Download stopped.') if k=='done' else 'Download failed: '+str(v)
                self.ai_status.config(text=msg)
                if self.model_window and self.model_window.winfo_exists():self.pull_status.config(text=msg)
                if k=='done' and v:
                    self.ai_detect.config(state='disabled');self.ai_btn.config(state='disabled');self.task('ai_models',discover_models)
        if not self.ai_running and self.ai_mode.mode=='disabled':self.ai_mode.config(state='readonly');self.library_btn.config(state='normal')
        self.refresh_model_rows();self.after(250,self.model_tick)
    def detect_models(self):
        if not self.pulling:super().detect_models()
    def close(self):
        self.pull_cancel.set();super().close()
    def ask_ai(self):
        if self.ai_running or self.pulling or 'ai_models' in self.busy:return
        model=self.ai_model_map.get(self.ai_model.get());question=self.ai_question.get().strip()[:1500]
        if not model or not question:messagebox.showinfo('Local AI','Find installed models and enter a question.');return
        if not self.ai_consent and not messagebox.askyesno('Local AI request','Send this question, recent conversation and selected telemetry to your own local Ollama service? Inference can affect gaming performance.'):return
        self.ai_consent=True;self.last_speed=None;self.ai_speed.config(text='Measuring generation speed…');mode=self.ai_mode.get();self.ai_mode.config(state='disabled');self.library_btn.config(state='disabled')
        snap=self.last_snapshot;g=snap.get('gpu') or {};context={'cpu':snap.get('cpu_percent'),'ram':snap.get('memory_percent'),'gpu':g.get('load'),'temperature':g.get('temp'),'checks':[(a,b) for a,b,c in self.findings()]};messages=[{'role':'system','content':'Be concise and actionable. Read-only PC telemetry assistant. Explain uncertainty, do not claim to execute actions or guarantee improvements. Current selected telemetry: '+json.dumps(context)}]+self.chat[-(2 if mode=='Instant' else 4 if mode=='Fast' else 8):]+[{'role':'user','content':question}];self.chat.append({'role':'user','content':question});self.ai_running=True;self.ai_cancel=threading.Event();cancel=self.ai_cancel;self.ai_btn.config(state='disabled');self.ai_detect.config(state='disabled');self.ai_model.config(state='disabled');self.ai_stop.config(state='normal');self.put_text(self.ai_text,'\n\n'.join(('YOU: ' if x['role']=='user' else 'NOVA: ')+x['content'] for x in self.chat[-12:])+'\n\nNOVA: ');self.ai_question.delete(0,'end');self.ai_status.config(text='Generating locally…');self.after_idle(lambda:self.viewport.yview_moveto(1) if self.page=='Assistant' and not hasattr(self,'boost_canvas') else None)
        def work():
            try:self.inf_queue.put(('ai_done',ai_stream(model,messages,cancel,lambda part:self.inf_queue.put(('ai_chunk',part,None)),mode,lambda speed:self.model_events.put(('speed',speed))),None))
            except Exception as e:self.inf_queue.put(('ai_done','',str(e)))
        threading.Thread(target=work,daemon=True).start()

# GENESIS 3.4 — measured performance and local workspace personalization.
WORKSPACE_CARDS=('CPU LOAD','GPU LOAD','MEMORY','SYSTEM DRIVE')
WORKSPACE_PRESETS={
    'Genesis Mint':('Emerald',True,75,0.75,False),
    'Blackout':('Custom',False,25,0,True),
    'Glacier':('Glacier',True,100,0.75,False),
    'Nebula':('Amethyst',True,125,1,False),
    'Solar':('Solar',True,75,0.5,False),
    'Rose':('Rose',True,75,0.5,False),
}

def card_order(value):
    result=[]
    if isinstance(value,list):
        for name in value:
            if name in WORKSPACE_CARDS and name not in result:result.append(name)
    return result+[x for x in WORKSPACE_CARDS if x not in result]

def pacing_metrics(values,target):
    target=float(target)
    if not math.isfinite(target) or not 1<=target<=1000:raise ValueError('Invalid FPS target')
    xs=[x for x in values if isinstance(x,(float,int)) and math.isfinite(x) and x>0]
    result=frame_summary(xs)
    if result is None:return None
    budget=1000/target
    return {**result,'target':target,'budget':budget,'within':100*sum(x<=budget for x in xs)/len(xs),'over2':100*sum(x>2*budget for x in xs)/len(xs)}

def compare_pacing(a,b):
    if not a or not b or a['target']!=b['target']:return None
    return {'fps_pct':100*(b['fps']/a['fps']-1),'low_pct':100*(b['low']/a['low']-1),'p99_saved':a['p99']-b['p99'],'within_delta':b['within']-a['within']}

def bounded_ping(host,cancel,emit,probe=ping_once,count=10):
    if host not in ('1.1.1.1','8.8.8.8'):raise ValueError('Unsupported host')
    rows=[]
    for i in range(count):
        if cancel.is_set():return None
        rows.append(probe(host));emit(i+1,count)
        if i+1<count and cancel.wait(.5):return None
    return None if cancel.is_set() else rows

class PerformancePersonalizationApp(FluidityApp):
    def __init__(self):
        self.workspace_path=BASE/'workspace34.json'; self.workspace_order=list(WORKSPACE_CARDS);self.workspace_presets={};self.lab_runs={};self.lab_cache={};self.lab_net={};self.lab_queue=queue.Queue();self.lab_cancel=threading.Event();self.lab_active=False;self.overhead_busy=False
        try:
            prefs=json.loads(self.workspace_path.read_text());self.workspace_order=card_order(prefs.get('order'));saved=prefs.get('presets',{})
            if isinstance(saved,dict):self.workspace_presets={k:v for k,v in saved.items() if isinstance(k,str) and 0<len(k)<=40 and isinstance(v,dict)}
        except (OSError,ValueError,TypeError,AttributeError):pass
        super().__init__();self.after(200,self.lab_tick)
    def make_ui(self):
        super().make_ui()
        for group,name,build in [('Gaming','Performance lab',self.build_lab),('Preferences','Theme studio',self.build_studio)]:
            self.groups[group].append(name);p=Starfield(self.host,count=90);self.pages[name]=p;build(p);self.polish(p)
        self.tool_row(self.pages['Performance'],'Performance Lab','Measure the effect of one change using actual captures and a repeatable connection test.',[('Open Performance Lab',lambda:self.show('Performance lab'))])
        self.tool_row(self.pages['Personalize'],'Theme Studio','Switch appearance presets and reorder your dashboard.',[('Open Theme Studio',lambda:self.show('Theme studio'))])
        self.apply_accent(self.accent_name,save=False)
    def update_widgets(self):
        # Preserve visibility while allowing independent order.
        for i in range(len(WORKSPACE_CARDS)):self.dashboard_row.columnconfigure(i,weight=0,uniform='stats')
        for name,c in self.cards.items():c.grid_remove()
        visible=[n for n in self.workspace_order if n in self.widget_names]
        for i,name in enumerate(visible):
            self.dashboard_row.columnconfigure(i,weight=1,uniform='stats');self.cards[name].grid(row=0,column=i,sticky='nsew',padx=(0,8 if i<len(visible)-1 else 0))
    def save_workspace(self):
        try:
            BASE.mkdir(parents=True,exist_ok=True);tmp=self.workspace_path.with_suffix('.tmp');tmp.write_text(json.dumps({'order':self.workspace_order,'presets':self.workspace_presets},indent=2),encoding='utf-8');os.replace(tmp,self.workspace_path)
            return True
        except OSError:
            self.status.config(text='Workspace save failed. Existing saved file retained.');return False
    def build_studio(self,p):
        b=self.panel(p,24);self.label(b,'Make it yours.',24,TEXT,CARD).pack(anchor='w');self.label(b,'Instant appearance presets. No Windows settings are changed.',11,MUTED,CARD).pack(anchor='w',pady=(6,18));grid=tk.Frame(b,bg=CARD);grid.pack(fill='x')
        for i,(name,(accent,stars,density,speed,reduce)) in enumerate(WORKSPACE_PRESETS.items()):
            grid.columnconfigure(i%3,weight=1,uniform='themes');tile=tk.Frame(grid,bg=CARD);tile.grid(row=i//3,column=i%3,sticky='ew',padx=5,pady=6);swatch=tk.Canvas(tile,bg=CARD,height=45,highlightthickness=0);swatch.pack(fill='x');color='#eeeeee' if name=='Blackout' else ACCENTS[accent];swatch.bind('<Configure>',lambda e,c=swatch,col=color:(c.delete('all'),c.create_polygon(rounded_points(2,2,e.width-2,e.height-2,16),smooth=True,fill=col,outline='')));self.btn(tile,name,lambda n=name:self.choose_theme(n)).pack(fill='x')
        self.studio_note=self.label(b,'Select a preset or save your own below.',11,MUTED,CARD,wraplength=740,justify='left');self.studio_note.pack(anchor='w',pady=(12,0))
        b=self.panel(p,24);self.label(b,'Dashboard order',17,TEXT,CARD).pack(anchor='w');self.label(b,'Move your cards up or down. Hidden cards retain their position.',11,MUTED,CARD).pack(anchor='w',pady=(5,12));self.order_rows=[]
        for i in range(4):
            r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=4);l=self.label(r,'',12,TEXT,CARD);l.pack(side='left');self.order_rows.append(l);self.btn(r,'↓',lambda j=i:self.move_card(j,1)).pack(side='right',padx=(5,0));self.btn(r,'↑',lambda j=i:self.move_card(j,-1)).pack(side='right')
        self.btn(b,'Reset order',self.reset_card_order).pack(anchor='w',pady=(10,0));self.render_order()
        b=self.panel(p,24);self.label(b,'Saved workspaces',17,TEXT,CARD).pack(anchor='w');self.label(b,'Save accent, starfield, motion and dashboard layout together. No PC tuning is included.',11,MUTED,CARD,wraplength=740,justify='left').pack(anchor='w',pady=(5,12));self.workspace_name=tk.Entry(b,bg='#191919',fg=TEXT,insertbackground=TEXT,relief='flat');self.workspace_name.pack(fill='x',ipady=9);self.btn(b,'Save current workspace',self.store_workspace,True).pack(anchor='w',pady=8);self.workspace_combo=FluidCombo(b,values=sorted(self.workspace_presets),width=30);self.workspace_combo.pack(fill='x');r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=10);self.btn(r,'Load workspace',self.load_workspace).pack(side='left');self.btn(r,'Delete saved workspace',self.delete_workspace).pack(side='left',padx=8)
    def render_order(self):
        if hasattr(self,'order_rows'):
            for i,l in enumerate(self.order_rows):l.config(text=f'{i+1:02}   {self.workspace_order[i].title()}'+('  · hidden' if self.workspace_order[i] not in self.widget_names else ''))
    def move_card(self,i,d):
        j=i+d
        if not 0<=i<4 or not 0<=j<4:return
        self.workspace_order[i],self.workspace_order[j]=self.workspace_order[j],self.workspace_order[i];self.update_widgets();self.render_order();self.save_workspace()
    def reset_card_order(self):
        self.workspace_order=list(WORKSPACE_CARDS);self.update_widgets();self.render_order();self.save_workspace()
    def change_widgets(self):
        super().change_widgets();self.render_order()
    def choose_theme(self,name):
        accent,stars,density,speed,reduce=WORKSPACE_PRESETS[name]
        if self.apply_workspace({'accent':accent,'custom':'#eeeeee' if name=='Blackout' else self.custom_accent,'stars':stars,'density':density,'speed':speed,'reduce':reduce}):self.studio_note.config(text=name+' applied.')
    def apply_workspace(self,data):
        if self.game_mode_saved:
            self.studio_note.config(text='Restore Smart Boost before changing appearance.');return False
        accent=data.get('accent');custom=data.get('custom',self.custom_accent)
        if isinstance(custom,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',custom):self.custom_accent=custom;ACCENTS['Custom']=custom;self.custom_sample.config(bg=custom)
        if isinstance(accent,str) and accent in ACCENTS:self.apply_accent(accent,save=False)
        self.stars_enabled=bool(data.get('stars',self.stars_enabled));self.star_btn.config(text='Stars: '+('ON' if self.stars_enabled else 'OFF'));self.reduce_motion=bool(data.get('reduce',self.reduce_motion));self.motion_btn.config(text='Reduce motion: '+('ON' if self.reduce_motion else 'OFF'));self.density_var.set(clamp_number(data.get('density'),25,150,self.star_density));self.motion_var.set(clamp_number(data.get('speed'),0,2,self.star_motion));self.change_motion()
        if 'order' in data:self.workspace_order=card_order(data['order'])
        if isinstance(data.get('visible'),list):
            self.widget_names=[n for n in WORKSPACE_CARDS if n in data['visible']]
            for n,v in self.widget_vars.items():v.set(n in self.widget_names)
        self.update_widgets();self.render_order();self.save_prefs();self.save_fluidity();self.save_workspace();return True
    def store_workspace(self):
        if self.game_mode_saved:self.studio_note.config(text='Restore Smart Boost before saving a workspace.');return
        name=self.workspace_name.get().strip()
        if not 1<=len(name)<=40:self.studio_note.config(text='Enter a workspace name (1–40 characters).');return
        if name in self.workspace_presets and not messagebox.askyesno('Replace workspace',f'Replace {name}?',parent=self):return
        if len(self.workspace_presets)>=30 and name not in self.workspace_presets:self.studio_note.config(text='Maximum 30 saved workspaces.');return
        self.workspace_presets[name]={'accent':self.accent_name,'custom':self.custom_accent,'stars':self.stars_enabled,'density':self.star_density,'speed':self.star_motion,'reduce':self.reduce_motion,'order':list(self.workspace_order),'visible':list(self.widget_names)};ok=self.save_workspace();self.workspace_combo.config(values=sorted(self.workspace_presets));self.workspace_combo.set(name);self.studio_note.config(text='Workspace saved.' if ok else 'Could not write workspace to disk.')
    def load_workspace(self):
        name=self.workspace_combo.get();data=self.workspace_presets.get(name)
        if data and self.apply_workspace(data):self.studio_note.config(text='Loaded '+name)
    def delete_workspace(self):
        name=self.workspace_combo.get()
        if name in self.workspace_presets and messagebox.askyesno('Delete workspace',f'Delete {name}?',parent=self):
            del self.workspace_presets[name];self.save_workspace();self.workspace_combo.config(values=sorted(self.workspace_presets));self.workspace_combo.set('');self.studio_note.config(text='Workspace removed from the list.')
    def build_lab(self,p):
        b=self.panel(p,24);self.label(b,'Measure. Change. Compare.',24,TEXT,CARD).pack(anchor='w');self.label(b,'Record the same scene twice in Frame Lab. Change one setting between runs. No FPS or latency improvement is guaranteed.',11,MUTED,CARD,wraplength=740,justify='left').pack(anchor='w',pady=(6,14));self.btn(b,'Open Frame Lab',lambda:self.show('Frame lab'),True).pack(anchor='w');r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=(14,6));self.label(r,'FPS target',12,TEXT,CARD).pack(side='left');self.pacing_target=FluidCombo(r,values=['30','60','90','120','144','165','180','240','360'],width=10);self.pacing_target.set('180');self.pacing_target.pack(side='left',padx=12);self.pacing_target.bind('<<ComboboxSelected>>',lambda e:self.render_lab());self.lab_budget=self.label(r,'',11,MUTED,CARD);self.lab_budget.pack(side='left');r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=10)
        for name in ('Before','After'):self.btn(r,'Use capture as '+name,lambda n=name:self.take_lab_capture(n)).pack(side='left',padx=(0,8))
        self.lab_capture_note=self.label(b,'No captures selected.',11,MUTED,CARD,wraplength=740,justify='left');self.lab_capture_note.pack(anchor='w');self.lab_result=self.label(b,'',12,TEXT,CARD,wraplength=740,justify='left');self.lab_result.pack(anchor='w',pady=(12,0));self.lab_compare=self.label(b,'',14,GREEN,CARD,wraplength=740,justify='left');self.lab_compare.pack(anchor='w',pady=(8,0));self.pacing_plot=tk.Canvas(b,bg=CARD,height=112,highlightthickness=0);self.pacing_plot.pack(fill='x',pady=(8,0));self.pacing_plot.bind('<Configure>',lambda e:self.draw_pacing());self.render_lab()
        b=self.panel(p,24);self.label(b,'Connection A/B test',17,TEXT,CARD).pack(anchor='w');self.label(b,'Ten public ICMP probes per run. Compare the same destination and network conditions; not game-server latency or input delay.',11,MUTED,CARD,wraplength=740,justify='left').pack(anchor='w',pady=(5,12));self.lab_host=FluidCombo(b,values=['1.1.1.1','8.8.8.8'],width=16);self.lab_host.set('1.1.1.1');self.lab_host.pack(anchor='w');r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=10);self.lab_buttons=[]
        for name in ('Before','After'):
            btn=self.btn(r,'Test '+name,lambda n=name:self.start_lab_ping(n));btn.pack(side='left',padx=(0,8));self.lab_buttons.append(btn)
        self.lab_stop=self.btn(r,'Cancel',self.cancel_lab_ping);self.lab_stop.pack(side='left');self.lab_stop.config(state='disabled');self.lab_net_note=self.label(b,'No tests yet.',11,MUTED,CARD);self.lab_net_note.pack(anchor='w');self.lab_net_result=self.label(b,'',12,TEXT,CARD,wraplength=740,justify='left');self.lab_net_result.pack(anchor='w',pady=8)
        b=self.panel(p,24);self.label(b,'Command Center overhead',17,TEXT,CARD).pack(anchor='w');self.label(b,'Sample this app’s own process CPU and resident memory. Compare normal monitoring and Smart Boost. Child processes are not included.',11,MUTED,CARD,wraplength=740,justify='left').pack(anchor='w',pady=(5,12));self.overhead_button=self.btn(b,'Sample app usage',self.sample_overhead);self.overhead_button.pack(anchor='w');self.overhead_note=self.label(b,'No sample yet.',12,TEXT,CARD,wraplength=740,justify='left');self.overhead_note.pack(anchor='w',pady=(10,0))
        self.tool_row(p,'Controlled changes','Use existing reversible power-plan and adapter controls. Change only one setting and compare results. Higher refresh rate is not an FPS boost.',[('Power plans',lambda:self.show('Optimize')),('Adapter settings',lambda:self.show('Adapter settings')),('Latency lab',lambda:self.show('Latency lab'))]);self.tool_row(p,'System controls','Open built-in controls. Command Center does not automatically disable services or modify game processes.',[('Gaming preferences',lambda:self.open_settings('ms-settings:gaming-gamemode')),('Monitor',lambda:self.show('Display controls')),('Display',lambda:self.open_settings('ms-settings:display'))]);self.btn(p,'Export A/B results',self.export_lab).pack(anchor='w',pady=8)
    def take_lab_capture(self,name):
        key=self.frame_selector.get();values=self.frame_groups.get(key,[])
        if not frame_summary(values):self.lab_capture_note.config(text='Import or record a valid capture in Frame Lab first.');return
        if len(values)>2000000:self.lab_capture_note.config(text='Capture is too large for the comparison lab. Use a shorter capture.');return
        self.lab_runs[name]=(key.split(' | ')[0],list(values));self.lab_cache.clear();self.lab_capture_note.config(text=name+' captured: '+key.split(' | ')[0]);self.render_lab()
    def lab_metrics(self):
        target=float(self.pacing_target.get())
        if target not in self.lab_cache:self.lab_cache[target]={name:{'game':game,**pacing_metrics(values,target)} for name,(game,values) in self.lab_runs.items()}
        return self.lab_cache[target]
    def render_lab(self):
        target=float(self.pacing_target.get());self.lab_budget.config(text=f'{1000/target:.2f} ms per frame');rows=self.lab_metrics();lines=[]
        for name,r in rows.items():lines.append(f"{name} • {r['game']} • {r['count']:,} frames\n{r['fps']:.1f} avg FPS | {r['low']:.1f} 1% low | {r['p99']:.2f} ms P99\n{r['within']:.1f}% within target | {r['over2']:.1f}% over twice the budget")
        self.lab_result.config(text='\n\n'.join(lines));a,b=rows.get('Before'),rows.get('After');d=compare_pacing(a,b)
        if d and a['game'].casefold()!=b['game'].casefold():text='Different game processes — comparison not meaningful.';color=AMBER
        elif d:text=f"FPS {d['fps_pct']:+.1f}%  |  1% low {d['low_pct']:+.1f}%\nP99 reduction {d['p99_saved']:+.2f} ms  |  Within budget {d['within_delta']:+.1f} pp";color=TEXT
        else:text='';color=TEXT
        self.lab_compare.config(text=text,fg=color);self.draw_pacing()
    def draw_pacing(self):
        c=self.pacing_plot;w=max(1,c.winfo_width());c.delete('all');rows=self.lab_metrics()
        for i,name in enumerate(('Before','After')):
            y=12+i*48;r=rows.get(name);x=95;end=max(x+2,w-110);c.create_text(4,y+12,anchor='w',text=name,fill=TEXT,font=('Segoe UI',11));c.create_polygon(rounded_points(x,y,end,y+24,9),smooth=True,fill='#262626',outline='')
            if r:
                fraction=r['within']/100;right=x+(end-x)*fraction
                if right>x+1:c.create_polygon(rounded_points(x,y,right,y+24,9),smooth=True,fill='#888888' if name=='Before' else ACCENTS[self.accent_name],outline='')
            c.create_text(w-4,y+12,anchor='e',text=f"{r['within']:.1f}%" if r else '—',fill=TEXT,font=('Segoe UI',11))
    def sample_overhead(self):
        if self.overhead_busy:return
        self.overhead_busy=True;self.overhead_button.config(state='disabled');self.overhead_note.config(text='Measuring for one second…');profile=self.profile
        def work():
            try:
                p=psutil.Process();cpu=p.cpu_percent(interval=1)/max(1,psutil.cpu_count() or 1);ram=p.memory_info().rss/1024**2;self.lab_queue.put(('overhead',(profile,cpu,ram)))
            except Exception:self.lab_queue.put(('overhead',None))
        threading.Thread(target=work,daemon=True).start()
    def start_lab_ping(self,name):
        if self.lab_active:return
        host=self.lab_host.get()
        if host not in ('1.1.1.1','8.8.8.8'):return
        self.lab_active=True;self.lab_cancel=threading.Event();cancel=self.lab_cancel;self.lab_host.config(state='disabled');self.lab_stop.config(state='normal');self.lab_net_note.config(text='Starting '+name+'…')
        for btn in self.lab_buttons:btn.config(state='disabled')
        def work():
            try:rows=bounded_ping(host,cancel,lambda i,n:self.lab_queue.put(('progress',f'{name} • {i}/{n} probes')));self.lab_queue.put(('done',(name,host,rows)))
            except Exception:self.lab_queue.put(('error',None))
        threading.Thread(target=work,daemon=True).start()
    def cancel_lab_ping(self):
        self.lab_cancel.set();self.lab_net_note.config(text='Cancelling after current probe…');self.lab_stop.config(state='disabled')
    def lab_tick(self):
        if self.stop.is_set():return
        while True:
            try:kind,data=self.lab_queue.get_nowait()
            except queue.Empty:break
            if kind=='overhead':
                self.overhead_busy=False;self.overhead_button.config(state='normal');self.overhead_note.config(text=f'{data[0]} at start • {data[1]:.2f}% total logical CPU capacity • {data[2]:.1f} MiB resident memory' if data else 'Process sample unavailable.');continue
            if kind=='progress':
                if not self.lab_cancel.is_set():self.lab_net_note.config(text=data)
                continue
            self.lab_active=False;self.lab_host.config(state='readonly');self.lab_stop.config(state='disabled')
            for btn in self.lab_buttons:btn.config(state='normal')
            if kind=='done' and data[2] is not None and not self.lab_cancel.is_set():
                name,host,rows=data;self.lab_net[name]={'host':host,'samples':rows,**stats(rows)};self.lab_net_note.config(text=name+' completed.');self.render_net_lab()
            else:self.lab_net_note.config(text='Test cancelled or unavailable. Previous results retained.')
        self.after(200,self.lab_tick)
    def render_net_lab(self):
        lines=[]
        for name,r in self.lab_net.items():lines.append(f"{name} • {r['host']}  |  Avg {fmt(r['avg'],' ms',1)}  |  Variation {fmt(r['jitter'],' ms',1)}  |  Missing {fmt(r['loss'],'%',0)}")
        a,b=self.lab_net.get('Before'),self.lab_net.get('After')
        if a and b:
            if a['host']!=b['host']:lines.append('Different destinations — do not compare.')
            elif a['avg'] is not None and b['avg'] is not None:lines.append(f"Average latency change: {b['avg']-a['avg']:+.1f} ms | Missing replies: {b['loss']-a['loss']:+.1f} pp")
        self.lab_net_result.config(text='\n\n'.join(lines))
    def export_lab(self):
        path=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('JSON report','*.json')],initialfile='genesis-ab-results.json')
        if not path:return
        try:Path(path).write_text(json.dumps({'version':VERSION,'frame_metrics':self.lab_metrics(),'public_ping':self.lab_net,'note':'Same scene and conditions required; no input latency measurement.'},indent=2),encoding='utf-8');self.status.config(text='A/B report exported.')
        except OSError:messagebox.showerror('Export failed','Could not write the selected file.')
    def close(self):
        self.lab_cancel.set();super().close()


# ASCENSION navigation: one plain-language directory for every retained tool.
TOOL_GROUPS = {
 'Gaming': [
  ('Smart boost','Gaming mode','Reduce Command Center’s own background activity while playing.','fps speed boost'),
  ('Frame lab','Measure my FPS','Record or import PresentMon frames to see FPS and stutters.','fps stutter capture'),
  ('Performance lab','Compare performance','Test before and after a change using real captures and ping.','fps benchmark test'),
  ('Performance','Performance settings','See running CPU-heavy apps and monitoring controls.','cpu fps processes'),
  ('Game hub','My games','Save games and prepare a recording target.','fortnite roblox'),
  ('Overlay','FPS and hardware overlay','Show live readings in a separate desktop window.','hud fps widget'),
  ('Latency lab','Mouse and reaction tests','Check mouse event delivery and reaction time; not total input lag.','mouse keyboard polling latency'),
  ('Benchmark lab','Saved benchmark results','Compare saved game capture results.','fps history'),
  ('Session lab','Record PC usage','Record hardware activity over time and export it.','session cpu gpu'),
  ('Gaming profiles','Monitoring frequency','Choose how often this app collects data.','quiet balanced gaming'),
  ('Optimize','Windows power plans','Choose an installed power plan and restore the saved original.','power windows optimize')],
 'Connection': [
  ('Network watch','Test for lag spikes','Monitor public and gateway ping and missing replies.','ping packet loss jitter lag'),
  ('Connection intelligence','Understand my connection','Explain recent network test results. Start the test first.','ping internet score'),
  ('Network','Ping and network details','Run a manual ping or route test and inspect link information.','traceroute ethernet wifi'),
  ('Adapter settings','Network adapter details','Inspect your network card. Adapter changes are locked in preview.','ethernet speed duplex moderation')],
 'Storage': [
  ('Intelligence','Check for problems','See possible issues based on recent readings.','diagnostics health bottleneck'),
  ('Overview','Live PC readings','See CPU, graphics, memory and system-drive usage.','dashboard telemetry'),
  ('Storage health','Check drive health','Read reported drive health and available space.','ssd hdd storage'),
  ('Hardware','My PC specifications','See hardware details, CPU activity and memory usage.','cpu gpu ram specs'),
  ('Storage analyzer','Find large files','Scan a selected system-drive folder without deleting anything.','disk cleanup space'),
  ('Alerts','PC alerts','View optional local alerts from recent readings.','notifications warnings'),
  ('Reports','Export a PC report','Save a local diagnostic snapshot.','export json')],
 'Assistant': [('Assistant','Ask AI','Ask about your PC using a local model or offline explanations.','ollama chat models help')],
 'Preferences': [
  ('Theme studio','Themes and layouts','Pick a color theme, reorder cards and save workspaces.','color theme custom'),
  ('Appearance','App display and motion','Change fullscreen, colors and animation accessibility.','reduce motion settings'),
  ('Personalize','Customize details','Adjust stars, accent and dashboard visibility.','background widgets'),
  ('Quick actions','Favorite tools','Configure shortcuts for your most-used tools.','shortcuts favorites'),
  ('Restore center','Undo app changes','Restore app monitoring and supported settings saved by this preview.','restore recovery backup'),
  ('Getting started','Help and updates','Learn the basics, check releases or report a problem.','support guide update discord')]
}
TOOL_GROUPS['Preferences'][0:0]=[
 ('Mouse controls','Mouse settings','Change pointer speed, acceleration, buttons and scrolling.','mouse sensitivity epp'),
 ('Display controls','Monitor settings','Read and test supported resolution and refresh rate.','display monitor hz resolution'),
 ('Keyboard controls','Keyboard settings','Change key repeat and test keys.','keyboard typing'),
 ('Audio controls','Sound settings','Adjust default playback volume and mute.','audio headphones speakers')]
TOOL_GROUPS['Storage'].append(('Startup overview','Startup apps','Read common startup entries without opening another app.','startup background apps'))
TOOL_GROUPS['Gaming'].insert(3,('Gaming system','Windows gaming preferences','See supported controls and which driver settings are not editable.','game mode graphics captures'))
TOOL_GROUPS['Connection'].insert(1,('Network lab pro','Compare connection speed','Compare idle and loaded ping and public DNS response time.','bufferbloat dns latency'))
SETTINGS_ROUTES={
 'ms-settings:mousetouchpad':'Mouse controls','ms-settings:display':'Display controls','ms-settings:display-advanced':'Display controls',
 'ms-settings:display-advancedgraphics':'Gaming system','ms-settings:gaming-gamemode':'Gaming system','ms-settings:gaming-gamedvr':'Gaming system',
 'ms-settings:startupapps':'Startup overview','ms-settings:network-wifi':'Adapter settings','ms-settings:network-ethernet':'Adapter settings','ms-settings:network-advancedsettings':'Adapter settings'}
GROUP_TITLES={'Home':'Home','Gaming':'Improve gaming','Connection':'Fix internet lag','Storage':'Check my PC','Assistant':'Ask AI','Preferences':'Settings','All tools':'All tools'}
GROUP_DETAILS={'Gaming':'Start with gaming mode or measure your FPS. More detailed tools are below.','Connection':'Start a ping test to find out when your connection becomes unstable.','Storage':'Find possible problems, check your hardware and see how much space is left.','Preferences':'Manage mouse, display, keyboard and sound. App appearance is below.'}
HUBS={'Home':'Start','Gaming':'Gaming home','Connection':'Internet home','Storage':'PC home','Preferences':'Settings home','All tools':'Tool directory'}
TOOL_INFO={n:(title,desc,words) for rows in TOOL_GROUPS.values() for n,title,desc,words in rows}

def find_tools(text):
    terms=text.casefold().split()
    return [n for n,(title,desc,words) in TOOL_INFO.items() if all(t in (' '.join((n,title,desc,words))).casefold() for t in terms)]

class TaskTile(RoundButton):
    def __init__(self,parent,title,detail,command,number=''):
        self.title_text=title;self.detail=detail;self.number=number
        super().__init__(parent,title,command,width=240);self.configure(height=122,width=240)
    def draw(self):
        self.delete('all');w=max(2,self.winfo_width());h=max(2,self.winfo_height());inset=1+2*self.press_level
        fill=blend('#141616','#303b36',self.hover_level*.65)
        self.create_polygon(rounded_points(inset,inset,w-inset-1,h-inset-1,18),smooth=True,fill=fill,outline=TEXT if self.focus_get()==self else '#303633')
        title_id=self.create_text(18,15,anchor='nw',text=self.title_text,fill=TEXT,font=('Segoe UI',13,'bold'),width=max(80,w-58))
        y=max(44,self.bbox(title_id)[3]+5);self.create_text(18,y,anchor='nw',text=self.detail,fill=MUTED,font=('Segoe UI',10),width=max(80,w-40))
        self.create_text(w-18,20,anchor='ne',text='›',fill=ACCENTS.get(getattr(self.winfo_toplevel(),'accent_name','Glacier'),CYAN),font=('Segoe UI',19))

class AscensionApp(PerformancePersonalizationApp):
    def __init__(self):
        self.simple_ready=False;self.back_stack=[];self.search_tiles={}
        super().__init__();self.title('Command Center | ASCENSION 4.0 Foundation · Fluid controls');self.after(250,self.home_tick)
    def make_ui(self):
        super().make_ui()
        self.foundation_pages()
        assert set(TOOL_INFO)==set(self.pages), (set(self.pages)-set(TOOL_INFO),set(TOOL_INFO)-set(self.pages))
        self.groups={g:([HUBS[g]] if g in HUBS else [])+[r[0] for r in TOOL_GROUPS.get(g,[])] for g in GROUP_TITLES}
        side=self.group_buttons['Home'].master
        for w in list(side.winfo_children()):w.destroy()
        self.group_buttons={}
        self.label(side,'✦  COMMAND',18,CYAN,SIDE).pack(anchor='w',padx=20,pady=(24,0))
        self.label(side,'CENTER',18,TEXT,SIDE).pack(anchor='w',padx=20)
        self.label(side,'ASCENSION  /  INTELLIGENCE',9,MUTED,SIDE).pack(anchor='w',padx=20,pady=(4,20))
        for g,title in GROUP_TITLES.items():
            b=self.btn(side,title,lambda g=g:self.show(self.groups[g][0]));b.config(height=45);b.pack(fill='x',padx=14,pady=4);self.group_buttons[g]=b
        self.label(side,'Local tools • No automatic\nWindows changes',10,MUTED,SIDE,justify='left').pack(side='bottom',anchor='w',padx=20,pady=18)
        for n in HUBS.values():self.pages[n]=Starfield(self.host,count=75)
        self.build_start()
        for g in GROUP_DETAILS:self.build_hub(g)
        self.build_directory()
        # Context above every retained page, including actions reached from old shortcuts.
        for n,(title,desc,words) in TOOL_INFO.items():
            p=self.pages[n];children=p.pack_slaves();note=self.label(p,desc,11,MUTED,wraplength=720,justify='left',anchor='w')
            note.pack(fill='x',pady=(0,14),**({'before':children[0]} if children else {}))
        p=self.pages['Smart boost'];hero=self.boost_status.master
        self.explicit_boost=self.btn(hero,'Turn on gaming mode',self.boost_click,True);self.explicit_boost.pack(pady=(0,12),before=self.boost_values[0].master.master)
        self.tool_row(p,'Optional changes, separately approved','Gaming mode only reduces app overhead. Change power or display independently, then compare a repeatable test.',[('Power plans',lambda:self.show('Optimize')),('Display',lambda:self.show('Display controls')),('Compare results',lambda:self.show('Performance lab'))])
        self.ai_detect.config(text='Find installed models');self.library_btn.config(text='Download AI model')
        self.put_text(self.ai_text,'How can I help your PC?\n\nNo AI model yet? Select Download AI model, or use Explain without AI for a quick check. Ollama is optional.')
        self.simple_ready=True;self.show('Start',remember=False);self.apply_accent(self.accent_name,save=False)
        self.bind('<Control-k>',lambda e:self.open_search());self.bind('<Alt-Left>',lambda e:self.go_back())
    def grid_tiles(self,parent,items):
        grid=tk.Frame(parent,bg=BG);grid.pack(fill='x',pady=(0,8));tiles=[]
        for i,(n,title,desc) in enumerate(items):
            grid.columnconfigure(i%2,weight=1,uniform='tiles');tile=TaskTile(grid,title,desc,lambda n=n:self.show(n));tile.grid(row=i//2,column=i%2,sticky='ew',padx=(0,7) if i%2==0 else (7,0),pady=6);tiles.append(tile)
        return tiles
    def build_start(self):
        p=self.pages['Start'];b=self.panel(p,22)
        self.label(b,'What would you like to do?',25,TEXT,CARD).pack(anchor='w');self.label(b,'Choose a goal. We’ll show you the tools you need.',12,MUTED,CARD).pack(anchor='w',pady=(6,12))
        self.home_reading=self.label(b,'Reading your PC…',11,CYAN,CARD,wraplength=700,justify='left');self.home_reading.pack(anchor='w')
        self.grid_tiles(p,[('Gaming home','Improve gaming','Reduce app overhead, measure FPS and investigate stutters.'),('Internet home','Fix internet lag','Test ping, packet loss and connection stability.'),('PC home','Check my PC','Find possible issues, check drive health and view specs.'),('Assistant','Ask AI','Get plain-language help with your PC.')])
        b=self.panel(p,16);self.label(b,'Looking for something else?',14,TEXT,CARD).pack(anchor='w');r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=(10,0));self.btn(r,'Browse all tools',self.open_search).pack(side='left');self.btn(r,'Manage PC settings',lambda:self.show('Settings home')).pack(side='left',padx=10)
        self.label(p,'Foundation preview: supported settings require approval. GENESIS settings remain separate.',10,MUTED,wraplength=710,justify='left').pack(anchor='w',pady=4)
    def build_hub(self,g):
        p=self.pages[HUBS[g]];self.label(p,GROUP_DETAILS[g],12,MUTED,wraplength=700,justify='left').pack(anchor='w',pady=(0,12));self.label(p,'Start here',17,TEXT).pack(anchor='w',pady=(4,2))
        rows=TOOL_GROUPS[g];limit=4 if g=='Preferences' else 3;self.grid_tiles(p,[(n,t,d) for n,t,d,_ in rows[:limit]])
        if len(rows)>limit:
            box=self.disclosure(p,'More tools  •  '+str(len(rows)-limit));self.grid_tiles(box,[(n,t,d) for n,t,d,_ in rows[limit:]])
    def build_directory(self):
        p=self.pages['Tool directory'];self.label(p,'Search for what you want to do, such as FPS, ping, storage or themes.',12,MUTED,wraplength=720,justify='left').pack(anchor='w',pady=(0,12))
        self.tool_query=tk.StringVar();b=self.panel(p,12);self.search_entry=tk.Entry(b,textvariable=self.tool_query,font=('Segoe UI',14),bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat');self.search_entry.pack(fill='x',ipady=8);self.search_entry.bind('<Return>',self.open_first_result)
        self.result_count=self.label(p,'',11,MUTED);self.result_count.pack(anchor='w',pady=4)
        self.result_grid=tk.Frame(p,bg=BG);self.result_grid.pack(fill='x');self.result_grid.columnconfigure(0,weight=1,uniform='results');self.result_grid.columnconfigure(1,weight=1,uniform='results')
        for n,(title,desc,words) in TOOL_INFO.items():self.search_tiles[n]=TaskTile(self.result_grid,title,desc,lambda n=n:self.show(n))
        self.tool_query.trace_add('write',self.filter_tools);self.filter_tools()
    def filter_tools(self,*_):
        matches=find_tools(self.tool_query.get());self.result_count.config(text=f'{len(matches)} tools found' if matches else 'No matches. Try FPS, ping, drive or theme.')
        for t in self.search_tiles.values():t.grid_forget()
        for i,n in enumerate(matches):self.search_tiles[n].grid(row=i//2,column=i%2,sticky='ew',padx=6,pady=6)
        if self.simple_ready:self.after_idle(self.fit_page)
    def open_first_result(self,event=None):
        matches=find_tools(self.tool_query.get())
        if matches:self.show(matches[0])
    def open_search(self):
        self.show('Tool directory');self.search_entry.focus_set();self.search_entry.select_range(0,'end');return 'break'
    def tool_library(self):self.open_search() if self.simple_ready else super().tool_library()
    def complete_guide(self):
        super().complete_guide()
        if self.simple_ready:self.show('Start',remember=False)
    def show(self,n,remember=True):
        if not self.simple_ready:return super().show(n)
        active=getattr(self,"_fluid_open",None)
        if active:active.dismiss(False)
        if n not in self.pages:return
        if remember and n!=self.page:self.back_stack=(self.back_stack+[self.page])[-40:]
        for p in self.pages.values():p.pack_forget()
        self.pages[n].pack(fill='both',expand=True,padx=12,pady=8);self.page=n
        g=next(k for k,v in self.groups.items() if n in v);self.heading.config(text=TOOL_INFO[n][0] if n in TOOL_INFO else GROUP_TITLES[g])
        for w in self.subnav.winfo_children():w.destroy()
        self.nav={}
        if n!='Start':self.btn(self.subnav,'‹ Back',self.go_back).pack(side='left',padx=(0,10))
        self.label(self.subnav,'Home' if n=='Start' else ('Home  /  '+GROUP_TITLES[g]),10,MUTED).pack(side='left');self.btn(self.subnav,'Search tools  Ctrl+K',self.open_search).pack(side='right')
        for k,b in self.group_buttons.items():b.config(bg='#20332a' if k==g else '#101010',fg=ACCENTS[self.accent_name] if k==g else MUTED)
        self.page_scroller.cancel();self.viewport.yview_moveto(0);self.after_idle(self.fit_page)
        callbacks={'Session lab':self.update_session,'Hardware':self.draw_cores,'Network':self.refresh_adapters,'Optimize':self.refresh_power,'Intelligence':self.refresh_intelligence,'Network watch':self.refresh_watch,'Performance':self.update_performance_mode,'Benchmark lab':self.refresh_benchmarks,'Restore center':self.refresh_restore,'Connection intelligence':self.refresh_connection,'Smart boost':self.draw_boost}
        if n in callbacks:callbacks[n]()
        if n in ('Mouse controls','Keyboard controls'):self.read_inputs(n)
        elif n=='Display controls':self.read_display()
        elif n=='Audio controls':self.read_audio()
    def go_back(self):
        self.show(self.back_stack.pop() if self.back_stack else 'Start',remember=False);return 'break'
    def draw_boost(self):
        super().draw_boost()
        if hasattr(self,'explicit_boost'):
            active=bool(self.game_mode_saved);txt='Turn off gaming mode' if active else 'Turn on gaming mode'
            if self.explicit_boost._text!=txt:self.explicit_boost.config(text=txt)
            self.boost_hint.config(text='Reduces this app’s monitoring overhead. Does not overclock or change Windows.')
    def apply_accent(self,name,save=True):
        super().apply_accent(name,save)
        if self.simple_ready:
            def repaint(w):
                if isinstance(w,TaskTile):w.draw()
                for child in w.winfo_children():repaint(child)
            repaint(self)
    def home_tick(self):
        if self.stop.is_set():return
        if self.page=='Start':
            s=self.last_snapshot;g=s.get('gpu') or {};self.home_reading.config(text='Live PC readings  •  CPU '+fmt(s.get('cpu_percent'),'%')+'   /   RAM '+fmt(s.get('memory_percent'),'%')+'   /   GPU '+fmt(g.get('load'),'%'))
        self.after(1000,self.home_tick)
    def preview_locked(self):messagebox.showinfo('Preview safety','Adapter modifications are disabled in this preview. Use GENESIS 3.4 to restore earlier GENESIS changes.')
    def apply_power(self):
        if WIN:super().apply_power()
    def restore_power(self):
        if WIN:super().restore_power()
    def apply_moderation(self):self.preview_locked()
    def restore_moderation(self):self.preview_locked()
    def task(self,key,fn):
        if key=='moderation':return self.preview_locked()
        return super().task(key,fn)
    def update_mod_buttons(self):
        super().update_mod_buttons();self.mod_apply.config(state='disabled');self.mod_restore.config(state='disabled')
    def poll(self):
        super().poll()
        if not WIN and hasattr(self,'power_apply'):
            for btn in (self.power_apply,self.power_restore):
                if btn.enabled:btn.config(state='disabled')

    def foundation_pages(self):
        self.native_journal=fn.ChangeJournal(BASE/'input_restore.json');self.native_rows={};self.native_pending=None;self.foundation_queue=queue.Queue();self.foundation_busy=set();self.load_samples={};self.audio_original=None
        for key in ('Mouse controls','Keyboard controls','Display controls','Audio controls','Startup overview','Gaming system','Network lab pro'):
            self.pages[key]=Starfield(self.host,count=75)
        self.build_input('Mouse controls',[('pointer','Pointer speed','Windows desktop pointer speed; raw-input games may ignore it.',list(range(1,21))),('accel','Pointer acceleration','Off preserves existing thresholds; On uses Windows acceleration.',[0,1]),('scroll','Scroll lines','Lines per wheel notch; Page scrolls a whole page.',list(range(0,21))+[0xffffffff]),('double','Double-click time','Maximum milliseconds between clicks.',list(range(200,1001,50))),('primary','Primary button','Left or right mouse button.',[0,1])])
        self.build_input('Keyboard controls',[('repeat','Key repeat speed','Higher numbers repeat faster when a key is held.',list(range(32))),('delay','Key repeat delay','0 is shortest; 3 is longest.',list(range(4)))])
        p=self.pages['Display controls'];self.section(p,'Your primary display','Select a mode reported by your driver. Test it for 15 seconds; keep it only if the picture works. Scaling, HDR and secondary-monitor topology are not editable here.')
        b=self.panel(p);self.display_status=self.label(b,'Read current display to begin.',12,MUTED,CARD,wraplength=700,justify='left');self.display_status.pack(anchor='w',pady=8);self.display_choice=FluidCombo(b,state='readonly');self.display_choice.pack(fill='x',pady=8);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.btn(r,'Read display',self.read_display).pack(side='left');self.display_apply=self.btn(r,'Test selected mode',self.test_display,True);self.display_apply.pack(side='left',padx=8);self.display_apply.config(state='disabled');self.display_modes={}
        self.tool_row(p,'What does refresh rate mean?','Higher refresh rate can make motion smoother. It does not increase game FPS. Use Measure my FPS for actual game performance.',[('Measure my FPS',lambda:self.show('Frame lab'))])
        p=self.pages['Audio controls'];self.section(p,'Sound','Read and adjust the current default playback device. Other device selection and microphone properties are not supported yet.')
        b=self.panel(p);self.audio_status=self.label(b,'Read audio to begin.',12,MUTED,CARD,wraplength=700,justify='left');self.audio_status.pack(anchor='w');self.audio_level=tk.IntVar(value=0);self.audio_mute=tk.BooleanVar(value=False);self.audio_slider=tk.Scale(b,from_=0,to=100,orient='horizontal',variable=self.audio_level,bg=CARD,fg=TEXT,troughcolor=LINE,highlightthickness=0);self.audio_slider.pack(fill='x');self.check(b,'Mute playback',self.audio_mute,lambda:None);r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=8);self.btn(r,'Read audio',self.read_audio).pack(side='left');self.audio_apply=self.btn(r,'Apply volume',self.apply_audio,True);self.audio_apply.pack(side='left',padx=8);self.audio_apply.config(state='disabled');self.btn(r,'Undo volume',self.undo_audio).pack(side='left');self.audio_id=None
        p=self.pages['Startup overview'];self.section(p,'Apps that start with Windows','Read common startup entries, without launching Task Manager. This is an inventory, not a complete list of scheduled tasks or packaged startup apps. No entries are changed.');self.startup_note=self.label(p,'Click Read startup apps.',11,MUTED,wraplength=700,justify='left');self.startup_note.pack(anchor='w');self.btn(p,'Read startup apps',lambda:self.foundation_job('startup',self.startup_inventory),True).pack(anchor='w',pady=10);self.startup_text=self.text_area(p);self.startup_text.config(height=14)
        p=self.pages['Gaming system'];self.section(p,'Windows gaming preferences','Game Mode, per-game graphics and background recording are controlled by Windows and GPU drivers. This preview does not write undocumented registry settings or pretend to change them.');self.tool_row(p,'What you can change here','Adjust supported display, mouse and power settings, then measure results.',[('Display',lambda:self.show('Display controls')),('Mouse',lambda:self.show('Mouse controls')),('Power',lambda:self.show('Optimize'))]);self.tool_row(p,'Find background load','Inspect CPU-heavy programs without automatically closing anything.',[('Running apps',lambda:self.show('Performance')),('Startup apps',lambda:self.show('Startup overview'))])
        p=self.pages['Network lab pro'];self.section(p,'Is your connection slower under load?','Run an idle test while downloads are stopped, then repeat during a download you already control. Tests send only small ICMP packets to 1.1.1.1. This is a manual load comparison, not a full standardized bufferbloat test.');b=self.panel(p);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.btn(r,'1. Test idle',lambda:self.start_load('idle'),True).pack(side='left');self.btn(r,'2. Test under load',lambda:self.start_load('loaded')).pack(side='left',padx=10);self.load_note=self.label(b,'No tests yet.',12,MUTED,CARD,wraplength=700,justify='left');self.load_note.pack(anchor='w',pady=12);self.section(p,'Compare DNS response times','Send three example-domain queries to each public resolver (Cloudflare, Google, Quad9). Does not change DNS or measure game-server ping.');self.btn(p,'Compare DNS',lambda:self.foundation_job('dns',fn.dns_comparison),True).pack(anchor='w');self.dns_note=self.label(p,'No tests yet.',12,MUTED,wraplength=700,justify='left');self.dns_note.pack(anchor='w',pady=12);self.tool_row(p,'Connection details','See adapters, link speed, DNS and recent connection stability.',[('Adapter details',lambda:self.show('Adapter settings')),('Lag spikes',lambda:self.show('Network watch'))]);self.tool_row(self.pages['Restore center'],'Mouse and keyboard changes','Original values saved by this preview can be restored individually.',[('Mouse',lambda:self.show('Mouse controls')),('Keyboard',lambda:self.show('Keyboard controls'))]);self.after(150,self.foundation_tick)
    def input_label(self,key,value):
        if key=='accel':return 'On' if (value[2] if isinstance(value,list) else value) else 'Off'
        if key=='primary':return 'Right' if value else 'Left'
        if key=='scroll' and value==0xffffffff:return 'Page'
        return str(value)
    def build_input(self,page,fields):
        p=self.pages[page];self.section(p,'Change one setting at a time','Read current Windows settings, select a new value and apply. The first original value is saved locally for Undo. Nothing is changed on opening this page.');self.btn(p,'Read current settings',lambda:self.read_inputs(page),True).pack(anchor='w',pady=8)
        for key,title,detail,values in fields:
            b=self.panel(p,16);self.label(b,title,15,TEXT,CARD).pack(anchor='w');self.label(b,detail,11,MUTED,CARD,wraplength=700,justify='left').pack(anchor='w',pady=(4,8));r=tk.Frame(b,bg=CARD);r.pack(fill='x');choices={self.input_label(key,v):v for v in values};combo=FluidCombo(r,state='readonly');combo.config(values=list(choices));combo.pack(side='left',fill='x',expand=True);apply=self.btn(r,'Apply',lambda k=key:self.apply_input(k),True);apply.pack(side='left',padx=8);apply.config(state='disabled');undo=self.btn(r,'Undo',lambda k=key:self.undo_input(k));undo.pack(side='left');undo.config(state='disabled');note=self.label(b,'Not read yet.',10,MUTED,CARD,wraplength=700,justify='left');note.pack(anchor='w',pady=(8,0));self.native_rows[key]=(page,combo,choices,apply,undo,note)
        self.tool_row(p,'Test your input','Try mouse and reaction tests without changing hardware firmware.',[('Input tests',lambda:self.show('Latency lab'))]) if page=='Mouse controls' else self.keyboard_test(p)
    def keyboard_test(self,p):
        b=self.panel(p);self.label(b,'Key test',16,TEXT,CARD).pack(anchor='w');self.label(b,'Click the field and press any key. No keys are saved.',11,MUTED,CARD).pack(anchor='w');entry=tk.Entry(b,bg=CARD,fg=TEXT,insertbackground=TEXT,relief='flat');entry.pack(fill='x',ipady=8,pady=8);note=self.label(b,'Waiting for a key',12,CYAN,CARD);note.pack(anchor='w');entry.bind('<KeyPress>',lambda e:(note.config(text='Last key: '+e.keysym),'break')[1])
    def read_inputs(self,page):
        for key,(group,combo,choices,apply,undo,note) in self.native_rows.items():
            if page!=group:continue
            try:
                v=fn.read_input(key);label=self.input_label(key,v);combo.set(label);note.config(text='Current: '+label);apply.config(state='normal');undo.config(state='normal' if key in self.native_journal.entries() else 'disabled')
            except Exception as e:note.config(text=str(e));apply.config(state='disabled');undo.config(state='disabled')
    def apply_input(self,key):
        page,combo,choices,_,_,note=self.native_rows[key]
        if combo.get() not in choices:return
        try:
            value=choices[combo.get()];old=fn.read_input(key)
            if key=='accel':value=([old[0],old[1],0] if not value else old if old[2] else [6,10,1])
            if not messagebox.askyesno('Apply Windows setting','Change this Windows setting? Its original value will be saved.'):return
            self.native_journal.apply(key,value);self.read_inputs(page)
        except Exception as e:note.config(text='Change not confirmed: '+str(e))
    def undo_input(self,key):
        page,_,_,_,_,note=self.native_rows[key]
        try:
            if messagebox.askyesno('Undo','Restore the saved original Windows setting?'):self.native_journal.undo(key);self.read_inputs(page)
        except Exception as e:note.config(text='Restore failed: '+str(e))
    def read_display(self):
        if self.native_pending:return
        try:
            current,found=fn.modes();self.display_modes={f'{w} × {h}  /  {hz} Hz':d for (w,h,hz,bits),d in sorted(found.items())};w,h,hz,_=fn.mode_key(current);label=f'{w} × {h}  /  {hz} Hz';self.display_choice.config(values=list(self.display_modes));self.display_choice.set(label);self.display_status.config(text='Current: '+label);self.display_apply.config(state='normal')
        except Exception as e:self.display_status.config(text=str(e));self.display_apply.config(state='disabled')
    def test_display(self):
        if self.native_pending or self.display_choice.get() not in self.display_modes:return
        try:
            old=fn.display_mode();new=self.display_modes[self.display_choice.get()]
            if old is None:raise RuntimeError('Current mode unavailable')
            if fn.mode_key(old)==fn.mode_key(new):return
            if not messagebox.askyesno('Test display','Test this mode for 15 seconds? It will revert unless you keep it.'):return
            fn.set_display(new,2);self.native_pending=(old,new);fn.set_display(new,0)
            popup=tk.Toplevel(self);popup.title('Keep display settings?');popup.configure(bg=CARD);popup.transient(self);self.display_popup=popup;popup.geometry('420x180');note=self.label(popup,'Reverting in 15 seconds',15,TEXT,CARD);note.pack(pady=20);r=tk.Frame(popup,bg=CARD);r.pack();self.btn(r,'Keep changes',lambda:self.finish_display(True),True).pack(side='left',padx=8);self.btn(r,'Revert',lambda:self.finish_display(False)).pack(side='left');popup.protocol('WM_DELETE_WINDOW',lambda:self.finish_display(False));popup.grab_set();deadline=time.monotonic()+15
            def tick():
                if not self.native_pending or not popup.winfo_exists():return
                left=max(0,math.ceil(deadline-time.monotonic()));note.config(text=f'Reverting in {left} seconds')
                if left:self.after(200,tick)
                else:self.finish_display(False)
            tick()
        except Exception as e:
            if self.native_pending:self.finish_display(False)
            self.display_status.config(text='Test failed: '+str(e))
    def finish_display(self,keep):
        if not self.native_pending:return
        old,new=self.native_pending;self.native_pending=None;error=None
        try:fn.set_display(new if keep else old,1 if keep else 0)
        except Exception as e:
            error=str(e)
            try:fn.set_display(old,0)
            except Exception as e2:error+='; rollback failed: '+str(e2)
        if hasattr(self,'display_popup') and self.display_popup.winfo_exists():self.display_popup.destroy()
        self.read_display()
        if error:self.display_status.config(text=error)
    def read_audio(self):
        try:
            d,v=fn.audio_endpoint();self.audio_id=d.id;self.audio_level.set(round(v.GetMasterVolumeLevelScalar()*100));self.audio_mute.set(bool(v.GetMute()));self.audio_status.config(text='Current playback: '+str(d.FriendlyName));self.audio_apply.config(state='normal')
        except Exception as e:self.audio_status.config(text=str(e));self.audio_apply.config(state='disabled')
    def apply_audio(self):
        try:
            d,v=fn.audio_endpoint()
            if d.id!=self.audio_id:raise RuntimeError('Playback device changed. Read audio again.')
            if not messagebox.askyesno('Apply audio','Change volume and mute for the current playback device?'):return
            old=(d.id,v.GetMasterVolumeLevelScalar(),v.GetMute())
            if self.audio_original is None or self.audio_original[0]!=d.id:self.audio_original=old
            try:v.SetMasterVolumeLevelScalar(self.audio_level.get()/100,None);v.SetMute(int(self.audio_mute.get()),None)
            except Exception:
                v.SetMasterVolumeLevelScalar(old[1],None);v.SetMute(old[2],None);raise
            self.read_audio()
        except Exception as e:self.audio_status.config(text='Audio change failed: '+str(e))
    def undo_audio(self):
        try:
            if not self.audio_original:raise RuntimeError('No volume change saved in this session.')
            d,v=fn.audio_endpoint();ident,level,mute=self.audio_original
            if d.id!=ident:raise RuntimeError('Switch back to the original playback device first.')
            if messagebox.askyesno('Undo audio','Restore original volume and mute?'):v.SetMasterVolumeLevelScalar(level,None);v.SetMute(mute,None);self.audio_original=None;self.read_audio()
        except Exception as e:self.audio_status.config(text=str(e))
    def startup_inventory(self):
        if not WIN:raise RuntimeError('Windows startup inventory only.')
        data=json.loads(ps('ConvertTo-Json -InputObject @(Get-CimInstance Win32_StartupCommand | Select-Object Name,Location) -Compress'))
        return '\n'.join(f"{x.get('Name','Unknown')}  —  {x.get('Location','Unknown')}" for x in data) or 'No entries reported.'
    def foundation_job(self,key,job):
        if self.foundation_busy:return
        if key in ('dns','idle','loaded') and not messagebox.askyesno('Run network test','Send small diagnostic requests to public internet services?'):return
        self.foundation_busy.add(key);note=self.dns_note if key=='dns' else self.startup_note if key=='startup' else self.load_note;note.config(text='Running…')
        def worker():
            try:self.foundation_queue.put((key,job(),None))
            except Exception as e:self.foundation_queue.put((key,None,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def start_load(self,key):
        def job():
            vals=[]
            for _ in range(10):
                if self.stop.is_set():break
                vals.append(ping_once('1.1.1.1'));time.sleep(.2)
            return stats(vals)
        self.foundation_job(key,job)
    def foundation_tick(self):
        if self.stop.is_set():return
        while True:
            try:key,result,error=self.foundation_queue.get_nowait()
            except queue.Empty:break
            self.foundation_busy.discard(key)
            if key=='startup':self.startup_note.config(text=error or 'Latest reported entries');self.put_text(self.startup_text,result or error or 'No data')
            elif key=='dns':self.dns_note.config(text=error or '\n'.join(f'{n}: {fmt(v[0]," ms",1)}  •  {v[1]}/3 answers' for n,v in (result or {}).items()))
            elif error:self.load_note.config(text=error)
            else:
                self.load_samples[key]=result;lines=[f'{n.title()}: {fmt(v["avg"]," ms",1)} average • {fmt(v["loss"],"%",1)} missing replies' for n,v in self.load_samples.items()]
                if all(k in self.load_samples and self.load_samples[k]['avg'] is not None for k in ('idle','loaded')):lines.append(f'Loaded minus idle: {self.load_samples["loaded"]["avg"]-self.load_samples["idle"]["avg"]:+.1f} ms. Repeat under comparable conditions.')
                self.load_note.config(text='\n'.join(lines))
        self.after(150,self.foundation_tick)
    def open_settings(self,uri):
        self.show(SETTINGS_ROUTES.get(uri,'Gaming system'))
    def launch_native(self,name):
        self.show({'taskmgr.exe':'Performance','ncpa.cpl':'Adapter settings','devmgmt.msc':'Adapter settings'}.get(name,'Settings home'))
    def close(self):
        if getattr(self,'native_pending',None):self.finish_display(False)
        super().close()



class IntelligenceApp(AscensionApp):
    """M5 UI. All actions are explicit, allowlisted and never executed by model text."""
    def __init__(self):
        self.m5_store=ia.Chats(BASE/'ai_chats.json');self.m5_chat=self.m5_store.rows[0] if self.m5_store.rows else self.m5_store.new();self.m5_events=queue.Queue();self.m5_request=None;self.m5_diagnostics={};self.m5_diag_busy=False;self.m5_connected=False;self.m5_last='';self.m5_scroll_job=None;self.m5_scroll_target=None
        super().__init__();self.title('Command Center | ASCENSION 4.0 · M5 Intelligence');self.ai_detect.config(text='Connect local AI');self.library_btn.config(text='Model library');self.m5_history_refresh();self.m5_render();self.after(60,self.m5_tick)
    def assistant_page(self):
        p=self.pages['Assistant'];top=self.panel(p,14);r=tk.Frame(top,bg=CARD);r.pack(fill='x');self.label(r,'✦  Command AI',19,TEXT,CARD).pack(side='left');self.btn(r,'New chat',self.new_chat).pack(side='right');self.btn(r,'History',self.m5_history).pack(side='right',padx=8)
        self.ai_status=self.label(top,'Connect your own local Ollama, or use a quick PC check without AI.',10,MUTED,CARD,wraplength=760,justify='left');self.ai_status.pack(anchor='w',pady=(4,10))
        r=tk.Frame(top,bg=CARD);r.pack(fill='x');self.ai_model_map={};self.ai_model=FluidCombo(r,values=('Automatic selection',),width=23);self.ai_model.set('Automatic selection');self.ai_model.pack(side='left',fill='x',expand=True);self.ai_model.bind('<<ComboboxSelected>>',lambda e:self.select_ai());self.ai_detect=self.btn(r,'Connect local AI',self.detect_models);self.ai_detect.pack(side='left',padx=8);self.library_btn=self.btn(r,'Model library',self.open_models);self.library_btn.pack(side='right')
        r=tk.Frame(top,bg=CARD);r.pack(fill='x',pady=(10,0));self.label(r,'Answer style',10,MUTED,CARD).pack(side='left',padx=(0,8));self.ai_mode=FluidCombo(r,values=tuple(ia.MODES),width=16);self.ai_mode.set(self.saved_ai_mode if self.saved_ai_mode in ia.MODES else 'Auto');self.ai_mode.pack(side='left');self.ai_mode.bind('<<ComboboxSelected>>',lambda e:(self.m5_model_hint(),self.save_fluidity()));self.btn(r,'Warm up',self.m5_warm).pack(side='right');self.btn(r,'Quick PC check',self.explain_readings,True).pack(side='right',padx=8);self.ai_speed=self.label(top,'Speed measured after a response',10,MUTED,CARD,wraplength=760,justify='left');self.ai_speed.pack(anchor='w',pady=(8,0))
        self.m5_hint=self.label(top,'Auto estimates a suitable model from available RAM / VRAM.',10,MUTED,CARD,wraplength=760,justify='left');self.m5_hint.pack(anchor='w',pady=(4,0))
        b=self.panel(p,10);self.ai_text=tk.Text(b,bg=CARD,fg=TEXT,wrap='word',relief='flat',bd=0,highlightthickness=0,padx=14,pady=10,font=('Segoe UI',12),height=6,state='disabled',spacing1=3,spacing3=6);self.ai_text.pack(side='left',fill='both',expand=True);sb=RoundedScrollbar(b,command=self.m5_scroll_direct);sb.config(height=1);sb.pack(side='right',fill='y');self.ai_text.config(yscrollcommand=sb.set)
        for event in ('<MouseWheel>','<Button-4>','<Button-5>'):self.ai_text.bind(event,self.m5_scroll)
        self.ai_text.tag_configure('user',foreground=TEXT,background='#283038',lmargin1=16,lmargin2=16,rmargin=14,spacing1=10,spacing3=8);self.ai_text.tag_configure('assistant',foreground=TEXT,lmargin1=10,lmargin2=10,rmargin=14);self.ai_text.tag_configure('heading',foreground=CYAN,font=('Segoe UI',13,'bold'));self.ai_text.tag_configure('bold',font=('Segoe UI',12,'bold'));self.ai_text.tag_configure('code',font=('Consolas',11),background='#242424');self.ai_text.tag_configure('muted',foreground=MUTED)
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=(0,8));shortcuts=r
        for q,label in [('Why is my FPS low?','Improve FPS'),('Why does my ping spike?','Fix lag'),('Check my PC for problems.','Check my PC'),('What should I upgrade?','PC upgrades')]:self.btn(r,label,lambda q=q:self.set_ai_question(q)).pack(side='left',padx=(0,6))
        b=self.panel(p,12);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.ai_question=tk.Entry(r,bg='#1b1b1b',fg=TEXT,insertbackground=TEXT,relief='flat',font=('Segoe UI',13));self.ai_question.pack(side='left',fill='x',expand=True,ipady=10,padx=(0,8));self.ai_question.bind('<Return>',lambda e:self.ask_ai());self.ai_btn=self.btn(r,'Send',self.ask_ai,True);self.ai_btn.pack(side='left');self.ai_stop=self.btn(r,'Stop',self.stop_ai);self.ai_stop.pack(side='left',padx=(8,0));self.ai_btn.config(state='disabled');self.ai_stop.config(state='disabled')
        r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=(6,0));self.m5_share=tk.BooleanVar(value=True);tk.Checkbutton(r,text='Include PC readings in local requests',variable=self.m5_share,bg=CARD,fg=TEXT,selectcolor='#282828',activebackground=CARD,activeforeground=TEXT).pack(side='left');self.btn(r,'Copy reply',self.m5_copy).pack(side='right');self.btn(r,'Regenerate',self.m5_regenerate).pack(side='right',padx=8);shortcuts.pack_configure(after=b.master)
        b=self.panel(p,12);self.label(b,'PC diagnostics',15,TEXT,CARD).pack(anchor='w');self.label(b,'Run a real check, then ask AI to explain it. No system changes are made by AI.',10,MUTED,CARD,wraplength=760,justify='left').pack(anchor='w',pady=(4,8));r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.btn(r,'Quick PC check',self.explain_readings,True).pack(side='left');self.btn(r,'Check running apps',lambda:self.m5_diagnostic('processes')).pack(side='left',padx=7);self.btn(r,'Test connection',lambda:self.m5_diagnostic('network')).pack(side='left');self.m5_diag_note=self.label(b,'No manual tests yet.',10,MUTED,CARD,wraplength=760,justify='left');self.m5_diag_note.pack(anchor='w',pady=8)
        r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.btn(r,'Measure FPS',lambda:self.show('Frame lab')).pack(side='left');self.btn(r,'Mouse settings',lambda:self.show('Mouse controls')).pack(side='left',padx=7);self.btn(r,'Power settings',lambda:self.show('Optimize')).pack(side='left')
        b=self.disclosure(p,'Local AI setup and privacy');self.label(b,'Chats are saved on this Windows account in plain text. Use History to delete them. Unchecking PC readings omits new telemetry, but earlier chat text may still contain readings. System readings and chat are sent only to your approved local Ollama service; do not use a remote or COREX-dedicated service. No API keys or files are read. Inference can compete with games.',11,MUTED,wraplength=760,justify='left').pack(anchor='w');self.btn(b,'Ollama setup guide',self.ai_guide).pack(anchor='w',pady=6)
    def m5_scroll_direct(self,*args):
        if self.m5_scroll_job:self.after_cancel(self.m5_scroll_job);self.m5_scroll_job=None
        self.m5_scroll_target=None;self.ai_text.yview(*args)
    def m5_scroll(self,e):
        w=self.ai_text;first,last=w.yview();span=last-first;goal=max(0,min(1-span,(self.m5_scroll_target if self.m5_scroll_target is not None else first)+wheel_steps(e)*span*.30));self.m5_scroll_direct('moveto',first);self.m5_scroll_target=goal;start=time.monotonic()
        def tick():
            t=min(1,(time.monotonic()-start)/.20) if motion_allowed(w) else 1;w.yview_moveto(first+(goal-first)*(1-(1-t)**3));self.m5_scroll_job=self.after(16,tick) if t<1 else None
            if t==1:self.m5_scroll_target=None
        tick();return 'break'
    def m5_save(self):
        try:self.m5_store.save()
        except OSError as e:self.ai_status.config(text='Chat save failed: '+str(e)[:180])
    def m5_history_refresh(self):
        self.chat=self.m5_chat['messages']
    def m5_history(self):
        if self.ai_running or self.m5_diag_busy:return
        w=tk.Toplevel(self);w.title('Chat history');w.configure(bg=BG);w.geometry('600x520');w.transient(self);self.label(w,'Saved conversations',20,TEXT).pack(anchor='w',padx=20,pady=12);self.label(w,'Stored locally, not encrypted. Select a chat or delete it.',10,MUTED).pack(anchor='w',padx=20)
        b=self.panel(w,12);b.pack_configure(padx=20,pady=12);choices={f'{i+1}. {r["title"]}':r for i,r in enumerate(self.m5_store.rows)};c=FluidCombo(b,values=list(choices));c.set(next(iter(choices),''));c.pack(fill='x')
        def load():
            if c.get() in choices and not self.ai_running and not self.m5_diag_busy:self.m5_chat=choices[c.get()];self.m5_history_refresh();self.m5_render();w.destroy()
        def delete():
            if c.get() in choices and not self.ai_running and not self.m5_diag_busy and messagebox.askyesno('Delete chat','Delete this saved conversation?',parent=w):
                r=choices[c.get()];self.m5_store.rows.remove(r)
                if r is self.m5_chat:self.m5_chat=self.m5_store.rows[0] if self.m5_store.rows else self.m5_store.new()
                self.m5_history_refresh();self.m5_save();self.m5_render();w.destroy()
        def clear():
            if not self.ai_running and not self.m5_diag_busy and messagebox.askyesno('Delete all chats','Remove all locally saved conversations?',parent=w):
                try:self.m5_store.clear();self.m5_chat=self.m5_store.new();self.m5_history_refresh();self.m5_render();w.destroy()
                except OSError as e:messagebox.showerror('History',str(e),parent=w)
        r=tk.Frame(b,bg=CARD);r.pack(fill='x',pady=8);self.btn(r,'Open',load,True).pack(side='left');self.btn(r,'Delete selected',delete).pack(side='left',padx=6);self.btn(b,'Delete all history',clear).pack(anchor='w')
    def new_chat(self):
        if self.ai_running or self.m5_diag_busy:return
        if self.m5_chat['messages']:self.m5_chat=self.m5_store.new()
        self.m5_history_refresh();self.m5_render();self.ai_question.delete(0,'end');self.ai_status.config(text='New conversation')
    def m5_insert(self,text,role):
        w=self.ai_text;w.insert('end',('YOU' if role=='user' else 'COMMAND AI')+'\n','heading');
        for line in text.splitlines() or ['']:
            if role=='assistant' and line.startswith('#'):w.insert('end',line.lstrip('# ').strip()+'\n','heading');continue
            if role=='assistant':
                for chunk in re.split(r'(\*\*[^*\n]+\*\*|`[^`\n]+`)',line):
                    if chunk.startswith('**') and chunk.endswith('**'):w.insert('end',chunk[2:-2],('assistant','bold'))
                    elif chunk.startswith('`') and chunk.endswith('`'):w.insert('end',chunk[1:-1],('assistant','code'))
                    else:w.insert('end',chunk,'assistant')
                w.insert('end','\n','assistant')
            else:w.insert('end',line+'\n','user')
        w.insert('end','\n')
    def m5_render(self):
        w=self.ai_text;w.config(state='normal');w.delete('1.0','end')
        if not self.chat:w.insert('end','✦  Let’s improve your PC.\n','heading');w.insert('end','\nAsk about FPS, lag, hardware or settings.\n\nConnect local AI to chat, or use Quick PC check without a model.\n','muted')
        for m in self.chat:self.m5_insert(m['content'],m['role'])
        w.config(state='disabled');w.see('end');self.m5_last=next((m['content'] for m in reversed(self.chat) if m['role']=='assistant'),'')
    def m5_copy(self):
        if self.m5_last:self.clipboard_clear();self.clipboard_append(self.m5_last);self.ai_status.config(text='Reply copied')
    def m5_regenerate(self):
        if self.ai_running or not self.chat:return
        last=next((i for i in range(len(self.chat)-1,-1,-1) if self.chat[i]['role']=='user'),None)
        if last is None:return
        q=self.chat[last]['content'];self.m5_send(q,replace_index=last)
    def detect_models(self):
        if self.ai_running or self.pulling or 'ai_models' in self.busy:return
        if not self.m5_connected and not messagebox.askyesno('Connect local AI','Connect to your own local Ollama at 127.0.0.1:11434? Do not connect if this is COREX’s dedicated service. No model is changed by discovery.'):return
        self.m5_connected=True;self.ai_detect.config(state='disabled');self.ai_status.config(text='Finding installed models…');self.task('ai_models',discover_models)
    def poll(self):
        pending='ai_models' in self.busy
        super().poll()
        if pending and 'ai_models' not in self.busy and hasattr(self,'m5_hint'):
            self.ai_model.config(values=['Automatic selection']+list(self.ai_model_map));self.ai_model.set('Automatic selection');self.select_ai();self.ai_status.config(text=f'{len(self.ai_models)} local model(s) found. Choose Auto or select a model.' if self.ai_models else 'No local models found. Start your own Ollama or use Quick PC check.');self.ai_detect.config(text='Refresh models')
    def m5_model(self):
        if self.ai_model.get()!='Automatic selection':return self.ai_model_map.get(self.ai_model.get())
        g=self.last_snapshot.get('gpu') or {};free=None
        if isinstance(g.get('total'),(int,float)) and isinstance(g.get('used'),(int,float)):free=max(0,g['total']-g['used'])*1024**2
        return ia.choose_model(self.ai_models,self.ai_mode.get(),psutil.virtual_memory().available,free)
    def select_ai(self):
        self.ai_selected=self.ai_model_map.get(self.ai_model.get(),'');self.m5_model_hint()
    def m5_model_hint(self):
        model=self.m5_model();self.ai_btn.config(state='normal' if model and not self.ai_running and not self.pulling else 'disabled');self.m5_hint.config(text=('Recommended: '+model+' • memory estimate, not a speed guarantee') if model and self.ai_model.get()=='Automatic selection' else ('Selected: '+model if model else 'No suitable automatic match. Install a small model or choose one manually.'))
    def m5_context(self):
        s=self.last_snapshot;g=s.get('gpu') or {};id=getattr(self,'device_identity',{}) or {};sample={'timestamp':s.get('collected_at'),'cpu_name':id.get('cpu') or platform.processor() or None,'threads':psutil.cpu_count(),'cpu_percent':s.get('cpu_percent'),'max_logical_cpu_percent':max(s.get('logical_cpu_percent') or [0]) if s.get('logical_cpu_percent') else None,'memory_percent':s.get('memory_percent'),'ram_gib':s.get('memory_total_gib'),'gpu':{k:g.get(k) for k in ('name','load','temp','used','total')},'system_free_gib':(s.get('system_drive') or {}).get('free_gib'),'findings':[{'level':a,'check':b,'detail':c[:160]} for a,b,c in self.findings()[:5]]}
        if self.watch_public:sample['recent_public_icmp']=stats(list(self.watch_public)[-20:])
        vals=self.frame_groups.get(self.frame_selector.get(),[])
        if vals:sample['selected_frame_capture_not_live']=frame_summary(vals)
        if self.m5_diagnostics:sample['manual_tests']=self.m5_diagnostics
        return sample
    def explain_readings(self):
        if self.ai_running or self.m5_diag_busy:return
        text='Quick PC check (rule-based, no model)\n\n'+'\n\n'.join(f'**{b}** — {c}' for a,b,c in self.findings())+'\n\nUse Measure FPS or Test connection to gather more evidence.'
        self.m5_add_diagnostic('Quick PC check',text)
    def m5_add_diagnostic(self,q,text):
        self.chat.extend([{'role':'user','content':q},{'role':'assistant','content':text}]);self.m5_finish_history();self.m5_render()
    def m5_finish_history(self):
        if self.chat and self.m5_chat['title']=='New conversation':self.m5_chat['title']=self.chat[0]['content'][:65]
        self.chat[:]=self.chat[-40:];self.m5_save()
    def m5_diagnostic(self,kind):
        if self.ai_running or self.m5_diag_busy:return
        if kind=='network' and not messagebox.askyesno('Connection test','Send five small ICMP probes to 1.1.1.1? This does not measure your game server.'):return
        self.m5_diag_busy=True;self.m5_diag_note.config(text='Running '+kind+' check…')
        def run():
            try:
                if kind=='processes':result=[{'name':n[:90],'cpu_pct':round(c,1),'ram_mib':round(r,1)} for _,n,c,r in cpu_consumers()[:6]]
                else:result=stats([ping_once('1.1.1.1') for _ in range(5)])
                self.m5_events.put(('diagnostic',(kind,result),None))
            except Exception as e:self.m5_events.put(('diagnostic',(kind,None),str(e)[:160]))
        threading.Thread(target=run,daemon=True).start()
    def ask_ai(self):self.m5_send(self.ai_question.get().strip()[:2000])
    def m5_warm(self):self.m5_send('',warm=True)
    def m5_send(self,q,warm=False,replace_index=None):
        if self.ai_running or self.pulling or self.m5_diag_busy or 'ai_models' in self.busy:return
        model=self.m5_model();mode=self.ai_mode.get()
        if not model or (not q and not warm):self.ai_status.config(text='Connect local AI and choose a model first.');return
        if not self.ai_consent:
            if not messagebox.askyesno('Local AI consent','Use your own local Ollama service for this session? Chat and, if enabled, selected PC readings will be sent to it. Do not use a COREX-dedicated or remote model. Inference can affect games.'):return
            self.ai_consent=True
        if self.game_mode_saved and not messagebox.askyesno('Gaming mode active','Local inference may compete with your game. Continue?'):return
        context=self.m5_context() if self.m5_share.get() and not warm else None
        history=self.chat if replace_index is None else self.chat[:replace_index]
        messages=ia.messages_for(q,history,mode,context) if not warm else []
        if not warm:
            if replace_index is not None:del self.chat[replace_index:]
            self.chat.append({'role':'user','content':q});self.m5_finish_history();self.m5_render();self.ai_question.delete(0,'end');self.ai_text.config(state='normal');self.ai_text.insert('end','COMMAND AI\n','heading');self.ai_text.config(state='disabled')
        self.ai_running=True;req=ia.LocalRequest();self.m5_request=req;self.ai_cancel=req.cancel;self.m5_streamed='';self.m5_is_warm=warm
        for b in (self.ai_btn,self.ai_detect,self.library_btn):b.config(state='disabled')
        self.ai_mode.config(state='disabled');self.ai_model.config(state='disabled');self.ai_stop.config(state='normal');self.ai_status.config(text=('Warming ' if warm else 'Generating with ')+model+'…')
        def work():
            try:
                text,metrics=req.chat(model,messages,mode,lambda s:self.m5_events.put(('chunk',s,None)),warm=warm)
                if not req.cancel.is_set():metrics['vram_pct']=ia.residency(model)
                self.m5_events.put(('done',(text,metrics),None))
            except Exception as e:self.m5_events.put(('done',('',{}),str(e)[:220]))
        threading.Thread(target=work,daemon=True).start()
    def stop_ai(self):
        if self.m5_request:self.m5_request.stop();self.ai_stop.config(state='disabled');self.ai_status.config(text='Stopping local request…')
    def m5_tick(self):
        if self.stop.is_set():return
        chunks=[]
        while True:
            try:k,v,e=self.m5_events.get_nowait()
            except queue.Empty:break
            if k=='chunk':
                if self.m5_request and not self.m5_request.cancel.is_set():chunks.append(v);self.m5_streamed+=v
            elif k=='diagnostic':
                self.m5_diag_busy=False;kind,result=v
                if e:self.m5_diag_note.config(text='Test failed: '+e);continue
                self.m5_diagnostics[kind]={'at':time.strftime('%Y-%m-%d %H:%M:%S'),'result':result}
                if kind=='processes':text='One-second CPU sample (normalized across logical processors):\n'+'\n'.join(f"• {r['name']}: CPU {r['cpu_pct']}%, RAM {r['ram_mib']} MiB" for r in result)+'\nA single sample cannot establish a sustained bottleneck.'
                else:text='Five public ICMP probes to 1.1.1.1: average '+fmt(result['avg'],' ms',1)+', loss '+fmt(result['loss'],'%',0)+', variation '+fmt(result['jitter'],' ms',1)+'. Not game-server ping.'
                self.m5_diag_note.config(text='Test complete. Results are in chat.');self.m5_add_diagnostic('Check '+kind,text)
            elif k=='done':
                chunks=[];text,metrics=v;stopped=self.m5_request.cancel.is_set();self.ai_running=False;self.m5_request=None
                for b in (self.ai_detect,self.library_btn):b.config(state='normal')
                self.ai_mode.config(state='readonly');self.ai_model.config(state='readonly');self.ai_stop.config(state='disabled');self.m5_model_hint()
                if not self.m5_is_warm:
                    if stopped:text=self.m5_streamed+'\n[Stopped]' if self.m5_streamed else '[Stopped before a reply]'
                    elif e:text=(self.m5_streamed+'\n' if self.m5_streamed else '')+'[Request failed: '+e+']'
                    elif metrics.get('reason')=='length':text+='\n[Response limit reached]'
                    self.chat.append({'role':'assistant','content':text});self.m5_finish_history();self.m5_render()
                self.ai_status.config(text='Stopped' if stopped else 'Request failed: '+e if e else 'Model warmed up' if self.m5_is_warm else 'Response complete • verify recommendations')
                if metrics:
                    self.ai_speed.config(text='Generation: '+fmt(metrics.get('tps'),' tok/s',1)+'  •  First text: '+fmt(metrics.get('first'),' s',2)+'  •  Load: '+fmt(metrics.get('load'),' s',2)+'  •  Model VRAM share: '+fmt(metrics.get('vram_pct'),'%',0))
        if chunks and self.ai_running:
            w=self.ai_text;follow=w.yview()[1]>.97;w.config(state='normal');w.insert('end',''.join(chunks),'assistant');w.config(state='disabled')
            if follow:w.see('end')
        self.after(60,self.m5_tick)
    def close(self):
        if self.m5_request:self.m5_request.stop()
        super().close()

class LiveTile(tk.Canvas):
    """A compact telemetry card. Missing samples are gaps, never fabricated zeros."""
    def __init__(self,parent,title,color,series):
        super().__init__(parent,bg=BG,highlightthickness=0,bd=0,height=160,width=1)
        self.title=title;self.color=color;self.series=series;self.value='—';self.note='Waiting for readings';self.bind('<Configure>',lambda e:self.paint())
    def paint(self):
        self.delete('all');w=max(2,self.winfo_width());h=max(2,self.winfo_height());c=self.color
        self.create_polygon(rounded_points(1,1,w-2,h-2,20),smooth=True,fill=CARD,outline=LINE)
        self.create_text(14,13,text=self.title,anchor='nw',fill=MUTED,font=('Segoe UI',10,'bold'))
        self.create_text(14,32,text=self.value,anchor='nw',fill=c,font=('Segoe UI',21,'bold'))
        self.create_text(14,68,text=self.note,anchor='nw',fill=MUTED,font=('Segoe UI',9),width=max(30,w-28))
        if w<40:return
        x0=14;x1=w-14;y0=93;y1=h-13
        for y in (y0,(y0+y1)/2,y1):self.create_line(x0,y,x1,y,fill=LINE,dash=(2,4))
        pts=[];values=list(self.series)[-30:]
        def flush():
            if len(pts)>=4:self.create_line(*pts,fill=c,width=2,joinstyle='round')
            elif len(pts)==2:self.create_oval(pts[0]-1.5,pts[1]-1.5,pts[0]+1.5,pts[1]+1.5,fill=c,outline='')
            pts.clear()
        for i,v in enumerate(values):
            if v is None:flush();continue
            pts.extend((x1-(len(values)-1-i)*(x1-x0)/29,y1-(y1-y0)*max(0,min(100,v))/100))
        flush()


class ReimaginedApp(IntelligenceApp):
    """M5.5 shell: familiar navigation, live home, progressive disclosure."""
    def __init__(self):
        self.m55_ready=False;self.home_disk=deque(maxlen=30);self.home_last_sample=None;self.home_tiles={};self.home_columns=0
        super().__init__();self.title('Command Center | ASCENSION 4.0 · Release Candidate 1')
    def make_ui(self):
        super().make_ui()
        side=self.group_buttons['Home'].master
        side.configure(width=224)
        for w in side.winfo_children():
            if isinstance(w,tk.Label) and 'ASCENSION  /' in w.cget('text'):w.config(text='ASCENSION  /  RC1')
        for g,title in {'Home':'Home','Gaming':'Gaming','Connection':'Internet','Storage':'My PC','Assistant':'Ask AI','Preferences':'Settings','All tools':'Search tools'}.items():
            self.group_buttons[g].config(text=title,height=43)
        self.group_buttons['All tools'].configure(height=38)
        self.m55_ready=True;self.show('Start',remember=False)
    def build_start(self):
        p=self.pages['Start'];r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=(0,8))
        self.home_reading=self.label(r,'Live readings • waiting for samples',10,MUTED,anchor='w');self.home_reading.pack(side='left')
        self.btn(r,'Detailed readings',lambda:self.show('Overview')).pack(side='right')
        grid=tk.Frame(p,bg=BG);grid.pack(fill='x',pady=(0,12));self.home_tile_row=grid
        for key,title,color,series in [('CPU LOAD','CPU',ACCENTS[self.accent_name],self.history[0]),('GPU LOAD','GPU',VIOLET,self.history[1]),('MEMORY','RAM',GREEN,self.history[2]),('SYSTEM DRIVE','SYSTEM DRIVE',AMBER,self.home_disk)]:
            self.home_tiles[key]=LiveTile(grid,title,color,series)
        self.layout_home_tiles()
        grid.bind('<Configure>',lambda e:self.layout_home_tiles() if (2 if e.width<790 else 4)!=self.home_columns else None)
        b=self.panel(p,14);row=tk.Frame(b,bg=CARD);row.pack(fill='x');left=tk.Frame(row,bg=CARD);left.pack(side='left',fill='x',expand=True)
        self.label(left,'Gaming mode',15,TEXT,CARD).pack(anchor='w');self.home_boost_note=self.label(left,'Reduces this app’s background activity while you play.',10,MUTED,CARD,wraplength=390,justify='left');self.home_boost_note.pack(anchor='w',pady=(3,0))
        self.home_boost=self.btn(row,'Enable gaming mode',self.home_toggle,True);self.home_boost.pack(side='right',padx=(8,0))
        self.label(p,'Quick actions',16,TEXT).pack(anchor='w',pady=(2,3))
        tiles=self.grid_tiles(p,[('Frame lab','Measure FPS','Find frame drops and stuttering.'),('Network watch','Test internet lag','Measure ping and packet loss.'),('Settings home','PC settings','Mouse, monitor, keyboard and sound.'),('Assistant','Ask AI','Get help with your computer.')])
        for tile in tiles:tile.configure(height=86)
        self.label(p,'Tip: search for any tool with Ctrl + K.',10,MUTED).pack(anchor='w',pady=(0,4))
    def layout_home_tiles(self):
        if not self.home_tiles:return
        grid=self.home_tile_row;cols=2 if 1<grid.winfo_width()<790 else 4;self.home_columns=cols
        for i in range(4):grid.columnconfigure(i,weight=0,uniform='home')
        for t in self.home_tiles.values():t.grid_remove()
        order=[n for n in self.workspace_order if n in self.widget_names]
        for i,n in enumerate(order):
            grid.columnconfigure(i%cols,weight=1,uniform='home');self.home_tiles[n].grid(row=i//cols,column=i%cols,sticky='ew',padx=(0,8 if i%cols<cols-1 else 0),pady=(0,6))
    def update_widgets(self):
        super().update_widgets();self.layout_home_tiles()
    def home_toggle(self):
        self.boost_click();self.refresh_home()
    def refresh_home(self):
        if not self.home_tiles:return
        s=self.last_snapshot;g=s.get('gpu') or {};d=self.last_storage or {}
        stamp=s.get('collected_at')
        if stamp and stamp!=self.home_last_sample:self.home_disk.append(d.get('used_percent'));self.home_last_sample=stamp
        vals={'CPU LOAD':(s.get('cpu_percent'),str(psutil.cpu_count())+' logical threads'), 'GPU LOAD':(g.get('load'),fmt(g.get('temp'),' °C') if g.get('load') is not None else 'Sensor unavailable'), 'MEMORY':(s.get('memory_percent'),fmt(s.get('memory_total_gib'),' GiB total',1)), 'SYSTEM DRIVE':(d.get('free_gib'),fmt(d.get('used_percent'),'% used'))}
        for key,t in self.home_tiles.items():
            v,note=vals[key];t.value=fmt(v,' GiB free' if key=='SYSTEM DRIVE' else '%',1 if key=='SYSTEM DRIVE' else 0);t.note=note;t.paint()
        self.home_reading.config(text='Live readings • '+('updated '+stamp.split()[-1] if stamp else 'waiting for samples'))
        active=bool(self.game_mode_saved);label='Disable gaming mode' if active else 'Enable gaming mode'
        if self.home_boost._text!=label:self.home_boost.config(text=label)
        self.home_boost_note.config(text='Active • lower monitoring overhead.' if active else 'Reduces this app’s background activity while you play.')
    def home_tick(self):
        if self.stop.is_set():return
        if self.page=='Start':self.refresh_home()
        self.after(max(1000,self.interval),self.home_tick)
    def build_hub(self,g):
        p=self.pages[HUBS[g]];self.label(p,GROUP_DETAILS[g],11,MUTED,wraplength=740,justify='left').pack(anchor='w',pady=(0,12))
        rows=TOOL_GROUPS[g];limit=6 if g=='Preferences' else 4 if g in ('Gaming','Storage') else 3
        self.label(p,'Common tools',16,TEXT).pack(anchor='w',pady=(0,3));tiles=self.grid_tiles(p,[(n,t,d) for n,t,d,_ in rows[:limit]])
        for tile in tiles:tile.configure(height=92)
        if len(rows)>limit:
            more=self.disclosure(p,'Advanced tools  •  '+str(len(rows)-limit));self.grid_tiles(more,[(n,t,d) for n,t,d,_ in rows[limit:]])
    def show(self,n,remember=True):
        super().show(n,remember)
        if not self.m55_ready or n not in self.pages:return
        g=next(k for k,v in self.groups.items() if n in v);names={'Home':'Home','Gaming':'Gaming','Connection':'Internet','Storage':'My PC','Assistant':'Ask AI','Preferences':'Settings','All tools':'Search tools'}
        if n in HUBS.values():self.heading.config(text=names[g])
        # One breadcrumb, no repeated category names or unnecessary Back on the main sections.
        for w in self.subnav.winfo_children():w.destroy()
        if n not in HUBS.values() and n!='Assistant':
            self.btn(self.subnav,'‹ Back',self.go_back).pack(side='left',padx=(0,8));self.label(self.subnav,names[g]+'  /  '+TOOL_INFO[n][0],10,MUTED).pack(side='left')
        else:self.label(self.subnav,{'Home':'Your PC at a glance','Gaming':'Play, measure and compare','Connection':'Understand your connection','Storage':'Hardware, storage and health','Assistant':'Local PC assistance','Preferences':'Manage your PC and the app','All tools':'Find any feature'}[g],10,MUTED).pack(side='left')
        self.btn(self.subnav,'Search  Ctrl+K',self.open_search).pack(side='right')
        if n=='Start':self.refresh_home()
        if n=='Assistant':self.after_idle(self.resize_chat)
    def apply_accent(self,name,save=True):
        super().apply_accent(name,save)
        if self.home_tiles:self.home_tiles['CPU LOAD'].color=ACCENTS[self.accent_name];self.home_tiles['CPU LOAD'].paint()
    def assistant_page(self):
        p=self.pages['Assistant'];top=self.panel(p,12);r=tk.Frame(top,bg=CARD);r.pack(fill='x')
        self.label(r,'Local assistant',15,TEXT,CARD).pack(side='left');self.btn(r,'New chat',self.new_chat).pack(side='right');self.btn(r,'History',self.m5_history).pack(side='right',padx=6);self.btn(r,'Quick PC check',self.explain_readings).pack(side='right',padx=6)
        self.ai_status=self.label(top,'Connect local AI to chat, or run a PC check without a model.',10,MUTED,CARD,wraplength=720,justify='left');self.ai_status.pack(anchor='w',pady=(4,5))
        r=tk.Frame(top,bg=CARD);r.pack(fill='x');self.ai_model_map={};self.ai_model=FluidCombo(r,values=('Automatic selection',),width=20);self.ai_model.set('Automatic selection');self.ai_model.pack(side='left',fill='x',expand=True);self.ai_model.bind('<<ComboboxSelected>>',lambda e:self.select_ai());self.ai_detect=self.btn(r,'Connect local AI',self.detect_models);self.ai_detect.pack(side='left',padx=6);self.library_btn=self.btn(r,'Model library',self.open_models);self.library_btn.pack(side='right')
        self.m5_hint=self.label(top,'Auto chooses from installed models.',10,MUTED,CARD,wraplength=720,justify='left');self.m5_hint.pack(anchor='w',pady=(4,0))
        self.ai_speed=self.label(top,'Speed measured after a response',9,MUTED,CARD,wraplength=720,justify='left');self.ai_speed.pack(anchor='w',pady=(3,0))
        b=self.panel(p,10);self.ai_chat_panel=b.master;self.ai_text=tk.Text(b,bg=CARD,fg=TEXT,wrap='word',relief='flat',bd=0,highlightthickness=0,padx=14,pady=10,font=('Segoe UI',12),height=9,state='disabled',spacing1=3,spacing3=6);self.ai_text.pack(side='left',fill='both',expand=True);sb=RoundedScrollbar(b,command=self.m5_scroll_direct);sb.config(height=1);sb.pack(side='right',fill='y');self.ai_text.config(yscrollcommand=sb.set)
        for event in ('<MouseWheel>','<Button-4>','<Button-5>'):self.ai_text.bind(event,self.m5_scroll)
        self.ai_text.tag_configure('user',foreground=TEXT,background='#283038',lmargin1=16,lmargin2=16,rmargin=14,spacing1=10,spacing3=8);self.ai_text.tag_configure('assistant',foreground=TEXT,lmargin1=10,lmargin2=10,rmargin=14);self.ai_text.tag_configure('heading',foreground=CYAN,font=('Segoe UI',13,'bold'));self.ai_text.tag_configure('bold',font=('Segoe UI',12,'bold'));self.ai_text.tag_configure('code',font=('Consolas',11),background='#242424');self.ai_text.tag_configure('muted',foreground=MUTED)
        b=self.panel(p,10);r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.ai_question=tk.Entry(r,bg='#1b1b1b',fg=TEXT,insertbackground=TEXT,relief='flat',font=('Segoe UI',13));self.ai_question.pack(side='left',fill='x',expand=True,ipady=9,padx=(0,6));self.ai_question.bind('<Return>',lambda e:self.ask_ai());self.ai_btn=self.btn(r,'Send',self.ask_ai,True);self.ai_btn.pack(side='left');self.ai_stop=self.btn(r,'Stop',self.stop_ai);self.ai_stop.pack(side='left',padx=(6,0));self.ai_btn.config(state='disabled');self.ai_stop.config(state='disabled')
        self.label(b,'Ask about your PC • Enter to send',9,MUTED,CARD).pack(anchor='w',pady=(4,0))
        r=tk.Frame(p,bg=BG);r.pack(fill='x',pady=(0,7))
        for q,label in [('Why is my FPS low?','Improve FPS'),('Why does my ping spike?','Fix lag'),('What should I upgrade?','PC upgrades')]:self.btn(r,label,lambda q=q:self.set_ai_question(q)).pack(side='left',padx=(0,6))
        b=self.disclosure(p,'AI options and diagnostics');r=tk.Frame(b,bg=BG);r.pack(fill='x',pady=5);self.label(r,'Answer style',11,MUTED).pack(side='left',padx=(0,8));self.ai_mode=FluidCombo(r,values=tuple(ia.MODES),width=16);self.ai_mode.set(self.saved_ai_mode if self.saved_ai_mode in ia.MODES else 'Auto');self.ai_mode.pack(side='left');self.ai_mode.bind('<<ComboboxSelected>>',lambda e:(self.m5_model_hint(),self.save_fluidity()));self.btn(r,'Warm up',self.m5_warm).pack(side='right')
        r=tk.Frame(b,bg=BG);r.pack(fill='x',pady=5);self.m5_share=tk.BooleanVar(value=True);tk.Checkbutton(r,text='Include PC readings in local requests',variable=self.m5_share,bg=BG,fg=TEXT,selectcolor='#282828',activebackground=BG,activeforeground=TEXT).pack(side='left');self.btn(r,'Copy reply',self.m5_copy).pack(side='right');self.btn(r,'Regenerate',self.m5_regenerate).pack(side='right',padx=6)
        r=tk.Frame(b,bg=BG);r.pack(fill='x',pady=5);self.btn(r,'Check running apps',lambda:self.m5_diagnostic('processes')).pack(side='left');self.btn(r,'Test connection',lambda:self.m5_diagnostic('network')).pack(side='left',padx=6);self.btn(r,'Measure FPS',lambda:self.show('Frame lab')).pack(side='left');self.m5_diag_note=self.label(b,'No manual tests yet.',10,MUTED,wraplength=720,justify='left');self.m5_diag_note.pack(anchor='w',pady=6)
        r=tk.Frame(b,bg=BG);r.pack(fill='x');self.btn(r,'Mouse settings',lambda:self.show('Mouse controls')).pack(side='left');self.btn(r,'Power settings',lambda:self.show('Optimize')).pack(side='left',padx=6)
        b=self.disclosure(p,'Local AI setup and privacy');self.label(b,'Chats are stored locally in plain text; delete them in History. Unchecking PC readings omits new telemetry, but earlier chat may still contain it. Use only your own local Ollama, not a COREX-dedicated service. Inference can compete with games.',11,MUTED,wraplength=720,justify='left').pack(anchor='w');self.btn(b,'Ollama setup guide',self.ai_guide).pack(anchor='w',pady=6)
        self.viewport.bind('<Configure>',lambda e:self.resize_chat(),add='+')
    def resize_chat(self):
        if self.page!='Assistant' or not hasattr(self,'ai_text'):return
        # Keep the composer in reach on smaller monitors; options scroll below it.
        lines=max(3,min(15,int((self.viewport.winfo_height()-490)/26)))
        if int(self.ai_text.cget('height'))!=lines:self.ai_text.configure(height=lines);self.after_idle(self.fit_page)
    def m5_send(self,q,warm=False,replace_index=None):
        if not q and not warm:self.ai_question.focus_set();return
        super().m5_send(q,warm,replace_index)
        if self.ai_running and not warm:self.ai_text.see('end')

class ReleaseCandidateApp(ReimaginedApp):
    """Final milestone bundle: non-modal selectors, input tests, widgets, recovery, verified updates."""
    def __init__(self):
        self.rc_widgets={};self.rc_keys={};self.rc_updates=queue.Queue();self.rc_cancel=threading.Event();self.rc_busy=False;self.rc_asset=None;self.rc_last_progress=0;self.rc_widget_at=0
        super().__init__();self.after(250,self.rc_tick)
        if self.rc_auto.get():self.after(1500,self.rc_check)
    def make_ui(self):
        super().make_ui()
        self.rc_precision();self.rc_floating();self.rc_recovery();self.rc_update_page();self.apply_accent(self.accent_name,save=False)
    def rc_precision(self):
        p=self.pages['Latency lab'];b=self.panel(p,14);self.label(b,'Mouse button test',16,TEXT,CARD).pack(anchor='w');self.label(b,'Click or scroll inside the pad. Counts are delivered events, not hardware debounce or polling rate.',10,MUTED,CARD,wraplength=670,justify='left').pack(anchor='w',pady=5)
        self.rc_counts={};self.rc_button_note=self.label(b,'No events yet',12,TEXT,CARD);self.rc_button_note.pack(anchor='w',pady=5);pad=tk.Canvas(b,height=90,bg='#1b1b1b',highlightthickness=1,highlightbackground=LINE,takefocus=1);pad.pack(fill='x');pad.create_text(15,42,text='Click / scroll here',anchor='w',fill=TEXT,font=('Segoe UI',13))
        def hit(name):
            self.rc_counts[name]=self.rc_counts.get(name,0)+1;self.rc_button_note.config(text='  •  '.join(f'{k}: {v}' for k,v in self.rc_counts.items()));return 'break'
        for n,name in ((1,'Button 1'),(2,'Button 2'),(3,'Button 3'),(4,'Wheel up'),(5,'Wheel down')):pad.bind(f'<Button-{n}>',lambda e,name=name:hit(name))
        pad.bind('<MouseWheel>',lambda e:hit('Wheel up' if e.delta>0 else 'Wheel down'))
        def clear():self.rc_counts.clear();self.rc_button_note.config(text='No events yet')
        self.btn(b,'Reset counts',clear).pack(anchor='w',pady=6)
        b=self.panel(p,14);self.label(b,'Mouse event intervals',15,TEXT,CARD).pack(anchor='w');self.rc_interval_note=self.label(b,'Run the existing 5-second mouse movement test above.',11,MUTED,CARD,wraplength=670,justify='left');self.rc_interval_note.pack(anchor='w',pady=5)
        self.tool_row(p,'Game performance','Measure FPS and 1% lows, then compare frame pacing before and after a change.',[('Measure FPS',lambda:self.show('Frame lab')),('Compare captures',lambda:self.show('Performance lab'))])
    def finish_motion(self):
        super().finish_motion();ts=self.motion_times;d=sorted((b-a)*1000 for a,b in zip(ts,ts[1:]) if b>a)
        if hasattr(self,'rc_interval_note'):self.rc_interval_note.config(text=(f'Median delivered interval: {d[len(d)//2]:.2f} ms • P95: {d[min(len(d)-1,math.ceil(len(d)*.95)-1)]:.2f} ms • {len(d)} intervals. Not hardware polling or input latency.' if d else 'Not enough mouse events to calculate intervals.'))
    def rc_floating(self):
        p=self.pages['Overlay'];b=self.panel(p,14);self.label(b,'Floating desktop widgets',17,TEXT,CARD).pack(anchor='w');self.label(b,'Small independent windows with live readings. No game injection. Normal desktop windows may not appear above exclusive fullscreen.',11,MUTED,CARD,wraplength=680,justify='left').pack(anchor='w',pady=6)
        r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.btn(r,'CPU / RAM',lambda:self.rc_open_widget('System'),True).pack(side='left');self.btn(r,'GPU / FPS',lambda:self.rc_open_widget('Gaming')).pack(side='left',padx=6);self.btn(r,'Ping',lambda:self.rc_open_widget('Connection')).pack(side='left',padx=6);self.btn(b,'Close all widgets',self.rc_close_widgets).pack(anchor='w',pady=8)
    def rc_open_widget(self,kind):
        if kind in self.rc_widgets:self.rc_widgets[kind][0].lift();return
        w=tk.Toplevel(self);w.title('Command Center • '+kind);w.configure(bg=CARD);w.geometry('290x175');w.minsize(250,155);w.attributes('-topmost',True)
        note=self.label(w,'Waiting for readings…',15,TEXT,CARD,justify='left');note.pack(fill='both',expand=True,padx=12,pady=6)
        pin=tk.BooleanVar(master=w,value=True);tk.Checkbutton(w,text='Always on top',variable=pin,command=lambda:w.attributes('-topmost',pin.get()),bg=CARD,fg=TEXT,selectcolor='#252525',activebackground=CARD,activeforeground=TEXT).pack(anchor='w',padx=8)
        self.rc_widgets[kind]=(w,note,pin);w.protocol('WM_DELETE_WINDOW',lambda:self.rc_close_widget(kind));self.rc_refresh_widgets()
    def rc_close_widget(self,kind):
        entry=self.rc_widgets.pop(kind,None)
        if entry and entry[0].winfo_exists():entry[0].destroy()
    def rc_close_widgets(self):
        for k in list(self.rc_widgets):self.rc_close_widget(k)
    def rc_refresh_widgets(self):
        if not self.rc_widgets:return
        s=self.last_snapshot;g=s.get('gpu') or {};fps=self.live_fps if 'capture' in self.busy and time.monotonic()-self.live_fps_at<3 else None
        text={'System':f"CPU  {fmt(s.get('cpu_percent'),'%')}\nRAM  {fmt(s.get('memory_percent'),'%')}",'Gaming':f"GPU  {fmt(g.get('load'),'%')}\nFPS  {fmt(fps,'',1)}\nGPU temp  {fmt(g.get('temp'),' °C')}",'Connection':f"Last ping avg  {fmt(stats(self.samples)['avg'],' ms',1)}\nMissing replies  {fmt(stats(self.samples)['loss'],'%',1)}"}
        for k,(w,note,_) in list(self.rc_widgets.items()):
            if w.winfo_exists():note.config(text=text[k])
            else:self.rc_widgets.pop(k,None)
    def rc_recovery(self):
        p=self.pages['Restore center'];b=self.panel(p,14);self.label(b,'Saved input settings',17,TEXT,CARD).pack(anchor='w');self.rc_restore_list=tk.Frame(b,bg=CARD);self.rc_restore_list.pack(fill='x',pady=5);self.btn(b,'Refresh saved originals',self.rc_refresh_recovery).pack(anchor='w');self.btn(b,'Restore all saved mouse / keyboard settings',self.rc_restore_all).pack(anchor='w',pady=6);self.btn(b,'Undo audio (this session)',self.undo_audio).pack(anchor='w',pady=5);self.rc_restore_note=self.label(b,'Display changes use the 15-second confirmation. Kept display modes are not included in this restore list.',10,MUTED,CARD,wraplength=680,justify='left');self.rc_restore_note.pack(anchor='w',pady=6);self.rc_refresh_recovery()
    def rc_refresh_recovery(self):
        for w in self.rc_restore_list.winfo_children():w.destroy()
        try:entries=self.native_journal.entries()
        except Exception as e:self.label(self.rc_restore_list,'Backup unreadable: '+str(e),11,AMBER,CARD).pack(anchor='w');return
        if not entries:self.label(self.rc_restore_list,'No saved mouse or keyboard changes.',11,MUTED,CARD).pack(anchor='w');return
        for key,value in entries.items():
            if key not in self.native_rows:continue
            r=tk.Frame(self.rc_restore_list,bg=CARD);r.pack(fill='x',pady=3);self.label(r,key.title()+' • original: '+self.input_label(key,value),11,TEXT,CARD).pack(side='left');self.btn(r,'Restore',lambda k=key:self.rc_restore_one(k)).pack(side='right')
    def rc_restore_one(self,k):self.undo_input(k);self.rc_refresh_recovery()
    def rc_restore_all(self):
        try:keys=[k for k in self.native_journal.entries() if k in self.native_rows]
        except Exception as e:self.rc_restore_note.config(text=str(e));return
        if not keys:return
        if not messagebox.askyesno('Restore saved settings',f'Restore {len(keys)} saved mouse / keyboard settings? No other settings will be changed.',parent=self):return
        errors=[]
        for k in keys:
            try:self.native_journal.undo(k)
            except Exception as e:errors.append(k+': '+str(e))
        self.rc_restore_note.config(text='Restore issues: '+'; '.join(errors) if errors else 'All saved input settings restored.');self.rc_refresh_recovery()
    def refresh_restore(self):
        super().refresh_restore()
        if hasattr(self,'rc_restore_list'):self.rc_refresh_recovery()
    def rc_update_page(self):
        p=self.pages['Getting started'];b=self.panel(p,14);self.label(b,'Verified release downloads',17,TEXT,CARD).pack(anchor='w');self.label(b,'Checks official stable GitHub releases only. Downloads require your approval and a published SHA-256 asset digest. No installer is run automatically. A matching digest is not a publisher signature.',11,MUTED,CARD,wraplength=680,justify='left').pack(anchor='w',pady=6)
        r=tk.Frame(b,bg=CARD);r.pack(fill='x');self.rc_check_btn=self.btn(r,'Check official releases',self.rc_check,True);self.rc_check_btn.pack(side='left');self.rc_download_btn=self.btn(r,'Download verified installer',self.rc_download);self.rc_download_btn.pack(side='left',padx=6);self.rc_download_btn.config(state='disabled');self.rc_stop_btn=self.btn(b,'Cancel download',self.rc_cancel.set);self.rc_stop_btn.pack(anchor='w',pady=6);self.rc_stop_btn.config(state='disabled');self.rc_update_note=self.label(b,'Release candidate • no automatic installation.',11,MUTED,CARD,wraplength=680,justify='left');self.rc_update_note.pack(anchor='w')
        try:enabled=json.loads((BASE/'release_check.json').read_text()).get('on_launch') is True
        except (OSError,ValueError,AttributeError):enabled=False
        self.rc_auto=tk.BooleanVar(value=enabled);self.check(b,'Check for stable releases when the app starts',self.rc_auto,self.rc_save_auto)
    def rc_save_auto(self):
        try:
            BASE.mkdir(parents=True,exist_ok=True);path=BASE/'release_check.json';tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps({'on_launch':self.rc_auto.get()}));os.replace(tmp,path)
        except OSError:self.rc_update_note.config(text='Could not save update preference.')
    def rc_check(self):
        if self.rc_busy:return
        self.rc_busy=True;self.rc_asset=None;self.rc_check_btn.config(state='disabled');self.rc_download_btn.config(state='disabled');self.rc_update_note.config(text='Checking official releases…')
        def worker():
            try:self.rc_updates.put(('checked',rt.check()))
            except Exception as e:self.rc_updates.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def rc_download(self):
        if self.rc_busy or not self.rc_asset:return
        a=dict(self.rc_asset)
        if not messagebox.askyesno('Download installer',f"Download {a['name']} ({a['size']/1048576:.1f} MiB) from our official repository? It will not run automatically.",parent=self):return
        folder=filedialog.askdirectory(parent=self,title='Choose installer download folder')
        if not folder:return
        if WIN and Path(folder).drive.casefold()!=os.environ.get('SystemDrive','C:').casefold():messagebox.showwarning('Download location','Choose a folder on the Windows system drive.');return
        self.rc_busy=True;self.rc_cancel.clear();self.rc_last_progress=0;self.rc_check_btn.config(state='disabled');self.rc_download_btn.config(state='disabled');self.rc_stop_btn.config(state='normal');self.rc_update_note.config(text='Downloading…')
        def progress(n,total):
            now=time.monotonic()
            if now-self.rc_last_progress>.25:self.rc_last_progress=now;self.rc_updates.put(('progress',f'{n/total*100:.0f}% downloaded'))
        def worker():
            try:self.rc_updates.put(('downloaded',str(rt.download(a,folder,self.rc_cancel,progress))))
            except Exception as e:self.rc_updates.put(('error',str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def rc_tick(self):
        if self.stop.is_set():return
        now=time.monotonic()
        if self.rc_widgets and now-self.rc_widget_at>=max(.5,self.interval/1000):self.rc_widget_at=now;self.rc_refresh_widgets()
        while True:
            try:k,v=self.rc_updates.get_nowait()
            except queue.Empty:break
            if k=='progress':self.rc_update_note.config(text=v);continue
            self.rc_busy=False;self.rc_check_btn.config(state='normal');self.rc_stop_btn.config(state='disabled')
            if k=='checked':self.rc_asset=v;msg='Verified asset metadata available: '+v['version'] if v else 'No eligible stable release with a SHA-256 digest found.'
            elif k=='downloaded':msg='Integrity verified. Installer saved at '+v+' • review and run manually if desired.'
            else:msg='Update unavailable: '+v
            self.rc_update_note.config(text=msg);self.rc_download_btn.config(state='normal' if self.rc_asset else 'disabled')
        self.after(250,self.rc_tick)
    def close(self):
        self.rc_cancel.set();self.rc_close_widgets();super().close()

AscensionApp=ReleaseCandidateApp




def self_test():
    assert risk({'health':'Unhealthy','status':'Failed Media, IO Error, OK'})=='CRITICAL'
    assert risk({'health':'Healthy','status':'IO Error'})=='CRITICAL'
    assert risk({'health':'Healthy','status':'OK'})=='HEALTHY (reported)'
    assert risk({'health':'Unknown','status':''})=='UNKNOWN / CHECK'
    assert stats([10,None,20])['avg']==15
    assert abs(stats([10,None,20])['loss']-100/3)<.001
    assert stats([None])['avg'] is None and stats([])['loss'] is None
    assert rate(100,90,1)==0 and rate(100,200,2)==50
    assert duration(90061)=='1d 01:01:01'
    assert duration(-1)=='00:00:00'
    assert summarize_session([{'cpu':20},{'cpu':40,'gpu':5}])['cpu']=={'mean':30,'peak':40,'count':2}
    assert summarize_session([])['gpu']['mean'] is None
    assert summarize_session([{'cpu':0}])['cpu']['count']==1
    assert abs(frame_summary([10]*100)['fps']-100)<1e-9
    assert frame_summary([10]*99+[100])['low']==10
    assert frame_summary([]) is None
    assert frame_summary([0,float('nan'),20])['fps']==50
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/'sample.csv'; file.write_text('Application,ProcessID,SwapChainAddress,MsBetweenPresents\nGame,1,abc,10\nGame,1,abc,20\nGame,1,xyz,30\nGame,1,abc,0\n')
        groups=read_frames(file); assert len(groups)==2; assert groups['Game | 1 | abc']==[10,20]
    assert len(parse_power('Power Scheme GUID: 381b4222-f694-41f0-9685-ff5bb260df2e  (Balanced) *'))==1
    assert capture_args('pm.exe','Game.exe',30,'x.csv','test')[2]=='Game.exe'
    try:capture_args('pm.exe','bad;cmd.exe',30,'x.csv','test');raise AssertionError('unsafe input accepted')
    except ValueError:pass
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder);(root/'a').mkdir();(root/'a'/'x.bin').write_bytes(b'x'*123);(root/'y.bin').write_bytes(b'y'*456)
        (root/'COREX').mkdir();(root/'COREX'/'private').write_bytes(b'x'*500)
        if not WIN:
            (root/'link').symlink_to(root/'a',target_is_directory=True)
            v=scan_folder(root,threading.Event());assert v['bytes']==579;assert v['count']==2;assert v['skipped']==2;assert v['files'][0][0]==456
            cancelled=threading.Event();cancelled.set();assert scan_folder(root,cancelled)['partial'];assert scan_folder(root,threading.Event(),max_entries=1)['partial']
    assert validated_game(' Fortnite ','FortniteClient-Win64-Shipping.exe','Gaming',30)['name']=='Fortnite'
    for bad in ('C:/Game.exe','Game;cmd.exe','Game'):
        try:validated_game('Game',bad,'Gaming',30);raise AssertionError('invalid process accepted')
        except ValueError:pass
    assert clamp_number(float('nan'),0,2,1)==1 and clamp_number(300,25,150,100)==150
    reader=LiveFrameReader();reader.consume('Application,ProcessID,SwapChainAddress,MsBetweenPresents',0);reader.consume('Game.exe,1,a,10',1);reader.consume('Game.exe,1,a,20',1);reader.consume('Game.exe,1,b,1',1);assert abs(reader.fps(1)-1000/15)<1e-6;assert reader.fps(4) is None
    assert any(x[1]=='Possible CPU limit' for x in diagnostic_findings([[95]*10,[40]*10,[40]*10],{},None))
    assert not any(x[1]=='Possible CPU limit' for x in diagnostic_findings([[95]*2,[40]*2,[]],{},None))
    assert any(x[1]=='Physical drive fault' for x in diagnostic_findings([[],[],[]],{}, {'physical':[{'name':'disk','health':'Unhealthy'}]}))
    assert any(x[1]=='Public ping missing replies' for x in diagnostic_findings([[],[],[]],{},None,[None]*10))
    assert model_catalog({'models':[{'name':'qwen:1b','size':100},{'name':'remote-cloud','size':1},{'name':'big:3b','size':300}]})==[('qwen:1b',100),('big:3b',300)]
    assert 'Auto negotiation' in adapter_hint('Speed & Duplex','100 Mbps')
    assert 'CPU load' in adapter_hint('Interrupt Moderation','Enabled')
    assert connection_assessment([20]*8,[1]*8,True)[0]==100
    assert connection_assessment([20]*7,[1]*7,True)[0] is None
    assert connection_assessment([None]*8,[1]*8,True)[0] is None
    assert connection_assessment([20,None]*4,[1]*8,True)[0]==40
    assert choose_running_game(DEFAULT_GAMES,['ROBLOXPLAYERBETA.EXE'])['name']=='Roblox'
    assert choose_running_game(DEFAULT_GAMES,['notRobloxPlayerBeta.exe']) is None
    assert release_version('v3.1.0')==(3,1,0)
    assert release_version('v3.1.0-rc.1') is None
    assert available_release([{'tag_name':'v3.5.0','draft':True},{'tag_name':'v3.4.1','prerelease':True}],current='3.4.0')==((3,4,1),True)
    assert available_release([{'tag_name':'v3.0.0'}]) is None
    assert 'Version: 4.0.0' in safe_bug_report('Overview')
    assert card_order(['MEMORY','MEMORY','bad'])==['MEMORY','CPU LOAD','GPU LOAD','SYSTEM DRIVE']
    a=pacing_metrics([10]*90+[20]*10,100);b=pacing_metrics([8]*100,100);assert a['within']==90 and b['within']==100 and compare_pacing(a,b)['fps_pct']>0
    assert pacing_metrics([],180) is None
    assert len(TOOL_INFO)==36 and 'Network watch' in find_tools('ping') and find_tools('measure my fps')[0]=='Frame lab'
    assert fn.C.sizeof(fn.DevMode)==220 and fn.DevMode.width.offset==172 and fn.DevMode.hz.offset==184
    assert all(n in TOOL_INFO for n in SETTINGS_ROUTES.values())
    assert len(MODEL_LIBRARY)==15
    assert ia.choose_model([('qwen2.5:0.5b',400000000)],'Auto',8*GIB,3*GIB)=='qwen2.5:0.5b'
    assert ia.choose_model([('large:7b',5*GIB)],'Auto',1*GIB) is None
    assert 'No system evidence' in ia.messages_for('FPS',[],'Auto')[0]['content']
    print('ASCENSION retained logic, native structure and tool directory checks passed.')

if __name__=='__main__':
    if '--self-test' in sys.argv:self_test()
    elif '--ui-test' in sys.argv:
        app=AscensionApp(); app.after(600,lambda:app.show('Hardware')); app.after(1200,lambda:app.show('Network')); app.after(1800,lambda:app.show('Storage health')); app.after(2400,lambda:app.show('Gaming profiles')); app.after(3000,lambda:app.show('Reports')); app.after(3500,lambda:app.show('Appearance')); app.after(3900,lambda:app.apply_accent('Amethyst',save=False)); app.after(4300,lambda:app.show('Session lab')); app.after(4500,app.toggle_record); app.after(6900,app.toggle_record); app.after(7100,lambda:app.show('Overview')); app.after(7600,app.close); app.mainloop(); print('UI smoke test completed.')
    else:AscensionApp().mainloop()
