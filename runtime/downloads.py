"""Game requests. Keep tracker URLs and credentials on the server."""
import http.cookiejar
import hashlib
import shutil
import tempfile
import json
import os
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, HTTPCookieProcessor, Request
from urllib.error import HTTPError
import zipfile
import library
import metadata

HOST='http://'+os.environ.get('TOWER_IP','127.0.0.1')
PROWLARR=HOST+':9696'
QBIT=HOST+':8080'
API_KEY=os.environ.pop('PROWLARR_API_KEY','')
LIBRARY=Path('/data/games')
CATEGORY='/data/downloads/complete/games'
SAVE=CATEGORY
ROOT=Path(SAVE)
LONG_SEED=set(os.environ.get('LONG_SEED_INDEXERS','').split(','))
LOGIN=library.CONFIG/'downloads-login.json'
QUEUE=library.CONFIG/'requests.json'
LOCK=threading.RLock()
TOKENS={}
WAKE=threading.Event()
SYSTEMS=set(library.SYSTEMS)|{'windows','dos'}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def client():
    return build_opener(NoRedirect(),HTTPCookieProcessor(http.cookiejar.CookieJar()))

def releases(query,system):
    if not API_KEY:
        raise ValueError('Prowlarr is not configured.')
    if not isinstance(query,str) or not 2<=len(query.strip())<=100 or system not in SYSTEMS:
        raise ValueError('Enter a game title and choose a platform.')
    url=PROWLARR+'/api/v1/search?'+urlencode(dict(query=query.strip(),type='search',limit=100))
    try:
        with client().open(Request(url,headers={'X-Api-Key':API_KEY}),timeout=75) as r:
            rows=json.loads(r.read(5_000_000))
    except (ValueError,OSError):
        raise ValueError('Prowlarr search failed. Check indexers and try again.') from None
    items=[]
    with LOCK:
        for key in list(TOKENS):
            if TOKENS[key][0]<time.time():
                del TOKENS[key]
        for row in rows:
            categories=[c['id'] for c in row.get('categories',[])]
            if row.get('protocol')!='torrent' or not any(1000<=c<2000 or c in (4000,4050,4060) for c in categories):
                continue
            url=row.get('downloadUrl') or row.get('magnetUrl') or ''
            if not (url.startswith('magnet:?') or re.fullmatch(r'/\d+/download',urlsplit(url).path)):
                continue
            key=secrets.token_hex(16)
            item=dict(id=key,title=row['title'][:250],indexer=row.get('indexer',''),
                      size=row.get('size') or 0,seeds=row.get('seeders') or 0,system=system,query=query,minutes=14400 if str(row.get('indexerId')) in LONG_SEED else 1440)
            TOKENS[key]=(time.time()+900,url,item)
            items.append(item)
        while len(TOKENS)>500:
            del TOKENS[next(iter(TOKENS))]
    return sorted(items,key=lambda r:-r['seeds'])[:60]

def torrent(url):
    if url.startswith('magnet:?'):
        return url
    u=urlsplit(url)
    if not re.fullmatch(r'/\d+/download',u.path):
        raise ValueError('Invalid release.')
    try:
        with client().open(Request(PROWLARR+u.path+'?'+u.query,headers={'X-Api-Key':API_KEY}),timeout=35) as r:
            raw=r.read(10_000_001)
    except HTTPError as exc:
        location=exc.headers.get('Location','')
        if exc.code in (301,302,303,307,308) and location.startswith('magnet:?'):
            return location
        raise ValueError('Could not fetch the release from Prowlarr.') from None
    if len(raw)>10_000_000 or not raw.startswith(b'd') or not raw.endswith(b'e'):
        raise ValueError('Indexer did not return a torrent.')
    return raw

def multipart(payload,folder,minutes):
    boundary=secrets.token_hex(20)
    fields={'savepath':folder,'category':'games','autoTMM':'false',
            'ratioLimit':'1','seedingTimeLimit':str(minutes),'shareLimitsMode':'MatchAny',
            'shareLimitAction':'Stop'}
    data=bytearray()
    if isinstance(payload,str):
        fields['urls']=payload
    else:
        data.extend((f'--{boundary}\r\nContent-Disposition: form-data; name="torrents"; filename="game.torrent"\r\n'
                     'Content-Type: application/x-bittorrent\r\n\r\n').encode()+payload+b'\r\n')
    for k,v in fields.items():
        data.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    data.extend(f'--{boundary}--\r\n'.encode())
    return bytes(data),'multipart/form-data; boundary='+boundary

class Qbit:
    def __init__(self):
        self.lock=threading.RLock()
        self.session=None

    def call(self,route,data=None,kind='application/x-www-form-urlencoded'):
        req=Request(QBIT+'/api/v2/'+route,data=data,headers={'Referer':QBIT+'/', 'Content-Type':kind})
        with self.session.open(req,timeout=12) as resp:
            return resp.read(8_000_000)

    def connect(self,login):
        with self.lock:
            self.session=client()
            try:
                if self.call('auth/login',urlencode(login).encode()).strip() not in (b'Ok.',b''):
                    raise ValueError('qBittorrent rejected these credentials.')
                categories=json.loads(self.call('torrents/categories'))
                if categories.get('games',{}).get('savePath','').rstrip('/')!=CATEGORY:
                    raise ValueError('Check the games category path in qBittorrent.')
            except HTTPError as exc:
                self.session=None
                if exc.code in (401,403):
                    raise ValueError('qBittorrent rejected the login. Check the credentials or client restrictions.') from None
                raise
            except Exception:
                self.session=None
                raise

    def request(self,*args):
        with self.lock:
            if not self.session:
                if not LOGIN.exists():
                    raise ValueError('Connect qBittorrent in Settings first.')
                self.connect(library.read(LOGIN))
            try:
                return self.call(*args)
            except HTTPError as e:
                if e.code==403:
                    self.session=None
                raise

qb=Qbit()

def configure(data):
    login={k:data.get(k) for k in ('username','password')}
    if not all(isinstance(v,str) and v for v in login.values()):
        raise ValueError('Enter both qBittorrent credentials.')
    with qb.lock:
        qb.connect(login)
        library.save(LOGIN,login)
    WAKE.set()

def enqueue(key):
    with LOCK:
        if not LOGIN.exists():
            raise ValueError('Connect qBittorrent in Settings first.')
        entry=TOKENS.pop(key,None)
        if not entry or entry[0]<time.time():
            raise ValueError('Search again for a fresh release.')
        _,url,item=entry
        jobs=library.read(QUEUE)
        if any(j['title']==item['title'] for j in jobs.values()):
            raise ValueError('Already in Requests.')
        if not ROOT.is_dir() or not LIBRARY.is_dir():
            raise ValueError('Game storage is unavailable.')
        payload=torrent(url)
        answer=qb.request('torrents/add',*multipart(payload,SAVE+'/'+key,item['minutes']))
        if answer.strip()!=b'Ok.':
            result=json.loads(answer)
            if not (result.get('success_count') or result.get('pending_count')):
                raise ValueError('qBittorrent rejected this release.')
            ids=result.get('added_torrent_ids',[])
            if len(ids)==1:
                item['hash']=ids[0].lower()
        jobs[key]=dict(item,status='Sent to qBittorrent',progress=0,created=int(time.time()))
        library.save(QUEUE,jobs)
    WAKE.set()

def candidates(job):
    root=ROOT/job['id']
    if root.is_symlink() or not root.is_dir():
        return []
    system=job['system']
    extensions=({'windows':'exe','dos':'exe com bat'}.get(system) or library.SYSTEMS[system][1]).split()
    extensions=set(extensions)-{'cue','m3u'}
    files=[]
    for i,p in enumerate(root.rglob('*')):
        if i>=5000:
            break
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root.resolve()):
            continue
        rel=str(p.relative_to(root))
        ext=p.suffix.lower()[1:]
        if ext in extensions:
            files.append((rel,''))
        if ext=='zip' and system in library.SYSTEMS and p.stat().st_size<=128*1024*1024:
            try:
                with zipfile.ZipFile(p) as z:
                    for info in z.infolist()[:500]:
                        if Path(info.filename).suffix.lower()[1:] in extensions and info.file_size<=64*1024*1024:
                            files.append((rel,info.filename))
            except zipfile.BadZipFile:
                continue
    return sorted(files)[:100]

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def import_file(src,target):
    if src.is_symlink() or not src.is_file():
        raise ValueError('Expected a regular file.')
    target.parent.mkdir(parents=True,exist_ok=True)
    try:
        os.link(src,target)
        if not src.samefile(target):
            raise ValueError('Hardlink verification failed.')
        return 'Hardlink'
    except OSError:
        if target.exists() or target.is_symlink():
            raise ValueError('File already exists.')
        with src.open('rb') as f,target.open('xb') as out:
            shutil.copyfileobj(f,out)
        if digest(src)!=digest(target):
            raise ValueError('Copy verification failed.')
        return 'Copy'

def install(job,choice):
    if job['status']!='Ready to import':
        raise ValueError('Wait until the download is complete.')
    if choice not in candidates(job):
        raise ValueError('File is no longer available.')
    name,member=choice
    source=ROOT/job['id']
    system=job['system']
    pc=system in ('windows','dos')
    title=re.sub(r'[/\\:*?"<>|]', '-',job['query']).strip(' .')[:100] if pc else Path(member or name).name
    if not title or title.startswith(('.','-')) or not title.isprintable():
        raise ValueError('Invalid game name.')
    folder=LIBRARY/system
    folder.mkdir(parents=True,exist_ok=True)
    if folder.is_symlink():
        raise ValueError('Invalid platform folder.')
    final=folder/title
    if final.exists() or final.is_symlink():
        raise ValueError('This game is already in the library.')
    with tempfile.TemporaryDirectory(dir=LIBRARY) as tmp:
        stage=Path(tmp)/'game'
        stage.mkdir()
        if pc:
            modes=set()
            for path in source.rglob('*'):
                if path.is_symlink():
                    raise ValueError('Cannot import a game with symbolic links.')
                if path.is_file():
                    modes.add(import_file(path,stage/path.relative_to(source)))
            mode=' + '.join(sorted(modes))
            entry=name
        else:
            entry=Path(member or name).name
            if not entry or entry.startswith(('.','-')) or not entry.isprintable():
                raise ValueError('Invalid game filename.')
            if member:
                with zipfile.ZipFile(source/name) as z,z.open(member) as f:
                    data=f.read(64*1024*1024+1)
                if not 0<len(data)<=64*1024*1024:
                    raise ValueError('Use a ROM under 64 MB.')
                (stage/entry).write_bytes(data)
                if digest(stage/entry)!=hashlib.sha256(data).hexdigest():
                    raise ValueError('Extraction verification failed.')
                mode='Extracted'
            else:
                mode=import_file(source/name,stage/entry)
        if not (stage/entry).is_file() or not (stage/entry).stat().st_size:
            raise ValueError('Missing game file.')
        if pc:
            if not name.isprintable():
                raise ValueError('Invalid executable path.')
            spec=stage/'launch.txt'
            if spec.exists():
                raise ValueError('The release already has a launch file. Review manually.')
            spec.write_text(name+'\n',encoding='utf8')
            stage.rename(final)
        else:
            os.link(stage/entry,final)
    library.scan()
    metadata.WAKE.set()
    job.update(status='Imported',files=[],choices=[],method=mode,entry=entry,libraryName=title,
               cleanup='Waiting for seeding',verified=True)

def owns(job,row):
    key=job['id']
    torrent_id=row.get('hash','')
    return (re.fullmatch('[0-9a-f]{32}',key) and re.fullmatch('[0-9a-f]{40}|[0-9a-f]{64}',torrent_id)
            and row.get('category')=='games' and row.get('save_path','').rstrip('/')==SAVE+'/'+key
            and (not job.get('hash') or torrent_id==job['hash']))

def cleanup(job,row):
    if not owns(job,row) or not job.get('verified') or job['status']!='Imported':
        return
    if row.get('state') not in ('pausedUP','stoppedUP') or row.get('progress')!=1:
        return
    if row.get('ratio',0)<1 and row.get('seeding_time',0)<job['minutes']*60:
        return
    base=LIBRARY/job['system']
    if job['system'] in ('windows','dos'):
        base=base/job['libraryName']
        if not (base/'launch.txt').is_file():
            return
    path=base/job['entry']
    if base.is_symlink() or path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(base):
        return
    if not path.stat().st_size or job.get('hash')!=row['hash']:
        return
    if job['system'] in ('windows','dos'):
        source=ROOT/job['id']
        for f in source.rglob('*'):
            target=base/f.relative_to(source)
            if f.is_symlink() or target.is_symlink():
                return
            if f.is_file() and (not target.is_file() or
                (not f.samefile(target) and digest(f)!=digest(target))):
                return
    # Recheck the exact torrent immediately before deleting its download link.
    rows=json.loads(qb.request('torrents/info?hashes='+job['hash']))
    if len(rows)!=1 or not owns(job,rows[0]) or rows[0].get('state')!=row['state'] or rows[0].get('progress')!=1:
        return
    qb.request('torrents/delete',urlencode(dict(hashes=job['hash'],deleteFiles='true')).encode())
    job['cleanup']='Download removed'

def update():
    with LOCK:
        jobs=library.read(QUEUE)
        active=[j for j in jobs.values() if j.get('cleanup')!='Download removed' and j['status'] not in ('Ready to import','Manual setup')]
        if not active:
            return
        rows=json.loads(qb.request('torrents/info?category=games'))
        for job in active:
            item=next((r for r in rows if owns(job,r)),None)
            if not item:
                if time.time()-job['created']>90 and job['status']!='Imported':
                    job['status']='Not found · check qBittorrent for duplicates'
                continue
            job.update(hash=item['hash'],progress=round(100*item['progress'],1),ratio=round(item.get('ratio',0),2))
            if job['status']=='Imported':
                cleanup(job,item)
                continue
            job['status']=item['state']
            if item['progress']<1 or item['state'] not in ('uploading','stalledUP','queuedUP','forcedUP','pausedUP','stoppedUP'):
                continue
            choices=candidates(job)
            job.update(status='Ready to import' if choices else 'Manual setup',
                       files=[member or name for name,member in choices],choices=choices)
            if len(choices)==1 and job['system'] in library.SYSTEMS:
                try:
                    install(job,choices[0])
                except (OSError,ValueError,RuntimeError,zipfile.BadZipFile):
                    job['status']='Ready to import'
            library.save(QUEUE,jobs)
        library.save(QUEUE,jobs)

def action(path,data):
    key=data.get('id','')
    if path=='/connect':
        configure(data)
    elif path=='/disconnect':
        with qb.lock:
            LOGIN.unlink(missing_ok=True)
            qb.session=None
    elif path=='/check':
        if LOGIN.exists():
            update()
    elif path=='/releases':
        return dict(items=releases(data.get('query'),data.get('system')))
    elif path=='/grab':
        enqueue(key)
    elif path=='/requests':
        jobs=list(library.read(QUEUE).values())
        return dict(connected=LOGIN.exists(),indexer=bool(API_KEY),
                    jobs=[{k:v for k,v in j.items() if k not in ('choices','hash','entry')} for j in reversed(jobs)])
    elif path in ('/forget','/install'):
        with LOCK:
            jobs=library.read(QUEUE)
            if path=='/forget':
                jobs.pop(key,None)
            else:
                job=jobs[key]
                index=data['index']
                if type(index)!=int or not 0<=index<len(job['choices']):
                    raise ValueError('Choose a file.')
                install(job,tuple(job['choices'][index]))
            library.save(QUEUE,jobs)
    return {}

def monitor():
    while True:
        WAKE.clear()
        if LOGIN.exists():
            try:
                update()
            except Exception as e:
                print('Download check deferred:',type(e).__name__,flush=True)
        WAKE.wait(20)
