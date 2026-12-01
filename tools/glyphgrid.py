# -*- coding: utf-8 -*-
r"""16x16 대사 글꼴(S000 4bpp 시트 + 1ST.BIN 0x6F688 표의 0x170~ 16x16 칸 번호) → 번호 붙은 글자판 png
  글자 번호 idx: 한 바이트 c(0x00~0xEF) = c, f4 xx = 0xF2+xx.  python tools/glyphgrid.py"""
import struct, os
import numpy as np
from PIL import Image, ImageDraw
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = open(os.path.join(R, 'work/disc1/1ST.BIN'), 'rb').read()
TAB = struct.unpack_from('>494H', ST, 0x6F688 + 0x170 * 2)
S = open(os.path.join(R, 'work/unpack/S000'), 'rb').read()


def cell(n):
    b = np.frombuffer(S[n * 32:n * 32 + 32], np.uint8)
    return np.stack([b >> 4, b & 15], 1).ravel().reshape(8, 8)


def glyph(i):
    c = TAB[i]; g = np.zeros((16, 16), np.uint8)
    for k, o in enumerate((0, 1, 64, 65)):
        if (c + o) * 32 + 32 <= len(S):
            g[(k // 2) * 8:(k // 2) * 8 + 8, (k % 2) * 8:(k % 2) * 8 + 8] = cell(c + o)
    return g


if __name__ == '__main__':
    os.makedirs(os.path.join(R, 'work/check'), exist_ok=True)
    per = 128
    for p in range(0, 494, per):
        n = min(per, 494 - p); rows = (n + 15) // 16; Z = 3
        im = Image.new('L', (16 * 26 * Z, rows * 30 * Z), 255); dr = ImageDraw.Draw(im)
        for k in range(n):
            i = p + k; g = glyph(i)
            lut = np.array([255, 255, 0] + [128] * 13, np.uint8); gi = Image.fromarray(lut[g]).resize((16 * Z, 16 * Z), Image.NEAREST)
            x = (k % 16) * 26 * Z; y = (k // 16) * 30 * Z
            im.paste(gi, (x + 4 * Z, y + 10 * Z))
            dr.text((x + 2, y + 2), '%03x' % i, fill=0)
        im.save(os.path.join(R, 'work/check/glyph16_%03x.png' % p))
