# -*- coding: utf-8 -*-
r"""아르카나 번역 기본 전수 검사 (2026-12-01, 메모리 feedback_default_translation_qa) — 읽기만
  입력 my files/아르카나/arcana_*.tsv · 출력 work/review/qa_<종류>.tsv
  화자 = 앞머리 {F903xx}(얼굴·이름 끼워 넣기) · 폭 = 16px 글자 1칸·{F301} 좁은 구간 0.5칸·공백 1칸,
  예산(임시) = 그 구역 원문 줄 최대 폭(구역 A1·A2 = 카드 이름 칸 등) — 스테이트로 상자 실측 전."""
import os, re, sys, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import qa_common as Q
import kbuild as K, x000tok as XT

TOK = r'\{[^}]*\}'


def load():
    R = {}
    for rid, loc, jp, ko in K.load_tr(): R[rid] = (jp, ko)
    return R


def speaker(t):
    m = re.match(r'(?:\{F88[0-9A-F]+\})?\{F903([0-9A-F]{2})\}', t)
    return 'F903' + m.group(1) if m else None


def lw(line):
    mode = 2; w = 0
    for p in re.split(r'(\{[^}]*\})', line):
        if p == '{F301}': mode = 1
        elif p == '{F302}': mode = 2
        elif p and not p.startswith('{'): w += len(p) * (0.5 if mode == 1 else 1)
    return w


def make_width(R):
    cap = collections.defaultdict(float)
    for i, (jp, ko) in R.items():
        for seg in re.split(r'\{n\}|\{p\}', jp): cap[i[:2]] = max(cap[i[:2]], lw(seg))
    def width(i, jp, ko):
        out = []
        for n, seg in enumerate(re.split(r'\{n\}|\{p\}', K.norm(ko))):
            if lw(seg) > cap[i[:2]]: out.append(('줄%d' % (n + 1), lw(seg), cap[i[:2]], seg))
        return out
    return width


def glyph_ok(c):
    return K.Codec.is_dyn(c) or K.SUBST.get(c, c) in XT.REV or c in XT.REV


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R = load()
    q = Q.QA(R, TOK, speaker=speaker, width=make_width(R), glyph_ok=glyph_ok)
    res = q.run()
    print('아르카나 번역 %d행 검사 →' % len(R), Q.write(os.path.join(ROOT, 'work', 'review'), res))
    return res


if __name__ == '__main__':
    main()
