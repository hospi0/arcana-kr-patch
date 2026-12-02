# -*- coding: utf-8 -*-
r"""타이틀 «アルカナ・ストライクス» 붉은 글씨 → 하스피 제작 한글 로고 (2026-12-02)
  출처 = S132(풀린) 0x9000, 288×48 8bpp(VDP1 색 은행 0x3500 → CRAM 0x500, 팔레트는 영문 로고와 공유 → 안 바꿈)
  원본 = 잉크 상자 x13~273·y1~41 · 빨강→흰 그러데이션 + 오른쪽·아래 1~2px 어두운 그림자(255)
  한글 = my files/0b635a34-….png(알파 있음) → 잉크 상자 안에 비율 유지로 줄임 → 원본이 쓰는 색 중 가까운 색 · 그림자 (1,1)(2,1)(1,2)(2,2) = 255
  python tools/gfx_title.py          → work/gfx/title_preview.png (원본|한글, 4배, 어두운 바탕)
  python tools/gfx_title.py --write  → work/build/gfx/S132"""
import os, sys, struct, collections
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'my files', '0b635a34-142c-4aa8-ab36-0b2a68be714e.png')
FILE, OFF, W, H = 'S132', 0x9000, 288, 48
BOX = (13, 1, 273, 41)                 # 원본 잉크 상자(그림자 포함)
SHADOW = 255
CRAM = os.path.join(ROOT, 'work', 'mem', 'u1202title', 'CRAM.bin')    # 타이틀 스테이트(색 확인용)


def pal():
    c = open(CRAM, 'rb').read()
    e = [struct.unpack_from('<H', c, (0x500 + n) * 2)[0] for n in range(256)]
    return np.array([((x & 31) << 3, ((x >> 5) & 31) << 3, ((x >> 10) & 31) << 3) for x in e], float)


def make(orig):
    P = pal()
    used = sorted(set(orig) - {0})
    dark = {n for n in used if P[n].sum() < 3 * 90}
    cand = [n for n in used if n not in dark]                                # 잉크 색 후보 = 원본 글자가 쓰는 밝은 색
    u = Image.open(SRC).convert('RGBA'); a = np.array(u)
    ys, xs = np.where(a[..., 3] > 20); u = u.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    bw, bh = BOX[2] - BOX[0] + 1 - 2, BOX[3] - BOX[1] + 1 - 2                # 그림자 2px 자리
    s = min(bw / u.width, bh / u.height); tw, th = round(u.width * s), round(u.height * s)
    pm = np.array(u, float); pm[..., :3] *= pm[..., 3:4] / 255                # 알파 곱해 줄이기(가장자리 흰 번짐 없게)
    r = np.array(Image.fromarray(pm.astype(np.uint8)).resize((tw, th), Image.LANCZOS), float)
    al = np.array(u.getchannel('A').resize((tw, th), Image.LANCZOS), float)
    rgb = r[..., :3] / np.maximum(al[..., None], 1) * 255
    ink = al >= 110
    out = np.zeros((H, W), np.uint8)
    x0 = BOX[0] + (bw - tw) // 2; y0 = BOX[1] + (bh - th) // 2
    full = np.zeros((H, W), bool); full[y0:y0 + th, x0:x0 + tw] = ink
    sh = np.zeros_like(full)
    for dy, dx in ((1, 1), (2, 1), (1, 2), (2, 2)):
        sh[dy:, dx:] |= full[:-dy, :-dx]
    out[sh & ~full] = SHADOW
    C = P[cand]
    for y, x in zip(*np.where(ink)):
        d = ((C - rgb[y, x]) ** 2).sum(1); out[y0 + y, x0 + x] = cand[int(d.argmin())]
    assert not out[:, :BOX[0]].any() and not out[:, BOX[2] + 1:].any() and not out[:BOX[1]].any() and not out[BOX[3] + 1:].any(), '원본 상자 밖 화소'
    return out


def build(files):
    """빌더용(gfx_places.build 에서 부름): files[S132] 풀린 바이트에 한글 로고를 써 넣음"""
    d = files.setdefault(FILE, bytearray(open(os.path.join(ROOT, 'work', 'unpack', FILE), 'rb').read()))
    orig = bytes(open(os.path.join(ROOT, 'work', 'unpack', FILE), 'rb').read()[OFF:OFF + W * H])
    d[OFF:OFF + W * H] = make(list(orig)).tobytes()


def show(arr, P):
    img = np.zeros((H, W, 3), np.uint8); img[:] = (40, 40, 90)
    m = arr != 0; img[m] = P[arr[m]].astype(np.uint8)
    return img


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raw = bytearray(open(os.path.join(ROOT, 'work', 'unpack', FILE), 'rb').read())
    orig = np.frombuffer(bytes(raw[OFF:OFF + W * H]), np.uint8).reshape(H, W)
    new = make(orig.ravel().tolist())
    P = pal()
    sheet = np.concatenate([show(orig, P), np.full((6, W, 3), 0, np.uint8), show(new, P)], 0)
    p = os.path.join(ROOT, 'work', 'gfx', 'title_preview.png')
    Image.fromarray(sheet).resize((W * 4, sheet.shape[0] * 4), Image.NEAREST).save(p); print(p)
    if '--write' in sys.argv:
        raw[OFF:OFF + W * H] = new.tobytes()
        d = os.path.join(ROOT, 'work', 'build', 'gfx'); os.makedirs(d, exist_ok=True)
        open(os.path.join(d, FILE), 'wb').write(bytes(raw)); print('→', os.path.join(d, FILE))
