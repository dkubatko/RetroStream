"""Small pixel landscapes for titles without user-supplied artwork."""
import math
import random
from PIL import Image, ImageDraw

def scene(theme):
    rng = random.Random(431)
    pick = rng.choice
    im = Image.new('RGB',(240,144))
    pen = ImageDraw.Draw(im)
    box, line, poly = pen.rectangle, pen.line, pen.polygon
    sky = {'cabin':('#29275b','#bb6684','#ffc49a'),
           'tree':('#0d304e','#28788c','#9ce2c3'),
           'flag':('#212d56','#516db7','#f9ad80')}[theme]
    for y in range(114):
        i = int(y>=58)
        p = (y-i*58)//4*4/58
        color = tuple(round(int(sky[i][a:a+2],16)*(1-p)+int(sky[i+1][a:a+2],16)*p) for a in (1,3,5))
        line((0,y,239,y),color)
    for _ in range(90):
        x,y = rng.randrange(240),rng.randrange(68)
        pen.point((x,y),pick(['#ffffff','#ffd3ba','#9b9ed8']))
        if rng.random()<.1:
            line((x-1,y,x+1,y),'#ffebcf')
            line((x,y-1,x,y+1),'#ffebcf')
    x = 178 if theme=='cabin' else 62
    pen.ellipse((x-15,19,x+15,49),'#ffebbd')
    for _ in range(13):
        x,y = rng.randrange(240),rng.randrange(40,80)
        line((x,y,x+rng.randrange(15,42),y),sky[1],2)
    snow = theme!='flag'
    for j,col in enumerate(('#615283','#373e72','#182747') if theme!='tree' else ('#417994','#285974','#12384b')):
        for x in range(-22,280,39):
            y=rng.randint(48,69)+j*18
            poly([(x-64,y+54),(x,y),(x+63,y+54)], col)
            poly([(x,y),(x+63,y+54),(x+20,y+38)],'#202e54' if j else '#514d78')
            if not j:
                poly([(x-18,y+15),(x,y),(x+17,y+15),(x+1,y+8),(x+5,y+16),(x-5,y+10)],'#a5bae1')
    def pine(x,y,h,base,ice):
        for j in range(4):
            w=max(1,round((.09+.044*j)*h))
            top=y-h+int(j*h*.20)
            b=top+int(h*.38)
            poly([(x-w,b),(x,top),(x+w,b)],base)
            if ice:
                poly([(x-w,b-2),(x,top),(x+w,b-2),(x,b-h//6)],ice)
                poly([(x,top+2),(x-w//2,b-2),(x,b-5)],'#c3defd')
    for x in range(0,245,5):
        pine(x,111,rng.randrange(10,37),'#152343',None)
    if snow:
        for y in range(104,144):
            line((0,y,239,y),'#839bda' if y>122 else '#c5defa')
        poly([(0,102),(50,113),(130,116),(240,96),(240,144),(0,144)],'#9fb5e7')
        for i in range(90):
            x,y=rng.randrange(240),rng.randrange(111,144)
            line((x,y,x+rng.randrange(1,9),y),pick(['#d7e4ff','#778dc9']))
    if theme=='cabin':
        for i in range(25):
            x,y=135+round(math.sin(i*.19)*6),53-2*i
            box((x,y,x+4+i//6,y+3),'#c48ba2')
        box((132,50,140,72),'#6f3647')
        box((131,49,141,52),'#fff0ea')
        box((79,81,157,110),'#45243a')
        poly([(77,83),(102,58),(127,83),(127,109),(77,109)],'#884049')
        for y in range(85,110,4):
            line((78,y,157,y),'#562b40')
        poly([(100,56),(140,56),(168,83),(126,83)],'#6683bb')
        poly([(67,84),(98,53),(142,53),(170,82),(127,80),(102,60),(73,86)],'#d7eaff')
        line((70,84,101,56,128,84,168,84),'#342036',4)
        line((66,83,99,51,143,51,170,80),'#fff7eb',3)
        box((95,87,107,109),'#2c223b')
        for x,y in [(82,90),(111,90),(133,89),(146,89),(97,70)]:
            box((x-1,y-1,x+8,y+10),'#422438')
            box((x,y,x+7,y+9),'#ff9852')
            box((x,y+4,x+7,y+9),'#ffdc83')
            line((x+3,y,x+3,y+10),'#6f3647')
            line((x,y+4,x+7,y+4),'#6f3647')
        for i in range(16):
            x=101+round(math.sin(i*.23)*15)
            line((x-i,110+2*i,x+i,110+2*i),'#fff1d9',2)
    elif theme=='tree':
        pine(120,111,89,'#113349','#307062')
        for j in range(4):
            y=49+j*17
            for x in range(112-j*4,129+j*4,6):
                dy=round(4*math.cos((x-120)/7))
                box((x,y+dy,x+2,y+dy+2),pick(['#ffd664','#ff596d','#fff5ce']))
        poly([(120,11),(123,20),(132,20),(125,26),(128,34),(120,29),(112,34),(115,26),(108,20),(117,20)],'#ffd461')
        for x,c in [(90,'#d94457'),(105,'#f59138'),(130,'#dd4353')]:
            box((x,99,x+13,111),c)
            line((x+6,99,x+6,111),'#ffe28c',3)
    else:
        for j in range(5):
            for i in range(-1,20):
                x,y=i*16-j*3,86+13*j
                box((x,y,x+15,y+12),'#59617b')
                box((x,y,x+13,y+10),'#b9c8de')
                line((x,y+10,x,y,x+13,y),'#e4eaff',2)
        for x in (70,168):
            pen.ellipse((x-10,87,x+10,107),'#101934')
            for a,b in ((13,0),(0,13),(9,9),(-9,9)):
                line((x-a,97-b,x+a,97+b),'#101934',3)
            box((x-5,91,x-2,94),'white')
        box((122,30,126,100),'#101934')
        poly([(123,30),(77,48),(123,66)],'#ff5c53')
        box((109,97,139,102),'#101934')
    if snow:
        for x,h in [(13,93),(43,57),(201,70),(233,116),(-1,120)]:
            pine(x,130,h,'#14203c','#506aa0')
        for _ in range(110):
            x,y=rng.randrange(240),rng.randrange(144)
            pen.point((x,y),'white')
    return im.resize((960,576),Image.Resampling.NEAREST)

if __name__=='__main__':
    from pathlib import Path
    for name in ('tree','flag','cabin'):
        scene(name).save(Path('/tmp')/(name+'.png'))
