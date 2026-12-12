"""Persistent X11 reader for our local 24-bit Xvfb screens on Linux amd64."""
import ctypes as c
from PIL import Image

class XImage(c.Structure):
    _fields_=[('width',c.c_int),('height',c.c_int),('xoffset',c.c_int),
              ('format',c.c_int),('data',c.c_void_p),('byte_order',c.c_int),
              ('bitmap_unit',c.c_int),('bitmap_bit_order',c.c_int),
              ('bitmap_pad',c.c_int),('depth',c.c_int),('stride',c.c_int),
              ('bpp',c.c_int)]

class Screen:
    def __init__(self,display,width,height):
        self.size=(width,height)
        self.x=c.CDLL('libX11.so.6')
        self.x.XOpenDisplay.restype=c.c_void_p
        self.x.XDefaultRootWindow.restype=c.c_ulong
        self.x.XGetImage.restype=c.POINTER(XImage)
        self.display=c.c_void_p(self.x.XOpenDisplay(display.encode()))
        if not self.display:
            raise OSError('Cannot open display')
        self.root=c.c_ulong(self.x.XDefaultRootWindow(self.display))

    def pixels(self):
        w,h=self.size
        frame=self.x.XGetImage(self.display,self.root,0,0,w,h,c.c_ulong(-1),2)
        if not frame:
            raise OSError('Cannot capture display')
        try:
            im=frame.contents
            if (im.width,im.height,im.stride,im.bpp,im.byte_order)!=(w,h,w*4,32,0):
                raise OSError('Unexpected Xvfb format')
            return c.string_at(im.data,w*h*4)
        finally:
            self.x.XDestroyImage(frame)

    def image(self):
        return Image.frombytes('RGB',self.size,self.pixels(),'raw','BGRX')

    def close(self):
        if self.display:
            self.x.XCloseDisplay(self.display)
            self.display=None
