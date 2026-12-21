# 훈련소 40개 방의 코드 빌더 가이드(MakeCode 튜토리얼 마크다운)와 화면 아래 목표 한 줄을 정하고, 가이드 저장소에 쓴다
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
# 이 폴더(world/)가 가이드 저장소 안에 있으면 그 위가 저장소, 아니면 옆의 minecraft-ai-education 폴더
REPO = (os.path.join(HERE, "..") if os.path.exists(os.path.join(HERE, "..", "pxt.json"))
        else os.path.join(HERE, "..", "minecraft-ai-education"))
HANDWRITTEN = {"1-1", "2-1", "4-1"}  # 손으로 쓴 시범 가이드. 원본은 world/handwritten/r11.md 등
HAND_DIR = os.path.join(HERE, "handwritten")
PLAIN_DIR, HINT_DIR = "training", "hint"  # 기본 가이드(전구 힌트 없음), 힌트판(전구 힌트 있음, 선생님이 열어 줌)

PREP = {  # 에이전트 준비 블록: 슬롯 1에 재료, 내 자리로 부르기
    "red": "agent.setItem(REDSTONE_BLOCK, 64, 1)",
    "oak": "agent.setItem(PLANKS_OAK, 64, 1)",
    "glow": "agent.setItem(GLOWSTONE, 64, 1)",
    "rgb": "agent.setItem(RED_WOOL, 64, 1)\nagent.setItem(YELLOW_WOOL, 64, 2)\nagent.setItem(BLUE_WOOL, 64, 3)",
}
TP = "agent.teleportToPlayer()"
EXAMPLE = "전구 힌트의 숫자는 **예시**야. 방에 맞게 바꿔."
AGENT_BLOCKS = ("``||agent:에이전트가 블록 또는 아이템 가져오기||`` 다음에 "
                "``||agent:에이전트가 플레이어에게 텔레포트||``.")


def ready(item_josa):
    """에이전트 준비 단계 글: 재료를 주고 내 옆으로 부르기. 예: ready("발광석을")"""
    return f"에이전트에게 {item_josa} 주고, 내 옆으로 불러.\n" + AGENT_BLOCKS


READY = {"red": ready("**레드스톤 블록**을"), "oak": ready("**참나무 판자**를"), "glow": ready("**발광석**을"),
         "rgb": "에이전트 1, 2, 3번 칸에 **빨강, 노랑, 파랑** 양털을 넣고, 내 옆으로 불러.\n전구 힌트처럼 넣으면 돼."}

# 방마다: goal(화면 아래 한 줄), dialog(첫 화면 미션, 한 줄에 한 가지), cmd(채팅 명령, None이면 걷기), say(채팅에 칠 말),
# prep, steps[(제목, 글, 코드)], avoid(힌트에 쓰면 안 되는 정답 조각), success(성공 안내)
# 글은 초1~4가 읽는다: 한 줄에 한 가지, 짧은 문장, 줄마다 한 문단으로 나온다.
# 코드는 이벤트 블록 안쪽만 쓴다. {prep}은 에이전트 준비 블록으로 바뀐다.
ROOMS = {
    # ------------------------------------------------ 트랙 1 좌표 탐사대
    "1-1": dict(goal="열쇠 구멍 (3, 2)에 블록 놓기"),
    "1-2": dict(goal="열쇠 구멍 (2, 4)와 (4, 1)에 블록 놓기", cmd="열쇠", dialog=[
        "이번엔 열쇠 구멍이 **두 개**야.",
        "하나는 **(2, 4)**, 또 하나는 **(4, 1)**.",
        "두 곳에 모두 블록을 놓으면 문이 열려!"], steps=[
        ("블록 놓기 두 개", "구멍이 두 개니까 ``||blocks:블록 놓기||``도 **두 개** 넣어.\n"
         "블록은 **레드스톤 블록**으로 바꿔.\n"
         "숫자는 (가로, 높이, 세로) 순서야. 높이는 **-1**.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, pos(1, -1, 3))\nblocks.place(REDSTONE_BLOCK, pos(3, -1, 2))")],
        avoid=["pos(2, -1, 4)", "pos(4, -1, 1)"]),
    "1-3": dict(goal="지도의 빨간 칸 자리에 레드스톤 블록 놓기", cmd="열쇠", dialog=[
        "이 방에는 열쇠 구멍이 안 보여.",
        "오른쪽 바닥에 작은 **지도**가 있어.",
        "지도의 빛나는 칸이 금 발판 **(0, 0)**이야.",
        "**빨간 칸**이 진짜 열쇠, 검은 칸은 가짜야.",
        "빨간 칸 자리에 레드스톤 블록을 놓아.",
        "가짜에 놓으면 처음부터!"], steps=[
        ("지도 읽기", "지도에서 빛나는 칸부터 **빨간 칸**까지 세어 봐.\n"
         "가로로 몇 칸, 세로로 몇 칸?\n탐구 노트에 적어.", None),
        ("블록 놓기", "적은 숫자로 ``||blocks:블록 놓기||``를 만들어.\n높이는 **-1**.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, pos(2, -1, 2))")],
        avoid=["pos(1, -1, 3)"]),
    "1-4": dict(goal="월드 좌표로 유리방 속 열쇠 구멍에 놓기", cmd="열쇠", dialog=[
        "열쇠 구멍이 **유리방** 안에 갇혀 있어.",
        "구멍은 금 발판에서 **가로 +3, 세로 -3** 칸이야.",
        "이번엔 ~ 없는 **진짜 좌표**(월드 좌표)로 놓아.",
        "금 발판에 서서 화면 왼쪽 위 **위치** 숫자를 읽어.",
        "그 숫자로 구멍 자리를 계산해. 높이는 **0**이야."], steps=[
        ("내 위치 읽기", "금 발판에 서서 화면 왼쪽 위 **위치**를 봐.\n"
         "첫 번째 숫자가 x(가로), 세 번째 숫자가 z(세로)야.\n탐구 노트에 적어.", None),
        ("구멍 자리 계산", "x에는 **3을 더해**.\nz에서는 **3을 빼**.\n높이 y는 **0**이야.", None),
        ("월드 좌표로 놓기", "~가 없는 ``||positions:월드||`` 블록을 써.\n"
         "``||blocks:블록 놓기||``의 위치 칸에 끼우고, 계산한 숫자를 넣어.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, world(10, 0, 20))")],
        avoid=["world(0, 0, -66)"]),
    "1-5": dict(goal="보물 메모 세 장을 더한 칸에 놓기", cmd="보물", dialog=[
        "보물 메모가 세 장 있어.",
        "메모 1: 가로 **+2**, 세로 **-3**",
        "메모 2: 가로 **-1**, 세로 **+4**",
        "메모 3: 가로 **+1**, 세로 **+1**",
        "금 발판에서 메모 순서대로 가면 보물 칸이야.",
        "보물 칸 바닥에 레드스톤 블록을 놓아.",
        "주황 줄 쪽은 가로 **-**, 분홍 줄 쪽은 세로 **-**야."], steps=[
        ("메모 더하기", "가로는 가로끼리, 세로는 세로끼리 더해.\n"
         "예) (+1, +2) 다음 (+3, -1)이면 (4, 1).", None),
        ("보물 칸에 놓기", "더한 숫자로 ``||blocks:블록 놓기||``!\n높이는 **-1**.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, pos(4, -1, 1))")],
        avoid=["pos(2, -1, 2)"]),
    "1-6": dict(goal="음수 좌표 열쇠 구멍 두 개에 놓기", cmd="열쇠", dialog=[
        "이번엔 금 발판이 격자 **한가운데**야.",
        "열쇠 구멍 두 개의 좌표를 읽어 봐.",
        "주황 줄 쪽은 가로 **-**, 분홍 줄 쪽은 세로 **-**야."], steps=[
        ("음수 좌표", "주황 줄 쪽으로 가면 가로가 -1, -2…\n분홍 줄 쪽으로 가면 세로가 -1, -2…\n"
         "구멍 두 개의 좌표를 적어.", None),
        ("블록 놓기 두 개", "``||blocks:블록 놓기||`` 두 개에 좌표를 넣어.\n숫자 칸에 **-**도 쓸 수 있어.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, pos(-1, -1, 2))\nblocks.place(REDSTONE_BLOCK, pos(2, -1, -1))")],
        avoid=["pos(-2, -1, 1)", "pos(1, -1, -2)"]),
    "1-7": dict(goal="빛나는 블록 바로 위 두 자리에 놓기", cmd="열쇠", dialog=[
        "공중에 빛나는 블록 두 개가 떠 있어.",
        "그 **바로 위** 칸이 열쇠 자리야.",
        "가로, 세로는 바닥 격자로 읽어.",
        "높이는 내 발에서 몇 칸 위인지 세어 봐."], steps=[
        ("높이 세기", "가운데 숫자가 **높이**야.\n내 발이 0, 한 칸 위가 1, 두 칸 위가 2.\n"
         "빛나는 블록 **바로 위** 칸의 높이를 세어.", None),
        ("공중에 놓기", "``||blocks:블록 놓기||`` 두 개에 가로, 높이, 세로를 넣어.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, pos(1, 1, -2))\nblocks.place(REDSTONE_BLOCK, pos(-2, 2, 1))")],
        avoid=["pos(2, 2, -1)", "pos(-1, 3, 1)"]),
    "1-8": dict(goal="순간이동으로 에메랄드 섬 세 개 밟기", cmd="점프", dialog=[
        "구덩이 위에 **에메랄드 섬**이 세 개 있어.",
        "걸어서는 못 가!",
        "순간이동 **(~0, ~0, ~-6)**이면 앞으로 6칸 날아가.",
        "섬 세 개를 모두 밟으면 문이 열려.",
        "떨어지면 금 발판으로 돌아와."], steps=[
        ("순간이동", "``||player:플레이어 순간이동||``에 **(~0, ~0, ~-6)**을 넣어.\n앞으로 6칸 날아가.",
         "player.teleport(pos(0, 0, -6))"),
        ("반복", "섬이 세 개야. 몇 번 날아가야 할까?\n``||loops:반복||``으로 감싸고 횟수를 정해.\n" + EXAMPLE,
         "for (let index = 0; index < 2; index++) {\n    player.teleport(pos(0, 0, -6))\n}")],
        avoid=["index < 3"], success="섬 세 개에 불이 켜지면 문이 열려!"),
    "1-9": dict(goal="별자리 점 다섯 개 모두 채우기", cmd="별", dialog=[
        "별자리 점 **다섯 개**를 모두 채워.",
        "점 1 (0, -3)\n\n점 2 (-2, -1)\n\n점 3 (2, -1)\n\n점 4 (-1, 2)\n\n점 5 (1, 2)",
        "다 채우면 별 모양이 나타나!"], steps=[
        ("점 다섯 개", "점이 다섯 개니까 ``||blocks:블록 놓기||``도 **다섯 개**.\n"
         "(가로, 세로)를 (가로, **-1**, 세로)로 바꿔서 넣어.\n" + EXAMPLE,
         "blocks.place(REDSTONE_BLOCK, pos(1, -1, 1))\nblocks.place(REDSTONE_BLOCK, pos(-1, -1, -1))")],
        avoid=["pos(0, -1, -3)", "pos(-2, -1, -1)", "pos(2, -1, -1)", "pos(-1, -1, 2)", "pos(1, -1, 2)"],
        success="다섯 칸이 다 차면 별이 나타나고 문이 열려!"),
    "1-10": dict(goal="'라나다' 세 글자 좌표에 놓기", cmd="암호", dialog=[
        "암호표를 봐.",
        "가 (1, 2)\n\n나 (-2, 1)\n\n다 (3, -1)\n\n라 (-1, -3)\n\n마 (2, 3)",
        "비밀 단어는 **라나다**야.",
        "세 글자 자리에 레드스톤 블록을 놓아.",
        "다른 글자 자리에 놓으면 처음부터!"], steps=[
        ("암호 풀기", "암호표에서 **라, 나, 다** 좌표를 찾아 적어.\n"
         "예) '가마'라면 가 (1, 2), 마 (2, 3).", None),
        ("블록 놓기 세 개", "세 좌표로 ``||blocks:블록 놓기||`` **세 개**!\n높이는 **-1**.\n"
         "전구 힌트는 '가마'를 놓는 **예시**야.",
         "blocks.place(REDSTONE_BLOCK, pos(1, -1, 2))\nblocks.place(REDSTONE_BLOCK, pos(2, -1, 3))")],
        avoid=["pos(-1, -1, -3)", "pos(-2, -1, 1)", "pos(3, -1, -1)"]),

    # ------------------------------------------------ 트랙 2 에이전트 조종단
    "2-1": dict(goal="초록 길 끝 열쇠 구멍에 에이전트로 놓기"),
    "2-2": dict(goal="빨강 → 노랑 → 파랑 순서로 양털 놓기", cmd="색깔", prep="rgb", dialog=[
        "문 위에 색이 세 개 있어.",
        "왼쪽부터 **빨강 → 노랑 → 파랑**.",
        "발판 앞 구멍 세 칸에 이 순서로 양털을 놓아.",
        "가까운 칸부터! 순서가 틀리면 처음부터야."], steps=[
        ("양털 준비", READY["rgb"], "{prep}\n" + TP),
        ("한 칸 놓기", "앞으로 1칸 → 칸 고르기 → 아래에 놓기.\n"
         "이걸 세 번 해. 칸 번호만 바꿔.",
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nagent.setSlot(1)\nagent.place(DOWN)")],
        avoid=["agent.setSlot(3)"]),
    "2-3": dict(goal="뒤죽박죽 코드를 초록 길 순서로 맞추기", cmd="출발", prep="red",
                template="{prep}\n" + TP + "\nagent.turn(TurnDirection.Right)\nagent.move(FORWARD, 3)\nagent.place(DOWN)\n"
                         "agent.move(FORWARD, 2)\nagent.turn(TurnDirection.Left)\nagent.move(FORWARD, 2)",
                dialog=[
        "연구원의 코드가 뒤죽박죽 섞였어!",
        "블록은 다 맞는데 **순서**가 틀렸어.",
        "초록 길을 보면서 순서를 맞춰 줘."], steps=[
        ("순서 맞추기", "초록 길을 눈으로 따라가 봐.\n블록을 끌어서 **순서만** 바꿔.\n숫자는 안 고쳐도 돼.", None)],
        avoid=["agent.move(FORWARD, 2)\n    agent.turn(TurnDirection.Left)\n    agent.move(FORWARD, 3)"]),
    "2-4": dict(goal="등 뒤 깊숙한 열쇠 구멍에 에이전트로 놓기", cmd="출발", prep="red", dialog=[
        "이번엔 금 발판에 서면 **입구 쪽**을 보게 돼.",
        "에이전트도 나랑 같은 쪽을 봐.",
        "열쇠 구멍은 내 **등 뒤** 멀리 있어.",
        "에이전트 몸을 기준으로 왼쪽, 오른쪽을 생각해."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("뒤쪽으로 가기", "열쇠 구멍은 내 **등 뒤**야.\n"
         "에이전트가 되었다고 생각하고 돌아 봐.\n돌기와 이동을 이어 붙여.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.turn(TurnDirection.Right)\nagent.move(FORWARD, 1)\nagent.place(DOWN)")],
        avoid=["agent.turn(TurnDirection.Left)"]),
    "2-5": dict(goal="세 번 꺾이는 길 끝 열쇠 구멍에 놓기", cmd="출발", prep="red", dialog=[
        "길이 **세 번** 꺾여.",
        "탐구 노트에 길을 화살표로 그려 봐.",
        "화살표를 보면서 에이전트 코드를 짜."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("꺾이는 곳마다", "화살표 하나에 블록 하나씩 옮겨.\n앞으로 몇 칸? 어느 쪽으로 돌기?\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nagent.turn(TurnDirection.Left)\nagent.move(FORWARD, 1)\n"
         "agent.place(DOWN)")],
        avoid=["agent.move(FORWARD, 2)", "agent.move(FORWARD, 3)"]),
    "2-6": dict(goal="먼 구멍과 가까운 구멍 두 곳에 배달하기", cmd="배달", prep="red", dialog=[
        "먼 열쇠 구멍에 블록을 배달해.",
        "돌아오면서 출발대 바로 앞 구멍에도 하나!",
        "뒤로 돌려면 몇 번 돌아야 할까?"], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("배달하고 돌아오기", "먼 구멍에 놓고 **뒤로 돌아**.\n몇 번 돌면 뒤를 볼까?\n"
         "돌아오는 길에 가까운 구멍에도 놓아.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 2)\nagent.place(DOWN)\nagent.turn(TurnDirection.Right)")],
        avoid=["agent.move(FORWARD, 5)", "agent.move(FORWARD, 4)"]),
    "2-7": dict(goal="꺾이는 길 세 곳에 빨강·노랑·파랑 놓기", cmd="색깔", prep="rgb", dialog=[
        "꺾이는 길에 열쇠 구멍이 세 개 있어.",
        "가까운 곳부터 **빨강, 노랑, 파랑** 양털을 놓아.",
        "색을 바꿀 땐 칸을 골라. 색이 틀리면 처음부터!"], steps=[
        ("양털 준비", READY["rgb"], "{prep}\n" + TP),
        ("가고, 고르고, 놓기", "구멍에 닿을 때마다 ``||agent:에이전트가 슬롯 선택||``으로 색을 골라.\n그리고 아래에 놓아.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nagent.setSlot(1)\nagent.place(DOWN)\n"
         "agent.turn(TurnDirection.Left)\nagent.move(FORWARD, 1)\nagent.setSlot(2)\nagent.place(DOWN)")],
        avoid=["agent.setSlot(3)"]),
    "2-8": dict(goal="벽을 넘어 끝 열쇠 구멍에 놓기", cmd="출발", prep="red", dialog=[
        "길 가운데 **두 칸 높이** 벽이 있어.",
        "에이전트는 **위로**, **아래로**도 갈 수 있어.",
        "벽을 넘어서 끝의 열쇠 구멍에 놓아."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("위로, 아래로", "``||agent:에이전트가 이동||``에서 **위로**, **아래로**를 고를 수 있어.\n"
         "벽 높이만큼 올라가서 넘고, 다시 내려와.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nagent.move(UP, 1)\nagent.move(FORWARD, 1)\nagent.move(DOWN, 1)")],
        avoid=["agent.move(UP, 2)"]),
    "2-9": dict(goal="반복으로 계단 길 끝에 놓기 (블록 6개 이하)", cmd="출발", prep="red", dialog=[
        "계단처럼 생긴 길이야.",
        "같은 모양이 몇 번 나오는지 찾아봐.",
        "반복 블록으로 짧게 짜!",
        "블록 **6개 이하**면 금색 도장."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("같은 모양 찾기", "계단 한 칸을 가는 블록을 찾아.\n그 블록을 ``||loops:반복||`` 안에 넣고 횟수를 세.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nfor (let index = 0; index < 2; index++) {\n    agent.move(FORWARD, 1)\n"
         "    agent.turn(TurnDirection.Right)\n}\nagent.place(DOWN)")],
        avoid=["index < 4"]),
    "2-10": dict(goal="미로 세 곳에 빨강·노랑·파랑 차례로 놓기", cmd="색깔", prep="rgb", dialog=[
        "에이전트 **졸업 시험**이야!",
        "미로를 지나면서 열쇠 구멍 세 곳에",
        "**빨강, 노랑, 파랑**을 차례로 놓아."], steps=[
        ("양털 준비", READY["rgb"], "{prep}\n" + TP),
        ("졸업 시험", "이동, 돌기, 칸 고르기, 놓기를 모두 써.\n탐구 노트에 길과 색을 먼저 그려.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nagent.setSlot(1)\nagent.place(DOWN)")],
        avoid=["agent.move(FORWARD, 3)"]),

    # ------------------------------------------------ 트랙 3 조건 탐정단
    "3-1": dict(goal="수수께끼 답을 '암호 숫자'로 입력하기", cmd="암호", param=True, say="암호 3", dialog=[
        "탐정 부엉이의 수수께끼!",
        "**다리가 4개인 동물 2마리. 다리는 모두 몇 개?**",
        "채팅에 **암호**와 답을 치면 문이 열리게 만들어.",
        "답이 맞으면 열쇠 구멍 **(~0, ~-1, ~-2)**에 블록 놓기.",
        "틀리면 '틀렸어!'라고 말하기."], steps=[
        ("숫자 받기", "채팅에 **암호 3**이라고 치면 ``||variables:num1||``에 3이 들어가.", None),
        ("만약 / 아니면", "``||logic:만약||`` num1이 답과 같으면 → 열쇠 구멍에 블록 놓기.\n"
         "``||logic:아니면||`` → '틀렸어!' 말하기.\n전구 힌트의 3은 **예시**야. 수수께끼 답으로 바꿔.",
         "if (num1 == 3) {\n    blocks.place(REDSTONE_BLOCK, pos(0, -1, -2))\n} else {\n    player.say(\"틀렸어!\")\n}")],
        avoid=["num1 == 8"], success="**3** 대신 수수께끼 답을 넣어서 쳐.\n\n맞으면 문이 열리고, 틀리면 '틀렸어!'가 나와."),
    "3-2": dict(goal="'안전!' 칸만 밟고 에메랄드 줄까지 가기", cmd=None, dialog=[
        "깜깜한 타일 중에 **안전한 칸**이 숨어 있어.",
        "안전한 칸은 두 칸 아래에 **금 블록**이 있어.",
        "위험한 칸에 오래 서 있으면 처음 자리로 가.",
        "걸을 때마다 '안전!', '위험!'을 말하는 코드를 만들어.",
        "'안전!' 칸만 밟고 **에메랄드 줄**까지 가!"], steps=[
        ("걸을 때마다", "``||player:플레이어가 걸을 때||`` 안의 코드는 내가 걸을 때마다 실행돼.", None),
        ("발밑 살피기", "``||logic:만약||``에 ``||blocks:블록 테스트||``를 끼워.\n"
         "발밑 두 칸 아래 **(~0, ~-2, ~0)**를 살펴.\n"
         "맞으면 '안전!', ``||logic:아니면||`` '위험!'.\n"
         "전구 힌트의 **다이아몬드**는 예시야. 미션의 블록으로 바꿔.",
         "if (blocks.testForBlock(DIAMOND_BLOCK, pos(0, -2, 0))) {\n    player.say(\"안전!\")\n} else {\n"
         "    player.say(\"위험!\")\n}")],
        avoid=["GOLD_BLOCK"], success="'안전!' 칸만 밟고 에메랄드 줄까지 가면 문이 열려!"),
    "3-3": dict(goal="에이전트가 스스로 길을 찾아 끝에 놓기", cmd="출발", prep="red", dialog=[
        "꼬불꼬불한 길이야.",
        "에이전트가 **혼자** 길을 찾게 해 보자.",
        "**10번** 반복해.",
        "앞이 막혔으면 **오른쪽**으로 돌기, 아니면 앞으로 1칸.",
        "다 가면 아래에 블록을 놓아."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("막히면 돌기", "``||logic:만약||`` ``||agent:에이전트가 감지||``(앞)이면 → 돌기.\n"
         "``||logic:아니면||`` → 앞으로 1칸.\n"
         "이걸 ``||loops:반복||`` 안에 넣어. 마지막에 아래에 놓기!\n"
         "전구 힌트의 횟수와 방향은 **예시**야. 미션을 보고 바꿔.",
         "{prep}\n" + TP + "\nfor (let index = 0; index < 3; index++) {\n"
         "    if (agent.detect(AgentDetection.Block, FORWARD)) {\n        agent.turn(TurnDirection.Left)\n"
         "    } else {\n        agent.move(FORWARD, 1)\n    }\n}\nagent.place(DOWN)")],
        avoid=["index < 10", "TurnDirection.Right"]),
    "3-4": dict(goal="빨강은 왼쪽, 파랑은 오른쪽! 길 끝에 놓기", cmd="출발", prep="red", dialog=[
        "바닥 색이 길을 알려 줘.",
        "**빨강**이면 왼쪽, **파랑**이면 오른쪽!",
        "**6번** 반복해. 앞으로 1칸 가고, 바닥 색을 보고 돌기.",
        "다 가면 아래에 블록을 놓아."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("바닥 색 보기", "``||agent:에이전트가 살펴보기||``(아래)로 바닥 블록을 알아내.\n"
         "``||logic:만약||``으로 색을 비교해. 빨강이면 왼쪽, 파랑이면 오른쪽!\n"
         "마지막에 아래에 놓기.\n전구 힌트의 **노랑**은 예시야.",
         "{prep}\n" + TP + "\nfor (let index = 0; index < 2; index++) {\n    agent.move(FORWARD, 1)\n"
         "    if (agent.inspect(AgentInspection.Block, DOWN) == YELLOW_WOOL) {\n        agent.turn(TurnDirection.Left)\n"
         "    }\n}\nagent.place(DOWN)")],
        avoid=["index < 6", "RED_WOOL", "BLUE_WOOL"]),
    "3-5": dict(goal="다이아몬드가 숨은 칸에만 레드스톤 놓기", cmd="판별", dialog=[
        "검은 타일이 **6칸** 있어.",
        "두 칸 아래에 **다이아몬드**가 있는 칸만 진짜야.",
        "한 칸씩 가면서 살펴보고, 진짜에만 레드스톤 블록을 놓아.",
        "가짜에 놓으면 처음부터!"], steps=[
        ("한 칸 가서 살피기", "``||player:플레이어 순간이동||`` **(~0, ~0, ~-2)**로 다음 타일로 가.\n"
         "``||logic:만약||`` 발밑 두 칸 아래가 맞는 블록이면\n"
         "발밑 **(~0, ~-1, ~0)**에 레드스톤 블록!", None),
        ("반복으로 6칸", "그걸 타일 수만큼 ``||loops:반복||``해.\n전구 힌트의 횟수와 **금 블록**은 예시야.",
         "for (let index = 0; index < 2; index++) {\n    player.teleport(pos(0, 0, -2))\n"
         "    if (blocks.testForBlock(GOLD_BLOCK, pos(0, -2, 0))) {\n"
         "        blocks.place(REDSTONE_BLOCK, pos(0, -1, 0))\n    }\n}")],
        avoid=["index < 6", "DIAMOND_BLOCK"]),
    "3-6": dict(goal="다이아는 레드스톤, 금은 청금석, 나머지는 그대로", cmd="신호", dialog=[
        "타일 **5칸**을 한 칸씩 살펴봐.",
        "두 칸 아래가 **다이아몬드**면 → 레드스톤 블록",
        "두 칸 아래가 **금**이면 → 청금석 블록",
        "둘 다 아니면 → 아무것도 안 놓기",
        "블록은 내 발밑 **(~0, ~-1, ~0)**에 놓아."], steps=[
        ("아니면 만약", "``||logic:만약||`` 블록의 ➕를 누르면 ``||logic:아니면 만약||``이 생겨.\n"
         "다이아몬드면 레드스톤 블록.\n아니면 만약 금이면 청금석 블록.", None),
        ("반복으로 5칸", "한 칸씩 **(~0, ~0, ~-2)**로 순간이동하며 살펴.\n"
         "전구 힌트의 횟수와 블록은 **예시**야.",
         "for (let index = 0; index < 2; index++) {\n    player.teleport(pos(0, 0, -2))\n"
         "    if (blocks.testForBlock(DIAMOND_BLOCK, pos(0, -2, 0))) {\n"
         "        blocks.place(REDSTONE_BLOCK, pos(0, -1, 0))\n"
         "    } else if (blocks.testForBlock(IRON_BLOCK, pos(0, -2, 0))) {\n"
         "        blocks.place(GLOWSTONE, pos(0, -1, 0))\n    }\n}")],
        avoid=["index < 5", "LAPIS_LAZULI_BLOCK", "GOLD_BLOCK"]),
    "3-7": dict(goal="'온도 35', '온도 12' 순서로 두 구멍 채우기", cmd="온도", param=True, say="온도 35", dialog=[
        "채팅에 **온도**와 숫자를 쳐서 구멍을 채워.",
        "숫자가 **30보다 크면** → 뜨거운 구멍 **(~2, ~-1, ~-2)**",
        "아니면 → 차가운 구멍 **(~-2, ~-1, ~-2)**",
        "먼저 **온도 35**, 그다음 **온도 12**를 쳐.",
        "차가운 구멍이 먼저 차면 처음부터!"], steps=[
        ("크다, 작다", "``||logic:만약||`` num1이 30**보다 크면** → 뜨거운 구멍에 블록.\n"
         "``||logic:아니면||`` → 차가운 구멍에 블록.\n전구 힌트의 10은 **예시**야.",
         "if (num1 > 10) {\n    blocks.place(REDSTONE_BLOCK, pos(2, -1, -2))\n} else {\n"
         "    blocks.place(REDSTONE_BLOCK, pos(-2, -1, -2))\n}")],
        avoid=["num1 > 30"], success="**온도 35**를 치고, 이어서 **온도 12**를 쳐.\n\n두 구멍이 차면 문이 열려!"),
    "3-8": dict(goal="다이아 그리고 금, 두 조건 맞는 칸에만 놓기", cmd="판별", dialog=[
        "진짜 봉인은 두 가지가 **모두** 맞아.",
        "두 칸 아래 **(~0, ~-2, ~0)**이 **다이아몬드**",
        "**그리고** 세 칸 아래 **(~0, ~-3, ~0)**이 **금**",
        "타일 **5칸**을 **(~0, ~0, ~-2)**씩 가면서 살펴.",
        "진짜에만 레드스톤 블록을 놓아."], steps=[
        ("그리고", "``||logic:그리고||`` 블록에 조건 두 개를 끼워.\n둘 다 맞아야 참이야.", None),
        ("반복으로 5칸", "**(~0, ~0, ~-2)**씩 순간이동하며 살펴.\n진짜면 발밑 (~0, ~-1, ~0)에 레드스톤 블록.\n"
         "전구 힌트의 횟수와 블록은 **예시**야.",
         "for (let index = 0; index < 2; index++) {\n    player.teleport(pos(0, 0, -2))\n"
         "    if (blocks.testForBlock(DIAMOND_BLOCK, pos(0, -2, 0)) && blocks.testForBlock(IRON_BLOCK, pos(0, -3, 0))) {\n"
         "        blocks.place(REDSTONE_BLOCK, pos(0, -1, 0))\n    }\n}")],
        avoid=["index < 5", "GOLD_BLOCK"]),
    "3-9": dict(goal="에이전트가 꺾인 길 끝까지 스스로 찾아가기", cmd="출발", prep="red", dialog=[
        "이번 길은 왼쪽으로도, 오른쪽으로도 꺾여.",
        "에이전트가 혼자 찾게 해 보자. **13번** 반복해.",
        "앞이 막혔으면 → 왼쪽도 막혔으면 오른쪽으로, 아니면 왼쪽으로 돌기",
        "앞이 안 막혔으면 → 앞으로 1칸",
        "다 가면 아래에 블록을 놓아."], steps=[
        ("에이전트 준비", READY["red"], "{prep}\n" + TP),
        ("만약 안의 만약", "앞이 막히면 왼쪽도 살펴봐.\n"
         "``||logic:만약||`` 안에 ``||logic:만약||``을 또 넣으면 돼.\n전구 힌트의 횟수는 **예시**야.",
         "{prep}\n" + TP + "\nfor (let index = 0; index < 3; index++) {\n"
         "    if (agent.detect(AgentDetection.Block, FORWARD)) {\n"
         "        if (agent.detect(AgentDetection.Block, LEFT)) {\n            agent.turn(TurnDirection.Right)\n"
         "        } else {\n            agent.turn(TurnDirection.Left)\n        }\n    } else {\n"
         "        agent.move(FORWARD, 1)\n    }\n}\nagent.place(DOWN)")],
        avoid=["index < 13"]),
    "3-10": dict(goal="두 줄 10칸 중 다이아 칸에만 레드스톤 놓기", cmd="판별", dialog=[
        "봉인 후보가 두 줄, 모두 **10칸**이야.",
        "첫 줄: 앞으로 **(~0, ~0, ~-2)**씩 **5번**",
        "옆 줄로: 오른쪽 **(~2, ~0, ~0)**",
        "둘째 줄: 뒤로 **(~0, ~0, ~2)**씩 돌아오기",
        "칸마다 두 칸 아래가 다이아몬드면 레드스톤 블록!"], steps=[
        ("한 칸 검사", "``||logic:만약||`` (~0, ~-2, ~0)이 다이아몬드면\n발밑 (~0, ~-1, ~0)에 레드스톤 블록.", None),
        ("두 줄 돌기", "첫 줄을 가며 검사 → 옆 줄로 옮겨서 검사 → 둘째 줄을 돌아오며 검사.\n"
         "``||loops:반복||``이 두 개 필요해.\n전구 힌트의 횟수는 **예시**야.",
         "for (let index = 0; index < 2; index++) {\n    player.teleport(pos(0, 0, -2))\n"
         "    if (blocks.testForBlock(DIAMOND_BLOCK, pos(0, -2, 0))) {\n"
         "        blocks.place(REDSTONE_BLOCK, pos(0, -1, 0))\n    }\n}\nplayer.teleport(pos(2, 0, 0))")],
        avoid=["index < 5", "index < 4"]),

    # ------------------------------------------------ 트랙 4 반복 건축단
    "4-1": dict(goal="반복으로 5칸 다리 놓기"),
    "4-2": dict(goal="반복으로 12칸 다리 (블록 5개 이하)", cmd="다리", prep="oak", dialog=[
        "이번 다리는 **12칸**이야!",
        "규칙: 코드 블록은 **5개까지만**.",
        "반복 블록으로 짧게 만들어 봐."], steps=[
        ("에이전트 준비", READY["oak"], "{prep}\n" + TP),
        ("긴 다리", "'앞으로 1, 아래에 놓기'를 ``||loops:반복||``으로 감싸.\n구덩이가 몇 칸인지 세어서 횟수를 정해.\n"
         + EXAMPLE,
         "{prep}\n" + TP + "\nfor (let index = 0; index < 3; index++) {\n    agent.move(FORWARD, 1)\n    agent.place(DOWN)\n}")],
        avoid=["index < 12"]),
    "4-3": dict(goal="검은 복도 10칸에 발광석 놓기", cmd="불", dialog=[
        "복도 **10칸**이 깜깜해!",
        "이번엔 에이전트 없이 **내가** 직접 가.",
        "한 칸 가고, 발밑에 발광석 하나.",
        "이걸 몇 번 하면 될까?"], steps=[
        ("한 칸 가고 하나 놓기", "``||player:플레이어 순간이동||`` **(~0, ~0, ~-1)**로 한 칸 가.\n"
         "``||blocks:블록 놓기||``로 발광석을 발밑 **(~0, ~-1, ~0)**에.", None),
        ("반복", "그걸 복도 칸 수만큼 ``||loops:반복||``!\n" + EXAMPLE,
         "for (let index = 0; index < 2; index++) {\n    player.teleport(pos(0, 0, -1))\n"
         "    blocks.place(GLOWSTONE, pos(0, -1, 0))\n}")],
        avoid=["index < 10"]),
    "4-4": dict(goal="4×4 둘레 12칸 채우기 (반복 안의 반복)", cmd="울타리", prep="oak", dialog=[
        "**4×4** 네모의 둘레 **12칸**을 채워.",
        "첫 칸은 금 발판 바로 앞이야.",
        "한 변을 놓고 돌기. 이걸 몇 번 할까?",
        "반복 안에 반복을 넣어 봐."], steps=[
        ("에이전트 준비", READY["oak"] + "\n그리고 앞으로 1칸. 첫 칸은 금 발판 바로 앞이야.",
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)"),
        ("한 변, 그리고 돌기", "'아래에 놓기, 앞으로 1'을 반복하면 한 변.\n한 변이 끝나면 오른쪽으로 돌기.\n"
         "그걸 또 반복하면 네 변! ``||loops:반복||`` 안에 ``||loops:반복||``.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nfor (let index = 0; index < 2; index++) {\n"
         "    for (let index2 = 0; index2 < 2; index2++) {\n        agent.place(DOWN)\n        agent.move(FORWARD, 1)\n"
         "    }\n    agent.turn(TurnDirection.Right)\n}")],
        avoid=["index < 4", "index2 < 3"]),
    "4-5": dict(goal="초록 칸 위에 5층 탑 쌓기", cmd="탑", prep="glow", dialog=[
        "**초록 칸** 위에 **5층** 탑을 쌓아.",
        "먼저 에이전트를 초록 칸 위로 보내.",
        "그다음 '위로 1, 아래에 놓기'를 반복해."], steps=[
        ("에이전트 준비", READY["glow"], "{prep}\n" + TP),
        ("한 층씩 쌓기", "에이전트를 초록 칸 위로 보내.\n'위로 1, 아래에 놓기'를 반복해.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nfor (let index = 0; index < 2; index++) {\n    agent.move(UP, 1)\n"
         "    agent.place(DOWN)\n}")],
        avoid=["index < 5", "agent.move(FORWARD, 2)"]),
    "4-6": dict(goal="높은 곳까지 계단 4칸 놓기", cmd="계단", prep="oak", dialog=[
        "높은 곳까지 계단 **4칸**을 놓아.",
        "한 칸 오르고, 한 칸 가고, 놓기.",
        "몇 번 반복할까?"], steps=[
        ("에이전트 준비", READY["oak"], "{prep}\n" + TP),
        ("계단 한 칸", "위로 1 → 앞으로 1 → 아래에 놓기.\n이게 계단 한 칸이야. 몇 번 반복할까?\n" + EXAMPLE,
         "{prep}\n" + TP + "\nfor (let index = 0; index < 2; index++) {\n    agent.move(UP, 1)\n"
         "    agent.move(FORWARD, 1)\n    agent.place(DOWN)\n}")],
        avoid=["index < 4"]),
    "4-7": dict(goal="초록 칸 세 개 위에 3층 벽(9칸) 쌓기", cmd="벽", prep="glow", dialog=[
        "초록 칸 세 개 위에 **3층** 벽을 쌓아. 모두 9칸!",
        "한 줄 쌓고, 옆으로 가서 내려오기.",
        "반복 안에 반복을 넣어 봐."], steps=[
        ("에이전트 준비", READY["glow"], "{prep}\n" + TP),
        ("한 줄 쌓고 옆으로", "'위로 1, 아래에 놓기'를 반복하면 한 줄.\n그다음 앞으로 1칸 가서 바닥까지 내려와.\n"
         "그걸 또 반복! 반복 안의 반복이야.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nfor (let index = 0; index < 2; index++) {\n"
         "    for (let index2 = 0; index2 < 2; index2++) {\n        agent.move(UP, 1)\n        agent.place(DOWN)\n    }\n"
         "    agent.move(FORWARD, 1)\n    agent.move(DOWN, 2)\n}")],
        avoid=["index < 3", "index2 < 3", "agent.move(DOWN, 3)"]),
    "4-8": dict(goal="검은 칸 9개에 발광석 격자 무늬", cmd="무늬", dialog=[
        "검은 칸 **9개**에 발광석을 놓아.",
        "한 줄: **(~0, ~0, ~-2)**로 가면서 **3번** 놓기",
        "줄이 끝나면 **(~2, ~0, ~6)**으로 다음 줄 처음으로",
        "반복 안에 반복을 넣어 봐."], steps=[
        ("한 줄", "**(~0, ~0, ~-2)**로 순간이동하고, 발밑 **(~0, ~-1, ~0)**에 발광석.\n이걸 반복하면 한 줄.", None),
        ("다음 줄로", "줄이 끝나면 **(~2, ~0, ~6)**으로 다음 줄 처음으로!\n그걸 또 반복해.\n" + EXAMPLE,
         "for (let index = 0; index < 2; index++) {\n    for (let index2 = 0; index2 < 2; index2++) {\n"
         "        player.teleport(pos(0, 0, -2))\n        blocks.place(GLOWSTONE, pos(0, -1, 0))\n    }\n"
         "    player.teleport(pos(2, 0, 6))\n}")],
        avoid=["index < 3", "index2 < 3"]),
    "4-9": dict(goal="6×6 둘레 20칸 (블록 5개 이하 도전)", cmd="울타리", prep="oak", dialog=[
        "**6×6** 큰 울타리, 둘레 **20칸**!",
        "15번 방 울타리 코드에서 숫자 하나만 바꾸면 될까?",
        "블록 5개 이하면 금색 도장."], steps=[
        ("에이전트 준비", READY["oak"] + "\n그리고 앞으로 1칸. 첫 칸은 금 발판 바로 앞이야.",
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)"),
        ("15번 방 코드 다시 쓰기", "15번 방 울타리 코드와 모양이 같아.\n숫자 하나만 바꾸면 될까?\n" + EXAMPLE,
         "{prep}\n" + TP + "\nagent.move(FORWARD, 1)\nfor (let index = 0; index < 2; index++) {\n"
         "    for (let index2 = 0; index2 < 2; index2++) {\n        agent.place(DOWN)\n        agent.move(FORWARD, 1)\n"
         "    }\n    agent.turn(TurnDirection.Right)\n}")],
        avoid=["index < 4", "index2 < 5"]),
    "4-10": dict(goal="섬 사이 다리 4칸씩, 3번 놓기", cmd="다리", prep="oak", dialog=[
        "구덩이에 섬이 두 개 있어.",
        "섬과 섬 사이는 **4칸**씩.",
        "다리 4칸 놓고, 섬 하나 건너뛰기.",
        "이걸 **3번** 하면 끝!"], steps=[
        ("에이전트 준비", READY["oak"], "{prep}\n" + TP),
        ("다리 놓고 섬 건너뛰기", "다리 한 묶음(앞으로 1, 아래에 놓기 반복)을 놓아.\n섬 한 칸은 그냥 지나가.\n"
         "그걸 또 반복해.\n" + EXAMPLE,
         "{prep}\n" + TP + "\nfor (let index = 0; index < 2; index++) {\n"
         "    for (let index2 = 0; index2 < 2; index2++) {\n        agent.move(FORWARD, 1)\n        agent.place(DOWN)\n"
         "    }\n    agent.move(FORWARD, 1)\n}")],
        avoid=["index < 3", "index2 < 4"]),
}


def rago(word):
    """'출발이라고', '다리라고'처럼 받침에 맞는 조사."""
    ch = word.strip()[-1]
    if "가" <= ch <= "힣":
        return "이라고" if (ord(ch) - 0xAC00) % 28 else "라고"
    if ch.isdigit():
        return "이라고" if ch in "013678" else "라고"
    return "라고"


def event_wrap(room, body):
    """이벤트 블록(채팅 명령 또는 걸을 때)으로 코드를 감싼다."""
    if room["cmd"] is None:
        head = "player.onTravelled(WALK, function () {"
    else:
        arg = "num1" if room.get("param") else ""
        head = f'player.onChat("{room["cmd"]}", function ({arg}) {{'
    if not body:
        return head + "\n})"
    inner = "\n".join("    " + line if line else line for line in body.split("\n"))
    return head + "\n" + inner + "\n})"


def code_block(kind, code):
    return f"```{kind}\n{code}\n```"


def paras(text):
    """줄마다 한 문단으로(마크다운은 줄바꿈 하나를 띄어쓰기로 붙여 버린다)."""
    return text.replace("\n\n", "\n").replace("\n", "\n\n")


def render(rid, label, title, stars, concept):
    room = ROOMS[rid]
    prep = PREP.get(room.get("prep"), "")
    sub = lambda s: s.replace("{prep}", prep) if s else s
    out = [f"# {label} {title}", "",
           code_block("template", event_wrap(room, sub(room.get("template", "")))), "",
           "## 미션 @showdialog", "", f"**{label} · {concept} · {title}** {'★' * stars}"]
    for line in room["dialog"]:  # 첫 화면: 한 줄에 한 가지
        out += ["", paras(line)]
    for i, (head, text, code) in enumerate(room["steps"], 1):
        out += ["", f"## {i}단계: {head}", "", paras(text)]
        if code:
            out += ["", code_block("blocks", event_wrap(room, sub(code)))]
    n = len(room["steps"]) + 1
    if room["cmd"] is None:
        how = ["1. 오른쪽 아래 초록 **▶** 버튼을 눌러. 코드 빌더가 닫혀.",
               "2. **금 발판**에서 출발해.",
               "3. 천천히 걸어 봐."]
    else:
        say = room.get("say", room["cmd"])
        how = ["1. 오른쪽 아래 초록 **▶** 버튼을 눌러. 코드 빌더가 닫혀.",
               "2. **금 발판** 위에 서.",
               f"3. **T** 키를 누르고 **{say}**{rago(say)} 쳐."]
    success = room.get("success", "문이 열리면 성공! 다음 방으로 가.")
    out += ["", f"## {n}단계: 실행", ""] + how + ["", paras(success), "",
            "~hint 잘 안 되면?", "",
            "코드를 고치고 다시 **▶**를 눌러.", "",
            "방을 처음처럼 되돌리려면 입구 옆 **우는 흑요석** 발판을 밟아.", "", "hint~", ""]
    return "\n".join(out)


VISIBLE = re.compile(r"agent\.setItem\(.*\)|agent\.teleportToPlayer\(\)")  # 기본 가이드에도 남기는 준비 블록
HINT_NOTE = "선생님이 열어 준 **힌트판**이야.\n\n단계마다 전구를 누르면 코드 예시가 보여."
HELP_LINE = "그래도 막히면 선생님께 **연구원 답지**를 부탁해."


def prep_only(code):
    """이벤트 블록 안쪽이 에이전트 준비(재료 주기, 내 옆으로 부르기)뿐인지. 정답이 아니라서 기본 가이드에도 보여 준다."""
    inner = [l.strip() for l in code.split("\n")[1:-1] if l.strip()]
    return bool(inner) and all(VISIBLE.fullmatch(l) for l in inner)


def plain(md):
    """기본 가이드: 정답 꼴이 보이는 전구 힌트를 뺀다.
    MakeCode는 단계 안 첫 코드 칸부터를 전구 힌트로 쓰고, ghost 칸은 힌트에서 빼되 도구 상자에는 블록을 넣는다.
    그래서 준비 단계 말고는 blocks 칸을 ghost로 바꾸고, 그 단계의 '전구 힌트' 문장을 지운다."""
    parts = re.split(r"(?m)^(?=## )", md)
    out = []
    for part in parts:
        shown = False

        def swap(m):
            nonlocal shown
            if prep_only(m.group(1)):
                shown = True
                return m.group(0)
            return "```ghost\n" + m.group(1) + "\n```"
        part = re.sub(r"```blocks\n(.*?)\n```", swap, part, flags=re.S)
        if part.startswith("## ") and not shown:
            lines = []
            for line in part.split("\n"):
                if "전구" in line:
                    keep, drop = [], False
                    for x in re.split(r"(?<=[.!?]) ", line):  # '전구 힌트는 예시야. 방에 맞게 바꿔.'는 두 문장 다 뺀다
                        drop = "전구" in x or (drop and "바꿔" in x)
                        if not drop:
                            keep.append(x)
                    line = " ".join(keep)
                    if not line:
                        if lines and not lines[-1].strip():
                            lines.pop()
                        continue
                lines.append(line)
            part = "\n".join(lines)
        out.append(part)
    md = "".join(out)
    return md.replace("\nhint~", "\n" + HELP_LINE + "\n\nhint~")


def hinted(md):
    """힌트판: 원본 그대로에 제목 꼬리표와 첫 화면 안내 두 줄을 붙인다."""
    head, rest = md.split("\n", 1)
    md = head + " (힌트판)\n" + rest
    return re.sub(r"(## 미션 @showdialog\n\n\*\*[^\n]+\n)", lambda m: m.group(1) + "\n" + HINT_NOTE + "\n", md, count=1)


def write_all(rooms, tracks):
    """기본 가이드(training/)와 힌트판(hint/) 마크다운, pxt.json files 목록을 쓴다(한 길 순서).
    돌려주는 값: {rid: 기본 가이드 저장소 경로(.md 뺌)}."""
    paths = {}
    for r in rooms:
        if r.rid in HANDWRITTEN:
            with open(os.path.join(HAND_DIR, r.key + ".md"), encoding="utf-8") as fp:
                md = fp.read()
        else:
            md = render(r.rid, r.label, r.title, r.stars, tracks[r.concept]["short"])
        for folder, text in ((PLAIN_DIR, plain(md)), (HINT_DIR, hinted(md))):
            os.makedirs(os.path.join(REPO, folder), exist_ok=True)
            with open(os.path.join(REPO, folder, r.key + ".md"), "w", encoding="utf-8") as fp:
                fp.write(text)
        paths[r.rid] = f"{PLAIN_DIR}/{r.key}"
    write_readme(rooms, tracks)
    pxt_path = os.path.join(REPO, "pxt.json")
    with open(pxt_path, encoding="utf-8") as fp:
        pxt = json.load(fp)
    pxt["files"] = (["README.md", "training/start.md"] + [p + ".md" for p in paths.values()]
                    + [f"{HINT_DIR}/{r.key}.md" for r in rooms])
    with open(pxt_path, "w", encoding="utf-8") as fp:
        json.dump(pxt, fp, ensure_ascii=False, indent=4)
        fp.write("\n")
    return paths


README = """# 코딩 탈출 작전 코드 빌더 가이드

폭스 AI 연구소 Minecraft Education 수업 '코딩 탈출 작전'에서 쓰는 MakeCode 튜토리얼 모음입니다.
월드 안에서 방에 들어가면 코드 빌더(C 키)에 그 방 가이드가 열립니다.

## 가이드 목록 (연구원 훈련소, 한 길 40개 방)

훈련소는 로비에서 북쪽으로 이어진 한 길입니다. 4개 방씩 10개 구역이고, 구역마다 좌표 → 에이전트 → 반복 → 조건 방이 하나씩 있습니다.
시작 안내 '연구원 수첩'은 training/start.md(C 키 기본 화면)입니다.

| 방 | 구역 | 개념 | 이름 | 기본 가이드 | 힌트판 |
|---|---|---|---|---|---|
{rows}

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
"""


def write_readme(rooms, tracks):
    rows = "\n".join(f"| {r.n} | {r.zone} | {tracks[r.concept]['short']} | {r.title} | {PLAIN_DIR}/{r.key}.md "
                     f"| {HINT_DIR}/{r.key}.md |" for r in rooms)
    with open(os.path.join(REPO, "README.md"), "w", encoding="utf-8") as fp:
        fp.write(README.replace("{rows}", rows))


if __name__ == "__main__":
    import training
    o = training.main()
    paths = write_all(o["path_rooms"], training.TRACKS)
    print(f"가이드 {len(paths)}개 (손으로 쓴 것 {len(HANDWRITTEN)}개 포함)")
