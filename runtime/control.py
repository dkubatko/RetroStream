"""Pair Moonlight devices without exposing the Sunshine administrator API."""
import base64
import hashlib
import http.client
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import os
import ipaddress
import secrets
import socket
import ssl
import subprocess
import threading
import time

ROOT = Path.home()/'.config/sunshine'
WEB = ROOT/'web'
WEB.mkdir(mode=0o700,parents=True,exist_ok=True)
LOCK = threading.Lock()
PAGE = Path(__file__).with_name('control.html')
LAN_IP = str(ipaddress.IPv4Address(os.environ.get('TOWER_IP', '127.0.0.1')))
HOSTS = {'tower.local:8790','tower:8790',f'{LAN_IP}:8790'}

def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()

def api(payload=None):
    auth = base64.b64encode(b'retro:'+(ROOT/'admin').read_bytes().strip()).decode()
    conn = http.client.HTTPSConnection('127.0.0.1',47990,timeout=5,
                                      context=ssl._create_unverified_context())
    try:
        conn.request('POST' if payload else 'GET','/api/pin',json.dumps(payload) if payload else None,
                     {'Authorization':'Basic '+auth, 'Content-Type':'application/json'})
        result=conn.getresponse()
        if result.status!=200:
            raise ValueError('Sunshine rejected the request')
        return json.load(result)
    finally:
        conn.close()

import io
from urllib.parse import urlsplit,parse_qs
from collections import deque
from PIL import Image, ImageOps
import library
import session
import metadata
import downloads
from browser_play import player

USER=os.environ.pop('RETROSTREAM_USER','admin')
PASSWORD=os.environ.pop('RETROSTREAM_PASSWORD','admin')
if not USER or not PASSWORD:
    raise RuntimeError('Set a non-empty web username and password')
SESSIONS={}
FAILURES={}
TTL=60*60*24*7
STATIC={'/discover.js':('discover.js','text/javascript'),'/player.js':('player.js','text/javascript'),'/':('control.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript'),
        '/style.css':('style.css','text/css'),'/winter.png':(library.ART/'cabin.png','image/png')}

def equal(a,b):
    return secrets.compare_digest(str(a).encode(),str(b).encode())

def upload(body,key,system,name):
    if key:
        if key not in library.read(library.META):
            raise ValueError('Unknown game')
        im=Image.open(io.BytesIO(body),formats=['PNG','JPEG','WEBP'])
        if im.width*im.height>16000000:
            raise ValueError('Choose an image below 16 megapixels.')
        art='custom-'+secrets.token_hex(10)
        ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),(960,576)).save(library.ART/(art+'.png'))
        library.change(key,art=art)
    else:
        if (system not in library.SYSTEMS or not name or name.startswith(('.','-')) or
            '/' in name or '\\' in name or not name.isprintable() or len(name.encode())>200 or
            Path(name).suffix.lower()[1:] not in library.SYSTEMS[system][1].split() or
            name.lower().endswith(('.cue','.m3u'))):
            raise ValueError('Choose a supported single-file ROM for that console.')
        folder=library.UPLOAD/system
        folder.mkdir(parents=True,exist_ok=True)
        target=folder/name
        if target.exists() or (Path('/games')/system/name).exists():
            raise ValueError('That file already exists.')
        with target.open('xb') as f:
            f.write(body)
        library.scan()
        metadata.WAKE.set()

class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):
        pass

    def respond(self,status,data,mime='application/json',cookie=None):
        body=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' blob: https://images.launchbox-app.com; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        if cookie is not None:
            self.send_header('Set-Cookie',f'__Host-retro={cookie}; Path=/; Max-Age={TTL if cookie else 0}; Secure; HttpOnly; SameSite=Strict')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def identity(self):
        cookie=SimpleCookie(self.headers.get('Cookie','')).get('__Host-retro')
        token=digest(cookie.value if cookie else '')
        return token if SESSIONS.get(token,0)>time.time() else None

    def do_GET(self):
        url=urlsplit(self.path)
        if self.headers.get('Host','').lower() not in HOSTS:
            return self.respond(403,{})
        if url.path=='/favicon.ico':
            return self.respond(204,b'')
        if url.path in STATIC:
            file,mime=STATIC[url.path]
            return self.respond(200,(PAGE.parent/file).read_bytes(),mime)
        user=self.identity()
        if not user:
            return self.respond(401,{})
        if re.fullmatch('/covers/[a-z0-9-]+.png',url.path) and url.path.endswith('.png'):
            path=library.ART/Path(url.path).name
            if path.is_file():
                return self.respond(200,path.read_bytes(),'image/png')
        if url.path in ('/video','/audio'):
            try:
                return player.stream(self,user,parse_qs(url.query).get('run',[''])[0],url.path[1:])
            except ValueError:
                return self.respond(409,{})
        self.respond(404,{})

    def login(self,data):
        now=time.time()
        with LOCK:
            bucket=FAILURES.setdefault(self.client_address[0],deque())
            while bucket and now-bucket[0]>60:
                bucket.popleft()
            if len(bucket)>=8:
                return self.respond(429,{'error':'Too many attempts. Try again in a minute.'})
            if not (equal(USER,data.get('user','')) and equal(PASSWORD,data.get('password',''))):
                bucket.append(now)
                return self.respond(401,{'error':'Check your username and password.'})
            bucket.clear()
            for key in list(SESSIONS):
                if SESSIONS[key]<=now:
                    del SESSIONS[key]
            cookie=secrets.token_hex(32)
            SESSIONS[digest(cookie)]=now+TTL
        self.respond(200,{},cookie=cookie)

    def do_POST(self):
        host=self.headers.get('Host','').lower()
        if host not in HOSTS or self.headers.get('Origin')!='https://'+host:
            self.close_connection=True
            return self.respond(403,{})
        try:
            size=int(self.headers.get('Content-Length','0'))
            url=urlsplit(self.path)
            action=url.path
            user=self.identity()
            if not user and action!='/login':
                # Separate TLS records can leave a small POST body unread and
                # cause a TCP reset before the client receives the 401.
                if 0<size<=16384:
                    self.rfile.read(size)
                else:
                    self.close_connection=True
                return self.respond(401,{})
            if action=='/upload':
                opts=parse_qs(url.query)
                key=opts.get('id',[''])[0]
                if not 0<size<=(8 if key else 64)*1024*1024:
                    self.close_connection=True
                    return self.respond(413,{'error':'Maximum upload is 64 MB per ROM or 8 MB per cover.'})
                body=self.rfile.read(size)
                if len(body)!=size:
                    raise ValueError('Incomplete upload')
                upload(body,key,opts.get('system',[''])[0],opts.get('name',[''])[0])
                return self.respond(200,{})
            if not 0<size<=16384 or self.headers.get('Content-Type')!='application/json':
                self.close_connection=True
                return self.respond(400,{})
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                return self.respond(400,{})
            key=data.get('id','')
            if action=='/login':
                return self.login(data)
            if action=='/logout':
                with player.lock:
                    if player.owner==user:
                        player.stop()
                SESSIONS.pop(user,None)
                return self.respond(200,{},cookie='')
            if action=='/library':
                return self.respond(200,dict(user=USER,games=library.games(),systems=library.SYSTEMS,
                    owner=session.owner(),playing=player.key,own=player.owner==user,
                    defaultPassword=PASSWORD=='admin'))
            if action in ('/connect','/disconnect','/releases','/grab','/requests','/forget','/install','/check'):
                return self.respond(200,downloads.action(action,data))
            if action in ('/catalog','/match'):
                records=metadata.search(data.get('query',''))
                if action=='/catalog':
                    return self.respond(200,dict(items=records))
                chosen=next((r for r in records if r['slug']==data.get('slug')),None)
                if not chosen:
                    raise ValueError('Search again for a fresh match.')
                metadata.apply(library.read(library.META)[key],chosen)
                return self.respond(200,{})
            if action=='/pending':
                return self.respond(200,api())
            if action=='/pair':
                pin=str(data.get('pin',''))
                if not re.fullmatch('[0-9]{4}',pin):
                    raise ValueError('Enter four digits.')
                for item in api()['pairings']:
                    if str(item['id'])==key:
                        ok=api({'pairing_id':item['id'],'pin':pin,'name':item['name'] or 'Moonlight'})['status']
                        return self.respond(200 if ok else 409,{'accepted':ok})
                return self.respond(409,{'error':'Request expired. Get a new PIN from Moonlight.'})
            if action=='/change':
                fields={k:data[k] for k in ('favorite','hidden') if isinstance(data.get(k),bool)}
                if 'title' in data:
                    title=str(data['title']).strip()
                    if not title or len(title)>80 or not title.isprintable():
                        raise ValueError('Enter a title of 1–80 characters.')
                    fields['title']=title
                library.change(key,**fields)
            elif action=='/scan':
                count=library.scan()
                metadata.WAKE.set()
                downloads.WAKE.set()
                return self.respond(200,dict(count=count))
            elif action=='/start':
                return self.respond(200,dict(run=player.start(key,user)))
            elif action=='/input':
                player.inputs(user,data['run'],data['events'])
            elif action=='/stop':
                with player.lock:
                    player.check(user,data['run'])
                    player.stop()
            else:
                return self.respond(404,{})
            self.respond(200,{})
        except ValueError as exc:
            self.respond(409,{'error':str(exc)[:150]})
        except (TypeError,KeyError,Image.DecompressionBombError):
            self.respond(400,{'error':'Check the file or request.'})
        except (OSError,http.client.HTTPException):
            self.respond(503,{'error':'Service unavailable or invalid file.'})

if __name__=='__main__':
    cert,key=WEB/'cert.pem',WEB/'key.pem'
    if not cert.exists() or not key.exists():
        subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1',
                        '-nodes','-keyout',str(key),'-out',str(cert),'-days','365',
                        '-subj','/CN=tower.local','-addext',f'subjectAltName=DNS:tower.local,DNS:tower,IP:{LAN_IP}'],check=True)
    server=ThreadingHTTPServer(('0.0.0.0',8790),Handler)
    ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert,key)
    # Wrap each connection in its worker so an idle browser can't block others.
    original=server.finish_request
    def finish(request,address):
        request.settimeout(8)
        # Upgrade bare tower:8790 navigation before accepting credentials.
        if request.recv(1,socket.MSG_PEEK)==b"G":
            raw=request.recv(4096).decode("latin-1")
            match=re.search(r"(?im)^host: *([^\s]+)", raw)
            host=match.group(1).lower() if match else ""
            if host in HOSTS:
                request.sendall(f"HTTP/1.1 302 Found\r\nLocation: https://{host}/\r\nConnection: close\r\nContent-Length: 0\r\n\r\n".encode())
            return
        try:
            with ctx.wrap_socket(request,server_side=True) as secured:
                original(secured,address)
        except (ssl.SSLError,TimeoutError,ConnectionError):
            pass
    server.finish_request=finish
    print('RetroStream library ready on HTTPS 8790',flush=True)
    for worker in (metadata.worker,downloads.monitor):
        threading.Thread(target=worker,daemon=True).start()
    server.serve_forever()
