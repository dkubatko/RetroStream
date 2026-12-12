"""Keep Sunshine's virtual keyboard and mice grabbed and relay to the active game's X display."""
import ctypes as ct
import glob
import os
import select
import socket
import struct
import sys
import time
import evdev
from evdev import ecodes as E

ADDRESS = '\0retrostream.game'
PACKET = struct.Struct('iii')
DEVICES = {'libvirtualhid Keyboard': 2, 'libvirtualhid Mouse': 3,
           'libvirtualhid Mouse (Absolute)': 3}
BUTTONS = {E.BTN_LEFT: 1, E.BTN_RIGHT: 3, E.BTN_MIDDLE: 2,
           E.BTN_SIDE: 8, E.BTN_EXTRA: 9}

def relay(sunshine):
    # Match only virtual devices created after the supervisor started Sunshine.
    seen = set(os.getenv('PREVIOUS_EVENTS','').split())
    held = {}
    destination = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    destination.setblocking(False)
    until = time.monotonic() + 12
    try:
        while len(held) != len(DEVICES):
            if time.monotonic() > until:
                raise RuntimeError(f'Incomplete Sunshine input device set: {list(held)}')
            for path in set(glob.glob('/dev/input/event*')) - seen:
                try:
                    device = evdev.InputDevice(path)
                except OSError:
                    continue
                if (device.name not in held and device.info.vendor == 0x1209 and
                        DEVICES.get(device.name) == device.info.product):
                    device.grab()
                    held[device.name] = device
                else:
                    device.close()
            time.sleep(.04)
        print('Exclusive Sunshine virtual keyboard and mouse relay ready', flush=True)
        while True:
            for dev in select.select(list(held.values()), [], [])[0]:
                for event in dev.read():
                    if event.type not in (E.EV_KEY,E.EV_REL,E.EV_ABS):
                        continue
                    try:
                        destination.sendto(PACKET.pack(event.type,event.code,event.value), ADDRESS)
                    except (ConnectionRefusedError,FileNotFoundError,BlockingIOError):
                        pass  # no game running or closing
    finally:
        try:
            os.kill(sunshine,15)
        except ProcessLookupError:
            pass

class Input:
    def __init__(self,native):
        self.native = native
        self.width,self.height = (640,480) if native else (1280,720)
        self.x, self.y = self.width//2, self.height//2
        self.x11 = ct.CDLL('libX11.so.6')
        self.xt = ct.CDLL('libXtst.so.6')
        self.x11.XOpenDisplay.restype = ct.c_void_p
        self.display = ct.c_void_p(self.x11.XOpenDisplay(None))
        if not self.display:
            raise RuntimeError('Game display unavailable')

    def move(self):
        self.x = max(0,min(self.width-1,self.x))
        self.y = max(0,min(self.height-1,self.y))
        self.xt.XTestFakeMotionEvent(self.display,0,self.x,self.y,ct.c_ulong(0))

    def event(self,kind,code,value):
        d = self.display
        if kind == E.EV_KEY:
            if code in BUTTONS:
                self.xt.XTestFakeButtonEvent(d,BUTTONS[code],bool(value),ct.c_ulong(0))
            elif 0 < code < 248 and value in (0,1):
                # Xorg evdev key codes start eight positions above Linux codes.
                self.xt.XTestFakeKeyEvent(d,code+8,value,ct.c_ulong(0))
        elif kind == E.EV_REL and code in (E.REL_WHEEL,E.REL_HWHEEL):
            button = (4 if value>0 else 5) if code==E.REL_WHEEL else (7 if value>0 else 6)
            for _ in range(min(10,abs(value))):
                for down in (1,0):
                    self.xt.XTestFakeButtonEvent(d,button,down,ct.c_ulong(0))
        elif kind == E.EV_REL and code in (E.REL_X,E.REL_Y):
            if code == E.REL_X:
                self.x += value
            else:
                self.y += value
            self.move()
        elif kind == E.EV_ABS and code in (E.ABS_X,E.ABS_Y):
            if code == E.ABS_X:
                x = value*1279/65535
                self.x = round((x-160)/1.5 if self.native else x)
            else:
                self.y = round(value*(self.height-1)/65535)
            self.move()
        self.x11.XFlush(d)

def receive(native):
    target = Input(native)
    with socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as sock:
        sock.bind(ADDRESS)
        while True:
            packet=PACKET.unpack(sock.recv(PACKET.size))
            if packet == (E.EV_KEY,E.KEY_F10,1) and os.getenv("RETRO_TV_GAME"):
                open("/tmp/runtime/return-to-library","w").close()
            else:
                target.event(*packet)

if __name__ == '__main__':
    if sys.argv[1] == 'relay':
        relay(int(sys.argv[2]))
    else:
        receive('--native' in sys.argv)
