# -*- coding: utf-8 -*-
r"""아르카나 한글 동적 캐시 훅 (2026-12-01, docs 9차·10차 설계)

  인코딩(12-01 하스피 «가나는 한글 음으로»): 바이트 0x50~0xF0 = ID 0~160 = 그 가나의 한글 음(あ→아, 이름 입력판·수수께끼 힌트 코드 그대로)
          · f4 xx(xx 00~BF, 아이콘·기호 00·73~7B 빼고) = ID 161+xx · f4 xx yy(xx C0~DF, yy 00~EF) = ID 353+(xx−C0)·240+yy
          아이콘·기호 f4 00·73(▶ 커서, 12-01 옵션 화면 «획»)·74~7B·E1~E4 는 원래대로(모드 3 → DrawChar).
  ① 칸 찾기 0x0601FF68(R4 모드, R5 코드 → R0 칸) 를 LK 로: 모드 1·2 이고 (코드 0x50~0xF0 또는 0xF2=확장 표식) 이면 캐시,
     아니면 원래 표 4개(모드 0~3) 그대로 읽음(아이콘 낱말·0x50 아래 코드의 표 낱말은 1ST.BIN 에 그대로 둠).
  ② f4 처리기 0x0601FDBC 를 F4H 로: 아이콘이면 원래대로, 한글이면 ID 를 KID 에 두고 «모드 안 바꾸고» DrawChar(0xF2).
  캐시(LRU, N 자리, 12-02 좁은 0~47·넓은 48~ 따로 내보냄): 열쇠 = ID·2 + (모드1?1:0) + 1 (0 = 빈 자리 → S000 다시 실려도 맞음) · 찍을 때마다 1bpp → 4bpp 다시 그림
     (바탕 0 · 테두리 1 = 8방향 팽창(넓은) / 오른쪽·아래 그림자(좁은, 12-02 하스피 B안) · 잉크 2) → 표가 틀려도 글자는 안 틀림.
  1bpp 글꼴(넓은 16×16 32 B / 좁은 8×16 16 B)·표(KEY·STAMP·SLOTC·FCH·NCH) = S000 안 옛 가나·한자 칸(VRAM 0x25E60000+칸×32).
  코드 = 1ST.BIN 안 옛 가나·한자 표 낱말 자리 A 0x06073A0A~0x06073C34 (아이콘 낱말 0x06073C34~ 는 건드리지 않음).
  KID·CLK = C 구역 0x06073D16~ (RAM, 옛 f4 E5~ 표 낱말)."""
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import sh2asm

LOAD = 0x06004000
REG_A = (0x06073A0A, 0x06073C32)            # 12-02 실기 «옵션 커서 깨짐»: 끝 0x06073C32 = 모드3 표 m3[0x73](▶ 커서) 낱말 — 본체가 여기까지 자라 덮었음 → 끝을 그 앞으로
REG_C = (0x06073D16, 0x06073D4C)
REG_D = (0x06073828, 0x0607396A)            # 옛 모드1 가나 표 낱말 → F4H
KID = 0x06073D18
CLK = 0x06073D1C
VRAM = 0x25E60000
DRAWCHAR = 0x0601FDF8
MODEVAR = 0x0608C4C7
MAP3 = 0x25E7C002              # (12-02 실기 «메뉴 글자 전부 같은 글자»: 맵 64×64 전체를 보면 화면 밖에 남은 옛 글자 때문에 거의 모든 칸이 «보임» → 화면 44×28 만 · 새로 고친 칸은 시각 +1)
# 12-02 실기 «탭 이름 은회·은힐»: NBG3 맵(2낱말, 64×64) 둘째 낱말 = 글자 칸 0x3000+칸 — 내보낼 칸이 화면에 보이면 건너뜀(VIS)
TBLS = (0x06073688, 0x06073788, 0x0607396A, 0x06073B4C)
NARROW_SLOTS = 48             # 좁은 글자 칸 = 0~47
WIDE_START = 24               # 12-02 실기 «L·R 로 글자판 바꾸면 머리줄·이름 깨짐»: 넓은 칸 = 24~N-1(127칸) — 한글1·2 판 112자+머리줄·이름이 넓은 103칸을 넘어 LRU 가 화면 위 글자를 밀어냄 → 24~47 은 좁은·넓은 같이 씀
# 12-02: 캐시 앞 48칸 = 좁은 글자만 내보냄, 나머지 = 넓은 글자만(글자판이 화면의 좁은 글씨를 밀어내던 문제)
EXT0 = 353                     # 3바이트 첫 ID (2바이트 = f4 00~BF → ID 161~352, 아이콘 74~7B 는 빈 ID)


def source(N, KEY, STAMP, SLOTC, FCH, NCH, LUT, ORIGD=0, VIS=0):
    NN = NARROW_SLOTS; WS = WIDE_START
    """VRAM 표 주소(절대)들을 받아 어셈블리 글."""
    return f'''
LK:
  extu.b r4,r4
  extu.w r5,r5
  mov r4,r0
  cmp/eq #1,r0
  bt kor
  cmp/eq #2,r0
  bf orig
kor:
  mov r5,r3
  add #-80,r3
  mov #-95,r1
  extu.b r1,r1
  cmp/hs r1,r3
  bf cache
  add #1,r1
  cmp/eq r1,r3
  bf orig
  mov.l #{KID},r1
  mov.w @r1,r3
  bra cache
  extu.w r3,r3
orig:
  mov.l #{ORIGD},r1
  jmp @r1
  nop
cache:
  sts.l pr,@-r15
  mov.l r8,@-r15
  mov.l r9,@-r15
  mov.l r10,@-r15
  mov.l r11,@-r15
  mov.l r12,@-r15
  mov.l r13,@-r15
  mov r4,r9
  add #-1,r9
  mov r3,r6
  shll r6
  add #2,r6
  sub r9,r6
  mov.l #{KEY},r7
  mov #0,r2
  mov.l #{N},r1
search:
  mov.w @r7+,r0
  extu.w r0,r0
  cmp/eq r6,r0
  bt hit
  add #1,r2
  dt r1
  bf search
  mov.l #{STAMP},r7
  mov #{WS},r2
  mov.l #{N},r10
  tst r9,r9
  bf lpre
  mov #0,r2
  mov #{NN},r10
lpre:
  mov r2,r11
  mov #0,r12
lsel:
  mov r2,r1
  shll2 r1
  add r7,r1
  mov.l @r1,r0
  mov r2,r1
  add #1,r1
lru:
  mov r1,r8
  shll2 r8
  add r7,r8
  mov.l @r8,r8
  cmp/hs r0,r8
  bt lnext
  mov r8,r0
  mov r1,r2
lnext:
  add #1,r1
  cmp/hs r10,r1
  bf lru
  mov.l #{VIS},r0
  jsr @r0
  nop
  bf lsok
  mov r11,r2
  bra lsel
  nop
lsok:
  mov.l #{KEY},r7
  mov r2,r0
  shll r0
  mov.w r6,@(r0,r7)
hit:
  mov.l #{CLK},r7
  mov.l @r7,r0
  add #1,r0
  mov.l r0,@r7
  mov.l #{STAMP},r7
  mov r2,r1
  shll2 r1
  add r7,r1
  mov.l r0,@r1
  mov.l #{SLOTC},r7
  mov r2,r0
  shll r0
  mov.w @(r0,r7),r13
  extu.w r13,r13
  mov r3,r0
  tst r9,r9
  bt nsrc
  shlr2 r0
  shlr2 r0
  shll r0
  mov.l #{FCH},r7
  mov.w @(r0,r7),r1
  extu.w r1,r1
  mov r3,r0
  and #15,r0
  add r0,r1
  shll2 r1
  shll2 r1
  bra srcok
  shll r1
nsrc:
  shlr2 r0
  shlr2 r0
  shlr r0
  shll r0
  mov.l #{NCH},r7
  mov.w @(r0,r7),r1
  extu.w r1,r1
  shll2 r1
  shll2 r1
  shll r1
  mov r3,r0
  and #31,r0
  shll2 r0
  shll2 r0
  add r0,r1
srcok:
  mov.l #{VRAM},r7
  add r7,r1
  mov r13,r2
  shll2 r2
  shll2 r2
  shll r2
  add r7,r2
  mov.l #{LUT},r3
  bsr rd
  nop
  mov r0,r7
  mov #0,r6
  mov #16,r8
row:
  mov #0,r12
  mov r8,r0
  cmp/eq #1,r0
  bt nod
  bsr rd
  nop
  mov r0,r12
nod:
  tst r9,r9
  bt nar
  mov r6,r11
  or r7,r11
  or r12,r11
  mov r11,r4
  mov r11,r0
  shll r0
  bra sh2
  or r0,r11
nar:
  mov r7,r11
  shlr r11
  or r6,r11
  mov r6,r4
sh2:
  shlr r4
  or r4,r11
  not r7,r0
  and r0,r11
shok:
  mov r7,r6
  mov r7,r4
  shlr8 r4
  shlr2 r4
  shlr2 r4
  mov r11,r5
  shlr8 r5
  shlr2 r5
  shlr2 r5
  bsr nib
  nop
  mov.w r0,@(0,r2)
  mov r7,r4
  shlr8 r4
  mov r11,r5
  shlr8 r5
  bsr nib
  nop
  mov.w r0,@(2,r2)
  tst r9,r9
  bt skipr
  mov r2,r10
  add #32,r10
  mov r7,r4
  shlr2 r4
  shlr2 r4
  mov r11,r5
  shlr2 r5
  shlr2 r5
  bsr nib
  nop
  mov.w r0,@r10
  mov r7,r4
  mov r11,r5
  bsr nib
  add #2,r10
  mov.w r0,@r10
skipr:
  add #4,r2
  mov r8,r0
  cmp/eq #9,r0
  bf nh
  mov.l #0x7E0,r0
  add r0,r2
nh:
  mov r12,r7
  dt r8
  bf row
  mov r13,r0
  mov.l @r15+,r13
  mov.l @r15+,r12
  mov.l @r15+,r11
  mov.l @r15+,r10
  mov.l @r15+,r9
  mov.l @r15+,r8
  lds.l @r15+,pr
  rts
  nop
rd:
  tst r9,r9
  bt rdn
  mov.w @r1+,r0
  rts
  extu.w r0,r0
rdn:
  mov.b @r1+,r0
  extu.b r0,r0
  rts
  shll8 r0
nib:
  mov r4,r0
  and #15,r0
  shll r0
  mov.w @(r0,r3),r4
  mov r5,r0
  and #15,r0
  shll r0
  mov.w @(r0,r3),r0
  extu.w r0,r0
  shlr r0
  rts
  or r4,r0
F4H:
  sts.l pr,@-r15
  mov.l r8,@-r15
  mov.l r9,@-r15
  mov.l r10,@-r15
  mov r4,r8
  mov.b @r8+,r4
  extu.b r4,r4
  tst r4,r4
  bt icon
  mov r4,r0
  add #-115,r0
  mov #9,r1
  cmp/hs r1,r0
  bf icon
  mov r4,r0
  add #-128,r0
  add #-97,r0
  mov #4,r1
  cmp/hs r1,r0
  bf icon
  mov r4,r0
  mov #-64,r1
  extu.b r1,r1
  cmp/hs r1,r0
  bt ext
  mov #-95,r1
  extu.b r1,r1
  mov r4,r3
  bra kdraw
  add r1,r3
ext:
  mov.b @r8+,r1
  extu.b r1,r1
  add #-128,r0
  add #-64,r0
  mov r0,r3
  shll8 r3
  shll2 r0
  shll2 r0
  sub r0,r3
  add r1,r3
  mov.l #{EXT0},r1
  add r1,r3
kdraw:
  mov.l #{KID},r1
  mov.w r3,@r1
  mov.l #{DRAWCHAR},r0
  jsr @r0
  mov #-14,r4
  bra done
  nop
icon:
  mov.l #{MODEVAR},r9
  mov.b @r9,r10
  mov #3,r1
  mov.b r1,@r9
  mov.l #{DRAWCHAR},r0
  jsr @r0
  nop
  mov.b r10,@r9
done:
  mov r8,r0
  mov.l @r15+,r10
  mov.l @r15+,r9
  mov.l @r15+,r8
  lds.l @r15+,pr
  rts
  nop
VIS:
  add #1,r12
  mov r10,r0
  sub r11,r0
  cmp/hi r0,r12
  bt vno
  mov.l #{SLOTC},r1
  mov r2,r0
  shll r0
  mov.w @(r0,r1),r13
  extu.w r13,r13
  mov.w #0x3000,r0
  add r0,r13
  mov.l #{MAP3},r1
  mov #28,r8
vrow:
  mov #44,r4
vlp:
  mov.w @r1,r0
  extu.w r0,r0
  cmp/eq r13,r0
  bt vyes
  dt r4
  bf/s vlp
  add #4,r1
  add #80,r1
  dt r8
  bf vrow
vno:
  rts
  clrt
vyes:
  mov.l #{CLK},r1
  mov.l @r1,r0
  add #1,r0
  mov.l r0,@r1
  mov.l #{STAMP},r1
  mov r2,r8
  shll2 r8
  add r8,r1
  mov.l r0,@r1
  rts
  sett
ORIGD:
  mov r4,r0
  cmp/eq #3,r0
  bf og
  tst r5,r5
  bf og
  mov.w #0x260,r0
  rts
  nop
og:
  mov.l #TBLS,r1
  mov r4,r0
  shll2 r0
  mov.l @(r0,r1),r1
  mov r5,r0
  shll r0
  mov.w @(r0,r1),r0
  rts
  extu.w r0,r0
TBLS:
  .long {TBLS[0]}
  .long {TBLS[1]}
  .long {TBLS[2]}
  .long {TBLS[3]}
'''


def labels_of(src, base):
    """sh2asm 은 라벨 주소를 안 돌려줌 → 같은 규칙으로 다시 셈."""
    import re
    pc = base; lab = {}
    for raw in src.split('\n'):
        s = raw.split(';')[0].strip()
        if not s: continue
        m = re.match(r'^(\w+):$', s)
        if m: lab[m.group(1)] = pc; continue
        pc += 4 if s.startswith('.long') else 2
    return lab


def lut():
    return b''.join(struct.pack('>H', sum(2 << (12 - 4 * i) for i in range(4) if n & (8 >> i))) for n in range(16))


def build(N, KEY, STAMP, SLOTC, FCH, NCH, LUT):
    """→ ({주소: 바이트}, 라벨) — 본체(LK·캐시·그리기) = A 구역, F4H = D 구역"""
    # 12-02 실기 «스킬 칸 깨짐»: 원래 표 읽기를 D 구역(ORIGD)으로 옮김 — 모드3 표 m3[0]({g0f2} 아이콘, 원래 칸 0x260)이
    #   A 구역 본체에 덮여 f4 00 이 쓰레기 칸을 찍었음 → ORIGD 가 모드3·코드0 = 0x260. TBLS 도 D 구역(4 정렬 — 12-02 «옵션 날아감» 주소 오류).
    src0 = source(N, KEY, STAMP, SLOTC, FCH, NCH, LUT)
    i = src0.index('F4H:')
    f4 = src0[i:]
    if labels_of(f4, REG_D[0])['TBLS'] % 4: f4 = f4.replace('\nTBLS:', '\n  nop\nTBLS:')
    lab = labels_of(f4, REG_D[0]); assert lab['TBLS'] % 4 == 0, ('TBLS 4 정렬 아님', hex(lab['TBLS']))
    src1 = source(N, KEY, STAMP, SLOTC, FCH, NCH, LUT, ORIGD=lab['ORIGD'], VIS=lab['VIS']); main = src1[:src1.index('F4H:')]
    code = sh2asm.assemble(main, REG_A[0]); lab.update(labels_of(main, REG_A[0]))
    code_d = sh2asm.assemble(f4, REG_D[0])
    assert REG_A[0] + len(code) <= REG_A[1], ('본체가 A 구역 넘침', len(code), REG_A[1] - REG_A[0])
    assert REG_D[0] + len(code_d) <= REG_D[1], ('F4H 가 D 구역 넘침', len(code_d), REG_D[1] - REG_D[0])
    return {REG_A[0]: code, REG_D[0]: code_d}, lab


def patch_1st(g, code, lab):
    """1ST.BIN 바이트 → 고친 바이트(제자리, 크기 그대로)"""
    g = bytearray(g)
    def put(addr, data): g[addr - LOAD:addr - LOAD + len(data)] = data
    def get16(addr): return struct.unpack_from('>H', g, addr - LOAD)[0]
    assert get16(0x0601FF68) == 0x2FE6 and get16(0x0601FDBC) == 0x2F86
    for a, c in code.items(): put(a, c)
    put(REG_C[0], bytes(REG_C[1] - REG_C[0]))                     # KID·CLK 0 으로
    put(0x0601FF68, struct.pack('>HHHHI', 0xD001, 0x402B, 0x0009, 0x0009, lab['LK']))
    put(0x0601FDBC, struct.pack('>HHHHI', 0xD001, 0x402B, 0x0009, 0x0009, lab['F4H']))
    return bytes(g)


if __name__ == '__main__':
    code, lab = build(100, VRAM, VRAM + 0x100, VRAM + 0x300, VRAM + 0x400, VRAM + 0x500, VRAM + 0x600)
    print({hex(a): len(c) for a, c in code.items()}, 'A %d B · D %d B' % (REG_A[1] - REG_A[0], REG_D[1] - REG_D[0]), {k: hex(v) for k, v in lab.items() if k in ('LK', 'F4H', 'TBLS')})
