# -*- coding: utf-8 -*-
r"""탑 번인(가이드) 메뉴 «次の目的地 / 戦闘のルール / カードの説明 / なんでもない» 그림 한글화 (2026-12-02, 하스피 state1 → work/mem/u1202m0)
  출처 = S133(풀린) 0x400, 88×64 4bpp(VDP1 은행 6080) · 줄 16화소 4줄
  원본: 글자 c(흰) · 테두리(8방향 1px + 오른쪽 아래 1px) 색이 줄 안 행 띠로 e(0~5행) → d(6~9) → f(10~)
  python tools/gfx_menu.py   → work/gfx/menu_preview.png (원본|한글, 6배, 실제 색)"""
import os, sys, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FILE, OFF, W, H = 'S133', 0x400, 88, 64
LINES = ['다음 목적지', '전투 룰', '카드 설명', '아무것도 아냐']      # 번역자 표기 «룰»(A0_0099F «어떤 룰에 대해»)
FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf'
FONT_N = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Condensed.ttf'
INK = 0xC


def text(t):
    for fp in (FONT, FONT_N):
        f = ImageFont.truetype(fp, 12)
        im = Image.new('1', (120, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), t, font=f, fill=1)
        a = np.asarray(im, bool); ys, xs = np.nonzero(a); g = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        if g.shape[1] <= W - 3: return g
    raise ValueError(('폭 넘침', t, g.shape))


def dil(F):
    D = F.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            D |= np.roll(np.roll(F, dy, 0), dx, 1)
    return D


def make(orig):
    out = np.zeros((H, W), np.uint8)
    for k, t in enumerate(LINES):
        g = text(t); th, tw = g.shape
        F = np.zeros((16, W), bool); y = 2 + max(0, (11 - th) // 2); F[y:y + th, 1:1 + tw] = g
        D = dil(F); Dk = np.zeros_like(D); Dk[1:, 1:] = D[:-1, :-1]; E = (D | Dk) & ~F
        blk = np.zeros((16, W), np.uint8)
        for yy in range(16):
            blk[yy][E[yy]] = 0xE if yy <= 5 else 0xD if yy <= 9 else 0xF
        blk[F] = INK
        out[16 * k:16 * k + 16] = blk
    return out


def build(files):
    d = files.setdefault(FILE, bytearray(open(os.path.join(ROOT, 'work', 'unpack', FILE), 'rb').read()))
    b = np.frombuffer(bytes(d[OFF:OFF + W * H // 2]), np.uint8)
    new = make(np.stack([b >> 4, b & 15], -1).reshape(H, W))
    d[OFF:OFF + W * H // 2] = bytes((new[:, 0::2] << 4 | new[:, 1::2]).astype(np.uint8).ravel())


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raw = open(os.path.join(ROOT, 'work', 'unpack', FILE), 'rb').read()
    b = np.frombuffer(raw[OFF:OFF + W * H // 2], np.uint8); orig = np.stack([b >> 4, b & 15], -1).reshape(H, W)
    new = make(orig)
    c = open(os.path.join(ROOT, 'work', 'mem', 'u1202m0', 'CRAM.bin'), 'rb').read()
    P = np.array([(30, 30, 60)] + [(((e & 31) << 3), ((e >> 5) & 31) << 3, ((e >> 10) & 31) << 3) for e in
                  (struct.unpack_from('<H', c, (0x080 | n) * 2)[0] for n in range(1, 16))], np.uint8)
    sheet = np.concatenate([P[orig], np.full((H, 6, 3), 90, np.uint8), P[new]], 1)
    p = os.path.join(ROOT, 'work', 'gfx', 'menu_preview.png')
    Image.fromarray(sheet).resize((sheet.shape[1] * 6, H * 6), Image.NEAREST).save(p); print(p)
