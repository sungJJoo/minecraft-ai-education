# 생성된 월드 함수를 작은 해석기로 돌려 방마다 정답 코드로 문이 열리는지 검사하는 테스트
import json
import math
import os
import re
import struct
import unittest
import zipfile

import build

KNOWN_BLOCKS = {
    "air", "smooth_stone", "polished_deepslate", "deepslate_bricks", "deepslate_tiles", "cobbled_deepslate",
    "iron_bars", "sea_lantern", "gold_block", "crying_obsidian", "glass", "redstone_lamp", "emerald_block",
    "cobblestone", "yellow_wool", "lime_wool", "purple_wool", "orange_wool", "light_blue_wool", "white_wool",
    "light_gray_wool", "red_wool", "blue_wool", "black_wool", "deny", "allow",
}


class World:
    def __init__(self, funcs):
        self.funcs = funcs
        self.blocks = {}

    def get(self, x, y, z):
        return self.blocks.get((x, y, z), "air")

    def run(self, name, depth=0):
        assert depth < 20
        for line in self.funcs[name]:
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if parts[0] == "fill":
                x1, y1, z1, x2, y2, z2 = map(int, parts[1:7])
                for x in range(x1, x2 + 1):
                    for y in range(y1, y2 + 1):
                        for z in range(z1, z2 + 1):
                            self.blocks[(x, y, z)] = parts[7]
            elif parts[0] == "setblock":
                x, y, z = map(int, parts[1:4])
                self.blocks[(x, y, z)] = parts[4]
            elif parts[0] == "function":
                self.run(parts[1], depth + 1)

    def cond(self, tokens, players=()):
        """execute 조건(if/unless block, if entity 볼륨)을 평가한다. 점수 조건은 통과로 본다."""
        i = 0
        while i < len(tokens):
            kind, what = tokens[i], tokens[i + 1]
            if what == "score":
                i += 6
                continue
            if what == "block":
                x, y, z = map(int, tokens[i + 2:i + 5])
                blk = tokens[i + 5]
                ok = self.get(x, y, z) == blk
                if (kind == "if") != ok:
                    return False
                i += 6
                continue
            if what == "entity":
                sel = parse_selector(tokens[i + 2])
                ok = any(in_volume(p, sel) for p in players)
                if (kind == "if") != ok:
                    return False
                i += 3
                continue
            raise ValueError(tokens[i:i + 3])
        return True


def parse_selector(text):
    inner = text[text.index("[") + 1:text.rindex("]")]
    out = {}
    for kv in inner.split(","):
        k, v = kv.split("=", 1)
        out[k] = v
    return out


def in_volume(pos, sel):
    x, y, z = pos
    return all(int(sel[a]) <= math.floor(v) <= int(sel[a]) + int(sel["d" + a]) for a, v in (("x", x), ("y", y), ("z", z)))


def load_funcs():
    base = os.path.join(build.OUT, "bp", build.BP_NAME, "functions")
    funcs = {}
    for root, _, files in os.walk(base):
        for f in files:
            if f.endswith(".mcfunction"):
                rel = os.path.relpath(os.path.join(root, f), base)[:-len(".mcfunction")]
                with open(os.path.join(root, f), encoding="utf-8") as fp:
                    funcs[rel.replace(os.sep, "/")] = [l for l in fp.read().splitlines() if l.strip()]
    return funcs


def trigger_tokens(funcs, room, fname=None):
    lines = funcs[fname or f"r/{room.key}/tick"]
    for line in lines:
        if line.startswith(f"execute if score {room.key} fx matches 0") and " run function " in line:
            return line[len("execute "):line.index(" run ")].split()
    raise AssertionError("열림 감지 줄이 없음 " + room.rid)


def simulate(world, room):
    """정답 동작을 실행한다. 놓은 칸 목록을 돌려준다."""
    px, pz = room.pad
    agent = None
    placed = []

    def step(actions):
        nonlocal agent
        for act in actions:
            op = act[0]
            if op == "place_rel":
                _, gx, dy, gz = act
                pos = (px + gx, 1 + dy, pz + gz)
                assert world.get(*pos) == "air", f"{room.rid}: 놓을 자리가 비어 있지 않음 {pos}"
                world.blocks[pos] = "redstone_block"
                placed.append(pos)
            elif op == "agent_start":
                agent = [px, pz, build.TRACKS[room.track]["d"]]
            elif op == "fwd":
                for _ in range(act[1]):
                    dx, dz = agent[2]
                    nx, nz = agent[0] + dx, agent[1] + dz
                    assert world.get(nx, 1, nz) == "air", f"{room.rid}: 에이전트가 막힘 ({nx},1,{nz})"
                    agent[0], agent[1] = nx, nz
            elif op == "right":
                dx, dz = agent[2]
                agent[2] = (-dz, dx)
            elif op == "place_down":
                pos = (agent[0], 0, agent[1])
                assert world.get(*pos) == "air", f"{room.rid}: 아래가 비어 있지 않음 {pos}"
                world.blocks[pos] = act[1]
                placed.append(pos)
            elif op == "repeat":
                for _ in range(act[1]):
                    step(act[2])
            else:
                raise ValueError(op)

    step(room.solution)
    return placed


class BuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rooms, cls.bp, cls.world_dir, cls.mcworld, cls.mcpack = build.main()
        cls.funcs = load_funcs()

    def fresh_world(self):
        w = World(self.funcs)
        w.run("setup")
        return w

    def test_function_references_exist(self):
        for name, lines in self.funcs.items():
            for line in lines:
                for ref in re.findall(r"\bfunction ([\w/]+)", line):
                    self.assertIn(ref, self.funcs, f"{name}: 없는 함수 {ref}")
        with open(os.path.join(self.bp, "functions", "tick.json")) as fp:
            for ref in json.load(fp)["values"]:
                self.assertIn(ref, self.funcs)

    def test_block_names_and_volumes(self):
        for name, lines in self.funcs.items():
            for line in lines:
                p = line.split()
                if p[0] == "fill":
                    self.assertIn(p[7], KNOWN_BLOCKS, line)
                    vol = 1
                    for a, b in ((1, 4), (2, 5), (3, 6)):
                        vol *= abs(int(p[b]) - int(p[a])) + 1
                    self.assertLessEqual(vol, 32768, line)
                elif p[0] == "setblock":
                    self.assertIn(p[4], KNOWN_BLOCKS, line)
                for blk in re.findall(r"(?:if|unless) block -?\d+ -?\d+ -?\d+ (\w+)", line):
                    self.assertIn(blk, KNOWN_BLOCKS, line)
                self.assertNotIn("None", line)
                for tag in re.findall(r"tag=!?([^,\]]+)", line):
                    self.assertRegex(tag, r"^\w+$", line)

    def test_builds_inside_ticking_areas(self):
        boxes = []
        for line in self.funcs["sys/areas"]:
            p = line.split()
            boxes.append(tuple(map(int, p[2:8])))
        self.assertLessEqual(len(boxes), 10)
        for (x1, _, z1, x2, _, z2) in boxes:
            chunks = (x2 // 16 - x1 // 16 + 1) * (z2 // 16 - z1 // 16 + 1)
            self.assertLessEqual(chunks, 100)
        w = self.fresh_world()
        for (x, y, z) in w.blocks:
            self.assertTrue(any(b[0] <= x <= b[3] and b[1] <= y <= b[4] and b[2] <= z <= b[5] for b in boxes),
                            f"건물 칸이 티킹 영역 밖 ({x},{y},{z})")

    def test_rooms_open_with_solution_only(self):
        for room in self.rooms:
            if room.rid == "3-2":
                continue
            w = self.fresh_world()
            tokens = trigger_tokens(self.funcs, room)
            self.assertFalse(w.cond(tokens), f"{room.rid}: 아무것도 안 했는데 열림")
            placed = simulate(w, room)
            self.assertTrue(placed, room.rid)
            self.assertTrue(w.cond(tokens), f"{room.rid}: 정답인데 감지 안 됨")
            if room.rid == "2-2":
                check = next(l for l in self.funcs["r/r22/check"] if "scoreboard players set tmp fx 1" in l)
                ctoks = check[len("execute "):check.index(" run ")].split()
                self.assertTrue(w.cond(ctoks), "2-2 정답 순서가 맞다고 판정되지 않음")
                # 순서를 바꾸면 틀림
                w2 = self.fresh_world()
                room_wrong = room.solution
                room.solution = [("agent_start",), ("fwd", 1), ("place_down", "blue_wool"), ("fwd", 1),
                                 ("place_down", "yellow_wool"), ("fwd", 1), ("place_down", "red_wool")]
                simulate(w2, room)
                room.solution = room_wrong
                self.assertTrue(w2.cond(tokens))
                self.assertFalse(w2.cond(ctoks), "2-2 틀린 순서도 맞다고 판정됨")
            # 다시 하기(state)를 돌리면 다시 닫힘
            w.run(f"r/{room.key}/state")
            self.assertFalse(w.cond(tokens), f"{room.rid}: 되돌리기 후에도 열림 조건이 남음")

    def test_door_blocks_then_opens(self):
        for room in self.rooms:
            w = self.fresh_world()
            x, z = room.w(room.L + 1, 0)
            self.assertEqual(w.get(x, 2, z), "iron_bars", room.rid)
            w.run(f"r/{room.key}/open")
            self.assertEqual(w.get(x, 2, z), "air", room.rid)
            ex, ez = room.w(0, 0)
            self.assertEqual(w.get(ex, 1, ez), "air", f"{room.rid}: 입구가 막힘")

    def test_hidden_path_room(self):
        room = next(r for r in self.rooms if r.rid == "3-2")
        w = self.fresh_world()
        safe = set(room.safe)
        for b in range(2, 7):
            for a in range(-2, 3):
                x, z = room.w(b, a)
                self.assertEqual(w.get(x, 0, z), "deepslate_tiles")
                self.assertEqual(w.get(x, -1, z), "gold_block" if (x, z) in safe else "cobblestone")
        # 안전한 칸이 발판에서 결승 줄까지 상하좌우로 이어지는지
        px, pz = room.pad
        frontier, seen = [(px, pz)], {(px, pz)}
        gx, gz = room.w(7, 0)
        goal_row = {room.w(7, a) for a in range(-2, 3)}
        reached = False
        while frontier:
            cx, cz = frontier.pop()
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (cx + dx, cz + dz)
                if n in goal_row:
                    reached = True
                if n in safe and n not in seen:
                    seen.add(n)
                    frontier.append(n)
        self.assertTrue(reached, "숨은 발판 길이 끊김")
        tokens = trigger_tokens(self.funcs, room)
        self.assertFalse(w.cond(tokens, players=[(px + 0.5, 1, pz + 0.5)]))
        self.assertTrue(w.cond(tokens, players=[(gx + 0.5, 1, gz + 0.5)]))

    def test_pad_teleports_center_on_pad(self):
        for room in self.rooms:
            line = next(l for l in self.funcs[f"r/{room.key}/tick"] if f"{build.START_PAD} run tp @s" in l)
            x, y, z = map(float, line.split(" run tp @s ")[1].split()[:3])
            self.assertEqual((math.floor(x), math.floor(z)), room.pad, room.rid)
            w = self.fresh_world()
            self.assertEqual(w.get(room.pad[0], 0, room.pad[1]), build.START_PAD, room.rid)

    def test_players_cannot_escape(self):
        """모든 문을 연 상태에서 스폰부터 걸어 다닐 수 있는 빈칸이 건물 밖으로 새지 않는지."""
        w = self.fresh_world()
        for r in self.rooms:
            w.run(f"r/{r.key}/open")
        start = (build.SPAWN[0], 1, build.SPAWN[2])
        seen, stack = {start}, [start]
        while stack:
            x, y, z = stack.pop()
            self.assertTrue(-5 <= y <= build.CEIL - 1 and abs(x) <= 100 and abs(z) <= 100,
                            f"건물 밖으로 나갈 수 있음 ({x},{y},{z})")
            for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                n = (x + d[0], y + d[1], z + d[2])
                if n not in seen and w.get(*n) in ("air",):
                    seen.add(n)
                    stack.append(n)
        # 모든 방 안쪽에 닿았는지
        for r in self.rooms:
            x, z = r.w(1, 0)
            self.assertIn((x, 1, z), seen, f"{r.rid}에 들어갈 수 없음")

    def test_every_block_protected_by_deny(self):
        w = self.fresh_world()
        allowed = set()
        for r in self.rooms:
            allowed |= set(r.holes) if hasattr(r, "holes") else set()
        columns = {(x, z) for (x, y, z), b in w.blocks.items() if y >= -3 and b != "air"}
        for (x, z) in columns:
            g = w.get(x, build.GUARD_Y, z)
            if (x, z) in allowed:
                self.assertEqual(g, "allow", f"열쇠 구멍 ({x},{z})에 허용 블록이 없음")
            else:
                self.assertEqual(g, "deny", f"보호 안 된 기둥 ({x},{z})")
        allow_cols = {(x, z) for (x, y, z), b in w.blocks.items() if b == "allow"}
        self.assertEqual(allow_cols, allowed, "열쇠 구멍이 아닌 곳에 허용 블록이 있음")

    def verify_ok(self, w):
        for line in self.funcs["sys/verify"]:
            if line.startswith("execute unless block"):
                toks = line[len("execute "):line.index(" run ")].split()
                if w.cond(toks):
                    return False
        return True

    def test_verify_detects_built_and_empty(self):
        self.assertTrue(self.verify_ok(self.fresh_world()), "다 지은 월드를 미완성으로 판정")
        self.assertFalse(self.verify_ok(World(self.funcs)), "빈 월드를 완성으로 판정")
        # 먼 방 하나(4-2)만 안 지어진 경우도 잡아야 한다
        w = World(self.funcs)
        for name in self.funcs:
            if name in ("build/lobby", "build/walls") or (name.startswith("r/") and name.endswith(("/build", "/state"))
                                                          and not name.startswith("r/r42/")):
                w.run(name)
        self.assertFalse(self.verify_ok(w), "방 하나가 빠졌는데 완성으로 판정")
        self.assertIn("execute if score built fx matches 0 if entity @a run function sys/boot", self.funcs["sys/tick"])
        self.assertNotIn("scoreboard players set built fx 1", self.funcs["setup"])

    def test_pack_files(self):
        with open(os.path.join(self.bp, "manifest.json"), encoding="utf-8") as fp:
            m = json.load(fp)
        self.assertEqual(m["header"]["uuid"], build.BP_UUID)
        with open(os.path.join(self.bp, "dialogue", "coding_escape.diag.json"), encoding="utf-8") as fp:
            self.assertEqual(len(json.load(fp)["minecraft:npc_dialogue"]["scenes"]), 5)
        with open(os.path.join(self.world_dir, "world_behavior_packs.json")) as fp:
            self.assertEqual(json.load(fp)[0]["pack_id"], build.BP_UUID)
        with zipfile.ZipFile(self.mcworld) as z:
            names = set(z.namelist())
        self.assertIn("level.dat", names)
        self.assertIn("levelname.txt", names)
        self.assertIn(f"behavior_packs/{build.BP_NAME}/manifest.json", names)
        self.assertIn(f"behavior_packs/{build.BP_NAME}/functions/setup.mcfunction", names)
        with zipfile.ZipFile(self.mcpack) as z:
            self.assertIn("manifest.json", z.namelist())

    def test_level_dat_roundtrip(self):
        with open(os.path.join(self.world_dir, "level.dat"), "rb") as fp:
            data = fp.read()
        ver, length = struct.unpack("<ii", data[:8])
        self.assertEqual(ver, 10)
        self.assertEqual(length, len(data) - 8)
        root, end = read_nbt(data, 8)
        self.assertEqual(end, len(data))
        self.assertEqual(root["Generator"], 2)
        self.assertEqual(root["GameType"], 2)
        self.assertEqual(root["commandsEnabled"], 1)
        self.assertEqual(json.loads(root["FlatWorldLayers"])["block_layers"][0]["block_name"], "minecraft:bedrock")
        self.assertEqual(root["lastOpenedWithVersion"], [1, 21, 0, 0, 0])


def read_nbt(data, pos):
    def rstr(p):
        n = struct.unpack_from("<H", data, p)[0]
        return data[p + 2:p + 2 + n].decode("utf-8"), p + 2 + n

    def payload(tag, p):
        fmt = {1: "<b", 3: "<i", 4: "<q", 5: "<f"}
        if tag in fmt:
            return struct.unpack_from(fmt[tag], data, p)[0], p + struct.calcsize(fmt[tag])
        if tag == 8:
            return rstr(p)
        if tag == 9:
            et, n = struct.unpack_from("<bi", data, p)
            p += 5
            out = []
            for _ in range(n):
                v, p = payload(et, p)
                out.append(v)
            return out, p
        if tag == 10:
            out = {}
            while True:
                t = data[p]
                p += 1
                if t == 0:
                    return out, p
                k, p = rstr(p)
                out[k], p = payload(t, p)
        raise ValueError(tag)

    assert data[pos] == 10
    _, p = rstr(pos + 1)
    return payload(10, p)


if __name__ == "__main__":
    unittest.main(verbosity=2)
