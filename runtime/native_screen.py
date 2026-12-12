"""Keep the game's pointer and window on a native 640x480 display."""
import os
import subprocess
import sys

def launch(key):
    import pygame
    from capture import Screen
    import time
    read, write = os.pipe()
    server = subprocess.Popen(['Xvfb', '-displayfd', str(write), '-screen', '0',
                               '800x600x24', '-nolisten', 'tcp', '-noreset'], pass_fds=(write,))
    os.close(write)
    children = [server]
    reader = None
    try:
        with os.fdopen(read) as fd:
            number = fd.readline().strip()
        if not number.isdigit():
            raise RuntimeError('Unable to start game screen')
        display = ':'+number
        env = dict(os.environ, DISPLAY=display, RETRO_NATIVE_SCREEN='yes')
        children.append(subprocess.Popen(['openbox'], env=env))
        pygame.display.init()
        screen = pygame.display.set_mode((1280,720), pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
        scaled = pygame.Surface((960,720),depth=32)
        proc = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__),'play.py'),key],env=env)
        children.append(proc)
        reader = Screen(display,640,480)
        deadline = time.monotonic()
        previous = None
        while proc.poll() is None:
            pygame.event.pump()
            frame = reader.pixels()
            if frame != previous:
                surface = pygame.image.frombuffer(frame,reader.size,'BGRA')
                surface.set_alpha(None)
                pygame.transform.scale(surface,scaled.get_size(),scaled)
                screen.blit(scaled,(160,0))
                pygame.display.flip()
                previous = frame
            deadline += 1/60
            now = time.monotonic()
            if now < deadline:
                time.sleep(deadline-now)
            else:
                deadline = now
        return proc.returncode
    finally:
        if reader:
            reader.close()
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
        pygame.display.quit()
