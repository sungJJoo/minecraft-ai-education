# 1단계 튜토리얼 '연구원 훈련소' 월드: 네 훈련장 × 10단계, 균형 규칙 문, 배지·자격증, 코디의 신호 기록
import json

import engine as E
from engine import agent_room, grid_room, rel, tp_room, vec, world_xz

VERSION = "0.5.1"
WORLD_NAME = "코딩 탈출 작전 - 연구원 훈련소 v" + VERSION
SPAWN = (0, 1, 5)
SPAWN_YAW = 180

TRACKS = {
    1: dict(d=(0, -1), color="yellow_wool", name="좌표 탐사대", short="좌표", npc="좌표 박사"),
    2: dict(d=(1, 0), color="lime_wool", name="에이전트 조종단", short="에이전트", npc="에이전트 정비사"),
    3: dict(d=(0, 1), color="purple_wool", name="조건 탐정단", short="조건", npc="탐정 부엉이"),
    4: dict(d=(-1, 0), color="orange_wool", name="반복 건축단", short="반복", npc="블록 건축가"),
}
STYLE = E.Style(floor="smooth_stone", base="light_gray_concrete", wall="white_concrete", ceil="glass",
                ceil_light=False, cover="deepslate_tiles")
BADGE_SPOT = {1: (0, -2), 2: (2, 0), 3: (0, 2), 4: (-2, 0)}
GATE_FROM = 4  # 4단계부터 균형 규칙 문이 있다
# 코드 빌더 가이드(MakeCode 튜토리얼). 저장소의 training/<이름>.md
# 주소 꼴은 공식 교육 월드(Causeway Digital Python Islands)와 같게: ipc=1&inGame=1 이 있어야 게임 안 코드 빌더와 이어진다
GUIDE_BASE = ("https://minecraft.makecode.com/?ipc=1&lockedEditor=1&inGame=1"
              "#tutorial:https://github.com/sungJJoo/minecraft-ai-education/")
GUIDE_START = "training/start"
GUIDES = {"1-1": "training/r11", "2-1": "training/r21", "4-1": "training/r41"}
AHEAD = 3  # 가장 느린 트랙보다 3단계까지 앞설 수 있다

SIGNALS = {
    1: ["삐빅… 방금 이상한 신호가 잡혔어. 아주 짧았는데, 어디서 온 걸까?",
        "신호를 다시 잡았어. 연구소 '아래쪽'에서 오는 것 같아.",
        "지도에 신호 위치를 찍어 봤어. 지하 1층 한가운데야.",
        "그런데 지하 1층 한가운데는… 중앙 통제실이잖아?",
        "통제실 좌표가 계속 깜빡여. 누군가 거기 있는 걸까?",
        "신호가 통제실보다 더 아래에서 울려. 지하 2층이 있었나?",
        "높이를 재 보니 신호는 땅속 깊은 곳에서 위로 올라오고 있어.",
        "신호가 순간이동하듯 이곳저곳으로 튀어. 이상하지?",
        "신호 위치를 이어 보니 별 모양이 됐어. 누가 일부러 그린 걸까?",
        "좌표 암호를 풀었어. '아래로 오지 마.' 그게 신호의 내용이었어."],
    2: ["에이전트들이 신호를 들은 뒤로 가끔 혼자 움직여.",
        "에이전트가 빨강, 노랑, 파랑 블록을 순서대로 놓았어. 아무도 시키지 않았는데!",
        "에이전트 기록을 보니 명령이 뒤죽박죽 섞여 있었어.",
        "에이전트가 자꾸 뒤를 돌아봐. 뒤에 누가 있는 것처럼.",
        "에이전트가 미로를 지나 통제실 쪽으로 가려고 했어.",
        "에이전트가 물건을 놓고 다시 돌아왔어. 무언가 배달하는 것 같아.",
        "배달한 블록 색을 모으니 또 빨강, 노랑, 파랑이야.",
        "에이전트가 위층과 아래층을 오가며 길을 찾고 있었어.",
        "에이전트는 가장 짧은 길을 알고 있었어. 누가 알려 준 걸까?",
        "에이전트에게 길을 알려 준 건… 바로 그 신호였어."],
    3: ["신호는 '맞으면 열고, 틀리면 닫아'라고 말하는 것 같았어.",
        "신호는 밤 9시에만 울려. 꼭 그 시간에만.",
        "벽을 만나면 돌아 나오는 소리… 누군가 길을 찾고 있어.",
        "빨간 신호면 왼쪽, 파란 신호면 오른쪽. 신호에도 규칙이 있어.",
        "진짜 신호와 가짜 신호가 섞여 있어. 가려내야 해.",
        "신호가 세 종류야. 경고, 부탁, 그리고… 도움 요청.",
        "신호가 올 때마다 연구소 온도가 30도를 넘었어.",
        "두 신호가 한꺼번에 오면, 문이 저절로 잠기려고 해.",
        "벽을 따라가던 신호가 마침내 끝에 닿았어. 그곳은 통제실이야.",
        "가짜 봉인이 잔뜩 생겼어. 진짜 봉인은 단 몇 개뿐이야."],
    4: ["끊어진 다리가 고쳐졌어. 그런데 누가 다리를 끊었을까?",
        "긴 다리 끝에서 같은 신호가 열두 번 반복됐어.",
        "복도 불을 켜자 바닥에 발자국이 보였어. 아주 작은 발자국.",
        "연구소 울타리는 무언가를 '지키려고' 만든 거래.",
        "빛의 탑 꼭대기에서 신호를 더 크게 들을 수 있었어.",
        "계단을 오르니 지하로 내려가는 문이 보였어. 잠겨 있었어.",
        "빛의 벽이 신호를 막아 줘. 그래서 연구소가 조용했던 거야.",
        "바닥 무늬가 신호와 똑같은 박자로 깜빡였어.",
        "큰 울타리 안에서는 신호가 들리지 않아. 안전한 곳이야.",
        "섬과 섬을 이으니 한 문장이 됐어. '코디, 우리를 지켜 줘.'"],
}


def go(track, db, da=0, dy=0):
    """앞 db칸, 오른쪽 da칸을 아이가 쓰는 상대 좌표 글로."""
    dx, dz = vec(track, db, da)
    return rel(dx, dy, dz)


def tp(track, db, da=0):
    dx, dz = vec(track, db, da)
    return ("p_tp", dx, 0, dz)


# ---------------------------------------------------------------- 트랙 1. 좌표 탐사대 (북쪽, 앞 = -z, 오른쪽 = +x)

def track1():
    T = 1
    specs = [
        (grid_room, dict(rid="1-1", track=T, title="격자 방", stars=1, targets=[(3, -1, 2, "hole")],
                         mission="금 블록이 (0, 0)이야. 노란 줄이 가로, 하늘색 줄이 세로. 열쇠 구멍은 (3, 2)! "
                                 "금 블록 위에 서서 '블록 놓기' 코드로 열쇠 구멍에 블록을 놓아 봐. 높이는 ~-1이야.",
                         answer="블록 놓기 레드스톤 블록 (~3, ~-1, ~2)")),
        (grid_room, dict(rid="1-2", track=T, title="두 개의 열쇠", stars=2, targets=[(2, -1, 4, "hole"), (4, -1, 1, "hole")],
                         mission="이번엔 열쇠 구멍이 두 개야. (2, 4)와 (4, 1)! 두 곳 모두 블록이 들어가야 문이 열려.",
                         answer="블록 놓기 (~2, ~-1, ~4), 블록 놓기 (~4, ~-1, ~1)")),
        (grid_room, dict(rid="1-3", track=T, title="지도 조각", stars=2, origin=(10, -5), targets=[(1, -1, 3, "hidden")],
                         decoys=[(3, 1), (4, 3)], minimap=(10, 1),
                         mission="이 방 격자에는 열쇠 구멍이 안 보여. 오른쪽 바닥의 지도를 봐. 빛나는 칸이 금 발판(0, 0), "
                                 "빨간 칸이 진짜 열쇠, 검은 칸은 가짜야. 진짜 열쇠 칸의 좌표를 읽어서 그 바닥 칸에 "
                                 "레드스톤 블록을 놓아. 가짜 칸에 놓으면 처음부터!",
                         answer="블록 놓기 레드스톤 블록 (~1, ~-1, ~3)")),
        (grid_room, dict(rid="1-4", track=T, title="벽 너머 방", stars=3, origin=(6, -3), grid=False,
                         targets=[(3, -1, -3, "hole")], chamber=True,
                         mission="열쇠 구멍이 유리방 안에 갇혀 있어. 열쇠 구멍은 금 발판에서 가로 +3, 세로 -3 칸이야. "
                                 "이번엔 ~를 쓰지 말고 진짜 월드 좌표로 놓아 봐. 금 발판에 서서 화면 위 '위치' 숫자를 읽고, "
                                 "거기에 더해서 열쇠 구멍의 월드 좌표를 계산해. 높이(y)는 0이야.",
                         answer="블록 놓기 레드스톤 블록 (월드 좌표 {key})")),
        (grid_room, dict(rid="1-5", track=T, title="보물 좌표 계산", stars=3, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(2, -1, 2, "hidden")], decoys=[(2, -3), (1, 1)],
                         mission="보물 메모 세 장이 있어. 메모 1: 가로 +2, 세로 -3. 메모 2: 가로 -1, 세로 +4. "
                                 "메모 3: 가로 +1, 세로 +1. 금 발판에서 세 메모를 차례로 따라간 자리가 보물 칸이야. "
                                 "그 바닥 칸에 레드스톤 블록을 놓아. 주황 줄은 가로 -, 분홍 줄은 세로 -야.",
                         answer="(2 - 1 + 1, -3 + 4 + 1) = (2, 2) → 블록 놓기 (~2, ~-1, ~2)")),
        (grid_room, dict(rid="1-6", track=T, title="음수 좌표", stars=2, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(-2, -1, 1, "hole"), (1, -1, -2, "hole")],
                         mission="이번엔 금 발판이 격자 한가운데야. 열쇠 구멍 두 개의 좌표를 읽어 봐. "
                                 "주황 줄 쪽이 가로 -, 분홍 줄 쪽이 세로 -야.",
                         answer="블록 놓기 (~-2, ~-1, ~1), 블록 놓기 (~1, ~-1, ~-2)")),
        (grid_room, dict(rid="1-7", track=T, title="높이 좌표", stars=2, origin=(8, 0), xr=(-2, 2), zr=(-2, 2),
                         targets=[(2, 2, -1, "float"), (-1, 3, 1, "float")],
                         mission="공중에 빛나는 블록 두 개가 떠 있어. 그 바로 위 칸이 열쇠 자리야. "
                                 "가로·세로는 격자로 읽고, 높이(y)는 내 발 높이에서 몇 칸 위인지 세어 봐.",
                         answer="블록 놓기 (~2, ~2, ~-1), 블록 놓기 (~-1, ~3, ~1)")),
        (islands_room, dict(rid="1-8", track=T)),
        (grid_room, dict(rid="1-9", track=T, title="좌표 별자리", stars=3, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(0, -1, -3, "hole"), (-2, -1, -1, "hole"), (2, -1, -1, "hole"),
                                  (-1, -1, 2, "hole"), (1, -1, 2, "hole")],
                         mission="별자리 점 다섯 개를 모두 채워야 해. 점 좌표: (0, -3), (-2, -1), (2, -1), (-1, 2), (1, 2). "
                                 "다 채우면 별 모양이 나타나!",
                         answer="블록 놓기 5개: (~0, ~-1, ~-3), (~-2, ~-1, ~-1), (~2, ~-1, ~-1), (~-1, ~-1, ~2), (~1, ~-1, ~2)")),
        (grid_room, dict(rid="1-10", track=T, title="좌표 암호표", stars=3, origin=(8, 0), xr=(-3, 3), zr=(-3, 3),
                         targets=[(-1, -1, -3, "hidden"), (-2, -1, 1, "hidden"), (3, -1, -1, "hidden")],
                         decoys=[(1, 2), (2, 3)],
                         mission="암호표: 가 = (1, 2), 나 = (-2, 1), 다 = (3, -1), 라 = (-1, -3), 마 = (2, 3). "
                                 "비밀 단어 '라나다'의 세 글자 좌표 바닥 칸에 레드스톤 블록을 놓아. "
                                 "단어에 없는 글자 칸에 놓으면 처음부터!",
                         answer="블록 놓기 (~-1, ~-1, ~-3), (~-2, ~-1, ~1), (~3, ~-1, ~-1)")),
    ]
    return specs


def islands_room(rid, track, start):
    """1-8 순간이동 릴레이: 구덩이 위 섬 세 개를 순간이동으로 차례로 밟는다."""
    T = track
    step = 6
    mission = (f"구덩이 위에 에메랄드 섬이 세 개 있어. 걸어서는 못 가. 금 발판에서 "
               f"'플레이어 순간이동 {go(T, step)}'를 쓰면 앞으로 {step}칸! 섬 세 개를 모두 밟으면 섬에 불이 켜지고 "
               f"문이 열려. 떨어지면 금 발판으로 돌아와.")
    r = E.Room(rid, T, start, 25, 3, "순간이동 릴레이", mission,
               f"반복 3번 {{ 플레이어 순간이동 {go(T, step)} }}", 3)
    r.shell()
    px, pz = r.set_pad(2, 0)
    r.pit(3, 22)
    r.islands = []
    for k in (1, 2, 3):
        x, z = r.w(2 + step * k, 0)
        r.build.setblock(x, 0, z, "emerald_block")
        r.islands.append((x, z))
    x1, z1 = r.w(3, 0)
    x2, z2 = r.w(22, 0)
    r.state.fill(x1, 0, z1, x2, 0, z2, "air")
    for (x, z) in r.islands:
        r.state.setblock(x, 0, z, "emerald_block")
        r.tick_extra.append(f"execute if block {x} 0 {z} emerald_block if entity @a[{E.box_sel(x, 1, z, x, 2, z)}] "
                            f"run setblock {x} 0 {z} glowstone")
        r.open_parts.append(f"if block {x} 0 {z} glowstone")
    r.open_extra.append(f"fill {min(x1, x2)} 0 {min(z1, z2)} {max(x1, x2)} 0 {max(z1, z2)} {STYLE.floor}")
    r.solutions.append([("repeat", 3, [tp(T, step)])])
    return r


# ---------------------------------------------------------------- 트랙 2. 에이전트 조종단 (동쪽)

RGB = ("red_wool", "yellow_wool", "blue_wool")
START_AGENT = "'에이전트를 플레이어에게 순간이동'으로 시작해. "


def track2():
    T = 2
    specs = [
        (agent_room, dict(rid="2-1", track=T, title="ㄱ자 복도", stars=1, pad=(2, -3),
                          gen=[("fwd", 4), ("right",), ("fwd", 3), ("place_down", "redstone_block")],
                          mission="금 발판에 올라서면 문 쪽을 보게 돼. " + START_AGENT +
                                  "초록 길을 따라 에이전트를 보내고, 끝의 열쇠 구멍에 '아래에 놓기'를 해 봐. "
                                  "에이전트 슬롯 1에 블록을 넣어 두는 것도 잊지 마!",
                          answer="에이전트 아이템 설정(레드스톤 블록, 슬롯 1) → 순간이동 → 앞으로 4 → 오른쪽 회전 → 앞으로 3 → 아래에 놓기")),
        (agent_room, dict(rid="2-2", track=T, title="색깔 문", stars=1, kind="holes", palette=RGB,
                          gen=[("fwd", 1), ("place_down", "red_wool"), ("fwd", 1), ("place_down", "yellow_wool"),
                               ("fwd", 1), ("place_down", "blue_wool")],
                          extra=[(12, -1, 4, "red_wool"), (12, 0, 4, "yellow_wool"), (12, 1, 4, "blue_wool")],
                          mission="문 위의 색을 왼쪽부터 읽어 봐. 빨강 → 노랑 → 파랑! 발판 앞 열쇠 구멍 세 칸에 "
                                  "가까운 곳부터 같은 순서로 양털을 놓아. 에이전트 슬롯 1, 2, 3에 양털을 넣어 두면 편해. "
                                  "순서가 틀리면 처음부터!",
                          answer="슬롯 1·2·3에 빨강·노랑·파랑 양털 → 순간이동 → (앞으로 1, 슬롯 n 선택, 아래에 놓기) × 3")),
        (agent_room, dict(rid="2-3", track=T, title="고장 난 코드", stars=2, pad=(2, 2),
                          gen=[("fwd", 2), ("left",), ("fwd", 3), ("right",), ("fwd", 2), ("place_down", "redstone_block")],
                          mission="연구원의 코드가 뒤죽박죽 섞였어: [오른쪽 회전] [앞으로 3] [아래에 놓기] [앞으로 2] "
                                  "[왼쪽 회전] [앞으로 2]. 초록 길을 보고 올바른 순서로 맞춰서 실행해 봐.",
                          answer="앞으로 2 → 왼쪽 회전 → 앞으로 3 → 오른쪽 회전 → 앞으로 2 → 아래에 놓기")),
        (agent_room, dict(rid="2-4", track=T, title="뒤돌아 출발", stars=2, pad=(8, 0), facing_local=(-1, 0),
                          gen=[("left",), ("fwd", 2), ("left",), ("fwd", 3), ("place_down", "redstone_block")],
                          mission="이번 금 발판은 입구 쪽을 보게 돼. 에이전트도 나와 같은 쪽을 봐. "
                                  "열쇠 구멍은 내 등 뒤 깊숙한 곳에 있어. 에이전트의 왼쪽과 오른쪽을 잘 생각해 봐.",
                          answer="순간이동 → 왼쪽 회전 → 앞으로 2 → 왼쪽 회전 → 앞으로 3 → 아래에 놓기")),
        (agent_room, dict(rid="2-5", track=T, title="세 번 꺾이는 미로", stars=3, pad=(2, -3),
                          gen=[("fwd", 2), ("right",), ("fwd", 2), ("left",), ("fwd", 3), ("left",), ("fwd", 2),
                               ("place_down", "redstone_block")],
                          mission="길이 세 번 꺾여. 꺾이는 곳마다 탐구 노트에 화살표를 그리고 코드를 짜 봐.",
                          answer="앞으로 2 → 오른쪽 → 앞으로 2 → 왼쪽 → 앞으로 3 → 왼쪽 → 앞으로 2 → 아래에 놓기")),
        (agent_room, dict(rid="2-6", track=T, title="왕복 배달", stars=2, pad=(2, 0),
                          gen=[("fwd", 5), ("place_down", "redstone_block"), ("right",), ("right",), ("fwd", 4),
                               ("place_down", "redstone_block")],
                          mission="먼 열쇠 구멍에 블록을 배달하고, 돌아오면서 출발대 바로 앞 열쇠 구멍에도 하나 놓아. "
                                  "뒤로 돌려면 회전을 몇 번 해야 할까?",
                          answer="앞으로 5 → 아래에 놓기 → 오른쪽 회전 × 2 → 앞으로 4 → 아래에 놓기")),
        (agent_room, dict(rid="2-7", track=T, title="색깔 배달", stars=2, pad=(2, -2), palette=RGB,
                          gen=[("fwd", 2), ("place_down", "red_wool"), ("right",), ("fwd", 2), ("place_down", "yellow_wool"),
                               ("left",), ("fwd", 2), ("place_down", "blue_wool")],
                          mission="꺾이는 길 위 열쇠 구멍 세 곳에 가까운 곳부터 빨강, 노랑, 파랑 양털을 놓아. "
                                  "슬롯 바꾸기를 잊지 마. 색이 틀리면 처음부터!",
                          answer="앞으로 2 → 빨강 놓기 → 오른쪽 → 앞으로 2 → 노랑 놓기 → 왼쪽 → 앞으로 2 → 파랑 놓기")),
        (agent_room, dict(rid="2-8", track=T, title="두 층 미로", stars=3, pad=(2, 0),
                          gen=[("fwd", 2), ("up", 2), ("fwd", 2), ("down", 2), ("fwd", 1), ("place_down", "redstone_block")],
                          extra=[(5, 0, 1, STYLE.base), (5, 0, 2, STYLE.base)],
                          mission="길 한가운데 두 칸 높이 벽이 있어. 에이전트는 '위로'와 '아래로'도 움직일 수 있어. "
                                  "벽을 넘어가서 끝의 열쇠 구멍에 놓아 봐.",
                          answer="앞으로 2 → 위로 2 → 앞으로 2 → 아래로 2 → 앞으로 1 → 아래에 놓기")),
        (agent_room, dict(rid="2-9", track=T, title="계단 길 (최소 블록)", stars=3, pad=(2, -3),
                          gen=[("repeat", 4, [("fwd", 1), ("right",), ("fwd", 1), ("left",)]), ("place_down", "redstone_block")],
                          mission="계단처럼 생긴 길이야. 같은 모양이 몇 번 되풀이되는지 찾아서 반복 블록으로 짧게 짜 봐. "
                                  "블록 6개 이하로 성공하면 금색 도장!",
                          answer="반복 4번 { 앞으로 1, 오른쪽, 앞으로 1, 왼쪽 } → 아래에 놓기")),
        (agent_room, dict(rid="2-10", track=T, title="마지막 배달 미로", stars=3, pad=(2, -4), palette=RGB,
                          gen=[("fwd", 3), ("place_down", "red_wool"), ("right",), ("fwd", 3), ("place_down", "yellow_wool"),
                               ("left",), ("fwd", 3), ("right",), ("fwd", 2), ("place_down", "blue_wool")],
                          mission="에이전트 조종단 졸업 시험! 미로를 지나며 열쇠 구멍 세 곳에 빨강, 노랑, 파랑을 차례로 놓아.",
                          answer="앞으로 3 → 빨강 → 오른쪽 → 앞으로 3 → 노랑 → 왼쪽 → 앞으로 3 → 오른쪽 → 앞으로 2 → 파랑")),
    ]
    return specs


# ---------------------------------------------------------------- 트랙 3. 조건 탐정단 (남쪽)

def track3():
    T = 3
    f2 = go(T, 2)
    specs = [
        (grid_room, dict(rid="3-1", track=T, title="비밀번호 문", stars=1, origin=(3, 0), grid=False,
                         targets=[(0, -1, 2, "hole")],
                         mission="탐정 부엉이의 수수께끼: '다리가 4개인 동물 2마리, 다리는 모두 몇 개?' "
                                 "채팅 명령 '암호'에 숫자를 받아서, 만약 숫자가 정답이면 열쇠 구멍 (~0, ~-1, ~2)에 블록을 놓고 "
                                 "아니면 '틀렸어!'라고 말하게 해 봐.",
                         answer="채팅 명령 암호(숫자) → 만약 숫자 = 8 이면 블록 놓기 (~0, ~-1, ~2) 아니면 '틀렸어!' 말하기")),
        (hidden_path_room, dict(rid="3-2", track=T)),
        (agent_room, dict(rid="3-3", track=T, title="벽을 만나면", stars=2, pad=(2, -3),
                          gen=[("fwd", 4), ("right",), ("fwd", 3), ("right",), ("fwd", 1), ("place_down", "redstone_block")],
                          alt=[[("follow", 10), ("place_down", "redstone_block")]],
                          mission="꼬불꼬불 길이야. 에이전트가 스스로 길을 찾게 해 봐: "
                                  "'반복 10번 { 만약 앞에 블록이 감지되면 오른쪽 회전, 아니면 앞으로 1 }' 다음에 아래에 놓기.",
                          answer="반복 10번 { 만약 에이전트 앞 감지 → 오른쪽 회전, 아니면 → 앞으로 1 } → 아래에 놓기")),
        (agent_room, dict(rid="3-4", track=T, title="색깔 갈림길", stars=2, pad=(2, 2),
                          gen=[("fwd", 2), ("left",), ("fwd", 2), ("right",), ("fwd", 2), ("place_down", "redstone_block")],
                          turn_colors=[(4, 2, "red_wool"), (4, 0, "blue_wool")],
                          alt=[[("colorwalk", 6), ("place_down", "redstone_block")]],
                          mission="바닥 색이 길을 알려 줘. 빨강이면 왼쪽, 파랑이면 오른쪽! "
                                  "'반복 6번 { 앞으로 1, 아래 블록 살펴보기: 만약 빨강이면 왼쪽 회전, 만약 파랑이면 오른쪽 회전 }' "
                                  "다음에 아래에 놓기.",
                          answer="반복 6번 { 앞으로 1, 만약 아래가 빨강 양털 → 왼쪽, 만약 파랑 양털 → 오른쪽 } → 아래에 놓기")),
        (tp_room, dict(rid="3-5", track=T, title="진짜 봉인 판별기", stars=3, pad=(2, 0), length=15,
                       cells=[(4 + 2 * i, 0, {-1: ("diamond_block" if i in (1, 2, 4) else "cobblestone")},
                               "redstone_block" if i in (1, 2, 4) else None) for i in range(6)],
                       solution=[("repeat", 6, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                           [("p_place", 0, -1, 0, "redstone_block")])])],
                       wrong_solutions=[[("repeat", 6, [tp(T, 2), ("p_place", 0, -1, 0, "redstone_block")])]],
                       mission=f"검은 타일 6칸 중 아래(~0, ~-2, ~0)에 다이아몬드 블록이 숨은 칸만 진짜 봉인이야. "
                               f"'반복 6번 {{ 플레이어 순간이동 {f2}, 만약 (~0, ~-2, ~0)이 다이아몬드 블록이면 "
                               f"(~0, ~-1, ~0)에 레드스톤 블록 놓기 }}'. 가짜에 놓으면 처음부터!",
                       answer=f"반복 6번 {{ 순간이동 {f2}, 만약 블록 테스트 다이아몬드 (~0, ~-2, ~0) → 블록 놓기 레드스톤 (~0, ~-1, ~0) }}")),
        (tp_room, dict(rid="3-6", track=T, title="세 갈래 신호", stars=2, pad=(2, 0), length=13,
                       palette=("redstone_block", "lapis_block"),
                       cells=[(4 + 2 * i, 0, {-1: m}, e) for i, (m, e) in enumerate(
                           [("diamond_block", "redstone_block"), ("cobblestone", None), ("gold_block", "lapis_block"),
                            ("diamond_block", "redstone_block"), ("gold_block", "lapis_block")])],
                       solution=[("repeat", 5, [tp(T, 2),
                                                ("p_if", [(0, -2, 0, "diamond_block")], [("p_place", 0, -1, 0, "redstone_block")]),
                                                ("p_if", [(0, -2, 0, "gold_block")], [("p_place", 0, -1, 0, "lapis_block")])])],
                       wrong_solutions=[[("repeat", 5, [tp(T, 2), ("p_place", 0, -1, 0, "redstone_block")])]],
                       mission=f"신호가 세 갈래야. 타일 아래(~0, ~-2, ~0)가 다이아몬드면 레드스톤 블록, 금이면 청금석 블록을 "
                               f"(~0, ~-1, ~0)에 놓고, 아니면 아무것도 하지 마. 타일은 5칸, 한 칸씩 {f2}로 순간이동해.",
                       answer=f"반복 5번 {{ 순간이동 {f2}, 만약 다이아 → 레드스톤 놓기, 아니고 만약 금 → 청금석 놓기 }}")),
        (temperature_room, dict(rid="3-7", track=T)),
        (tp_room, dict(rid="3-8", track=T, title="두 조건 '그리고'", stars=3, pad=(2, 0), length=13,
                       cells=[(4 + 2 * i, 0, {-1: m1, -2: m2}, e) for i, (m1, m2, e) in enumerate(
                           [("diamond_block", "gold_block", "redstone_block"), ("diamond_block", "cobblestone", None),
                            ("cobblestone", "gold_block", None), ("diamond_block", "gold_block", "redstone_block"),
                            ("cobblestone", "cobblestone", None)])],
                       solution=[("repeat", 5, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block"), (0, -3, 0, "gold_block")],
                                                           [("p_place", 0, -1, 0, "redstone_block")])])],
                       wrong_solutions=[[("repeat", 5, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                                   [("p_place", 0, -1, 0, "redstone_block")])])]],
                       mission=f"진짜 봉인은 두 조건을 모두 만족해: 타일 아래 (~0, ~-2, ~0)이 다이아몬드 그리고 "
                               f"그 아래 (~0, ~-3, ~0)이 금. 5칸을 {f2}씩 순간이동하며 진짜에만 레드스톤 블록을 놓아.",
                       answer=f"반복 5번 {{ 순간이동 {f2}, 만약 (다이아 (~0, ~-2, ~0)) 그리고 (금 (~0, ~-3, ~0)) → 레드스톤 놓기 }}")),
        (agent_room, dict(rid="3-9", track=T, title="벽 따라 끝까지", stars=3, pad=(2, 2),
                          gen=[("fwd", 3), ("left",), ("fwd", 2), ("right",), ("fwd", 3), ("right",), ("fwd", 2),
                               ("place_down", "redstone_block")],
                          alt=[[("wallfollow", 13), ("place_down", "redstone_block")]],
                          mission="이번 길은 왼쪽으로도 오른쪽으로도 꺾여. 에이전트가 스스로 찾게 해 봐: "
                                  "'반복 13번 { 만약 앞이 막혔으면 → (만약 왼쪽도 막혔으면 오른쪽 회전, 아니면 왼쪽 회전), "
                                  "아니면 앞으로 1 }' 다음에 아래에 놓기.",
                          answer="반복 13번 { 만약 앞 감지 → (만약 왼쪽 감지 → 오른쪽 회전 아니면 왼쪽 회전) 아니면 앞으로 1 } → 아래에 놓기")),
        (tp_room, dict(rid="3-10", track=T, title="가짜 봉인 가려내기", stars=3, pad=(2, 0), length=13,
                       cells=[(4 + 2 * i, 0, {-1: "diamond_block" if i in (1, 4) else "cobblestone"},
                               "redstone_block" if i in (1, 4) else None) for i in range(5)] +
                             [(12 - 2 * i, 2, {-1: "diamond_block" if i in (0, 2) else "cobblestone"},
                               "redstone_block" if i in (0, 2) else None) for i in range(5)],
                       solution=[("repeat", 5, [tp(T, 2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                           [("p_place", 0, -1, 0, "redstone_block")])]),
                                 tp(T, 0, 2), ("p_if", [(0, -2, 0, "diamond_block")], [("p_place", 0, -1, 0, "redstone_block")]),
                                 ("repeat", 4, [tp(T, -2), ("p_if", [(0, -2, 0, "diamond_block")],
                                                            [("p_place", 0, -1, 0, "redstone_block")])])],
                       mission=f"봉인 후보가 두 줄, 10칸이야. 첫 줄은 앞으로 {f2}씩 5번, 그다음 오른쪽 {go(T, 0, 2)}으로 "
                               f"옮겨서 둘째 줄은 뒤로 {go(T, -2)}씩 돌아와. 칸마다 아래에 다이아몬드가 있으면 레드스톤 블록!",
                       answer=f"반복 5번 {{ 순간이동 {f2}, 검사 }} → 순간이동 {go(T, 0, 2)}, 검사 → 반복 4번 {{ 순간이동 {go(T, -2)}, 검사 }}")),
    ]
    return specs


def hidden_path_room(rid, track, start):
    """3-2 숨은 발판: 아래에 금이 숨은 칸만 안전. 결승 줄에 닿으면 열린다."""
    T = track
    r = E.Room(rid, T, start, 10, 2, "숨은 발판",
               "깜깜한 타일 중 아래(~0, ~-2, ~0)에 금 블록이 숨은 칸만 안전해. 위험한 칸에 1.5초 넘게 서 있으면 "
               "처음 자리로 돌아가! '플레이어가 걸을 때, 만약 발밑 두 칸 아래가 금 블록이면 \"안전!\" 아니면 \"위험!\"' "
               "코드를 만들어 길을 찾아. 에메랄드 줄에 닿으면 문이 열려.",
               "플레이어가 걸을 때 → 만약 블록 테스트 금 블록 (~0, ~-2, ~0) → '안전!' 아니면 '위험!' 말하기", 1)
    r.shell()
    r.set_pad(2, 0)
    safe = [(0, 0), (0, 1), (-1, 1), (-1, 2), (-1, 3), (0, 3), (1, 3), (1, 4)]
    for bl in range(5):
        for a in range(-2, 3):
            r.set_local(r.build, 3 + bl, a, 0, STYLE.cover)
            r.set_local(r.build, 3 + bl, a, -1, "gold_block" if (a, bl) in safe else "cobblestone")
    r.fill_local(r.build, 8, -2, 8, 2, 0, 0, "emerald_block")
    r.safe = [r.w(3 + bl, a) for (a, bl) in safe]
    r.field = [r.w(3 + bl, a) for bl in range(5) for a in range(-2, 3)]
    gx1, gz1 = r.w(8, -2)
    gx2, gz2 = r.w(10, 2)
    r.player_goal = E.box_sel(gx1, 1, gz1, gx2, 2, gz2)
    r.goal_cell = r.w(8, 0)
    r.open_parts.append(f"if entity @a[{r.player_goal}]")
    vol = r.volume()
    px, pz = r.pad
    yaw = E.YAW[r.facing]
    r.tick_extra += [
        f"execute as @a[{vol}] at @s if block ~ ~-2 ~ cobblestone run scoreboard players add @s trap 1",
        f"execute as @a[{vol}] at @s unless block ~ ~-2 ~ cobblestone run scoreboard players set @s trap 0",
        f"execute as @a[{vol},scores={{trap=30..}}] run function r/{r.key}/trap",
    ]
    trap = E.fn(f"r/{r.key}/trap")
    trap.add("scoreboard players set @s trap 0")
    trap.add(f"tp @s {E.tp_xyz(px, pz)} {yaw} 0")
    trap.tellraw("@s", "§c삐익! 함정 발판이었어. 처음 자리로 돌아왔어. 코드로 미리 살펴봐!")
    trap.add("playsound note.bass @s")
    return r


def temperature_room(rid, track, start):
    """3-7 크다·작다: 온도가 30보다 크면 뜨거운 구멍, 아니면 차가운 구멍. 35 다음 12 순서로."""
    T = track
    hot, cold = (2, -1, 2), (-2, -1, 2)
    r = grid_room(rid=rid, track=T, start=start, title="크다·작다", stars=2, origin=(3, 0), grid=False,
                  targets=[hot + ("hole",), cold + ("hole",)],
                  mission=f"채팅 명령 '온도'에 숫자를 받아서, 만약 숫자가 30보다 크면 뜨거운 구멍 {rel(*hot)}에, "
                          f"아니면 차가운 구멍 {rel(*cold)}에 블록을 놓는 코드를 만들어. "
                          f"금 발판에 서서 먼저 '온도 35', 그다음 '온도 12'를 입력해. 차가운 구멍이 먼저 차면 처음부터!",
                  answer=f"채팅 명령 온도(숫자) → 만약 숫자 > 30 → 블록 놓기 {rel(*hot)} 아니면 블록 놓기 {rel(*cold)}")
    ox, oz = r.pad
    hx, hz = ox + hot[0], oz + hot[2]
    cx, cz = ox + cold[0], oz + cold[2]
    r.wrong_parts.append(f"unless block {cx} 0 {cz} air if block {hx} 0 {hz} air")
    r.wrong_solutions.append([("p_place", cold[0], cold[1], cold[2], "redstone_block")])
    return r


# ---------------------------------------------------------------- 트랙 4. 반복 건축단 (서쪽)

def track4():
    T = 4
    f1 = go(T, 1)
    specs = [
        (agent_room, dict(rid="4-1", track=T, title="끊어진 다리", stars=1, kind="pit", pit=(3, 7),
                          gen=[("repeat", 5, [("fwd", 1), ("place_down", "oak_planks")])],
                          mission="구덩이 위 다리가 끊어졌어! 금 발판에서 에이전트를 출발시켜 5칸 다리를 놓아. "
                                  "'앞으로 1, 아래에 놓기'를 몇 번 해야 할까? 반복 블록을 써 봐.",
                          answer="반복 5번 { 앞으로 1, 아래에 놓기 }")),
        (agent_room, dict(rid="4-2", track=T, title="긴 다리", stars=2, kind="pit", pit=(3, 14), length=18,
                          gen=[("repeat", 12, [("fwd", 1), ("place_down", "oak_planks")])],
                          mission="이번엔 12칸! 연구소 규칙: 코드 블록은 5개 이하로. 반복 횟수를 잘 세어 봐.",
                          answer="반복 12번 { 앞으로 1, 아래에 놓기 }")),
        (tp_room, dict(rid="4-3", track=T, title="불 꺼진 복도", stars=2, pad=(2, 0), length=13, cover="black_concrete",
                       palette=("glowstone",), cells=[(3 + i, 0, {}, "glowstone") for i in range(10)],
                       solution=[("repeat", 10, [tp(T, 1), ("p_place", 0, -1, 0, "glowstone")])],
                       mission=f"에이전트 없이! 검은 복도 10칸에 불을 켜야 해. 내가 한 칸씩 {f1}로 순간이동하면서 "
                               f"발밑 (~0, ~-1, ~0)에 발광석을 놓아. 한 칸 가고 하나 놓기, 그걸 몇 번?",
                       answer=f"반복 10번 {{ 플레이어 순간이동 {f1}, 블록 놓기 발광석 (~0, ~-1, ~0) }}")),
        (agent_room, dict(rid="4-4", track=T, title="연구소 울타리", stars=3, kind="holes", pad=(2, -2),
                          gen=[("fwd", 1), ("repeat", 4, [("repeat", 3, [("place_down", "oak_planks"), ("fwd", 1)]), ("right",)])],
                          mission="4×4 사각형 둘레 12칸을 채워야 방어막이 켜져. 금 발판에서 한 칸 앞이 첫 칸이야. "
                                  "한 변을 놓고 돌기, 그걸 몇 번? 반복 안에 반복을 넣어 봐.",
                          answer="앞으로 1 → 반복 4번 { 반복 3번 { 아래에 놓기, 앞으로 1 }, 오른쪽 회전 }")),
        (agent_room, dict(rid="4-5", track=T, title="빛의 탑", stars=3, kind="build", pad=(2, 0), length=9,
                          gen=[("fwd", 2), ("repeat", 5, [("up", 1), ("place_down", "glowstone")])],
                          extra=[(4, 0, 0, "lime_wool")],
                          mission="초록 칸 위에 5층 탑을 쌓아. 에이전트를 초록 칸 위로 보낸 뒤 '위로 1, 아래에 놓기'를 반복해 봐.",
                          answer="앞으로 2 → 반복 5번 { 위로 1, 아래에 놓기 }")),
        (agent_room, dict(rid="4-6", track=T, title="계단 다리", stars=2, kind="build", pad=(2, 0), length=9,
                          gen=[("repeat", 4, [("up", 1), ("fwd", 1), ("place_down", "oak_planks")])],
                          mission="높은 곳으로 올라가는 계단 4칸을 놓아. 한 칸 오르고, 한 칸 가고, 놓기. 몇 번 반복할까?",
                          answer="반복 4번 { 위로 1, 앞으로 1, 아래에 놓기 }")),
        (agent_room, dict(rid="4-7", track=T, title="빛의 벽", stars=2, kind="build", pad=(2, 0), length=9,
                          gen=[("fwd", 2), ("repeat", 3, [("repeat", 3, [("up", 1), ("place_down", "glowstone")]),
                                                          ("fwd", 1), ("down", 3)])],
                          extra=[(4, 0, 0, "lime_wool"), (5, 0, 0, "lime_wool"), (6, 0, 0, "lime_wool")],
                          mission="초록 칸 세 개 위에 3층 벽(9칸)을 쌓아. 한 줄을 쌓고, 옆으로 가서 내려오고… "
                                  "반복 안의 반복으로!",
                          answer="앞으로 2 → 반복 3번 { 반복 3번 { 위로 1, 아래에 놓기 }, 앞으로 1, 아래로 3 }")),
        (tp_room, dict(rid="4-8", track=T, title="격자 무늬 바닥", stars=3, pad=(2, -2), cover="black_concrete",
                       palette=("glowstone",),
                       cells=[(2 + 2 * i, -2 + 2 * j, {}, "glowstone") for j in range(3) for i in (1, 2, 3)],
                       solution=[("repeat", 3, [("repeat", 3, [tp(T, 2), ("p_place", 0, -1, 0, "glowstone")]), tp(T, -6, 2)])],
                       mission=f"검은 칸 9개에 발광석을 놓아 격자 무늬를 만들어. 한 줄은 {go(T, 2)}로 3번 가며 놓고, "
                               f"줄이 끝나면 {go(T, -6, 2)}로 다음 줄 처음으로 가. 반복 안의 반복!",
                       answer=f"반복 3번 {{ 반복 3번 {{ 순간이동 {go(T, 2)}, 발광석 놓기 (~0, ~-1, ~0) }}, 순간이동 {go(T, -6, 2)} }}")),
        (agent_room, dict(rid="4-9", track=T, title="큰 울타리", stars=3, kind="holes", pad=(2, -3),
                          gen=[("fwd", 1), ("repeat", 4, [("repeat", 5, [("place_down", "oak_planks"), ("fwd", 1)]), ("right",)])],
                          mission="6×6 큰 울타리 20칸! 4-4 울타리 코드에서 숫자 하나만 바꾸면 될까? 블록 5개 이하면 금색 도장.",
                          answer="앞으로 1 → 반복 4번 { 반복 5번 { 아래에 놓기, 앞으로 1 }, 오른쪽 회전 }")),
        (agent_room, dict(rid="4-10", track=T, title="섬 잇기 다리", stars=3, kind="pit", pit=(3, 16), length=19,
                          islands=[(7, 0), (12, 0)],
                          gen=[("repeat", 3, [("repeat", 4, [("fwd", 1), ("place_down", "oak_planks")]), ("fwd", 1)])],
                          mission="구덩이에 섬이 두 개 있어. 섬과 섬 사이는 4칸씩. 다리 4칸 놓고 섬 하나 건너뛰기, 그걸 3번!",
                          answer="반복 3번 { 반복 4번 { 앞으로 1, 아래에 놓기 }, 앞으로 1 }")),
    ]
    return specs


# ---------------------------------------------------------------- 로비

def build_lobby(f):
    s = STYLE
    f.comment("밝은 훈련소 로비")
    f.fill(-8, 0, -8, 8, 0, 8, s.base)
    f.fill(-7, 0, -7, 7, 0, 7, s.floor)
    for (x1, z1, x2, z2) in ((-8, -8, 8, -8), (-8, 8, 8, 8), (-8, -8, -8, 8), (8, -8, 8, 8)):
        f.fill(x1, 1, z1, x2, E.TOP, z2, s.wall)
    E.ceiling(f, -8, -8, 8, 8)
    E.guard(f, -8, -8, 8, 8)
    f.setblock(0, 0, 0, s.key_glow)
    f.setblock(0, 1, 0, "glass")  # 자격증 자리
    for t, (x, z) in BADGE_SPOT.items():
        f.setblock(x, 1, z, "glass")  # 배지 자리
    for t, info in TRACKS.items():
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


def build_end_wall(f, track, along):
    """훈련장 끝: 금 블록 장식이 있는 벽."""
    s = STYLE
    x1, z1 = world_xz(track, along, -2)
    x2, z2 = world_xz(track, along, 2)
    f.fill(x1, 0, z1, x2, E.TOP, z2, s.wall)
    f.fill(x1, E.CEIL, z1, x2, E.CEIL, z2, s.ceil)
    E.guard(f, x1, z1, x2, z2)
    for a in (-1, 0, 1):
        x, z = world_xz(track, along, a)
        f.setblock(x, 2, z, "gold_block" if a == 0 else TRACKS[track]["color"])


NPC_TEXT = {
    "codi": "반가워, 신입 연구원! 나는 연구소 AI 코디야. 이 연구소의 문은 손이 아니라 코드로만 열려. "
            "네 훈련장에서 네 가지 코딩을 모두 배워 오면 연구원 자격증을 줄게. "
            "한 훈련장만 너무 앞서가면 문이 잠겨(균형 규칙). 오른쪽 점수판에서 훈련 진행을 확인해!",
    "npc_track1": "나는 좌표 박사! 좌표 탐사대 훈련장에서는 에이전트 없이, 숫자만으로 블록을 원하는 자리에 놓는단다.",
    "npc_track2": "에이전트 정비사야. 에이전트 조종단에서는 에이전트에게 순서대로 명령해서 길을 찾게 해.",
    "npc_track3": "부엉… 탐정 부엉이다. 조건 탐정단에서는 '만약 ~라면'으로 진짜와 가짜를 가려내지.",
    "npc_track4": "블록 건축가야! 반복 건축단에서는 같은 일을 몇 번 하는지 세어서 반복 블록으로 짧게 짓는다.",
}


def npcs():
    out = [("코디", 2, 4, "codi")]
    for t, info in TRACKS.items():
        x, z = world_xz(t, 6, 3)
        out.append((info["npc"], x, z, f"npc_track{t}"))
    return out


# ---------------------------------------------------------------- 진행: 신호 기록, 배지, 자격증, 균형 규칙 문

def prog_name(t):
    return f"\"{TRACKS[t]['short']}\""


def add_progress(rooms_by_track):
    for t, rooms in rooms_by_track.items():
        for i, r in enumerate(rooms, start=1):
            vol = r.volume()
            r.stage = i
            r.open_subtitle = f"{TRACKS[t]['short']} {i}단계 통과!"
            r.open_extra.append("tellraw @a[" + vol + "] " + json.dumps(
                {"rawtext": [{"text": f"§b[코디의 신호 기록 · {TRACKS[t]['short']} {i}]§r {SIGNALS[t][i - 1]}"}]},
                ensure_ascii=False))
            r.open_extra.append(f"execute if score c{t} fx matches ..{i - 1} run scoreboard players set c{t} fx {i}")
            r.open_extra.append(f"scoreboard players operation {prog_name(t)} prog = c{t} fx")
            if i == 5:
                r.open_extra.append(f"execute unless score b{t} fx matches 1 run function sys/badge{t}")
            if i == 10:
                r.open_extra.append(f"title @a[{vol}] subtitle {TRACKS[t]['name']} 훈련 완료!")

    for t in TRACKS:
        b = E.fn(f"sys/badge{t}")
        x, z = BADGE_SPOT[t]
        b.add(f"scoreboard players set b{t} fx 1")
        b.add("scoreboard players add \"배지\" prog 1")
        b.add(f"setblock {x} 1 {z} {TRACKS[t]['color']}")
        b.add(f"title @a title §6{TRACKS[t]['short']} 배지 획득!")
        b.tellraw("@a", f"§6[배지]§r {TRACKS[t]['name']} 필수 5단계를 모두 마쳤어! 로비 가운데 배지 자리에 불이 들어왔어.")
        b.add("playsound random.totem @a")
        b.add("function sys/license")
    lic = E.fn("sys/license")
    lic.add("execute if score b1 fx matches 1 if score b2 fx matches 1 if score b3 fx matches 1 "
            "if score b4 fx matches 1 unless score lic fx matches 1 run function sys/license_get")
    get = E.fn("sys/license_get")
    get.add("scoreboard players set lic fx 1")
    get.add("setblock 0 1 0 gold_block")
    get.add("title @a title §6연구원 자격증!")
    get.add("title @a subtitle 이제 최종 탈출에 참가할 수 있어")
    get.tellraw("@a", "§6[코디]§r 축하해! 네 훈련장의 필수 단계를 모두 마쳤어. 이제 너는 정식 연구원이야. "
                      "연구소 어느 문이든 열 수 있어. 심화 단계(6~10)에도 도전해 봐!")
    get.add("playsound ui.toast.challenge_complete @a")


def add_gates(rooms_by_track):
    g = E.fn("sys/gates")
    g.add("scoreboard players set gt fx 0")
    g.add("scoreboard players operation mn fx = c1 fx")
    for t in (2, 3, 4):
        g.add(f"scoreboard players operation mn fx < c{t} fx")
    g.add("scoreboard players operation lim fx = mn fx")
    g.add(f"scoreboard players add lim fx {AHEAD}")
    gates = []
    for t, rooms in rooms_by_track.items():
        for r in rooms:
            if r.stage < GATE_FROM:
                continue
            x1, z1 = r.w(0, -1)
            x2, z2 = r.w(0, 1)
            cell = f"{min(x1, x2)} 1 {min(z1, z2)} {max(x1, x2)} 3 {max(z1, z2)}"
            g.add(f"execute if score lim fx matches {r.stage}.. run fill {cell} air")
            g.add(f"execute if score lim fx matches ..{r.stage - 1} run fill {cell} {STYLE.gate}")
            cx, cz = r.w(0, 0)
            c1, c2 = r.w(-2, -1), r.w(-1, 1)
            g.add(f"execute if block {cx} 2 {cz} {STYLE.gate} run title @a[{E.box_sel(c1[0], 1, c1[1], c2[0], 3, c2[1])}] "
                  f"actionbar §c균형 규칙! 가장 느린 훈련장보다 {AHEAD}단계 넘게 앞설 수 없어. 다른 훈련장을 먼저 해 봐.")
            r.gate = (x1, z1, x2, z2)
            gates.append(r)
    return gates


def main():
    E.begin("연구원 훈련소", TRACKS, STYLE)
    rooms_by_track, ends = {}, {}
    for t, specs in ((1, track1()), (2, track2()), (3, track3()), (4, track4())):
        rooms, end = E.chain_rooms(t, 12, specs)
        rooms_by_track[t] = rooms
        ends[t] = end
    for t, rooms in rooms_by_track.items():
        for r in rooms:
            if "{key}" in r.answer:
                (x, z) = (r.pad[0] + 3, r.pad[1] - 3)
                r.answer = r.answer.replace("{key}", f"{x}, 0, {z}")
    add_progress(rooms_by_track)
    gates = add_gates(rooms_by_track)
    for rooms in rooms_by_track.values():
        for r in rooms:
            if r.rid in GUIDES:
                r.guide = GUIDE_BASE + GUIDES[r.rid]
                r.enter_extra.append("tellraw @s " + json.dumps(
                    {"rawtext": [{"text": "§b[가이드] 코드 빌더에 이 방 가이드가 열려. 닫았다가 다시 보려면 C 키!"}]},
                    ensure_ascii=False))
    for t, rooms in rooms_by_track.items():
        for r in rooms:
            r.finish()

    build_lobby(E.fn("build/lobby"))
    walls = E.fn("build/walls")
    for t, along in ends.items():
        build_end_wall(walls, t, along)

    areas = [("fx_lobby", -12, -12, 12, 12)]
    for t, along in ends.items():
        x1, z1 = world_xz(t, 9, -8)
        x2, z2 = world_xz(t, along + 2, 8)
        areas.append((f"fx_track{t}", x1, z1, x2, z2))

    play = ["scoreboard players add gt fx 1", "execute if score gt fx matches 20.. run function sys/gates"]
    for t in TRACKS:
        play.append(f"tag @a[x=-7,y=-1,z=-7,dx=14,dy=6,dz=14] remove fx_w{t}")
        x1, z1 = world_xz(t, 9, -1)
        x2, z2 = world_xz(t, 11, 1)
        play.append(f"execute as @a[{E.box_sel(x1, 0, z1, x2, 4, z2)},tag=!fx_w{t}] run function sys/wing{t}")
        w = E.fn(f"sys/wing{t}")
        w.add(f"tag @s add fx_w{t}")
        w.add(f"title @s title §e훈련장 {t}")
        w.add(f"title @s subtitle {TRACKS[t]['name']}")

    setup_scores = ["scoreboard objectives add prog dummy \"훈련 진행\"",
                    "scoreboard objectives setdisplay sidebar prog",
                    "scoreboard players set lic fx 0"]
    for t in TRACKS:
        setup_scores += [f"scoreboard players set c{t} fx 0", f"scoreboard players set b{t} fx 0",
                         f"scoreboard players set {prog_name(t)} prog 0"]
    setup_scores.append("scoreboard players set \"배지\" prog 0")
    checks = [(0, 0, 0, STYLE.key_glow)]
    for t, along in ends.items():
        x, z = world_xz(t, along, 0)
        checks.append((x, 2, z, "gold_block"))
    cfg = dict(
        areas=areas, play=play, spawn=SPAWN, spawn_yaw=SPAWN_YAW, builds=["build/lobby", "build/walls"],
        setup_scores=setup_scores, setup_after=["function sys/gates"], npcs=npcs(), checks=checks,
        intro_title="§e연구원 훈련소", intro_subtitle="폭스 연구소 지상 1층",
        intro_lines=["§b[코디]§r " + NPC_TEXT["codi"],
                     "§7로비 네 방향의 색깔 길이 네 훈련장으로 이어져. 추천 순서는 좌표 → 에이전트 → 반복 → 조건이야. "
                     "단계마다 코드로 문을 열면 내가 들은 이상한 '신호 기록'을 하나씩 알려 줄게."],
    )
    E.build_system(cfg)
    E.build_guides(E.W.rooms)
    out = E.write_world(dict(
        slug="training", bp_name="coding_escape_training", pack_title="코딩 탈출 작전 · 연구원 훈련소 v" + VERSION,
        bp_uuid="3b7e9c41-5d2a-4f86-a1c3-7e0d9b2f6a14", module_uuid="c84f2d19-6a3e-4b70-9d15-2e8a7f4c1b63",
        version=VERSION, world_name=WORLD_NAME, spawn=SPAWN, seed=20261212, npcs=npcs(), npc_text=NPC_TEXT,
        education={"codebuilder": {"defaulturi": GUIDE_BASE + GUIDE_START, "canResize": True}},
        file_base=f"코딩탈출작전_훈련소_v{VERSION}"))
    out.update(rooms_by_track=rooms_by_track, gates=gates, ends=ends)
    return out


if __name__ == "__main__":
    o = main()
    n = sum(len(f.lines) for f in o["funcs"].values())
    print(f"방 {len(o['rooms'])}개, 함수 {len(o['funcs'])}개, 명령 {n}줄")
    for t, along in o["ends"].items():
        print(f"트랙 {t} 끝 {along}")
    print(o["mcworld"])
