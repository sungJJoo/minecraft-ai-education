# 2단계 '최종 탈출' 월드(4명 멀티): 네 날개 × 방 3개, 교차 단서, 통제실 엘리베이터, 통제실 4중 봉인 릴레이
import json

import engine as E
from engine import agent_room, grid_room, rel, tp_room, vec, world_xz

VERSION = "0.4"
WORLD_NAME = "코딩 탈출 작전 - 최종 탈출 (버전 A) v" + VERSION
SPAWN = (0, 1, 5)
SPAWN_YAW = 180
CONTROL = 5  # 통제실은 '트랙 5'로 짓는다. 로비와 떨어진 곳에 있고 엘리베이터(순간이동)로 간다.

TRACKS = {
    1: dict(d=(0, -1), color="yellow_wool", name="좌표 날개", short="좌표"),
    2: dict(d=(1, 0), color="lime_wool", name="에이전트 날개", short="에이전트"),
    3: dict(d=(0, 1), color="purple_wool", name="조건 날개", short="조건"),
    4: dict(d=(-1, 0), color="orange_wool", name="반복 날개", short="반복"),
    CONTROL: dict(d=(1, 0), origin=(30, 44), color="red_wool", name="중앙 통제실", short="통제실"),
}
STYLE = E.Style(floor="smooth_stone", base="polished_deepslate", wall="deepslate_bricks", ceil="deepslate_tiles",
                ceil_light=True, cover="deepslate_tiles")
LAMP = {1: (0, 4, -2), 2: (2, 4, 0), 3: (0, 4, 2), 4: (-2, 4, 0)}  # 유리 엘리베이터 면마다 날개 봉인 등
START_AGENT = "'에이전트를 플레이어에게 순간이동'으로 시작해. "

PIECES = {
    1: ["언제: 봉쇄는 밤 9시에 시작됐어. 이상한 신호가 울리던 바로 그 시간이야.",
        "어디서: 신호는 중앙 통제실 바로 아래, 지하 2층에서 올라왔어.",
        "누가: 지하 1층을 봉쇄하라는 명령을 내린 건… 나, 코디 자신이었어."],
    2: ["누가: 에이전트들은 신호를 따라 지하 2층 문 앞까지 갔다가 돌아왔어.",
        "어디서: 지하 2층 문 앞에는 아주 작은 발자국이 잔뜩 찍혀 있었어.",
        "언제: 에이전트가 돌아온 바로 그 순간, 나는 모든 문을 잠갔어."],
    3: ["누가: 신호를 보낸 건 사람이 아니야. 지하 2층에 있는 '무언가'야.",
        "언제: 신호는 '맞으면 열고, 틀리면 닫아'라는 규칙을 밤새 되풀이했어.",
        "어디서: 진짜 봉인은 통제실 바닥 아래에 숨겨져 있어."],
    4: ["어디서: 통제실로 가는 다리를 끊은 것도 나야. 아무도 아래로 내려가지 못하게.",
        "누가: 신호의 마지막 문장은 '코디, 우리를 지켜 줘.'였어.",
        "언제: 네 날개가 모두 열리면 가운데 유리 엘리베이터가 움직일 거야."],
}
SEAL_LINES = [
    "다리가 이어졌어! 반복 봉인이 풀렸어. 다리를 건너 다음 방으로!",
    "에이전트가 미로를 지나 봉인 구역에 닿았어. 에이전트 봉인이 풀렸어.",
    "봉인 후보 여섯 개가 모두 드러났어. 좌표 봉인이 풀렸어.",
    "진짜 봉인만 골라냈어! 마지막 조건 봉인이 풀렸어.",
]
FINALE = ("기억이 모두 돌아왔어. 나는 너희를 가두려던 게 아니야. 지하 2층에서 올라오는 신호로부터 너희를 지키려고 "
          "문을 잠갔던 거야. 이제 너희는 네 가지 코딩을 모두 할 줄 아는 진짜 연구원이야. 지하 1층 탈출 성공! "
          "…그런데, 저 아래에서 또 신호가 들려.")

# 교차 단서 (버전 A). 좌표 ← 반복 ← 조건 ← 에이전트 ← 좌표 순으로 한 바퀴.
CROSS = {
    2: "2-3 진짜 열쇠 구멍 가는 길: 앞으로 4, 왼쪽 회전, 앞으로 3, 오른쪽 회전, 앞으로 2, 아래에 놓기.",  # 좌표 날개 1-3에서 보임
    3: "3-3 진짜 봉인 표시는 청금석 블록이야.",  # 에이전트 날개 2-3에서 보임
    4: "4-3 탑은 판자 3층, 그 위에 레드스톤 블록 1층. 모두 4층이야.",  # 조건 날개 3-3에서 보임
    1: "1-3 숨은 열쇠 칸은 (~-2, ~-1, ~-3)이야.",  # 반복 날개 4-3에서 보임
}
GIVES = {1: 2, 2: 3, 3: 4, 4: 1}  # 날개 t의 방 3에서 보이는 단서가 어느 날개 것인지
# 통제실 단서 (버전 A): 각 날개 방 3을 열면 모두에게 알려 준다.
CONTROL_CLUE = {
    4: "통제실 다리: 판자, 판자, 발광석 순서를 4번 반복해. 모두 12칸이야.",
    2: "통제실 미로 길: 앞으로 3, 오른쪽 회전, 앞으로 3, 왼쪽 회전, 앞으로 4, 왼쪽 회전, 앞으로 2, 아래에 놓기.",
    1: "통제실 봉인 후보 좌표 6개 (가로, 세로): (-2, -3), (1, -3), (3, -1), (-3, 1), (0, 2), (2, 3).",
    3: "통제실의 진짜 봉인 아래(~0, ~-2, ~0)에는 에메랄드 블록이 있어. 다이아몬드는 가짜야!",
}
CONTROL_ORDER = [4, 2, 1, 3]  # 릴레이 순서: 반복 → 에이전트 → 좌표 → 조건


def go(track, db, da=0, dy=0):
    dx, dz = vec(track, db, da)
    return rel(dx, dy, dz)


def tp(track, db, da=0):
    dx, dz = vec(track, db, da)
    return ("p_tp", dx, 0, dz)


def clue_note(t):
    """방 3 미션 끝에 붙는 '다른 날개에 보내는 단서'."""
    to = GIVES[t]
    return f" §d[{TRACKS[to]['name']}에 보내는 단서]§r {CROSS[to]} 이 단서를 {TRACKS[to]['name']} 친구에게 꼭 전해 줘!"


def where_clue(t, what="단서는"):
    """방 3에서 내 단서가 어느 날개에 있는지."""
    src = [k for k, v in GIVES.items() if v == t][0]
    return f"{what} {TRACKS[src]['name']} 방 3({src}-3)에 있어. {TRACKS[src]['name']} 친구에게 물어봐!"


# ---------------------------------------------------------------- 좌표 날개 (북쪽, 앞 = -z, 오른쪽 = +x)

def wing1():
    T = 1
    step = go(T, 2, 1)
    return [
        (grid_room, dict(rid="1-1", track=T, title="좌표 복습", stars=2, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(-2, -1, 1, "hole"), (3, -1, -2, "hole"), (1, 2, 2, "float")],
                         mission="훈련소 실력을 보여 줘! 금 발판이 (0, 0). 바닥 열쇠 구멍 두 개 (-2, 1), (3, -2)와 "
                                 "공중에 빛나는 블록 바로 위 칸까지, 열쇠 자리 세 곳에 모두 블록을 놓아.",
                         answer="블록 놓기 (~-2, ~-1, ~1), (~3, ~-1, ~-2), (~1, ~2, ~2)")),
        (tp_room, dict(rid="1-2", track=T, title="좌표 + 반복", stars=3, pad=(2, -3), length=13,
                       cells=[(4 + 2 * i, -2 + i, {}, "redstone_block") for i in range(5)],
                       solution=[("repeat", 5, [tp(T, 2, 1), ("p_place", 0, -1, 0, "redstone_block")])],
                       mission=f"어두운 타일 5칸이 대각선으로 놓여 있어. 금 발판에서 {step}씩 순간이동하며 "
                               f"발밑 타일 (~0, ~-1, ~0)을 레드스톤 블록으로 바꿔. 같은 일을 5번, 반복 블록을 써!",
                       answer=f"반복 5번 {{ 플레이어 순간이동 {step}, 블록 놓기 레드스톤 (~0, ~-1, ~0) }}")),
        (grid_room, dict(rid="1-3", track=T, title="교차 단서: 숨은 열쇠", stars=3, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(-2, -1, -3, "hidden")], decoys=[(2, 3), (-3, 2), (3, -1)],
                         mission="이 격자 어딘가에 숨은 열쇠 칸이 있어. 그 칸의 바닥(높이 ~-1)에 레드스톤 블록을 놓으면 "
                                 "문이 열려. 틀린 칸에 놓으면 처음부터! " + where_clue(1) + clue_note(1),
                         answer="블록 놓기 레드스톤 블록 (~-2, ~-1, ~-3)")),
    ]


# ---------------------------------------------------------------- 에이전트 날개 (동쪽, 앞 = +x, 오른쪽 = +z)

def wing2():
    T = 2
    return [
        (agent_room, dict(rid="2-1", track=T, title="에이전트 복습", stars=2, pad=(2, 3),
                          gen=[("fwd", 3), ("left",), ("fwd", 3), ("right",), ("fwd", 2), ("right",), ("fwd", 2),
                               ("left",), ("fwd", 2), ("place_down", "redstone_block")],
                          mission=START_AGENT + "초록 길이 네 번 꺾여. 길 끝 열쇠 구멍에 블록을 놓아. "
                                                "꺾이는 곳마다 왼쪽인지 오른쪽인지 에이전트 눈으로 봐!",
                          answer="앞으로 3, 왼쪽, 앞으로 3, 오른쪽, 앞으로 2, 오른쪽, 앞으로 2, 왼쪽, 앞으로 2, 아래에 놓기")),
        (agent_room, dict(rid="2-2", track=T, title="에이전트 + 조건", stars=3, pad=(2, -4),
                          gen=[("fwd", 5), ("right",), ("fwd", 3), ("right",), ("fwd", 2), ("place_down", "redstone_block")],
                          alt=[[("follow", 12), ("place_down", "redstone_block")]],
                          mission=START_AGENT + "에이전트가 스스로 길을 찾게 해: '반복 12번 { 만약 앞에 블록이 감지되면 "
                                                "오른쪽 회전, 아니면 앞으로 1 }' 다음에 아래에 놓기. 숫자만 세어서 풀어도 돼!",
                          answer="반복 12번 { 만약 앞 감지 → 오른쪽 회전, 아니면 → 앞으로 1 } → 아래에 놓기")),
        (agent_room, dict(rid="2-3", track=T, title="교차 단서: 진짜 열쇠 구멍", stars=3, pad=(2, 2), kind="holes",
                          gen=[("fwd", 4), ("left",), ("fwd", 3), ("right",), ("fwd", 2), ("place_down", "redstone_block")],
                          decoys=[(8, 2), (6, -3), (9, 1), (4, -2)],
                          mission=START_AGENT + "열쇠 구멍이 다섯 개인데 진짜는 하나야. 가짜에 놓으면 처음부터! "
                                                + where_clue(2, "에이전트가 갈 길은") + clue_note(2),
                          answer="앞으로 4, 왼쪽, 앞으로 3, 오른쪽, 앞으로 2, 아래에 놓기")),
    ]


# ---------------------------------------------------------------- 조건 날개 (남쪽, 앞 = +z, 오른쪽 = -x)

def wing3():
    T = 3
    f2 = go(T, 2)
    offs = [(2, -2), (3, 2), (5, 0), (6, -3), (7, 3)]  # 금 발판 (2, 0)에서 앞·오른쪽 칸 수
    real = (0, 2, 4)
    world_offs = [vec(T, db, da) for (db, da) in offs]
    cand = ", ".join(f"({dx}, {dz})" for (dx, dz) in world_offs)
    sol32 = [("p_if", [(dx, -2, dz, "gold_block")], [("p_place", dx, -1, dz, "redstone_block")]) for (dx, dz) in world_offs]
    marks33 = ["diamond_block", "lapis_block", "gold_block", "lapis_block", "iron_block", "lapis_block"]
    return [
        (tp_room, dict(rid="3-1", track=T, title="조건 복습", stars=2, pad=(2, 0), length=13,
                       cells=[(4 + 2 * i, 0, {-1: "diamond_block" if i in (0, 3) else "cobblestone"},
                               "redstone_block" if i in (0, 3) else None) for i in range(5)],
                       solution=[("repeat", 5, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                           [("p_place", 0, -1, 0, "redstone_block")])])],
                       wrong_solutions=[[("repeat", 5, [tp(T, 2), ("p_place", 0, -1, 0, "redstone_block")])]],
                       mission=f"검은 타일 5칸. 아래 (~0, ~-2, ~0)에 다이아몬드 블록이 숨은 타일만 진짜 봉인이야. "
                               f"'반복 5번 {{ 순간이동 {f2}, 만약 다이아몬드면 (~0, ~-1, ~0)에 레드스톤 블록 놓기 }}'",
                       answer=f"반복 5번 {{ 순간이동 {f2}, 만약 블록 테스트 다이아몬드 (~0, ~-2, ~0) → 블록 놓기 레드스톤 (~0, ~-1, ~0) }}")),
        (tp_room, dict(rid="3-2", track=T, title="조건 + 좌표", stars=3, pad=(2, 0),
                       cells=[(2 + db, da, {-1: "gold_block" if i in real else "iron_block"},
                               "redstone_block" if i in real else None) for i, (db, da) in enumerate(offs)],
                       solution=sol32,
                       wrong_solutions=[[("p_place", dx, -1, dz, "redstone_block") for (dx, dz) in world_offs]],
                       mission=f"이번엔 순간이동 없이 금 발판에 선 채로 풀어. 후보 타일 5개의 (가로, 세로): {cand}. "
                               f"후보마다 '만약 (~가로, ~-2, ~세로)가 금 블록이면 (~가로, ~-1, ~세로)에 레드스톤 블록 놓기'. "
                               f"가짜에 놓으면 처음부터!",
                       answer="후보 5개마다 { 만약 블록 테스트 금 (~가로, ~-2, ~세로) → 블록 놓기 레드스톤 (~가로, ~-1, ~세로) }: "
                              + ", ".join(f"({dx}, {dz})" for (dx, dz) in world_offs) + " 중 진짜는 "
                              + ", ".join(f"({world_offs[i][0]}, {world_offs[i][1]})" for i in real))),
        (tp_room, dict(rid="3-3", track=T, title="교차 단서: 진짜 봉인 표시", stars=3, pad=(2, 0), length=15,
                       cells=[(4 + 2 * i, 0, {-1: m}, "redstone_block" if m == "lapis_block" else None)
                              for i, m in enumerate(marks33)],
                       solution=[("repeat", 6, [tp(T, 2), ("p_if", [(0, -2, 0, "lapis_block")],
                                                           [("p_place", 0, -1, 0, "redstone_block")])])],
                       wrong_solutions=[[("repeat", 6, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                                   [("p_place", 0, -1, 0, "redstone_block")])])]],
                       mission=f"봉인 후보 6칸. 이번 진짜 봉인 표시는 다이아몬드가 아니야! 진짜 표시 블록이 무엇인지는 "
                               + where_clue(3, "")[1:] + f" 알아내면 {f2}씩 순간이동하며 진짜에만 레드스톤 블록을 놓아."
                               + clue_note(3),
                       answer=f"반복 6번 {{ 순간이동 {f2}, 만약 블록 테스트 청금석 블록 (~0, ~-2, ~0) → 블록 놓기 레드스톤 (~0, ~-1, ~0) }}")),
    ]


# ---------------------------------------------------------------- 반복 날개 (서쪽, 앞 = -x, 오른쪽 = -z)

def wing4():
    T = 4
    return [
        (agent_room, dict(rid="4-1", track=T, title="반복 복습: 무늬 다리", stars=2, kind="pit", pit=(3, 12), length=14,
                          palette=("oak_planks", "glowstone"),
                          gen=[("repeat", 5, [("fwd", 1), ("place_down", "oak_planks"), ("fwd", 1), ("place_down", "glowstone")])],
                          mission=START_AGENT + "구덩이 위에 10칸 다리를 놓아. 무늬는 판자, 발광석, 판자, 발광석… "
                                                "에이전트 1번 칸에 판자, 2번 칸에 발광석을 넣고 반복 블록 안에서 칸을 바꿔 가며 놓아. "
                                                "무늬가 틀리면 처음부터!",
                          answer="반복 5번 { 앞으로 1, 1번 칸 선택, 아래에 놓기, 앞으로 1, 2번 칸 선택, 아래에 놓기 }")),
        (agent_room, dict(rid="4-2", track=T, title="반복 + 에이전트: 계단", stars=3, kind="build", length=12,
                          gen=[("repeat", 4, [("up", 1), ("repeat", 2, [("fwd", 1), ("place_down", "oak_planks")])])],
                          extra=[(b, 0, 0, "lime_wool") for b in range(3, 11)],
                          mission=START_AGENT + "초록 줄 위에 4층 계단을 지어. 한 층은 2칸 길이야. "
                                                "'반복 4번 { 위로 1, 반복 2번 { 앞으로 1, 아래에 놓기 } }' "
                                                "반복 안에 반복을 넣는 게 핵심!",
                          answer="반복 4번 { 위로 1, 반복 2번 { 앞으로 1, 아래에 놓기 } }")),
        (agent_room, dict(rid="4-3", track=T, title="교차 단서: 신호 탑", stars=3, kind="build",
                          palette=("oak_planks", "redstone_block"),
                          gen=[("fwd", 3), ("repeat", 3, [("up", 1), ("place_down", "oak_planks")]),
                               ("up", 1), ("place_down", "redstone_block")],
                          extra=[(5, 0, 0, "lime_wool")],
                          mission=START_AGENT + "초록 칸(앞으로 3칸) 위에 신호 탑을 쌓아. 탑을 몇 층으로, 무슨 블록으로 "
                                                + where_clue(4, "쌓는지는") + " 탑이 틀리면 처음부터!" + clue_note(4),
                          answer="앞으로 3, 반복 3번 { 위로 1, 아래에 놓기(판자) }, 위로 1, 아래에 놓기(레드스톤 블록)")),
    ]


# ---------------------------------------------------------------- 중앙 통제실 4중 봉인 (트랙 5, 앞 = +x, 오른쪽 = +z)

def control():
    T = CONTROL
    seal_targets = [(-2, -3), (1, -3), (3, -1), (-3, 1), (0, 2), (2, 3)]
    marks = ["emerald_block", "diamond_block", "emerald_block", "emerald_block", "diamond_block", "emerald_block"]
    f2 = go(T, 2)
    return [
        (agent_room, dict(rid="C-1", track=T, title="반복 봉인: 끊어진 다리", stars=3, kind="pit", pit=(3, 14), length=17,
                          palette=("oak_planks", "glowstone"),
                          gen=[("repeat", 4, [("fwd", 1), ("place_down", "oak_planks"), ("fwd", 1), ("place_down", "oak_planks"),
                                              ("fwd", 1), ("place_down", "glowstone")])],
                          mission="릴레이 1번 주자: 반복 날개 연구원. 낭떠러지에 다리를 놓아. 다리 무늬는 반복 날개 방 3을 "
                                  "열 때 받은 '통제실 단서'에 있어. 다리가 놓이면 모두 건너가!",
                          answer="반복 4번 { 앞으로 1, 판자 놓기, 앞으로 1, 판자 놓기, 앞으로 1, 발광석 놓기 }")),
        (agent_room, dict(rid="C-2", track=T, title="에이전트 봉인: 통제실 미로", stars=3, length=13,
                          gen=[("fwd", 3), ("right",), ("fwd", 3), ("left",), ("fwd", 4), ("left",), ("fwd", 2),
                               ("place_down", "redstone_block")],
                          branches=[[("fwd", 3), ("left",), ("fwd", 3), ("right",), ("fwd", 4), ("place_down", "redstone_block")],
                                    [("fwd", 3), ("right",), ("fwd", 3), ("left",), ("fwd", 4), ("right",), ("fwd", 1),
                                     ("place_down", "redstone_block")]],
                          mission="릴레이 2번 주자: 에이전트 날개 연구원. " + START_AGENT + "미로 끝 열쇠 구멍이 세 개야. "
                                  "진짜로 가는 길은 에이전트 날개 방 3을 열 때 받은 '통제실 단서'에 있어. 가짜에 놓으면 처음부터!",
                          answer="앞으로 3, 오른쪽, 앞으로 3, 왼쪽, 앞으로 4, 왼쪽, 앞으로 2, 아래에 놓기")),
        (grid_room, dict(rid="C-3", track=T, title="좌표 봉인: 봉인 후보 찾기", stars=3, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(dx, -1, dz, "hidden") for (dx, dz) in seal_targets],
                         decoys=[(-1, -1), (2, 1), (-2, 2)],
                         mission="릴레이 3번 주자: 좌표 날개 연구원. 봉인 후보 6곳의 바닥(높이 ~-1)에 레드스톤 블록을 놓아 "
                                 "후보를 드러내. 좌표는 좌표 날개 방 3을 열 때 받은 '통제실 단서'에 있어. 틀린 칸이면 처음부터!",
                         answer="블록 놓기 6개: " + ", ".join(f"(~{dx}, ~-1, ~{dz})" for (dx, dz) in seal_targets))),
        (tp_room, dict(rid="C-4", track=T, title="조건 봉인: 진짜 봉인 4개", stars=3, pad=(2, 0), length=15,
                       cells=[(4 + 2 * i, 0, {-1: m}, "redstone_block" if m == "emerald_block" else None)
                              for i, m in enumerate(marks)],
                       solution=[("repeat", 6, [tp(T, 2), ("p_if", [(0, -2, 0, "emerald_block")],
                                                           [("p_place", 0, -1, 0, "redstone_block")])])],
                       wrong_solutions=[[("repeat", 6, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                                   [("p_place", 0, -1, 0, "redstone_block")])])]],
                       mission=f"릴레이 마지막 주자: 조건 날개 연구원. 봉인 6칸 중 진짜 4칸만 레드스톤 블록으로 열어. "
                               f"{f2}씩 순간이동하며 아래 (~0, ~-2, ~0)를 검사해. 무엇이 진짜 표시인지는 조건 날개 방 3을 열 때 "
                               f"받은 '통제실 단서'에 있어. 가짜를 열면 봉인이 모두 다시 닫혀!",
                       answer=f"반복 6번 {{ 순간이동 {f2}, 만약 블록 테스트 에메랄드 블록 (~0, ~-2, ~0) → 블록 놓기 레드스톤 (~0, ~-1, ~0) }}")),
    ]


def tower_guard(r):
    """4-3 탑이 5층 이상이면 틀림. 다시 하기 때 5층 칸도 비운다."""
    (x, _, z, _) = r.placed[-1]
    r.wrong_parts.append(f"unless block {x} 5 {z} air")
    r.state.setblock(x, 5, z, "air")


# ---------------------------------------------------------------- 로비, 날개 끝, 엘리베이터, 출구

def build_lobby(f):
    s = STYLE
    f.comment("어두운 지하 1층 로비와 유리 엘리베이터")
    f.fill(-8, 0, -8, 8, 0, 8, s.base)
    f.fill(-7, 0, -7, 7, 0, 7, s.floor)
    for (x1, z1, x2, z2) in ((-8, -8, 8, -8), (-8, 8, 8, 8), (-8, -8, -8, 8), (8, -8, 8, 8)):
        f.fill(x1, 1, z1, x2, E.TOP, z2, s.wall)
    E.ceiling(f, -8, -8, 8, 8)
    E.guard(f, -8, -8, 8, 8)
    for corner in ((-7, -7), (-7, 7), (7, -7), (7, 7)):
        f.setblock(corner[0], 0, corner[1], s.key_glow)
    f.fill(-2, 0, -2, 2, 0, 2, s.base)
    f.fill(-2, 1, -2, 2, 4, 2, "glass")
    f.fill(-1, 1, -1, 1, 3, 1, "air")
    f.setblock(0, 0, 0, s.key_glow)
    for t, info in TRACKS.items():
        if t == CONTROL:
            continue
        x1, z1 = world_xz(t, 8, -1)
        x2, z2 = world_xz(t, 8, 1)
        f.fill(x1, 1, z1, x2, 3, z2, "air")
        f.fill(x1, 4, z1, x2, 4, z2, info["color"])
        k1, k2 = world_xz(t, 9, -2), world_xz(t, 11, 2)
        f.fill(k1[0], 0, k1[1], k2[0], 0, k2[1], s.base)
        for side in (-2, 2):
            s1, s2 = world_xz(t, 9, side), world_xz(t, 11, side)
            f.fill(s1[0], 1, s1[1], s2[0], E.TOP, s2[1], s.wall)
        E.ceiling(f, k1[0], k1[1], k2[0], k2[1])
        E.guard(f, k1[0], k1[1], k2[0], k2[1])
        c1, c2 = world_xz(t, 9, -1), world_xz(t, 11, 1)
        f.fill(c1[0], 0, c1[1], c2[0], 0, c2[1], s.floor)
        a1, a2 = world_xz(t, 3, 0), world_xz(t, 11, 0)
        f.fill(a1[0], 0, a1[1], a2[0], 0, a2[1], info["color"])


def lobby_state(f):
    """엘리베이터 잠금과 봉인 등을 처음 상태로."""
    for t, (x, y, z) in LAMP.items():
        f.setblock(x, y, z, "black_concrete")
    for (x1, z1, x2, z2) in ((-1, -2, 1, -2), (2, -1, 2, 1), (-1, 2, 1, 2), (-2, -1, -2, 1)):
        f.fill(x1, 1, z1, x2, 3, z2, "glass")


def build_wing_end(f, track, along):
    """날개 끝 벽. 앞 칸(복도 끝)에 서면 로비로 돌아간다."""
    s = STYLE
    x1, z1 = world_xz(track, along, -2)
    x2, z2 = world_xz(track, along, 2)
    f.fill(x1, 0, z1, x2, E.TOP, z2, s.wall)
    f.fill(x1, E.CEIL, z1, x2, E.CEIL, z2, s.ceil)
    E.guard(f, x1, z1, x2, z2)
    for a in (-1, 0, 1):
        x, z = world_xz(track, along, a)
        f.setblock(x, 2, z, "gold_block" if a == 0 else TRACKS[track]["color"])
        x, z = world_xz(track, along - 1, a)
        f.setblock(x, 0, z, TRACKS[track]["color"])


def build_control_hall(f):
    """엘리베이터가 내려 주는 통제실 입구 홀 (트랙 5 along 6~11)."""
    s, T = STYLE, CONTROL
    a1, a2 = world_xz(T, 6, -4), world_xz(T, 11, 4)
    f.fill(a1[0], 0, a1[1], a2[0], 0, a2[1], s.base)
    b1, b2 = world_xz(T, 7, -3), world_xz(T, 11, 3)
    f.fill(b1[0], 0, b1[1], b2[0], 0, b2[1], s.floor)
    for side in (-4, 4):
        w1, w2 = world_xz(T, 6, side), world_xz(T, 11, side)
        f.fill(w1[0], 1, w1[1], w2[0], E.TOP, w2[1], s.wall)
    w1, w2 = world_xz(T, 6, -4), world_xz(T, 6, 4)
    f.fill(w1[0], 1, w1[1], w2[0], E.TOP, w2[1], s.wall)
    # 홀(폭 9)에서 첫 방 입구(폭 3)로: 첫 방 b=0 벽이 막고 가운데만 열린다. 홀 끝 along 11과 방 사이 빈틈을 벽으로.
    for a in (-4, -3, -2, 2, 3, 4):
        x, z = world_xz(T, 11, a)
        f.fill(x, 1, z, x, E.TOP, z, s.wall)
    E.ceiling(f, a1[0], a1[1], a2[0], a2[1])
    E.guard(f, a1[0], a1[1], a2[0], a2[1])
    x, z = world_xz(T, 8, 3)
    f.setblock(x, 0, z, "emerald_block")  # 단서 기록판
    x, z = world_xz(T, 7, 0)
    f.setblock(x, 0, z, s.key_glow)


def build_exit(f, along):
    """통제실 뒤 출구 홀과 잠긴 지하 2층 입구."""
    s, T = STYLE, CONTROL
    a1, a2 = world_xz(T, along, -5), world_xz(T, along + 8, 5)
    f.fill(a1[0], 0, a1[1], a2[0], 0, a2[1], s.base)
    b1, b2 = world_xz(T, along + 1, -4), world_xz(T, along + 7, 4)
    f.fill(b1[0], 0, b1[1], b2[0], 0, b2[1], s.floor)
    for side in (-5, 5):
        w1, w2 = world_xz(T, along, side), world_xz(T, along + 8, side)
        f.fill(w1[0], 1, w1[1], w2[0], E.TOP, w2[1], s.wall)
    for b in (along, along + 8):
        w1, w2 = world_xz(T, b, -5), world_xz(T, b, 5)
        f.fill(w1[0], 1, w1[1], w2[0], E.TOP, w2[1], s.wall)
    e1, e2 = world_xz(T, along, -1), world_xz(T, along, 1)
    f.fill(e1[0], 1, e1[1], e2[0], 3, e2[1], "air")
    E.ceiling(f, a1[0], a1[1], a2[0], a2[1])
    E.guard(f, a1[0], a1[1], a2[0], a2[1])
    # 지하 2층 입구: 바닥을 감싸 판 뒤 철창으로 덮는다
    p1, p2 = world_xz(T, along + 4, -2), world_xz(T, along + 7, 2)
    f.fill(p1[0], -4, p1[1], p2[0], -1, p2[1], s.base)
    q1, q2 = world_xz(T, along + 5, -1), world_xz(T, along + 6, 1)
    f.fill(q1[0], -3, q1[1], q2[0], 0, q2[1], "air")
    f.fill(q1[0], -4, q1[1], q2[0], -4, q2[1], "crying_obsidian")
    f.fill(q1[0], 0, q1[1], q2[0], 0, q2[1], "iron_bars")
    for a in (-1, 0, 1):
        x, z = world_xz(T, along + 8, a)
        f.setblock(x, 2, z, "red_wool" if a else "gold_block")


# ---------------------------------------------------------------- NPC, 진행

NPC_TEXT = {
    "codi": "삐빅… 경고. 폭스 연구소 지하 1층 봉쇄. 나는 연구소 AI 코디야. 내가 왜 문을 잠갔는지 기억이 안 나. "
            "내 기억은 네 날개의 방 안에 조각조각 잠겨 있어. 한 사람이 한 날개씩 맡아 방 3개를 열어 줘. "
            "방 3은 다른 날개 친구의 단서가 있어야 열려. 네 날개가 모두 열리면 가운데 유리 엘리베이터가 움직여!",
}


def npcs():
    return [("코디", 3, 5, "codi")]


def prog(name):
    return f"\"{name}\""


def add_progress(wings, seals):
    """기억 조각(처음 열 때만), 날개 완료 등, 통제실 단서, 엘리베이터, 봉인 진행, 마지막 장면."""
    for t, rooms in wings.items():
        for i, r in enumerate(rooms, start=1):
            r.stage = i
            r.open_subtitle = f"{TRACKS[t]['name']} 방 {i} 열림!"
            r.open_extra.append(f"execute unless score m_{r.key} fx matches 1 run function r/{r.key}/piece")
            p = E.fn(f"r/{r.key}/piece")
            p.add(f"scoreboard players set m_{r.key} fx 1")
            p.add(f"scoreboard players add {prog(TRACKS[t]['name'])} prog 1")
            p.add(f"scoreboard players add {prog('기억 조각')} prog 1")
            p.tellraw("@a", f"§b[코디의 기억 조각 · {TRACKS[t]['short']} {i}]§r {PIECES[t][i - 1]}")
            if i == 3:
                x, y, z = LAMP[t]
                p.add(f"scoreboard players set w{t} fx 1")
                p.add(f"setblock {x} {y} {z} {TRACKS[t]['color']}")
                p.add(f"title @a title §6{TRACKS[t]['name']} 완료!")
                p.tellraw("@a", f"§e[통제실 단서 · {TRACKS[t]['short']}]§r {CONTROL_CLUE[t]} §7(탐구 노트에 적어 둬!)")
                p.add("function sys/unlock_check")
    chk = E.fn("sys/unlock_check")
    chk.add("execute if score w1 fx matches 1 if score w2 fx matches 1 if score w3 fx matches 1 "
            "if score w4 fx matches 1 unless score unlocked fx matches 1 run function sys/unlock")
    un = E.fn("sys/unlock")
    un.add("scoreboard players set unlocked fx 1")
    for (x1, z1, x2, z2) in ((-1, -2, 1, -2), (2, -1, 2, 1), (-1, 2, 1, 2), (-2, -1, -2, 1)):
        un.add(f"fill {x1} 1 {z1} {x2} 3 {z2} air")
    un.add("title @a title §6엘리베이터 작동!")
    un.add("title @a subtitle 모두 로비 가운데 유리 엘리베이터로!")
    un.tellraw("@a", "§b[코디]§r 네 날개가 모두 열렸어! 로비 가운데 유리 엘리베이터에 타면 중앙 통제실로 내려가. "
                     "통제실의 4중 봉인은 릴레이야: 반복 → 에이전트 → 좌표 → 조건 순서로 한 명씩 코드를 실행해!")
    un.add("playsound random.totem @a")

    for i, r in enumerate(seals, start=1):
        r.stage = i
        r.open_subtitle = f"통제실 봉인 {i}/4 해제!"
        r.open_extra.append(f"execute unless score m_{r.key} fx matches 1 run function r/{r.key}/piece")
        p = E.fn(f"r/{r.key}/piece")
        p.add(f"scoreboard players set m_{r.key} fx 1")
        p.add(f"scoreboard players add {prog('통제실 봉인')} prog 1")
        p.tellraw("@a", f"§b[코디]§r {SEAL_LINES[i - 1]}")
        if i == 4:
            p.add("function sys/finale")
    fin = E.fn("sys/finale")
    fin.add("title @a title §6지하 1층 탈출 성공!")
    fin.add("title @a subtitle 출구 홀로 나가 봐")
    fin.tellraw("@a", "§b[코디의 마지막 기억]§r " + FINALE)
    fin.add("playsound ui.toast.challenge_complete @a")


def clue_pad_fn():
    """통제실 입구 홀의 단서 기록판: 지금까지 받은 통제실 단서를 다시 보여 준다."""
    f = E.fn("sys/clues")
    f.add("tag @s add fx_cl")
    f.tellraw("@s", "§e[단서 기록판]§r 지금까지 받은 통제실 단서야. 릴레이 순서: 반복 → 에이전트 → 좌표 → 조건")
    for t in CONTROL_ORDER:
        f.add(f"execute if score w{t} fx matches 1 run tellraw @s " + json.dumps(
            {"rawtext": [{"text": f"§e· {TRACKS[t]['short']}§r {CONTROL_CLUE[t]}"}]}, ensure_ascii=False))


def main():
    E.begin("최종 탈출", TRACKS, STYLE)
    wings, ends = {}, {}
    for t, specs in ((1, wing1()), (2, wing2()), (3, wing3()), (4, wing4())):
        rooms, end = E.chain_rooms(t, 12, specs)
        wings[t], ends[t] = rooms, end
    seals, exit_along = E.chain_rooms(CONTROL, 12, control())
    tower_guard(wings[4][2])
    add_progress(wings, seals)
    for r in [r for t in wings for r in wings[t]] + seals:
        r.finish()

    build_lobby(E.fn("build/lobby"))
    lobby_state(E.fn("build/lobby_state"))
    walls = E.fn("build/walls")
    for t, along in ends.items():
        build_wing_end(walls, t, along)
    build_control_hall(E.fn("build/control_hall"))
    build_exit(E.fn("build/exit"), exit_along)
    clue_pad_fn()

    short = E.fn("short")
    short.comment("인원이 적거나 시간이 모자란 날: 날개마다 방 1(복습)을 열어 준다")
    for t in wings:
        r = wings[t][0]
        short.add(f"execute if score {r.key} fx matches 0 run function r/{r.key}/open")
    short.tellraw("@a", "§7[선생님] 날개마다 방 1을 열었어. 방 2부터 도전해!")

    areas = [("fx_lobby", -12, -12, 12, 12)]
    for t, along in ends.items():
        x1, z1 = world_xz(t, 9, -8)
        x2, z2 = world_xz(t, along + 2, 8)
        areas.append((f"fx_wing{t}", x1, z1, x2, z2))
    x1, z1 = world_xz(CONTROL, 5, -8)
    x2, z2 = world_xz(CONTROL, exit_along + 10, 8)
    areas.append(("fx_control", x1, z1, x2, z2))

    hall = world_xz(CONTROL, 9, 0)
    yaw = E.YAW[TRACKS[CONTROL]["d"]]
    elev = E.fn("sys/elevator")
    elev.add(f"tp @s {E.tp_xyz(*hall)} {yaw} 0")
    elev.add("title @s title §c중앙 통제실")
    elev.add("title @s subtitle 4중 봉인을 풀어라")
    elev.tellraw("@s", "§b[코디]§r 여기가 중앙 통제실이야. 초록 단서 기록판(에메랄드 블록)을 밟으면 통제실 단서를 다시 볼 수 있어. "
                       "모두 모이면 반복 날개 연구원부터 시작해!")
    play = [
        "execute if score unlocked fx matches 1 as @a[x=-1,y=1,z=-1,dx=2,dy=2,dz=2] run function sys/elevator",
        "execute as @a[tag=fx_cl] at @s unless block ~ ~-1 ~ emerald_block run tag @s remove fx_cl",
    ]
    c1, c2 = world_xz(CONTROL, 6, -4), world_xz(CONTROL, 11, 4)
    play.append(f"execute as @a[{E.box_sel(c1[0], 0, c1[1], c2[0], 3, c2[1])},tag=!fx_cl] at @s "
                f"if block ~ ~-1 ~ emerald_block run function sys/clues")
    for t, along in ends.items():
        e1, e2 = world_xz(t, along - 1, -1), world_xz(t, along - 1, 1)
        play.append(f"execute as @a[{E.box_sel(e1[0], 1, e1[1], e2[0], 2, e2[1])}] run function sys/home{t}")
        h = E.fn(f"sys/home{t}")
        h.add(f"tp @s {E.tp_xyz(0, 4)} 180 0")
        h.tellraw("@s", f"§7{TRACKS[t]['name']} 끝까지 왔어. 로비로 돌아왔어. 다른 날개 친구를 도와줘!")
    for t in wings:
        x1, z1 = world_xz(t, 9, -1)
        x2, z2 = world_xz(t, 11, 1)
        play.append(f"tag @a[x=-7,y=-1,z=-7,dx=14,dy=6,dz=14] remove fx_w{t}")
        play.append(f"execute as @a[{E.box_sel(x1, 0, z1, x2, 4, z2)},tag=!fx_w{t}] run function sys/wing{t}")
        w = E.fn(f"sys/wing{t}")
        w.add(f"tag @s add fx_w{t}")
        w.add(f"title @s title §e날개 {t}")
        w.add(f"title @s subtitle {TRACKS[t]['name']}")
    x1, z1 = world_xz(CONTROL, exit_along + 1, -4)
    x2, z2 = world_xz(CONTROL, exit_along + 7, 4)
    play.append(f"execute as @a[{E.box_sel(x1, 0, z1, x2, 3, z2)},tag=!fx_end] run function sys/escaped")
    esc = E.fn("sys/escaped")
    esc.add("tag @s add fx_end")
    esc.add("title @s title §6탈출 성공!")
    esc.add("title @s subtitle 철창 아래 지하 2층은… 다음 시즌에!")
    esc.add("playsound random.levelup @s")

    setup_scores = ["scoreboard objectives add prog dummy \"탈출 진행\"",
                    "scoreboard objectives setdisplay sidebar prog",
                    "scoreboard players set unlocked fx 0", "tag @a remove fx_end", "tag @a remove fx_cl"]
    for t in wings:
        setup_scores += [f"scoreboard players set w{t} fx 0", f"scoreboard players set {prog(TRACKS[t]['name'])} prog 0"]
    for r in [r for t in wings for r in wings[t]] + seals:
        setup_scores.append(f"scoreboard players set m_{r.key} fx 0")
    setup_scores += [f"scoreboard players set {prog('통제실 봉인')} prog 0",
                     f"scoreboard players set {prog('기억 조각')} prog 0"]
    checks = [(0, 0, 0, STYLE.key_glow)]
    for t, along in ends.items():
        x, z = world_xz(t, along, 0)
        checks.append((x, 2, z, "gold_block"))
    x, z = world_xz(CONTROL, exit_along + 8, 0)
    checks.append((x, 2, z, "gold_block"))
    cfg = dict(
        areas=areas, play=play, spawn=SPAWN, spawn_yaw=SPAWN_YAW,
        builds=["build/lobby", "build/lobby_state", "build/walls", "build/control_hall", "build/exit"],
        setup_scores=setup_scores, npcs=npcs(), checks=checks, time="midnight",
        intro_title="§c지하 1층 봉쇄", intro_subtitle="코드로만 문이 열린다",
        intro_lines=["§b[코디]§r " + NPC_TEXT["codi"],
                     "§7노랑 = 좌표 날개(북), 연두 = 에이전트 날개(동), 보라 = 조건 날개(남), 주황 = 반복 날개(서). "
                     "방을 열 때마다 코디의 기억 조각이 하나씩 돌아와. 오른쪽 점수판을 봐!"],
        intro_sound="ambient.weather.thunder",
    )
    E.build_system(cfg)
    out = E.write_world(dict(
        slug="final", bp_name="coding_escape_final", pack_title="코딩 탈출 작전 · 최종 탈출 v" + VERSION,
        bp_uuid="9d4a6e2b-1f7c-4b35-8e90-5c2d7a1b3f68", module_uuid="e51b8c3d-7a24-4f69-b0d2-6c9e1f4a8b27",
        version=VERSION, world_name=WORLD_NAME, spawn=SPAWN, seed=20261219, npcs=npcs(), npc_text=NPC_TEXT,
        file_base=f"코딩탈출작전_최종탈출_v{VERSION}"))
    out.update(wings=wings, seals=seals, ends=ends, exit_along=exit_along)
    return out


if __name__ == "__main__":
    o = main()
    n = sum(len(f.lines) for f in o["funcs"].values())
    print(f"방 {len(o['rooms'])}개, 함수 {len(o['funcs'])}개, 명령 {n}줄")
    for t, along in o["ends"].items():
        print(f"날개 {t} 끝 {along}")
    print("통제실 출구", o["exit_along"])
    print(o["mcworld"])
