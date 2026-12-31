# 두 월드(훈련소·최종 탈출)가 함께 쓰는 생성 엔진: 함수 모음, 방 틀, 정답 시뮬레이션, 시스템 뼈대, 월드 파일 쓰기
import json
import os
import shutil
import struct
import time
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
TOP = 6  # 벽 꼭대기 (실내 높이 6칸)
CEIL = 7  # 천장
GUARD_Y = -6  # 거부(deny)·허용(allow) 블록 층
YAW = {(0, -1): 180, (1, 0): -90, (0, 1): 0, (-1, 0): 90}


class Style:
    """월드의 재료. 훈련소는 밝게, 최종 탈출은 어둡게."""

    def __init__(self, floor, base, wall, ceil, ceil_light, cover):
        self.floor, self.base, self.wall, self.ceil, self.ceil_light, self.cover = floor, base, wall, ceil, ceil_light, cover
        self.door = "iron_bars"
        self.key_glow = "sea_lantern"
        self.pad = "gold_block"
        self.reset_pad = "crying_obsidian"
        self.gate = "red_stained_glass"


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


class Build:
    """지금 만들고 있는 월드 하나의 상태."""

    def __init__(self, name, tracks, style):
        self.name, self.tracks, self.style = name, tracks, style
        self.funcs = {}
        self.rooms = []
        self.palette = {}  # 지금 짓는 방의 색(벽 wall, 띠 band). 비어 있으면 Style 벽과 트랙 색
        self.roots = []  # tick.json에 더 올릴 틱 함수(꾸미기처럼 실패해도 본 월드와 상관없는 것)


W = None


def begin(name, tracks, style):
    global W
    W = Build(name, tracks, style)
    return W


def fn(path):
    if path not in W.funcs:
        W.funcs[path] = Fn(path)
    return W.funcs[path]


def world_xz(track, along, across):
    t = W.tracks[track]
    dx, dz = t["d"]
    ox, oz = t.get("origin", (0, 0))
    rx, rz = -dz, dx
    return ox + along * dx + across * rx, oz + along * dz + across * rz


def vec(track, db, da):
    """지역 방향(앞 db, 오른쪽 da)을 월드 x, z 칸 수로."""
    dx, dz = W.tracks[track]["d"]
    return db * dx - da * dz, db * dz + da * dx


def turn_right(v):
    return (-v[1], v[0])


def turn_left(v):
    return (v[1], -v[0])


def rel(dx, dy, dz):
    """아이에게 보여 줄 상대 좌표 글."""
    return f"(~{dx}, ~{dy}, ~{dz})"


def tp_xyz(x, z, y=1):
    """블록 (x, z)의 한가운데 좌표. 음수 좌표도 x+0.5가 맞다."""
    return f"{x + 0.5} {y} {z + 0.5}"


def box_sel(x1, y1, z1, x2, y2, z2):
    xa, xb = sorted((x1, x2))
    ya, yb = sorted((y1, y2))
    za, zb = sorted((z1, z2))
    return f"x={xa},y={ya},z={za},dx={xb - xa},dy={yb - ya},dz={zb - za}"


def ceiling(f, x1, z1, x2, z2):
    s = W.style
    xa, xb = sorted((x1, x2))
    za, zb = sorted((z1, z2))
    f.fill(xa, CEIL, za, xb, CEIL, zb, s.ceil)
    if s.ceil_light:
        for x in range(xa + 1, xb):
            for z in range(za + 1, zb):
                if x % 3 == 0 and z % 3 == 0:
                    f.setblock(x, CEIL, z, s.key_glow)


def guard(f, x1, z1, x2, z2):
    """GUARD_Y 층에 거부 블록을 깔아 그 위 모든 칸을 보호한다."""
    xa, xb = sorted((x1, x2))
    za, zb = sorted((z1, z2))
    f.fill(xa, GUARD_Y, za, xb, GUARD_Y, zb, "deny")


# ---------------------------------------------------------------- 정답 시뮬레이션

def trace(ops, pad, facing, get=None, put=None):
    """정답 동작을 따라간다. get이 없으면 충돌 검사 없이 지나간 자리와 놓은 자리만 계산한다(방 생성용).
    돌려주는 값: visited(에이전트가 지나간 칸), placed[(x, y, z, 블록)]."""
    st = {"agent": None, "face": facing, "player": (pad[0], 1, pad[1])}
    visited, placed = [], []

    def blk(x, y, z):
        return get(x, y, z) if get else "air"

    def place(x, y, z, b, need_air):
        if get and need_air:
            assert get(x, y, z) == "air", f"놓을 자리가 비어 있지 않음 {(x, y, z)}"
        if put:
            put(x, y, z, b)
        placed.append((x, y, z, b))

    def move_agent(nx, ny, nz):
        if get:
            assert get(nx, ny, nz) == "air", f"에이전트가 막힘 {(nx, ny, nz)}"
        st["agent"] = (nx, ny, nz)
        visited.append(st["agent"])

    def ahead():
        x, y, z = st["agent"]
        dx, dz = st["face"]
        return x + dx, y, z + dz

    def run(seq):
        for op in seq:
            k = op[0]
            if k == "agent_start":
                st["agent"] = (pad[0], 1, pad[1])
                st["face"] = op[1] if len(op) > 1 else facing
                visited.append(st["agent"])
            elif k == "fwd":
                for _ in range(op[1]):
                    move_agent(*ahead())
            elif k == "right":
                st["face"] = turn_right(st["face"])
            elif k == "left":
                st["face"] = turn_left(st["face"])
            elif k in ("up", "down"):
                for _ in range(op[1]):
                    x, y, z = st["agent"]
                    move_agent(x, y + (1 if k == "up" else -1), z)
            elif k == "place_down":
                x, y, z = st["agent"]
                place(x, y - 1, z, op[1], True)
            elif k == "follow":  # 만약 앞이 막혔으면 오른쪽 회전, 아니면 앞으로
                for _ in range(op[1]):
                    if blk(*ahead()) != "air":
                        st["face"] = turn_right(st["face"])
                    else:
                        move_agent(*ahead())
            elif k == "wallfollow":  # 앞이 막혔으면: 왼쪽도 막혔으면 오른쪽, 아니면 왼쪽. 안 막혔으면 앞으로
                for _ in range(op[1]):
                    if blk(*ahead()) != "air":
                        x, y, z = st["agent"]
                        lx, lz = turn_left(st["face"])
                        if blk(x + lx, y, z + lz) != "air":
                            st["face"] = turn_right(st["face"])
                        else:
                            st["face"] = turn_left(st["face"])
                    else:
                        move_agent(*ahead())
            elif k == "colorwalk":  # 앞으로 1, 아래가 빨강이면 왼쪽, 파랑이면 오른쪽
                for _ in range(op[1]):
                    move_agent(*ahead())
                    x, y, z = st["agent"]
                    below = blk(x, y - 1, z)
                    if below == "red_wool":
                        st["face"] = turn_left(st["face"])
                    elif below == "blue_wool":
                        st["face"] = turn_right(st["face"])
            elif k == "p_tp":
                x, y, z = st["player"]
                n = (x + op[1], y + op[2], z + op[3])
                if get:
                    assert get(*n) == "air" and get(n[0], n[1] + 1, n[2]) == "air", f"순간이동한 자리가 막힘 {n}"
                st["player"] = n
            elif k == "p_place":
                x, y, z = st["player"]
                place(x + op[1], y + op[2], z + op[3], op[4], False)
            elif k == "p_abs":
                place(op[1], op[2], op[3], op[4], False)
            elif k == "p_if":
                x, y, z = st["player"]
                if all(blk(x + dx, y + dy, z + dz) == b for (dx, dy, dz, b) in op[1]):
                    run(op[2])
            elif k == "repeat":
                for _ in range(op[1]):
                    run(op[2])
            else:
                raise ValueError(op)

    run(ops)
    return visited, placed


# ---------------------------------------------------------------- 방

class Room:
    """트랙 위의 방 하나. along(b)/across(a) 지역 좌표를 월드 좌표로 바꿔 짓는다."""

    def __init__(self, rid, track, start, length, half, title, mission, answer, stars=1):
        self.rid, self.track, self.s, self.L, self.hw = rid, track, start, length, half
        self.key = "r" + rid.replace("-", "").lower()
        self.label = rid  # 아이에게 보이는 방 이름(훈련소는 'n번 방')
        self.subtitle = title  # 방에 들어갈 때 큰 제목 아래 글
        self.wall = W.palette.get("wall", W.style.wall)
        self.band = W.palette.get("band", W.tracks[track]["color"])
        self.title, self.mission, self.answer, self.stars = title, mission, answer, stars
        self.build = fn(f"r/{self.key}/build")
        self.state = fn(f"r/{self.key}/state")
        self.tick = fn(f"r/{self.key}/tick")
        self.facing = W.tracks[track]["d"]
        self.pad = None
        self.allowed = set()
        self.open_parts = []
        self.wrong_parts = []
        self.solutions = []
        self.wrong_solutions = []
        self.open_extra = []
        self.enter_extra = []
        self.tick_extra = []
        self.open_subtitle = "다음 문이 열렸어"
        self.player_goal = None
        self.guide = None  # 코드 빌더 가이드 주소(있으면 build_guides가 연결)
        self.hint_guide = None  # 힌트판 주소(강사가 guide/hint로 연다)
        self.goal = None  # 화면 아래(액션바)에 띄울 목표 한 줄
        self.interior = {self.w(b, a) for b in range(1, length + 1) for a in range(-half, half + 1)}
        self.local = {self.w(b, a): (b, a) for b in range(0, length + 2) for a in range(-half - 1, half + 2)}
        self.reset_xz = self.w(1, half)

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
        return box_sel(x1, y1, z1, x2, y2, z2)

    def shell(self):
        """바닥, 벽, 천장, 입구, 다시 하기 발판, 다음 복도, 출구 문."""
        s = W.style
        f, hw, L = self.build, self.hw, self.L
        color = self.band
        f.comment(f"방 {self.rid} 바닥과 벽")
        self.fill_local(f, 0, -(hw + 1), L + 1, hw + 1, 0, 0, s.base)
        self.fill_local(f, 1, -hw, L, hw, 0, 0, s.floor)
        for side in (-(hw + 1), hw + 1):
            self.fill_local(f, 0, side, L + 1, side, 1, TOP, self.wall)
            self.fill_local(f, 0, side, L + 1, side, TOP, TOP, color)
        for b in (0, L + 1):
            self.fill_local(f, b, -(hw + 1), b, hw + 1, 1, TOP, self.wall)
            self.fill_local(f, b, -(hw + 1), b, hw + 1, TOP, TOP, color)
        x1, z1 = self.w(0, -(hw + 1))
        x2, z2 = self.w(L + 1, hw + 1)
        ceiling(f, x1, z1, x2, z2)
        guard(f, x1, z1, x2, z2)
        self.fill_local(f, 0, -1, 0, 1, 1, 3, "air")  # 입구
        self.set_local(f, 1, hw, 0, s.reset_pad)
        # 다음 복도
        self.fill_local(f, L + 2, -2, L + 3, 2, 0, 0, s.base)
        self.fill_local(f, L + 2, -1, L + 3, 1, 0, 0, s.floor)
        for side in (-2, 2):
            self.fill_local(f, L + 2, side, L + 3, side, 1, TOP, self.wall)
        x1, z1 = self.w(L + 2, -2)
        x2, z2 = self.w(L + 3, 2)
        ceiling(f, x1, z1, x2, z2)
        guard(f, x1, z1, x2, z2)
        self.fill_local(self.state, L + 1, -1, L + 1, 1, 1, 3, s.door)

    def check_inside(self, x, z, what):
        assert (x, z) in self.interior, f"{self.rid}: {what} 칸이 방 밖 ({x},{z})"
        assert (x, z) != self.reset_xz, f"{self.rid}: {what} 칸이 다시 하기 발판과 겹침"
        b, _ = self.local[(x, z)]
        assert b >= 2, f"{self.rid}: {what} 칸이 입구 줄을 막음"

    def allow(self, x, z):
        self.build.setblock(x, GUARD_Y, z, "allow")
        self.allowed.add((x, z))

    def keyhole_xz(self, x, z, glow=True):
        """바닥에 판 열쇠 구멍. 아래에 빛나는 블록, 기둥은 허용 블록."""
        self.check_inside(x, z, "열쇠 구멍")
        if glow:
            self.build.setblock(x, -1, z, W.style.key_glow)
        self.allow(x, z)
        self.state.setblock(x, 0, z, "air")
        return (x, z)

    def set_pad(self, b, a, facing=None):
        x, z = self.w(b, a)
        return self.set_pad_xz(x, z, facing)

    def set_pad_xz(self, x, z, facing=None):
        self.check_inside(x, z, "출발 발판")
        self.build.setblock(x, 0, z, W.style.pad)
        self.pad = (x, z)
        if facing:
            self.facing = facing
        return (x, z)

    def pit(self, b1, b2):
        """방 폭 전체를 가로지르는 구덩이. 감싸는 상자를 먼저 채워 벽 아래로 새지 않게 한 뒤 속을 판다."""
        hw = self.hw
        self.fill_local(self.build, b1 - 1, -(hw + 1), b2 + 1, hw + 1, -3, -1, W.style.base)
        self.fill_local(self.build, b1, -hw, b2, hw, -2, 0, "air")
        self.fill_local(self.build, b1, -hw, b2, hw, -3, -3, "cobbled_deepslate")
        x1, z1 = self.w(b1, -hw)
        x2, z2 = self.w(b2, hw)
        px, pz = self.pad
        yaw = YAW[self.facing]
        self.tick_extra.append(f"execute as @a[{box_sel(x1, -4, z1, x2, -1, z2)}] run tp @s {tp_xyz(px, pz)} {yaw} 0")
        self.pit_cells = {self.w(b, a) for b in range(b1, b2 + 1) for a in range(-hw, hw + 1)}

    def finish(self):
        s = W.style
        k, vol = self.key, self.volume()
        yaw = YAW[self.facing]
        px, pz = self.pad
        enter, reset, opn, mission = (fn(f"r/{k}/{n}") for n in ("enter", "reset", "open", "mission"))
        mission.tellraw("@s", f"§6[{self.label} {self.title}]§r " + self.mission)

        enter.add(f"title @s title §e{self.label} {'★' * self.stars}")
        enter.add(f"title @s subtitle {self.subtitle}")
        if self.guide:
            # 미션 글은 코드 빌더 가이드 첫 화면에 있다. 채팅은 한 줄만(강사가 sys/chat_on 하면 미션 전체도)
            enter.tellraw("@s", f"§6[{self.label} {self.title}]§r 미션은 코드 빌더 가이드에 있어. 닫았으면 C 키!")
            enter.add(f"execute if score chatmission fx matches 1 run function r/{k}/mission")
        else:
            enter.add(f"function r/{k}/mission")
            enter.tellraw("@s", "§7(막히면 입구 옆 우는 흑요석 발판을 밟아 방을 처음 상태로 되돌릴 수 있어.)")
        for line in self.enter_extra:
            enter.add(line)

        reset.add("tag @s add fx_rs")
        reset.add(f"function r/{k}/state")
        reset.add(f"scoreboard players set {k} fx 0")
        reset.tellraw(f"@a[{vol}]", f"§7{self.label}을(를) 처음 상태로 되돌렸어.")
        if self.guide:
            reset.add(f"execute if score chatmission fx matches 1 run function r/{k}/mission")
        else:
            reset.add(f"function r/{k}/mission")

        opn.add(f"scoreboard players set {k} fx 1")
        x1, z1 = self.w(self.L + 1, -1)
        x2, z2 = self.w(self.L + 1, 1)
        opn.fill(x1, 1, z1, x2, 3, z2, "air")
        opn.add(f"title @a[{vol}] title §a문이 열렸다!")
        opn.add(f"title @a[{vol}] subtitle {self.open_subtitle}")
        opn.add(f"playsound random.levelup @a[{vol}]")
        for line in self.open_extra:
            opn.add(line)

        t = self.tick
        t.add(f"execute as @a[{vol},tag=!fx_in_{k}] run function r/{k}/enter")
        t.add(f"tag @a[{vol}] add fx_in_{k}")
        # 다시 하기 발판은 아직 안 푼 방에서만 움직인다(푼 방을 실수로 다시 잠가 친구를 가두지 않게)
        t.add(f"execute if score {k} fx matches 0 as @a[{vol},tag=!fx_rs] at @s if block ~ ~-1 ~ {s.reset_pad} run function r/{k}/reset")
        t.add(f"execute as @a[{vol},tag=!fx_pad] at @s if block ~ ~-1 ~ {s.pad} run tp @s {tp_xyz(px, pz)} {yaw} 0")
        t.add(f"execute as @a[{vol}] at @s if block ~ ~-1 ~ {s.pad} run tag @s add fx_pad")
        assert self.open_parts, f"{self.rid}: 열림 조건이 없음"
        self.open_cond = " ".join(self.open_parts)
        # 틀림 검사를 열림 검사보다 먼저 한다: '모든 칸에 다 놓기'처럼 정답 칸과 가짜 칸이 함께 찬 경우 열리지 않고 처음으로
        if self.wrong_parts:
            wrong = fn(f"r/{k}/wrong")
            wrong.tellraw(f"@a[{vol}]", "§c삐빅! 틀린 자리에 놓였어. 방을 처음 상태로 되돌릴게. 코드를 고쳐서 다시 해 봐!")
            wrong.add(f"playsound note.bass @a[{vol}]")
            wrong.add(f"function r/{k}/state")
            for wc in self.wrong_parts:
                t.add(f"execute if score {k} fx matches 0 {wc} run function r/{k}/wrong")
        t.add(f"execute if score {k} fx matches 0 {self.open_cond} run function r/{k}/open")
        for line in self.tick_extra:
            t.add(line)
        W.rooms.append(self)


def lay_grid(f, ox, oz, xr, zr):
    """좌표 격자. 금 = (0, 0), 노랑 = +가로(x), 주황 = -가로, 하늘색 = +세로(z), 분홍 = -세로."""
    for gx in range(xr[0], xr[1] + 1):
        for gz in range(zr[0], zr[1] + 1):
            if gx == 0 and gz == 0:
                continue
            if gz == 0:
                b = "yellow_wool" if gx > 0 else "orange_wool"
            elif gx == 0:
                b = "light_blue_wool" if gz > 0 else "pink_wool"
            else:
                b = "white_wool" if (gx + gz) % 2 == 0 else "light_gray_wool"
            f.setblock(ox + gx, 0, oz + gz, b)


def grid_room(rid, track, start, title, mission, answer, stars, targets, origin=(10, -4), xr=(0, 4), zr=(0, 4),
              decoys=(), grid=True, minimap=None, chamber=False, length=11, half=5):
    """좌표 방: 아이가 금 발판에 서서 '블록 놓기 (~x, ~y, ~z)'로 놓는다.
    targets = (x, y, z, 방식): hole(바닥 구멍), hidden(바닥 칸을 레드스톤 블록으로 바꾸기), float(공중 칸)."""
    r = Room(rid, track, start, length, half, title, mission, answer, stars)
    r.shell()
    ox, oz = r.w(*origin)
    if grid:
        for gx in range(xr[0], xr[1] + 1):
            for gz in range(zr[0], zr[1] + 1):
                r.check_inside(ox + gx, oz + gz, "격자")
        lay_grid(r.build, ox, oz, xr, zr)
        if any(m == "hidden" for (*_, m) in targets) or decoys:
            lay_grid(r.state, ox, oz, xr, zr)
    r.set_pad_xz(ox, oz)
    sol = []
    for (dx, dy, dz, mode) in targets:
        x, y, z = ox + dx, 1 + dy, oz + dz
        if mode == "hole":
            assert dy == -1
            r.keyhole_xz(x, z)
            r.open_parts.append(f"unless block {x} 0 {z} air")
        elif mode == "hidden":
            assert dy == -1
            r.check_inside(x, z, "숨은 열쇠")
            r.open_parts.append(f"if block {x} 0 {z} redstone_block")
        elif mode == "float":
            assert dy >= 1
            r.check_inside(x, z, "공중 열쇠")
            r.build.setblock(x, y - 1, z, W.style.key_glow)
            r.state.setblock(x, y, z, "air")
            r.allow(x, z)
            r.open_parts.append(f"unless block {x} {y} {z} air")
        else:
            raise ValueError(mode)
        sol.append(("p_place", dx, dy, dz, "redstone_block"))
        if chamber:
            for cx in range(x - 1, x + 2):
                for cz in range(z - 1, z + 2):
                    if (cx, cz) != (x, z):
                        r.check_inside(cx, cz, "유리방")
                        r.build.fill(cx, 1, cz, cx, 3, cz, "glass")
            r.build.fill(x - 1, 4, z - 1, x + 1, 4, z + 1, "glass")
    for (dx, dz) in decoys:
        r.wrong_parts.append(f"if block {ox + dx} 0 {oz + dz} redstone_block")
    if minimap:
        mx, mz = r.w(*minimap)
        hidden = {(dx, dz) for (dx, dy, dz, m) in targets}
        for gx in range(xr[0], xr[1] + 1):
            for gz in range(zr[0], zr[1] + 1):
                r.check_inside(mx + gx, mz + gz, "지도")
                if (gx, gz) == (0, 0):
                    b = "glowstone"
                elif (gx, gz) in hidden:
                    b = "red_wool"
                elif (gx, gz) in set(decoys):
                    b = "black_wool"
                else:
                    b = "white_wool"
                r.build.setblock(mx + gx, 0, mz + gz, b)
    r.solutions.append(sol)
    return r


def agent_room(rid, track, start, title, mission, answer, stars, gen, pad=(2, 0), facing_local=(1, 0),
               kind="path", palette=None, pit=None, islands=(), extra=(), turn_colors=(), alt=(), decoys=(), branches=(),
               length=11, half=5):
    """에이전트 방: 정답 동작(gen)을 따라가며 길·담·열쇠 구멍을 만든다.
    kind: path(초록 길 + 낮은 담), holes(구멍만), pit(구덩이 위 다리), build(바닥 위로 쌓기).
    branches: 막다른 갈림길 동작 목록. 길은 같이 깔리고, 끝의 열쇠 구멍은 가짜(놓으면 처음부터)."""
    r = Room(rid, track, start, length, half, title, mission, answer, stars)
    r.shell()
    facing = vec(track, *facing_local)
    px, pz = r.set_pad(*pad, facing=facing)
    if pit:
        r.pit(*pit)
        for (b, a) in islands:
            r.set_local(r.build, b, a, 0, W.style.floor)
    visited, placed = trace([("agent_start",)] + gen, (px, pz), facing)
    lane = {(x, z) for (x, y, z) in visited}
    holes = {(x, z) for (x, y, z, b) in placed if y == 0}
    fakes = set()
    for br in branches:
        bv, bp = trace([("agent_start",)] + br, (px, pz), facing)
        lane |= {(x, z) for (x, y, z) in bv}
        fakes |= {(x, z) for (x, y, z, b) in bp if y == 0}
    assert not (fakes & holes), f"{rid}: 갈림길 끝이 진짜 열쇠 구멍과 겹침"
    holes |= fakes
    colored = {}
    for (b, a, c) in turn_colors:
        colored[r.w(b, a)] = c
    for (b, a, y, blk) in extra:
        r.set_local(r.build, b, a, y, blk)
    if kind == "path":
        for (x, z) in lane:
            r.check_inside(x, z, "길")
            if (x, z) == (px, pz) or (x, z) in holes:
                continue
            r.build.setblock(x, 0, z, colored.get((x, z), "lime_wool"))
        hedges = set()
        for (x, z) in lane:
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    n = (x + dx, z + dz)
                    if n in lane or n not in r.interior or n == r.reset_xz or r.local[n][0] <= 1:
                        continue
                    hedges.add(n)
        for (x, z) in sorted(hedges):
            r.build.setblock(x, 1, z, W.style.base)
        r.hedges = hedges
    for (x, y, z, blk) in placed:
        if y == 0:
            if pit:
                assert (x, z) in r.pit_cells, f"{rid}: 다리 칸이 구덩이 밖"
                r.allow(x, z)
                r.state.setblock(x, 0, z, "air")
            else:
                r.keyhole_xz(x, z)
        else:
            r.check_inside(x, z, "쌓기")
            r.allow(x, z)
            r.state.setblock(x, y, z, "air")
        r.open_parts.append(f"if block {x} {y} {z} {blk}" if palette else f"unless block {x} {y} {z} air")
        for p in (palette or ()):
            if p != blk:
                r.wrong_parts.append(f"if block {x} {y} {z} {p}")
    for (x, z) in [r.w(b, a) for (b, a) in decoys] + sorted(fakes):
        r.keyhole_xz(x, z)
        r.wrong_parts.append(f"unless block {x} 0 {z} air")
    r.placed = placed
    r.solutions.append([("agent_start",)] + gen)
    for a in alt:
        r.solutions.append([("agent_start",)] + a)
    return r


def tp_room(rid, track, start, title, mission, answer, stars, pad, cells, solution, palette=("redstone_block",),
            cover=None, length=11, half=5, wrong_solutions=()):
    """순간이동 방: 아이가 플레이어를 순간이동하며 '블록 테스트'로 숨은 표시를 살피고 바닥 칸을 바꾼다.
    cells = (b, a, {y: 숨은 블록}, 바꿀 블록 또는 None)."""
    r = Room(rid, track, start, length, half, title, mission, answer, stars)
    r.shell()
    r.set_pad(*pad)
    cover = cover or W.style.cover
    r.cells = []
    for (b, a, marks, expect) in cells:
        x, z = r.w(b, a)
        r.check_inside(x, z, "후보")
        r.build.setblock(x, 0, z, cover)
        r.state.setblock(x, 0, z, cover)
        for y, blk in marks.items():
            assert y < 0
            r.build.setblock(x, y, z, blk)
        if expect:
            r.open_parts.append(f"if block {x} 0 {z} {expect}")
        for p in palette:
            if p != expect:
                r.wrong_parts.append(f"if block {x} 0 {z} {p}")
        r.cells.append((x, z, expect))
    r.solutions.append(solution)
    r.wrong_solutions.extend(wrong_solutions)
    return r


def chain_rooms(track, first, specs):
    """방들을 복도로 잇는다. specs = [(만드는 함수, 길이, 인자 dict)]. 방 시작 위치를 차례로 계산한다."""
    rooms, s = [], first
    for make, kw in specs:
        r = make(start=s, **kw)
        rooms.append(r)
        s = r.s + r.L + 4
    return rooms, s


# ---------------------------------------------------------------- 시스템 뼈대

def build_system(cfg):
    """자동 건설(플레이어 입장 후 짓고, 확인하고, 안 되면 다시), 매 틱 놀이 함수, setup, 확인 함수."""
    rooms = W.rooms
    s = W.style
    tick = fn("sys/tick")
    tick.add("scoreboard objectives add fx dummy")
    tick.add("scoreboard players add built fx 0")
    tick.add("execute if score built fx matches 0 if entity @a run function sys/boot")
    tick.add("execute if score built fx matches 1 run function sys/play")

    boot = fn("sys/boot")
    boot.add("scoreboard players add boot_t fx 1")
    boot.add("execute if score boot_t fx matches 1 run function sys/areas")
    boot.add("execute if score boot_t fx matches 100 run function setup")

    areas = fn("sys/areas")
    areas.add("gamerule functioncommandlimit 100000")
    for (name, x1, z1, x2, z2) in cfg["areas"]:
        areas.add(f"tickingarea add {min(x1, x2)} {GUARD_Y - 2} {min(z1, z2)} {max(x1, x2)} {CEIL + 2} {max(z1, z2)} {name} true")

    play = fn("sys/play")
    play.add("gamemode adventure @a[m=!adventure,tag=!teacher]")
    play.add("execute as @a[tag=!fx_intro] run function sys/intro")
    play.add(f"execute as @a[tag=fx_rs] at @s unless block ~ ~-1 ~ {s.reset_pad} run tag @s remove fx_rs")
    play.add(f"execute as @a[tag=fx_pad] at @s unless block ~ ~-1 ~ {s.pad} run tag @s remove fx_pad")
    for line in cfg.get("play", []):
        play.add(line)
    for r in rooms:
        play.add(f"function r/{r.key}/tick")
    if any(r.goal for r in rooms):
        # 목표 한 줄: 2초마다 아직 안 푼 방 안의 아이에게 액션바(화면 아래)로 다시 띄운다
        play.add("scoreboard players add goal_t fx 1")
        play.add("execute if score goal_t fx matches 40.. run function sys/goals")
        goals = fn("sys/goals")
        goals.add("scoreboard players set goal_t fx 0")
        for r in rooms:
            if not r.goal:
                continue
            run, goal = f"execute if score {r.key} fx matches 0 run title", f"§e{r.label} 목표§r {r.goal}"
            if cfg.get("pad_hint") and not r.player_goal:
                # 금 발판 위면 목표, 발판 밖이면 '발판에 서기' 안내(fx_pad는 이 함수보다 먼저 방 틱이 붙인다)
                goals.add(f"{run} @a[{r.volume()},tag=fx_pad] actionbar {goal}")
                goals.add(f"{run} @a[{r.volume()},tag=!fx_pad] actionbar {cfg['pad_hint']}")
            else:
                goals.add(f"{run} @a[{r.volume()}] actionbar {goal}")
    if any(r.guide for r in rooms):
        # 인터넷이 막혀 가이드가 안 열리는 날: 강사가 켜면 방에 들어갈 때 미션 전체를 채팅에도 보여 준다
        on, off = fn("sys/chat_on"), fn("sys/chat_off")
        on.add("scoreboard players set chatmission fx 1")
        on.tellraw("@s", "§7채팅 미션 켬: 방에 들어가거나 다시 하기 발판을 밟으면 미션 전체가 채팅에도 나와.")
        off.add("scoreboard players set chatmission fx 0")
        off.tellraw("@s", "§7채팅 미션 끔: 미션은 코드 빌더 가이드에서 봐.")

    intro = fn("sys/intro")
    intro.add("tag @s add fx_intro")
    intro.add(f"title @s title {cfg['intro_title']}")
    intro.add(f"title @s subtitle {cfg['intro_subtitle']}")
    for text in cfg["intro_lines"]:
        intro.tellraw("@s", text)
    intro.add(f"playsound {cfg.get('intro_sound', 'random.levelup')} @s")

    setup = fn("setup")
    setup.comment(f"{W.name} 전체 짓기. 다시 실행하면 모든 방과 기록이 처음 상태로 돌아간다.")
    for rule in ("dodaylightcycle false", "doweathercycle false", "domobspawning false", "falldamage false",
                 "showcoordinates true", "pvp false", "mobgriefing false", "tntexplodes false",
                 "doimmediaterespawn true", "keepinventory true", "commandblockoutput false", "spawnradius 0"):
        setup.add("gamerule " + rule)
    setup.add(f"time set {cfg.get('time', 'noon')}")
    setup.add("weather clear")
    sx, sy, sz = cfg["spawn"]
    setup.add(f"setworldspawn {sx} {sy} {sz}")
    setup.add("scoreboard objectives add fx dummy")
    setup.add("scoreboard objectives add trap dummy")
    setup.add("scoreboard players add chatmission fx 0")
    for line in cfg.get("setup_scores", []):
        setup.add(line)
    setup.add("kill @e[type=npc]")
    for name in cfg["builds"]:
        setup.add(f"function {name}")
    for r in rooms:
        setup.add(f"function r/{r.key}/build")
        setup.add(f"function r/{r.key}/state")
        setup.add(f"scoreboard players set {r.key} fx 0")
    for line in cfg.get("setup_after", []):
        setup.add(line)
    for (name, x, z, scene) in cfg["npcs"]:
        setup.add(f"summon npc \"{name}\" {x} 1 {z}")
        setup.add(f"dialogue change @e[type=npc,name=\"{name}\"] {scene}")
    setup.add("function sys/verify")

    verify = fn("sys/verify")
    verify.add("scoreboard players set ok fx 1")
    checks = list(cfg.get("checks", []))
    for r in rooms:
        checks.append((r.pad[0], 0, r.pad[1], s.pad))
        cx, cz = r.w(r.L + 1, r.hw + 1)
        checks.append((cx, TOP, cz, r.band))
        checks.append((cx, CEIL, cz, s.ceil))
    for (x, y, z, blk) in checks:
        verify.add(f"execute unless block {x} {y} {z} {blk} run scoreboard players set ok fx 0")
    verify.add("execute if score ok fx matches 1 run function sys/ready")
    verify.add("execute if score ok fx matches 0 run function sys/notready")

    ready = fn("sys/ready")
    ready.add(f"tp @a {tp_xyz(sx, sz, sy)} {cfg['spawn_yaw']} 0")
    ready.add("gamemode adventure @a")
    ready.add("tag @a remove fx_intro")
    ready.add("scoreboard players set built fx 1")
    ready.add("scoreboard players set tries fx 0")
    ready.tellraw("@a", f"§a[{W.name}] 준비 완료!")

    notready = fn("sys/notready")
    notready.add("scoreboard players set built fx 0")
    notready.add("scoreboard players set boot_t fx 2")
    notready.add("scoreboard players add tries fx 1")
    notready.tellraw("@a", f"§e[{W.name}] 짓는 중이야. 잠시만 기다려 줘…")
    notready.add("execute if score tries fx matches 6.. run tellraw @a " + json.dumps(
        {"rawtext": [{"text": "§7(오래 걸리면 선생님이 채팅창에 /function setup 을 입력해 주세요.)"}]}, ensure_ascii=False))


def build_guides(rooms):
    """코드 빌더 가이드: 가이드가 있는 방에 처음 들어온 아이에게 그 방 튜토리얼을 연다.
    codebuilder 명령은 따로 등록하는 틱 함수(sys/guide_tick)와 guide/*에만 둔다.
    게임이 이 명령을 모르면 이 함수들만 안 불러와지고, sys/tick에서 이어지는 본 월드는 그대로 돈다."""
    gt = fn("sys/guide_tick")
    gt.comment("가이드 방마다 아이당 한 번만 연다(복도를 오가다 튜토리얼이 처음으로 돌아가지 않게)")
    again = fn("guide/again")
    again.comment("강사용: 내 가이드 기록을 지워, 가이드 방에 다시 들어가면 다시 열리게 한다")
    for r in rooms:
        if not r.guide:
            continue
        k = r.key
        g = fn(f"guide/{k}")
        g.add(f"tag @s add fx_g_{k}")
        # true = 코드 빌더를 바로 띄운다(공식 월드가 과제 시작 때 쓰는 값). false는 주소만 바꾼다
        g.add(f"codebuilder navigate @s true {r.guide}")
        gt.add(f"execute if score built fx matches 1 as @a[{r.volume()},tag=!fx_g_{k}] run function guide/{k}")
        again.add(f"tag @s remove fx_g_{k}")
    again.tellraw("@s", "§7가이드 기록을 지웠어. 가이드 방에 다시 들어가면 가이드가 열려.")
    hinted = [r for r in rooms if r.guide and r.hint_guide]
    if not hinted:
        return
    hint = fn("guide/hint")
    hint.comment("강사용: 이 명령을 친 사람이 서 있는 방의 힌트판(전구 힌트 있음)을 연다. 다음 방에 가면 다시 기본 가이드")
    for r in hinted:
        hint.add(f"execute as @s[{r.volume()}] run codebuilder navigate @s true {r.hint_guide}")
    hint.tellraw("@s", "§7방 안에 서 있으면 그 방 힌트판이 열려. 단계마다 전구를 누르면 코드 예시가 보여.")


def write_dialogue(bp_dir, npcs, texts):
    scenes = [{"scene_tag": scene, "npc_name": name, "text": texts[scene], "buttons": []} for (name, _, _, scene) in npcs]
    d = {"format_version": "1.17", "minecraft:npc_dialogue": {"scenes": scenes}}
    os.makedirs(os.path.join(bp_dir, "dialogue"), exist_ok=True)
    with open(os.path.join(bp_dir, "dialogue", "coding_escape.diag.json"), "w", encoding="utf-8") as fp:
        json.dump(d, fp, ensure_ascii=False, indent=2)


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


def level_dat(world_name, spawn, seed):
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
    B, I, L, S = 1, 3, 4, 8
    root = {
        "LevelName": (S, world_name),
        "StorageVersion": (I, 10),
        "Generator": (I, 2),
        "FlatWorldLayers": (S, layers),
        "GameType": (I, 2),
        "Difficulty": (I, 0),
        "commandsEnabled": (B, 1),
        "educationFeaturesEnabled": (B, 1),
        "SpawnX": (I, spawn[0]), "SpawnY": (I, spawn[1]), "SpawnZ": (I, spawn[2]),
        "RandomSeed": (L, seed),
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
        "functioncommandlimit": (I, 100000),
        "lastOpenedWithVersion": (9, (I, [1, 21, 0, 0, 0])),
        "MinimumCompatibleClientVersion": (9, (I, [1, 21, 0, 0, 0])),
    }
    body = nbt_le(root)
    return struct.pack("<ii", 10, len(body)) + body


def write_world(cfg):
    """행동 팩과 월드 폴더를 쓰고 .mcworld, .mcpack으로 묶는다."""
    out = os.path.join(ROOT, "out", cfg["slug"])
    if os.path.exists(out):
        shutil.rmtree(out)
    bp = os.path.join(out, "bp", cfg["bp_name"])
    os.makedirs(os.path.join(bp, "functions"))
    ver = [int(p) for p in cfg["version"].split(".")] + [0]
    manifest = {
        "format_version": 2,
        "header": {"name": cfg["pack_title"], "description": "폭스 AI 연구소 · 코드로 문을 여는 방탈출",
                   "uuid": cfg["bp_uuid"], "version": ver[:3], "min_engine_version": [1, 20, 0]},
        "modules": [{"type": "data", "uuid": cfg["module_uuid"], "version": ver[:3]}],
    }
    with open(os.path.join(bp, "manifest.json"), "w", encoding="utf-8") as fp:
        json.dump(manifest, fp, ensure_ascii=False, indent=2)
    roots = ["sys/tick"] + (["sys/guide_tick"] if "sys/guide_tick" in W.funcs else []) + list(W.roots)
    with open(os.path.join(bp, "functions", "tick.json"), "w", encoding="utf-8") as fp:
        json.dump({"values": roots}, fp)
    for path, f in W.funcs.items():
        p = os.path.join(bp, "functions", path + ".mcfunction")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fp:
            fp.write("\n".join(f.lines) + "\n")
    write_dialogue(bp, cfg["npcs"], cfg["npc_text"])

    world = os.path.join(out, "world")
    os.makedirs(os.path.join(world, "behavior_packs"))
    shutil.copytree(bp, os.path.join(world, "behavior_packs", cfg["bp_name"]))
    with open(os.path.join(world, "level.dat"), "wb") as fp:
        fp.write(level_dat(cfg["world_name"], cfg["spawn"], cfg["seed"]))
    with open(os.path.join(world, "levelname.txt"), "w", encoding="utf-8") as fp:
        fp.write(cfg["world_name"])
    with open(os.path.join(world, "world_behavior_packs.json"), "w", encoding="utf-8") as fp:
        json.dump([{"pack_id": cfg["bp_uuid"], "version": ver[:3]}], fp, indent=2)
    if cfg.get("education"):
        with open(os.path.join(world, "education.json"), "w", encoding="utf-8") as fp:
            json.dump(cfg["education"], fp, ensure_ascii=False, indent=2)

    dist = os.path.join(ROOT, "dist")
    os.makedirs(dist, exist_ok=True)
    mcworld = os.path.join(dist, cfg["file_base"] + ".mcworld")
    mcpack = os.path.join(dist, cfg["file_base"].replace("_v", "_명령어팩_v") + ".mcpack")
    zip_dir(world, mcworld)
    zip_dir(bp, mcpack)
    return dict(bp=bp, world=world, mcworld=mcworld, mcpack=mcpack, rooms=list(W.rooms), funcs=W.funcs,
                tracks=W.tracks, style=W.style)


def zip_dir(src, dest):
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _, files in os.walk(src):
            for name in files:
                full = os.path.join(base, name)
                z.write(full, os.path.relpath(full, src))
