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
import sys
import threading
import time

ROOT = Path.home()/'.config/sunshine'
WEB = ROOT/'web'
WEB.mkdir(mode=0o700,parents=True,exist_ok=True)
LAUNCH = WEB/'invite'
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

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def respond(self,status,data,session=None):
        page=isinstance(data,bytes)
        body=data if page else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', ('text/html' if page else 'application/json')+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Referrer-Policy','no-referrer')
        if session:
            self.send_header('Set-Cookie',f'__Host-retro={session}; Path=/; Max-Age=2592000; Secure; HttpOnly; SameSite=Strict')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path != '/' or self.headers.get('Host','').lower() not in HOSTS:
            return self.respond(404,{})
        self.respond(200,PAGE.read_bytes())

    def do_POST(self):
        host=self.headers.get('Host','').lower()
        if (host not in HOSTS or self.headers.get('Origin')!='https://'+host or
            self.headers.get('Content-Type')!='application/json'):
            return self.respond(403,{})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=1024:
                return self.respond(400,{})
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict):
                return self.respond(400,{})
            if self.path=='/unlock':
                with LOCK:
                    if (not LAUNCH.exists() or time.time()-LAUNCH.stat().st_mtime>300 or
                            not secrets.compare_digest(LAUNCH.read_text(),digest(str(data.get('token',''))))):
                        return self.respond(401,{})
                    LAUNCH.unlink()
                    session=secrets.token_hex(32)
                    (WEB/('session-'+digest(session))).touch()
                return self.respond(200,{},session)
            cookie=SimpleCookie(self.headers.get('Cookie','')).get('__Host-retro')
            f=WEB/('session-'+digest(cookie.value if cookie else ''))
            if not f.exists() or time.time()-f.stat().st_mtime>2592000:
                return self.respond(401,{})
            if self.path=='/pending':
                return self.respond(200,api())
            if self.path=='/pair':
                pin=str(data.get('pin',''))
                if not re.fullmatch('[0-9]{4}',pin):
                    return self.respond(400,{})
                for item in api()['pairings']:
                    if item['id']==data.get('id'):
                        ok=api({'pairing_id':item['id'],'pin':pin,'name':item['name'] or 'Moonlight'})['status']
                        return self.respond(200 if ok else 409,{'accepted':ok})
                return self.respond(409,{})
            return self.respond(404,{})
        except (ValueError,OSError,http.client.HTTPException,KeyError):
            self.respond(503,{})

if __name__=='__main__':
    if sys.argv[1:]==['invite']:
        token=secrets.token_hex(32)
        LAUNCH.write_text(digest(token))
        print('https://tower.local:8790/#'+token)
        sys.exit()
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
    print('RetroStream pairing page ready on HTTPS 8790',flush=True)
    server.serve_forever()
