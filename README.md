# 아르카나 스트라이크스 (세가 새턴 일본판) 한글 패치

시험 단계(v0.9) 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Arcana Strikes (Japan) 의 트랙 1 (트랙 2·cue 는 원본 그대로)
- 원본 md5: `2F9BB94DC1CD9DADBA6878D19236DDE3`
- 패치 적용 결과 md5: `C9383FFFFD3EEC2E76D20C3EA053973C`

## 폴더

- `tools/` — 압축·대사(X000)·글꼴·한글 캐시 훅(`khook.py`)·빌더(`kbuild.py`, `kdisc.py`)·그림 글자(`gfx_*.py`)·동영상 자막(`msub.py`, `movenc.py`)·시뮬레이터 검사(`ktest.py`)·배포(`make_dist.py`)
- `data/` — 번역 고침(`ko_fix.tsv`)·이름 기준표·몬스터 이름·동영상 자막 번역
- `docs/` — 조사·작업 기록

원본 게임 데이터(ROM·그림·음성)는 들어 있지 않습니다.
