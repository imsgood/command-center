"""Bounded official-release downloads. Never runs downloaded code."""
import hashlib, json, os, re, urllib.request
from pathlib import Path
from urllib.parse import urlparse
API='https://api.github.com/repos/imsgood/command-center/releases?per_page=50'
PREFIX='https://github.com/imsgood/command-center/releases/download/'
MAX_SIZE=200*1024*1024

def candidate(rows,current=(4,0,0),preview=True):
    eligible=[]
    for row in rows:
        if not isinstance(row,dict) or row.get('draft') or row.get('prerelease'):continue
        tag=row.get('tag_name','');m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',tag)
        if not m:continue
        ver=tuple(map(int,m.groups()))
        if ver<current or (ver==current and not preview):continue
        for a in row.get('assets',[]):
            name=a.get('name','');digest=a.get('digest') or '';size=a.get('size');url=a.get('browser_download_url','')
            if a.get('state')!='uploaded' or name != f'CommandCenter-Ascension-Setup-{ver[0]}.{ver[1]}.{ver[2]}-x64.exe':continue
            if not re.fullmatch(r'sha256:[0-9a-fA-F]{64}',digest) or type(size) is not int or not 0<size<=MAX_SIZE:continue
            if url!=PREFIX+tag+'/'+name:continue
            eligible.append((ver,{'version':'.'.join(map(str,ver)),'name':name,'url':url,'size':size,'sha256':digest[7:].lower()}))
    return max(eligible,key=lambda x:x[0])[1] if eligible else None

def check():
    req=urllib.request.Request(API,headers={'Accept':'application/vnd.github+json','User-Agent':'CommandCenter-Ascension'})
    with urllib.request.urlopen(req,timeout=12) as res:raw=res.read(2_000_001)
    if len(raw)>2_000_000:raise ValueError('Release metadata too large')
    rows=json.loads(raw)
    if not isinstance(rows,list):raise ValueError('Unexpected release metadata')
    return candidate(rows)

def download(asset,folder,cancel,progress=lambda *_:None,opener=urllib.request.urlopen):
    name=asset['name'];url=asset['url'];size=asset['size'];expected=asset['sha256']
    if not re.fullmatch(r'CommandCenter-Ascension-Setup-\d+\.\d+\.\d+-x64\.exe',name) or not url.startswith(PREFIX) or not url.endswith('/'+name) or not 0<size<=MAX_SIZE or not re.fullmatch('[0-9a-f]{64}',expected):raise ValueError('Invalid release asset')
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);dest=folder/name;part=folder/(name+'.part')
    if dest.exists() or part.exists():raise FileExistsError('Choose a folder without an existing installer or partial file.')
    h=hashlib.sha256();total=0;created=False
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'CommandCenter-Ascension'})
        with opener(req,timeout=15) as res:
            u=urlparse(res.geturl());host=u.hostname or ''
            if u.scheme!='https' or not (host=='github.com' or host.endswith('.githubusercontent.com')):raise ValueError('Untrusted download redirect')
            with part.open('xb') as f:
                created=True
                while True:
                    if cancel.is_set():raise InterruptedError('Download cancelled')
                    data=res.read(65536)
                    if not data:break
                    total+=len(data)
                    if total>size:raise ValueError('Download exceeds declared size')
                    h.update(data);f.write(data);progress(total,size)
        if cancel.is_set():raise InterruptedError('Download cancelled')
        if total!=size or h.hexdigest()!=expected:raise ValueError('SHA-256 or size mismatch; installer rejected')
        if dest.exists():raise FileExistsError('Destination already exists')
        # Exclusive destination creation; do not overwrite an existing installer.
        os.link(part,dest);part.unlink();created=False
        return dest
    finally:
        if created:part.unlink(missing_ok=True)
