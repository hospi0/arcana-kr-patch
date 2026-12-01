# -*- coding: utf-8 -*-
r"""PoC — 오프닝 대사 한 줄 한글화 (2026-12-01, 하스피 스테이트 u1201 화면)
  «少年 / 「ここは・・・ / 　どこだ？» → «소년 / 「여기는・・・ / 　어디지？»
  정적 PoC: 한 바이트 가타카나 코드(0x60~)의 16×16 글자 칸에 한글을 덮어씀(정식 = 동적 캐시, docs §4차).
  글꼴: 원본처럼 잉크 2 + 둘레 1px 테두리 1(8방향). FONT=Galmuri11|Galmuri14
  출력: work/poc/S000.A(원래 압축 크기 안, 남는 자리 0) · X000.A(같은 크기) · work/check/poc_glyphs.png
  python tools/poc_open.py [--font Galmuri11] [--build]"""
import os, sys, struct, shutil
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bdf, unpack, glyphgrid as G

NAME = '소년'
L1 = '「여기는・・・'
L2 = '　어디지？'
MSG_OFF = 0x93C6                 # X000.A 안 «f7 08 少年 fd 「ここは・・・ fd 　どこだ？ fc» 의 f7
CODE0 = 0x60                     # 한글을 실을 한 바이트 코드 시작(가타카나 칸)


def glyph(font, ch):
    asc = 11 if font == 'Galmuri11' else 14
    top = 3 if asc == 11 else 1
    b = bdf.bitmap(font, ch, 16, 16, top=top)
    ink = np.array([[(r >> (15 - x)) & 1 for x in range(16)] for r in b], np.uint8)
    if asc == 11: ink = np.roll(ink, 2, axis=1)                # 가운데로(11px → 열 2~12)
    out = np.zeros((16, 16), np.uint8)
    p = np.pad(ink, 1)
    ol = np.zeros_like(ink)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ol |= p[1 + dy:17 + dy, 1 + dx:17 + dx]
    out[ol == 1] = 1; out[ink == 1] = 2
    return out


def put(S, idx, px):
    c = G.TAB[idx]
    for k, o in enumerate((0, 1, 64, 65)):
        cell = px[(k // 2) * 8:(k // 2) * 8 + 8, (k % 2) * 8:(k % 2) * 8 + 8]
        S[(c + o) * 32:(c + o) * 32 + 32] = bytes(((cell[y, 2 * i] << 4) | cell[y, 2 * i + 1]) for y in range(8) for i in range(4))


def pack(d):
    """unpack.py 형식 LZSS, 최적 파싱(DP): 플래그 LSB 먼저, 1=글자, 0=참조(길이 2~32, 거리 1~2048), 끝 = 00 00
    ⚠길이 1 참조 금지(B=0 이 끝 표시와 겹칠 수 있음). 비용 = 바이트 9비트·참조 17비트."""
    n = len(d); heads = {}; cand = [None] * n
    for i in range(n):
        key = d[i:i + 2]; best = []
        for j in reversed(heads.get(key, [])):
            if i - j > 2048: break
            L = 0
            while L < 32 and i + L < n and d[j + L] == d[i + L]: L += 1
            if L >= 2 and (not best or L > best[-1][0]): best.append((L, i - j))
            if L == 32: break
        cand[i] = best
        heads.setdefault(key, []).append(i)
    INF = 1 << 60; cost = [INF] * (n + 1); how = [None] * (n + 1); cost[n] = 0
    for i in range(n - 1, -1, -1):
        c = cost[i + 1] + 9; h = (1, 0)
        for L, dist in cand[i]:
            for l in range(2, L + 1):
                v = cost[i + l] + 17
                if v < c: c = v; h = (l, dist)
        cost[i] = c; how[i] = h
    out = bytearray(); i = 0; bit = 8; fpos = 0
    def flagbit(v):
        nonlocal bit, fpos
        if bit == 8: fpos = len(out); out.append(0); bit = 0
        if v: out[fpos] |= 1 << bit
        bit += 1
    while i < n:
        l, dist = how[i]
        if dist == 0: flagbit(1); out.append(d[i]); i += 1
        else:
            flagbit(0); low = 0x800 - dist; b = ((l - 1) << 3) | (low >> 8)
            assert b != 0
            out.append(low & 0xFF); out.append(b); i += l
    flagbit(0); out += bytes(2)
    return bytes(out)


def main(font, build):
    S = bytearray(open(os.path.join(ROOT, 'work/unpack/S000'), 'rb').read())
    SA = open(os.path.join(ROOT, 'work/disc1/S000.A'), 'rb').read()
    X = bytearray(open(os.path.join(ROOT, 'work/disc1/X000.A'), 'rb').read())
    syl = []
    for ch in NAME + L1 + L2:
        if '가' <= ch <= '힣' and ch not in syl: syl.append(ch)
    codes = {ch: CODE0 + k for k, ch in enumerate(syl)}
    old = {ch: G.glyph(codes[ch] + 1) for ch in syl}
    for ch, c in codes.items(): put(S, c + 1, glyph(font, ch))
    enc = {'「': 0x4B, '・': 0x48, '？': 0x4A, '　': 0x0F}
    e = lambda s: [codes[c] if c in codes else enc[c] for c in s]
    orig = X[MSG_OFF:MSG_OFF + 21]
    assert orig[:2] == b'\xf7\x08' and orig[20] == 0xFC, orig.hex()
    body = e(NAME) + [0xFD] + e(L1) + [0xFD] + e(L2)
    assert len(body) <= 18, len(body)
    body += [0x0F] * (18 - len(body))
    X[MSG_OFF + 2:MSG_OFF + 20] = bytes(body)
    print('원본', orig.hex()); print('새것', X[MSG_OFF:MSG_OFF + 21].hex())
    P = pack(bytes(S))
    assert unpack.unpack(P)[0] == bytes(S), '압축 왕복 실패'
    print('S000 압축', len(P), '/ 원래', len(SA))
    assert len(P) <= len(SA), '원래 압축 크기 넘침'
    P = P + b'\x00' * (len(SA) - len(P))
    os.makedirs(os.path.join(ROOT, 'work/poc'), exist_ok=True)
    open(os.path.join(ROOT, 'work/poc/S000.A'), 'wb').write(P)
    open(os.path.join(ROOT, 'work/poc/X000.A'), 'wb').write(X)
    # 미리보기: 원본 칸 | 한글(실제 색)
    pal = np.array([(40, 0, 40), (16, 16, 16), (232, 232, 232)] + [(255, 0, 0)] * 13, np.uint8)
    Z = 4; im = Image.new('RGB', (len(syl) * 20 * Z, 40 * Z), (40, 0, 40))
    for n, ch in enumerate(syl):
        for row, px in ((0, old[ch]), (1, glyph(font, ch))):
            im.paste(Image.fromarray(pal[px]).resize((16 * Z, 16 * Z), Image.NEAREST), ((n * 20 + 2) * Z, (row * 20 + 2) * Z))
    os.makedirs(os.path.join(ROOT, 'work/check'), exist_ok=True)
    im.save(os.path.join(ROOT, 'work/check/poc_glyphs_%s.png' % font))
    if build:
        import iso, cdrom_ecc
        out = os.path.join(ROOT, 'work/build/arcana_poc_track1.bin')
        os.makedirs(os.path.dirname(out), exist_ok=True); shutil.copyfile(iso.ROMS[1], out)
        disc = iso.Disc(1)
        with open(out, 'r+b') as f:
            for name, data in (('S000.A', P), ('X000.A', bytes(X))):
                lba, size = [(l, s) for p, l, s in disc.files if p.lstrip('/').upper() == name][0]
                assert size == len(data), name
                for k2 in range(0, size, 2048):
                    f.seek((lba + k2 // 2048) * 2352); sec = bytearray(f.read(2352))
                    chunk = data[k2:k2 + 2048]; sec[16:16 + len(chunk)] = chunk
                    f.seek((lba + k2 // 2048) * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec)))
        print(out)


if __name__ == '__main__':
    a = sys.argv
    main(a[a.index('--font') + 1] if '--font' in a else 'Galmuri11', '--build' in a)
