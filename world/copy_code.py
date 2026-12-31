# 최종 탈출 16개 방 정답(answers.FINAL)을 MakeCode에 통째로 붙여 넣는 JavaScript로 바꾸는 생성기
"""answer_sheet.py가 out/answers/최종탈출_전체_코드_복사용.txt로 쓴다.
방 이름(1-1, C-1 …)을 채팅에 치면 그 방 금 발판으로 옮긴 뒤 정답을 실행한다. 서 있던 자리와 보던 방향은 상관없다."""
import answers as A

ITEM = {"redstone_block": "REDSTONE_BLOCK", "oak_planks": "PLANKS_OAK", "glowstone": "GLOWSTONE",
        "diamond_block": "DIAMOND_BLOCK", "gold_block": "GOLD_BLOCK", "lapis_block": "LAPIS_LAZULI_BLOCK",
        "emerald_block": "EMERALD_BLOCK"}
MOVE = {"앞으로": "FORWARD", "위로": "UP", "아래로": "DOWN"}
TURN = {"왼쪽": "Left", "오른쪽": "Right"}
COMPASS = {"동쪽": ("EAST", -90), "서쪽": ("WEST", 90)}  # 각도는 agent.getOrientation() 문서 값

HEAD = """// 금 발판으로 이동
function goPad(x: number, z: number) {
    player.teleport(world(x, 1, z))
    loops.pause(500)
}
// 에이전트가 정해진 방향을 볼 때까지 돌기 (많아야 한 바퀴)
function faceTo(degree: number) {
    for (let i = 0; i < 4; i++) {
        if (agent.getOrientation() != degree) {
            agent.turn(TurnDirection.Right)
        }
    }
}
"""


def pos(p):
    return f"pos({p[0]}, {p[1]}, {p[2]})"


def lines(node, depth, loop=0):
    pad, k = "    " * depth, node[0]
    body = lambda nodes, lp=loop: [x for n in nodes for x in lines(n, depth + 1, lp)]
    if k == "repeat":
        v = f"index{loop or ''}"
        return [f"{pad}for (let {v} = 0; {v} < {node[1]}; {v}++) {{", *body(node[2], loop + 1), pad + "}"]
    if k == "if":
        (cond, then), = node[1]
        test = ("agent.detect(AgentDetection.Block, FORWARD)" if cond == ("detect", "앞으로")
                else f"blocks.testForBlock({ITEM[cond[1]]}, {pos(cond[2:])})")
        out = [f"{pad}if ({test}) {{", *body(then)]
        return out + ([pad + "} else {", *body(node[2])] if node[2] else []) + [pad + "}"]
    if k == "tp_dir":
        name, degree = COMPASS[node[1]]
        return [f"{pad}agent.teleport(pos(0, 0, 0), {name})", f"{pad}faceTo({degree})"]
    return [pad + {
        "get": lambda: f"agent.setItem({ITEM[node[1]]}, 64, {node[2]})",
        "tp_agent": lambda: "agent.teleportToPlayer()",
        "move": lambda: f"agent.move({MOVE[node[1]]}, {node[2]})",
        "turn": lambda: f"agent.turn(TurnDirection.{TURN[node[1]]})",
        "slot": lambda: f"agent.setSlot({node[1]})",
        "place": lambda: "agent.place(DOWN)",
        "put": lambda: f"blocks.place({ITEM[node[1]]}, {pos(node[2:])})",
        "ptp": lambda: f"player.teleport({pos(node[1:])})",
    }[k]()]


def script(rooms):
    out = HEAD
    for r in rooms:
        body = [x for n in A.FINAL[r.rid]["code"][3] for x in lines(n, 1)]
        out += "\n".join([f'player.onChat("{r.rid}", function () {{', f"    goPad({r.pad[0]}, {r.pad[1]})", *body, "})"]) + "\n"
    return out
