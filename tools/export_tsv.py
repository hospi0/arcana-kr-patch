# -*- coding: utf-8 -*-
r"""번역 TSV 내보내기 (2026-12-01) — X000.A 항목 → my files/tsv/arcana_###.tsv (18 KB 단위)
  항목 = 구역별 u16 오프셋 표가 가리키는 문자열(FF 끝). 가나·한자가 든 것만, 같은 원문은 한 번(빌더가 같은 원문에 같은 번역).
  열: 번호(A구역_오프셋) · 위치(X000:오프셋 · 같은 원문 수) · JP · KO
  토큰(tools/x000tok.py): {n} 줄 · {p} 쪽 대기 · {F301}/{F302} 좁은/보통 글꼴 · {F2xx} 아이콘·색 · {F9xxxx}/{FExxxx} 다른 문장 끼워 넣기 · {F5}{F6}{F7xx}… 제어 — 번역에서도 그대로.
  python tools/export_tsv.py"""
import os, re, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import x000, x000tok as T
SPLIT = 18 * 1024
HEAD = '번호\t위치\tJP\tKO\n'
JP = re.compile(r'[ぁ-ヾ一-鿿]')


def entries(d):
    st = x000.sections(d); out = []
    for s in range(len(st) - 1):
        S, E = st[s], st[s + 1]; i = S; first = E; offs = []
        while i < first:
            v = struct.unpack_from('>H', d, i)[0]; i += 2
            if v == 0xFFFF: continue
            offs.append(S + v); first = min(first, S + v)
        bnd = sorted(set(offs)) + [E]
        for a in sorted(set(offs)):
            t, j, fin = T.dec(d, a, bnd[bnd.index(a) + 1])
            assert fin and T.enc(t) + b'\xff' == d[a:j], hex(a)
            out.append((s, a, t))
    return out


def write_split(folder, stem, lines):
    os.makedirs(folder, exist_ok=True)
    chunks = []; cur = []; size = len(HEAD.encode('utf-8'))
    for ln in lines:
        n = len(ln.encode('utf-8'))
        if cur and size + n > SPLIT: chunks.append(cur); cur = []; size = len(HEAD.encode('utf-8'))
        cur.append(ln); size += n
    if cur: chunks.append(cur)
    for i, c in enumerate(chunks, 1):
        with open(os.path.join(folder, '%s_%03d.tsv' % (stem, i)), 'w', encoding='utf-8', newline='\n') as w:
            w.write(HEAD + ''.join(c))
    return len(chunks)


def main():
    d = open(os.path.join(ROOT, 'work/disc1/X000.A'), 'rb').read()
    E = entries(d); cnt = {}
    for s, a, t in E: cnt[t] = cnt.get(t, 0) + 1
    seen = set(); lines = []; chars = 0
    for s, a, t in E:
        if not JP.search(t) or t in seen: continue
        seen.add(t); chars += len(JP.findall(t))
        lines.append('A%d_%05X\tX000:%05X×%d\t%s\t\n' % (s, a, a, cnt[t], t))
    n = write_split(os.path.join(ROOT, 'my files', 'tsv'), 'arcana', lines)
    print('항목 %d · 번역할 원문 %d행(가나·한자 %d자) → my files/tsv/arcana_001~%03d.tsv' % (len(E), len(lines), chars, n))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
