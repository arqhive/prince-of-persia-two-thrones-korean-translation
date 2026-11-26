# 페르시아의 왕자 두 개의 왕좌 (GC) · 라이벌 소드 (Wii) 한글 패치

GC 《페르시아의 왕자 두 개의 왕좌》와 Wii 《페르시아의 왕자 라이벌 소드》 북미판용 비공식 한글 패치입니다. PS2 한국판의 번역과 음성을 바탕으로 두 기종의 화면과 조작에 맞게 이식했습니다.

제작 arqhive · 최신 버전 [v0.9](https://github.com/arqhive/prince-of-persia-two-thrones-korean-translation/releases/tag/v0.9)

- 컷신과 게임 플레이 중의 주요 영어 음성을 PS2판 한국어 더빙으로 교체했습니다.
- 타이틀 메뉴, 게임 메뉴, 설정, 저장·불러오기, 튜토리얼과 버튼 안내를 한국어로 바꿨습니다.
- GC는 시작할 때 표시되는 메모리카드 안내를 한글화했습니다.
- Wii는 HOME 메뉴와 확인창, 시작할 때 나오는 손목 스트랩 안내를 한글화했습니다.

> 패치에 사용할 북미판 원본 이미지는 본인이 소유한 디스크에서 준비해야 합니다.

## 패치 적용

### 준비물

| 기종 | 북미판 원본 | 패치 ZIP |
| --- | --- | --- |
| GameCube | The Two Thrones (`GKME41`) | [GKME_KPatch_v0.9.zip](https://github.com/arqhive/prince-of-persia-two-thrones-korean-translation/releases/download/v0.9/GKME_KPatch_v0.9.zip) |
| Wii | Rival Swords (`RPPE41`) | [RPPE_KPatch_v0.9.zip](https://github.com/arqhive/prince-of-persia-two-thrones-korean-translation/releases/download/v0.9/RPPE_KPatch_v0.9.zip) |

Windows 10 이상에서 기본 Windows PowerShell을 사용합니다. RVZ 원본에는 [Dolphin 2609b](https://dolphin-emu.org/download/)의 `DolphinTool.exe`가 필요합니다.

| 기종 | 원본 형식 | 결과 |
| --- | --- | --- |
| GameCube | ISO, GCM | 각각 ISO, GCM |
| Wii | ISO, WBFS | 각각 ISO, WBFS |
| 공통 | RVZ | RVZ (DolphinTool 사용) |

패처는 디스크의 게임 ID와 리비전, 개별 게임 파일을 확인합니다. 디스크 안의 파일이 같은 북미판 원본이면 덤프나 변환 방식이 달라도 적용할 수 있습니다.

### 적용 방법

1. 기종에 맞는 패치 ZIP을 풉니다.
2. 원본 이미지를 `패치하기.bat` 위에 끌어다 놓습니다. 원본을 풀린 폴더에 넣고 `패치하기.bat`을 더블클릭해도 됩니다.
3. 완료되면 원본과 같은 폴더에 `원본 이름 (KOR).확장자`가 생깁니다. 기존 한글판은 새 패치 적용에 성공한 뒤 갱신합니다.

RVZ 준비와 오류 메시지는 ZIP에 들어 있는 `README.txt`를 참고하세요.

### 실행 환경

- Dolphin에서 확인했습니다.
- GameCube판은 Wii U + Nintendont에서 실행을 확인했습니다.
- GameCube판과 Wii판 모두 Wii U용 UWUVCI 주입 시험을 마쳤습니다.
- 북미판의 영어 언어 설정에서 한국어 음성이 재생되고 한글 문구가 표시됩니다.

### 알려진 한계

- 일부 대사와 반응음에는 북미판 영어 음성이 재생됩니다. 대사는 음성으로 제공됩니다.

## 변경 내역

[첫 공개판 변경 내역](CHANGELOG.md) · [GC 릴리즈 안내](docs/releases/GKME-v0.9.md) · [Wii 릴리즈 안내](docs/releases/RPPE-v0.9.md)

## 크레딧

- 한국어 번역과 음성은 Ubisoft의 PS2 한국판을 바탕으로 했습니다.
- 게임 UI에는 워헤이븐을, Wii 스트랩 안내에는 티머니 둥근바람을 사용했습니다. [티머니 서체 소개](https://www.tmoney.co.kr/aeb/cmnctn/ci/ci.dev)
- Wii HOME 메뉴에는 닌텐도 공식 한국어 자원을 사용했습니다.

## 면책 조항

비공식 팬 번역이며 Ubisoft나 Nintendo와 관련이 없습니다. 게임과 상표의 권리는 각 권리자에게 있습니다. 소유한 디스크에서 준비한 이미지에 사용하고, 패치를 적용한 게임 이미지는 배포하거나 판매하지 마세요.
