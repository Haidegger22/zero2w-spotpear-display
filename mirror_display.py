#!/usr/bin/env python3
"""fb0 -> fb1: numpy invert + bright pixels -> white"""
import numpy as np
import mmap, os, time
W, H = 480, 320

fd_src = os.open("/dev/fb0", os.O_RDONLY)
fd_dst = os.open("/dev/fb1", os.O_RDWR)
fs = mmap.mmap(fd_src, W*H*4, mmap.MAP_SHARED, mmap.PROT_READ)
fd = mmap.mmap(fd_dst, W*H*2, mmap.MAP_SHARED, mmap.PROT_READ|mmap.PROT_WRITE)

try:
    while True:
        src = np.frombuffer(fs, dtype=np.uint8).reshape(H, W, 4)
        b, g, r = src[:,:,0], src[:,:,1], src[:,:,2]
        
        # Invert
        r, g, b = 255-r, 255-g, 255-b
        
        # Bright pixels (cursor) -> white
        bright = (r > 180) | (g > 180) | (b > 180)
        r[bright] = 255
        g[bright] = 255
        b[bright] = 255
        
        # RGB565
        r5 = (r & 0xF8).astype(np.uint16)
        g6 = (g & 0xFC).astype(np.uint16)
        b5 = (b >> 3).astype(np.uint16)
        rgb565 = (r5 << 8) | (g6 << 3) | b5
        
        fd[:] = rgb565.tobytes()
except KeyboardInterrupt:
    pass
finally:
    fs.close(); fd.close()
    os.close(fd_src); os.close(fd_dst)
