# 페르시아의 왕자 두 개의 왕좌 · 라이벌 소드 한글 패치

PS2 한국판의 번역문과 음성을 바탕으로 만든 GC·Wii 북미판 한글 패치입니다. 게임에서 영어를 선택하면 한국어 리소스를 사용합니다.

| 기종 | 지원 원본 | 적용용 ZIP | 최신 빌드 |
| --- | --- | --- | --- |
| GC | The Two Thrones (USA) · `GKME41` | `GKME41-KO-2026.11.27.zip` | 한국어 음성, 메뉴와 튜토리얼, 오프닝 진행 및 메모리카드 안내 수정 |
| Wii | Rival Swords (USA) · `RPPE41` | `RPPE41-KO-2026.11.27.zip` | 한국어 음성, 메뉴와 튜토리얼, 오프닝 진행 수정, HOME 메뉴와 스트랩 안내 |

## 패치 적용

1. 해당 기종의 ZIP을 풉니다. Windows용 [PowerShell 7.3 이상](https://aka.ms/powershell)이 필요합니다.
2. Wii 또는 RVZ 원본을 적용할 때는 [Dolphin 2609b](https://dolphin-emu.org/download/)의 `DolphinTool.exe` 경로를 지정하거나 ZIP의 `bin` 폴더에 넣습니다. GC의 ISO·GCM 원본은 동봉된 xdelta3로 적용할 수 있습니다.
3. 본인이 덤프한 북미판 원본을 `패치하기.bat`에 끌어 놓습니다. 원본 확장자를 유지하고 이름에 ` (KOR)`를 붙여 저장합니다. 다시 실행하면 검증을 마친 결과로 같은 파일을 갱신합니다.

경로 옵션과 지원 형식은 [패처 설명서](patcher/README.txt)를 참고하세요.

## 폴더 구조

| 위치 | 내용 |
| --- | --- |
| [`patcher/`](patcher) | PowerShell 패처, 드래그 앤 드롭 실행기, Wii 파티션 해시 재계산 |
| [`tools/`](tools) | GC·Wii 적용용 ZIP 생성 및 적용 검증 |
| [`work/`](work) | 음성·UI 이식과 영상·HOME 메뉴 빌드에 사용한 개발 스크립트 |
| [`docs/`](docs) | 배포 빌드 방법과 확인값 |
| `build/`, `release/` | 로컬 작업 파일과 적용용 ZIP. Git 추적 대상에서 제외 |

원본 디스크, 한글판 ISO, 추출 자산 및 생성한 패치는 로컬에 보관합니다. [빌드 방법](docs/builds.md) · [변경 내역](CHANGELOG.md)

## 사용 자원

- 번역과 더빙의 출처는 Ubisoft의 PS2 한국판입니다.
- 게임 UI에는 워헤이븐 글꼴을, Wii 스트랩 안내에는 티머니 둥근바람을 사용합니다. [티머니 서체 소개](https://www.tmoney.co.kr/aeb/cmnctn/ci/ci.dev)
- Wii HOME 안내에는 닌텐도 공식 한국어 메뉴 자원을 사용합니다.
- 적용용 ZIP에는 xdelta3 3.2.2와 해당 Apache 2.0 라이선스를 동봉합니다. [xdelta3 소스와 배포본](https://github.com/jmacd/xdelta/releases/tag/v3.2.2)

## 면책조항

이 패치는 비공식 팬 번역이며 원작의 권리자와 관련이 없습니다. 게임과 상표의 권리는 각 권리자에게 있습니다. 패치에 필요한 원본은 본인이 보유한 게임에서 준비해야 합니다.
