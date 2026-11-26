페르시아의 왕자 GC·Wii 한글 패치

준비

GC는 The Two Thrones (USA), 디스크 ID GKME41을 사용합니다.
Wii는 Rival Swords (USA), 디스크 ID RPPE41을 사용합니다.
지원 입력은 ISO, GCM, RVZ입니다. Windows의 PowerShell 7.3 이상이 필요합니다.
PowerShell 7 다운로드 https://aka.ms/powershell

Wii 또는 RVZ에는 Dolphin 2609b의 DolphinTool.exe가 필요합니다.
Dolphin 다운로드 https://dolphin-emu.org/download/
실행 파일을 이 패치의 bin 폴더에 넣거나 아래 명령으로 경로를 지정하세요.
GC에 ISO 또는 GCM을 쓸 때는 동봉된 xdelta3로 적용할 수 있습니다.

적용

ZIP을 먼저 풀고 기종에 맞는 원본을 패치하기.bat 위로 끌어 놓으세요.
폴더에 지원 형식의 이미지가 하나 있으면 패치하기.bat을 더블클릭해 적용할 수 있습니다.
성공하면 원본 옆에 원본 이름 뒤에 (KOR)를 붙여 저장합니다. 원본의 확장자를 유지합니다.
이미 같은 이름의 한글판이 있으면 패치를 검증한 뒤 그 파일을 갱신합니다.
패치할 때 수 GB의 작업 공간이 필요합니다.

PowerShell에서 DolphinTool 경로와 결과 파일을 직접 지정하는 예

pwsh -NoProfile -ExecutionPolicy Bypass -File .\patch.ps1 -Source 'D:\Games\Rival Swords.rvz' -OutputDirectory 'D:\Games' -DolphinTool 'D:\Dolphin\DolphinTool.exe'

패처는 원본 디스크 ID와 파일 해시를 확인합니다. 완료 메시지의 SHA-256은
압축을 푼 디스크 데이터가 프로젝트에서 검증한 최신 빌드와 일치함을 뜻합니다.
patch.json에는 패치 버전과 확인값이 들어 있습니다.

동봉 도구

xdelta3 3.2.2, Copyright Joshua MacDonald, Apache License 2.0
https://github.com/jmacd/xdelta/releases/tag/v3.2.2
라이선스 전문은 bin/Xdelta-LICENSE.txt에 있습니다.
