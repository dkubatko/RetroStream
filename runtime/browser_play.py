"""Single-player LAN stream. Reuse the same catalog, processes and input as Sunshine."""
import io
import os
import secrets
import socket
import struct
import subprocess
import threading
import time
from capture import Screen
import input_bridge as bridge
import session

class Browser:
    def __init__(self):
        self.lock=threading.RLock()
        self.proc=self.lease=None
        self.key=self.owner=self.run=''
        self.last=0
        self.channels=set()
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM)
        self.sock.setblocking(False)

    def start(self,key,user):
        with self.lock:
            if self.proc:
                if self.owner!=user or key!=self.key:
                    raise ValueError('A browser game is running. Close it before playing another.')
                self.last=time.monotonic()
                return self.run
            self.lease=session.claim('Browser')
            try:
                self.proc=session.launch(key)
            except Exception:
                self.lease.close()
                raise
            self.owner=user
            self.key=key
            self.last=time.monotonic()
            self.run=secrets.token_hex(16)
            threading.Thread(target=self.watch,args=(self.run,),daemon=True).start()
            return self.run

    def watch(self,run):
        while True:
            time.sleep(.5)
            with self.lock:
                if run!=self.run:
                    return
                if self.proc.poll() is not None or time.monotonic()-self.last>90:
                    self.stop()
                    return

    def stop(self):
        with self.lock:
            if self.proc:
                session.stop(self.proc)
                self.lease.close()
                self.proc=self.lease=None
                self.owner=self.run=self.key=''

    def check(self,user,run):
        if not self.proc or self.owner!=user or self.run!=run:
            raise ValueError('Play session has ended.')

    def inputs(self,user,run,events):
        with self.lock:
            self.check(user,run)
            self.last=time.monotonic()
            for packet in events[:100]:
                kind,code,value=map(int,packet)
                if not (kind==1 and (1<=code<=127 or code in (272,273,274)) and value in (0,1)
                        or kind==3 and code in (0,1) and 0<=value<=65535
                        or kind==2 and code==8 and abs(value)<=10):
                    continue
                try:
                    self.sock.sendto(bridge.PACKET.pack(kind,code,value),bridge.ADDRESS)
                except (BlockingIOError,ConnectionRefusedError,FileNotFoundError):
                    pass

    def stream(self,handler,user,run,kind):
        channel=(run,kind)
        with self.lock:
            self.check(user,run)
            if channel in self.channels:
                raise ValueError('Stream already open in another tab.')
            self.channels.add(channel)
        audio=reader=None
        try:
            handler.send_response(200)
            handler.send_header('Content-Type','application/octet-stream')
            handler.send_header('Cache-Control','no-store')
            handler.send_header('X-Accel-Buffering','no')
            handler.send_header('Connection','close')
            handler.end_headers()
            handler.close_connection=True
            if kind=='audio':
                audio=subprocess.Popen(['parec','-d','retro.monitor','--raw','--format=s16le',
                                        '--channels=2','--rate=48000','--latency-msec=25'],
                                       stdout=subprocess.PIPE)
            else:
                reader=Screen(os.environ['DISPLAY'],1280,720)
            while self.run==run:
                start=time.monotonic()
                if audio:
                    block=audio.stdout.read(3840)
                    if not block:
                        break
                else:
                    image=reader.image()
                    buf=io.BytesIO()
                    image.save(buf,'JPEG',quality=75)
                    block=struct.pack('>I',buf.tell())+buf.getvalue()
                if self.run!=run:
                    break
                handler.wfile.write(block)
                if not audio:
                    time.sleep(max(0,1/30-(time.monotonic()-start)))
        except OSError:
            pass
        finally:
            if reader:
                reader.close()
            if audio:
                audio.terminate()
                audio.wait()
            with self.lock:
                self.channels.discard(channel)

player=Browser()
