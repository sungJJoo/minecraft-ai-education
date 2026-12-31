# 두 월드(훈련소·최종 탈출)의 명령어 함수를 작은 해석기로 돌려, 정답 코드로 모든 방이 열리고 갇히거나 새는 곳이 없는지 검사한다
import subprocess
import shutil
import copy
import json
import math
import os
import re
import shlex
import struct
import unittest
import zipfile

import answers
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
    # 색 콘크리트(훈련소 v0.7 구역 벽·띠). 흰색·연회색·검정과 같은 때 이름이 정해진 블록
    "lime_concrete", "light_blue_concrete", "pink_concrete", "yellow_concrete", "purple_concrete", "orange_concrete",
    "red_concrete", "blue_concrete", "cyan_concrete", "green_concrete", "magenta_concrete", "brown_concrete",
}
# 꾸미기(deco/*)에만 쓰는 블록. Mojang bedrock-samples 블록 목록에 있고, 최근 이름이 바뀐 꽃·잎·풀은 뺐다
DECO_BLOCKS = {
    "moss_block", "azalea", "flowering_azalea", "pink_petals", "cherry_leaves", "prismarine", "blue_stained_glass",
    "light_blue_stained_glass", "cyan_stained_glass", "pink_glazed_terracotta", "red_glazed_terracotta", "quartz_block",
    "cake", "hay_block", "honeycomb_block", "ochre_froglight", "amethyst_block", "amethyst_cluster",
    "pearlescent_froglight", "sandstone", "orange_glazed_terracotta", "snow", "packed_ice", "blue_ice", "lantern",
    "brown_mushroom_block", "red_mushroom_block", "shroomlight", "end_rod",
}
IGNORED = {"playsound", "gamerule", "time", "weather", "setworldspawn", "kill", "summon", "dialogue", "tickingarea", "clear"}

_BUILT = {}
GUIDE_REPO = guides.REPO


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
        # tick.json 뿌리와 같은 차례: 본 틱, 가이드, 꾸미기, 발판 반짝이
        self.roots = ["sys/tick"] + [n for n in ("sys/guide_tick", "deco/bands") if n in funcs] + sorted(
            (n for n in funcs if re.fullmatch(r"deco/z\d+", n)), key=lambda n: int(n[6:])) + [
            n for n in ("hint/pads",) if n in funcs]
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
        assert kind in ("@a", "@p", "@s"), sel
        found = ([ex] if ex else []) if kind == "@s" else list(self.players)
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
            for root in self.roots:
                self.run(root)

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
            only = t[9] if len(t) > 8 and t[8] == "replace" else None
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    for z in range(min(z1, z2), max(z1, z2) + 1):
                        if only is None or self.get(x, y, z) == only:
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
        if head == "particle":
            _, name, x, y, z = line.split()
            self.log.append(("particle", 1, f"{name} {float(x)} {float(y)} {float(z)}"))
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

def sign(v):
    v = int(v)
    return (v > 0) - (v < 0)


def flat(ops):
    """정답 동작을 반복·조건 안까지 펼친다."""
    for o in ops:
        if o[0] == "repeat":
            yield from flat(o[2])
        elif o[0] == "p_if":
            yield from flat(o[2])
        else:
            yield o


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
            p = sim.add_player(x, 1, z, tags=(f"fx_in_{room.key}",))  # 이미 방에 들어와 있던 아이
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
        """본 함수는 이미 게임에서 확인한 블록만. 꾸미기(deco/*)는 따로 도니 꾸미기 블록도 된다."""
        for name, lines in self.funcs.items():
            used = set()
            for line in lines:
                t = line.split()
                if t[0] == "fill":
                    used.add(t[7])
                    if len(t) > 8 and t[8] == "replace":
                        used.add(t[9])
                elif t[0] == "setblock":
                    used.add(t[4])
                for m in re.finditer(r"(?:if|unless) block \S+ \S+ \S+ (\S+)", line):
                    used.add(m.group(1))
                m = re.search(r" run (fill|setblock) (.*)", line)
                if m:
                    used.add(m.group(2).split()[-1])
            allowed = KNOWN_BLOCKS | (DECO_BLOCKS if name.startswith("deco/") else set())
            self.assertEqual(used - allowed, set(), name)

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

    def test_rooms_open_without_glow_blocks(self):
        """열쇠 구멍 밑 바다 랜턴은 표시일 뿐: 선생님이 부숴도 문은 열린다(사용자 시험 2026-12-21)."""
        glow = E.W.style.key_glow
        for r in self.rooms:
            if not r.solutions:
                continue
            with self.subTest(room=r.rid):
                sim = self.fresh()
                for b in range(0, r.L + 2):
                    for a in range(-r.hw - 1, r.hw + 2):
                        x, z = r.w(b, a)
                        for y in range(E.GUARD_Y + 1, E.CEIL + 1):
                            if sim.get(x, y, z) == glow:
                                sim.put(x, y, z, "air")
                self.assertTrue(solve(sim, r), r.rid)
                sim.run(f"r/{r.key}/tick")
                self.assertEqual(sim.scores.get((r.key, "fx")), 1, r.rid)
                self.assertTrue(door_open(sim, r), r.rid)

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
                q = sim.add_player(rx, 1, rz, tags=(f"fx_in_{r.key}",))  # 이미 방에 들어와 있던 아이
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
    VERSION = [0, 7, 3]
    TICK_ROOTS = ["sys/tick", "sys/guide_tick", "deco/bands"] + [f"deco/z{k}" for k in range(1, 11)] + ["hint/pads"]

    def room(self, rid):
        return next(r for r in self.rooms if r.rid == rid)

    def at(self, sim, p, r):
        p["pos"] = [r.pad[0] + 0.5, 1.0, r.pad[1] + 0.5]

    def reach(self, sim, r):
        """r 앞 방을 모두 푼 것으로(점수만). 안 그러면 '앞 방 건너뛰기'로 보고 되돌린다(v0.7.2)."""
        for prev in self.rooms[:self.rooms.index(r)]:
            sim.scores[(prev.key, "fx")] = 1

    # 한 길 (v0.7)
    def test_one_path_mixes_concepts(self):
        """40개 방이 북쪽으로 한 줄, 구역마다 좌표 → 에이전트 → 반복 → 조건, 구역을 넘을 때마다 한 단계씩."""
        rooms = self.out["path_rooms"]
        self.assertEqual(rooms, self.rooms)
        self.assertEqual(len(rooms), 40)
        for i, r in enumerate(rooms):
            k, j = divmod(i, 4)
            self.assertEqual((r.n, r.zone, r.level, r.concept), (i + 1, k + 1, k + 1, training.ORDER[j]), r.rid)
            self.assertEqual(r.rid, f"{r.concept}-{r.level}")
            self.assertEqual(r.label, f"{i + 1}번 방")
            self.assertEqual(E.W.tracks[r.track]["d"], (0, -1), f"{r.rid}: 방이 북쪽을 안 봄")
            x1, z1 = r.w(0, 0)
            x2, z2 = r.w(r.L + 1, 0)
            self.assertEqual((x1, x2), (0, 0))
            self.assertGreater(z1, z2, f"{r.rid}: 입구가 남쪽, 출구가 북쪽이 아님")
            if i:
                prev = rooms[i - 1]
                self.assertGreaterEqual(r.s, prev.s + prev.L + 4, f"{r.rid}: 앞 방과 겹침")
        for pz in self.out["plazas"]:
            first = rooms[4 * (pz.k - 1)]
            self.assertEqual(first.s, pz.end + 1, f"구역 {pz.k} 광장 바로 뒤에 첫 방이 없음")
        self.assertNotIn("sys/gates", self.funcs, "한 길에는 균형 규칙 문이 필요 없음")
        self.assertEqual(self.room("4-4").label, "15번 방")  # 4-9 미션 글이 '15번 방 울타리'를 가리킨다
        self.assertIn("15번 방", self.room("4-9").mission)

    def test_zone_colors_and_titles(self):
        sim = self.fresh()
        for r in self.rooms:
            zname, wall, accent = training.ZONES[r.zone - 1]
            x, z = r.w(r.L + 1, -(r.hw + 1))
            self.assertEqual(sim.get(x, 2, z), wall, f"{r.rid}: 구역 벽 색")
            self.assertEqual(sim.get(x, E.TOP, z), training.PRE_BAND)
        p = sim.add_player(0, 1, 5, tags=("fx_intro",))
        self.reach(sim, self.rooms[-1])
        sim.scores[(self.rooms[-1].key, "fx")] = 1
        for pz in self.out["plazas"]:
            x, z = pz.cell(2, 0)
            p["pos"] = [x + 0.5, 1.0, z + 0.5]
            sim.tick(1)
            self.assertIn(("title", 1, f"subtitle {pz.name}"), sim.log, f"구역 {pz.k} 이름이 안 뜸")

    def test_solved_room_gets_color(self):
        """방을 풀면 벽 띠와 다음 복도 가운데 줄이 구역 색으로(꾸미기 틱)."""
        for r in (self.rooms[0], self.rooms[17], self.rooms[-1]):
            with self.subTest(room=r.rid):
                sim = self.fresh()
                cx, cz = r.w(r.L + 1, r.hw + 1)
                sim.tick(2)
                self.assertEqual(sim.get(cx, E.TOP, cz), training.PRE_BAND, "풀기 전에 칠해짐")
                sim.run(f"r/{r.key}/open")
                sim.tick(1)
                self.assertEqual(sim.get(cx, E.TOP, cz), r.accent)
                x, z = r.w(r.L + 2, 0)
                self.assertEqual(sim.get(x, 0, z), r.accent)
                x, z = r.w(r.L + 2, 1)
                self.assertEqual(sim.get(x, 0, z), training.STYLE.floor, "복도 가운데 줄만 칠해야 함")
                left = [(x, z) for (x, y, z), b in sim.blocks.items()
                        if y == E.TOP and b == training.PRE_BAND and (x, z) in r.local]
                self.assertEqual(left, [], "띠가 덜 칠해짐")

    def test_deco_isolated_from_world(self):
        """꾸미기 함수가 (모르는 블록 때문에) 안 불러와져도 본 월드는 그대로여야 한다."""
        deco = {n for n in self.funcs if n.startswith("deco/")}
        self.assertTrue(deco)
        for name, lines in self.funcs.items():
            if name in deco:
                continue
            for line in lines:
                for ref in re.findall(r"function (\S+)", line):
                    self.assertNotIn(ref, deco, f"{name}이(가) 꾸미기 함수를 부름")
        without = {n: l for n, l in self.funcs.items() if n not in deco}
        sim = Sim(without)
        sim.add_player(0, 1, 5)
        sim.tick(101)
        self.assertEqual(sim.scores.get(("built", "fx")), 1, "꾸미기 없이 월드가 지어지지 않음")
        r = self.rooms[0]
        self.assertTrue(solve(sim, r))
        sim.tick(1)
        self.assertTrue(door_open(sim, r), "꾸미기 없이 문이 안 열림")

    def test_plaza_deco_once_and_after_setup(self):
        sim = self.fresh()
        for pz in self.out["plazas"]:
            mx, mz = pz.mark_xz()
            self.assertEqual(sim.get(mx, -2, mz), training.MARK, f"구역 {pz.k} 꾸미기가 안 됨")
        deco_cells = {k for k, b in sim.blocks.items() if b in DECO_BLOCKS}
        self.assertTrue(deco_cells)
        sim.run("setup")
        self.assertFalse([k for k, b in sim.blocks.items() if b in DECO_BLOCKS], "setup이 꾸미기를 안 지움")
        sim.add_player(0, 1, 5)
        sim.tick(1)
        self.assertEqual({k for k, b in sim.blocks.items() if b in DECO_BLOCKS}, deco_cells, "setup 뒤 다시 안 꾸밈")
        n = len(sim.blocks)
        sim.tick(3)
        self.assertEqual(len(sim.blocks), n)
        for x, y, z in deco_cells:  # 가운데 길(a = -1..1)은 비워 둔다
            self.assertFalse(-1 <= x <= 1 and y >= 1, f"꾸미기가 가운데 길을 막음 ({x}, {y}, {z})")
        for spot in [self.out["pass_spot"], self.out["license_spot"]] + list(self.out["badge_spot"].values()):
            self.assertEqual(sim.get(spot[0], 1, spot[1]), "glass", f"표시 자리를 꾸미기가 덮음 {spot}")

    def test_progress_pass_badges_license(self):
        sim = self.fresh()
        for r in self.rooms[:11]:
            sim.run(f"r/{r.key}/open")
        self.assertEqual(sim.scores.get(("pass", "fx")), 0)
        sim.run(f"r/{self.rooms[11].key}/open")
        self.assertEqual(sim.scores.get(("pass", "fx")), 1, "12번 방을 열었는데 허가증이 없음")
        px, pz = self.out["pass_spot"]
        self.assertEqual(sim.get(px, 1, pz), "emerald_block")
        for r in self.rooms[12:19]:
            sim.run(f"r/{r.key}/open")
        self.assertEqual(sim.scores.get(("lic", "fx")), 0)
        self.assertEqual(sim.scores.get(("배지", "prog")), 3)
        sim.run(f"r/{self.rooms[19].key}/open")
        self.assertEqual(sim.scores.get(("lic", "fx")), 1, "20번 방을 열었는데 자격증이 없음")
        lx, lz = self.out["license_spot"]
        self.assertEqual(sim.get(lx, 1, lz), "gold_block")
        for t, (x, z) in self.out["badge_spot"].items():
            self.assertEqual(sim.get(x, 1, z), training.TRACKS[t]["color"])
        self.assertEqual(sim.scores.get(("지나온 방", "prog")), 20)
        sim.run(f"r/{self.rooms[2].key}/open")  # 앞 방을 다시 열어도 진행이 줄지 않는다
        self.assertEqual(sim.scores.get(("지나온 방", "prog")), 20)
        self.assertEqual(sum(1 for (k, n, txt) in sim.log if "배지 획득" in txt), 4)
        self.assertEqual(sum(1 for (k, n, txt) in sim.log if "탈출 허가증!" in txt), 1)
        signals = [txt for (k, n, txt) in sim.log if k == "tellraw" and "신호 기록" in txt]
        self.assertTrue(signals[0].startswith("[코디의 신호 기록 1]") or "신호 기록 1]" in signals[0])

    def test_continue_pad(self):
        sim = self.fresh()
        cx, cz = training.CONTINUE
        self.assertEqual(sim.get(cx, 0, cz), training.CONTINUE_PAD)
        p = sim.add_player(cx, 1, cz, tags=("fx_intro",))
        sim.tick(1)
        self.assertEqual(Sim.cell(p)[::2], self.rooms[0].pad, "처음엔 1번 방으로")
        for r in self.rooms[:5]:
            sim.run(f"r/{r.key}/open")
        p["pos"] = [cx + 0.5, 1.0, cz + 0.5]
        sim.tick(1)
        self.assertEqual(Sim.cell(p)[::2], self.rooms[5].pad, "다섯 방을 열면 6번 방으로")
        for r in self.rooms:
            sim.run(f"r/{r.key}/open")
        p["pos"] = [cx + 0.5, 1.0, cz + 0.5]
        sim.tick(1)
        self.assertEqual(Sim.cell(p)[::2], self.out["hall"].cell(2, 0), "다 열면 끝 홀로")

    def test_teacher_jump(self):
        sim = self.fresh()
        p = sim.add_player(0, 1, 5, tags=("fx_intro",))
        sim.run("jump/13", ex=p)
        for r in self.rooms[:12]:
            self.assertEqual(sim.scores.get((r.key, "fx")), 1, r.rid)
            self.assertTrue(door_open(sim, r), r.rid)
        self.assertEqual(sim.scores.get((self.rooms[12].key, "fx")), 0)
        self.assertEqual(Sim.cell(p)[::2], self.rooms[12].pad)
        self.assertEqual(sim.scores.get(("pass", "fx")), 1)
        self.assertEqual(sorted(n for n in self.funcs if n.startswith("jump/")),
                         sorted(f"jump/{i}" for i in range(1, 41)))

    # 금 발판 안내 (v0.7.1)
    def off_pad(self, sim, r):
        """방 안 바닥 칸 중 금 발판이 아닌 곳(입구 쪽부터. 8번 방의 도착 줄 같은 곳을 피한다)."""
        return min((c for c in r.interior if sim.get(c[0], 0, c[1]) == training.STYLE.floor), key=lambda c: r.local[c])

    def bars(self, sim):
        return [e[2] for e in sim.log if e[0] == "title" and e[1] and e[2].startswith("actionbar")]

    def test_entry_moves_to_pad(self):
        """안 푼 방에 처음 들어오면 금 발판으로 옮겨진다. 푼 방이나 두 번째부터는 그대로."""
        sim = self.fresh()
        for r in self.rooms:
            x, z = r.w(1, 0)
            self.reach(sim, r)
            p = sim.add_player(x, 1, z, tags=("fx_intro",))
            sim.tick(1)
            self.assertEqual(Sim.cell(p)[::2], r.pad, f"{r.rid}: 들어왔는데 금 발판으로 안 옮겨짐")
            ox, oz = self.off_pad(sim, r)
            p["pos"] = [ox + 0.5, 1.0, oz + 0.5]
            sim.tick(2)
            self.assertEqual(Sim.cell(p)[::2], (ox, oz), f"{r.rid}: 발판에서 내려와도 다시 끌려감")
            sim.players.remove(p)
        r = self.rooms[0]
        sim = self.fresh()
        sim.run(f"r/{r.key}/open")
        x, z = r.w(1, 0)
        p = sim.add_player(x, 1, z, tags=("fx_intro",))
        sim.tick(1)
        self.assertEqual(Sim.cell(p)[::2], (x, z), "푼 방인데 금 발판으로 옮겨짐")

    def test_off_pad_hint_line(self):
        """발판 위면 목표, 발판 밖이면 '금 발판에 서기' 안내. 걸어서 푸는 8번 방(3-2)과 푼 방에는 안내가 없다."""
        hint = "actionbar " + training.PAD_HINT
        for r in (self.rooms[0], self.rooms[17], self.rooms[-1], self.room("3-2")):
            with self.subTest(room=r.rid):
                sim = self.fresh()
                self.reach(sim, r)
                p = sim.add_player(r.pad[0], 1, r.pad[1], tags=("fx_intro",))
                sim.tick(41)
                self.assertNotIn(hint, self.bars(sim), "발판 위인데 안내가 뜸")
                ox, oz = self.off_pad(sim, r)
                p["pos"] = [ox + 0.5, 1.0, oz + 0.5]
                sim.log.clear()
                sim.tick(41)
                goal = f"actionbar §e{r.label} 목표§r {r.goal}"
                if r.player_goal:
                    self.assertEqual(set(self.bars(sim)), {goal}, "걸어서 푸는 방은 목표만")
                else:
                    self.assertEqual(set(self.bars(sim)), {hint}, "발판 밖인데 안내가 아님")
                sim.scores[(r.key, "fx")] = 1
                sim.log.clear()
                sim.tick(41)
                self.assertEqual(self.bars(sim), [], "푼 방인데 액션바가 뜸")

    def test_pad_sparkle(self):
        """발판 밖이면 0.5초마다 금 발판 위에 반짝이 세 개. 발판 위, 푼 방, 8번 방(3-2)은 없음."""
        def sparks(sim):
            return [e[2] for e in sim.log if e[0] == "particle"]
        for r in self.rooms:
            sim = self.fresh()
            self.reach(sim, r)
            p = sim.add_player(r.pad[0], 1, r.pad[1], tags=("fx_intro",))
            sim.tick(11)
            self.assertEqual(sparks(sim), [], f"{r.rid}: 발판 위인데 반짝임")
            ox, oz = self.off_pad(sim, r)
            p["pos"] = [ox + 0.5, 1.0, oz + 0.5]
            sim.tick(11)
            want = [] if r.player_goal else [f"{training.SPARK} {r.pad[0] + 0.5} {y} {r.pad[1] + 0.5}"
                                              for y in (1.3, 2.1, 2.9)]
            self.assertEqual(sparks(sim), want, r.rid)
            sim.scores[(r.key, "fx")] = 1
            sim.log.clear()
            sim.tick(11)
            self.assertEqual(sparks(sim), [], f"{r.rid}: 푼 방인데 반짝임")

    def test_pad_hints_isolated_from_world(self):
        """반짝이 함수가 (모르는 반짝이 이름 때문에) 안 불러와져도 본 월드는 그대로여야 한다."""
        hint = {n for n in self.funcs if n.startswith("hint/")}
        self.assertEqual(hint, {"hint/pads", "hint/spark"})
        for name, lines in self.funcs.items():
            if name in hint:
                continue
            for line in lines:
                self.assertNotIn("particle", line, name)
                for ref in re.findall(r"function (\S+)", line):
                    self.assertNotIn(ref, hint, f"{name}이(가) 반짝이 함수를 부름")
        sim = Sim({n: l for n, l in self.funcs.items() if n not in hint})
        sim.add_player(0, 1, 5)
        sim.tick(101)
        self.assertEqual(sim.scores.get(("built", "fx")), 1, "반짝이 없이 월드가 지어지지 않음")
        r = self.rooms[0]
        self.assertTrue(solve(sim, r))
        sim.tick(1)
        self.assertTrue(door_open(sim, r), "반짝이 없이 문이 안 열림")

    def test_hidden_path_trap(self):
        r = self.room("3-2")
        sim = self.fresh()
        unsafe = [c for c in r.field if c not in r.safe][0]
        inside = (f"fx_in_{r.key}",)  # 이미 방에 들어와 있던 아이(첫 입장 순간이동과 섞이지 않게)
        p = sim.add_player(unsafe[0], 1, unsafe[1], tags=inside)
        for _ in range(31):
            sim.run(f"r/{r.key}/tick")
        self.assertEqual(Sim.cell(p)[::2], r.pad, "함정 칸에 오래 서 있어도 돌아가지 않음")
        q = sim.add_player(r.safe[0][0], 1, r.safe[0][1], tags=inside)
        for _ in range(40):
            sim.run(f"r/{r.key}/tick")
        self.assertEqual(Sim.cell(q)[::2], r.safe[0])

    # 순간이동으로 밖·앞 방 가기, 손으로 블록 놓기 (v0.7.2)
    def backs(self, sim):
        return [e for e in sim.log if e == ("title", 1, "title §c삐빅!")]

    def test_teleport_out_goes_back(self):
        """건물 밖(옆·위·남쪽·아래), 바닥 밑으로 순간이동하면 하던 방 금 발판으로 돌아온다."""
        r = self.rooms[0]
        hall_z = training.xz(self.out["hall"].end, 0)[1]
        for (x, y, z) in ((12, 1, -25), (-20, 1, -25), (0, 8, -25), (0, 30, 0), (0, 1, 20), (0, -3, 0),
                          (0, -3, -25), (0, 1, hall_z - 5), (0, -70, -25)):
            with self.subTest(to=(x, y, z)):
                sim = self.fresh()
                p = sim.add_player(r.pad[0], 1, r.pad[1], tags=("fx_intro", f"fx_in_{r.key}"))
                sim.tick(1)
                p["pos"] = [x + 0.5, float(y), z + 0.5]
                sim.tick(1)
                self.assertEqual(Sim.cell(p), (r.pad[0], 1, r.pad[1]), "되돌아오지 않음")
                self.assertEqual(len(self.backs(sim)), 1, "'삐빅' 안내가 한 번이 아님")

    def test_skip_ahead_goes_back(self):
        """안 푼 방 너머(앞 방)로 가면 안 푼 첫 방으로. 건너뛴 방의 가이드·입장은 실행되지 않는다."""
        sim = self.fresh()
        r5 = self.rooms[4]
        self.reach(sim, r5)
        p = sim.add_player(r5.pad[0], 1, r5.pad[1], tags=("fx_intro",))
        sim.tick(1)
        for far in (self.rooms[5], self.rooms[20], self.rooms[-1]):
            with self.subTest(to=far.rid):
                sim.log.clear()
                p["pos"] = [far.pad[0] + 0.5, 1.0, far.pad[1] + 0.5]
                sim.tick(2)
                self.assertEqual(Sim.cell(p)[::2], r5.pad, "안 푼 방을 건너뛰었는데 그대로")
                self.assertNotIn(f"fx_in_{far.key}", p["tags"], "건너뛴 방에 들어온 것으로 됨")
                self.assertFalse([e for e in sim.log if e[0] == "codebuilder"], "건너뛴 방 가이드가 열림")
        # 문 바로 너머 복도도 안 된다
        x, z = r5.w(r5.L + 2, 0)
        p["pos"] = [x + 0.5, 1.0, z + 0.5]
        sim.tick(1)
        self.assertEqual(Sim.cell(p)[::2], r5.pad, "문 너머 복도")
        # 푼 방·로비로 돌아가는 건 괜찮다
        for (x, z) in (self.rooms[1].pad, (0, 5), self.rooms[3].w(1, 0)):
            p["pos"] = [x + 0.5, 1.0, z + 0.5]
            sim.tick(2)
            self.assertEqual(Sim.cell(p)[::2], (x, z), f"푼 쪽 ({x}, {z})에서 되돌려짐")
        # 방을 풀면 다음 방으로 가도 된다
        sim.scores[(r5.key, "fx")] = 1
        r6 = self.rooms[5]
        p["pos"] = [r6.pad[0] + 0.5, 1.0, r6.pad[1] + 0.5]
        sim.tick(2)
        self.assertEqual(Sim.cell(p)[::2], r6.pad)

    def test_teacher_can_go_anywhere(self):
        sim = self.fresh()
        t = sim.add_player(0, 1, 5, tags=("fx_intro", "teacher"))
        far = self.rooms[-1]
        for (x, y, z) in ((far.pad[0], 1, far.pad[1]), (30, 20, -100), (0, -3, 0)):
            t["pos"] = [x + 0.5, float(y), z + 0.5]
            sim.tick(1)
            self.assertEqual(Sim.cell(t), (x, y, z))
        self.assertEqual(self.backs(sim), [])

    def test_pit_and_keyhole_are_not_outside(self):
        """구덩이에 빠지면 예전처럼 그 방 금 발판으로(삐빅 없이), 열쇠 구멍에 발이 빠진 건 그대로."""
        for rid in ("4-1", "4-2", "1-8", "4-10"):
            with self.subTest(room=rid):
                r = self.room(rid)
                sim = self.fresh()
                self.reach(sim, r)
                x, z = sorted(r.pit_cells)[0]
                p = sim.add_player(x, -2, z, tags=("fx_intro", f"fx_in_{r.key}"))
                sim.tick(1)
                self.assertEqual(Sim.cell(p)[::2], r.pad)
                self.assertEqual(self.backs(sim), [], "구덩이인데 '삐빅'")
        r = self.rooms[0]
        sim = self.fresh()
        x, z = sorted(r.allowed)[0]
        p = sim.add_player(x, 0, z, tags=("fx_intro", f"fx_in_{r.key}"))
        sim.tick(2)
        self.assertEqual(Sim.cell(p), (x, 0, z), "열쇠 구멍에 선 아이가 끌려감")

    def test_every_walkable_spot_is_inside(self):
        """걸어서 갈 수 있는 모든 자리(모두 연 상태, 처음 상태)에서 되돌려지지 않는다."""
        for opened in (True, False):
            sim = self.fresh()
            if opened:
                self.open_everything(sim)
            spots = sorted(flood(sim, [(0, 1, 5)], area_boxes(self.funcs)))
            ps = [sim.add_player(x, y, z, tags=("fx_intro",)) for (x, y, z) in spots]
            sim.run("sys/bounds")
            moved = [s for s, p in zip(spots, ps) if Sim.cell(p) != s]
            self.assertEqual(moved, [], f"{'모두 연' if opened else '처음'} 상태에서 되돌려진 자리")
            self.assertGreater(len(spots), 100)

    def test_bounds_before_rooms_and_clear_items(self):
        play = self.funcs["sys/play"]
        first_room = next(i for i, l in enumerate(play) if l.startswith("function r/"))
        self.assertLess(play.index("function sys/bounds"), first_room, "되돌리기가 방 틱보다 늦음")
        self.assertIn("clear @a[tag=!teacher]", play, "아이 인벤토리를 비우지 않음")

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
            self.reach(sim, r)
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
                self.reach(sim, r)
                p = sim.add_player(r.pad[0], 1, r.pad[1], tags=("fx_intro",))  # 첫 인사는 이미 본 아이
                sim.tick(1)
                chat = [e[2] for e in sim.log if e[0] == "tellraw" and e[1]]
                self.assertEqual(len(chat), 1, f"{r.rid}: 들어갈 때 채팅이 한 줄이 아님 {chat}")
                self.assertNotIn(r.mission, chat[0])
                sim.tick(40)
                bars = [e[2] for e in sim.log if e[0] == "title" and e[1] and e[2].startswith("actionbar")]
                self.assertIn(f"actionbar §e{r.label} 목표§r {r.goal}", bars)
                self.assertTrue(all(b.startswith(f"actionbar §e{r.label} 목표") for b in bars),
                                f"{r.rid}: 다른 방 목표가 보임 {set(bars)}")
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
        for url in [start] + [r.guide for r in self.guide_rooms()] + [r.hint_guide for r in self.guide_rooms()]:
            self.assertTrue(url.startswith(prefix), url)
            self.assertIn(url[len(prefix):] + ".md", pxt["files"])

    def test_guide_text_is_short(self):
        """초1~4가 읽는 글: 줄마다 한 문단(마크다운이 줄을 붙이지 않게), 한 문단은 45자 이하, 미션 첫 화면은 7줄 이하."""
        def visible(t):
            return re.sub(r"``\|\|\w+:([^|]+)\|\|``", r"\1", t).replace("**", "")
        paths = ([training.GUIDE_START] + [training.guide_path(r) for r in self.guide_rooms()]
                 + [training.hint_path(r) for r in self.guide_rooms()])
        for path in paths:
            with open(os.path.join(GUIDE_REPO, path + ".md"), encoding="utf-8") as fp:
                lines = re.sub(r"```.*?```", "", fp.read(), flags=re.S).split("\n")
            for i, line in enumerate(lines):
                if not line.strip() or line.startswith(("#", "~hint")) or line == "hint~":
                    continue
                self.assertLessEqual(len(visible(line)), 45, f"{path}: 문단이 김 '{line}'")
                nxt = lines[i + 1] if i + 1 < len(lines) else ""
                if not re.match(r"\d+\. ", line):
                    self.assertFalse(nxt.strip(), f"{path}: 줄이 앞 줄에 붙어 버림 '{line}'")
        for rid, spec in guides.ROOMS.items():
            if rid not in guides.HANDWRITTEN:
                self.assertLessEqual(len(spec["dialog"]), 7, f"{rid}: 미션 첫 화면이 김")

    def test_guide_hints_hide_answers(self):
        """튜토리얼 꼴 검사, 그리고 힌트 코드에 정답을 그대로 쓰지 않았는지."""
        handwritten = {"1-1": ["pos(3, -1, 2)"],
                       "2-1": ["agent.move(FORWARD, 4)", "agent.move(FORWARD, 3)", "TurnDirection.Right"],
                       "4-1": ["index < 5"]}
        self.assertEqual(set(guides.HANDWRITTEN), set(handwritten))
        docs = [(training.GUIDE_START, None, [], "start")]
        for r in self.guide_rooms():
            spec = guides.ROOMS[r.rid]
            avoid = handwritten.get(r.rid) or spec["avoid"]
            docs.append((training.guide_path(r), r, avoid, "plain"))
            docs.append((training.hint_path(r), r, avoid, "hint"))
            if r.rid not in handwritten:
                self.assertTrue(spec["avoid"], f"{r.rid}: 정답 조각(avoid)이 비어 있음")
        for path, r, avoid, kind_of in docs:
            with open(os.path.join(GUIDE_REPO, path + ".md"), encoding="utf-8") as fp:
                md = fp.read()
            self.assertTrue(md.startswith("# "), path)
            self.assertEqual(md.count("```") % 2, 0, f"{path}: 코드 칸이 안 닫힘")
            self.assertEqual(md.count("~hint"), md.count("hint~"), path)
            self.assertGreaterEqual(len(re.findall(r"^## ", md, re.M)), 3, path)
            self.assertIn("▶", md, f"{path}: 실행 버튼 안내가 없음")
            self.assertNotIn("ESC", md, path)
            if r:
                tail = " (힌트판)" if kind_of == "hint" else ""
                self.assertEqual(md.splitlines()[0], f"# {r.label} {r.title}{tail}", path)
                self.assertIn(f"**{r.label} · {training.TRACKS[r.concept]['short']} · {r.title}**", md, path)
                if r.rid == "1-4":  # 월드 좌표 정답은 방 자리에 따라 바뀐다
                    x, _, z = re.search(r"월드 좌표 (-?\d+), 0, (-?\d+)", r.answer).group(0, 1, 2)[1:] + (None,)
                    avoid = avoid + [f"world({x}, 0, {z})"]
                tps = {(sign(a), sign(c)) for a, c in re.findall(r"player\.teleport\(pos\((-?\d+), 0, (-?\d+)\)\)", md)}
                want = {(sign(o[1]), sign(o[3])) for ops in r.solutions for o in flat(ops) if o[0] == "p_tp"}
                self.assertLessEqual(tps, want, f"{path}: 순간이동 힌트 방향이 방과 다름")
                self.assertIn("@showdialog", md, f"{path}: 미션 첫 화면이 없음")
            blocks = re.findall(r"```(\w+)\n(.*?)```", md, re.S)
            kinds = [k for k, _ in blocks]
            self.assertEqual(kinds.count("template"), 1, path)
            event = re.findall(r'player\.(onChat\("[^"]+"|onTravelled\(WALK)', dict(blocks)["template"])
            self.assertEqual(len(event), 1, path)
            for kind, code in blocks:
                self.assertIn(kind, ("template", "blocks", "ghost"), path)
                if kind_of != "plain":
                    self.assertNotEqual(kind, "ghost", path)
                elif kind == "blocks":  # 기본 가이드의 전구 힌트는 에이전트 준비 블록뿐
                    self.assertTrue(guides.prep_only(code.strip()), f"{path}: 기본 가이드 전구 힌트에 준비 말고 다른 코드")
                self.assertEqual(re.findall(r'player\.(onChat\("[^"]+"|onTravelled\(WALK)', code), event,
                                 f"{path}: 이벤트 블록이 다름")
                self.assertEqual(code.count("{"), code.count("}"), f"{path}: 괄호가 안 맞음")
                for a in avoid:
                    self.assertNotIn(a, code, f"{path}: 힌트에 정답 {a}")


    def test_plain_guides_drop_bulb_but_keep_toolbox(self):
        """기본 가이드: 전구 힌트(코드 예시)는 빼고, 도구 상자에 들어갈 블록은 힌트판과 똑같이(ghost 칸)."""
        def snippets(md):
            return [c for k, c in re.findall(r"```(\w+)\n(.*?)```", md, re.S) if k != "template"]
        for r in self.guide_rooms():
            with self.subTest(room=r.rid):
                with open(os.path.join(GUIDE_REPO, training.guide_path(r) + ".md"), encoding="utf-8") as fp:
                    plain = fp.read()
                with open(os.path.join(GUIDE_REPO, training.hint_path(r) + ".md"), encoding="utf-8") as fp:
                    hint = fp.read()
                self.assertEqual(snippets(plain), snippets(hint), "도구 상자 블록이 힌트판과 다름")
                if any(not guides.prep_only(c.strip()) for c in snippets(hint)):
                    self.assertIn("```ghost", plain, "기본 가이드에 ghost 칸이 없음")
                self.assertIn(guides.HELP_LINE, plain)
                self.assertNotIn(guides.HELP_LINE, hint)
                self.assertIn(guides.HINT_NOTE, hint)
                for part in re.split(r"(?m)^(?=## )", plain):
                    if "```blocks" not in part:
                        self.assertNotIn("전구", part, f"전구 힌트가 없는 단계에 '전구' 글: {part[:30]}")
                    self.assertNotRegex(part, r"(?m)^\s*\n\s*\n\s*\n", "빈 줄이 겹침")

    def test_teacher_opens_hint_guide(self):
        """guide/hint: 친 사람이 서 있는 방의 힌트판만 연다. 로비에서는 아무것도 안 연다."""
        sim = self.fresh()
        p = sim.add_player(0, 1, 5)
        sim.tick(3)

        def opened():
            return [e for e in sim.log if e[0] == "codebuilder"]
        n = len(opened())
        sim.run("guide/hint", ex=p)
        self.assertEqual(len(opened()), n, "로비에서 힌트판이 열림")
        for r in self.guide_rooms():
            self.reach(sim, r)
            p["pos"] = [r.pad[0] + 0.5, 1.0, r.pad[1] + 0.5]
            sim.tick(1)
            n = len(opened())
            sim.run("guide/hint", ex=p)
            self.assertEqual(opened()[n:], [("codebuilder", 0, r.hint_guide)], r.rid)


    # 답지 (v0.7.3)
    def test_answers_open_every_room(self):
        """답지에 그리는 정답 코드를 방 안에서 실행하면 틀림 없이 문이 열린다."""
        self.assertEqual(set(answers.ANSWERS), {r.rid for r in self.rooms})
        for r in self.rooms:
            ans = answers.ANSWERS[r.rid]
            if ans["code"][0] == "walk":
                continue
            with self.subTest(room=r.rid):
                sim = self.fresh()
                ops = []
                for n in answers.numbers(r.rid):
                    ops += answers.flatten(ans["code"], r, sim.get, n)
                self.assertTrue(solve(sim, r, ops), f"{r.rid}: 답지 코드로 열림 조건이 참이 안 됨")
                self.assertEqual(wrong_conds(sim, r), [], f"{r.rid}: 답지 코드인데 틀림 조건이 참")
                sim.run(f"r/{r.key}/tick")
                self.assertEqual(sim.scores.get((r.key, "fx")), 1, r.rid)
                self.assertTrue(door_open(sim, r), r.rid)

    def test_answer_for_walking_room(self):
        """걷는 방(3-2): 답지의 '블록 테스트'가 안전한 칸에서만 참이다."""
        r = next(x for x in self.rooms if x.rid == "3-2")
        code = answers.ANSWERS["3-2"]["code"]
        self.assertEqual(code[0], "walk")
        (cond, then), = code[1][0][1]
        self.assertEqual(then, [answers.say("안전!")])
        _, block, dx, dy, dz = cond
        sim = self.fresh()
        for (x, z) in r.field:
            self.assertEqual(sim.get(x + dx, 1 + dy, z + dz) == block, (x, z) in r.safe, (x, z))

    def test_answers_use_guide_commands(self):
        """답지의 이벤트 블록(채팅 명령, 숫자 칸)이 그 방 가이드의 시작 블록과 같다."""
        for r in self.guide_rooms():
            with open(os.path.join(GUIDE_REPO, training.guide_path(r) + ".md"), encoding="utf-8") as fp:
                template = re.search(r"```template\n(.*?)```", fp.read(), re.S).group(1)
            code = answers.ANSWERS[r.rid]["code"]
            if code[0] == "walk":
                self.assertIn("player.onTravelled(WALK", template, r.rid)
                continue
            m = re.search(r'player\.onChat\("([^"]+)", function \((\w*)\)', template)
            self.assertEqual((m.group(1), bool(m.group(2))), (code[1], code[2]), r.rid)
            for line in answers.ANSWERS[r.rid]["say"]:
                self.assertEqual(line.split()[0], code[1], r.rid)

    def test_answer_cards_draw_every_room(self):
        """연구원 답지 카드가 40개 방 모두 그려지고, 블록 수만큼 블록 칸이 있다."""
        import answer_sheet
        for r in self.out["path_rooms"]:
            card = answer_sheet.kid_card(r)
            self.assertIn(f"{r.label} ", card, r.rid)
            code = answers.ANSWERS[r.rid]["code"]
            self.assertEqual(card.count('class="b ') + card.count('class="b"') - card.count('class="b bot"'),
                             answers.count_blocks(code), r.rid)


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

    def test_final_answers_open_every_room(self):
        """최종 탈출 답지의 블록 코드를 그대로 실행하면 16개 방이 모두 열리고, 카드에 그 블록이 다 그려진다."""
        import answer_sheet
        rooms = [r for t in (1, 2, 3, 4) for r in self.out["wings"][t]] + self.out["seals"]
        self.assertEqual([r.rid for r in rooms], list(answers.FINAL))
        for r in rooms:
            with self.subTest(room=r.rid):
                code = answers.FINAL[r.rid]["code"]
                sim = self.fresh()
                ops = answers.flatten(code, r, sim.get)
                self.assertTrue(solve(sim, r, ops), "열림 조건이 안 맞음")
                self.assertEqual(wrong_conds(sim, r), [])
                sim.run(f"r/{r.key}/tick")
                self.assertEqual(sim.scores.get((r.key, "fx")), 1)
                self.assertTrue(door_open(sim, r))
                card = answer_sheet.final_card(r)
                self.assertEqual(card.count('class="b ') + card.count('class="b"') - card.count('class="b bot"'),
                                 answers.count_blocks(code))

    def test_final_answers_ignore_player_look(self):
        """플레이어가 동서남북 어디를 보고 실행해도 답지 블록 코드로 16개 방이 다 열린다."""
        for r in [r for t in (1, 2, 3, 4) for r in self.out["wings"][t]] + self.out["seals"]:
            for name, look in answers.DIRS.items():
                with self.subTest(room=r.rid, look=name):
                    sim = self.fresh()
                    ops = answers.flatten(answers.FINAL[r.rid]["code"], r, sim.get, look=look)
                    self.assertTrue(solve(sim, r, ops), "열림 조건이 안 맞음")

    @unittest.skipUnless(shutil.which("node"), "node가 없음")
    def test_copy_code_opens_every_room(self):
        """붙여 넣는 JavaScript를 node에서 실제로 실행한다: 네 방향, 발판 밖 출발, 에이전트 순간이동이 다르게 동작하는 경우까지."""
        import copy_code
        rooms = [r for t in (1, 2, 3, 4) for r in self.out["wings"][t]] + self.out["seals"]
        base = self.fresh()
        cases = [dict(room=r.rid, start=[r.pad[0] + off, 1, r.pad[1] + off], look=look, mode=mode)
                 for r in rooms for look in (180, -90, 0, 90) for off in (0, 1)
                 for mode in ("doc", "agent_relative", "dir_ignored")]
        data = dict(js=copy_code.script(rooms), cases=cases,
                    blocks=[[*k, v] for k, v in base.blocks.items()])
        run = subprocess.run(["node", "copy_code_runner.js"], input=json.dumps(data), capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr[-2000:])
        results = json.loads(run.stdout)
        self.assertEqual(len(results), len(cases))
        by_id = {r.rid: r for r in rooms}
        for case, placed in zip(cases, results):
            with self.subTest(**case):
                self.assertNotIsInstance(placed, str, placed)
                r, sim = by_id[case["room"]], self.fresh()
                for x, y, z, b, by_agent in placed:
                    if by_agent:  # 블록 놓기 블록은 명령이라 거부 블록에 안 막힌다
                        self.assertEqual(base.get(x, E.GUARD_Y, z), "allow", f"놓을 수 없는 칸 {(x, y, z)}")
                    sim.put(x, y, z, b)
                self.assertTrue(sim.cond(r.open_cond), "열림 조건이 안 맞음")
                self.assertEqual(wrong_conds(sim, r), [])
                sim.run(f"r/{r.key}/tick")
                self.assertTrue(door_open(sim, r))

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
