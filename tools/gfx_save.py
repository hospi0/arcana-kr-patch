# -*- coding: utf-8 -*-
r"""세이브 화면 그림 글자 한글화 (2026-12-02, 하스피 스샷 «ここにSAVEしますか?»·«SAVEしました»)
  출처 = S12E(풀린) 4bpp 스프라이트(VDP1 은행 7790/6790). 원본 꼴: 1px 획 글자(색 c, 머리말은 f) + 테두리 d(8방향 1px + 오른쪽 아래 1px).
  한글 = Galmuri11(1px 획) 같은 꼴. 글자만 지우고 틀(0x2880 의 f 테두리 상자)·화살표(0x2D60)는 원본 그대로.
  gfx_places.build() 가 부름 → kbuild 가 S12E.A 로 압축."""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf'
EDGE = 0xD


def text_mask(t):
    f = ImageFont.truetype(FONT, 12)
    im = Image.new('1', (len(t) * 14 + 8, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), t, font=f, fill=1)
    a = np.asarray(im, bool); ys, xs = np.nonzero(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def dil(m):
    p = np.pad(m, 1); r = p.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): r |= np.roll(np.roll(p, dy, 0), dx, 1)
    return r[1:-1, 1:-1]


def draw(px, t, cx, y0, ink, left=None):
    """한 줄: 가운데 cx(또는 왼쪽 left), 잉크 윗줄 y0"""
    g = text_mask(t); th, tw = g.shape; h, w = px.shape
    x = left if left is not None else int(round(cx - tw / 2))
    assert 1 <= x and x + tw + 2 <= w and y0 >= 1 and y0 + th + 2 <= h, ('칸 넘침', t, x, tw, w)
    F = np.zeros((h, w), bool); F[y0:y0 + th, x:x + tw] = g
    D = dil(F); Dk = np.zeros_like(D); Dk[1:, 1:] = D[:-1, :-1]
    E = (D | Dk) & ~F
    px[E & (px == 0)] = EDGE; px[E & (px != 0) & ~F] = EDGE; px[F] = ink


def img(d, a, w, h):
    b = np.frombuffer(bytes(d[a:a + w * h // 2]), np.uint8); return np.stack([b >> 4, b & 15], -1).reshape(h, w).copy()


def put(d, a, px):
    d[a:a + px.size // 2] = bytes((px[:, 0::2] << 4 | px[:, 1::2]).astype(np.uint8).ravel())


def build(files):
    d = files.setdefault('S12E', bytearray(open(os.path.join(ROOT, 'work/unpack/S12E'), 'rb').read()))
    res = []
    # 묻기 두 줄(144×16)
    for a, t in ((0x0, '여기에 저장할까요?'), (0x800, '여기에 덮어쓸까요?')):
        o = img(d, a, 144, 16); p = np.zeros_like(o); draw(p, t, 72, 3, 0xC); put(d, a, p); res.append((a, o, p))
    # 예 / 아니오(112×16) — 노란 커서 상자(48폭)가 왼쪽 0~48 에 겹침: 원본 글자 덩어리 가운데에
    o = img(d, 0x480, 112, 16); p = np.zeros_like(o)
    xs = np.nonzero(o.any(0))[0]; L = xs[xs < 56]; R = xs[xs >= 56]
    draw(p, '예', (L.min() + L.max() + 1) / 2, 3, 0xC); draw(p, '아니오', (R.min() + R.max() + 1) / 2, 3, 0xC)
    put(d, 0x480, p); res.append((0x480, o, p))
    # 저장했습니다(104×24 틀 상자) — 틀(f, 가장자리 3px)만 두고 안쪽 지움
    o = img(d, 0x2880, 104, 24); p = o.copy(); p[3:21, 2:102] = 0
    draw(p, '저장했습니다', 52, 7, 0xF); put(d, 0x2880, p); res.append((0x2880, o, p))
    # 안내 4줄(200×80): 머리말 노랑(f)·본문 c, 화살표(열 76~92)는 원본
    o = img(d, 0x2D60, 200, 80); p = np.zeros_like(o)
    for y0, y1 in ((8, 24), (47, 64)): p[y0:y1, 76:93] = o[y0:y1, 76:93]
    draw(p, '게임 계속', None, 11, 0xF, left=73 - text_mask('게임 계속').shape[1]); draw(p, '아무 버튼이나', None, 11, 0xC, left=95)
    draw(p, '눌러 주세요', None, 27, 0xC, left=95)
    draw(p, '게임 종료', None, 50, 0xF, left=73 - text_mask('게임 종료').shape[1]); draw(p, '그대로 전원을', None, 50, 0xC, left=95)
    draw(p, '꺼 주세요', None, 67, 0xC, left=95)
    put(d, 0x2D60, p); res.append((0x2D60, o, p))
    return res


def preview(res, path):
    pal = np.zeros((16, 3), np.uint8); pal[0xC] = (240, 240, 240); pal[0xF] = (250, 230, 60); pal[0xD] = (20, 20, 30)
    rows = []
    for a, o, p in res:
        h, w = o.shape; r = np.full((h + 4, 2 * 200 + 20, 3), (30, 30, 70), np.uint8)
        r[2:2 + h, 2:2 + w] = pal[o]; r[2:2 + h, 214:214 + w] = pal[p]
        r[2:2 + h, 2:2 + w][o == 0] = (30, 30, 70); r[2:2 + h, 214:214 + w][p == 0] = (30, 30, 70); rows.append(r)
    im = np.concatenate(rows); Image.fromarray(im).resize((im.shape[1] * 3, im.shape[0] * 3), Image.NEAREST).save(path)
