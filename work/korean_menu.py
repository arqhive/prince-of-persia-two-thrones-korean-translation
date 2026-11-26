"""Official PS2 menu wording with GameCube-specific display strings."""


MAIN = {
    "Please press START to begin.": "시작하려면 START/PAUSE 버튼을 누르십시오",
    "Main Menu": "메인 메뉴", "New Game": "새로운 게임", "Load Game": "게임 불러오기",
    "Options": "옵션", "Extra Features": "특전", "Special Load Map": "특별 맵 로드",
    "Difficulty": "난이도", "Easy": "쉬움", "Normal": "보통", "Hard": "어려움",
    "Save point location": "저장 지점 위치", "Video Gallery": "동영상 갤러리",
    "Artwork Gallery": "그림 갤러리", "Sand Credits:": "모래 크레딧:",
    "Character Gallery": "캐릭터 갤러리", "Illustration Gallery": "일러스트 갤러리",
    "Prince Gallery": "왕자 갤러리", "Other Characters Gallery": "기타 캐릭터 갤러리",
    "Sands of Time": "시간의 모래", "Warrior Within": "전사의 길", "The Two Thrones": "두개의 왕좌",
    "Generic Title": "범용 타이틀", "Text display when item is select": "아이템 선택시 표시되는 텍스트",
    "Credits": "제작진", "Screen Adjust": "화면 조절",
    "Move the screen using the\n\\d2\\\nor the +Control Pad": "화면을 \\d2\\ 또는 십자 버튼으로\n이동하십시오",
    "COST": "비용", "Theatrical Trailers": "극장 예고편", "Marketing Trailers": "홍보 예고편",
    "Game Cinematics": "게임 영상", "Characters": "캐릭터", "Environments": "배경",
    "Marketing": "홍보 자료", "Bloopers": "실수 모음",
}

COMMON = {
    "Options": "옵션", "Sounds": "사운드", "Display": "화면", "Camera": "카메라",
    "Controls": "컨트롤", "Language": "언어", "Credits": "제작진",
    "Music Volume": "음악 볼륨", "Voices Volume": "음성 볼륨", "Effects Volume": "효과 볼륨",
    "Tutorials": "튜토리얼", "Progressive Scan": "프로그레시브 스캔", "Blood": "피",
    "Screen Adjust": "화면 조절", "Free Look Inverted": "자유 보기 상하 반전",
    "Rotation Inverted": "회전 좌우 반전", "Slow Motion": "슬로우 모션",
    "Never": "사용 안 함", "Seldom": "가끔", "Normal": "보통", "Always": "항상",
    "English": "한국어", "Landscape View": "전망 시점",
    "Dagger\nAttack": "단도\n공격", "Rewind/ \nSlowdown": "되돌리기/\n느리게",
    "Move Character": "캐릭터 이동", "First\nPerson": "일인칭",
    "Move\nCamera": "카메라\n이동", "Walling/\nBlock/\nSwing": "벽타기/\n방어/\n줄타기",
    "2nd Weap. Attack/\nGrab/\nSpeed Kill": "보조 무기 공격/\n잡기/\n스피드 킬",
    "Chain Swing & Attack/\nGrab/\nSpeed Kill": "체인 휘두르기/\n잡기/\n스피드 킬",
    "Roll/\nJump/\nAction": "구르기/\n점프/\n액션",
    "Pick Up & Throw Weap./\nDrop Down": "무기 줍기 및 던지기/\n내려오기",
    "Spin chain /\nDrop Down": "체인 회전/\n내려오기",
    "Rumble": "진동", "Back": "뒤로", "Confirm": "결정", "Select": "선택", "Switch": "변경",
    "Text": "텍스트", "OK": "확인", "Yes": "예", "No": "아니오",
}

GAMECUBE_INPUT = (
    "START/PAUSE 버튼", "", "컨트롤 스틱", "C 스틱",
    "짧게 누르십시오", "누르십시오", "누르십시오", "",
    "╗ : 선택", "¥ : 돌아가기", "╗ : 결정", "진동", "", r"\p5\C : 삭제",
    r"디스크 커버가 열려 있습니다.\n계속하려면 디스크 커버를 닫으십시오.",
    "페르시아의 왕자 게임 디스크를 넣으십시오.",
    r"페르시아의 왕자 게임 디스크가 아닙니다.\n올바른 게임 디스크를 넣으십시오.",
    r"게임 디스크를 읽을 수 없습니다.\nNintendo GameCube 사용설명서를 참조하십시오.",
    r"오류가 발생했습니다. 전원을 끄고\nNintendo GameCube 사용설명서를 참조하십시오.",
    "프로그레시브 모드로 표시하시겠습니까?",
    r"프로그레시브 모드로 전환했습니다.\nA 버튼을 눌러 계속하십시오.",
    r"프로그레시브 모드를 해제했습니다.\nA 버튼을 눌러 계속하십시오.",
    "» 뒤로", "십자 버튼", "», ¼, ¼, »,", "», ¼, », », ¼, ¼", "», ¼, », ¼",
    "누른 채로", "누르고 있으십시오", "누르고 있으십시오",
)

HANDS_OFF = r"\n카드를 빼거나 전원을 끄지 마십시오."
CARD_SPACE = r"슬롯 A의 공간이 부족합니다.\n파일 1개와 빈 블록 %d개가 필요합니다."
GAMECUBE_SAVE = (
    "", "확인", "예", "아니요", "취소", "저장하지 않고 계속", "포맷", "다시 시도",
    r"메모리 카드 관리\n저장하지 않은 내용은 삭제됩니다.", "파일 삭제",
    "슬롯 A의 메모리 카드를 확인하는 중입니다." + HANDS_OFF,
    "사용 중에 슬롯 A의 메모리 카드가 빠졌습니다.",
    "슬롯 A의 메모리 카드에서 불러오는 중입니다." + HANDS_OFF,
    "슬롯 A의 메모리 카드에 저장하는 중입니다." + HANDS_OFF,
    r"슬롯 A의 메모리 카드가 손상되었습니다.\n포맷하면 저장 파일이 삭제됩니다.",
    r"슬롯 A의 게임 저장 파일이 손상되었습니다.\n손상된 저장 파일을 삭제하십시오.",
    "슬롯 A에 메모리 카드가 없습니다.",
    "슬롯 A에 게임 저장 파일이 없습니다.",
    "저장되었습니다.", "불러왔습니다.",
    r"포맷하면 저장 파일이 전부 삭제됩니다.\n메모리 카드를 포맷하시겠습니까?",
    "슬롯 A의 메모리 카드를 포맷하는 중입니다." + HANDS_OFF,
    r"슬롯 A의 메모리 카드에는\n이 게임을 저장할 수 없습니다.",
    r"슬롯 A의 메모리 카드가 손상되어 사용할 수 없습니다.",
    CARD_SPACE, r"슬롯 A의 장치는 메모리 카드가 아닙니다.\nNintendo GameCube 메모리 카드를 쓰십시오.",
    "게임을 종료하고 메모리 카드를 관리하시겠습니까?",
    "이 저장 파일을 삭제하시겠습니까?", "저장 파일을 덮어쓰시겠습니까?",
    r"포맷되었습니다.\n", "슬롯 A의 메모리 카드는 다른 지역용입니다.",
    CARD_SPACE + r"\n저장 파일을 불러온 뒤 덮어쓸 수 있습니다.",
)

TUTORIAL = {
    "05436712": r"벽을 타고 달리려면\n벽을 따라 달리면서 \d27\ ¾을 누르십시오",
    "b67829ae": r"벽을 타고 올라가려면\n벽을 향해 달리면서 \d27\ ¾을 누르십시오",
    "8638dcda": r"\d27\ ¾을 누르고 벽을 타고 달리다가\n¹을 눌러 점프하십시오",
    "2447b2a1": r"벽을 향해 달리면서 \d27\ ¾을 누르고\n¹을 눌러 점프하십시오",
    "9480e099": r"\d17\ \d18\ 을 사용해\n카메라를 정면으로 돌리십시오",
    "2b98c24d": r"우물 근처에서 \d5\ ¾을 누르면\n물을 마시고 게임을 저장합니다",
    "03a48c8e": r"\d28\ ¾을 누르고 \d2\ 을 사용해서\n레버를 돌리십시오",
    "01d9d174": r"\d28\ ¾을 누르고 \d2\ 을 사용해서\n벽을 따라 달리십시오",
    "4ce3d3ff": r"\d28\ ½을 눌러 시간을 되돌리십시오",
    "73a03fd5": r"곤경에 처했을 때는 \d29\ ½을 눌러\n시간을 되돌린 뒤 다시 시도하십시오",
    "7e0ef648": r"\d28\ ½을 눌러 시간을 되돌리십시오",
    "4d8ef65d": r"\d28\ ¾을 눌러 봉에 매달려 돌다가\n¹을 눌러 손을 놓으십시오",
    "51e514a1": r"\d28\ ½을 눌러 시간을 되돌리십시오",
    "6a6d5bfe": r"\d5\ ½을 눌러 시간을 늦추십시오",
    "eec888a5": r"단도를 꺼낸 후 방어 중에\n\d4\ ½을 누르십시오",
    "fc7d274b": r"방어 중에 \d28\ ½을 누르고 있으면\n모래 폭풍이 시작됩니다",
    "29c09981": r"\d4\ ½을 눌러 시간을 늦추십시오",
    "b24bffb7": r"단일 무기 튜토리얼\n\d28\ ¾을 눌러 방어하십시오",
    "7b3e2d86": r"단일 무기 튜토리얼\n¼»을 누르십시오",
    "e55ab825": r"단일 무기 튜토리얼\n적을 향해 이동하면서 ¹¼을 누르십시오",
}

WEAPONS = {
    "de212c74": ("죽음의 아기 장난감", "좌, 좌, 우, 우,", "상, 하", 24),
    "8515cb00": ("슬픔의 전화기", "우, 좌, 우, 좌, 하, 하, 상, 상,", "", 25),
    "1608b933": ("톱니 체인", "상, 상, 하, 하, 좌, 우, 좌, 우,", "", 26),
}
