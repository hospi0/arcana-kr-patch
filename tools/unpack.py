# -*- coding: utf-8 -*-
r"""Arcana Strikes *.A 압축 해제 (2026-11-30, 1ST.BIN 0x06028860 역어셈 그대로)
  플래그 바이트(LSB 먼저) 1 = 글자 1바이트 · 0 = 참조 2바이트 A,B: B==0 이면 끝,
  거리 = ((B|0xF8)<<8 | A) 를 부호 16비트로(= −2048~−1, 출력 기준) · 길이 = (B>>3)+1
  python tools/unpack.py            → work/unpack/<이름>  + FAT 풀린 크기 전수 대조
TRI.FAT 항목 32 B: 이름(4) · 압축 크기 u32 BE · 풀린 크기 u32 BE · +12 압축 여부(1 = 압축)"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)


def fat():
    d = open(os.path.join(ROOT, 'work', 'disc1', 'TRI.FAT'), 'rb').read()
    return [(d[i:i + 4].decode('ascii'), *struct.unpack_from('>II', d, i + 4), d[i + 12]) for i in range(0, len(d), 32)]


def unpack(d):
    out = bytearray(); i = 0
    while i < len(d):
        f = d[i]; i += 1
        for _ in range(8):
            if f & 1:
                out.append(d[i]); i += 1
            else:
                a, b = d[i], d[i + 1]; i += 2
                if b == 0: return bytes(out), i
                off = (((b | 0xF8) << 8) | a) - 0x10000
                s = len(out) + off
                for k in range((b >> 3) + 1): out.append(out[s + k])
            f >>= 1
    return bytes(out), i


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    od = os.path.join(ROOT, 'work', 'unpack'); os.makedirs(od, exist_ok=True)
    ok = bad = 0; badl = []
    for nm, cs, us, comp in fat():
        p = os.path.join(ROOT, 'work', 'disc1', nm + '.A')
        if not os.path.exists(p): continue
        d = open(p, 'rb').read()
        if comp:
            try: o, used = unpack(d)
            except IndexError: o, used = b'', -1
            if len(o) == us: ok += 1
            else: bad += 1; badl.append((nm, len(d), cs, us, len(o)))
        else: o = d
        open(os.path.join(od, nm), 'wb').write(o)
    print(f'압축 {ok + bad}개 중 풀린 크기 = FAT {ok} · 다름 {bad}', badl[:10])
