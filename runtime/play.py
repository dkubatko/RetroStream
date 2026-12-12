"""Launch a selected game with an isolated working directory for old PC titles."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from library import HOME, CONFIG

HERE = Path(__file__).parent

def run_pc(key, kind, source, entry=None):
    pad_options = []
    profile = HOME/'pc'/key
    profile.mkdir(parents=True, exist_ok=True)
    game = profile/'game'
    if entry and not game.exists():
        # Keep writes (including saves beside the executable) out of the library.
        if Path(source).is_relative_to('/media/library'):
            required=sum(p.stat().st_size for p in Path(source).rglob('*') if p.is_file())
            if shutil.disk_usage(profile).free-required<5*1024**3:
                raise OSError('Insufficient space for an isolated game copy.')
        stage = profile/'staging'
        shutil.copytree(source, stage, dirs_exist_ok=True, symlinks=True)
        stage.rename(game)
    cd = game/'cd'
    if kind == 'dos':
        if '"' in entry or '\n' in entry or '\r' in entry:
            raise ValueError('Invalid DOS command')
        cfg = profile/'dosbox.conf'
        cfg.write_text('[sdl]\nfullscreen=true\nfullresolution=1280x720\noutput=opengl\n[joystick]\njoysticktype=none\n')
        cmd = ['dosbox', '-conf', str(cfg), '-c', f'mount c "{(game/entry).parent}"']
        if cd.is_dir():
            cmd.extend(['-c', f'mount d "{cd}" -t cdrom'])
        cmd.extend(['-c', 'c:', '-c', f'"{Path(entry).name}"', '-c', 'exit'])
    else:
        prefix = profile/'wine'
        os.environ.update(WINEPREFIX=str(prefix), WINEARCH='win32',
                          WINEDLLOVERRIDES='mscoree,mshtml=', WINEDEBUG='-all',
                          LANG='ru_RU.UTF-8' if kind != 'demo' else 'C.UTF-8')
        if not (prefix/'system.reg').exists():
            subprocess.run(['wineboot','-i'], check=True)
        if cd.is_dir():
            drive = prefix/'dosdevices/d:'
            if not drive.exists():
                drive.symlink_to(cd)
            subprocess.run(['wine', 'reg','add',r'HKCU\Software\Wine\Drives',
                            '/v','d:', '/d','cdrom','/f'],check=True)
        if kind == 'demo':
            cmd = ['wine','winemine']
        else:
            if entry.lower() == "jul99.exe" and (cd/"resource2.res").is_file():
                import hugo
                hugo.configure(game)
                pad_options.append('--hugo')
            os.chdir((game/entry).parent)
            cmd = ['wine', str(game/entry)]
    pad = subprocess.Popen(['python3',str(HERE/'pad.py'),*pad_options])
    try:
        return subprocess.call(cmd)
    finally:
        pad.terminate()
        pad.wait()

def main(key):
    # Keep game audio on the monitor Sunshine actually records, including on resume.
    os.environ['PULSE_SINK'] = 'retro'
    kind, *args = json.loads((CONFIG/'catalog.json').read_text())[key]
    if (kind == "windows" and args[1].lower() == "jul99.exe"
            and not os.environ.get("RETRO_NATIVE_SCREEN")):
        import native_screen
        return native_screen.launch(key)
    listener = [sys.executable,str(HERE/'input_bridge.py'),'receive']
    if os.getenv('RETRO_NATIVE_SCREEN'):
        listener.append('--native')
    bridge = subprocess.Popen(listener)
    try:
        return start(kind,args,key)
    finally:
        bridge.terminate()
        bridge.wait()

def start(kind,args,key):
    if kind in ('windows','demo','dos'):
        return run_pc(key,kind,*args)
    core = Path('/usr/lib/x86_64-linux-gnu/libretro')/f'{kind}_libretro.so'
    if not core.exists():
        raise FileNotFoundError(core)
    return subprocess.call(['retroarch','-f','-L', str(core),args[0]])

if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
