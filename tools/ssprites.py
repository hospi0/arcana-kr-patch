# -*- coding: utf-8 -*-
r"""S*.A(풀린 work/unpack/S???) 안 스프라이트 기록 읽기 (2026-12-01, 장소 이름 그림 글자 «ティタンの門»·«アグア» 출처)
  파일 = 8bpp 그림 이어 붙임 + 뒤쪽 10 B 기록: x s16 · y s16 · 0x1000(색/모드?) · 그림 위치÷8 u16 · 크기 u16(폭/8<<8|높이)
  python tools/ssprites.py → work/gfx/ss_<파일>.png(그림마다 번호·위치·크기, 회색조) + 목록 출력"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)


def records(d):
    out = {}
    for i in range(0, len(d) - 9):
        x, y, m, a, s = struct.unpack_from('>hhHHH', d, i)
        if m != 0x1000: continue
        w, h = (s >> 8) * 8, s & 0xFF
        if not (8 <= w <= 256 and 4 <= h <= 128) or a * 8 + w * h > len(d) or a * 8 >= i: continue
        out[(a, s)] = (i, x, y, w, h)
    return out


def sheet(name):
    d = open(os.path.join(ROOT, 'work/unpack', name), 'rb').read()
    R = records(d)
    if not R: return None
    ims = []
    for (a, s), (i, x, y, w, h) in sorted(R.items()):
        px = np.frombuffer(d[a * 8:a * 8 + w * h], np.uint8).reshape(h, w)
        g = np.where(px == 0, 0, 60 + (px.astype(int) * 3) % 196).astype(np.uint8)
        ims.append(('%s %X %dx%d' % (name, a * 8, w, h), g))
    W = max(g.shape[1] for _, g in ims) + 10; H = sum(g.shape[0] + 12 for _, g in ims)
    can = Image.new('L', (max(W, 140), H), 30); dr = ImageDraw.Draw(can); yy = 0
    for lab, g in ims:
        dr.text((2, yy), lab, fill=255); can.paste(Image.fromarray(g), (2, yy + 11)); yy += g.shape[0] + 12
    can = can.resize((can.width * 2, can.height * 2), Image.NEAREST)
    can.save(os.path.join(ROOT, 'work/gfx', 'ss_%s.png' % name)); return len(ims)


if __name__ == '__main__':
    for f in sorted(os.listdir(os.path.join(ROOT, 'work/unpack'))):
        if f.startswith('S1'):
            n = sheet(f)
            if n: print(f, n)
