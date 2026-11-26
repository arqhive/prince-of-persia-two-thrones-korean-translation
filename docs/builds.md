# 패치 패키지 만들기

`tools/make_release.py`는 북미판 원본과 이미 완성한 한글판 ISO를 대조해 패치를 생성합니다. 생성한 패키지의 패처로 재적용하고, 결과 ISO의 SHA-256이 완성본과 일치한 경우에만 ZIP을 저장합니다.

## 준비

- Python 3.11 이상과 PowerShell 7.3 이상
- [xdelta3 3.2.2](https://github.com/jmacd/xdelta/releases/tag/v3.2.2)의 Windows 실행 파일과 같은 버전의 [LICENSE](https://github.com/jmacd/xdelta/blob/v3.2.2/xdelta3/LICENSE)
- [Dolphin 2609b](https://dolphin-emu.org/download/)의 `DolphinTool.exe`. Wii와 RVZ를 처리할 때 사용합니다.
- 기종별 북미판 원본과 최신 한글판 ISO

`$xdelta`, `$license`, `$dolphin`에 각각의 로컬 파일 경로를 지정한 뒤 저장소 루트에서 실행합니다.

```powershell
python -B tools/make_release.py --platform gc `
  --original 'Prince of Persia - The Two Thrones (USA) (En,Fr,Es).rvz' `
  --build 'PopTT-GC-Korean-CardFix.iso' `
  --xdelta $xdelta --xdelta-license $license --dolphin $dolphin --version 2026.11.27

python -B tools/make_release.py --platform wii `
  --original 'Prince of Persia - Rival Swords (USA) (En,Fr,Es).rvz' `
  --build 'Rival-Swords-Wii-Korean-Home-Strap.iso' `
  --xdelta $xdelta --xdelta-license $license --dolphin $dolphin --version 2026.11.27
```

`release/`에 기종별 ZIP이 만들어집니다. 패키지를 새로 만들 때는 새 버전 번호를 지정합니다.

## 디스크 확인값

| 파일 | SHA-256 |
| --- | --- |
| GC 북미판 원본 ISO. 제공된 RVZ를 DolphinTool로 변환한 값 | `d960812ba7aa046ef243f1e1c86c7c1d51920c5b2ab75f97d236ab33541ef0ce` |
| GC 메모리카드 수정판 ISO | `e9e9ce9a1cdefd1d32f8e17fcbc10062ae4c1a2401d4ef6453ca1cc3885c7f9f` |
| Wii HOME·스트랩 적용판 ISO | `c253a3884430b4120f1839a22e9443db33da3f3bf62d6122da5fc51a46777d5e` |

## 패치 방식

- GC는 원본 ISO의 전체 SHA-256을 확인하고 디스크 단위 xdelta를 적용합니다. RVZ는 먼저 ISO로 변환합니다.
- Wii는 원본의 DATA 파티션을 풉니다. 교체할 파일 각각의 SHA-256을 확인하고 xdelta를 적용한 뒤 DolphinTool로 ISO를 다시 묶습니다. 패처가 Wii 파티션의 H3 테이블과 TMD 해시를 계산합니다.
- 기종별 출력 이름, 바뀌는 파일 목록, 입력·패치·결과의 확인값은 패키지의 `patch.json`에 들어 있습니다.

## 이식 작업 자료

`work/`에 있는 Python 스크립트는 음성 매칭·변환, PS2 한국판 UI 활용, GC 메모리카드 표시, Wii HOME 메뉴와 스트랩 영상 작업에 사용했습니다. 기존 작업 디렉터리와 팝 전작 분석 도구를 참고하는 경로를 유지합니다. 이식 단계별 편집을 반복하려면 PS2 한국판 덤프, 기종별 추출본, 워헤이븐 글꼴, Wii HOME 메뉴 공용 자원과 영상 인코더 등 해당 스크립트의 입력이 필요합니다.

패치 ZIP을 생성하는 경로는 위의 완성본과 원본 이미지로 검증했습니다. 이식 스크립트 전체를 새 체크아웃에서 한 번에 실행하는 빌드 명령은 아직 없습니다.
