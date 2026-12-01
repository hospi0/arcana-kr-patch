# -*- coding: utf-8 -*-
r"""아르카나 한글 디스크 빌드 (2026-12-01) — work/build/kbuild/(tools/kbuild.py --write 결과) → 트랙 1
  1ST.BIN 같은 크기 · S000.A 압축본 + 0 채움(원래 27,929 B 그대로, PoC 방식) · X000.A 커짐(70 KB, 자기 섹터 자리 684 KB 안,
  적재 상한 0x14000 @0x0601E93C 안) → ISO 디렉터리 레코드 크기만 고침(X000 은 TRI.FAT 에 없음).
  검산: 되읽기 = 새 파일 · 바뀐 섹터 밖 변경 0 · 크기 같음.
  python tools/kdisc.py [--install]    ⛔ --install = F: 원래 폴더 트랙 1 덮어쓰기(하스피 허락 후)"""
import os, sys, struct, shutil, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import iso, cdrom_ecc

B = os.path.join(ROOT, 'work', 'build', 'kbuild')
OUT = os.path.join(ROOT, 'work', 'build', 'arcana_track1.bin')
DST = os.path.join('F:' + os.sep, 'hospi', 'roms', 'ss roms', 'Arcana Strikes (Japan)', 'Arcana Strikes (Japan) (Track 1).bin')
X000_MAX = 0x14000


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for c in iter(lambda: f.read(1 << 22), b''): h.update(c)
    return h.hexdigest()


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    D = iso.Disc(1); fs = sorted(D.files, key=lambda x: x[1])
    cap = {p.lstrip('/').upper(): (fs[k + 1][1] - l) * 2048 for k, (p, l, s) in enumerate(fs[:-1])}
    info = {p.lstrip('/').upper(): (l, s) for p, l, s in D.files}
    new = {'1ST.BIN': open(os.path.join(B, '1ST.BIN'), 'rb').read(),
           'S000.A': open(os.path.join(B, 'S000.A'), 'rb').read(),
           'X000.A': open(os.path.join(B, 'X000.A'), 'rb').read(),
           'WFFF.A': open(os.path.join(B, 'WFFF.A'), 'rb').read()}
    l, s = info['S000.A']; assert len(new['S000.A']) <= s, 'S000.A 원래 크기 넘침'
    new['S000.A'] += bytes(s - len(new['S000.A']))
    import glob
    for gp in sorted(g for g in glob.glob(os.path.join(B, 'S???.A')) if os.path.basename(g) != 'S000.A'):   # 그림 글자(12-01~) — 압축본 + 0 채움
        gn = os.path.basename(gp); new[gn] = open(gp, 'rb').read()
        l, s = info[gn]; assert len(new[gn]) <= s, (gn, '원래 크기 넘침'); new[gn] += bytes(s - len(new[gn]))
    l, s = info['WFFF.A']; assert len(new['WFFF.A']) <= s, 'WFFF.A 원래 크기 넘침'
    new['WFFF.A'] += bytes(s - len(new['WFFF.A']))                 # 몬스터 이름(12-01) — 압축본 + 0 채움, TRI.FAT 그대로
    if '--movie' in sys.argv:                                       # 동영상 자막(12-02, tools/msub.py → work/build/movie) — 원래 크기까지 0 채움
        for mp in sorted(glob.glob(os.path.join(ROOT, 'work', 'build', 'movie', 'V*.A'))):
            mn = os.path.basename(mp); new[mn] = open(mp, 'rb').read()
            l, s = info[mn]; assert len(new[mn]) <= s, (mn, '원래 크기 넘침'); new[mn] += bytes(s - len(new[mn]))
            print('  동영상', mn)
    assert len(new['1ST.BIN']) == info['1ST.BIN'][1]
    assert len(new['X000.A']) <= min(cap['X000.A'], X000_MAX), ('X000 자리/상한 넘침', len(new['X000.A']))
    shutil.copyfile(iso.ROMS[1], OUT); dirty = set()
    with open(OUT, 'r+b') as f:
        def put(lba, fn):
            f.seek(lba * 2352); sec = bytearray(f.read(2352)); assert sec[15] == 1, ('MODE1 아님', lba); fn(sec)
            f.seek(lba * 2352); f.write(cdrom_ecc.recalc_sector(bytes(sec))); dirty.add(lba)
        for name, data in new.items():
            lba, size = info[name]
            if len(data) != size:
                rl, ro = D.record(name)
                def fix(sec, n=len(data), size=size):
                    assert struct.unpack_from('<I', sec, 16 + ro + 10)[0] == size
                    struct.pack_into('<I', sec, 16 + ro + 10, n); struct.pack_into('>I', sec, 16 + ro + 14, n)
                put(rl, fix)
                print('  %s 크기 %d → %d (디렉터리 레코드)' % (name, size, len(data)))
            old = D.sec(lba, (max(size, len(data)) + 2047) // 2048)
            pad = data + bytes(-len(data) % 2048)
            for k in range(0, len(pad), 2048):
                chunk = pad[k:k + 2048]
                if k + 2048 > len(data) and k < size:          # 마지막 섹터: 원래 꼬리(파일 밖) 바이트는 0 으로
                    pass
                if chunk == old[k:k + 2048]: continue
                put(lba + k // 2048, lambda sec, c=chunk: sec.__setitem__(slice(16, 2064), c))
    # 검산
    N = iso.Disc.__new__(iso.Disc); N.n = 1; N.f = open(OUT, 'rb'); N.files = D.files
    for name, data in new.items():
        lba, _ = info[name]
        assert N.sec(lba, (len(data) + 2047) // 2048)[:len(data)] == data, ('되읽기 다름', name)
    a = open(iso.ROMS[1], 'rb'); b = open(OUT, 'rb')
    bad = [k for k in range(os.path.getsize(OUT) // 2352) if a.read(2352) != b.read(2352) and k not in dirty]
    assert not bad and os.path.getsize(OUT) == os.path.getsize(iso.ROMS[1]), bad[:5]
    N2 = iso.Disc.__new__(iso.Disc); N2.n = 1; N2.f = open(OUT, 'rb'); pvd = N2.sec(16)
    N2.files = list(N2.walk(struct.unpack_from('<I', pvd, 158)[0], struct.unpack_from('<I', pvd, 166)[0]))
    assert dict((p.lstrip('/').upper(), s) for p, l, s in N2.files)['X000.A'] == len(new['X000.A']), '디렉터리 크기 안 바뀜'
    h = md5(OUT); print('검산 통과 · 바뀐 섹터 %d · %s md5 %s' % (len(dirty), OUT, h))
    if '--install' in sys.argv:
        assert os.path.exists(DST), DST
        shutil.copyfile(OUT, DST); assert md5(DST) == h
        print('F: 설치(원래 폴더 트랙 1 덮어씀)', DST)


if __name__ == '__main__':
    main()
