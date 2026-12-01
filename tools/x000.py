# -*- coding: utf-8 -*-
r"""X000.A(대사·메뉴 묶음) 해독·추출 (2026-12-01)
  머리: u32 BE 구역 시작 9개 + 0xFFFFFFFF · 구역 = u16 BE 오프셋 표(구역 시작 기준, 0xFFFF 로 무리 나눔) + 문자열들.
  글자: charmap.py · 제어(짐작): fc 끝 · fd 줄바꿈 · ff 목록 항목 끝 · f2/f3/f6/f7/f9 xx 2바이트 · f4 xx 한자.
  python tools/x000.py [out.tsv]"""
import struct, sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import charmap as C
TWO = (0xF2, 0xF3, 0xF6, 0xF7, 0xF9)


def dec(d, i, end=None):
    out = []; n = 0; end = len(d) if end is None else end
    while i < end:
        b = d[i]
        if b < 0xF0: out.append(C.IDX.get(b + 1, '{?%02x}' % b)); i += 1; n += 1
        elif b == 0xF4: out.append(C.IDX.get(0xF2 + d[i + 1], '{k%02x}' % d[i + 1])); i += 2; n += 1
        elif b == 0xFD: out.append('{n}'); i += 1
        elif b == 0xFC: out.append('{fc}'); i += 1
        elif b in TWO: out.append('{%02x%02x}' % (b, d[i + 1])); i += 2
        else: out.append('{%02x}' % b); i += 1
    return ''.join(out), i, n


def sections(d):
    st = []
    for k in range(16):
        v = struct.unpack_from('>I', d, 4 * k)[0]
        if v == 0xFFFFFFFF: break
        st.append(v)
    return st + [len(d)]


def entries(d):
    st = sections(d); res = []
    for s in range(len(st) - 1):
        S, E = st[s], st[s + 1]; i = S; first = E; offs = []
        while i < first:
            v = struct.unpack_from('>H', d, i)[0]; i += 2
            if v == 0xFFFF: offs.append(None); continue
            offs.append(v); first = min(first, S + v)
        grp = 0; bnd = sorted(set(S + v for v in offs if v is not None)) + [E]
        for v in offs:
            if v is None: grp += 1; continue
            a = S + v; e = bnd[bnd.index(a) + 1]
            t, j, n = dec(d, a, e); res.append((s, grp, a, e - a, n, t))
    return res


if __name__ == '__main__':
    d = open(os.path.join(ROOT, 'work/disc1/X000.A'), 'rb').read()
    R = entries(d); seen = set(); tot = 0; uniq = 0
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'work/tr/x000_all.tsv')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('sec\tgrp\toff\tlen\tchars\tjp\n')
        for r in R:
            f.write('%d\t%d\t%05x\t%d\t%d\t%s\n' % r); tot += r[4]
            if r[2] not in seen: seen.add(r[2]); uniq += r[4]
    print('fc-less', sum(1 for r in R if '{fc}' not in r[5]))
    print(out, len(R), 'entries', len(seen), 'unique offs', tot, 'chars', uniq, 'unique-off chars')
    for s in range(len(sections(d)) - 1):
        print(' sec', s, sum(1 for r in R if r[0] == s), sum(r[4] for r in R if r[0] == s))
