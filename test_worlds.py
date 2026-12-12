# 두 월드(훈련소·최종 탈출)의 명령어 함수를 작은 해석기로 돌려, 정답 코드로 모든 방이 열리고 갇히거나 새는 곳이 없는지 검사한다
import copy
import json
import math
import os
import re
import shlex
import struct
import unittest
import zipfile

import engine as E
import final
import guides
import training

KNOWN_BLOCKS = {
    "air", "smooth_stone", "light_gray_concrete", "white_concrete", "black_concrete", "glass", "deepslate_tiles",
    "polished_deepslate", "deepslate_bricks", "cobbled_deepslate", "iron_bars", "sea_lantern", "gold_block",
    "crying_obsidian", "red_stained_glass", "redstone_block", "emerald_block", "cobblestone", "glowstone",
    "oak_planks", "lapis_block", "diamond_block", "iron_block", "deny", "allow",
    "yellow_wool", "lime_wool", "purple_wool", "orange_wool", "light_blue_wool", "pink_wool", "white_wool",
    "light_gray_wool", "red_wool", "blue_wool", "black_wool",
}
IGNORED = {"playsound", "gamerule", "time", "weather", "setworldspawn", "kill", "summon", "dialogue", "tickingarea"}

_BUILT = {}
GUIDE_REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "minecraft-ai-education")


def use(name):
    """월드를 한 번만 만들고, 엔진 전역 W를 그 월드로 맞춘다."""
    if name not in _BUILT:
        mod = {"training": training, "final": final}[name]
        out = mod.main()
        _BUILT[name] = (out, E.W)
    out, w = _BUILT[name]
    E.W = w
    return out


def load_funcs(out):
    base = os.path.join(out["bp"], "functions")
    funcs = {}
    for root, _, files in os.walk(base):
        for f in files:
            if f.endswith(".mcfunction"):
                rel = os.path.relpath(os.path.join(root, f), base)[:-len(".mcfunction")]
                with open(os.path.join(root, f), encoding="utf-8") as fp:
                    funcs[rel.replace(os.sep, "/")] = [l for l in fp.read().splitlines() if l.strip()]
    return funcs


# ---------------------------------------------------------------- 작은 명령어 해석기

def split_args(inner):
    out, depth, cur = [], 0, ""
    for ch in inner:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def in_range(v, spec):
    if v is None:
        return False
    if ".." in spec:
        lo, hi = spec.split("..")
        return (lo == "" or v >= int(lo)) and (hi == "" or v <= int(hi))
    return v == int(spec)


class Sim:
    def __init__(self, funcs):
        self.funcs = funcs
        self.blocks = {}
        self.scores = {}
        self.players = []
        self.log = []

    def clone(self):
        s = Sim(self.funcs)
        s.blocks = dict(self.blocks)
        s.scores = dict(self.scores)
        s.players = copy.deepcopy(self.players)
        return s

    # 블록
    def get(self, x, y, z):
        return self.blocks.get((x, y, z), "air")

    def put(self, x, y, z, b):
        if b == "air":
            self.blocks.pop((x, y, z), None)
        else:
            self.blocks[(x, y, z)] = b

    # 플레이어
    def add_player(self, x, y, z, tags=()):
        p = {"pos": [x + 0.5, float(y), z + 0.5], "tags": set(tags), "scores": {}, "mode": "survival"}
        self.players.append(p)
        return p

    @staticmethod
    def cell(p):
        return tuple(math.floor(v) for v in p["pos"])

    def select(self, sel, ex):
        if sel == "@s":
            return [ex] if ex else []
        kind = sel[:2]
        if kind == "@e":
            return []  # NPC는 흉내 내지 않는다
        assert kind in ("@a", "@p"), sel
        found = list(self.players)
        if "[" in sel:
            args = split_args(sel[sel.index("[") + 1:sel.rindex("]")])
            kv = {}
            for a in args:
                k, v = a.split("=", 1)
                kv.setdefault(k, []).append(v)
            if "x" in kv:
                box = {k: int(kv[k][0]) for k in ("x", "y", "z", "dx", "dy", "dz")}
                found = [p for p in found if all(
                    box[a] <= math.floor(v) <= box[a] + box["d" + a] for a, v in zip("xyz", p["pos"]))]
            for t in kv.get("tag", []):
                if t.startswith("!"):
                    found = [p for p in found if t[1:] not in p["tags"]]
                else:
                    found = [p for p in found if t in p["tags"]]
            for m in kv.get("m", []):
                if m.startswith("!"):
                    found = [p for p in found if p["mode"] != m[1:]]
                else:
                    found = [p for p in found if p["mode"] == m]
            for sc in kv.get("scores", []):
                for part in sc.strip("{}").split(","):
                    obj, rng = part.split("=")
                    found = [p for p in found if in_range(p["scores"].get(obj), rng)]
        return found

    # 점수
    def score_get(self, target, obj, ex):
        if target == "@s":
            return ex["scores"].get(obj)
        return self.scores.get((target, obj))

    def score_set(self, target, obj, val, ex):
        targets = self.select(target, ex) if target.startswith("@") else [target]
        for t in targets:
            if isinstance(t, dict):
                t["scores"][obj] = val
            else:
                self.scores[(t, obj)] = val

    # 좌표
    @staticmethod
    def coord(tok, base):
        if tok.startswith("~"):
            return base + (float(tok[1:]) if len(tok) > 1 else 0.0)
        return float(tok)

    def xyz(self, toks, pos):
        base = pos or (0.0, 0.0, 0.0)
        return tuple(math.floor(self.coord(t, b)) for t, b in zip(toks, base))

    # 실행
    def run(self, name, ex=None, pos=None, depth=0):
        assert name in self.funcs, f"없는 함수 {name}"
        assert depth < 30, "함수 호출이 너무 깊음"
        for line in self.funcs[name]:
            self.cmd(line, ex, pos, depth)

    def tick(self, n=1):
        for _ in range(n):
            self.run("sys/tick")
            if "sys/guide_tick" in self.funcs:
                self.run("sys/guide_tick")

    def cmd(self, line, ex, pos, depth):
        line = line.strip()
        if not line or line.startswith("#"):
            return
        head = line.split(" ", 1)[0]
        if head == "execute":
            return self.execute(line, ex, pos, depth)
        if head == "function":
            return self.run(line.split()[1], ex, pos, depth + 1)
        if head == "fill":
            t = line.split()
            x1, y1, z1 = self.xyz(t[1:4], pos)
            x2, y2, z2 = self.xyz(t[4:7], pos)
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    for z in range(min(z1, z2), max(z1, z2) + 1):
                        self.put(x, y, z, t[7])
            return
        if head == "setblock":
            t = line.split()
            self.put(*self.xyz(t[1:4], pos), t[4])
            return
        if head == "scoreboard":
            t = shlex.split(line)
            if t[1] == "objectives":
                return
            op = t[2]
            if op in ("set", "add"):
                target, obj, val = t[3], t[4], int(t[5])
                targets = self.select(target, ex) if target.startswith("@") else [target]
                for tg in targets:
                    cur = (tg["scores"].get(obj) if isinstance(tg, dict) else self.scores.get((tg, obj))) or 0
                    new = val if op == "set" else cur + val
                    if isinstance(tg, dict):
                        tg["scores"][obj] = new
                    else:
                        self.scores[(tg, obj)] = new
                return
            if op == "operation":
                t1, o1, sym, t2, o2 = t[3:8]
                a, b = self.score_get(t1, o1, ex) or 0, self.score_get(t2, o2, ex) or 0
                r = {"=": b, "<": min(a, b), ">": max(a, b), "+=": a + b, "-=": a - b}[sym]
                self.score_set(t1, o1, r, ex)
                return
            raise ValueError(line)
        if head == "tag":
            _, sel, act, name = line.split()
            for p in self.select(sel, ex):
                (p["tags"].add if act == "add" else p["tags"].discard)(name)
            return
        if head == "tp":
            t = line.split()
            for p in self.select(t[1], ex):
                p["pos"] = [self.coord(c, b) for c, b in zip(t[2:5], p["pos"])]
            return
        if head == "gamemode":
            _, mode, sel = line.split()
            for p in self.select(sel, ex):
                p["mode"] = mode
            return
        if head in ("tellraw", "title"):
            parts = line.split(" ", 2)
            who = self.select(parts[1], ex)
            text = parts[2]
            if head == "tellraw":
                text = "".join(r["text"] for r in json.loads(text)["rawtext"])
            self.log.append((head, len(who), text))
            return
        if head == "codebuilder":
            _, act, sel, flag, url = line.split()
            assert act == "navigate" and flag in ("true", "false"), line
            for p in self.select(sel, ex):
                self.log.append(("codebuilder", self.players.index(p), url))
            return
        if head in IGNORED:
            return
        raise ValueError("모르는 명령 " + line)

    def execute(self, line, ex, pos, depth):
        cut = line.index(" run ")
        toks = line[len("execute "):cut].split()
        rest = line[cut + len(" run "):]
        states = [(ex, pos)]
        i = 0
        while i < len(toks):
            k = toks[i]
            if k == "as":
                states = [(p, ps) for (e, ps) in states for p in self.select(toks[i + 1], e)]
                i += 2
            elif k == "at":
                states = [(e, tuple(p["pos"])) for (e, ps) in states for p in self.select(toks[i + 1], e)]
                i += 2
            elif k in ("if", "unless"):
                what = toks[i + 1]
                want = k == "if"
                if what == "score":
                    target, obj, _, rng = toks[i + 2:i + 6]
                    states = [s for s in states if in_range(self.score_get(target, obj, s[0]), rng) == want]
                    i += 6
                elif what == "block":
                    blk = toks[i + 5]
                    states = [s for s in states if (self.get(*self.xyz(toks[i + 2:i + 5], s[1])) == blk) == want]
                    i += 6
                elif what == "entity":
                    sel = toks[i + 2]
                    states = [s for s in states if bool(self.select(sel, s[0])) == want]
                    i += 3
                else:
                    raise ValueError(line)
            else:
                raise ValueError(line)
        for (e, ps) in states:
            self.cmd(rest, e, ps, depth + 1)

    def cond(self, text, ex=None):
        """'if block … unless block …' 같은 조건 글이 지금 참인지."""
        line = f"execute {text} run tag @s add __probe"
        probe = ex or {"pos": [0.0, 0.0, 0.0], "tags": set(), "scores": {}, "mode": "x"}
        self.execute(line, probe, tuple(probe["pos"]), 0)
        ok = "__probe" in probe["tags"]
        probe["tags"].discard("__probe")
        return ok


# ---------------------------------------------------------------- 공통 도우미

def solid(b):
    return b != "air"


def area_boxes(funcs):
    boxes = []
    for line in funcs["sys/areas"]:
        if line.startswith("tickingarea add"):
            t = line.split()
            x1, _, z1, x2, _, z2 = map(int, t[2:8])
            boxes.append((x1, z1, x2, z2))
    return boxes


def in_areas(boxes, x, z):
    return any(x1 <= x <= x2 and z1 <= z <= z2 for (x1, z1, x2, z2) in boxes)


def flood(sim, seeds, boxes):
    """걸어서 갈 수 있는 자리(발 높이 포함)를 모두 찾는다. 1칸 오르기, 떨어지기. 새는 곳이 있으면 AssertionError."""
    seen, todo = set(), []

    def land(x, y, z):
        for yy in range(y, y - 8, -1):
            if solid(sim.get(x, yy - 1, z)):
                return (x, yy, z)
        raise AssertionError(f"바닥 없이 떨어지는 곳 ({x}, {y}, {z})")

    for s in seeds:
        seen.add(s)
        todo.append(s)
    while todo:
        x, y, z = todo.pop()
        assert in_areas(boxes, x, z), f"틱 구역 밖으로 나갈 수 있음 ({x}, {y}, {z})"
        assert -5 <= y <= E.TOP, f"높이를 벗어남 ({x}, {y}, {z})"
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = x + dx, z + dz
            nxt = None
            if not solid(sim.get(nx, y, nz)) and not solid(sim.get(nx, y + 1, nz)):
                nxt = land(nx, y, nz)
            elif (solid(sim.get(nx, y, nz)) and not solid(sim.get(nx, y + 1, nz)) and not solid(sim.get(nx, y + 2, nz))
                  and not solid(sim.get(x, y + 2, z))):
                nxt = (nx, y + 1, nz)
            if nxt and nxt not in seen:
                seen.add(nxt)
                todo.append(nxt)
    return seen


def wrong_conds(sim, room):
    return [w for w in room.wrong_parts if sim.cond(w)]


def apply_solution(sim, room, ops):
    px, pz = room.pad
    E.trace(ops, (px, pz), room.facing, get=sim.get, put=sim.put)


def solve(sim, room, ops=None):
    """정답 하나를 실행한다(특수 방 포함). 돌려주는 값: 열림 조건이 참이 되었는지."""
    if room.player_goal:
        x, z = room.goal_cell
        p = sim.add_player(x, 1, z)
        ok = sim.cond(room.open_cond)
        sim.players.remove(p)
        return ok
    ops = ops or room.solutions[0]
    if hasattr(room, "islands"):
        apply_solution(sim, room, ops)
        for (x, z) in room.islands:
            p = sim.add_player(x, 1, z)
            sim.run(f"r/{room.key}/tick")
            sim.players.remove(p)
        return sim.cond(room.open_cond)
    apply_solution(sim, room, ops)
    return sim.cond(room.open_cond)


def door_open(sim, room):
    cells = [room.w(room.L + 1, a) for a in (-1, 0, 1)]
    return all(sim.get(x, y, z) == "air" for (x, z) in cells for y in (1, 2, 3))


class WorldChecks:
    """두 월드에 똑같이 돌리는 검사."""
    NAME = None

    @classmethod
    def setUpClass(cls):
        cls.out = use(cls.NAME)
        cls.funcs = load_funcs(cls.out)
        cls.rooms = cls.out["rooms"]
        sim = Sim(cls.funcs)
        p = sim.add_player(0, 1, 5)
        sim.tick(101)
        cls.boot_player = p
        cls.base = sim  # 자동 건설이 끝난 처음 상태

    def setUp(self):
        E.W = _BUILT[self.NAME][1]

    def fresh(self):
        s = self.base.clone()
        s.players = []
        return s

    # 1. 파일과 함수
    def test_function_refs(self):
        for name, lines in self.funcs.items():
            for line in lines:
                for ref in re.findall(r"function (\S+)", line):
                    self.assertIn(ref, self.funcs, f"{name}: 없는 함수 {ref}")
                self.assertNotIn("None", line, f"{name}: {line}")
                self.assertNotIn("{key}", line, f"{name}: {line}")

    def test_blocks_known(self):
        used = set()
        for lines in self.funcs.values():
            for line in lines:
                t = line.split()
                if t[0] == "fill":
                    used.add(t[7])
                elif t[0] == "setblock":
                    used.add(t[4])
                for m in re.finditer(r"(?:if|unless) block \S+ \S+ \S+ (\S+)", line):
                    used.add(m.group(1))
                m = re.search(r" run (fill|setblock) (.*)", line)
                if m:
                    used.add(m.group(2).split()[-1])
        self.assertEqual(used - KNOWN_BLOCKS, set())

    def test_pack_files(self):
        out = self.out
        with open(os.path.join(out["bp"], "manifest.json"), encoding="utf-8") as fp:
            man = json.load(fp)
        self.assertEqual(man["header"]["version"], self.VERSION)
        with open(os.path.join(out["bp"], "functions", "tick.json")) as fp:
            self.assertEqual(json.load(fp)["values"], self.TICK_ROOTS)
        with zipfile.ZipFile(out["mcworld"]) as z:
            names = z.namelist()
            self.assertIn("level.dat", names)
            self.assertIn("world_behavior_packs.json", names)
            self.assertTrue(any(n.endswith("functions/setup.mcfunction") for n in names))
            data = z.read("level.dat")
        ver, ln = struct.unpack("<ii", data[:8])
        self.assertEqual((ver, ln), (10, len(data) - 8))
        body = data[8:]
        self.assertIn(b"functioncommandlimit", body)
        self.assertIn(out_world_name(self.NAME).encode("utf-8"), body)
        with zipfile.ZipFile(out["mcpack"]) as z:
            self.assertIn("manifest.json", z.namelist())

    # 2. 자동 건설
    def test_boot_builds_and_verifies(self):
        self.assertEqual(self.base.scores.get(("built", "fx")), 1, "자동 건설 뒤 확인을 통과하지 못함")
        self.assertEqual(Sim.cell(self.boot_player), (0, 1, 5))
        empty = Sim(self.funcs)
        empty.add_player(0, 1, 5)
        empty.run("sys/verify")
        self.assertEqual(empty.scores.get(("built", "fx")), 0)
        broken = self.fresh()
        last = self.rooms[-1]
        broken.put(last.pad[0], 0, last.pad[1], "air")
        broken.run("sys/verify")
        self.assertEqual(broken.scores.get(("built", "fx")), 0, "마지막 방이 빠져도 준비 완료로 봄")

    def test_setup_within_command_limit(self):
        count = [0]
        sim = Sim(self.funcs)
        orig = sim.cmd

        def counting(line, ex, pos, depth):
            if line.strip() and not line.startswith("#"):
                count[0] += 1
            return orig(line, ex, pos, depth)

        sim.cmd = counting
        sim.run("setup")
        self.assertLess(count[0], 100000)
        self.assertTrue(any("functioncommandlimit 100000" in l for l in self.funcs["sys/areas"]))

    def test_ticking_areas_cover_everything(self):
        boxes = area_boxes(self.funcs)
        self.assertLessEqual(len(boxes), 10)
        for (x1, z1, x2, z2) in boxes:
            chunks = (x2 // 16 - x1 // 16 + 1) * (z2 // 16 - z1 // 16 + 1)
            self.assertLessEqual(chunks, 100, f"틱 구역이 너무 큼 {chunks}")
        for (x, y, z) in self.base.blocks:
            self.assertTrue(in_areas(boxes, x, z), f"틱 구역 밖에 지은 블록 ({x}, {y}, {z})")

    def test_guard_under_every_column(self):
        cols = {(x, z) for (x, y, z) in self.base.blocks if y > E.GUARD_Y}
        for (x, z) in cols:
            self.assertIn(self.base.get(x, E.GUARD_Y, z), ("deny", "allow"), f"거부 블록이 없는 기둥 ({x}, {z})")

    def test_allow_only_at_targets(self):
        allowed = {(x, z) for (x, y, z), b in self.base.blocks.items() if b == "allow"}
        want = set()
        for r in self.rooms:
            want |= r.allowed
        self.assertEqual(allowed, want)

    # 3. 방
    def test_rooms_closed_at_start(self):
        sim = self.fresh()
        sim.add_player(0, 1, 5)
        sim.tick(3)
        for r in self.rooms:
            self.assertEqual(sim.scores.get((r.key, "fx")), 0, r.rid)
            self.assertFalse(sim.cond(r.open_cond), f"{r.rid}: 처음부터 열림 조건이 참")
            self.assertEqual(wrong_conds(sim, r), [], f"{r.rid}: 처음부터 틀림 조건이 참")
            x, z = r.w(r.L + 1, 0)
            self.assertEqual(sim.get(x, 2, z), "iron_bars", f"{r.rid}: 출구 철창이 없음")

    def test_every_solution_opens_its_room(self):
        for r in self.rooms:
            for i, ops in enumerate(r.solutions):
                with self.subTest(room=r.rid, solution=i):
                    sim = self.fresh()
                    self.assertTrue(solve(sim, r, ops), f"{r.rid}: 정답 {i}로 열림 조건이 참이 안 됨")
                    self.assertEqual(wrong_conds(sim, r), [], f"{r.rid}: 정답인데 틀림 조건이 참")
                    if r.player_goal:
                        x, z = r.goal_cell
                        sim.add_player(x, 1, z)
                    sim.run(f"r/{r.key}/tick")
                    self.assertEqual(sim.scores.get((r.key, "fx")), 1, r.rid)
                    self.assertTrue(door_open(sim, r), f"{r.rid}: 문이 안 열림")

    def test_wrong_solutions_are_caught(self):
        for r in self.rooms:
            for ops in r.wrong_solutions:
                with self.subTest(room=r.rid):
                    sim = self.fresh()
                    apply_solution(sim, r, ops)
                    self.assertTrue(wrong_conds(sim, r), f"{r.rid}: 틀린 코드인데 틀림 조건이 안 잡힘")
                    sim.run(f"r/{r.key}/tick")
                    self.assertEqual(sim.scores.get((r.key, "fx")), 0)
                    self.assertFalse(sim.cond(r.open_cond))
                    self.assertEqual(wrong_conds(sim, r), [], f"{r.rid}: 처음 상태로 돌아가지 않음")

    def test_each_wrong_spot_resets(self):
        """틀림 조건 하나하나를 일부러 만들고, 방이 처음 상태로 돌아가 다시 조용해지는지."""
        for r in self.rooms:
            for w in r.wrong_parts:
                with self.subTest(room=r.rid, wrong=w):
                    sim = self.fresh()
                    for m in re.finditer(r"(if|unless) block (\S+) (\S+) (\S+) (\S+)", w):
                        kind, x, y, z, blk = m.groups()
                        x, y, z = int(x), int(y), int(z)
                        if kind == "if" and blk != "air":
                            sim.put(x, y, z, blk)
                        elif kind == "unless" and blk == "air":
                            sim.put(x, y, z, "redstone_block")
                    self.assertTrue(sim.cond(w), f"{r.rid}: 틀림 조건을 만들 수 없음 {w}")
                    sim.run(f"r/{r.key}/tick")
                    self.assertEqual(wrong_conds(sim, r), [], f"{r.rid}: 다시 하기 뒤에도 틀림 조건이 남음")

    def test_state_undoes_solution(self):
        for r in self.rooms:
            if r.player_goal:
                continue
            with self.subTest(room=r.rid):
                sim = self.fresh()
                self.assertTrue(solve(sim, r))
                sim.run(f"r/{r.key}/state")
                self.assertFalse(sim.cond(r.open_cond), f"{r.rid}: 처음 상태로 돌려도 열림 조건이 참")

    def test_pad_and_reset_pad(self):
        for r in self.rooms:
            with self.subTest(room=r.rid):
                sim = self.fresh()
                px, pz = r.pad
                p = sim.add_player(px, 1, pz)
                p["pos"][0] += 0.3
                sim.run(f"r/{r.key}/tick")
                self.assertEqual(p["pos"][0], px + 0.5, f"{r.rid}: 출발 발판 가운데로 옮겨지지 않음")
                self.assertIn("fx_pad", p["tags"])
                # 아직 안 푼 방: 다시 하기 발판이 움직인다
                rx, rz = r.reset_xz
                q = sim.add_player(rx, 1, rz)
                sim.run(f"r/{r.key}/tick")
                self.assertIn("fx_rs", q["tags"])
                # 푼 방: 다시 하기 발판을 밟아도 문이 닫히지 않는다
                sim2 = self.fresh()
                sim2.run(f"r/{r.key}/open")
                q2 = sim2.add_player(rx, 1, rz)
                sim2.run(f"r/{r.key}/tick")
                self.assertTrue(door_open(sim2, r), f"{r.rid}: 푼 방이 다시 잠김")
                self.assertNotIn("fx_rs", q2["tags"])

    def open_everything(self, sim):
        for r in self.rooms:
            solve(sim, r)
            sim.run(f"r/{r.key}/open")

    def test_walk_everywhere_without_leaks(self):
        sim = self.fresh()
        self.open_everything(sim)
        self.prepare_walk(sim)
        seeds = [(0, 1, 5)] + self.extra_seeds()
        reach = flood(sim, seeds, area_boxes(self.funcs))
        for r in self.rooms:
            px, pz = r.pad
            self.assertIn((px, 1, pz), reach, f"{r.rid}: 출발 발판까지 걸어갈 수 없음")
        # 문이 모두 닫힌 처음 상태에서도 새는 곳이 없어야 한다
        flood(self.fresh(), [(0, 1, 5)], area_boxes(self.funcs))

    def prepare_walk(self, sim):
        pass

    def extra_seeds(self):
        return []


def out_world_name(name):
    return {"training": training.WORLD_NAME, "final": final.WORLD_NAME}[name]


# ---------------------------------------------------------------- 훈련소

class TrainingWorld(WorldChecks, unittest.TestCase):
    NAME = "training"
    VERSION = [0, 6, 0]
    TICK_ROOTS = ["sys/tick", "sys/guide_tick"]

    def prepare_walk(self, sim):
        for t in (1, 2, 3, 4):
            sim.scores[(f"c{t}", "fx")] = 10
        sim.run("sys/gates")

    def test_forty_stages(self):
        rbt = self.out["rooms_by_track"]
        self.assertEqual([len(rbt[t]) for t in (1, 2, 3, 4)], [10, 10, 10, 10])
        for t, rooms in rbt.items():
            self.assertEqual([r.stage for r in rooms], list(range(1, 11)))

    def test_balance_gates(self):
        sim = self.fresh()
        gate = training.STYLE.gate
        for r in self.out["gates"]:
            x, z = r.w(0, 0)
            self.assertEqual(sim.get(x, 2, z), gate if r.stage > 3 else "air", f"{r.rid}: 처음 문 상태")
        for t in (1, 2, 3, 4):
            sim.scores[(f"c{t}", "fx")] = 1
        sim.scores[("c1", "fx")] = 5
        sim.run("sys/gates")
        for r in self.out["gates"]:
            x, z = r.w(0, 0)
            self.assertEqual(sim.get(x, 2, z), "air" if r.stage <= 4 else gate, f"{r.rid}: 가장 느린 1단계 + 3")

    def test_progress_badges_license(self):
        sim = self.fresh()
        rbt = self.out["rooms_by_track"]
        for t in (1, 2, 3):
            for r in rbt[t][:5]:
                sim.run(f"r/{r.key}/open")
        self.assertEqual(sim.scores.get(("lic", "fx")), 0)
        self.assertEqual(sim.scores.get(("배지", "prog")), 3)
        for r in rbt[4][:5]:
            sim.run(f"r/{r.key}/open")
        self.assertEqual(sim.scores.get(("lic", "fx")), 1)
        self.assertEqual(sim.get(0, 1, 0), "gold_block")
        for t, (x, z) in training.BADGE_SPOT.items():
            self.assertEqual(sim.get(x, 1, z), training.TRACKS[t]["color"])
        sim.run(f"r/{rbt[1][1].key}/open")  # 뒤 단계를 다시 열어도 진행이 줄지 않는다
        self.assertEqual(sim.scores.get(("c1", "fx")), 5)
        self.assertEqual(sim.scores.get(("좌표", "prog")), 5)
        self.assertEqual(sum(1 for (k, n, txt) in sim.log if "배지 획득" in txt), 4)

    def test_hidden_path_trap(self):
        r = self.out["rooms_by_track"][3][1]
        sim = self.fresh()
        unsafe = [c for c in r.field if c not in r.safe][0]
        p = sim.add_player(unsafe[0], 1, unsafe[1])
        for _ in range(31):
            sim.run(f"r/{r.key}/tick")
        self.assertEqual(Sim.cell(p)[::2], r.pad, "함정 칸에 오래 서 있어도 돌아가지 않음")
        q = sim.add_player(r.safe[0][0], 1, r.safe[0][1])
        for _ in range(40):
            sim.run(f"r/{r.key}/tick")
        self.assertEqual(Sim.cell(q)[::2], r.safe[0])

    # 코드 빌더 가이드와 목표 한 줄 (v0.6: 40개 방 모두)
    def guide_rooms(self):
        return [r for r in self.rooms if r.guide]

    def test_guides_isolated_from_world(self):
        """codebuilder 명령을 게임이 몰라 가이드 함수가 안 불러와져도 본 월드는 그대로여야 한다."""
        guide_funcs = {n for n in self.funcs if n.startswith("guide/")} | {"sys/guide_tick"}
        for name, lines in self.funcs.items():
            if name in guide_funcs:
                continue
            for line in lines:
                self.assertNotIn("codebuilder", line, name)
                for ref in re.findall(r"function (\S+)", line):
                    self.assertNotIn(ref, guide_funcs, f"{name}이(가) 가이드 함수를 부름")
        without = {n: l for n, l in self.funcs.items() if n not in guide_funcs}
        sim = Sim(without)
        sim.add_player(0, 1, 5)
        sim.tick(101)
        self.assertEqual(sim.scores.get(("built", "fx")), 1, "가이드 함수 없이 월드가 지어지지 않음")
        r = self.guide_rooms()[0]
        self.assertTrue(solve(sim, r))
        sim.tick(1)
        self.assertEqual(sim.scores.get((r.key, "fx")), 1)
        self.assertTrue(door_open(sim, r), "가이드 함수 없이 문이 안 열림")

    def test_guide_opens_once_per_room(self):
        self.assertEqual(len(self.guide_rooms()), 40)
        sim = self.fresh()
        p = sim.add_player(0, 1, 5)
        sim.tick(3)

        def opened():
            return [e for e in sim.log if e[0] == "codebuilder"]
        self.assertEqual(opened(), [], "로비에서 가이드가 열림")
        for r in self.guide_rooms():
            n = len(opened())
            p["pos"] = [r.pad[0] + 0.5, 1.0, r.pad[1] + 0.5]
            sim.tick(1)
            self.assertEqual(opened()[n:], [("codebuilder", 0, r.guide)], r.rid)
            sim.tick(5)
            self.assertEqual(len(opened()), n + 1, f"{r.rid}: 가이드가 여러 번 열림")
        first = self.guide_rooms()[0]
        q = sim.add_player(first.pad[0], 1, first.pad[1])
        sim.tick(1)
        self.assertEqual(opened()[-1], ("codebuilder", 1, first.guide), "둘째 아이에게 안 열림")
        sim.run("guide/again", ex=p)
        p["pos"] = [first.pad[0] + 0.5, 1.0, first.pad[1] + 0.5]
        sim.tick(1)
        self.assertEqual(opened()[-1], ("codebuilder", 0, first.guide), "guide/again 뒤 다시 안 열림")

    def test_short_chat_goal_line_and_chat_fallback(self):
        """채팅은 한 줄, 목표는 액션바로 2초마다(안 푼 방만), 강사가 켜면 미션 전체도 채팅에."""
        for r in self.guide_rooms():
            with self.subTest(room=r.rid):
                sim = self.fresh()
                p = sim.add_player(r.pad[0], 1, r.pad[1], tags=("fx_intro",))  # 첫 인사는 이미 본 아이
                sim.tick(1)
                chat = [e[2] for e in sim.log if e[0] == "tellraw" and e[1]]
                self.assertEqual(len(chat), 1, f"{r.rid}: 들어갈 때 채팅이 한 줄이 아님 {chat}")
                self.assertNotIn(r.mission, chat[0])
                sim.tick(40)
                bars = [e[2] for e in sim.log if e[0] == "title" and e[1] and e[2].startswith("actionbar")]
                self.assertIn(f"actionbar §e{r.rid} 목표§r {r.goal}", bars)
                self.assertTrue(all(r.rid in b for b in bars), f"{r.rid}: 다른 방 목표가 보임 {set(bars)}")
                self.assertLessEqual(len(r.goal), 30, f"{r.rid}: 목표 한 줄이 너무 김")
                sim.scores[(r.key, "fx")] = 1
                sim.log.clear()
                sim.tick(41)
                self.assertFalse([e for e in sim.log if e[0] == "title" and e[1] and e[2].startswith("actionbar")],
                                 f"{r.rid}: 푼 방인데 목표가 계속 뜸")
        r = self.guide_rooms()[0]
        sim = self.fresh()
        t = sim.add_player(0, 1, 5, tags=("teacher",))
        sim.run("sys/chat_on", ex=t)
        p = sim.add_player(r.pad[0], 1, r.pad[1])
        sim.tick(1)
        self.assertTrue(any(r.mission in e[2] for e in sim.log if e[0] == "tellraw" and e[1]), "채팅 미션을 켜도 미션이 안 나옴")
        sim.run("sys/chat_off", ex=t)
        self.assertEqual(sim.scores.get(("chatmission", "fx")), 0)
        sim.run("setup")
        self.assertEqual(sim.scores.get(("chatmission", "fx")), 0)

    def test_guide_files_match_urls(self):
        with zipfile.ZipFile(self.out["mcworld"]) as z:
            edu = json.loads(z.read("education.json"))
        start = edu["codebuilder"]["defaulturi"]
        self.assertEqual(start, training.GUIDE_BASE + training.GUIDE_START)
        with open(os.path.join(GUIDE_REPO, "pxt.json"), encoding="utf-8") as fp:
            pxt = json.load(fp)
        self.assertEqual(pxt["supportedTargets"], ["minecraft"])
        for f in pxt["files"]:
            self.assertTrue(os.path.exists(os.path.join(GUIDE_REPO, f)), f"pxt.json에 있는데 파일 없음: {f}")
        prefix = ("https://minecraft.makecode.com/?ipc=1&lockedEditor=1&inGame=1"
                  "#tutorial:https://github.com/sungJJoo/minecraft-ai-education/")
        for url in [start] + [r.guide for r in self.guide_rooms()]:
            self.assertTrue(url.startswith(prefix), url)
            self.assertIn(url[len(prefix):] + ".md", pxt["files"])

    def test_guide_hints_hide_answers(self):
        """튜토리얼 꼴 검사, 그리고 힌트 코드에 정답을 그대로 쓰지 않았는지."""
        handwritten = {"1-1": ["pos(3, -1, 2)"],
                       "2-1": ["agent.move(FORWARD, 4)", "agent.move(FORWARD, 3)", "TurnDirection.Right"],
                       "4-1": ["index < 5"]}
        self.assertEqual(set(guides.HANDWRITTEN), set(handwritten))
        docs = [(training.GUIDE_START, None, [])]
        for r in self.guide_rooms():
            spec = guides.ROOMS[r.rid]
            docs.append((training.guide_path(r), r, handwritten.get(r.rid) or spec["avoid"]))
            if r.rid not in handwritten:
                self.assertTrue(spec["avoid"], f"{r.rid}: 정답 조각(avoid)이 비어 있음")
        for path, r, avoid in docs:
            with open(os.path.join(GUIDE_REPO, path + ".md"), encoding="utf-8") as fp:
                md = fp.read()
            self.assertTrue(md.startswith("# "), path)
            self.assertEqual(md.count("```") % 2, 0, f"{path}: 코드 칸이 안 닫힘")
            self.assertEqual(md.count("~hint"), md.count("hint~"), path)
            self.assertGreaterEqual(len(re.findall(r"^## ", md, re.M)), 3, path)
            self.assertIn("▶", md, f"{path}: 실행 버튼 안내가 없음")
            self.assertNotIn("ESC", md, path)
            if r:
                self.assertIn(r.rid, md.splitlines()[0])
                self.assertIn("@showdialog", md, f"{path}: 미션 첫 화면이 없음")
            blocks = re.findall(r"```(\w+)\n(.*?)```", md, re.S)
            kinds = [k for k, _ in blocks]
            self.assertEqual(kinds.count("template"), 1, path)
            event = re.findall(r'player\.(onChat\("[^"]+"|onTravelled\(WALK)', dict(blocks)["template"])
            self.assertEqual(len(event), 1, path)
            for kind, code in blocks:
                self.assertIn(kind, ("template", "blocks"), path)
                self.assertEqual(re.findall(r'player\.(onChat\("[^"]+"|onTravelled\(WALK)', code), event,
                                 f"{path}: 이벤트 블록이 다름")
                self.assertEqual(code.count("{"), code.count("}"), f"{path}: 괄호가 안 맞음")
                for a in avoid:
                    self.assertNotIn(a, code, f"{path}: 힌트에 정답 {a}")


# ---------------------------------------------------------------- 최종 탈출

class FinalWorld(WorldChecks, unittest.TestCase):
    NAME = "final"
    VERSION = [0, 4, 0]
    TICK_ROOTS = ["sys/tick"]

    def prepare_walk(self, sim):
        pass

    def extra_seeds(self):
        x, z = E.world_xz(final.CONTROL, 9, 0)
        return [(x, 1, z)]

    def open_wing(self, sim, t):
        for r in self.out["wings"][t]:
            sim.run(f"r/{r.key}/open")

    def test_twelve_rooms_and_four_seals(self):
        self.assertEqual([len(self.out["wings"][t]) for t in (1, 2, 3, 4)], [3, 3, 3, 3])
        self.assertEqual([r.rid for r in self.out["seals"]], ["C-1", "C-2", "C-3", "C-4"])

    def test_cross_clues_go_round(self):
        mission = {r.rid: " ".join(self.funcs[f"r/{r.key}/mission"]) for t in self.out["wings"] for r in self.out["wings"][t]}
        for t, to in final.GIVES.items():
            self.assertIn(final.CROSS[to], mission[f"{t}-3"], f"{t}-3에 {to}-3 단서가 없음")
            self.assertNotIn(final.CROSS[t], mission[f"{t}-3"], f"{t}-3에 자기 단서가 그대로 보임")
        # 단서 내용이 실제 정답과 맞는지
        w = self.out["wings"]
        self.assertIn("(~-2, ~-1, ~-3)", final.CROSS[1])
        self.assertIn("(~-2, ~-1, ~-3)", w[1][2].answer)
        self.assertEqual(w[2][2].solutions[0][1:], [("fwd", 4), ("left",), ("fwd", 3), ("right",), ("fwd", 2),
                                                     ("place_down", "redstone_block")])
        real = [x for (x, z, e) in w[3][2].cells if e]
        self.assertEqual(len(real), 3)
        self.assertIn("청금석", final.CROSS[3])
        self.assertEqual([op[1] for op in w[4][2].placed][-1], 4)
        self.assertEqual([b for (*_, b) in w[4][2].placed], ["oak_planks"] * 3 + ["redstone_block"])

    def test_control_clues_match_seals(self):
        s = self.out["seals"]
        self.assertEqual([b for (*_, b) in s[0].placed], ["oak_planks", "oak_planks", "glowstone"] * 4)
        self.assertIn("앞으로 3, 오른쪽 회전, 앞으로 3, 왼쪽 회전, 앞으로 4, 왼쪽 회전, 앞으로 2", final.CONTROL_CLUE[2])
        self.assertEqual(s[1].solutions[0][1:-1], [("fwd", 3), ("right",), ("fwd", 3), ("left",), ("fwd", 4), ("left",), ("fwd", 2)])
        coords = re.findall(r"\((-?\d+), (-?\d+)\)", final.CONTROL_CLUE[1])
        self.assertEqual([(int(a), int(b)) for a, b in coords], [(op[1], op[3]) for op in s[2].solutions[0]])
        self.assertIn("에메랄드", final.CONTROL_CLUE[3])
        self.assertEqual(sum(1 for c in s[3].cells if c[2]), 4)

    def test_maze_branches_are_traps(self):
        r = self.out["seals"][1]
        sim = self.fresh()
        holes = [(x, z) for (x, z) in r.allowed]
        self.assertEqual(len(holes), 3, "통제실 미로 끝 열쇠 구멍이 셋이 아님")
        hedges = [c for c in r.hedges]
        self.assertTrue(hedges)
        for (x, z) in holes:
            self.assertEqual(sim.get(x, 0, z), "air")

    def test_elevator_unlocks_after_four_wings(self):
        sim = self.fresh()
        for t in (1, 2, 3):
            self.open_wing(sim, t)
        self.assertEqual(sim.scores.get(("unlocked", "fx")), 0)
        self.assertEqual(sim.get(0, 2, -2), "glass")
        p = sim.add_player(0, 1, 0)
        sim.tick()
        self.assertEqual(Sim.cell(p), (0, 1, 0), "잠긴 엘리베이터가 움직임")
        sim.players.remove(p)
        self.open_wing(sim, 4)
        self.assertEqual(sim.scores.get(("unlocked", "fx")), 1)
        for t, (x, y, z) in final.LAMP.items():
            self.assertEqual(sim.get(x, y, z), final.TRACKS[t]["color"])
        self.assertEqual(sim.get(0, 2, -2), "air")
        p = sim.add_player(0, 1, 0)
        sim.tick()
        hx, hz = E.world_xz(final.CONTROL, 9, 0)
        self.assertEqual(Sim.cell(p), (hx, 1, hz), "엘리베이터가 통제실로 보내지 않음")
        self.assertEqual(sim.scores.get(("기억 조각", "prog")), 12)
        clues = [txt for (k, n, txt) in sim.log if txt.startswith("§e[통제실 단서")]
        self.assertEqual(len(clues), 4)
        # 단서 기록판
        cx, cz = E.world_xz(final.CONTROL, 8, 3)
        self.assertEqual(sim.get(cx, 0, cz), "emerald_block")
        q = sim.add_player(cx, 1, cz)
        before = len(sim.log)
        sim.tick(3)
        self.assertEqual(sum(1 for (k, n, txt) in sim.log[before:] if txt.startswith("§e·")), 4, "단서 기록판이 한 번만 보여 주지 않음")
        self.assertIn("fx_cl", q["tags"])

    def test_pieces_count_once_and_short(self):
        sim = self.fresh()
        sim.run("short")
        for t in (1, 2, 3, 4):
            r = self.out["wings"][t][0]
            self.assertEqual(sim.scores.get((r.key, "fx")), 1)
        sim.run(f"r/{self.out['wings'][1][0].key}/open")
        self.assertEqual(sim.scores.get(("기억 조각", "prog")), 4)
        self.assertEqual(sim.scores.get(("좌표 날개", "prog")), 1)

    def test_home_and_finale(self):
        sim = self.fresh()
        t = 2
        along = self.out["ends"][t]
        x, z = E.world_xz(t, along - 1, 0)
        p = sim.add_player(x, 1, z)
        sim.tick()
        self.assertEqual(Sim.cell(p), (0, 1, 4), "날개 끝에서 로비로 돌아가지 않음")
        for r in self.out["seals"]:
            sim.run(f"r/{r.key}/open")
        self.assertEqual(sim.scores.get(("통제실 봉인", "prog")), 4)
        self.assertTrue(any("마지막 기억" in txt for (k, n, txt) in sim.log))
        ex, ez = E.world_xz(final.CONTROL, self.out["exit_along"] + 3, 0)
        q = sim.add_player(ex, 1, ez)
        sim.tick()
        self.assertIn("fx_end", q["tags"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
