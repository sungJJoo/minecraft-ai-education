# 코딩 탈출 작전 코드 빌더 가이드

폭스 AI 연구소 Minecraft Education 수업 '코딩 탈출 작전'에서 쓰는 MakeCode 튜토리얼 모음입니다.
월드 안에서 방에 들어가면 코드 빌더(C 키)에 그 방 가이드가 열립니다.

## 가이드 목록 (연구원 훈련소, 한 길 40개 방)

훈련소는 로비에서 북쪽으로 이어진 한 길입니다. 4개 방씩 10개 구역이고, 구역마다 좌표 → 에이전트 → 반복 → 조건 방이 하나씩 있습니다.
시작 안내 '연구원 수첩'은 training/start.md(C 키 기본 화면)입니다.

| 방 | 구역 | 개념 | 이름 | 기본 가이드 | 힌트판 |
|---|---|---|---|---|---|
| 1 | 1 | 좌표 | 격자 방 | training/r11.md | hint/r11.md |
| 2 | 1 | 에이전트 | ㄱ자 복도 | training/r21.md | hint/r21.md |
| 3 | 1 | 반복 | 끊어진 다리 | training/r41.md | hint/r41.md |
| 4 | 1 | 조건 | 비밀번호 문 | training/r31.md | hint/r31.md |
| 5 | 2 | 좌표 | 두 개의 열쇠 | training/r12.md | hint/r12.md |
| 6 | 2 | 에이전트 | 색깔 문 | training/r22.md | hint/r22.md |
| 7 | 2 | 반복 | 긴 다리 | training/r42.md | hint/r42.md |
| 8 | 2 | 조건 | 숨은 발판 | training/r32.md | hint/r32.md |
| 9 | 3 | 좌표 | 지도 조각 | training/r13.md | hint/r13.md |
| 10 | 3 | 에이전트 | 고장 난 코드 | training/r23.md | hint/r23.md |
| 11 | 3 | 반복 | 불 꺼진 복도 | training/r43.md | hint/r43.md |
| 12 | 3 | 조건 | 벽을 만나면 | training/r33.md | hint/r33.md |
| 13 | 4 | 좌표 | 벽 너머 방 | training/r14.md | hint/r14.md |
| 14 | 4 | 에이전트 | 뒤돌아 출발 | training/r24.md | hint/r24.md |
| 15 | 4 | 반복 | 연구소 울타리 | training/r44.md | hint/r44.md |
| 16 | 4 | 조건 | 색깔 갈림길 | training/r34.md | hint/r34.md |
| 17 | 5 | 좌표 | 보물 좌표 계산 | training/r15.md | hint/r15.md |
| 18 | 5 | 에이전트 | 세 번 꺾이는 미로 | training/r25.md | hint/r25.md |
| 19 | 5 | 반복 | 빛의 탑 | training/r45.md | hint/r45.md |
| 20 | 5 | 조건 | 진짜 봉인 판별기 | training/r35.md | hint/r35.md |
| 21 | 6 | 좌표 | 음수 좌표 | training/r16.md | hint/r16.md |
| 22 | 6 | 에이전트 | 왕복 배달 | training/r26.md | hint/r26.md |
| 23 | 6 | 반복 | 계단 다리 | training/r46.md | hint/r46.md |
| 24 | 6 | 조건 | 세 갈래 신호 | training/r36.md | hint/r36.md |
| 25 | 7 | 좌표 | 높이 좌표 | training/r17.md | hint/r17.md |
| 26 | 7 | 에이전트 | 색깔 배달 | training/r27.md | hint/r27.md |
| 27 | 7 | 반복 | 빛의 벽 | training/r47.md | hint/r47.md |
| 28 | 7 | 조건 | 크다·작다 | training/r37.md | hint/r37.md |
| 29 | 8 | 좌표 | 순간이동 릴레이 | training/r18.md | hint/r18.md |
| 30 | 8 | 에이전트 | 두 층 미로 | training/r28.md | hint/r28.md |
| 31 | 8 | 반복 | 격자 무늬 바닥 | training/r48.md | hint/r48.md |
| 32 | 8 | 조건 | 두 조건 '그리고' | training/r38.md | hint/r38.md |
| 33 | 9 | 좌표 | 좌표 별자리 | training/r19.md | hint/r19.md |
| 34 | 9 | 에이전트 | 계단 길 (최소 블록) | training/r29.md | hint/r29.md |
| 35 | 9 | 반복 | 큰 울타리 | training/r49.md | hint/r49.md |
| 36 | 9 | 조건 | 벽 따라 끝까지 | training/r39.md | hint/r39.md |
| 37 | 10 | 좌표 | 좌표 암호표 | training/r110.md | hint/r110.md |
| 38 | 10 | 에이전트 | 마지막 배달 미로 | training/r210.md | hint/r210.md |
| 39 | 10 | 반복 | 섬 잇기 다리 | training/r410.md | hint/r410.md |
| 40 | 10 | 조건 | 가짜 봉인 가려내기 | training/r310.md | hint/r310.md |

파일 이름은 처음 만들 때의 개념별 번호입니다(개념 번호 1 좌표, 2 에이전트, 3 조건, 4 반복 + 단계). 예: r210.md = 에이전트 10단계.
start, r11, r21, r41은 손으로 썼고(원본 world/handwritten/), 나머지는 월드 생성기(guides.py)가 방마다 적은 짧은 미션 글(dialog)로 만듭니다. 이 README도 생성기가 씁니다.
각 가이드 첫 화면이 그 방 미션입니다.

방마다 가이드가 두 가지입니다.

- 기본 가이드(training/): 방에 들어가면 열립니다. 전구 힌트(코드 예시)가 없고, 에이전트 준비 단계만 전구로 보여 줍니다. 도구 상자 블록은 힌트판과 같습니다(ghost 칸).
- 힌트판(hint/): 선생님이 그 아이 노트북에서 `/function guide/hint`를 치면 지금 방의 힌트판이 열립니다. 단계마다 전구로 코드 예시를 보여 줍니다. 예시의 숫자는 정답과 다릅니다.

정답 블록 그림은 인쇄용 '연구원 답지'(방마다 한 장)와 '전체 답지'(선생님용)에 있습니다. `cd world && python3 answer_sheet.py`로 만듭니다.

## 폴더

| 폴더 | 내용 |
|---|---|
| training/ | 기본 코드 빌더 가이드(이 README의 목록) |
| hint/ | 힌트판 가이드(전구 힌트 있음, 선생님이 열어 줌) |
| world/ | 월드 생성기 소스와 검사. `cd world && python3 training.py`(훈련소), `python3 final.py`(최종 탈출), `python3 guides.py`(가이드와 이 README 다시 쓰기), `python3 test_worlds.py`(검사), `python3 worksheet.py`(활동지), `python3 answer_sheet.py`(답지) |
| worlds/ | 지금 쓰는 월드 파일(.mcworld)과 명령어팩(.mcpack) |
| worksheet/ | 인쇄용 활동지 시안(HTML, A4 PDF) |

world/의 소스에는 방마다 정답이 들어 있습니다.

## 주소

```
https://minecraft.makecode.com/#tutorial:https://github.com/sungJJoo/minecraft-ai-education/training/r11
```

끝의 `training/r11`을 다른 파일 이름(.md 빼고)으로 바꾸면 그 가이드가 열립니다.
웹 브라우저에서 위 주소를 열어 미리 볼 수 있습니다.

## 고칠 때

- 가이드 글은 생성기(guides.py, world/handwritten/)에서 고칩니다. training/과 hint/는 생성기가 다시 씁니다.
- 힌트 코드에는 예시 숫자만 넣고, 정답 숫자를 그대로 쓰지 않습니다.
- 글은 초1~4가 읽습니다. 한 줄에 한 가지, 한 문단 45자 이하, 줄 사이는 빈 줄로 띄웁니다(검사가 확인).
- 방은 모두 북쪽(-z)을 봅니다. 순간이동 예시의 '앞으로'는 (~0, ~0, ~-n)입니다.
- 새 파일을 만들면 `pxt.json`의 `files` 목록에 꼭 추가합니다.
- 고친 내용이 MakeCode에 늦게 보일 수 있습니다(캐시). 새 시크릿 창에서 확인합니다.
