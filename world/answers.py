# 훈련소 40개 방과 최종 탈출 16개 방의 정답 코드(블록 단위)와, 그 코드를 방 안에서 실행해 보는 해석기(검사·답지용)
"""방마다 아이가 코드 빌더에서 만들 정답 블록을 적는다. answer_sheet.py가 이것으로 답지를 그리고,
test_worlds.py가 flatten()으로 이 코드를 시뮬레이터에서 실행해 문이 실제로 열리는지 본다.

블록 한 개 = 튜플 하나. 블록 이름은 시뮬레이터 이름(redstone_block 등)을 쓴다.
좌표는 MakeCode의 ~ 좌표(플레이어 기준, 방은 모두 북쪽 = -z를 본다)."""
import engine as E

# ---------------------------------------------------------------- 블록 만들기

def chat(cmd, *body, param=False):
    return ("chat", cmd, param, list(body))


def walk(*body):
    return ("walk", list(body))


def get(item, slot=1):
    return ("get", item, slot)


TP_AGENT = ("tp_agent",)
PLACE = ("place",)
LEFT, RIGHT = ("turn", "왼쪽"), ("turn", "오른쪽")


def fwd(n):
    return ("move", "앞으로", n)


def up(n):
    return ("move", "위로", n)


def down(n):
    return ("move", "아래로", n)


def slot(n):
    return ("slot", n)


def rep(n, *body):
    return ("repeat", n, list(body))


def if_(cond, then, *elifs, else_=None):
    """if_(조건, [블록...], (조건, [블록...]), ..., else_=[블록...])"""
    return ("if", [(cond, then)] + list(elifs), else_)


def put(block, x, y, z):
    return ("put", block, x, y, z)


def put_world(block, x, y, z):
    return ("put_world", block, x, y, z)


def ptp(x, y, z):
    return ("ptp", x, y, z)


def say(text):
    return ("say", text)


def detect(where):
    return ("detect", where)


def inspect_down(block):
    return ("inspect_down", block)


def test(block, x, y, z):
    return ("test", block, x, y, z)


def and_(a, b):
    return ("and", a, b)


def num(op, n):
    return ("num", op, n)


RED, OAK, GLOW = "redstone_block", "oak_planks", "glowstone"
RGB = [get("red_wool", 1), get("yellow_wool", 2), get("blue_wool", 3), TP_AGENT]


def agent(item, *body):
    return [get(item), TP_AGENT] + list(body)


def seal(found, block=RED):
    """판별 방: 발밑 두 칸 아래가 found면 발밑에 block."""
    return if_(test(found, 0, -2, 0), [put(block, 0, -1, 0)])


# ---------------------------------------------------------------- 40개 방 정답
# code: 이벤트 블록 하나. say: 금 발판에서 채팅에 칠 말(차례대로). None이면 걷는 방.

ANSWERS = {
    "1-1": dict(code=chat("열쇠", put(RED, 3, -1, 2)), say=["열쇠"]),
    "2-1": dict(code=chat("출발", *agent(RED, fwd(4), RIGHT, fwd(3), PLACE)), say=["출발"]),
    "4-1": dict(code=chat("다리", *agent(OAK, rep(5, fwd(1), PLACE))), say=["다리"]),
    "3-1": dict(code=chat("암호", if_(num("=", 8), [put(RED, 0, -1, -2)], else_=[say("틀렸어!")]), param=True),
                say=["암호 8"], note="다리 4개인 동물 2마리 → 4 × 2 = 8"),
    "1-2": dict(code=chat("열쇠", put(RED, 2, -1, 4), put(RED, 4, -1, 1)), say=["열쇠"]),
    "2-2": dict(code=chat("색깔", *RGB, fwd(1), slot(1), PLACE, fwd(1), slot(2), PLACE, fwd(1), slot(3), PLACE),
                say=["색깔"]),
    "4-2": dict(code=chat("다리", *agent(OAK, rep(12, fwd(1), PLACE))), say=["다리"]),
    "3-2": dict(code=walk(if_(test("gold_block", 0, -2, 0), [say("안전!")], else_=[say("위험!")])), say=None,
                note="'위험!'이 나오면 한 칸 돌아가서 옆 칸을 밟아 봐"),
    "1-3": dict(code=chat("열쇠", put(RED, 1, -1, 3)), say=["열쇠"]),
    "2-3": dict(code=chat("출발", *agent(RED, fwd(2), LEFT, fwd(3), RIGHT, fwd(2), PLACE)), say=["출발"],
                note="섞여 있던 블록의 순서만 바꾼 것"),
    "4-3": dict(code=chat("불", rep(10, ptp(0, 0, -1), put(GLOW, 0, -1, 0))), say=["불"]),
    "3-3": dict(code=chat("출발", *agent(RED, rep(10, if_(detect("앞으로"), [RIGHT], else_=[fwd(1)])), PLACE)),
                say=["출발"]),
    "1-4": dict(code=chat("열쇠", put_world(RED, 0, 0, -245)), say=["열쇠"],
                note="금 발판의 월드 좌표에서 x는 3을 더하고 z는 3을 뺀 자리"),
    "2-4": dict(code=chat("출발", *agent(RED, LEFT, fwd(2), LEFT, fwd(3), PLACE)), say=["출발"]),
    "4-4": dict(code=chat("울타리", *agent(OAK, fwd(1), rep(4, rep(3, PLACE, fwd(1)), RIGHT))), say=["울타리"]),
    "3-4": dict(code=chat("출발", *agent(RED, rep(6, fwd(1), if_(inspect_down("red_wool"), [LEFT]),
                                                 if_(inspect_down("blue_wool"), [RIGHT])), PLACE)),
                say=["출발"]),
    "1-5": dict(code=chat("보물", put(RED, 2, -1, 2)), say=["보물"], note="(2 − 1 + 1, −3 + 4 + 1) = (2, 2)"),
    "2-5": dict(code=chat("출발", *agent(RED, fwd(2), RIGHT, fwd(2), LEFT, fwd(3), LEFT, fwd(2), PLACE)),
                say=["출발"]),
    "4-5": dict(code=chat("탑", *agent(GLOW, fwd(2), rep(5, up(1), PLACE))), say=["탑"]),
    "3-5": dict(code=chat("판별", rep(6, ptp(0, 0, -2), seal("diamond_block"))), say=["판별"]),
    "1-6": dict(code=chat("열쇠", put(RED, -2, -1, 1), put(RED, 1, -1, -2)), say=["열쇠"]),
    "2-6": dict(code=chat("배달", *agent(RED, fwd(5), PLACE, RIGHT, RIGHT, fwd(4), PLACE)), say=["배달"]),
    "4-6": dict(code=chat("계단", *agent(OAK, rep(4, up(1), fwd(1), PLACE))), say=["계단"]),
    "3-6": dict(code=chat("신호", rep(5, ptp(0, 0, -2),
                                     if_(test("diamond_block", 0, -2, 0), [put(RED, 0, -1, 0)],
                                         (test("gold_block", 0, -2, 0), [put("lapis_block", 0, -1, 0)])))),
                say=["신호"]),
    "1-7": dict(code=chat("열쇠", put(RED, 2, 2, -1), put(RED, -1, 3, 1)), say=["열쇠"]),
    "2-7": dict(code=chat("색깔", *RGB, fwd(2), slot(1), PLACE, RIGHT, fwd(2), slot(2), PLACE,
                          LEFT, fwd(2), slot(3), PLACE), say=["색깔"]),
    "4-7": dict(code=chat("벽", *agent(GLOW, fwd(2), rep(3, rep(3, up(1), PLACE), fwd(1), down(3)))), say=["벽"]),
    "3-7": dict(code=chat("온도", if_(num(">", 30), [put(RED, 2, -1, -2)], else_=[put(RED, -2, -1, -2)]),
                          param=True),
                say=["온도 35", "온도 12"], note="35를 먼저, 12를 나중에"),
    "1-8": dict(code=chat("점프", rep(3, ptp(0, 0, -6))), say=["점프"]),
    "2-8": dict(code=chat("출발", *agent(RED, fwd(2), up(2), fwd(2), down(2), fwd(1), PLACE)), say=["출발"]),
    "4-8": dict(code=chat("무늬", rep(3, rep(3, ptp(0, 0, -2), put(GLOW, 0, -1, 0)), ptp(2, 0, 6))), say=["무늬"]),
    "3-8": dict(code=chat("판별", rep(5, ptp(0, 0, -2),
                                     if_(and_(test("diamond_block", 0, -2, 0), test("gold_block", 0, -3, 0)),
                                         [put(RED, 0, -1, 0)]))),
                say=["판별"]),
    "1-9": dict(code=chat("별", put(RED, 0, -1, -3), put(RED, -2, -1, -1), put(RED, 2, -1, -1),
                          put(RED, -1, -1, 2), put(RED, 1, -1, 2)), say=["별"]),
    "2-9": dict(code=chat("출발", *agent(RED, rep(4, fwd(1), RIGHT, fwd(1), LEFT), PLACE)), say=["출발"]),
    "4-9": dict(code=chat("울타리", *agent(OAK, fwd(1), rep(4, rep(5, PLACE, fwd(1)), RIGHT))), say=["울타리"]),
    "3-9": dict(code=chat("출발", *agent(RED, rep(13, if_(detect("앞으로"),
                                                         [if_(detect("왼쪽"), [RIGHT], else_=[LEFT])],
                                                         else_=[fwd(1)])), PLACE)),
                say=["출발"]),
    "1-10": dict(code=chat("암호", put(RED, -1, -1, -3), put(RED, -2, -1, 1), put(RED, 3, -1, -1)), say=["암호"]),
    "2-10": dict(code=chat("색깔", *RGB, fwd(3), slot(1), PLACE, RIGHT, fwd(3), slot(2), PLACE, LEFT, fwd(3),
                           RIGHT, fwd(2), slot(3), PLACE), say=["색깔"]),
    "4-10": dict(code=chat("다리", *agent(OAK, rep(3, rep(4, fwd(1), PLACE), fwd(1)))), say=["다리"]),
    "3-10": dict(code=chat("판별", rep(5, ptp(0, 0, -2), seal("diamond_block")), ptp(2, 0, 0),
                           seal("diamond_block"), rep(4, ptp(0, 0, 2), seal("diamond_block"))),
                 say=["판별"]),
}


# ---------------------------------------------------------------- 최종 탈출 16개 방 정답 (버전 A)
# 이 월드는 방마다 정해진 채팅 명령이 없어서 명령 이름은 예시다. goal: 할 일. note: 단서가 어디서 오는지 등.

# 최종 탈출은 날개마다 앞쪽이 달라서, 에이전트가 볼 방향을 코드에 정해 둔다(플레이어가 어디를 보든 같다)
DIRS = {"북쪽": (0, -1), "동쪽": (1, 0), "남쪽": (0, 1), "서쪽": (-1, 0)}


def tp_dir(d):
    return ("tp_dir", d)


def agent_dir(d, item, *body):
    return [get(item), TP_AGENT, tp_dir(d), *body]


FINAL = {
    "1-1": dict(goal="바닥 열쇠 구멍 두 곳과 공중에 빛나는 블록 바로 위에 놓기",
                code=chat("열쇠", put(RED, -2, -1, 1), put(RED, 3, -1, -2), put(RED, 1, 2, 2))),
    "1-2": dict(goal="대각선 타일 5칸을 레드스톤 블록으로 바꾸기",
                code=chat("점프", rep(5, ptp(1, 0, -2), put(RED, 0, -1, 0)))),
    "1-3": dict(goal="숨은 열쇠 칸에 놓기", code=chat("열쇠", put(RED, -2, -1, -3)),
                note="단서는 반복 날개 4-3 방에서 나온다"),
    "2-1": dict(goal="네 번 꺾이는 초록 길 끝 열쇠 구멍에 놓기",
                code=chat("출발", *agent_dir("동쪽", RED, fwd(3), LEFT, fwd(3), RIGHT, fwd(2), RIGHT, fwd(2), LEFT, fwd(2), PLACE))),
    "2-2": dict(goal="앞이 막히면 돌면서 길 끝까지 가서 놓기",
                code=chat("출발", *agent_dir("동쪽", RED, rep(12, if_(detect("앞으로"), [RIGHT], else_=[fwd(1)])), PLACE))),
    "2-3": dict(goal="열쇠 구멍 다섯 개 중 진짜에 놓기",
                code=chat("출발", *agent_dir("동쪽", RED, fwd(4), LEFT, fwd(3), RIGHT, fwd(2), PLACE)),
                note="단서는 좌표 날개 1-3 방에서 나온다"),
    "3-1": dict(goal="아래에 다이아몬드 블록이 있는 타일에만 놓기",
                code=chat("판별", rep(5, ptp(0, 0, 2), seal("diamond_block")))),
    "3-2": dict(goal="금 발판에 선 채로, 아래에 금 블록이 있는 타일에만 놓기",
                code=chat("판별", *[if_(test("gold_block", x, -2, z), [put(RED, x, -1, z)])
                                  for x, z in ((2, 2), (-2, 3), (0, 5), (3, 6), (-3, 7))])),
    "3-3": dict(goal="진짜 표시가 있는 타일에만 놓기", code=chat("판별", rep(6, ptp(0, 0, 2), seal("lapis_block"))),
                note="진짜 표시(청금석 블록) 단서는 에이전트 날개 2-3 방에서 나온다"),
    "4-1": dict(goal="판자와 발광석을 번갈아 놓아 10칸 다리 잇기",
                code=chat("다리", get(OAK, 1), get(GLOW, 2), TP_AGENT, tp_dir("서쪽"),
                          rep(5, fwd(1), slot(1), PLACE, fwd(1), slot(2), PLACE))),
    "4-2": dict(goal="한 층이 2칸인 4층 계단 짓기", code=chat("계단", *agent_dir("서쪽", OAK, rep(4, up(1), rep(2, fwd(1), PLACE))))),
    "4-3": dict(goal="초록 칸 위에 신호 탑 쌓기",
                code=chat("탑", get(OAK, 1), get(RED, 2), TP_AGENT, tp_dir("서쪽"), fwd(3), slot(1), rep(3, up(1), PLACE),
                          slot(2), up(1), PLACE),
                note="탑 층수와 블록 단서는 조건 날개 3-3 방에서 나온다"),
    "C-1": dict(goal="낭떠러지에 12칸 무늬 다리 잇기 (반복 날개 담당)",
                code=chat("다리", get(OAK, 1), get(GLOW, 2), TP_AGENT, tp_dir("동쪽"),
                          rep(4, slot(1), rep(2, fwd(1), PLACE), slot(2), fwd(1), PLACE)),
                note="무늬 단서는 반복 날개 4-3 방을 열면 모두에게 나온다"),
    "C-2": dict(goal="미로 끝 열쇠 구멍 세 개 중 진짜에 놓기 (에이전트 날개 담당)",
                code=chat("출발", *agent_dir("동쪽", RED, fwd(3), RIGHT, fwd(3), LEFT, fwd(4), LEFT, fwd(2), PLACE)),
                note="길 단서는 에이전트 날개 2-3 방을 열면 모두에게 나온다"),
    "C-3": dict(goal="봉인 후보 6곳을 드러내기 (좌표 날개 담당)",
                code=chat("봉인", *[put(RED, x, -1, z) for x, z in ((-2, -3), (1, -3), (3, -1), (-3, 1), (0, 2), (2, 3))]),
                note="좌표 단서는 좌표 날개 1-3 방을 열면 모두에게 나온다"),
    "C-4": dict(goal="봉인 6칸 중 진짜 4칸만 열기 (조건 날개 담당)",
                code=chat("판별", rep(6, ptp(2, 0, 0), seal("emerald_block"))),
                note="진짜 표시(에메랄드 블록) 단서는 조건 날개 3-3 방을 열면 모두에게 나온다"),
}
for _a in FINAL.values():
    _a["say"] = [_a["code"][1]]


def count_blocks(node):
    """답지 크기를 정할 때 쓰는 블록 수(이벤트 블록 포함)."""
    k = node[0]
    if k == "chat":
        return 1 + sum(count_blocks(b) for b in node[3])
    if k == "walk":
        return 1 + sum(count_blocks(b) for b in node[1])
    if k == "repeat":
        return 1 + sum(count_blocks(b) for b in node[2])
    if k == "if":
        n = len(node[1]) + (1 if node[2] else 0)
        return n + sum(count_blocks(b) for _, body in node[1] for b in body) + sum(
            count_blocks(b) for b in (node[2] or []))
    return 1


# ---------------------------------------------------------------- 해석기

def flatten(code, room, get_block, number=None, look=None):
    """정답 코드를 방 안에서 한 번 실행해, 시뮬레이터 동작 목록(engine.trace가 읽는 꼴)으로 편다.
    조건(감지·살펴보기·블록 테스트)은 get_block과 지금까지 놓은 블록으로 그때그때 판단한다.
    number는 채팅에 함께 친 숫자(num1). look은 실행할 때 플레이어가 보는 방향(없으면 방 앞쪽)."""
    pad = room.pad
    st = {"agent": None, "face": room.facing, "player": (pad[0], 1, pad[1]), "items": {}, "slot": 1}
    placed, ops = {}, []

    def blk(x, y, z):
        return placed.get((x, y, z)) or get_block(x, y, z)

    def ahead(face):
        x, y, z = st["agent"]
        return x + face[0], y, z + face[1]

    def cond(c):
        k = c[0]
        if k == "detect":
            face = st["face"] if c[1] == "앞으로" else E.turn_left(st["face"])
            return blk(*ahead(face)) != "air"
        if k == "inspect_down":
            x, y, z = st["agent"]
            return blk(x, y - 1, z) == c[1]
        if k == "test":
            x, y, z = st["player"]
            return blk(x + c[2], y + c[3], z + c[4]) == c[1]
        if k == "and":
            return cond(c[1]) and cond(c[2])
        if k == "num":
            return {"=": number == c[2], ">": number > c[2]}[c[1]]
        raise ValueError(c)

    def run(body):
        for node in body:
            k = node[0]
            if k == "get":
                st["items"][node[2]] = node[1]
            elif k == "tp_agent":
                st["agent"], st["face"] = st["player"], look or room.facing
                ops.append(("agent_start", st["face"]))
            elif k == "tp_dir":
                st["agent"], st["face"] = st["player"], DIRS[node[1]]
                ops.append(("agent_start", st["face"]))
            elif k == "move":
                for _ in range(node[2]):
                    x, y, z = st["agent"]
                    if node[1] == "앞으로":
                        st["agent"] = ahead(st["face"])
                        ops.append(("fwd", 1))
                    else:
                        dy = 1 if node[1] == "위로" else -1
                        st["agent"] = (x, y + dy, z)
                        ops.append(("up" if dy > 0 else "down", 1))
            elif k == "turn":
                turn = E.turn_left if node[1] == "왼쪽" else E.turn_right
                st["face"] = turn(st["face"])
                ops.append(("left",) if node[1] == "왼쪽" else ("right",))
            elif k == "slot":
                st["slot"] = node[1]
            elif k == "place":
                b = st["items"][st["slot"]]
                x, y, z = st["agent"]
                placed[(x, y - 1, z)] = b
                ops.append(("place_down", b))
            elif k == "repeat":
                for _ in range(node[1]):
                    run(node[2])
            elif k == "if":
                for c, then in node[1]:
                    if cond(c):
                        run(then)
                        break
                else:
                    run(node[2] or [])
            elif k == "put":
                x, y, z = st["player"]
                placed[(x + node[2], y + node[3], z + node[4])] = node[1]
                ops.append(("p_place", node[2], node[3], node[4], node[1]))
            elif k == "put_world":
                placed[(node[2], node[3], node[4])] = node[1]
                ops.append(("p_abs", node[2], node[3], node[4], node[1]))
            elif k == "ptp":
                x, y, z = st["player"]
                st["player"] = (x + node[1], y + node[2], z + node[3])
                ops.append(("p_tp", node[1], node[2], node[3]))
            elif k == "say":
                pass
            else:
                raise ValueError(node)

    assert code[0] == "chat", "걷는 방은 flatten으로 못 돌린다"
    run(code[3])
    return ops


def numbers(rid):
    """채팅에 칠 말에서 숫자만(없으면 None). 예: ['온도 35', '온도 12'] → [35, 12]"""
    out = []
    for line in ANSWERS[rid]["say"] or []:
        parts = line.split()
        out.append(int(parts[1]) if len(parts) > 1 else None)
    return out
