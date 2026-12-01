# -*- coding: utf-8 -*-
r"""아르카나 몬스터 이름 목록 WFFF.A (2026-12-01, 실기 «주킬격겠면»·«프프러없» = X000 밖 가타카나라 가타카나 코드 재배정에 깨짐)
  풀린 WFFF: u16 위치표 874칸(FFFF = 빈 칸) + 0x6D4~ 이름 778개(FF 끝, 원래 글자 코드).
  python tools/wfff.py   → data/wfff_ko.tsv 초안(없을 때만 만듦 — 있으면 덮지 않음, 손으로 고친 줄 보존)
  한글 = ① 번역자가 X000 에서 같은 원문을 옮긴 표기 ② data/names.tsv ③ 규칙 음역
  음역 = 하스피 규칙(か행 ㅋ·た행 ㅌ·つ 츠·장음 생략) + 외래어식 보강(ッ+ク/ト/プ 끝 → ㄱ/ㅅ/ㅂ 받침 ·
         ク·グ·プ·ブ·フ·ス·ズ·ト·ド 가 자음 앞·끝이면 ㅡ · ゅ/ょ/お단 뒤 ウ 장음 뺌 · ふぁ·てぃ·ヴ 조합)"""
import os, sys, struct, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import x000tok as XT

OUT = os.path.join(ROOT, 'data', 'wfff_ko.tsv')


def names():
    d = open(os.path.join(ROOT, 'work/unpack/WFFF'), 'rb').read()
    T = struct.unpack_from('>874H', d, 0)
    starts = sorted(set(o for o in T if o != 0xFFFF))
    out = []
    for o in starts:
        e = d.index(b'\xff', o); out.append((o, XT.dec(d, o, e + 1)[0]))
    return d, T, out


def _h(ch): return chr(0x3041 + ord(ch) - 0x30A1) if 'ァ' <= ch <= 'ヶ' else ch
T1 = {}
for cons, vs in (('あいうえお', '아이우에오'), ('かきくけこ', '카키쿠케코'), ('がぎぐげご', '가기구게고'), ('さしすせそ', '사시스세소'),
                 ('ざじずぜぞ', '자지즈제조'), ('たちつてと', '타치츠테토'), ('だぢづでど', '다지즈데도'), ('なにぬねの', '나니누네노'),
                 ('はひふへほ', '하히후헤호'), ('ばびぶべぼ', '바비부베보'), ('ぱぴぷぺぽ', '파피푸페포'), ('まみむめも', '마미무메모'),
                 ('やゆよ', '야유요'), ('らりるれろ', '라리루레로'), ('わを', '와오'), ('ゔ', '부')):
    for k, v in zip(cons, vs): T1[k] = v
PAIR = {'ふぁ': '파', 'ふぃ': '피', 'ふぇ': '페', 'ふぉ': '포', 'てぃ': '티', 'でぃ': '디', 'とぅ': '투', 'どぅ': '두',
        'うぃ': '위', 'うぇ': '웨', 'うぉ': '워', 'ゔぁ': '바', 'ゔぃ': '비', 'ゔぇ': '베', 'ゔぉ': '보', 'しぇ': '셰', 'じぇ': '제',
        'ちぇ': '체', 'つぁ': '차', 'つぃ': '치', 'つぇ': '체', 'つぉ': '초', 'くぁ': '콰', 'ぐぁ': '과', 'いぇ': '예', 'きぇ': '케'}
U2EU = {'く': '크', 'ぐ': '그', 'ぷ': '프', 'ぶ': '브', 'ふ': '프', 'す': '스', 'ず': '즈', 'と': '트', 'ど': '드'}
SMALL = set('ぁぃぅぇぉゃゅょ')
LONG = set('ー—－')
JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'
def _dec(s): o = ord(s) - 0xAC00; return o // 588, (o % 588) // 28, o % 28
def _comp(c, j, t=0): return chr(0xAC00 + c * 588 + j * 28 + t)
def _hangul(c): return '가' <= c <= '힣'


def translit(kana):
    s = [_h(c) for c in kana]; out = []; i = 0; n = len(s)
    def end_after(k):                     # k 다음이 끝(장음만 남음)
        return all(x in LONG for x in s[k + 1:])
    while i < n:
        c = s[i]; two = ''.join(s[i:i + 2])
        if two in PAIR: out.append(PAIR[two]); i += 2; continue
        if c == 'っ' and i + 1 < n and end_after(i + 1) and s[i + 1] in 'くとぷ' and out and _hangul(out[-1]):
            ch, ju, jo = _dec(out[-1]); out[-1] = _comp(ch, ju, {'く': 1, 'と': 19, 'ぷ': 17}[s[i + 1]]); i += 2; continue
        if c in 'ゃゅょ' and out and _hangul(out[-1]):
            ch, ju, jo = _dec(out[-1]); out[-1] = _comp(ch, JUNG.index({'ゃ': 'ㅑ', 'ゅ': 'ㅠ', 'ょ': 'ㅛ'}[c])); i += 1; continue
        if c == 'ん' and out and _hangul(out[-1]):
            ch, ju, jo = _dec(out[-1]); out[-1] = _comp(ch, ju, 4); i += 1; continue
        if c == 'っ':
            nx = s[i + 1] if i + 1 < n else ''
            jong = 1 if nx in 'かきくけこがぎぐげご' else 17 if nx in 'ぱぴぷぺぽばびぶべぼ' else 19 if nx in 'さしすせそたてとだでど' else 0
            if jong and out and _hangul(out[-1]) and _dec(out[-1])[2] == 0:
                ch, ju, jo = _dec(out[-1]); out[-1] = _comp(ch, ju, jong)
                nn = next((x for x in s[i + 2:] if x not in LONG), None)
                if nx in 'くぐぷぶ' and (nn is None or (nn in T1 and nn not in 'あいうえおやゆよ')) and (i + 2 >= n or s[i + 2] not in LONG):
                    i += 2; continue
            i += 1; continue
        if c == 'く' and i and out and _hangul(out[-1]) and _dec(out[-1])[2] == 0 and i + 1 < n and s[i + 1] in T1 \
                and s[i + 1] not in 'あいうえおやゆよ' and s[i + 1] not in SMALL:
            ch, ju, jo = _dec(out[-1]); out[-1] = _comp(ch, ju, 1); i += 1; continue
        if c in LONG: i += 1; continue
        if c == 'う' and i and s[i - 1] in 'ゅょおこそとのほもよろごぞどぼぽ': i += 1; continue
        if c in 'ぁぃぅぇぉ':
            v = {'ぁ': 'ㅏ', 'ぃ': 'ㅣ', 'ぅ': 'ㅜ', 'ぇ': 'ㅔ', 'ぉ': 'ㅗ'}[c]
            if out and _hangul(out[-1]): ch, ju, jo = _dec(out[-1]); out[-1] = _comp(ch, JUNG.index(v))
            else: out.append({'ぁ': '아', 'ぃ': '이', 'ぅ': '우', 'ぇ': '에', 'ぉ': '오'}[c])
            i += 1; continue
        if c in U2EU and not (i + 1 < n and s[i + 1] in LONG):
            nx = next((x for x in s[i + 1:] if x not in LONG), None)
            if nx is None or (nx in T1 and nx not in 'あいうえおやゆよ' and nx not in SMALL):
                out.append(U2EU[c]); i += 1; continue
        out.append(T1.get(c, c)); i += 1
    return ''.join(out)


def draft():
    import kbuild as K, qa_common
    rows = K.load_tr()
    whole = {}
    for rid, loc, jp, ko in rows:
        j = re.sub(r'\{[^}]*\}', '', jp).strip('　 '); k = re.sub(r'\{[^}]*\}', '', ko).strip('　 ')
        if j and k and j not in whole: whole[j] = k
    NT = qa_common.load_names(os.path.join(ROOT, 'data', 'names.tsv'))
    d, T, ns = names(); lines = ['위치\t원문\t한글\t출처']
    for o, jp in ns:
        if jp in whole: ko, src = whole[jp], '번역(X000 같은 원문)'
        elif jp in NT: v = NT[jp]; ko, src = (v[0] if isinstance(v, (list, tuple)) else v), 'names.tsv'
        else: ko, src = translit(jp), '음역'
        lines.append('%04X\t%s\t%s\t%s' % (o, jp, ko, src))
    return lines


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--test' in sys.argv:
        for w in ['スフィック', 'プロミック', 'ナゾナード', 'サキュウ', 'スナーク', 'ヴィペール', 'クエリス', 'セイヒッツ', 'プストロア', 'ガルガル', 'ファンクロック', 'エクソステゴン']:
            print(w, translit(w))
        sys.exit()
    if os.path.exists(OUT): print('이미 있음(덮지 않음):', OUT); sys.exit()
    L = draft(); open(OUT, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    import collections
    print('이름 %d → %s' % (len(L) - 1, OUT), collections.Counter(l.split('\t')[3] for l in L[1:]))
