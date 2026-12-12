# 코딩 탈출 작전 코드 빌더 가이드

폭스 AI 연구소 Minecraft Education 수업 '코딩 탈출 작전'에서 쓰는 MakeCode 튜토리얼 모음입니다.
월드 안에서 방에 들어가면 코드 빌더(C 키)에 그 방 가이드가 열립니다.

## 가이드 목록 (연구원 훈련소)

| 파일 | 내용 |
|---|---|
| training/start.md | 시작 안내 '연구원 수첩' (C 키 기본 화면) |
| training/r11.md ~ r110.md | 1. 좌표 탐사대 1~10단계 |
| training/r21.md ~ r210.md | 2. 에이전트 조종단 1~10단계 |
| training/r31.md ~ r310.md | 3. 조건 탐정단 1~10단계 |
| training/r41.md ~ r410.md | 4. 반복 건축단 1~10단계 |

파일 이름은 방 번호에서 '-'를 뺀 것입니다. 예: 2-10 방 → r210.md.
start, r11, r21, r41은 손으로 썼고, 나머지는 월드 생성기(guides.py)가 월드의 미션 글로 만듭니다.
각 가이드 첫 화면이 그 방 미션이고, 힌트 코드의 숫자는 예시입니다(정답을 그대로 보여 주지 않음).

## 주소

```
https://minecraft.makecode.com/#tutorial:https://github.com/sungJJoo/minecraft-ai-education/training/r11
```

끝의 `training/r11`을 다른 파일 이름(.md 빼고)으로 바꾸면 그 가이드가 열립니다.
웹 브라우저에서 위 주소를 열어 미리 볼 수 있습니다.

## 고칠 때

- 힌트 코드에는 예시 숫자만 넣고, 정답 숫자를 그대로 쓰지 않습니다.
- 새 파일을 만들면 `pxt.json`의 `files` 목록에 꼭 추가합니다.
- 고친 내용이 MakeCode에 늦게 보일 수 있습니다(캐시). 새 시크릿 창에서 확인합니다.
