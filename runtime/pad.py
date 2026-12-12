"""Translate one Xbox controller into classic mouse and keyboard input inside Xvfb."""
from contextlib import closing
import glob
import sys
import select
import subprocess
import time
import evdev
from evdev import ecodes as e

BUTTONS = {e.BTN_SOUTH:'1', e.BTN_EAST:'3', e.BTN_NORTH:'space',
           e.BTN_WEST:'Escape', e.BTN_START:'Return', e.BTN_SELECT:'Escape'}
ARROWS = {e.ABS_HAT0X: ('Left','Right'), e.ABS_HAT0Y: ('Up','Down')}

def send(*args):
    subprocess.run(['xdotool',*map(str,args)], check=True)

def handle(pad):
    held = set()
    move = [0,0]
    pointer = [320,240]
    def button(name, down):
        if down == (name in held):
            return
        if down:
            held.add(name)
        else:
            held.remove(name)
        send(('mouse' if name.isdigit() else 'key') + ('down' if down else 'up'),name)
    try:
        while True:
            start = time.monotonic()
            if select.select([pad],[],[],0.016)[0]:
                for event in pad.read():
                    if event.type == e.EV_KEY and event.code in BUTTONS:
                        button(BUTTONS[event.code], bool(event.value))
                    if event.type != e.EV_ABS:
                        continue
                    if event.code in ARROWS:
                        a,b = ARROWS[event.code]
                        button(a,event.value<0)
                        button(b,event.value>0)
                    if event.code in (e.ABS_X,e.ABS_Y):
                        v = event.value/32768
                        move[event.code] = round(14*v*abs(v))
            if any(move):
                if '--hugo' in sys.argv:
                    for i, maximum in enumerate((639,479)):
                        pointer[i] = min(maximum,max(0,pointer[i]+move[i]))
                    send('mousemove',*pointer)
                else:
                    send('mousemove_relative','--',*move)
            time.sleep(max(0, 0.016 - (time.monotonic()-start)))
    finally:
        for key in list(held):
            button(key,False)

if __name__ == '__main__':
    while True:
        for path in glob.glob("/dev/input/event*"):
            try:
                with closing(evdev.InputDevice(path)) as pad:
                    caps = pad.capabilities()
                    if e.EV_ABS in caps and e.BTN_SOUTH in caps.get(e.EV_KEY,[]):
                        handle(pad)
            except OSError:
                continue
        time.sleep(.5)
