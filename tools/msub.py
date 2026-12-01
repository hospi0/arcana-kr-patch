# -*- coding: utf-8 -*-
r"""아르카나 동영상 박힌 자막 한글화 (2026-12-01, 하스피 «알카나도 동영상 다 찾아서 해줘»)
  대상 = V00C(오프닝 11) · V106(엔딩 4) — FILM 1.08 cinepak 320×160 띠 1개, 15 fps(STAB 기준 30·간격 2).
  입력 data/movie_subs_ko.tsv(내 번역) · work/movie/<V>/fr/f####.png(ffmpeg -fps_mode passthrough, 장 수 = 영상 항목 수)
  프레임마다: 구간 기준 T 의 글자 화소(아래 띠의 밝은 무채색) → 그 프레임 밝기와 회귀로 투명도 α(페이드) →
    글자+그림자 자리를 «그 프레임 자체»에서 메워 지움(움직이는 배경도 OK) → 한글(나눔고딕 Bold 고해상도 8배 → 줄임,
    원래 글자 색·1px 그림자)을 α 로 얹음. 겹친 구간은 합친 자리 한 번 지우고 각자 α.
  → work/movie/<V>/kr/f####.png(바뀐 장만) → tools/movenc.reencode(바뀐 키 구간만 다시 굽기, 구간마다 원래 바이트 이하)
  python tools/msub.py [--noenc]   미리보기 work/movie/<V>_prev_N.png(원본|한글)"""
import os, sys, glob, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
MV = os.path.join(ROOT, 'work', 'movie')
NGB = r'C:\claude\utils\font\nanum-gothic\NanumGothicBold.ttf'
FPS = 15
Y0 = 108                                  # 자막 띠(이 아래만 글자로 봄)


def load_events():
    ev = {}
    for ln in open(os.path.join(ROOT, 'data/movie_subs_ko.tsv'), encoding='utf-8'):
        if ln.startswith('#') or ln.startswith('영상'): continue
        c = ln.rstrip('\n').split('\t')
        if len(c) < 5: continue
        ev.setdefault(c[0], []).append((int(c[1]), int(c[2]), int(c[3]), c[4].split('／')))
    return ev


def fr(v, i): return np.asarray(Image.open(os.path.join(MV, v, 'fr', 'f%04d.png' % i)).convert('RGB')).astype(np.float32)
def lum(a): return a.mean(2)


def dil(m, n=1):
    for _ in range(n):
        p = np.pad(m, 1); r = p.copy()
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1): r |= np.roll(np.roll(p, dy, 0), dx, 1)
        m = r[1:-1, 1:-1]
    return m


def inpaint(a, m):
    a = a.copy(); m = m.copy()
    while m.any():
        k = ~m; s = np.zeros_like(a); c = np.zeros(m.shape, np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
            ks = np.roll(np.roll(k, dy, 0), dx, 1); s += np.roll(np.roll(a, dy, 0), dx, 1) * ks[..., None]; c += ks
        f = m & (c > 0)
        if not f.any(): break
        a[f] = s[f] / c[f][:, None]; m &= ~f
    return a


def ink_of(T):
    """기준 프레임의 글자 화소: 아래 띠에서 주변보다 확 밝은 무채색~청백색"""
    L = lum(T); bg = lum(inpaint(T, dil(L > 0, 0) & False)) if False else None
    k = np.ones(15, np.float32) / 15
    med = np.apply_along_axis(lambda r: np.convolve(r, k, 'same'), 1, L)
    m = (L > 150) & (L - med > 25) & (np.abs(T[..., 0] - T[..., 2]) < 70)
    # 자막 글자엔 진한 그림자: 2화소 안에 60 이상 어두운 화소가 있어야
    mn = L.copy()
    for dy in range(-2, 3):
        for dx in range(-2, 3): mn = np.minimum(mn, np.roll(np.roll(L, dy, 0), dx, 1))
    m &= (L - mn > 60)
    m[:Y0] = False
    return m


def lines_of(ink):
    rows = np.nonzero(ink.sum(1) > 2)[0]; out = []; s = p = rows[0]
    for r in list(rows[1:]) + [10 ** 6]:
        if r - p > 2:
            xs = np.nonzero(ink[s:p + 1].any(0))[0]
            if p - s >= 8 and xs.max() - xs.min() >= 20: out.append((s, p, xs.min(), xs.max()))
            s = r
        p = r
    return out


def render(text, size, ss=8):
    f = ImageFont.truetype(NGB, size * ss); W = int(f.getlength(text)) + 8 * ss; H = size * ss * 2
    im = Image.new('L', (W, H)); ImageDraw.Draw(im).text((2 * ss, size * ss // 2), text, font=f, fill=255)
    a = np.asarray(im).astype(np.float32) / 255; ys, xs = np.nonzero(a > 0.02); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h2, w2 = -(-a.shape[0] // ss) * ss, -(-a.shape[1] // ss) * ss
    return np.pad(a, ((0, h2 - a.shape[0]), (0, w2 - a.shape[1]))).reshape(h2 // ss, ss, w2 // ss, ss).mean((1, 3))


def fit(text, h, w):
    ref = render('가', 40); ratio = ref.shape[0] / 40
    for s in range(int(h / ratio) + 2, 6, -1):
        a = render(text, s)
        if render('가', s).shape[0] <= h and a.shape[1] <= w: return a
    raise AssertionError(('넘침', text))


class Event:
    def __init__(self, v, T, a, b, texts):
        self.a, self.b = a * FPS + 1, b * FPS + 1
        Tf = fr(v, T * FPS + 1); self.ink = ink_of(Tf); ln = lines_of(self.ink)
        while len(ln) < len(texts):                                     # 붙은 두 줄: 가장 큰 줄을 가운데 근처 잉크 최소 행에서 나눔
            k = max(range(len(ln)), key=lambda j: ln[j][1] - ln[j][0]); y0, y1, x0, x1 = ln[k]
            cnt = self.ink[y0:y1 + 1].sum(1); mid = (y1 - y0) // 2
            c = min(range(mid - 4, mid + 5), key=lambda r: cnt[r]) + y0
            part = lambda a_, b_: (a_, b_, *(lambda xs: (xs.min(), xs.max()))(np.nonzero(self.ink[a_:b_ + 1].any(0))[0]))
            ln[k:k + 1] = [part(y0, c - 1), part(c + 1, y1)]
        assert len(ln) >= len(texts), (v, T, '줄 수', len(ln), texts, ln)
        ln = ln[-len(texts):]                                           # 자막은 맨 아래 줄들
        keep = np.zeros_like(self.ink)
        for y0, y1, x0, x1 in ln: keep[y0:y1 + 1, x0:x1 + 1] = True
        self.ink &= keep
        self.col = np.percentile(Tf[self.ink], 90, axis=0)
        self.era = dil(self.ink, 2)                                     # 글자 + 그림자·테두리
        self.Tl = lum(Tf); self.Tb = lum(inpaint(Tf, self.era))
        g = np.zeros(self.ink.shape, np.float32)
        lh = max(y1 - y0 + 1 for y0, y1, _, _ in ln)
        for (y0, y1, x0, x1), t in zip(ln, texts):
            a_ = fit(t, lh, 312)
            x = int(round((x0 + x1 + 1) / 2 - a_.shape[1] / 2)); y = int(round((y0 + y1 + 1) / 2 - a_.shape[0] / 2))
            x = max(4, min(316 - a_.shape[1], x)); y = min(158 - a_.shape[0], y)
            np.maximum(g[y:y + a_.shape[0], x:x + a_.shape[1]], a_, out=g[y:y + a_.shape[0], x:x + a_.shape[1]])
        self.g = g; sh = np.zeros_like(g); sh[1:, 1:] = g[:-1, :-1]
        self.sh = np.clip(np.maximum(sh, dil(g > 0.5, 1) * 0.5) - g, 0, 1)     # 오른쪽 아래 1px 그림자 + 옅은 테두리
        self.texts = texts

    def alpha(self, f, fb):
        # 12-02: 기준 프레임 대비 밝기 차 회귀는 바탕이 밝아진 장면에서 α 를 낮게 잡음(미리보기 «大事なのは» 흐림)
        #   → 화소마다 f = bg·(1−α) + 글자색·α 로 α 를 풀어 중앙값(글자색과 바탕 차가 큰 화소만)
        u = self.ink
        d = (lum(self.col[None, None]) - lum(fb))[u]; df = (lum(f) - lum(fb))[u]
        v = np.abs(d) > 25
        if v.sum() < 20: return 0.0, 0.0
        ap = df[v] / d[v]; al = float(np.median(ap))
        ok = float((np.abs(ap - al) < 0.3).mean())
        return al, ok


def process(v, evs):
    E = [Event(v, *e) for e in evs]
    KR = os.path.join(MV, v, 'kr')
    if os.path.isdir(KR): shutil.rmtree(KR)
    os.makedirs(KR); n = len(glob.glob(os.path.join(MV, v, 'fr', 'f*.png'))); changed = 0; prev = {}; log = []
    for i in range(1, n + 1):
        act = [e for e in E if e.a <= i <= e.b]
        if not act: continue
        f0 = fr(v, i); um = np.zeros(f0.shape[:2], bool)
        for e in act: um |= e.era
        fb = inpaint(f0, um)
        als = []
        for e in act:
            al, ok = e.alpha(f0, fb)
            als.append((e, min(1.0, al) if (al > 0.1 and ok > 0.6) else 0.0, ok))
        if not any(al for _, al, _ in als): continue
        out = f0.copy(); out[um] = fb[um]
        for e, al, ok in als:
            if al <= 0: continue
            out = out * (1 - (al * e.sh * 0.85)[..., None])
            out = out * (1 - (al * e.g)[..., None]) + e.col * (al * e.g)[..., None]
        Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8)).save(os.path.join(KR, 'f%04d.png' % i)); changed += 1
        prev[i] = (f0, out); log.append((i, [(e.texts[0][:6], round(al, 2), round(ok, 2)) for e, al, ok in als]))
    print('%s: 바뀐 프레임 %d' % (v, changed))
    # 미리보기: 구간마다 3장(앞·가운데·뒤 쪽)
    rows = []
    for e in E:
        ks = [k for k in prev if e.a <= k <= e.b]
        if not ks: rows.append(None); continue
        for k in (ks[len(ks) // 8], ks[len(ks) // 2], ks[-len(ks) // 8 - 1]):
            f0, o = prev[k]; rows.append(np.concatenate([f0, np.full((160, 4, 3), 255, np.float32), o], 1))
    rows = [r for r in rows if r is not None]
    for k in range(0, len(rows), 9):
        Image.fromarray(np.concatenate(rows[k:k + 9], 0).astype(np.uint8)).resize((1288, 160 * 2 * len(rows[k:k + 9])), Image.NEAREST) \
            .save(os.path.join(MV, '%s_prev_%d.png' % (v, k // 9)))
    return changed


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    ev = load_events(); only = [a for a in sys.argv[1:] if a.startswith('V')]
    for v, evs in ev.items():
        if only and v not in only: continue
        process(v, evs)
        if '--noenc' in sys.argv: continue
        import movenc
        movenc.STRIPS = 1
        src = os.path.join(ROOT, 'work', 'disc1', v + '.A'); out = os.path.join(ROOT, 'work', 'build', 'movie', v + '.A')
        movenc.TMP = os.path.join(MV, '_gop')
        movenc.reencode(src, os.path.join(MV, v, 'fr'), os.path.join(MV, v, 'kr'), out, os.path.getsize(src))


if __name__ == '__main__':
    main()
