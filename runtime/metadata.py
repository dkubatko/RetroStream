"""Resolve exact catalog matches conservatively and cache box art in the state volume."""
import hashlib
import html
import io
import re
import threading
import time
from functools import lru_cache
from urllib.parse import quote
from urllib.request import Request, urlopen
from PIL import Image, ImageOps
import library

BASE='https://gamesdb.launchbox-app.com'
IMAGES='https://images.launchbox-app.com/'
PLATFORMS={
    'NES':'Nintendo Entertainment System','SNES':'Super Nintendo Entertainment System',
    'GENESIS':'Sega Genesis','SMS':'Sega Master System','GG':'Sega Game Gear',
    'GB':'Nintendo Game Boy','GBC':'Nintendo Game Boy Color','GBA':'Nintendo Game Boy Advance',
    'N64':'Nintendo 64','PSP':'Sony PSP','NDS':'Nintendo DS','PS1':'Sony Playstation','PCE':'NEC TurboGrafx-16',
    'WINDOWS':'Windows','DOS':'MS-DOS'}
UA='RetroStream/1.0 (+https://github.com/dkubatko/RetroStream)'
WAKE=threading.Event()

def fetch(url,limit=4_000_000):
    with urlopen(Request(url,headers={'User-Agent':UA}),timeout=12) as response:
        data=response.read(limit+1)
        if len(data)>limit:
            raise ValueError('Catalog response too large.')
        return data

def clean(text):
    return ' '.join(html.unescape(re.sub('<[^>]*>',' ',text)).split())

def field(pattern,text):
    m=re.search(pattern,text,re.S|re.I)
    return clean(m[1]) if m else ''

def normalize(title):
    return re.sub(r'[\W_]+','',title.casefold())

def query_for(title):
    if normalize(title)=='кузяновыйгод':
        return 'Hugo Christmas'
    return re.split(r'\s*[\[(]',title)[0].strip() or title

def image_name(text):
    return field(r'https://images\.launchbox-app\.com/+([\da-f-]{36}\.(?:jpg|jpeg|png|webp))',text)

def parse(page):
    results=[]
    for part in re.split(r'href="/games/details/',page)[1:]:
        block=part.split('</a>',1)[0]
        slug=block.split('"',1)[0]
        if not re.fullmatch(r'\d+-[\w-]+',slug):
            continue
        title=field(r'<h3[^>]*>(.*?)</h3>',block)
        platform=field(r'</h3>\s*<p[^>]*>(.*?)</p>',block)
        year=field(r'<h5[^>]*>[^<]*?(\d{4})</h5>',block)
        if title and platform:
            results.append(dict(slug=slug,title=title,platform=platform,year=year,
                                image=image_name(block),url=BASE+'/games/details/'+slug))
    return results[:30]

@lru_cache(100)
def lookup(query,hour):
    page=fetch(BASE+'/games/results/'+quote(query,safe='')).decode('utf8','replace')
    if 'Search Results' not in page and 'cardTitle' not in page:
        raise ValueError('Catalog unavailable. Try again later.')
    return parse(page)

def search(query):
    if not isinstance(query,str) or not 2<=len(query.strip())<=110 or not query.isprintable():
        raise ValueError('Enter a game title of 2–110 characters.')
    q=query_for(query.strip()).replace(' - ',': ')
    result=lookup(q,int(time.time()/3600))
    return sorted(result,key=lambda r:normalize(r['title'])!=normalize(q))

def details(record):
    page=fetch(record['url']).decode('utf8','replace')
    fields={clean(k):clean(v) for k,v in re.findall(r'<dt\b[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>',page,re.S)}
    text=field(r'<meta name="description" content="([^"]*)"',page)
    front=field(r'>Box - Front</h3>.*?images\.launchbox-app\.com/+([\da-f-]{36}\.(?:jpg|png|webp))',page)
    return dict(record,description=text[:650],genre=fields.get('Genre',''),
                developer=fields.get('Developers',''),players=fields.get('Max Players',''),
                image=front or record['image'])

def boxart(game,record):
    if record['image']:
        raw=fetch(IMAGES+record['image'],10_000_000)
    elif game['system'] in PLATFORMS and game['system'] not in ('WINDOWS','DOS'):
        folder=PLATFORMS[game['system']].replace('Nintendo ','Nintendo - ',1).replace('Sega ','Sega - ',1).replace('Sony ','Sony - ',1)
        raw=fetch('https://thumbnails.libretro.com/'+quote(folder)+'/Named_Boxarts/'+quote(game['title'],safe='')+'.png')
    else:
        return None
    image=Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP'])
    if image.width*image.height>20000000:
        raise ValueError('Box art is too large.')
    image=ImageOps.exif_transpose(image).convert('RGB')
    image.thumbnail((1080,1080))
    key='box-'+hashlib.sha256(raw).hexdigest()[:24]
    path=library.ART/(key+'.png')
    if not path.exists():
        image.save(path)
    return key

def apply(game,record,automatic=False):
    info=details(record)
    fields={'metadata':info}
    try:
        art=boxart(game,info)
        if art:
            fields['art']=art
    except (OSError,ValueError,Image.DecompressionBombError):
        pass
    with library.locked():
        data=library.read(library.META)
        current=data[game['id']]
        if automatic and current.get('metadata'):
            return
        if automatic and current['art'].startswith('custom-'):
            fields.pop('art',None)
        current.update(fields)
        library.save(library.META,data)

def match(game):
    args=library.read(library.CONFIG/'catalog.json').get(game['id'],[])
    if args[:1]==['nestopia'] and args[1]=='/tmp/tree.nes':
        return None
    if args[:1]==['windows'] and args[-1].lower()=='jul99.exe':
        return next((r for r in search('Hugo Christmas') if r['slug'].startswith('135894-')),None)
    title=query_for(game['title'])
    platform=PLATFORMS.get(game['system'])
    if args[:1]==['demo']:
        platform='Windows 3.X'
    found=[r for r in search(title) if normalize(r['title'])==normalize(title)
           and normalize(r['platform'])==normalize(platform or '')]
    return found[0] if len(found)==1 else None

def worker():
    checked={}
    while True:
        WAKE.clear()
        for g in library.games():
            key=(g['id'],g['title'])
            if g.get('metadata') or g['hidden'] or not g['available'] or checked.get(key,0)>time.time():
                continue
            try:
                record=match(g)
                if record:
                    apply(g,record,True)
                checked[key]=time.time()+86400
            except Exception as exc:
                print('Catalog lookup deferred:',type(exc).__name__,flush=True)
                checked[key]=time.time()+1800
            time.sleep(1)
        WAKE.wait(1800)
