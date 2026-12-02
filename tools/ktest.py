# -*- coding: utf-8 -*-
r"""아르카나 한글 캐시 훅 시뮬레이터 검증 (2026-12-01, 하스피 «시뮬레이터로 훅 검증해»)
  입력 = work/build/kbuild/(1ST.BIN·S000·layout.json, tools/kbuild.py --write 결과) + 받은 스테이트 u1201(RAM·VRAM 바탕)
  DrawChar(0x0601FDF8) 는 대역: «칸 찾기 0x0601FF68(모드 @MODEVAR, 코드 r4)» 를 불러 결과를 LOG 에 적기만.
  검사: ① 가나 1바이트 → 캐시 칸·그림(파이썬 기준 계산과 화소 일치) ② 0x50 아래·모드 0·3 → 원래 표 값
        ③ f4 2바이트·3바이트(포인터 +2/+3) ④ 아이콘 f4 74·E1 → 원래 칸, 모드 되돌림 ⑤ 모드 1 좁은 글꼴 2칸만
        ⑥ 같은 글자 다시 = 같은 칸(적중) ⑦ LRU: N+α 글자 뒤 가장 오래된 칸 재사용 ⑧ r8~r14·스택 보존
  python tools/ktest.py"""
import os, sys, json, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2sim, sh2asm, khook, kbuild as K

B = os.path.join(ROOT, 'work', 'build', 'kbuild')
LOGA = 0x060FF000                      # 대역 DrawChar 기록 자리(시뮬레이터 안에서만)
STACK = 0x060FE000
RET = 0x060FF800                       # 호출 끝 표식 주소
fails = []


def check(name, ok, info=''):
    print(('  OK  ' if ok else '  ❌  ') + name + ('' if ok else '  ' + str(info)))
    if not ok: fails.append(name)


def setup():
    g = open(os.path.join(B, '1ST.BIN'), 'rb').read()
    S = open(os.path.join(B, 'S000'), 'rb').read()
    L = json.load(open(os.path.join(B, 'layout.json'), encoding='utf-8'))
    H = bytearray(open(os.path.join(ROOT, 'work/mem/u1201/WorkRAMH.bin'), 'rb').read())
    H[0x4000:0x4000 + len(g)] = g
    V = bytearray(open(os.path.join(ROOT, 'work/mem/u1201/VDP2_VRAM.bin'), 'rb').read())
    V[0x60000:0x60000 + len(S)] = S
    stub = sh2asm.assemble(f'''
      sts.l pr,@-r15
      mov r4,r5
      extu.b r5,r5
      mov.l #{khook.MODEVAR},r1
      mov.b @r1,r4
      mov.l #0x0601FF68,r0
      jsr @r0
      nop
      mov.l #{LOGA},r1
      mov.w r0,@r1
      lds.l @r15+,pr
      rts
      nop
    ''', khook.DRAWCHAR)
    H[khook.DRAWCHAR - 0x06000000:khook.DRAWCHAR - 0x06000000 + len(stub)] = stub
    H[RET - 0x06000000:RET - 0x06000000 + 2] = b'\x00\x09'
    M = sh2sim.Mem(); M.map(0x06000000, H); M.map(0x25E00000, V)
    T = struct.unpack_from('>928H', g, 0x6F688)
    return M, L, T


def call(M, pc, regs):
    sentinel = {8: 0x11111108, 9: 0x22222209, 10: 0x3333330A, 11: 0x4444440B, 12: 0x5555550C, 13: 0x6666660D, 14: 0x7777770E}
    r = dict(sentinel); r.update(regs); r[15] = STACK
    c = sh2sim.CPU(M, pc, r, stack_top=STACK); c.pr = RET
    c.run(RET)
    keep = all(c.r[k] == v for k, v in sentinel.items()) and c.r[15] == STACK
    return c, keep


def cells_px(M, c, narrow=False):
    px = np.zeros((16, 16), np.uint8)
    for k, o in enumerate((0, 1, 64, 65)):
        base = 0x25E60000 + (c + o) * 32
        for y in range(8):
            for xb in range(4):
                b = M.r8(base + y * 4 + xb)
                px[(k // 2) * 8 + y, (k % 2) * 8 + xb * 2] = b >> 4
                px[(k // 2) * 8 + y, (k % 2) * 8 + xb * 2 + 1] = b & 15
    return px


def ref_wide(ch): return K.render_ref([struct.unpack('>H', K.wide_1bpp(ch)[2 * y:2 * y + 2])[0] for y in range(16)])
def ref_narrow(ch): return K.render_ref([b << 8 for b in K.narrow_1bpp(ch)], narrow=True)[:, :8]


def lk(M, mode, code):
    c, keep = call(M, 0x0601FF68, {4: mode, 5: code})
    return c.r[0] & 0xFFFF, keep


def f4(M, mode, data):
    """F4H(r4 = f4 뒤 바이트 포인터) → (반환 포인터 증가, LOG 칸, 모드 되돌림, 보존)"""
    buf = 0x060FF100
    for k, b in enumerate(data): M.w8(buf + k, b)
    M.w8(khook.MODEVAR, mode); M.w16(LOGA, 0xEEEE)
    c, keep = call(M, 0x0601FDBC, {4: buf})
    return c.r[0] - buf, M.r16(LOGA), M.r8(khook.MODEVAR), keep


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    M, L, T = setup()
    A = L['A']; G = {int(k): v for k, v in L['glyph_of'].items()}; slots = set()
    S000 = open(os.path.join(B, 'S000'), 'rb').read()
    N = A['N']; slot_list = struct.unpack_from('>%dH' % N, S000, A['SLOTC'] - 0x25E60000); slots = set(slot_list)
    T = struct.unpack_from('>928H', open(os.path.join(ROOT, 'work/disc1/1ST.BIN'), 'rb').read(), 0x6F688)   # 12-02: 원본 디스크 표와 대조(빌드 표는 훅에 덮인 칸이 있음)
    m0, m1, m2, m3 = T[0:128], T[128:369], T[369:610], T[610:866]
    print('캐시 자리 N=%d · 넓은 글꼴 ID %d · 좁은 글꼴 ID < %d' % (N, L['NID'], L['NARROW_K']))

    print('① 가나 1바이트(모드 2)')
    code = next(c for c in range(0x50, 0xF1) if G.get(c - 0x50) == '아')
    c, keep = lk(M, 2, code)
    check('あ(0x%02X) → 캐시 칸' % code, c in slots, hex(c))
    check('あ 그림 = «아» 기준 계산', (cells_px(M, c) == ref_wide('아')).all())
    check('레지스터 r8~r14·스택 보존(LK)', keep)
    kc = next(c for c in range(0x50, 0xF1) if 'ァ' <= K.charmap.IDX.get(c + 1, ' ') <= 'ヶ')
    c2, _ = lk(M, 2, kc)
    check('가타카나 0x%02X → «%s» 그림' % (kc, G[kc - 0x50]), (cells_px(M, c2) == ref_wide(G[kc - 0x50])).all())

    print('② 원래 경로')
    for mode, code, want in ((2, 0x01, m2[0x01]), (2, 0x4A, m2[0x4A]), (1, 0x20, m1[0x20]), (0, 0x55, m0[0x55]), (3, 0x76, m3[0x76])):
        got, keep = lk(M, mode, code)
        check('모드 %d 코드 0x%02X → 원래 표 0x%X' % (mode, code, want), got == want and keep, hex(got))

    print('③ f4 2바이트·3바이트')
    for data, idv in (([0x05], 161 + 0x05), ([0x72], 161 + 0x72), ([0x80], 161 + 0x80), ([0xC0, 0x00], 353), ([0xC1, 0x10], 353 + 240 + 16)):
        if idv not in G: print('  (ID %d 글자 없음 — 건너뜀)' % idv); continue
        adv, cell, mode_after, keep = f4(M, 2, data)
        check('f4 %s → ID %d «%s» · 포인터 +%d' % (' '.join('%02X' % b for b in data), idv, G[idv], len(data) + 0),
              adv == len(data) and cell in slots and (cells_px(M, cell) == ref_wide(G[idv])).all() and mode_after == 2 and keep,
              (adv, hex(cell), mode_after, keep))

    print('④ 아이콘(모드 3 원래 표, 모드 되돌림)')
    for xx in (0x00, 0x73, 0x74, 0x7B, 0xE1, 0xE4):
        adv, cell, mode_after, keep = f4(M, 2, [xx])
        check('f4 %02X → 원래 칸 0x%X' % (xx, m3[xx]), adv == 1 and cell == m3[xx] and mode_after == 2 and keep, (adv, hex(cell), mode_after))

    print('⑤ 모드 1 좁은 글꼴')
    nid = next(i for i in range(161, L['NARROW_K']) if i in G and '가' <= G[i] <= '힣')
    code = next(c for c in range(0x50, 0xF1) if G.get(c - 0x50) == '이')
    before = None
    c1, keep = lk(M, 1, code)
    px = cells_px(M, c1)
    check('い(모드 1) → 좁은 «이» 왼쪽 2칸', c1 in slots and (px[:, :8] == ref_narrow('이')).all() and keep)
    adv, cell, mode_after, keep = f4(M, 1, [nid - 161])
    check('f4 %02X(모드 1) → 좁은 «%s»' % (nid - 161, G[nid]), adv == 1 and (cells_px(M, cell)[:, :8] == ref_narrow(G[nid])).all() and mode_after == 1)
    cw, _ = lk(M, 2, code)
    check('같은 글자 모드 1·2 는 다른 칸(열쇠에 모드)', cw != c1, (hex(cw), hex(c1)))

    print('⑥ 적중')
    a1, _ = lk(M, 2, 0x60); a2, _ = lk(M, 2, 0x60)
    check('같은 글자 두 번 → 같은 칸', a1 == a2)

    print('⑦ LRU')
    M2, _, _ = setup()
    NW = N - khook.WIDE_START
    M2.w8(khook.MODEVAR, 1); _, ncell, _, _ = f4(M2, 1, [nid - 161])            # 좁은 글자 하나 먼저
    ids = [i for i in sorted(G) if i >= 161 and i < 353 and '가' <= G[i] <= '힣'][:NW]
    first = {}
    for i in ids:
        M2.w8(khook.MODEVAR, 2); _, cell, _, _ = f4(M2, 2, [i - 161]); first[i] = cell
    check('넓은 %d자 모두 서로 다른 칸' % NW, len(set(first.values())) == len(ids), len(set(first.values())))
    _, hit, _, _ = f4(M2, 2, [ids[0] - 161])                   # ids[0] 을 최근으로
    extra = [i for i in sorted(G) if i >= 353 and '가' <= G[i] <= '힣'][:1]
    q, r = divmod(extra[0] - 353, 240)
    _, ev, _, _ = f4(M2, 2, [0xC0 + q, r])
    check('적중 갱신된 첫 글자는 남고 «두 번째로 오래된» 칸을 재사용', hit == first[ids[0]] and ev == first[ids[1]], (hex(hit), hex(ev), hex(first[ids[1]])))
    check('밀려난 칸에 새 글자 «%s»' % G[extra[0]], (cells_px(M2, ev) == ref_wide(G[extra[0]])).all())
    _, ncell2, _, _ = f4(M2, 1, [nid - 161])
    check('넓은 글자가 아무리 들어와도 좁은 글자 칸은 그대로(12-02 칸 나눔)', ncell2 == ncell and ncell not in first.values(), (hex(ncell), hex(ncell2)))

    print('⑧ 이름 입력판 L·R(12-02 실기 «머리줄·이름 깨짐»)')
    M3, _, _ = setup(); RID = {v: k for k, v in sorted(G.items(), reverse=True)}
    def draw(ch):
        i = RID[ch]
        if i < 161: c, _ = lk(M3, 2, 0x50 + i); return c
        if i < 353: return f4(M3, 2, [i - 161])[1]
        q, r = divmod(i - 353, 240); return f4(M3, 2, [0xC0 + q, r])[1]
    g1 = open(os.path.join(ROOT, 'work/disc1/1ST.BIN'), 'rb').read()
    pages = [[G[b - 0x50] for b in g1[a - 0x06004000:a - 0x06004000 + 72] if 0x50 <= b <= 0xF0 and (b - 0x50) in G] for a in (0x06073E34, 0x06073E7C)]
    head = [ch for ch in '이름을입력해주세요에스텔' if ch in RID]
    before = {ch: draw(ch) for ch in head}
    for pg in pages + pages[:1]:
        for ch in pg: draw(ch)
    moved = [ch for ch in head if draw(ch) != before[ch]]
    check('한글1→한글2→한글1 뒤에도 머리줄·이름 칸 그대로', not moved, moved)

    print('⑨ 화면에 보이는 칸은 안 내보냄(12-02 실기 «탭 이름 은회·은힐»)')
    M4, _, _ = setup()
    for i in range(4096): M4.w16(khook.MAP3 + 4 * i, 0)
    narrow_ids = [i for i in sorted(G) if 161 <= i < 353 and '가' <= G[i] <= '힣']
    def nd(i):
        M4.w8(khook.MODEVAR, 1); return f4(M4, 1, [i - 161])[1]
    tab = narrow_ids[:2]; tcell = [nd(i) for i in tab]
    for k, c in enumerate(tcell): M4.w16(khook.MAP3 + 4 * (100 + k), 0x3000 + c)       # 탭 글자가 맵에 찍혀 있음
    for i in narrow_ids[2:2 + 80]: nd(i)                                               # 좁은 글자 80자(좁은 칸 48 넘김)
    check('좁은 글자 80자 뒤에도 화면의 탭 글자 칸 그대로', [nd(i) for i in tab] == tcell, ([hex(x) for x in tcell],))
    for k in range(48): M4.w16(khook.MAP3 + 4 * (200 + k), 0x3000 + struct.unpack_from('>%dH' % N, S000, A['SLOTC'] - 0x25E60000)[k])
    c_new = nd(narrow_ids[150])
    check('좁은 칸이 전부 화면에 보여도 멈추지 않고 칸을 내줌', c_new != 0xEEEE, hex(c_new))

    print('\n결과: %s' % ('전부 통과' if not fails else '실패 %d — %s' % (len(fails), fails)))
    return not fails


if __name__ == '__main__':
    sys.exit(0 if main() else 1)
