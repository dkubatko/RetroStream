"""Build the shared catalog and publish one Moonlight launcher."""
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HOME = Path.home()
CONFIG = HOME / '.config/sunshine'
SYSTEMS = {
    'nes': ('nestopia', 'nes'),
    'snes': ('snes9x', 'sfc smc'),
    'genesis': ('genesis_plus_gx', 'md gen bin'),
    'sms': ('genesis_plus_gx', 'sms'),
    'gg': ('genesis_plus_gx', 'gg'),
    'gb': ('gambatte', 'gb'),
    'gbc': ('gambatte', 'gbc'),
    'gba': ('mgba', 'gba'),
    'nds': ('desmume', 'nds'),
    'ps1': ('mednafen_psx', 'cue m3u pbp'),
    'pce': ('mednafen_pce_fast', 'pce cue'),
}

def entries(root):
    yield 'NES', 'Christmas Tree', 'nestopia', '/tmp/tree.nes'
    yield 'Windows', 'Minesweeper', 'demo', 'winemine'
    for system, (core, extensions) in SYSTEMS.items():
        for path in sorted((root/system).glob('*')):
            if path.is_file() and path.suffix.lower()[1:] in extensions.split():
                yield system.upper(), path.stem, core, str(path)
    if root==UPLOAD:
        for ident,(system,title,filename) in read(PORTABLE).items():
            path=Path(filename)
            base=Path('/media/library')/ident
            if path.is_file() and path.resolve().is_relative_to(base) and not base.is_symlink():
                if system in SYSTEMS:
                    yield system.upper(),title,SYSTEMS[system][0],str(path)
                elif system in ('windows','dos'):
                    yield system.upper(),title,system,str(base),str(path.relative_to(base))
    for system in ('windows', 'dos'):
        for spec in sorted((root/system).glob('*/launch.txt')):
            try:
                name = spec.read_text(encoding='utf-8-sig').strip()
                path = (spec.parent/name).resolve()
                if (not path.is_relative_to(spec.parent.resolve()) or
                    not path.is_relative_to(root.resolve()) or not path.is_file() or
                    path.suffix.lower() not in ('.exe', '.com', '.bat')):
                    raise ValueError('invalid game path')
                if system == 'windows' and path.suffix.lower() != '.exe':
                    raise ValueError('Windows requires an EXE')
                yield system.upper(), spec.parent.name, system, str(spec.parent), str(path.relative_to(spec.parent))
            except (ValueError, OSError) as error:
                print(f'Skipping {spec} ({error})', flush=True)

from contextlib import contextmanager
import fcntl


from art import scene

UPLOAD = HOME/'imports'
PORTABLE = CONFIG/'portable.json'
META = CONFIG/'library.json'
LOCK = CONFIG/'library.lock'
ART = CONFIG/'covers'

@contextmanager
def locked():
    CONFIG.mkdir(parents=True,exist_ok=True)
    with LOCK.open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX)
        yield

def save(path,data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False))
    tmp.replace(path)

def read(path):
    return json.loads(path.read_text()) if path.is_file() else {}

def games():
    return list(read(META).values())

def change(key,**fields):
    with locked():
        data=read(META)
        if key not in data:
            raise ValueError('Game not found')
        data[key].update(fields)
        save(META,data)

def cover_path(game):
    return ART/(game['art']+'.png')

def scan():
    with locked():
        ART.mkdir(exist_ok=True)
        for name in ('cabin','tree','flag'):
            scene(name).save(ART/(name+'.png'))
        prefs=read(META)
        catalog={}
        for root in (Path('/games'),UPLOAD):
            for system,title,*args in entries(root):
                key=hashlib.sha256(json.dumps(args).encode()).hexdigest()[:20]
                catalog[key]=args
                if args[0]=='nestopia' and args[1]=='/tmp/tree.nes':
                    art='tree'
                elif args[0]=='demo':
                    art='flag'
                elif args[0]=='windows' and args[2].lower()=='jul99.exe':
                    art='cabin'
                else:
                    art=key
                    if not (ART/(key+'.png')).exists():
                        tile=Image.new('RGB',(960,576),'#182949')
                        pen=ImageDraw.Draw(tile)
                        for i in range(16):
                            pen.rectangle((0,i*36,960,i*36+17),'#1f365a')
                        pen.text((480,288),system,anchor='mm',fill='#f4cc75',
                                 font=ImageFont.truetype('DejaVuSans-Bold.ttf',114))
                        tile.save(ART/(key+'.png'))
                game=prefs.setdefault(key,dict(id=key,title=title,system=system.upper(),
                    favorite=False,hidden=False,last=0,art=art))
                game['available']=True
                game['nativePointer']=args[0]=='demo'
        for key,game in prefs.items():
            game['available']=key in catalog
        save(CONFIG/'catalog.json',catalog)
        save(META,prefs)
        return len(catalog)

if __name__=='__main__':
    count=scan()
    tile=Image.new('RGB',(600,800),'#11162a')
    tile.paste(scene('cabin').crop((180,0,780,576)),(0,0))
    draw=ImageDraw.Draw(tile)
    for y,line,size,color in [(646,'RetroStream',68,'#fff4dc'),(730,'G A M E   L I B R A R Y',26,'#ffd36d')]:
        draw.text((300,y),line,font=ImageFont.truetype('DejaVuSans-Bold.ttf',size),anchor='mm',fill=color)
    path=CONFIG/'launcher.png'
    tile.save(path)
    save(CONFIG/'apps.json',{'env':{},'apps':[{
        'name':'RetroStream','image-path':str(path),
        'cmd':'python3 /opt/retro/launcher.py','auto-detach':False}]})
    print(f'{count} games indexed',flush=True)
