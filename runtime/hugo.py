"""Install the Russian Jul99 CD settings in this game's writable copy."""
import os
import shutil
import subprocess

def configure(game):
    shutil.copyfile('/opt/ddraw.dll', game/'ddraw.dll')
    os.environ['WINEDLLOVERRIDES'] += ';ddraw=n,b'
    subprocess.run(["xdotool","mousemove","320","240"], check=True)
    (game/'ddraw.ini').write_text("""[ddraw]
width=640
height=480
posX=0
posY=0
fullscreen=false
windowed=true
maintas=false
border=false
adjmouse=true
renderer=gdi
maxgameticks=60
singlecpu=true
limiter_type=4
savesettings=0
""")
    (game/'cd/.windows-label').write_text('HUGO-New Year\n')
    (game/'filesystem.cnf').write_text(
        '2 = .;\r\n3 = resource1.res;\r\n10 = D:\\resource2.res;\r\n11 = D:\\.;\r\n#This Is The End\r\n')
    path = subprocess.check_output(['winepath','-w',str(game)], text=True).strip()
    for name, value in [('CDpath', 'D:\\'), ('path', path)]:
        subprocess.run(['wine','reg','add',r'HKLM\Software\ITE\Jul99',
                        '/v',name,'/d',value,'/f'],check=True)
