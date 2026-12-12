"""Process ownership for a single display shared by web and Moonlight."""
import fcntl
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
import library

LOCK=Path('/tmp/runtime/retro-display')
HERE=Path(__file__).parent

def claim(name):
    fd=LOCK.open('a+')
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        fd.close()
        raise ValueError('Tower is in use. Quit the other session first.')
    fd.truncate(0)
    fd.write(name)
    fd.flush()
    return fd

def owner():
    if not LOCK.exists():
        return ''
    with LOCK.open() as f:
        try:
            fcntl.flock(f,fcntl.LOCK_SH|fcntl.LOCK_NB)
            return ''
        except BlockingIOError:
            return f.read() or 'Busy'

def launch(key):
    game=library.read(library.META).get(key)
    if not game or game['hidden'] or not game['available']:
        raise ValueError('Game unavailable')
    library.change(key,last=int(time.time()))
    proc=subprocess.Popen([sys.executable,str(HERE/'play.py'),key],start_new_session=True)
    proc.profile=library.HOME/'pc'/key/'wine'
    return proc

def stop(proc):
    if not proc:
        return
    try:
        os.killpg(proc.pid,signal.SIGTERM)
        try:
            proc.wait(2)
        except subprocess.TimeoutExpired:
            pass
        time.sleep(.12)
        os.killpg(proc.pid,signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()

    if proc.profile.is_dir():
        try:
            subprocess.run(['wineserver','-k'],env=dict(os.environ,WINEPREFIX=str(proc.profile)),timeout=3)
        except (OSError,subprocess.TimeoutExpired):
            pass
