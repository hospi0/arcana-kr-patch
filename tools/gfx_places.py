# -*- coding: utf-8 -*-
r"""장소 이름 그림 글자 한글화 (2026-12-01, 실기 «ティタンの門»·«アグア» — S106·S119~S11F 풀린 파일 안 8bpp 스프라이트)
  원본 색: 0 투명 · 6 흰 글자 · 0x3F 테두리(왼·위 1px, 오른·아래 2px = 1px 팽창 ∪ 그것을 (1,1) 민 것) · 0xFE(그림자 코드)는 안 씀
  한글: 나눔고딕 ExtraBold 1비트(8배로 그려 줄임 → 문턱) · 흰 글자 높이 = 원본 흰 글자 높이 · 넓으면 가로만 좁힘 · 원본 칸 밖 화소 0
  python tools/gfx_places.py            → work/gfx/places_preview.png (원본|한글, 4배)
  python tools/gfx_places.py --write    → work/build/gfx/S???(풀린) — 빌더가 압축해 넣음"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothicExtraBold.ttf'
FILL, EDGE = 6, 0x3F

# (파일, 위치, 폭, 높이, 한글) — 번역자 표기(X000) 우선, 없는 8개는 내 번역(라크스·벤토·카롤·성수궁·관월궁·태양궁·천칭궁·티탄의 문)
PLACES = [
    ('S106', 0x500, 48, 16, '솔'), ('S106', 0xA00, 48, 24, '아구아'), ('S106', 0x1180, 48, 24, '그랑'),
    ('S106', 0x1880, 48, 16, '에어'), ('S106', 0x1D80, 48, 16, '프레이'), ('S106', 0x2380, 48, 24, '기어'), ('S106', 0x2A00, 48, 16, '인'),
    ('S119', 0x1A40, 48, 16, '테르마'), ('S119', 0x1D40, 48, 16, '라크스'), ('S119', 0x2040, 88, 24, '암보스 동굴'),
    ('S119', 0x2880, 64, 24, '물의 신전'), ('S119', 0x2E80, 88, 24, '프로마 정원'), ('S119', 0x36C0, 56, 24, '라크스'),
    ('S119', 0x3C00, 112, 32, '암보스 동굴'), ('S119', 0x4A00, 80, 24, '물의 신전'), ('S119', 0x5180, 112, 24, '프로마 정원'),
    ('S119', 0x5C00, 56, 24, '테르마'),
    ('S11A', 0x0, 48, 16, '소일'), ('S11A', 0x580, 48, 16, '페트라'), ('S11A', 0x1AC0, 64, 24, '페트라'),
    ('S11A', 0x2540, 88, 24, '아틀라스 탄광'), ('S11A', 0x2D80, 104, 24, '시구르즈 투기장'), ('S11A', 0x3740, 72, 24, '테레노 사원'),
    ('S11A', 0x3E00, 56, 24, '소일'), ('S11A', 0x4340, 112, 24, '아틀라스 탄광'), ('S11A', 0x4DC0, 136, 24, '시구르즈 투기장'),
    ('S11A', 0x5A80, 96, 24, '테레노 사원'),
    ('S11B', 0x0, 64, 24, '글로브'), ('S11B', 0x1CC0, 56, 16, '벤토'), ('S11B', 0x2040, 96, 24, '비토르의 나무'),
    ('S11B', 0x2940, 64, 24, '죽음의 수해'), ('S11B', 0x2F40, 88, 16, '아이레의 거목'), ('S11B', 0x34C0, 80, 24, '글로브'),
    ('S11B', 0x3C40, 72, 24, '벤토'), ('S11B', 0x4300, 128, 24, '비토르의 나무'), ('S11B', 0x4F00, 80, 24, '죽음의 수해'),
    ('S11B', 0x5680, 112, 24, '아이레의 거목'),
    ('S11C', 0x0, 48, 16, '카롤'), ('S11C', 0x600, 56, 24, '이그니스'), ('S11C', 0xDC0, 72, 24, '리그라 궁전'),
    ('S11C', 0x1780, 96, 24, '클리어드 사막'), ('S11C', 0x30C0, 96, 24, '불꽃의 피라미드'), ('S11C', 0x39C0, 56, 24, '카롤'),
    ('S11C', 0x3F00, 72, 24, '이그니스'), ('S11C', 0x45C0, 96, 24, '리그라 궁전'), ('S11C', 0x4EC0, 128, 24, '클리어드 사막'),
    ('S11C', 0x5AC0, 128, 24, '불꽃의 피라미드'),
    ('S11D', 0x0, 56, 24, '글룸'), ('S11D', 0x840, 72, 24, '기어 타워'), ('S11D', 0x2900, 80, 24, '글룸'), ('S11D', 0x3080, 88, 24, '기어 타워'),
    ('S11E', 0x2040, 48, 16, '얀'), ('S11E', 0x2340, 48, 24, '어둠의 성'), ('S11E', 0x27C0, 64, 24, '어둠의 성'), ('S11E', 0x2DC0, 64, 24, '얀'),
    ('S11F', 0x300, 48, 16, '성수궁'), ('S11F', 0x800, 48, 16, '관월궁'), ('S11F', 0xE00, 48, 16, '태양궁'),
    ('S11F', 0x1380, 48, 16, '천칭궁'), ('S11F', 0x1980, 48, 16, '우르키'), ('S11F', 0x1F80, 72, 24, '메타의 영역'),
    ('S11F', 0x2E00, 64, 24, '성수궁'), ('S11F', 0x3400, 64, 24, '관월궁'), ('S11F', 0x3A00, 56, 24, '태양궁'),
    ('S11F', 0x3F40, 64, 24, '천칭궁'), ('S11F', 0x4540, 64, 24, '우르키'), ('S11F', 0x4B40, 96, 24, '메타의 영역'),
    ('S11F', 0x55C0, 88, 24, '티탄의 문'), ('S11F', 0x5E00, 112, 24, '티탄의 문'),
]


def dil(m):
    p = np.pad(m, 1); r = p.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): r |= np.roll(np.roll(p, dy, 0), dx, 1)
    return r[1:-1, 1:-1]


def render(text, ink_h):
    """흰 글자 1비트 원판(8배): 글 전체 잉크 높이 = ink_h"""
    S = 8; f = ImageFont.truetype(FONT, 100); bb = f.getbbox(text); size = int(100 * ink_h * S / (bb[3] - bb[1]))
    f = ImageFont.truetype(FONT, size); bb = f.getbbox(text)
    im = Image.new('L', (bb[2] - bb[0] + 4 * S, bb[3] - bb[1] + 4 * S)); ImageDraw.Draw(im).text((2 * S - bb[0], 2 * S - bb[1]), text, font=f, fill=255)
    a = np.asarray(im, np.float32) / 255
    ys, xs = np.nonzero(a > 0.3); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return a, S


PIXFONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Bold.ttf'


def pixel_text(text):
    f = ImageFont.truetype(PIXFONT, 12)
    im = Image.new('1', (len(text) * 14 + 8, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), text, font=f, fill=1)
    a = np.asarray(im, bool); ys, xs = np.nonzero(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def make(orig, w, h, text):
    """원본에서 글자색(줄별)·테두리 색·그림자 두께를 재서 같은 꼴로"""
    import collections
    nz = orig != 0
    fillm = nz & (orig != EDGE) & (orig != 0xFE)
    edge_idx = collections.Counter(orig[nz & ~fillm].tolist()).most_common(1)[0][0]
    ys, xs = np.nonzero(fillm); top, bot = ys.min(), ys.max()
    fh = bot - top + 1; cy = (top + bot + 1) / 2; cx = (xs.min() + xs.max() + 1) / 2
    rowcol = []
    for y in range(top, bot + 1):
        c = collections.Counter(orig[y][fillm[y]].tolist()).most_common(1)
        rowcol.append(c[0][0] if c else rowcol[-1])
    nys, nxs = np.nonzero(nz)
    sh = int(max(1, min(3, (nxs.max() - xs.max()) - 1)))                # 오른·아래 그림자 두께(작은 판 1, 큰 판 2)
    ink_h = min(fh, h - 2 - sh); room = w - 2 - sh
    if ink_h <= 13:                                                     # 작은 판: 갈무리11 Bold 도트 글꼴 원래 크기(줄이면 받침 글자가 뭉개짐 «솔»)
        g = pixel_text(text)
        if g.shape[1] > room: g = np.asarray(Image.fromarray(g.astype(np.uint8) * 255).resize((room, g.shape[0]), Image.NEAREST)) > 127
        th, tw = g.shape
    else:
        a, S = render(text, ink_h)
        tw = int(round(a.shape[1] / S)); th = ink_h
        if tw * 0.8 > room:                                             # 가로 압축은 80% 까지, 더 넓으면 높이를 낮춤(«틀» 획 뭉침)
            th = max(10, int(ink_h * room / (tw * 0.8))); tw = int(round(tw * th / ink_h))
        tw = min(tw, room)
        g = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).resize((tw, th), Image.LANCZOS), np.float32) / 255 > 0.45
    F = np.zeros((h, w), bool)
    x0 = int(round(cx - tw / 2)); x0 = max(1, min(w - 1 - sh - tw, x0))
    y0 = int(round(cy - th / 2)); y0 = max(1, min(h - 1 - sh - th, y0))
    F[y0:y0 + th, x0:x0 + tw] = g
    D = dil(F); E = D.copy()
    for k in range(1, sh + 1):
        Dk = np.zeros_like(D); Dk[k:, k:] = D[:-k, :-k]; E |= Dk
    E &= ~F
    out = np.zeros((h, w), np.uint8); out[E] = edge_idx
    for y in range(y0, y0 + th):                                        # 줄별 글자색(원본 글자 높이에 비례)
        r = int(round((y - y0) * (len(rowcol) - 1) / max(1, th - 1)))
        out[y][F[y]] = rowcol[r]
    return out


# 이름 입력판 決定·戻る·やめる (12-02, 하스피 스샷 «결정 돌아가기 그만두기») — S138 풀린 0xF40 48×48 4bpp(VDP1 은행 4300)
#   원본: 줄마다 16행, 글자색 = 글자 높이 3띠(1 → 6/a → 8/9) · 테두리·그림자 = f(8방향 1px + 오른쪽 아래 1px)
NAMEBOARD = ('S138', 0xF40, 48, 48)
NB_ROWS = [(0, ['결', '정'], (1, 6, 8)), (16, ['돌아가기'], (1, 0xA, 9)), (32, ['그만두기'], (1, 0xA, 9))]
NB_EDGE = 0xF
NB_FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf'      # 원본 가나처럼 1px 획(Bold 는 뭉툭)


NB_FONT4 = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Condensed.ttf'   # 12-02 실기 «돌아가기 그만두기 잘림»: Galmuri11 4자 = 46폭(+테두리 → 48 넘침) → 좁은 꼴 + 글자 사이 2px


def nb_text(text):
    if len(text) >= 4:
        f = ImageFont.truetype(NB_FONT4, 12); parts = []
        for ch in text:
            im = Image.new('1', (20, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), ch, font=f, fill=1)
            a = np.asarray(im, bool); xs = np.nonzero(a.any(0))[0]; parts.append(a[:, xs.min():xs.max() + 1])
        gap = np.zeros((20, 2), bool)
        a = np.concatenate(sum([[p, gap] for p in parts], [])[:-1], 1); ys = np.nonzero(a.any(1))[0]
        return a[ys.min():ys.max() + 1]
    f = ImageFont.truetype(NB_FONT, 12)
    im = Image.new('1', (len(text) * 14 + 8, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), text, font=f, fill=1)
    a = np.asarray(im, bool); ys, xs = np.nonzero(a)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def nameboard(orig):
    """orig = 48×48 색 번호 → 새 48×48. 결정은 원본 決·定 자리(가운데) 그대로, 4글자 줄은 왼쪽 1부터(오른쪽 그림자 칸 밖은 자름)."""
    out = np.zeros((48, 48), np.uint8)
    for y0, words, cols in NB_ROWS:
        F = np.zeros((16, 48), bool)
        if len(words) == 2:
            o = orig[y0:y0 + 16]; xs = np.nonzero(o.any(0))[0]
            mid = (xs.min() + xs.max()) // 2
            left = xs[xs < mid]; right = xs[xs > mid]
            # 원본 두 글자 덩어리의 가운데
            def blob(xx):
                return (xx.min() + xx.max() + 1) / 2
            for w, c in zip(words, (blob(left), blob(right))):
                g = nb_text(w); th, tw = g.shape; x = int(round(c - tw / 2)); y = 1 + max(0, (12 - th) // 2)
                F[y:y + th, x:x + tw] |= g
        else:
            g = nb_text(words[0]); th, tw = g.shape; x = max(1, (48 - tw) // 2); y = 1 + max(0, (12 - th) // 2)
            F[y:y + th, x:x + min(tw, 47 - x)] |= g[:, :min(tw, 47 - x)]
        D = dil(F); Dk = np.zeros_like(D); Dk[1:, 1:] = D[:-1, :-1]; E = (D | Dk) & ~F
        blk = np.zeros((16, 48), np.uint8); blk[E] = NB_EDGE
        ys = np.nonzero(F.any(1))[0]; t, b = ys.min(), ys.max(); hh = b - t + 1
        for y in range(t, b + 1):
            band = min(2, (y - t) * 3 // hh); blk[y][F[y]] = cols[band]
        out[y0:y0 + 16] = blk
    return out


#  전투 «カード残数» (12-02, 미추출2 스샷) — S121 풀린 0x400 48×16 4bpp(VDP1 은행 7010)
#   원본: 글자 c · 테두리(8방향 1px + 오른쪽 아래 1px) 색이 행 띠로 e(1~5행) → d(6~9) → f(10~)
ZANSU = ('S121', 0x400, 48, 16, '남은 카드')
ZS_FONT = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11-Condensed.ttf'   # 48폭 안(Galmuri11 은 52)


def zansu(orig, text):
    f = ImageFont.truetype(ZS_FONT, 12)
    im = Image.new('1', (80, 20)); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((2, 2), text, font=f, fill=1)
    a = np.asarray(im, bool); ys, xs = np.nonzero(a); g = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    th, tw = g.shape; F = np.zeros((16, 48), bool)
    nz = np.nonzero(orig.any(0))[0]; cx = (nz.min() + nz.max() + 1) / 2
    x = int(round(cx - tw / 2)); x = max(1, min(48 - 2 - tw, x)); y = 2 + max(0, (11 - th) // 2)
    F[y:y + th, x:x + tw] = g
    D = dil(F); Dk = np.zeros_like(D); Dk[1:, 1:] = D[:-1, :-1]; E = (D | Dk) & ~F
    out = np.zeros((16, 48), np.uint8)
    for yy in range(16):
        out[yy][E[yy]] = 0xE if yy <= 5 else 0xD if yy <= 9 else 0xF
    out[F] = 0xC
    return out


def zansu_build(files):
    fn, off, w, h, text = ZANSU
    d = files.setdefault(fn, bytearray(open(os.path.join(ROOT, 'work/unpack', fn), 'rb').read()))
    b = np.frombuffer(bytes(d[off:off + w * h // 2]), np.uint8); orig = np.stack([b >> 4, b & 15], -1).reshape(h, w)
    new = zansu(orig, text)
    d[off:off + w * h // 2] = bytes((new[:, 0::2] << 4 | new[:, 1::2]).astype(np.uint8).ravel())
    return orig, new


def nameboard_build(files):
    fn, off, w, h = NAMEBOARD
    d = files.setdefault(fn, bytearray(open(os.path.join(ROOT, 'work/unpack', fn), 'rb').read()))
    raw = bytes(d[off:off + w * h // 2]); b = np.frombuffer(raw, np.uint8)
    orig = np.stack([b >> 4, b & 15], -1).reshape(h, w)
    new = nameboard(orig)
    d[off:off + w * h // 2] = bytes((new[:, 0::2] << 4 | new[:, 1::2]).astype(np.uint8).ravel())
    return orig, new


def build():
    files = {}; res = []
    for fn, off, w, h, ko in PLACES:
        d = files.setdefault(fn, bytearray(open(os.path.join(ROOT, 'work/unpack', fn), 'rb').read()))
        orig = np.frombuffer(bytes(d[off:off + w * h]), np.uint8).reshape(h, w)
        new = make(orig, w, h, ko); d[off:off + w * h] = new.tobytes(); res.append((fn, off, w, h, ko, orig, new))
    nameboard_build(files); zansu_build(files)
    import gfx_save; gfx_save.build(files)                              # 세이브 화면(12-02)
    import gfx_ram; gfx_ram.build(files)                                # 세이브 기기 고르기 본체·카트리지 RAM(12-02)
    import gfx_title; gfx_title.build(files)                            # 타이틀 한글 로고(12-02, 하스피 제작 그림)
    import gfx_menu; gfx_menu.build(files)                              # 가이드 메뉴 그림(12-02, S133 «次の目的地…»)
    return files, res


def preview(res):
    import struct
    cr = open(os.path.join(ROOT, 'work/mem/titan/CRAM.bin'), 'rb').read()
    def rgb(e): return ((e & 31) << 3, ((e >> 5) & 31) << 3, ((e >> 10) & 31) << 3)
    pal = np.array([(255, 255, 255) if v == 6 else (255, 240, 200) if v == 11 else (200, 225, 255) if v in (44, 46) else (170, 200, 240) if v == 22 else (230, 230, 230) for v in range(256)], np.uint8)
    pal[EDGE] = (20, 30, 60)
    pal[0xFE] = (35, 45, 70)                                             # 반투명 그림자(미리보기는 어둡게)
    bg = np.array((70, 110, 150), np.uint8)
    rows = []
    for fn, off, w, h, ko, o, n in res:
        def col(a): x = pal[a]; x[a == 0] = bg; return x
        r = np.full((h + 4, 2 * 140 + 12, 3), 40, np.uint8)
        r[2:2 + h, 2:2 + w] = col(o); r[2:2 + h, 146:146 + w] = col(n); rows.append(r)
    im = np.concatenate(rows, 0)
    Image.fromarray(im).resize((im.shape[1] * 4, im.shape[0] * 4), Image.NEAREST).save(os.path.join(ROOT, 'work/gfx/places_preview.png'))


if __name__ == '__main__':
    files, res = build(); preview(res)
    print('장소 이름 그림 %d장 → work/gfx/places_preview.png' % len(res))
    if '--write' in sys.argv:
        od = os.path.join(ROOT, 'work/build/gfx'); os.makedirs(od, exist_ok=True)
        for fn, d in files.items(): open(os.path.join(od, fn), 'wb').write(bytes(d))
        print('→', od, sorted(files))
