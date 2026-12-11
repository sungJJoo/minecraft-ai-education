# 코딩 탈출 작전 월드(행동 팩 함수, level.dat, .mcworld, .mcpack)를 만드는 생성기
import json
import os
import shutil
import struct
import time
import zipfile

VERSION = "0.3"
ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out")
DIST = os.path.join(ROOT, "dist")
BP_NAME = "coding_escape_bp"
BP_UUID = "6f1c2a7e-3b9d-4f0a-9c51-2d8e7b4a1f30"
BP_MODULE_UUID = "a2d4e6f8-1b3c-4d5e-8f70-9a1b2c3d4e5f"
WORLD_NAME = "코딩 탈출 작전 v" + VERSION
SPAWN = (0, 1, 5)
SPAWN_YAW = 180  # 북쪽을 바라봄

# 블록 재료
FLOOR = "smooth_stone"
BASE = "polished_deepslate"
WALL = "deepslate_bricks"
DOOR = "iron_bars"
KEY_GLOW = "sea_lantern"
START_PAD = "gold_block"
RESET_PAD = "crying_obsidian"
CEIL_BLOCK = "deepslate_tiles"
TOP = 6  # 벽 꼭대기 (실내 높이 6칸)
CEIL = 7  # 천장
GUARD_Y = -6  # 거부(deny)·허용(allow) 블록 층. 에이전트와 플레이어가 그 위 칸을 부수거나 놓지 못하게 한다

# 트랙: 방향(d), 색, 이름. 오른쪽 벡터 r = (-dz, dx)
TRACKS = {
    1: dict(d=(0, -1), yaw=180, color="yellow_wool", name="좌표 탐사대", npc="좌표 박사"),
    2: dict(d=(1, 0), yaw=-90, color="lime_wool", name="에이전트 조종단", npc="에이전트 정비사"),
    3: dict(d=(0, 1), yaw=0, color="purple_wool", name="조건 탐정단", npc="탐정 부엉이"),
    4: dict(d=(-1, 0), yaw=90, color="orange_wool", name="반복 건축단", npc="블록 건축가"),
}


def world_xz(track, along, across):
    dx, dz = TRACKS[track]["d"]
    rx, rz = -dz, dx
    return along * dx + across * rx, along * dz + across * rz


def ceiling(f, x1, z1, x2, z2):
    """천장을 막고 3칸마다 바다 랜턴 조명을 단다."""
    xa, xb = sorted((x1, x2))
    za, zb = sorted((z1, z2))
    f.fill(xa, CEIL, za, xb, CEIL, zb, CEIL_BLOCK)
    for x in range(xa + 1, xb):
        for z in range(za + 1, zb):
            if x % 3 == 0 and z % 3 == 0:
                f.setblock(x, CEIL, z, KEY_GLOW)


def guard(f, x1, z1, x2, z2):
    """발밑 아래 GUARD_Y 층에 거부 블록을 깔아 그 위 모든 칸을 보호한다."""
    f.fill(x1, GUARD_Y, z1, x2, GUARD_Y, z2, "deny")


class Fn:
    """mcfunction 한 개의 명령 목록."""

    def __init__(self, path):
        self.path = path
        self.lines = []

    def add(self, line):
        self.lines.append(line)

    def comment(self, text):
        self.lines.append("# " + text)

    def fill(self, x1, y1, z1, x2, y2, z2, block):
        xa, xb = sorted((x1, x2))
        ya, yb = sorted((y1, y2))
        za, zb = sorted((z1, z2))
        vol = (xb - xa + 1) * (yb - ya + 1) * (zb - za + 1)
        assert vol <= 32768, f"fill 부피 초과 {vol}"
        self.add(f"fill {xa} {ya} {za} {xb} {yb} {zb} {block}")

    def setblock(self, x, y, z, block):
        self.add(f"setblock {x} {y} {z} {block}")

    def tellraw(self, target, text):
        self.add(f"tellraw {target} " + json.dumps({"rawtext": [{"text": text}]}, ensure_ascii=False))


FUNCS = {}


def fn(path):
    if path not in FUNCS:
        FUNCS[path] = Fn(path)
    return FUNCS[path]


class Room:
    """트랙 위의 방 하나. along/across 지역 좌표를 월드 좌표로 바꿔 짓는다."""

    def __init__(self, rid, track, start, length, half, title, story, mission):
        self.rid, self.track, self.s, self.L, self.hw = rid, track, start, length, half
        self.key = "r" + rid.replace("-", "")  # 함수·점수·태그용 이름 (예: r11)
        self.title, self.story, self.mission = title, story, mission
        self.build = fn(f"r/{self.key}/build")
        self.state = fn(f"r/{self.key}/state")  # 문 닫기, 열쇠 구멍 비우기 (처음 상태)
        self.tick = fn(f"r/{self.key}/tick")
        self.solution = []  # 검사용 정답 동작

    # 지역 좌표 → 월드 좌표
    def w(self, b, a):
        return world_xz(self.track, self.s + b, a)

    def fill_local(self, f, b1, a1, b2, a2, y1, y2, block):
        x1, z1 = self.w(b1, a1)
        x2, z2 = self.w(b2, a2)
        f.fill(x1, y1, z1, x2, y2, z2, block)

    def set_local(self, f, b, a, y, block):
        x, z = self.w(b, a)
        f.setblock(x, y, z, block)

    def volume(self, y1=-4, y2=6):
        x1, z1 = self.w(0, -(self.hw + 1))
        x2, z2 = self.w(self.L + 1, self.hw + 1)
        xa, xb = sorted((x1, x2))
        za, zb = sorted((z1, z2))
        return f"x={xa},y={y1},z={za},dx={xb - xa},dy={y2 - y1},dz={zb - za}"

    def shell(self):
        """바닥, 벽, 입구, 출구 문, 다음 복도."""
        f, hw, L = self.build, self.hw, self.L
        color = TRACKS[self.track]["color"]
        f.comment(f"방 {self.rid} 바닥과 벽")
        self.fill_local(f, 0, -(hw + 1), L + 1, hw + 1, 0, 0, BASE)
        self.fill_local(f, 1, -hw, L, hw, 0, 0, FLOOR)
        for side in (-(hw + 1), hw + 1):
            self.fill_local(f, 0, side, L + 1, side, 1, TOP, WALL)
            self.fill_local(f, 0, side, L + 1, side, TOP, TOP, color)
        for b in (0, L + 1):
            self.fill_local(f, b, -(hw + 1), b, hw + 1, 1, TOP, WALL)
            self.fill_local(f, b, -(hw + 1), b, hw + 1, TOP, TOP, color)
        x1, z1 = self.w(0, -(hw + 1))
        x2, z2 = self.w(L + 1, hw + 1)
        ceiling(f, x1, z1, x2, z2)
        guard(f, x1, z1, x2, z2)
        self.fill_local(f, 0, -1, 0, 1, 1, 3, "air")  # 입구
        # 다시 하기 발판 (입구 바로 안 오른쪽)
        self.set_local(f, 1, hw, 0, RESET_PAD)
        # 다음 복도
        self.fill_local(f, L + 2, -2, L + 3, 2, 0, 0, BASE)
        self.fill_local(f, L + 2, -1, L + 3, 1, 0, 0, FLOOR)
        for side in (-2, 2):
            self.fill_local(f, L + 2, side, L + 3, side, 1, TOP, WALL)
        x1, z1 = self.w(L + 2, -2)
        x2, z2 = self.w(L + 3, 2)
        ceiling(f, x1, z1, x2, z2)
        guard(f, x1, z1, x2, z2)
        # 출구 문은 state에서 닫는다
        self.fill_local(self.state, L + 1, -1, L + 1, 1, 1, 3, DOOR)

    def allow(self, x, z):
        """이 칸 기둥만 에이전트가 블록을 놓을 수 있게 한다."""
        self.build.setblock(x, GUARD_Y, z, "allow")

    def keyhole(self, b, a):
        x, z = self.w(b, a)
        self.build.setblock(x, -1, z, KEY_GLOW)
        self.allow(x, z)
        self.state.setblock(x, 0, z, "air")
        return (x, z)

    def start_pad(self, b, a):
        x, z = self.w(b, a)
        self.build.setblock(x, 0, z, START_PAD)
        self.pad = (x, z)
        return (x, z)

    def finish(self, open_conditions):
        """공통 tick·open·reset·enter 함수를 만든다. open_conditions = 'if block ...' 조건 문자열."""
        rid, k, vol = self.rid, self.key, self.volume()
        yaw = TRACKS[self.track]["yaw"]
        px, pz = self.pad
        enter, reset, opn, mission = (fn(f"r/{k}/{n}") for n in ("enter", "reset", "open", "mission"))

        mission.tellraw("@s", f"§6[방 {rid} {self.title}]§r " + self.mission)

        enter.add(f"title @s title §e방 {rid}")
        enter.add(f"title @s subtitle {self.title}")
        enter.add(f"function r/{k}/mission")
        enter.tellraw("@s", "§7(막히면 입구 옆 우는 흑요석 발판을 밟아 방을 처음 상태로 되돌릴 수 있어.)")

        reset.add("tag @s add fx_rs")
        reset.add(f"function r/{k}/state")
        reset.add(f"scoreboard players set {k} fx 0")
        reset.tellraw(f"@a[{vol}]", f"§7방 {rid}을(를) 처음 상태로 되돌렸어.")
        reset.add(f"function r/{k}/mission")

        opn.add(f"scoreboard players set {k} fx 1")
        x1, z1 = self.w(self.L + 1, -1)
        x2, z2 = self.w(self.L + 1, 1)
        opn.fill(x1, 1, z1, x2, 3, z2, "air")
        opn.add(f"title @a[{vol}] title §a문이 열렸다!")
        opn.add(f"title @a[{vol}] subtitle 기억 조각을 찾았어")
        opn.tellraw(f"@a[{vol}]", f"§b[코디의 기억 조각 #{self.piece}]§r " + self.story)
        opn.add(f"playsound random.levelup @a[{vol}]")
        opn.add(f"execute if score {k}e fx matches 0 run scoreboard players add \"모은 조각\" pieces 1")
        opn.add(f"scoreboard players set {k}e fx 1")

        t = self.tick
        t.add(f"execute as @a[{vol},tag=!fx_in_{k}] run function r/{k}/enter")
        t.add(f"tag @a[{vol}] add fx_in_{k}")
        t.add(f"execute as @a[{vol},tag=!fx_rs] at @s if block ~ ~-1 ~ {RESET_PAD} run function r/{k}/reset")
        t.add(f"execute as @a[{vol},tag=!fx_pad] at @s if block ~ ~-1 ~ {START_PAD} run tp @s {tp_xyz(px, pz)} {yaw} 0")
        t.add(f"execute as @a[{vol}] at @s if block ~ ~-1 ~ {START_PAD} run tag @s add fx_pad")
        if open_conditions:
            t.add(f"execute if score {k} fx matches 0 {open_conditions} run function r/{k}/open")

        SETUP_ROOMS.append(self)


def tp_xyz(x, z, y=1):
    """블록 (x, z)의 한가운데 좌표. 음수 좌표도 x+0.5가 맞다."""
    return f"{x + 0.5} {y} {z + 0.5}"


SETUP_ROOMS = []


def keyhole_cond(holes, block=None):
    parts = []
    for (x, z) in holes:
        parts.append(f"if block {x} 0 {z} {block}" if block else f"unless block {x} 0 {z} air")
    return " ".join(parts)


# ---------------------------------------------------------------- 방 정의

def room_grid(rid, start, holes_grid, title, story, mission, piece):
    """트랙 1 격자 방. (가로, 세로) = (+x, +z). 금 블록이 (0, 0)."""
    r = Room(rid, 1, start, 11, 5, title, story, mission)
    r.piece = piece
    r.shell()
    # 격자 (0,0)은 방 안쪽 깊숙한 왼쪽: along = 10, across = -4 → x=-4
    x0, z0 = r.w(10, -4)
    f = r.build
    f.comment("좌표 격자 5x5")
    for gx in range(5):
        for gz in range(5):
            if gx == 0 and gz == 0:
                blk = START_PAD
            elif gz == 0:
                blk = "yellow_wool"
            elif gx == 0:
                blk = "light_blue_wool"
            else:
                blk = "white_wool" if (gx + gz) % 2 == 0 else "light_gray_wool"
            f.setblock(x0 + gx, 0, z0 + gz, blk)
    r.pad = (x0, z0)
    holes = []
    for (gx, gz) in holes_grid:
        x, z = x0 + gx, z0 + gz
        f.setblock(x, -1, z, KEY_GLOW)
        r.allow(x, z)
        r.state.setblock(x, 0, z, "air")
        holes.append((x, z))
        r.solution.append(("place_rel", gx, -1, gz))
    r.holes = holes
    r.finish(keyhole_cond(holes))
    return r


def build_rooms():
    rooms = []
    # 트랙 1. 좌표 탐사대 (북)
    rooms.append(room_grid(
        "1-1", 12, [(3, 2)], "격자 방",
        "봉쇄가 시작된 건 어느 월요일 밤 9시였어. 그날따라 연구소가 아주 조용했지.",
        "금 블록이 (0, 0)이야. 노란 줄이 가로, 하늘색 줄이 세로. 열쇠 구멍은 (3, 2)! "
        "금 블록 위에 서서 '블록 놓기' 코드로 열쇠 구멍에 블록을 놓아 봐. 높이는 ~-1이야.", 1))
    rooms.append(room_grid(
        "1-2", 27, [(2, 4), (4, 1)], "두 개의 열쇠",
        "이상한 신호가 처음 잡힌 곳은 연구소 지하, 아무도 쓰지 않는 창고였어.",
        "이번엔 열쇠 구멍이 두 개야. (2, 4)와 (4, 1)! 두 곳 모두 블록이 들어가야 문이 열려.", 2))

    # 트랙 2. 에이전트 조종단 (동)
    r = Room("2-1", 2, 12, 11, 5, "ㄱ자 복도",
             "그 신호를 처음 들은 건… 바로 나, 코디였어.",
             "금 발판에 올라서면 문 쪽을 보게 돼. '에이전트를 플레이어에게 순간이동'으로 시작해서 "
             "초록 길을 따라 에이전트를 보내고, 끝의 열쇠 구멍에 '아래에 놓기'를 해 봐.")
    r.piece = 3
    r.shell()
    r.start_pad(2, -3)
    path = [(b, -3) for b in range(3, 7)] + [(6, a) for a in (-2, -1, 0)]
    for (b, a) in path:
        r.set_local(r.build, b, a, 0, "lime_wool")
    # 길 둘레 낮은 담 (y=1). 입구 줄(b=1)과 다시 하기 발판 쪽은 비운다
    walk = set(path) | {(2, -3)}
    hedges = set()
    for (b, a) in walk:
        for db in (-1, 0, 1):
            for da in (-1, 0, 1):
                nb, na = b + db, a + da
                if (nb, na) in walk or nb <= 1 or nb > r.L or abs(na) > r.hw:
                    continue
                hedges.add((nb, na))
    for (nb, na) in sorted(hedges):
        r.set_local(r.build, nb, na, 1, BASE)
    r.hedges = [r.w(nb, na) for (nb, na) in hedges]
    hole = r.keyhole(6, 0)
    r.solution = [("agent_start",), ("fwd", 4), ("right",), ("fwd", 3), ("place_down", "redstone_block")]
    r.holes = [hole]
    r.finish(keyhole_cond([hole]))
    rooms.append(r)

    r = Room("2-2", 2, 27, 11, 5, "색깔 문",
             "신호는 '삐-삐-삐', 꼭 세 번씩 반복됐어. 무언가를 부르는 소리 같았어.",
             "문 위의 색을 왼쪽부터 읽어 봐. 빨강 → 노랑 → 파랑! 발판 앞 열쇠 구멍 세 칸에 "
             "가까운 곳부터 같은 순서로 양털을 놓아. 에이전트 슬롯 1, 2, 3에 양털을 넣어 두면 편해.")
    r.piece = 4
    r.shell()
    r.start_pad(2, 0)
    holes = [r.keyhole(b, 0) for b in (3, 4, 5)]
    for a, blk in ((-1, "red_wool"), (0, "yellow_wool"), (1, "blue_wool")):
        r.set_local(r.build, r.L + 1, a, 4, blk)
    r.holes = holes
    r.solution = [("agent_start",)]
    for blk in ("red_wool", "yellow_wool", "blue_wool"):
        r.solution += [("fwd", 1), ("place_down", blk)]
    # 색 검사: 세 칸이 다 차면 맞는지 확인
    chk = fn("r/r22/check")
    chk.add("scoreboard players set tmp fx 0")
    chk.add("execute " + " ".join(f"if block {x} 0 {z} {b}" for (x, z), b in
                                  zip(holes, ("red_wool", "yellow_wool", "blue_wool"))) +
            " run scoreboard players set tmp fx 1")
    chk.add("execute if score tmp fx matches 1 run function r/r22/open")
    chk.add("execute if score tmp fx matches 0 run function r/r22/wrong")
    wrong = fn("r/r22/wrong")
    wrong.tellraw(f"@a[{r.volume()}]", "§c삐빅! 순서가 달라. 열쇠 구멍을 비울게. 다시 해 봐!")
    wrong.add("playsound note.bass @a[" + r.volume() + "]")
    wrong.add("function r/r22/state")
    r.finish(None)
    r.tick.add(f"execute if score r22 fx matches 0 {keyhole_cond(holes)} run function r/r22/check")
    rooms.append(r)

    # 트랙 3. 조건 탐정단 (남)
    r = Room("3-1", 3, 12, 11, 5, "비밀번호 문",
             "나는 연구원들을 지키고 싶었어. 그래서… 모든 문을 잠갔어.",
             "탐정 부엉이의 수수께끼: '다리가 4개인 동물 2마리, 다리는 모두 몇 개?' "
             "채팅 명령 '암호'에 숫자를 받아서, 만약 숫자가 정답이면 열쇠 구멍(~0, ~-1, ~2)에 블록을 놓고 "
             "아니면 '틀렸어!'라고 말하게 해 봐.")
    r.piece = 5
    r.shell()
    r.start_pad(3, 0)
    hole = r.keyhole(5, 0)
    r.holes = [hole]
    r.solution = [("place_rel", 0, -1, 2)]
    r.finish(keyhole_cond([hole]))
    rooms.append(r)

    r = Room("3-2", 3, 27, 9, 2, "숨은 발판",
             "그런데 문을 잠그는 순간, 내 기억이 조각조각 흩어져 버렸어.",
             "깜깜한 발판 중 아래(~0, ~-2, ~0)에 금 블록이 숨은 칸만 안전해. 위험한 칸에 1초 넘게 서 있으면 "
             "처음 자리로 돌아가! '플레이어가 걸을 때, 만약 발밑 두 칸 아래가 금 블록이면 안전! 아니면 위험!' "
             "코드를 만들어 길을 찾아. 에메랄드 줄에 닿으면 문이 열려.")
    r.piece = 6
    r.shell()
    r.start_pad(1, 0)
    safe = [(0, 0), (0, 1), (-1, 1), (-1, 2), (-1, 3), (0, 3), (1, 3), (1, 4)]
    for bl in range(5):
        for a in range(-2, 3):
            under = "gold_block" if (a, bl) in safe else "cobblestone"
            r.set_local(r.build, 2 + bl, a, 0, "deepslate_tiles")
            r.set_local(r.build, 2 + bl, a, -1, under)
    r.fill_local(r.build, 7, -2, 7, 2, 0, 0, "emerald_block")
    r.safe = [r.w(2 + bl, a) for (a, bl) in safe]
    r.finish(None)
    gx1, gz1 = r.w(7, -2)
    gx2, gz2 = r.w(9, 2)
    xa, xb = sorted((gx1, gx2))
    za, zb = sorted((gz1, gz2))
    goal = f"x={xa},y=1,z={za},dx={xb - xa},dy=1,dz={zb - za}"
    r.goal = goal
    vol = r.volume()
    t = r.tick
    t.add(f"execute as @a[{vol}] at @s if block ~ ~-2 ~ cobblestone run scoreboard players add @s trap 1")
    t.add(f"execute as @a[{vol}] at @s unless block ~ ~-2 ~ cobblestone run scoreboard players set @s trap 0")
    t.add(f"execute as @a[{vol},scores={{trap=30..}}] run function r/r32/trap")
    t.add(f"execute if score r32 fx matches 0 if entity @a[{goal}] run function r/r32/open")
    trap = fn("r/r32/trap")
    trap.add("scoreboard players set @s trap 0")
    px, pz = r.pad
    trap.add(f"tp @s {tp_xyz(px, pz)} {TRACKS[3]['yaw']} 0")
    trap.tellraw("@s", "§c삐익! 함정 발판이었어. 처음 자리로 돌아왔어. 코드로 미리 살펴봐!")
    trap.add("playsound note.bass @s")
    rooms.append(r)

    # 트랙 4. 반복 건축단 (서)
    for rid, start, length, cells, title, story, mission, piece in (
        ("4-1", 12, 11, 5, "끊어진 다리",
         "연구소 맨 안쪽에는 중앙 통제실로 이어지는 다리가 있었어.",
         "구덩이 위 다리가 끊어졌어! 금 발판에서 에이전트를 출발시켜 5칸 다리를 놓아. "
         "'앞으로 1, 아래에 놓기'를 몇 번 해야 할까? 반복 블록을 써 봐.", 7),
        ("4-2", 27, 18, 12, "긴 다리",
         "통제실의 봉인은 네 연구실의 힘이 모두 모여야 풀려.",
         "이번엔 12칸! 연구소 규칙: 코드 블록은 5개 이하로. 반복 횟수를 잘 세어 봐.", 8),
    ):
        r = Room(rid, 4, start, length, 5, title, story, mission)
        r.piece = piece
        r.shell()
        r.start_pad(2, 0)
        # 구덩이를 감싸는 상자를 먼저 채워 벽 아래로 빠져나가지 못하게 한 뒤 속을 판다
        r.fill_local(r.build, 2, -6, 3 + cells, 6, -3, -1, BASE)
        r.fill_local(r.build, 3, -5, 2 + cells, 5, -2, 0, "air")
        r.fill_local(r.build, 3, -5, 2 + cells, 5, -3, -3, "cobbled_deepslate")
        r.fill_local(r.state, 3, -5, 2 + cells, 5, 0, 0, "air")
        holes = [r.w(b, 0) for b in range(3, 3 + cells)]
        for (hx, hz) in holes:
            r.allow(hx, hz)
        r.holes = holes
        r.solution = [("agent_start",), ("repeat", cells, [("fwd", 1), ("place_down", "oak_planks")])]
        r.finish(keyhole_cond(holes))
        pit1 = r.w(3, -5)
        pit2 = r.w(2 + cells, 5)
        xa, xb = sorted((pit1[0], pit2[0]))
        za, zb = sorted((pit1[1], pit2[1]))
        px, pz = r.pad
        r.tick.add(f"execute as @a[x={xa},y=-4,z={za},dx={xb - xa},dy=3,dz={zb - za}] run tp @s {tp_xyz(px, pz)} {TRACKS[4]['yaw']} 0")
        rooms.append(r)
    return rooms


# ---------------------------------------------------------------- 로비, 공사 중 벽

def build_lobby(f):
    f.comment("로비")
    f.fill(-8, 0, -8, 8, 0, 8, BASE)
    f.fill(-7, 0, -7, 7, 0, 7, FLOOR)
    for (x1, z1, x2, z2) in ((-8, -8, 8, -8), (-8, 8, 8, 8), (-8, -8, -8, 8), (8, -8, 8, 8)):
        f.fill(x1, 1, z1, x2, TOP, z2, WALL)
    ceiling(f, -8, -8, 8, 8)
    guard(f, -8, -8, 8, 8)
    for corner in ((-7, -7), (-7, 7), (7, -7), (7, 7)):
        f.setblock(corner[0], 0, corner[1], KEY_GLOW)
    # 유리 통제실 (잠김)
    f.fill(-2, 0, -2, 2, 0, 2, BASE)
    f.fill(-2, 1, -2, 2, 4, 2, "glass")
    f.fill(-1, 1, -1, 1, 3, 1, "air")
    f.setblock(0, 0, 0, KEY_GLOW)
    for c in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        f.setblock(c[0], 1, c[1], "redstone_lamp")
    for t, info in TRACKS.items():
        # 출구, 아치 색, 바닥 길
        x1, z1 = world_xz(t, 8, -1)
        x2, z2 = world_xz(t, 8, 1)
        f.fill(x1, 1, z1, x2, 3, z2, "air")
        f.fill(x1, 4, z1, x2, 4, z2, info["color"])
        a1 = world_xz(t, 3, 0)
        a2 = world_xz(t, 11, 0)
        # 로비 → 첫 방 복도
        c1 = world_xz(t, 9, -2)
        c2 = world_xz(t, 11, 2)
        f.fill(c1[0], 0, c1[1], c2[0], 0, c2[1], BASE)
        for side in (-2, 2):
            s1 = world_xz(t, 9, side)
            s2 = world_xz(t, 11, side)
            f.fill(s1[0], 1, s1[1], s2[0], TOP, s2[1], WALL)
        k1 = world_xz(t, 9, -2)
        k2 = world_xz(t, 11, 2)
        ceiling(f, k1[0], k1[1], k2[0], k2[1])
        guard(f, min(k1[0], k2[0]), min(k1[1], k2[1]), max(k1[0], k2[0]), max(k1[1], k2[1]))
        c1 = world_xz(t, 9, -1)
        c2 = world_xz(t, 11, 1)
        f.fill(c1[0], 0, c1[1], c2[0], 0, c2[1], FLOOR)
        f.fill(a1[0], 0, a1[1], a2[0], 0, a2[1], info["color"])


def build_construction_wall(f, track, along):
    """다음 방 자리: 노랑·검정 줄무늬 공사 중 벽."""
    x1, z1 = world_xz(track, along, -2)
    x2, z2 = world_xz(track, along, 2)
    f.fill(x1, 0, z1, x2, TOP, z2, WALL)
    f.fill(x1, CEIL, z1, x2, CEIL, z2, CEIL_BLOCK)
    guard(f, min(x1, x2), min(z1, z2), max(x1, x2), max(z1, z2))
    for a in range(-1, 2):
        for y in range(1, 4):
            x, z = world_xz(track, along, a)
            f.setblock(x, y, z, "yellow_wool" if (a + y) % 2 == 0 else "black_wool")


def npc_spots():
    spots = [("코디", 2, 4, "codi_intro")]
    for t, info in TRACKS.items():
        x, z = world_xz(t, 6, 3)
        spots.append((info["npc"], x, z, f"npc_track{t}"))
    return spots


NPC_TEXT = {
    "codi_intro": "삐빅… 경고. 폭스 연구소 지하 1층 봉쇄. 나는 연구소 AI 코디야. 내가 왜 문을 잠갔는지 기억이 안 나. "
                  "내 기억은 조각조각 흩어져 네 연구실 안에 잠겨 있어. 손으로는 열 수 없어. 반드시 코드로 열어야 해!",
    "npc_track1": "나는 좌표 박사! 좌표 탐사대 연구실에서는 에이전트 없이, 숫자만으로 블록을 원하는 자리에 놓는단다.",
    "npc_track2": "에이전트 정비사야. 에이전트 조종단에서는 에이전트에게 순서대로 명령해서 길을 찾게 해.",
    "npc_track3": "부엉… 탐정 부엉이다. 조건 탐정단에서는 '만약 ~라면'으로 진짜와 가짜를 가려내지.",
    "npc_track4": "블록 건축가야! 반복 건축단에서는 같은 일을 몇 번 하는지 세어서 반복 블록으로 짧게 짓는다.",
}


def write_dialogue(bp_dir):
    scenes = []
    for (name, _, _, scene) in npc_spots():
        scenes.append({"scene_tag": scene, "npc_name": name, "text": NPC_TEXT[scene], "buttons": []})
    d = {"format_version": "1.17", "minecraft:npc_dialogue": {"scenes": scenes}}
    os.makedirs(os.path.join(bp_dir, "dialogue"), exist_ok=True)
    with open(os.path.join(bp_dir, "dialogue", "coding_escape.diag.json"), "w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- 시스템 함수

def build_system(rooms):
    tick = fn("sys/tick")
    tick.add("scoreboard objectives add fx dummy")
    tick.add("scoreboard players add built fx 0")
    # 플레이어가 월드에 들어온 뒤에만 짓기 시작한다 (빈 월드에서 미리 지으면 청크가 안 불러와져 실패함)
    tick.add("execute if score built fx matches 0 if entity @a run function sys/boot")
    tick.add("execute if score built fx matches 1 run function sys/play")

    boot = fn("sys/boot")
    boot.add("scoreboard players add boot_t fx 1")
    boot.add("execute if score boot_t fx matches 1 run function sys/areas")
    boot.add("execute if score boot_t fx matches 100 run function setup")

    areas = fn("sys/areas")
    areas.add(f"tickingarea add -12 {GUARD_Y - 2} -12 12 {CEIL + 2} 12 fx_lobby true")
    reach = 75
    for t in TRACKS:
        x1, z1 = world_xz(t, 9, -8)
        x2, z2 = world_xz(t, reach, 8)
        areas.add(f"tickingarea add {min(x1, x2)} {GUARD_Y - 2} {min(z1, z2)} {max(x1, x2)} {CEIL + 2} {max(z1, z2)} fx_track{t} true")

    play = fn("sys/play")
    play.add("gamemode adventure @a[m=!adventure,tag=!teacher]")
    play.add("execute as @a[tag=!fx_intro] run function sys/intro")
    for t in TRACKS:
        play.add(f"tag @a[x=-7,y=-1,z=-7,dx=14,dy=6,dz=14] remove fx_w{t}")
        x1, z1 = world_xz(t, 9, -1)
        x2, z2 = world_xz(t, 11, 1)
        sel = f"x={min(x1, x2)},y=0,z={min(z1, z2)},dx={abs(x2 - x1)},dy=4,dz={abs(z2 - z1)}"
        play.add(f"execute as @a[{sel},tag=!fx_w{t}] run function sys/wing{t}")
        w = fn(f"sys/wing{t}")
        w.add(f"tag @s add fx_w{t}")
        w.add(f"title @s title §e트랙 {t}")
        w.add(f"title @s subtitle {TRACKS[t]['name']} 연구실")
    play.add(f"execute as @a[tag=fx_rs] at @s unless block ~ ~-1 ~ {RESET_PAD} run tag @s remove fx_rs")
    play.add(f"execute as @a[tag=fx_pad] at @s unless block ~ ~-1 ~ {START_PAD} run tag @s remove fx_pad")
    for r in rooms:
        play.add(f"function r/{r.key}/tick")

    intro = fn("sys/intro")
    intro.add("tag @s add fx_intro")
    intro.add("title @s title §c봉쇄 경보")
    intro.add("title @s subtitle 폭스 연구소 지하 1층")
    intro.tellraw("@s", "§b[코디]§r " + NPC_TEXT["codi_intro"])
    intro.tellraw("@s", "§7로비 네 방향의 색깔 길이 네 연구실로 이어져. 방마다 코드로 문을 열면 내 기억 조각을 찾을 수 있어.")
    intro.add("playsound mob.guardian.curse @s")

    setup = fn("setup")
    setup.comment("코딩 탈출 작전 전체 짓기. 다시 실행하면 모든 방이 처음 상태로 돌아간다.")
    for rule in ("dodaylightcycle false", "doweathercycle false", "domobspawning false", "falldamage false",
                 "showcoordinates true", "pvp false", "mobgriefing false", "tntexplodes false",
                 "doimmediaterespawn true", "keepinventory true", "commandblockoutput false", "spawnradius 0"):
        setup.add("gamerule " + rule)
    setup.add("time set noon")
    setup.add("weather clear")
    setup.add(f"setworldspawn {SPAWN[0]} {SPAWN[1]} {SPAWN[2]}")
    setup.add("scoreboard objectives add fx dummy")
    setup.add("scoreboard objectives add trap dummy")
    setup.add("scoreboard objectives add pieces dummy \"코디의 기억 조각\"")
    setup.add("scoreboard players set \"모은 조각\" pieces 0")
    setup.add("scoreboard objectives setdisplay sidebar pieces")
    setup.add("kill @e[type=npc]")
    setup.add("function build/lobby")
    build_lobby(fn("build/lobby"))
    for r in rooms:
        setup.add(f"function r/{r.key}/build")
        setup.add(f"function r/{r.key}/state")
        setup.add(f"scoreboard players set {r.key} fx 0")
        setup.add(f"scoreboard players set {r.key}e fx 0")
    last = {}
    for r in rooms:
        last[r.track] = max(last.get(r.track, 0), r.s + r.L + 4)
    cw = fn("build/walls")
    for t, along in last.items():
        build_construction_wall(cw, t, along)
    setup.add("function build/walls")
    for (name, x, z, scene) in npc_spots():
        setup.add(f"summon npc \"{name}\" {x} 1 {z}")
        setup.add(f"dialogue change @e[type=npc,name=\"{name}\"] {scene}")
    setup.add("function sys/verify")

    # 다 지어졌는지 확인: 로비 중심, 방마다 금 발판과 닫힌 문, 공사 중 벽. 하나라도 없으면 다시 짓는다
    verify = fn("sys/verify")
    verify.add("scoreboard players set ok fx 1")
    checks = [(0, 0, 0, KEY_GLOW)]
    for r in rooms:
        checks.append((r.pad[0], 0, r.pad[1], START_PAD))
        cx, cz = r.w(r.L + 1, r.hw + 1)  # 출구 벽 모서리 꼭대기 (트랙 색)
        checks.append((cx, TOP, cz, TRACKS[r.track]["color"]))
        checks.append((cx, CEIL, cz, CEIL_BLOCK))
    for t, along in last.items():
        x, z = world_xz(t, along, 0)
        checks.append((x, 4, z, WALL))
    for (x, y, z, blk) in checks:
        verify.add(f"execute unless block {x} {y} {z} {blk} run scoreboard players set ok fx 0")
    verify.add("execute if score ok fx matches 1 run function sys/ready")
    verify.add("execute if score ok fx matches 0 run function sys/notready")

    ready = fn("sys/ready")
    ready.add(f"tp @a {tp_xyz(SPAWN[0], SPAWN[2], SPAWN[1])} {SPAWN_YAW} 0")
    ready.add("gamemode adventure @a")
    ready.add("tag @a remove fx_intro")
    ready.add("scoreboard players set built fx 1")
    ready.add("scoreboard players set tries fx 0")
    ready.tellraw("@a", "§a[코딩 탈출 작전] 연구소 준비 완료!")

    notready = fn("sys/notready")
    notready.add("scoreboard players set built fx 0")
    notready.add("scoreboard players set boot_t fx 2")
    notready.add("scoreboard players add tries fx 1")
    notready.tellraw("@a", "§e[코딩 탈출 작전] 연구소를 짓는 중이야. 잠시만 기다려 줘…")
    notready.add("execute if score tries fx matches 6.. run tellraw @a " + json.dumps(
        {"rawtext": [{"text": "§7(오래 걸리면 선생님이 채팅창에 /function setup 을 입력해 주세요.)"}]}, ensure_ascii=False))


# ---------------------------------------------------------------- 파일 쓰기

def nbt_le(root):
    """작은 리틀 엔디언 NBT 작성기 (Bedrock level.dat 용)."""
    def name(n):
        b = n.encode("utf-8")
        return struct.pack("<H", len(b)) + b

    def payload(tag, value):
        if tag == 1:
            return struct.pack("<b", value)
        if tag == 3:
            return struct.pack("<i", value)
        if tag == 4:
            return struct.pack("<q", value)
        if tag == 5:
            return struct.pack("<f", value)
        if tag == 8:
            b = value.encode("utf-8")
            return struct.pack("<H", len(b)) + b
        if tag == 9:
            etag, items = value
            return struct.pack("<bi", etag, len(items)) + b"".join(payload(etag, i) for i in items)
        if tag == 10:
            out = b""
            for k, (t, v) in value.items():
                out += struct.pack("<b", t) + name(k) + payload(t, v)
            return out + b"\x00"
        raise ValueError(tag)

    return struct.pack("<b", 10) + name("") + payload(10, root)


def level_dat():
    layers = json.dumps({
        "biome_id": 1,
        "block_layers": [
            {"block_name": "minecraft:bedrock", "count": 1},
            {"block_name": "minecraft:dirt", "count": 2},
            {"block_name": "minecraft:grass_block", "count": 1},
        ],
        "encoding_version": 6,
        "structure_options": None,
        "world_version": "version.post_1_18",
    })
    B, I, L, F, S = 1, 3, 4, 5, 8
    root = {
        "LevelName": (S, WORLD_NAME),
        "StorageVersion": (I, 10),
        "Generator": (I, 2),
        "FlatWorldLayers": (S, layers),
        "GameType": (I, 2),
        "Difficulty": (I, 0),
        "commandsEnabled": (B, 1),
        "educationFeaturesEnabled": (B, 1),
        "SpawnX": (I, SPAWN[0]), "SpawnY": (I, SPAWN[1]), "SpawnZ": (I, SPAWN[2]),
        "RandomSeed": (L, 20261211),
        "Time": (L, 6000),
        "currentTick": (L, 0),
        "LastPlayed": (L, int(time.time())),
        "spawnMobs": (B, 0),
        "dodaylightcycle": (B, 0),
        "doweathercycle": (B, 0),
        "domobspawning": (B, 0),
        "falldamage": (B, 0),
        "showcoordinates": (B, 1),
        "pvp": (B, 0),
        "mobgriefing": (B, 0),
        "tntexplodes": (B, 0),
        "doimmediaterespawn": (B, 1),
        "keepinventory": (B, 1),
        "commandblockoutput": (B, 0),
        "spawnradius": (I, 0),
        "lastOpenedWithVersion": (9, (I, [1, 21, 0, 0, 0])),
        "MinimumCompatibleClientVersion": (9, (I, [1, 21, 0, 0, 0])),
    }
    body = nbt_le(root)
    return struct.pack("<ii", 10, len(body)) + body


def write_tree():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    bp = os.path.join(OUT, "bp", BP_NAME)
    os.makedirs(os.path.join(bp, "functions"))
    manifest = {
        "format_version": 2,
        "header": {
            "name": "코딩 탈출 작전 v" + VERSION,
            "description": "폭스 AI 연구소 · 코드로 문을 여는 방탈출",
            "uuid": BP_UUID,
            "version": [0, 3, 0],
            "min_engine_version": [1, 20, 0],
        },
        "modules": [{"type": "data", "uuid": BP_MODULE_UUID, "version": [0, 3, 0]}],
    }
    with open(os.path.join(bp, "manifest.json"), "w", encoding="utf-8") as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)
    with open(os.path.join(bp, "functions", "tick.json"), "w", encoding="utf-8") as fp:
        json.dump({"values": ["sys/tick"]}, fp)
    for path, f in FUNCS.items():
        p = os.path.join(bp, "functions", path + ".mcfunction")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fp:
            fp.write("\n".join(f.lines) + "\n")
    write_dialogue(bp)

    world = os.path.join(OUT, "world")
    os.makedirs(os.path.join(world, "behavior_packs"))
    shutil.copytree(bp, os.path.join(world, "behavior_packs", BP_NAME))
    with open(os.path.join(world, "level.dat"), "wb") as fp:
        fp.write(level_dat())
    with open(os.path.join(world, "levelname.txt"), "w", encoding="utf-8") as fp:
        fp.write(WORLD_NAME)
    with open(os.path.join(world, "world_behavior_packs.json"), "w", encoding="utf-8") as fp:
        json.dump([{"pack_id": BP_UUID, "version": [0, 3, 0]}], fp, indent=2)
    return bp, world


def zip_dir(src, dest):
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(src):
            for name in files:
                full = os.path.join(base, name)
                z.write(full, os.path.relpath(full, src))


def main():
    FUNCS.clear()
    SETUP_ROOMS.clear()
    rooms = build_rooms()
    build_system(rooms)
    bp, world = write_tree()
    os.makedirs(DIST, exist_ok=True)
    mcworld = os.path.join(DIST, f"코딩탈출작전_v{VERSION}.mcworld")
    mcpack = os.path.join(DIST, f"코딩탈출작전_명령어팩_v{VERSION}.mcpack")
    zip_dir(world, mcworld)
    zip_dir(bp, mcpack)
    return rooms, bp, world, mcworld, mcpack


if __name__ == "__main__":
    rooms, bp, world, mcworld, mcpack = main()
    n = sum(len(f.lines) for f in FUNCS.values())
    print(f"방 {len(rooms)}개, 함수 {len(FUNCS)}개, 명령 {n}줄")
    print(mcworld)
    print(mcpack)
