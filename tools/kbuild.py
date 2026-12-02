# -*- coding: utf-8 -*-
r"""아르카나 한글 빌더 (2026-12-01) — 번역 my files/아르카나/arcana_*.tsv → S000.A · X000.A · 1ST.BIN
  ID 배정(tools/khook.py 인코딩):
    ID 0~160 = 가나 바이트 0x50~0xF0 → 그 가나의 한글 음(KANA_KO, 거센소리 규칙) — 이름 입력판·수수께끼 힌트 코드 그대로.
      번역에 남은 가나 글자(이름 입력판 줄·힌트 「ば」)는 원래 바이트로, 본문 한글이 이 음과 같으면 그 바이트(1바이트)로.
    나머지 글자 = f4 xx(ID 161~352, 아이콘 xx 74~7B 빈 ID) 를 «좁은 글꼴 필요한 글자» 먼저·자주 쓰는 순으로, 넘치면 f4 C0~DF yy.
    좁은 글꼴(모드 1) = ID < NARROW_K 만(좁은 구간 {F301}·A1/A2 카드 이름 음절이 다 들어가게 K 를 잡음).
  S000 배치: 옛 가나·한자 16×16 칸 + 옛 가나 8×16 칸(아이콘·게임이 덮는 0x9FE~0xB01 빼고)
    → 넓은 글꼴(ID 16개 = 16칸 묶음) · 좁은 글꼴(ID 32개 = 16칸) · 표 · 남는 «글자 모양 4칸» = 캐시 자리.
  X000: 구역마다 오프셋 표 그대로 두고 문자열만 다시 깖(번역 없는 항목은 원래 바이트).
  python tools/kbuild.py [--write]     (--write = work/build/kbuild/ 에 S000.A·X000.A·1ST.BIN 쓰기, 디스크는 따로)"""
import os, sys, re, glob, struct, collections
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bdf, charmap, x000, x000tok as XT, unpack, khook
from poc_open import pack

LOAD = 0x06004000
TR_DIR = os.path.join(ROOT, 'my files', '아르카나')
ICON_XX = {0x00, 0x73} | set(range(0x74, 0x7C)) | set(range(0xE1, 0xE5))   # 00 {g0f2}·73 ▶(메뉴 커서, 12-01 실기 «획»)
PIN_NAMES = '에스텔서클트라이앵글스퀘어톡박숍엄프래시보관함'   # 12-02 실기 «으생에 넣었습니다»: 덱·상자 이름(A0_00383~003BB)은 세이브에 글자 바이트로 복사됨 → 빌드마다 번호가 바뀌면 옛 세이브가 깨짐 → 1바이트 고정(순서 바꾸지 말 것, 뒤에만 덧붙임)                              # 이름 저장 칸(1바이트 4자)에 들어가는 기본 이름 음절 → 1바이트 고정(12-01 실기 «에스공»)
NMAX = 250                                          # 캐시 자리 상한(훅은 mov.l 리터럴, 12-02)
GAME_OVERWRITES = set(range(0x9FE, 0xB02))          # 전투에서 게임이 덮는 칸(5차)

_H = '아이우에오카키쿠케코사시스세소타치츠테토나니누네노하히후헤호마미무메모야유요라리루레로와'
KANA_KO = {}
for row, ko in (('あいうえお', '아이우에오'), ('かきくけこ', '카키쿠케코'), ('がぎぐげご', '가기구게고'), ('さしすせそ', '사시스세소'),
                ('ざじずぜぞ', '자지즈제조'), ('たちつてと', '타치츠테토'), ('だぢづでど', '다지즈데도'), ('なにぬねの', '나니누네노'),
                ('はひふへほ', '하히후헤호'), ('ばびぶべぼ', '바비부베보'), ('ぱぴぷぺぽ', '파피푸페포'), ('まみむめも', '마미무메모'),
                ('やゆよ', '야유요'), ('らりるれろ', '라리루레로'), ('わを', '와오'), ('ぁぃぅぇぉ', '아이우에오'), ('ゃゅょ', '야유요')):
    for a, b in zip(row, ko):
        KANA_KO[a] = b; KANA_KO[chr(ord(a) + 0x60)] = b          # 가타카나
KANA_KO.update({'ん': 'ㄴ', 'ン': 'ㄴ', 'っ': 'ㅅ', 'ッ': 'ㅅ', 'ヴ': '부'})
HANJA_GLOSS = re.compile(r'[（(][一-鿿々〆]+[）)]')   # 전프로젝트 규칙(하스피 12-01): 한자 병기 «한글（漢字）» 지움
SUBST = {' ': '　', '!': '！', '?': '？', '·': '・'}          # 반각 → 게임 글꼴에 있는 전각
EXTRA = set('(),－')                                          # 게임 글꼴에 없는 부호 → 동적 글꼴에 추가


def kana_code(ch):
    t = XT.REV.get(ch)
    return t[0] if t and len(t) == 1 and 0x50 <= t[0] <= 0xF0 else None


# ───────────────────────── 번역 ─────────────────────────
def load_tr():
    rows = []
    for fn in sorted(glob.glob(os.path.join(TR_DIR, 'arcana_*.tsv'))):
        for ln in list(open(fn, encoding='utf-8-sig'))[1:]:
            c = ln.rstrip('\n').split('\t')
            if len(c) >= 4 and c[0]: rows.append(c[:4])
    ex = os.path.join(ROOT, 'data', 'extra_rows.tsv')                    # 12-02: 번역 파일에 없는(가나·한자 없어 안 뽑힌) 원문 칸 — 내 고침
    if os.path.exists(ex):
        rows += [ln.rstrip(chr(10)).split(chr(9))[:4] for ln in open(ex, encoding='utf-8') if ln.strip() and not ln.startswith('#')]
    import qa_common
    NT = qa_common.load_names(os.path.join(ROOT, 'data', 'names.tsv'))      # 이름 기준표(12-01 하스피 «다수와 원문 참고»)
    FIX = [ln.rstrip('\n').split('\t') for ln in open(os.path.join(ROOT, 'data', 'ko_fix.tsv'), encoding='utf-8')
           if ln.strip() and not ln.startswith('#')]                    # 내 고침(하스피 지시: 입수·폭 줄이기)
    def fix(i, ko):
        for rid, a, b in FIX:
            if rid == '*re': ko = re.sub(a, b, ko)
            elif rid in ('*', i): ko = ko.replace(a, b)
        return ko
    return [[i, l, jp, list_pad(i, jp, pad_choices(jp, force_narrow(i, jp, unify_mode(fix(i, qa_common.apply_names(jp, ko, NT))))))] for i, l, jp, ko in rows]


BATTLE_WIDE = {'A0_00363', 'A0_0036E', 'A0_00377', 'A0_0044E', 'A0_00451', 'A0_0048B', 'A0_00574', 'A0_005F3', 'A0_00606', 'A0_00629', 'A0_00638',
               'A0_0045B', 'A0_005EE', 'A0_00568', 'A0_00655'}  # + 지금 모드로 찍는(0x0601E9FC) 조각: 소환 단일 공격 마법 어디에  # 属性効果 一時的 捕獲 敵 味方 習得 発動 全体 地形変化 最大値 効果大


LIST_PAD = {'A0_0093B', 'A0_00945', 'A0_0094F', 'A0_00959', 'A0_00963', 'A0_0096D', 'A0_00977', 'A0_00981', 'A0_0098B', 'A0_00995'}
# 12-02 실기 «힐링 카드 카드·캡처 카드드»: 가이드 카드 목록은 스크롤 때 같은 줄에 덮어 찍음 — 원문은 모두 9칸(전각 공백 채움)
#   → 번역도 원문 폭까지 전각 공백으로 채워 앞 항목 꼬리를 지움


def list_pad(i, jp, ko):
    if i not in LIST_PAD: return ko
    core = ko.rstrip('　'); return core + '　' * max(0, int(_lw(jp) - _lw(core)))


def force_narrow(i, jp, ko):
    """12-02 실기 «글자크기가»(전투 머리 «[불]의적에매우효과 대 / or [불]의스킬발동시킨다»·카드 GET «HP를 50 회복»):
    원본은 한자 조각·한자 글을 넓게(모드 2), 가나 조각을 좁게 찍음 → 한글은 한 화면 안 크기가 들쭉날쭉.
    ① 전투 안내 조각 BATTLE_WIDE ② 좁은 코드 없는 카드 설명({F90080}) ③ 입수 메시지(A3_03092) → 좁게.
    ① 추적(12-02): 전투 안내 함수(1ST 0x06037000~0x06039800)는 조각마다 0x06020DA0(모드 1 좁게+찍기)·0x06020DCC(모드 2 넓게+찍기)를 골라 부름
       → 넓게 부르는 «코드 없는 한자 조각» 11개(work/trace_printers.py). 조각 첫머리 {F301} 이 모드 2 를 덮음. 다른 곳(레벨업·결과 화면)에선 안 씀."""
    if i in ('A0_00636', 'A0_00481') and ko == '': ko = '　'       # を·が 조각: 겹 조사 지우기로 빈 글 → 전투 안내 «스킬발동»·«최대치UP» 붙음 → 한 칸
    if '{F301}' in ko: return ko
    if i in BATTLE_WIDE: return '{F301}' + ko
    if i.startswith('A5_') and ko.startswith('{F90080}'): return '{F90080}{F301}' + ko[8:]
    if i == 'A3_03092': return '{F301}' + ko
    return ko


def pad_choices(jp, ko):
    """«／» 선택지(12-01 실기 «예 / 아니오» 커서가 «아니오»를 덮음): 커서 자리 = 원문 칸 위치 → 선택지마다 원문 칸 수까지 전각 공백 채움"""
    if '／' not in jp or '／' not in ko or '{' in jp: return ko
    J = jp.split('／'); Kp = ko.split('／')
    if len(J) != len(Kp): return ko
    out = []
    for n, (j, k) in enumerate(zip(J, Kp)):
        js, ks = j.rstrip('　'), k.rstrip('　')
        if n == len(J) - 1: out.append(ks + '　' * max(0, len(js) - len(ks)) + j[len(js):]); continue
        out.append(ks + '　' * max(0, len(j) - len(ks)))
    return '／'.join(out)


def unify_mode(ko):
    """12-01 실기 «글자크기도 엉망»: 원문은 한자 넓게({F302})·가나 좁게({F301}) 섞어 찍는데 번역이 그 코드 자리를 따라가
    한 문장 안 한글 크기가 들쭉날쭉 → 좁은·넓은 구간 양쪽에 한글이 있는 문장은 «좁게 통일»(원문 가나 밀도·한 줄 상자 폭).
    끝 모드는 원래대로(뒤에 이어 찍히는 글 영향 없게)."""
    if '{F301}' in ko and '{F302}' not in ko:                          # 12-02 실기 «사용하시겠습니까? 에서 사용만 큼»: 한자 머리(넓게)+{F301}가나 → 전부 좁게
        h = re.match(r'((?:\{F90[0-9A-F]+\}|\{F8[0-9A-F]+\})*)', ko).group(1); pre, _, post = ko[len(h):].partition('{F301}')
        if re.search('[가-힣]', pre) and re.search('[가-힣]', post): return h + '{F301}' + pre + post
        return ko
    if '{F301}' not in ko or '{F302}' not in ko: return ko
    segs = list(segments(ko))
    if not (any(re.search('[가-힣]', p) for p, m in segs if m == 1) and any(re.search('[가-힣]', p) for p, m in segs if m == 2)): return ko
    last = re.findall(r'\{F30[12]\}', ko)[-1]
    body = ko.replace('{F301}', '').replace('{F302}', '')
    head = re.match(r'((?:\{F90[0-9A-F]+\}|\{F8[0-9A-F]+\})*)', body).group(1)         # 머리 제어(얼굴·화자)는 앞에 그대로
    return head + '{F301}' + body[len(head):] + ('{F302}' if last == '{F302}' else '')


PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・～♪'   # 전프로젝트 규칙: 부호 뒤 공백은 빌더에서 지움 — 터스크 build.py 와 같은 목록·방식(1칸만, 2칸 이상 열 맞춤은 둠)
_PR = re.compile('([' + re.escape(PUNCT) + '])[ 　](?![ 　])')


def norm(t):
    return ''.join(p if p.startswith('{') else _PR.sub(lambda m: m.group(1), ''.join(SUBST.get(c, c) for c in HANJA_GLOSS.sub('', p))) for p in re.split(r'(\{[^}]*\})', t))


def segments(t):
    """(글, 모드) 조각 — {F301} 좁은 · {F302} 보통"""
    mode = 2
    for p in re.split(r'(\{[^}]*\})', t):
        if p == '{F301}': mode = 1
        elif p == '{F302}': mode = 2
        elif p and not p.startswith('{'): yield p, mode


class Codec:
    def __init__(self, rows):
        """12-01 하스피 결정: 히라가나 코드 = 한글 음(이름 입력판·힌트), 가타카나 코드 81개 = 자주 쓰는 한글 81자(X000 줄이기),
        나머지 = f4 2바이트(빈도순) → 3바이트."""
        hira = [c for c in range(0x50, 0xF1) if 'ぁ' <= charmap.IDX.get(c + 1, ' ') <= 'ゖ']
        kata = [c for c in range(0x50, 0xF1) if 'ァ' <= charmap.IDX.get(c + 1, ' ') <= 'ヶ']
        self.glyph_of = {}                                     # ID → 글자
        self.kana = {}                                         # 글자 → 1바이트
        for c in hira:
            k = KANA_KO.get(charmap.IDX[c + 1])
            if k:
                self.glyph_of[c - 0x50] = k
                if k not in self.kana: self.kana[k] = c
        freq = collections.Counter(); narrow = set()
        for rid, loc, jp, ko in rows:
            ko = norm(ko)
            for p, mode in segments(ko):
                for ch in p:
                    if self.is_dyn(ch):
                        freq[ch] += 1
                        if mode == 1 or rid[:2] in ('A1', 'A2', 'W0'): narrow.add(ch)
        order = sorted((c for c in freq if c not in self.kana), key=lambda c: (-freq[c], c))
        # 12-01 실기: 이름 저장 칸은 원래 1바이트 4자(エステル) — 기본 이름 음절이 f4 3바이트면 마지막 바이트가 잘려
        #   «에스텔 → 에스공·락·왕». 이름 음절은 1바이트(가타카나 코드 자리)에 먼저 고정.
        pin = [c for c in PIN_NAMES if c not in self.kana and c in freq]
        kf = os.path.join(ROOT, 'data', 'kata_slots.txt')                # 12-02: 가타카나 81칸 영구 고정(세이브 이름 바이트) — 없는 글자는 빈 칸 대신 그대로 두고 뒤로
        if os.path.exists(kf):
            fixed = [l for l in open(kf, encoding='utf-8').read().split(chr(10)) if l and not l.startswith('#')][0]
            assert len(fixed) == len(kata), ('kata_slots 81칸 아님', len(fixed))
            order = list(dict.fromkeys(list(fixed) + [c for c in pin + order if c not in fixed]))
        else:
            order = list(dict.fromkeys(pin + order))
        self.kata = dict(zip(order, kata))                     # 가타카나 코드에 자주 쓰는 글자
        for ch, c in self.kata.items(): self.kana[ch] = c; self.glyph_of[c - 0x50] = ch
        order = order[len(kata):]
        two = [x for x in range(0xC0) if x not in ICON_XX]
        self.id = {}
        for k, ch in enumerate(order):
            self.id[ch] = 161 + two[k] if k < len(two) else 353 + (k - len(two))
        for ch, i in self.id.items(): self.glyph_of[i] = ch
        nmax = max([self.id[c] for c in narrow if c in self.id] + [160])
        self.NARROW_K = (nmax // 32 + 1) * 32
        # 12-02 실기(이름 입력 화면 덱 정보 글씨 깨짐): 화면이 좁은 모드로 찍는 글이 {F301} 없이도 있음 → 훅이 NARROW_K 밖 ID 를
        #   좁은 표 밖에서 읽어 넓은 글자 반쪽·쓰레기를 찍음. S000 빈 칸이 넉넉하니(1,900여 칸) 모든 글자에 좁은 꼴을 둠.
        self.NARROW_K = max(self.NARROW_K, ((max(self.glyph_of) + 1) // 32 + 1) * 32)
        self.NID = max(self.glyph_of) + 1
        print('코덱: 동적 글자 %d (히라가나 음 %d · 가타카나 자리 %d · f4 2바이트 %d · 3바이트 %d) · 좁은 글꼴 ID < %d (필요 %d자)' % (
            len(freq), sum(1 for c in freq if c in self.kana) - len(self.kata), len(self.kata), min(len(order), len(two)),
            max(0, len(order) - len(two)), self.NARROW_K, len(narrow)))

    @staticmethod
    def is_dyn(ch): return '가' <= ch <= '힣' or ch in EXTRA

    def enc(self, t):
        out = bytearray()
        for p in re.split(r'(\{[^}]*\})', norm(t)):
            if not p: continue
            if p.startswith('{'): out += XT.enc(p); continue
            for ch in p:
                if ch in self.kana: out.append(self.kana[ch]); continue
                if ch in self.id:
                    i = self.id[ch]
                    if i < 353: out += bytes([0xF4, i - 161])
                    else: q, r = divmod(i - 353, 240); out += bytes([0xF4, 0xC0 + q, r])
                    continue
                if ch in XT.REV: out += bytes(XT.REV[ch]); continue          # 숫자·영문·부호·남긴 가나
                raise ValueError('인코딩 못 함 %r in %r' % (ch, t[:40]))
        return bytes(out)


# ───────────────────────── 글꼴 그림 ─────────────────────────
def wide_1bpp(ch):
    b = [r & 0xFFFF for r in bdf.bitmap('Galmuri14', ch, 16, 16, top=1)]
    if ch in '()' and any(b):                     # 12-01 실기 «은( 는)»: 여는 괄호는 칸 오른쪽, 닫는 괄호는 칸 왼쪽에 붙임
        m = 0
        for r in b: m |= r
        cols = [x for x in range(16) if m >> (15 - x) & 1]
        sh = (13 - cols[-1]) if ch == '(' else -(cols[0] - 2)
        b = [((r >> sh) if sh >= 0 else (r << -sh)) & 0xFFFF for r in b]
    return b''.join(struct.pack('>H', r) for r in b)


def narrow_1bpp(ch):
    """12-02 하스피 «폰트가 다 쓰레기» → B안: 좁은 글씨 테두리 대신 오른쪽·아래 그림자(훅) — 잉크 7화소(0~6열) 그대로, 열 빼기 없음
    (옛 6화소 열 빼기 = 사→시·카→키·에스텔→에스밀, work/kbuild_bak_1202e.py)"""
    b = [r & 0xFF for r in bdf.bitmap('Galmuri11-Condensed', ch, 8, 16, top=3)]
    m = 0
    for r in b: m |= r
    if not m: return bytes(b)
    used = [x for x in range(8) if m >> (7 - x) & 1]
    sh = used[0]                                     # 잉크 첫 열 = 0
    if used[-1] - sh > 6: sh = used[-1] - 6          # 7화소 넘으면 오른쪽 맞춤(그림자 열 7 비움)
    return bytes(((r << sh) & 0xFF) for r in b)


def render_ref(rows16, narrow=False):
    """훅과 같은 계산(파이썬 기준): 1bpp 16행 → 16×16 화소(0 바탕·1 테두리·2 잉크) · 좁은 = 오른쪽·아래 그림자(12-02)"""
    I = list(rows16) + [0]; px = np.zeros((16, 16), np.uint8); U = 0
    for y in range(16):
        V = U | I[y] | I[y + 1]; H = (V | (V << 1) | (V >> 1)) & 0xFFFF; O = H & ~I[y]
        if narrow: O = ((I[y] >> 1) | U | (U >> 1)) & ~I[y] & 0xFFFF
        for x in range(16):
            bit = 15 - x
            px[y, x] = 2 if I[y] >> bit & 1 else 1 if O >> bit & 1 else 0
        U = I[y]
    return px


# ───────────────────────── S000 배치 ─────────────────────────
def layout(C, S):
    g = open(os.path.join(ROOT, 'work/disc1/1ST.BIN'), 'rb').read()
    T = struct.unpack_from('>928H', g, 0x6F688)
    m0, m1, m2, m3 = T[0:128], T[128:369], T[369:610], T[610:866]
    keep = set()
    for c in m0: keep.add(c)
    for code in range(0x50): keep |= {m1[code], m1[code] + 0x40}
    keep |= {m1[0xF0 + 0] + o for o in (0, 0x40)} if False else set()
    for code in list(range(0x50)) + [0xF1]:
        if code < len(m2): keep |= {m2[code] + o for o in (0, 1, 64, 65)}
    for xx in ICON_XX: keep |= {m3[xx] + o for o in (0, 1, 64, 65)}
    cand = set()
    for code in range(0x50, 0xF1):
        cand |= {m2[code] + o for o in (0, 1, 64, 65)}; cand |= {m1[code], m1[code] + 0x40}
    for xx in range(256):
        if xx not in ICON_XX and 0xF2 + xx <= 0x1EE: cand |= {m3[xx] + o for o in (0, 1, 64, 65)}
    ncell = len(S) // 32
    free = sorted(c for c in cand if c not in keep and c not in GAME_OVERWRITES and c < ncell)
    fs = set(free)
    # 1) 16칸 연속 묶음(글꼴용): 16 정렬 아니어도 됨 — 앞에서부터 연속 구간을 16칸씩 자름
    runs = []; st = None
    for c in free + [None]:
        if st is None: st = c; prev = c; continue
        if c is not None and c == prev + 1: prev = c; continue
        runs.append((st, prev)); st = c; prev = c
    nwide = (C.NID + 15) // 16; nnar = C.NARROW_K // 32
    chunks = []
    for a, b in runs:
        n = (b - a + 1) // 16
        chunks += [a + 16 * k for k in range(n)]
    need_tbl = 3                                              # 표 칸 묶음(아래 크기 계산)
    assert len(chunks) >= nwide + nnar + need_tbl, ('글꼴 자리 모자람', len(chunks), nwide, nnar)
    # 캐시 자리 = 글꼴·표가 안 쓰는 «글자 모양 4칸» — 묶음을 쓰기 전에 많이 남도록: 묶음은 뒤에서부터
    chunks = chunks[::-1]
    fch = chunks[:nwide]; nch = chunks[nwide:nwide + nnar]
    # 12-02 실기 «히포?푸스»: 표(KEY·SLOTC·STAMP…)는 tch[0] 부터 «이어서» 3묶음(48칸)에 씀 — 그런데 묶음을 뒤에서부터 골라
    #   tch 가 내림차순(0x4C0·0x4B0·0x4A0)이라 표가 위쪽 좁은 글꼴 묶음(0x4D0·0x4E0)을 덮음(좁은 글자 11자 쓰레기) → 실제로 이어진 3묶음을 고름
    rest = set(chunks[nwide + nnar:])
    a = max(c for c in rest if c + 16 in rest and c + 32 in rest)
    tch = [a, a + 16, a + 32]
    used = set()
    for c0 in fch + nch + tch: used |= set(range(c0, c0 + 16))
    groups = []
    for code in range(0x50, 0xF1):
        g4 = [m2[code] + o for o in (0, 1, 64, 65)]
        if all(x in fs and x not in used for x in g4): groups.append(m2[code]); used |= set(g4)
    for xx in range(256):
        if xx in ICON_XX or 0xF2 + xx > 0x1EE: continue
        g4 = [m3[xx] + o for o in (0, 1, 64, 65)]
        if all(x in fs and x not in used for x in g4): groups.append(m3[xx]); used |= set(g4)
    for c in free:                                            # 12-02: 남는 빈 칸에서 4칸 짝(짝수 c)도 캐시 자리로
        g4 = [c, c + 1, c + 64, c + 65]
        if c % 2 == 0 and all(x in fs and x not in used for x in g4): groups.append(c); used |= set(g4)
    N = min(NMAX, len(groups)); groups = groups[:N]
    return dict(free=free, fch=fch, nch=nch, tch=tch, slots=groups, N=N, keep=keep)


def make_s000(C, S, L):
    S = bytearray(S)
    for c in L['free']: S[c * 32:c * 32 + 32] = bytes(32)         # 옛 가나·한자 그림 지움
    for i in range(C.NID):
        ch = C.glyph_of.get(i)
        o = L['fch'][i // 16] * 32 + (i % 16) * 32
        S[o:o + 32] = wide_1bpp(ch) if ch else bytes(32)
        if i < C.NARROW_K:
            o = L['nch'][i // 32] * 32 + (i % 32) * 16
            S[o:o + 16] = narrow_1bpp(ch) if ch else bytes(16)
    t0 = L['tch'][0] * 32                                        # 표 칸: KEY N×2 · SLOTC N×2 · STAMP N×4 · FCH · NCH · LUT 32
    N = L['N']
    KEY = t0; SLOTC = KEY + 2 * N; SLOTC += SLOTC % 4; STAMP = SLOTC + 2 * N; STAMP += -STAMP % 4
    FCH = STAMP + 4 * N; NCH = FCH + 2 * len(L['fch']); LUT = NCH + 2 * len(L['nch']); LUT += LUT % 4; END = LUT + 32
    assert END <= t0 + 32 * 16 * 3, '표 칸 넘침'
    assert L['tch'] == [L['tch'][0] + 16 * k for k in range(3)], '표 묶음이 이어져 있지 않음'
    tc = set(range(L['tch'][0], L['tch'][0] + 48)); assert not tc & {c + k for c in L['fch'] + L['nch'] for k in range(16)}, '표가 글꼴 묶음을 덮음'
    S[KEY:KEY + 2 * N] = bytes(2 * N)
    struct.pack_into('>%dH' % N, S, SLOTC, *L['slots'])
    S[STAMP:STAMP + 4 * N] = bytes(4 * N)
    struct.pack_into('>%dH' % len(L['fch']), S, FCH, *L['fch'])
    struct.pack_into('>%dH' % len(L['nch']), S, NCH, *L['nch'])
    S[LUT:LUT + 32] = khook.lut()
    V = khook.VRAM
    return bytes(S), dict(N=N, KEY=V + KEY, SLOTC=V + SLOTC, STAMP=V + STAMP, FCH=V + FCH, NCH=V + NCH, LUT=V + LUT)


# ───────────────────────── X000 ─────────────────────────
BOX_W, BOX_L, NAME_W = 18, 3, 4                    # 대사 상자 18칸×3줄(12-01 실기: 19째 글자는 화면 귀퉁이로 튀어 남음) · 이름 끼워 넣기 4칸
FIT_LOG = []
CARD_W, CARD_L = 14, 3
CARD_OVER = []


def _lw(line):
    mode = 2; w = 0
    for p in re.split(r'(\{[^}]*\})', line):
        if p == '{F301}': mode = 1
        elif p == '{F302}': mode = 2
        elif p == '{F3C8}': w += NAME_W
        elif re.fullmatch(r'\{F4[0-9A-F]{2}\}', p): w += 1               # 정령 아이콘 f4 xx = 1칸
        elif p and not p.startswith('{'): w += len(p) * (0.5 if mode == 1 else 1)
    return w


def fit_lines(ko, W=18, LL=3):
    """12-02 하스피 «넘친 것들»(A3 도움말): 줄을 다른 줄과 합치지 않음 — 넘치는 줄만 띄어쓰기에서 둘로 나누고, 3줄씩 쪽({p})으로 다시 묶음.
    쪽 셋째 줄 끝 = 넘김 아이콘 칸(W−1)."""
    head = re.match(r'((?:\{F9[0-9A-F]+\})*)', ko).group(1); body = ko[len(head):]
    end_p = body.endswith('{p}'); body = body[:-3] if end_p else body
    lines = [ln for pg in body.split('{p}') for ln in pg.split('{n}')]
    out = []
    lim = lambda: W - 1 if len(out) % LL == LL - 1 else W
    for ln in lines:
        while _lw(ln) > lim():
            cut = None
            for m in re.finditer('[ 　]', ln):
                if _lw(ln[:m.start()]) <= lim(): cut = m.start()
            if cut is None: break
            out.append(ln[:cut]); ln = ln[cut + 1:]
        out.append(ln)
    pages = ['{n}'.join(out[i:i + LL]) for i in range(0, len(out), LL)]
    return head + '{p}'.join(pages) + ('{p}' if end_p else '')


def fit_box(rid, jp, ko):
    """A7 대사(원문 줄이 모두 18칸 안)만, 넘치는 쪽만 최소로 고침(12-01 실기 «에»·«하» 찌꺼기):
    번역 줄바꿈은 그대로 두고, 18칸 넘는 줄만 띄어쓰기 자리에서 잘라 남은 말을 다음 줄 앞에 붙임(들어가면) — 안 들어가면 따로 한 줄.
    한 쪽 3줄 넘으면 {p} 로 쪽 나눔. 인용 이어지는 줄 들여쓰기(　)는 원래 쪽 모양대로."""
    jw = max(_lw(x) for x in re.split(r'\{n\}|\{p\}', jp))
    pad = '　　　' in jp                                     # 원문이 전각 공백으로 칸을 채운 고정폭 칸(질문·상점 선택지) — 건드리지 않음
    if rid.startswith('A3') and not pad and jw <= BOX_W:
        k = norm(ko)
        if all(_lw(x) <= (BOX_W - 1 if n % BOX_L == BOX_L - 1 else BOX_W) for pg in k.split('{p}') for n, x in enumerate(pg.split('{n}'))): return ko
        return fit_lines(k, BOX_W, BOX_L)
    if rid.startswith('A7') and jw <= BOX_W: W, LL, paging = BOX_W, BOX_L, True   # 12-02 실기 «큰 효과» 넘침: A3 도움말도 대사 상자
    elif jp.startswith('{F90080}') and jw <= CARD_W: W, LL, paging = CARD_W, CARD_L, False     # 카드 설명 창(12-01 실기): 14칸×3줄, 쪽 넘김 없음
    else: return ko
    k = norm(ko); out = []
    WL = lambda n: W - 1 if paging and n % LL == LL - 1 else W          # 대사 상자 셋째 줄 끝 = 넘김 아이콘 칸(12-01 실기 «때문이다» 아이콘에 겹침)
    allnar = bool(re.match(r'(?:\{F[89][0-9A-F]+\})*\{F301\}', k)) and '{F302}' not in k.rstrip('{F302}').replace('{F302}{p}', '{p}')[:-1]
    LW = (lambda x: _lw('{F301}' + x)) if allnar else _lw              # 통째로 좁은 모드인 글은 모든 줄을 좁은 폭으로(12-01)
    for pg in k.split('{p}'):
        ls = pg.split('{n}')
        if all(LW(x) <= WL(n) for n, x in enumerate(ls)) and len([x for x in ls if x]) <= LL: out.append(pg); continue
        ind = '　' if any(x.startswith('　') for x in ls[1:]) else ''
        lines = []; carry = ''
        for n, x in enumerate(ls):
            had = bool(n and ind and x.startswith(ind))
            if had: x = x[len(ind):]
            pre = ind if had or (n and carry) else ''
            if carry:
                if x == '': lines.append(pre + carry); carry = ''; lines.append(x); continue
                x = carry + '　' + x; carry = ''
            if LW(pre + x) <= WL(len(lines)): lines.append(pre + x); continue
            ws = x.split('　'); cur = ws[0]; k2 = 1
            while k2 < len(ws) and LW(pre + cur + '　' + ws[k2]) <= WL(len(lines)): cur += '　' + ws[k2]; k2 += 1
            lines.append(pre + cur); carry = '　'.join(ws[k2:])
        while carry:
            ws = carry.split('　'); cur = ws[0]; k2 = 1
            while k2 < len(ws) and LW(ind + cur + '　' + ws[k2]) <= WL(len(lines)): cur += '　' + ws[k2]; k2 += 1
            lines.append(ind + cur); carry = '　'.join(ws[k2:])
        while lines and lines[-1] == '' and len(lines) > LL: lines.pop()
        if len(lines) > LL:                     # 3줄 넘으면: 쪽 전체를 다시 흘려 3줄에 들어가면 그쪽(낱말 하나만 다음 쪽으로 가는 것 방지)
            words = []
            for n, x in enumerate(ls):
                if n and ind and x.startswith(ind): x = x[len(ind):]
                words += [w for w in x.split('　') if w]
            rl = []; cur = None
            for w in words:
                lim = WL(len(rl)) - (LW(ind) if rl else 0)
                if cur is None: cur = w
                elif LW(cur) + 1 + LW(w) <= lim: cur += '　' + w
                else: rl.append(cur); cur = w
            if cur is not None: rl.append(cur)
            if len(rl) <= LL and all(LW(x) <= WL(n) for n, x in enumerate(rl)): lines = [x if i == 0 else ind + x for i, x in enumerate(rl)]
        chunks = [lines[i:i + LL] for i in range(0, len(lines), LL)]
        if not paging and len(lines) > LL: CARD_OVER.append((rid, lines))
        new = '{p}'.join('{n}'.join(c) for c in chunks) if paging else '{n}'.join(lines)
        FIT_LOG.append((rid, pg, new)); out.append(new)
    return '{p}'.join(out)


def build_x000(C, rows):
    d = open(os.path.join(ROOT, 'work/disc1/X000.A'), 'rb').read()
    tr = {}
    for rid, loc, jp, ko in rows: tr[jp] = fit_box(rid, jp, ko)
    st = x000.sections(d); out = bytearray(d[:st[0]]); news = []; hit = 0
    for s in range(len(st) - 1):
        S, E = st[s], st[s + 1]; i = S; first = E; tbl = []
        while i < first:
            v = struct.unpack_from('>H', d, i)[0]; i += 2; tbl.append(v)
            if v != 0xFFFF: first = min(first, S + v)
        addrs = sorted(set(S + v for v in tbl if v != 0xFFFF))
        body = bytearray(d[S:first]); remap = {}
        bnd = addrs + [E]
        for k, a in enumerate(addrs):
            e = bnd[k + 1]
            t, j, fin = XT.dec(d, a, e)
            remap[a - S] = len(body)
            if fin and t in tr:
                body += C.enc(tr[t]) + b'\xff' + d[j:e]; hit += 1   # FF 뒤 남는 바이트(채움)도 그대로
            else:
                body += d[a:e]
        newtbl = [v if v == 0xFFFF else remap[v] for v in tbl]
        assert max([v for v in newtbl if v != 0xFFFF] + [0]) < 0xFFFF, ('구역 64 KB 넘침', s)
        struct.pack_into('>%dH' % len(newtbl), body, 0, *newtbl)
        if len(out) % 2: out.append(0)            # 구획 시작은 짝수(위치표 u16 읽기 — 홀수면 주소 오류 예외로 부팅 멈춤, 12-01 실기)
        news.append(len(out)); out += body
    if len(out) % 2: out.append(0)                # 파일 끝도 짝수(원본 68,610 B 처럼)
    struct.pack_into('>%dI' % len(news), out, 0, *news)
    print('X000: 번역 넣은 항목 %d · 크기 %d → %d B (%+d)' % (hit, len(d), len(out), len(out) - len(d)))
    return bytes(out)


def load_wfff():
    """data/wfff_ko.tsv(tools/wfff.py 초안·내 음역) → [(위치, 원문, 한글)]"""
    out = []
    for ln in list(open(os.path.join(ROOT, 'data', 'wfff_ko.tsv'), encoding='utf-8'))[1:]:
        c = ln.rstrip(chr(10)).split(chr(9))
        if len(c) >= 3 and c[0]: out.append((int(c[0], 16), c[1], c[2]))
    return out


def check_wfff_names(rows, WN):
    """12-02 실기 «차임인데 카드엔 차이무»: WFFF(카드·몬스터 이름, 내 음역)와 대사(번역자 표기)가 갈림 → 빌드에서 막음.
    WFFF 원문이 대사 원문에 «낱말로» 나오면(앞뒤가 가나가 아님) 그 대사 한글에 WFFF 한글이 들어 있어야 함."""
    bad = []
    for pos, jp, ko in WN:
        if len(jp) < 2: continue
        pat = re.compile(r'(?<![ァ-ヿぁ-ゟ—ー])' + re.escape(jp) + r'(?![ァ-ヿぁ-ゟ—ー])')
        for rid, l, j, k in rows:
            if pat.search(re.sub(r'\{[^}]*\}', '', j)) and ko not in re.sub(r'\{[^}]*\}', '', k):
                bad.append((hex(pos), jp, ko, rid)); break
    assert not bad, ('WFFF 이름 ≠ 대사 표기 — data/wfff_ko.tsv 고칠 것', bad)


def build_wfff(C, WN):
    """WFFF(몬스터 이름 778, 12-01 실기 «주킬격겠면»): 위치표 874칸(FFFF 그대로) + 이름 다시 깔기(FF 끝) → (풀린, 압축)"""
    d = open(os.path.join(ROOT, 'work/unpack/WFFF'), 'rb').read()
    T = struct.unpack_from('>874H', d, 0)
    body = bytearray(d[:0x6D4]); remap = {}
    for o, jp, ko in WN:
        remap[o] = len(body); body += C.enc(ko) + bytes([0xFF])
    assert set(remap) == set(t for t in T if t != 0xFFFF), 'WFFF 위치 빠짐'
    struct.pack_into('>874H', body, 0, *[t if t == 0xFFFF else remap[t] for t in T])
    assert len(body) <= len(d), ('WFFF 커짐 — TRI.FAT 풀린 크기 고쳐야 함', len(body), len(d))
    body += bytes(len(d) - len(body))                        # 풀린 크기 = 원래(TRI.FAT 그대로)
    P = pack(bytes(body)); assert unpack.unpack(P)[0] == bytes(body)
    assert len(P) <= os.path.getsize(os.path.join(ROOT, 'work/disc1/WFFF.A')), 'WFFF.A 압축이 원래보다 큼'
    print('WFFF: 이름 %d · 풀린 %d → %d B · 압축 %d B (원래 %d)' % (len(WN), len(d), len(body), len(P), os.path.getsize(os.path.join(ROOT, 'work/disc1/WFFF.A'))))
    return bytes(body), P


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = load_tr()
    WN = load_wfff(); check_wfff_names(rows, WN)
    C = Codec(rows + [['W0_%04X' % o, 'WFFF', jp, ko] for o, jp, ko in WN])     # 몬스터 이름(목록에선 좁은 글꼴)
    S = open(os.path.join(ROOT, 'work/unpack/S000'), 'rb').read()
    L = layout(C, S)
    S2, A = make_s000(C, S, L)
    print('S000: 넓은 글꼴 묶음 %d · 좁은 %d · 캐시 자리 N=%d · 빈 칸 %d' % (len(L['fch']), len(L['nch']), L['N'], len(L['free'])))
    code, lab = khook.build(A['N'], A['KEY'], A['STAMP'], A['SLOTC'], A['FCH'], A['NCH'], A['LUT'])
    g = khook.patch_1st(open(os.path.join(ROOT, 'work/disc1/1ST.BIN'), 'rb').read(), code, lab)
    # 12-02 전투 안내 «[X]의 AT를 일시적에 다운» — 一時的 뒤 に(0x88) 은 이 함수 상수 칸 0x060381AC 하나(세 곳 같이 씀) → 　(0x0E), 一時的 = «일시적으로»
    g = bytearray(g); o = 0x060381AC - 0x06004000
    assert struct.unpack_from('>H', g, o)[0] == 0x0088; struct.pack_into('>H', g, o, 0x000E); g = bytes(g)
    X = build_x000(C, rows)
    W, WA = build_wfff(C, WN)
    import gfx_places                                                  # 장소 이름 그림 글자(12-01, 하스피 승인) — 풀린 크기 같음, 압축본 원래 크기 안
    GF, _ = gfx_places.build(); GA = {}
    for fn, d in GF.items():
        Pg = pack(bytes(d)); assert unpack.unpack(Pg)[0] == bytes(d)
        lim = os.path.getsize(os.path.join(ROOT, 'work/disc1', fn + '.A')); assert len(Pg) <= lim, (fn, len(Pg), lim)
        GA[fn] = Pg
    print('그림 글자: %s' % ' · '.join('%s %d/%d' % (fn, len(p), os.path.getsize(os.path.join(ROOT, 'work/disc1', fn + '.A'))) for fn, p in sorted(GA.items())))
    P = pack(S2); assert unpack.unpack(P)[0] == S2
    SA = os.path.getsize(os.path.join(ROOT, 'work/disc1/S000.A'))
    print('S000.A 압축 %d B (원래 %d)' % (len(P), SA))
    if '--write' in sys.argv:
        out = os.path.join(ROOT, 'work', 'build', 'kbuild'); os.makedirs(out, exist_ok=True)
        open(os.path.join(out, 'S000'), 'wb').write(S2); open(os.path.join(out, 'S000.A'), 'wb').write(P)
        open(os.path.join(out, 'X000.A'), 'wb').write(X); open(os.path.join(out, '1ST.BIN'), 'wb').write(g)
        open(os.path.join(out, 'WFFF'), 'wb').write(W); open(os.path.join(out, 'WFFF.A'), 'wb').write(WA)
        for fn, Pg in GA.items(): open(os.path.join(out, fn + '.A'), 'wb').write(Pg)
        import json; json.dump(dict(A=A, lab=lab, NID=C.NID, NARROW_K=C.NARROW_K, glyph_of={str(k): v for k, v in C.glyph_of.items()}),
                               open(os.path.join(out, 'layout.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('→', out)
    return C, L, S2, A, g, X


if __name__ == '__main__':
    main()
