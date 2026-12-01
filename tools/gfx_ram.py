# -*- coding: utf-8 -*-
r"""세이브 기기 고르기 «本体RAM / カートリッジRAM» 한글화 (2026-12-02, 하스피 스샷)
  출처 = S00B(풀린) = NBG2 256색 2×2 칸 그림(VDP2 칸 0xC00 부터, 칸 하나 = 4셀 × 64 B). 줄 1 칸 0xC38~0xC90(8 간격), 줄 2 0xCB8~0xD10,
  가운데 7번째 칸(0xC40/0xCC0)은 두 번 쓰이는 빈 칸이라 안 건드림. 글자 = 잉크 0x20 + 테두리 0xFF(8방향 + 오른쪽 아래) · 바탕 0xE1.
  «본체 RAM» / «카트리지 RAM» (Galmuri11-Bold, 원래 글자 덩어리 가운데)."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Bold.ttf'
R1 = [0xC38 + 8 * i for i in range(6)] + [0xC40] + [0xC68 + 8 * i for i in range(6)]     # 화면 칸 6~18(NBG2 지도 그대로)
R2 = [0xCB8 + 8 * i for i in range(6)] + [0xCC0] + [0xCE8 + 8 * i for i in range(6)]
INK, EDGE, BG = 0x20, 0xFF, 0xE1
TEXTS = ('본체 RAM', '카트리지 RAM')


def tile(d, chn):
    o = (chn - 0xC00) * 0x20; px = np.zeros((16, 16), np.uint8)
    for k in range(4): px[(k // 2) * 8:(k // 2) * 8 + 8, (k % 2) * 8:(k % 2) * 8 + 8] = np.frombuffer(bytes(d[o + k * 64:o + k * 64 + 64]), np.uint8).reshape(8, 8)
    return px


def put(d, chn, px):
    o = (chn - 0xC00) * 0x20
    for k in range(4): d[o + k * 64:o + k * 64 + 64] = px[(k // 2) * 8:(k // 2) * 8 + 8, (k % 2) * 8:(k % 2) * 8 + 8].tobytes()


def dil(m):
    p = np.pad(m, 1); r = p.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): r |= np.roll(np.roll(p, dy, 0), dx, 1)
    return r[1:-1, 1:-1]


def text_mask(t, font=FONT):
    f = ImageFont.truetype(font, 12)
    im = Image.new('1', (len(t) * 14 + 8, 20)); dr = ImageDraw.Draw(im); dr.fontmode = '1'; dr.text((2, 2), t, font=f, fill=1)
    a = np.asarray(im, bool); ys, xs = np.nonzero(a); return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def build(files):
    d = files.setdefault('S00B', bytearray(open(os.path.join(ROOT, 'work/unpack/S00B'), 'rb').read()))
    img = np.vstack([np.hstack([tile(d, c) for c in R1]), np.hstack([tile(d, c) for c in R2])])
    orig = img.copy()
    txt = np.isin(img, (INK, EDGE)); txt[:5] = False; txt[23:] = False
    inner = np.nonzero(img[6] == BG)[0]; txt[:, :inner.min()] = False; txt[:, inner.max() + 1:] = False   # 틀 안쪽만
    cols = np.nonzero(txt.any(0))[0]
    gaps = [i for i in range(1, len(cols)) if cols[i] - cols[i - 1] > 8]
    assert len(gaps) == 1, gaps
    segs = [(cols[0], cols[gaps[0] - 1]), (cols[gaps[0]], cols[-1])]
    img[txt] = BG
    segs = [(max(inner.min() + 1, 16), 95), (112, inner.max() - 1)]          # 가운데 공유 칸(96~111) 밖·틀 안 — 글자 덩어리 가운데는 원래 자리
    cen = [((a + b + 1) / 2) for a, b in [(cols[0], cols[gaps[0] - 1]), (cols[gaps[0]], cols[-1])]]
    for (a, b), t, cx in zip(segs, TEXTS, cen):
        for font in (FONT,):                                           # 두 낱말 같은 글꼴(타일 순서 고친 뒤 Bold 가 들어감)
            g = text_mask(t, font); th, tw = g.shape
            if tw + 3 <= b - a + 1: break
        else: raise ValueError(('칸 넘침', t, tw, b - a + 1))
        x = int(round(cx - tw / 2)); x = max(a + 1, min(b - 1 - tw, x)); y = 8
        F = np.zeros(img.shape, bool); F[y:y + th, x:x + tw] = g
        D = dil(F); Dk = np.zeros_like(D); Dk[1:, 1:] = D[:-1, :-1]; E = (D | Dk) & ~F
        assert not (E[:5].any() or E[23:].any()), t
        img[E] = EDGE; img[F] = INK
    assert (img[:, 96:112] == orig[:, 96:112]).all(), '두 번 쓰이는 가운데 칸을 건드림'
    for row, cs in ((0, R1), (1, R2)):
        for i, c in enumerate(cs):
            if i != 6: put(d, c, img[row * 16:row * 16 + 16, i * 16:i * 16 + 16])
    return orig, img


def preview(orig, img, path):
    pal = {0: (0, 0, 0), BG: (30, 30, 110), INK: (240, 240, 240), EDGE: (10, 10, 20)}
    def col(a): return np.array([[pal.get(v, (120, 120, 160)) for v in r] for r in a], np.uint8)
    im = np.vstack([col(orig), np.full((4, orig.shape[1], 3), 255, np.uint8), col(img)])
    Image.fromarray(im).resize((im.shape[1] * 4, im.shape[0] * 4), Image.NEAREST).save(path)
