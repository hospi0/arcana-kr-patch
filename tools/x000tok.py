# -*- coding: utf-8 -*-
r"""X000 토큰 규칙(2026-12-01, 해석기 0x0601EA4C 분기표로 확정)
  F2 x · F3 x · F4 x(한자) · F5 · F6 · F7 x · F8 xxxx yyyy(+?) · F9 xxxx(메시지 끼워 넣기) · FA xxxx · FB xxxx · FC(쪽 대기) · FD(줄) · FE xxxx(0x0C00|번호 끼워 넣기) · FF(끝)"""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import charmap as C
ARG = {0xF2: 1, 0xF3: 1, 0xF5: 0, 0xF6: 0, 0xF7: 1, 0xF8: 4, 0xF9: 2, 0xFA: 2, 0xFB: 2, 0xFC: 0, 0xFD: 0, 0xFE: 2}
REV = {}
for c in range(0xF2):
    t = C.IDX.get(c + 1)
    if t and len(t) == 1 and t not in REV: REV[t] = (c,)
for x in range(0x100):
    t = C.IDX.get(0xF2 + x)
    if t and len(t) == 1 and t not in REV: REV[t] = (0xF4, x)


def dec(d, i, end=None):
    """i 부터 FF 까지(또는 end) → (글, 다음 자리, 끝났나)"""
    end = len(d) if end is None else end; out = []
    while i < end:
        b = d[i]
        if b < 0xF2:
            t = C.IDX.get(b + 1, '')
            out.append(t if len(t) == 1 and REV.get(t) == (b,) else '{%02X}' % b); i += 1
        elif b == 0xF4:
            x = d[i + 1]; t = C.IDX.get(0xF2 + x, '')
            out.append(t if len(t) == 1 and REV.get(t) == (0xF4, x) else '{F4%02X}' % x); i += 2
        elif b == 0xFF: return ''.join(out), i + 1, True
        elif b == 0xFD: out.append('{n}'); i += 1
        elif b == 0xFC: out.append('{p}'); i += 1
        else:
            n = ARG[b]; out.append('{%02X%s}' % (b, d[i + 1:i + 1 + n].hex().upper())); i += 1 + n
    return ''.join(out), i, False


def enc(t):
    out = bytearray(); k = 0
    while k < len(t):
        if t[k] == '{':
            j = t.index('}', k); v = t[k + 1:j]; k = j + 1
            if v == 'n': out.append(0xFD)
            elif v == 'p': out.append(0xFC)
            else: out += bytes.fromhex(v)
        else:
            out += bytes(REV[t[k]]); k += 1
    return bytes(out)
