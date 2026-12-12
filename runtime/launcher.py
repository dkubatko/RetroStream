"""Couch launcher. Sunshine owns this process for the lifetime of a TV session."""
import os
os.environ['SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS']='1'
import pygame as pg
from pygame._sdl2 import controller
import signal
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path
import library
import session

INK='#0f1425'
WHITE='#f6f4f0'
GOLD='#ffce6d'
MUTE='#a3aec9'
EXIT=Path('/tmp/runtime/return-to-library')
HERE=Path(__file__).parent

@lru_cache(40)
def font(size):
    return pg.font.Font('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',size)

def text(x,y,s,size=22,color=WHITE,width=1100):
    f=font(size)
    s=str(s)
    if f.size(s)[0]>width:
        while s and f.size(s+'…')[0]>width:
            s=s[:-1]
        s+='…'
    screen.blit(f.render(s,True,color),(x,y))

@lru_cache(15)
def art(path,stamp):
    image=pg.image.load(path).convert()
    result=pg.Surface((356,214))
    result.fill(INK)
    rect=image.get_rect().fit(result.get_rect())
    result.blit(pg.transform.smoothscale(image,rect.size),rect)
    return result

def draw(games,index,mode,query,searching,notice,letter):
    screen.fill(INK)
    text(70,48,'RetroStream',36)
    text(915,61,'LB   /   RB     Change view',20,MUTE)
    text(70,130,mode,31,GOLD)
    text(70,181,('Search   '+query+'_' if searching else query or f'{len(games)} games'),21,MUTE)
    start=(index//3)*3
    for n,g in enumerate(games[start:start+3]):
        x=70+n*392
        chosen=n+start==index
        pg.draw.rect(screen,GOLD if chosen else '#222a42',(x-6,237,368,322),border_radius=14)
        pg.draw.rect(screen,'#192037',(x-2,241,360,314),border_radius=10)
        path=library.cover_path(g)
        try:
            screen.blit(art(str(path),path.stat().st_mtime),(x,244))
        except (OSError,pg.error):
            pass
        text(x+14,470,g['title'],23,WHITE,330)
        text(x+14,510,'   ·   '.join(filter(None,[g['system'],g.get('metadata',{}).get('year')])),18,MUTE,282)
        if g['favorite']:
            text(x+307,499,'★',31,GOLD)
    if not games:
        text(70,310,'No matching games',32)
        text(70,364,'Press B to reset your filters.',21,MUTE)
    if searching:
        notice=f'←   {letter}   →      A   Add       Y   Delete       X   Done       B   Clear'
    text(70,600,notice or 'A   Play       Y   Favorite       X   Search       B   Back',21,GOLD)
    text(70,644,'In game, press both sticks together or F10 to return here.',19,MUTE)
    text(1050,600,f'{index+1 if games else 0} / {len(games)}',20)
    pg.display.flip()

def shutdown(*unused):
    raise SystemExit

def main():
    global screen
    os.environ["RETRO_TV_GAME"]="1"
    signal.signal(signal.SIGTERM,shutdown)
    signal.signal(signal.SIGINT,shutdown)
    try:
        lease=session.claim('Moonlight')
    except ValueError:
        print('Browser session already active',flush=True)
        return 1
    bridge=game=None
    pg.display.init()
    pg.font.init()
    pg.joystick.init()
    controller.init()
    screen=pg.display.set_mode((1280,720),pg.NOFRAME)
    pg.mouse.set_visible(False)
    pads={}
    clock=pg.time.Clock()
    index=mode=0
    query=notice=''
    searching=False
    dirty=True
    refresh=0
    lastaxis=letter=0
    alphabet='ABCDEFGHIJKLMNOPQRSTUVWXYZ АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ0123456789'
    def listen():
        return subprocess.Popen([sys.executable,str(HERE/'input_bridge.py'),'receive'])
    try:
        bridge=listen()
        while True:
            now=time.monotonic()
            if game and (game.poll() is not None or EXIT.exists() or
                        any(j.attached() and j.get_button(pg.CONTROLLER_BUTTON_LEFTSTICK) and j.get_button(pg.CONTROLLER_BUTTON_RIGHTSTICK) for j in pads.values())):
                failed=game.poll() not in (None,0)
                session.stop(game)
                game=None
                EXIT.unlink(missing_ok=True)
                bridge=listen()
                pg.display.quit()
                pg.display.init()
                screen=pg.display.set_mode((1280,720),pg.NOFRAME)
                pg.mouse.set_visible(False)
                notice='Could not start this game.' if failed else ''
                dirty=True
                refresh=0
                pg.event.clear([pg.KEYDOWN,pg.CONTROLLERBUTTONDOWN])
            if not game and (dirty or now>=refresh):
                allgames=[g for g in library.games() if not g['hidden'] and g['available']]
                modes=['All games','Favorites','Recently played']+sorted({g['system'] for g in allgames})
                mode%=len(modes)
                games=[g for g in allgames if query.casefold() in g['title'].casefold()
                       and (mode==0 or mode==1 and g['favorite'] or mode==2 and g['last'] or g['system']==modes[mode])]
                games.sort(key=lambda g:-g['last'] if mode==2 else g['title'].casefold())
                index=min(index,max(0,len(games)-1))
                draw(games,index,modes[mode],query,searching,notice,alphabet[letter])
                refresh=now+2
                dirty=False
            for event in pg.event.get():
                if event.type==pg.QUIT:
                    return
                if event.type==pg.CONTROLLERDEVICEADDED:
                    j=controller.Controller(event.device_index)
                    pads[j.as_joystick().get_instance_id()]=j
                if event.type==pg.CONTROLLERDEVICEREMOVED:
                    pads.pop(event.instance_id,None)
                if game:
                    continue
                key=None
                if event.type==pg.KEYDOWN:
                    key=event.key
                    if searching and event.unicode.isprintable() and event.unicode:
                        query=(query+event.unicode)[:50]
                        index=0
                        dirty=True
                        continue
                if event.type==pg.CONTROLLERBUTTONDOWN:
                    key={0:pg.K_RETURN,1:pg.K_ESCAPE,2:pg.K_SLASH,3:pg.K_f,6:pg.K_RETURN,
                         9:pg.K_PAGEUP,10:pg.K_PAGEDOWN,11:pg.K_UP,12:pg.K_DOWN,13:pg.K_LEFT,14:pg.K_RIGHT}.get(event.button)
                if event.type==pg.CONTROLLERAXISMOTION and event.axis in (0,1) and abs(event.value)>20500 and now-lastaxis>.23:
                    key=((pg.K_LEFT,pg.K_RIGHT),(pg.K_UP,pg.K_DOWN))[event.axis][event.value>0]
                    lastaxis=now
                if event.type==pg.MOUSEBUTTONDOWN and event.button==1 and 237<=event.pos[1]<=559:
                    choice=(index//3)*3+(event.pos[0]-70)//392
                    if 0<=choice<len(games):
                        index=choice
                        key=pg.K_RETURN
                if key is None:
                    continue
                notice=''
                dirty=True
                if searching and key in (pg.K_LEFT,pg.K_RIGHT):
                    letter=(letter+(1 if key==pg.K_RIGHT else -1))%len(alphabet)
                    continue
                if searching and event.type==pg.CONTROLLERBUTTONDOWN:
                    if key==pg.K_RETURN:
                        query=(query+alphabet[letter])[:50]
                        index=0
                        continue
                    if key==pg.K_f:
                        key=pg.K_BACKSPACE
                if key in (pg.K_PAGEUP,pg.K_PAGEDOWN):
                    mode=(mode+(1 if key==pg.K_PAGEDOWN else -1))%len(modes)
                    index=0
                elif key==pg.K_ESCAPE:
                    if mode or searching or query:
                        mode=index=0
                        query=''
                        searching=False
                    else:
                        return
                elif key==pg.K_SLASH:
                    searching=not searching
                elif key==pg.K_BACKSPACE:
                    query=query[:-1]
                elif key==pg.K_RETURN and searching:
                    searching=False
                elif games:
                    n=len(games)
                    if key in (pg.K_LEFT,pg.K_RIGHT):
                        index=(index+(1 if key==pg.K_RIGHT else -1))%n
                    elif key in (pg.K_DOWN,pg.K_UP):
                        index=max(0,min(n-1,index+(3 if key==pg.K_DOWN else -3)))
                    elif key==pg.K_f:
                        library.change(games[index]['id'],favorite=not games[index]['favorite'])
                    elif key==pg.K_RETURN:
                        bridge.terminate()
                        bridge.wait()
                        bridge=None
                        EXIT.unlink(missing_ok=True)
                        screen.fill(INK)
                        text(80,315,'Starting '+games[index]['title']+'…',35,GOLD)
                        pg.display.flip()
                        pg.display.iconify()
                        try:
                            game=session.launch(games[index]['id'])
                        except ValueError as error:
                            bridge=listen()
                            notice=str(error)
                            screen=pg.display.set_mode((1280,720),pg.NOFRAME)
            clock.tick(30)
    finally:
        if bridge:
            bridge.terminate()
            bridge.wait()
        session.stop(game)
        pg.quit()
        lease.close()

if __name__=='__main__':
    sys.exit(main())
