"""Generate Moonlight tiles. Only opaque IDs are passed through Sunshine's shell."""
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

def cover(system, title, dest):
    image = Image.new('RGB', (600, 800), '#102238')
    draw = ImageDraw.Draw(image)
    accent = '#64dcaa' if system.lower() in ('windows','dos') else '#ff805d'
    def font(size):
        return ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', size)
    draw.rectangle((40, 48, 560, 58), fill=accent)
    draw.text((40, 85), system.upper(), font=font(36), fill=accent)
    for size in range(72, 17, -2):
        face, lines = font(size), ['']
        for word in title.split():
            test = (lines[-1] + ' ' + word).strip()
            if face.getlength(test) <= 515:
                lines[-1] = test
            else:
                lines.append(word)
        if max(map(face.getlength, lines)) <= 515 and len(lines)*size*1.25 < 430:
            break
    draw.multiline_text((40, 635), '\n'.join(lines), anchor='ld', font=face, spacing=8)
    draw.text((40, 705), 'RETROSTREAM', font=font(26), fill=accent)
    image.save(dest)

if __name__ == '__main__':
    apps, catalog = [], {}
    for system, title, *args in entries(Path('/games')):
        key = hashlib.sha256(json.dumps(args).encode()).hexdigest()[:20]
        catalog[key] = args
        art = CONFIG/f'{key}.png'
        cover(system, title, art)
        apps.append({'name': f'{title} ({system})', 'image-path': str(art),
                     'cmd': f'python3 /opt/retro/play.py {key}', 'auto-detach': False})
    (CONFIG/'apps.json').write_text(json.dumps({'env': {}, 'apps':apps}, ensure_ascii=False))
    (CONFIG/'catalog.json').write_text(json.dumps(catalog))
    print(f'{len(apps)} games indexed', flush=True)
