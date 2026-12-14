# 훈련소 인쇄용 활동지(A4) 생성기: 공통 '코드 실행 4단계' 카드와 방별 지도·빈칸 코드 쪽을 만든다
"""python3 worksheet.py → out/worksheet/훈련소_활동지_시안.html

모양은 마인크래프트 화면 요소(회색 창, 인벤토리 칸, 핫바, 액션바 글씨, 툴팁)를 본떠 새로 그린 것이다.
게임의 실제 텍스처·로고는 쓰지 않는다. 픽셀 글꼴은 갈무리(Galmuri, SIL OFL).
방 지도는 생성기가 실제로 지은 블록(검사용 Sim으로 setup을 돌린 결과)에서 그린다.
정답 숫자는 쓰지 않는다: 아이가 지도에서 세어 빈칸에 쓴다."""
import html
import os
import random
from urllib.parse import quote

import engine as E
import training
from test_worlds import Sim, load_funcs, use

GALMURI = "https://cdn.jsdelivr.net/npm/galmuri@2.40.3/dist/galmuri.css"
# MakeCode for Minecraft 블록 색(대략)
C = {"player": "#0078d7", "blocks": "#5c9c26", "agent": "#d83b01", "loops": "#107c10", "logic": "#00838f"}
CELL = 24  # 지도 한 칸(텍스처 8×8 픽셀)
# 개념 이름과 툴팁 글씨 색(마인크래프트 글자 색 코드: 하늘 §b, 금 §6, 연보라 §d, 연두 §a)
CONCEPT = {1: ("좌표", "#55ffff"), 2: ("에이전트", "#ffaa00"), 3: ("조건", "#ff55ff"), 4: ("반복", "#55ff55")}


# ---------------------------------------------------------------- 픽셀 그림 도구

def shade(hex_color, k):
    """색을 k만큼 밝게(+) 또는 어둡게(-)."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    f = (lambda v: min(255, int(v + (255 - v) * k))) if k > 0 else (lambda v: max(0, int(v * (1 + k))))
    return f"#{f(r):02x}{f(g):02x}{f(b):02x}"


def tex(pid, base, seed, kind="noise"):
    """8×8 픽셀 텍스처 패턴(지도 한 칸). kind: noise, wool, bevel(금 블록처럼 가장자리 밝고 어둡게), frame(테두리 진하게)."""
    rnd = random.Random(seed)
    p = CELL / 8
    out = [f'<pattern id="{pid}" width="{CELL}" height="{CELL}" patternUnits="userSpaceOnUse">']
    for y in range(8):
        for x in range(8):
            k = rnd.choice((-.08, -.04, 0, 0, .04, .08))
            if kind == "wool" and (x + y) % 3 == 0:
                k -= .1
            if kind == "bevel":
                k = .45 if x == 0 or y == 0 else -.3 if x == 7 or y == 7 else (.25 if (x, y) in ((2, 2), (3, 2), (2, 3)) else k)
            if kind == "frame" and (x in (0, 7) or y in (0, 7)):
                k = -.18
            out.append(f'<rect x="{x * p}" y="{y * p}" width="{p}" height="{p}" fill="{shade(base, k)}"/>')
    out.append("</pattern>")
    return "".join(out)


def sprite(rows, pal, size):
    """글자 그림(줄 목록) → SVG. '.'은 빈칸. 가로로 같은 색은 한 사각형으로 묶는다."""
    h, w = len(rows), max(len(r) for r in rows)
    out = [f'<svg viewBox="0 0 {w} {h}" width="{size * w / max(w, h):.0f}" height="{size * h / max(w, h):.0f}" '
           f'class="px" aria-hidden="true">']
    for y, row in enumerate(rows):
        x = 0
        while x < len(row):
            ch = row[x]
            n = 1
            while x + n < len(row) and row[x + n] == ch:
                n += 1
            if ch != ".":
                out.append(f'<rect x="{x}" y="{y}" width="{n}" height="1" fill="{pal[ch]}"/>')
            x += n
    out.append("</svg>")
    return "".join(out)


def block_icon(base, size, seed=1):
    """금 블록 같은 네모 블록 아이콘(16×16, 가장자리 밝고 어둡게)."""
    rnd = random.Random(seed)
    rows, pal = [], {}
    for y in range(16):
        row = ""
        for x in range(16):
            if x in (0, 15) or y in (0, 15):
                k = .5 if x == 0 or y == 0 else -.35
            elif x in (1, 14) or y in (1, 14):
                k = .25 if x == 1 or y == 1 else -.2
            else:
                k = rnd.choice((-.06, 0, 0, .06))
            ch = chr(65 + len(pal)) if shade(base, k) not in pal.values() else next(c for c, v in pal.items() if v == shade(base, k))
            pal[ch] = shade(base, k)
            row += ch
        rows.append(row)
    return sprite(rows, pal, size)


ARROW = ["...kk...", "..kwwk..", ".kwwwwk.", "kwwwwwwk", "kkkwwkkk", "..kwwk..", "..kwwk..", "..kkkk.."]
SPARK = ["..a..", "..a..", "aabaa", "..a..", "..a.."]
EMERALD = ["....kkkk....", "...kGGgGk...", "..kGGggGGk..", ".kGgggggGGk.", "kGgggLggggGk", "kGggLLLgggGk",
           "kGgggLggggGk", "kGGgggggggGk", ".kGGgggggGk.", "..kGGgggGk..", "...kGGGGk...", "....kkkk...."]
EMERALD_PAL = {"k": "#0b3d20", "G": "#17a34a", "g": "#41d77a", "L": "#c8ffd9"}
ANIMAL = ["............PPPPPP", "............PPkPPP", ".PPPPPPPPPPPpppppS", "ppppppppppppppppSS", "pppppppppppppppppp",
          "pppppppppppppppp..", "pppppppppppppppp..", ".pppppppppppppp...", ".dd.dd......dd.dd.", ".dd.dd......dd.dd.",
          ".dd.dd......dd.dd."]
ANIMAL_PAL = {"P": "#f7b6c8", "p": "#f093ad", "S": "#d4607f", "k": "#1b1b1b", "d": "#7a3b4a"}


def spark_at(cx, cy, s, color):
    pal = {"a": color, "b": "#ffffff"}
    out = []
    for y, row in enumerate(SPARK):
        for x, ch in enumerate(row):
            if ch != ".":
                out.append(f'<rect x="{cx + (x - 2) * s}" y="{cy + (y - 2) * s}" width="{s}" height="{s}" fill="{pal[ch]}"/>')
    return "".join(out)


def arrow_at(cx, cy, s):
    pal = {"k": "#1b1b1b", "w": "#ffffff"}
    return "".join(f'<rect x="{cx + (x - 4) * s}" y="{cy + (y - 4) * s}" width="{s}" height="{s}" fill="{pal[ch]}"/>'
                   for y, row in enumerate(ARROW) for x, ch in enumerate(row) if ch != ".")


def bg_svg(kind):
    """머리 띠 배경(흙 + 풀) 데이터 주소. 16×16 픽셀, 화면에서 3배로 키운다."""
    rnd = random.Random(7 if kind == "dirt" else 8)
    cells = []
    for y in range(16):
        for x in range(16):
            if kind == "dirt":
                c = rnd.choice(("#866043", "#866043", "#79553a", "#96704e", "#6c4a30", "#8f6a4a"))
            else:
                depth = 3 + (rnd.random() < .45) + (rnd.random() < .25) + (x % 5 == 0)
                if y >= depth:
                    continue
                c = rnd.choice(("#5d9c32", "#6aad3a", "#4f8a2a", "#7cbd4b"))
            cells.append(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{c}"/>')
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" shape-rendering="crispEdges">{"".join(cells)}</svg>'
    return "data:image/svg+xml," + quote(svg)


# ---------------------------------------------------------------- 지도 텍스처

TEX = [("t-floor", "#c9c9c4", 1, "frame"), ("t-wall", "#7bc043", 2, "noise"), ("t-gold", "#f8d12f", 3, "bevel"),
       ("t-yellow", "#f2d531", 4, "wool"), ("t-lblue", "#6cc3ef", 5, "wool"), ("t-orange", "#f39a2b", 6, "wool"),
       ("t-pink", "#f4a3c0", 7, "wool"), ("t-white", "#f4f4f4", 8, "wool"), ("t-lgray", "#b9b9b9", 9, "wool"),
       ("t-lime", "#74c22a", 10, "wool"), ("t-pit", "#2f3039", 11, "noise"), ("t-cry", "#2a1245", 12, "noise"),
       ("t-low", "#8e8e88", 13, "bevel")]
TILE = {"smooth_stone": "t-floor", "yellow_wool": "t-yellow", "light_blue_wool": "t-lblue", "orange_wool": "t-orange",
        "pink_wool": "t-pink", "white_wool": "t-white", "light_gray_wool": "t-lgray", "lime_wool": "t-lime",
        "gold_block": "t-gold", "crying_obsidian": "t-cry"}


def defs():
    cry = "".join(f'<rect x="{x * 3}" y="{y * 3}" width="3" height="3" fill="#a335ee"/>' for (x, y) in ((1, 2), (5, 1), (3, 5), (6, 6)))
    return (f'<svg width="0" height="0" style="position:absolute"><defs>{"".join(tex(*t) for t in TEX)}'
            f'<pattern id="t-cry2" width="{CELL}" height="{CELL}" patternUnits="userSpaceOnUse">'
            f'<rect width="{CELL}" height="{CELL}" fill="url(#t-cry)"/>{cry}</pattern>'
            f'<radialGradient id="glow"><stop offset="0" stop-color="#ffffff"/><stop offset=".45" stop-color="#bff3ec"/>'
            f'<stop offset="1" stop-color="#3d8f86"/></radialGradient></defs></svg>')


def swatch(fill, extra=""):
    return f'<svg viewBox="0 0 {CELL} {CELL}" class="sw" aria-hidden="true"><rect width="{CELL}" height="{CELL}" fill="{fill}"/>{extra}</svg>'


def keyhole(X, Y):
    return (f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="#141418"/>'
            f'<rect x="{X + 3}" y="{Y + 3}" width="{CELL - 6}" height="{CELL - 6}" fill="url(#glow)"/>')


# ---------------------------------------------------------------- 방 지도

def room_map(sim, r):
    """북쪽(문)이 위. 열 = 서→동(a), 줄 = 북→남(b)."""
    cols = list(range(-r.hw - 1, r.hw + 2))
    rows = list(range(r.L + 1, -1, -1))
    w, h = len(cols) * CELL, len(rows) * CELL
    top = CELL  # 위 '문' 글자 자리(텍스처가 칸에 맞게 CELL 배수)
    out = [f'<svg class="map px" viewBox="0 0 {w} {h + 2 * CELL}" role="img" aria-label="{html.escape(r.label)} 지도">']
    pad = None

    def hole(b, a):
        x, z = r.w(b, a)
        return sim.get(x, 0, z) == "air" and sim.get(x, -1, z) != E.W.style.key_glow

    for i, b in enumerate(rows):
        for j, a in enumerate(cols):
            x, z = r.w(b, a)
            X, Y = j * CELL, top + i * CELL
            y0, y1 = sim.get(x, 0, z), sim.get(x, 1, z)
            cell = f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="url(#%s)"/>'
            if b in (0, r.L + 1) or abs(a) == r.hw + 1:  # 벽 줄
                if y1 == "iron_bars":
                    out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="#3b3d42"/>')
                    out += [f'<rect x="{X + k}" y="{Y}" width="3" height="{CELL}" fill="#b8bec7"/>' for k in (3, 10, 17)]
                elif y1 == "air":  # 입구
                    out.append(cell % "t-floor")
                else:
                    out.append(cell % "t-wall")
                continue
            if y0 == "air":
                out.append(cell % "t-pit" if hole(b, a) else keyhole(X, Y))
                continue
            out.append(cell % ("t-cry2" if y0 == "crying_obsidian" else TILE.get(y0, "t-floor")))
            if y1 != "air":  # 낮은 벽
                out.append(f'<rect x="{X + 1}" y="{Y + 1}" width="{CELL - 2}" height="{CELL - 2}" fill="url(#t-low)"/>')
            if (x, z) == r.pad:
                pad = (X, Y)
    pit = [i for i, b in enumerate(rows) if all(hole(b, a) for a in range(-r.hw, r.hw + 1))]
    if pit:
        cy = top + (pit[0] + pit[-1] + 1) * CELL / 2
        out.append(f'<text x="{w / 2}" y="{cy + 6}" class="pit">구덩이</text>')
    X, Y = pad
    out.append(arrow_at(X + CELL / 2, Y + CELL / 2, 2.5))
    for (dx, dy, c) in ((-13, -12, "#3ee03e"), (14, -10, "#fff35a"), (-11, 14, "#fff35a"), (13, 13, "#3ee03e")):
        out.append(spark_at(X + CELL / 2 + dx, Y + CELL / 2 + dy, 1.6, c))
    out.append(f'<text x="{w / 2}" y="{top - 7}" class="lab">문 (앞)</text>')
    out.append(f'<text x="{w / 2}" y="{top + h + 17}" class="lab">입구</text>')
    out.append("</svg>")
    return "".join(out)


# ---------------------------------------------------------------- 블록 코드 모양(실제 MakeCode 화면처럼)

def blk(cat, text, kids=None, tail=None, tail_kids=()):
    """MakeCode 모양 블록. kids가 있으면 C자 블록(안쪽에 끼우는 블록), tail은 '아니면' 칸과 그 안 블록."""
    if kids is None:
        return f'<div class="b" style="--c:{C[cat]}">{text}</div>'
    inner = "".join(kids)
    end = (f'<div class="b mid" style="--c:{C[cat]}">{tail}</div><div class="in">{"".join(tail_kids)}</div>'
           if tail else "")
    return (f'<div class="cb" style="--c:{C[cat]}"><div class="b top">{text}</div><div class="in">{inner}</div>'
            f'{end}<div class="b bot"></div></div>')


def on_chat(cmd, kids, arg=""):
    return blk("player", f'다음 채팅명령어를 입력하면 <span class="sl txt">{cmd}</span>{arg}', kids)


def slot():
    """코드 블록 안 빈칸(MakeCode 숫자 칸)."""
    return '<span class="sl empty"></span>'


def box(w=1):
    """글 사이 빈칸 = 인벤토리 칸. w는 칸 수."""
    return f'<span class="inv" style="--n:{w}"></span>'


# ---------------------------------------------------------------- 방별 글

def rooms_content():
    """1~4번 방 활동지 글. 숫자 정답은 빈칸."""
    get = lambda item: blk("agent", f'에이전트가 블록 또는 아이템 가져오기 <span class="sl txt">{item}</span> 1번 칸')
    tp = blk("agent", "에이전트가 플레이어에게 텔레포트")
    return {
        "1-1": dict(
            cmd="열쇠",
            mission="바닥의 금 블록이 <b>(0, 0)</b>이야. 노란 줄이 가로, 하늘색 줄이 세로. "
                    "빛나는 열쇠 구멍 <b>(3, 2)</b>에 블록을 놓으면 문이 열려!",
            think=["지도에서 금 블록부터 <b>노란 줄</b>을 따라 3칸, <b>하늘색 줄</b>을 따라 2칸 세어 봐. 열쇠 구멍에 동그라미!",
                   f"높이는 왜 <b>-1</b>일까? 바닥은 내 발보다 {box()} 칸 아래에 있어."],
            code=on_chat("열쇠", [blk("blocks", f'블록 놓기 <span class="sl txt">레드스톤 블록</span> 위치 '
                                              f'~{slot()} ~<span class="sl val">-1</span> ~{slot()}')])),
        "2-1": dict(
            cmd="출발",
            mission="초록 길을 따라 에이전트를 보내서, 길 끝 열쇠 구멍에 블록을 놓아. "
                    "금 발판에 서면 문 쪽(위)을 봐. 에이전트도 그쪽을 보고 출발해.",
            think=["지도의 초록 길 위에 연필로 화살표를 그려 봐.",
                   f"앞으로 {box()} 칸 → ( 왼쪽 / 오른쪽 ) 돌기 → 앞으로 {box()} 칸 → 아래에 놓기"],
            code=on_chat("출발", [get("레드스톤 블록"), tp,
                                 blk("agent", f"에이전트가 이동 앞으로 {slot()}"),
                                 blk("agent", f'에이전트가 회전 <span class="sl empty wide"></span>'),
                                 blk("agent", f"에이전트가 이동 앞으로 {slot()}"),
                                 blk("agent", "에이전트가 블록놓기 아래로")])),
        "4-1": dict(
            cmd="다리",
            mission="구덩이 위 다리가 끊어졌어! 에이전트가 판자를 한 칸씩 놓아서 다리를 이어야 해. "
                    "'앞으로 1, 아래에 놓기'를 몇 번 해야 할까?",
            think=[f"지도에서 구덩이를 세어 봐. 앞으로 {box()} 칸이야.",
                   f"'앞으로 1, 아래에 놓기'를 {box()} 번 → <b>반복</b> 블록으로 감싸면 한 번만 쓰면 돼!"],
            code=on_chat("다리", [get("참나무 판자"), tp,
                                 blk("loops", f"반복 {slot()} 번", [blk("agent", "에이전트가 이동 앞으로 1"),
                                                                 blk("agent", "에이전트가 블록놓기 아래로")])])),
        "3-1": dict(
            cmd="암호 ?",
            mission="탐정 부엉이의 수수께끼! <b>'다리가 4개인 동물 2마리, 다리는 모두 몇 개?'</b> "
                    "정답을 치면 열쇠 구멍에 블록이 놓이고, 틀리면 '틀렸어!'가 나와.",
            think=[f"그림의 다리를 세어 봐. 모두 {box()} 개.<div class='ani'>{sprite(ANIMAL, ANIMAL_PAL, 72)}"
                   f"{sprite(ANIMAL, ANIMAL_PAL, 72)}</div>",
                   f"일부러 틀린 숫자를 쳐 보면 무슨 말이 나올까? {box(4)}"],
            code=on_chat("암호", [blk("logic", f'만약 <span class="sl txt">num1</span> = {slot()} 이면',
                                     [blk("blocks", '블록 놓기 <span class="sl txt">레드스톤 블록</span> 위치 '
                                                    '~<span class="sl val">0</span> ~<span class="sl val">-1</span> '
                                                    '~<span class="sl val">-2</span>')],
                                     tail="아니면",
                                     tail_kids=[blk("player", '말하기 <span class="sl txt">틀렸어!</span>')])],
                         arg=' <span class="sl txt">num1</span>')),
    }


# ---------------------------------------------------------------- 쪽 조각

def kbd(k):
    return f'<span class="kbd">{k}</span>'


def mini_code():
    return '<span class="mc"><i style="--c:#0078d7"></i><i style="--c:#5c9c26"></i></span><span class="run">▶</span>'


def chat_bar(text):
    return f'<span class="chat">{text}<i></i></span>'


def steps(cmd):
    """핫바 모양 실행 4단계 + 선생님 확인 칸."""
    items = [(block_icon("#f8d12f", 30, 3), "금 발판 위에 서기"),
             (kbd("C"), "가이드 보기"),
             (mini_code(), "블록 맞추고 ▶"),
             (chat_bar(cmd), f"T 키 → {cmd}")]
    cells = "".join(f'<li><span class="ck"></span><span class="ico">{i}</span><span>{t}</span></li>' for i, t in items)
    return (f'<ol class="hotbar">{cells}<li class="tc"><span class="ico">{sprite(EMERALD, EMERALD_PAL, 30)}</span>'
            f'<span>선생님 확인</span></li></ol>')


def header(kicker, title, name=None, badge=""):
    sub = f'<span class="nm">{html.escape(name)}</span>' if name else ""
    return (f'<header class="hd"><div><p class="kick">{kicker}</p><h2>{title}{sub}</h2></div>{badge}</header>')


def room_sheet(sim, r, c):
    zone = training.ZONES[r.zone - 1][0]
    cname, ccol = CONCEPT[r.concept]
    badge = (f'<div class="tip"><b style="color:{ccol}">{cname}</b><span>{"★" * r.stars}</span>'
             f'<small>구역 {r.zone} · {zone}</small></div>')
    think = "".join(f'<li><span class="num">{i}</span><div>{t}</div></li>' for i, t in enumerate(c["think"], 1))
    glow = f'<rect x="3" y="3" width="{CELL - 6}" height="{CELL - 6}" fill="url(#glow)"/>'
    legend = (f'{swatch("url(#t-gold)")}금 발판(나) {swatch("#141418", glow)}열쇠 구멍 '
              f'{swatch("url(#t-cry2)")}다시 하기')
    return f"""
<section class="sheet">
  {header("연구원 훈련소 활동지", r.label, r.title, badge)}
  <p class="who">이름 <span class="line"></span> 날짜 <span class="line short"></span></p>
  <div class="two">
    <div class="win"><p class="wt">위에서 본 방</p>{room_map(sim, r)}<p class="legend">{legend}</p></div>
    <div class="col">
      <div class="win"><p class="wt">미션</p><p class="paper">{c['mission']}</p></div>
      <div class="win"><p class="wt">생각해 보기</p><ol class="think">{think}</ol></div>
    </div>
  </div>
  <div class="win"><p class="wt">내 코드 <small>빈칸은 지도를 보고 채워!</small></p><div class="ws">{c['code']}</div></div>
  <footer>{steps(c['cmd'])}</footer>
</section>"""


def pad_scene():
    """금 발판 위의 나(위에서 본 3×3)."""
    t = [f'<rect x="{j * CELL}" y="{i * CELL}" width="{CELL}" height="{CELL}" fill="url(#{"t-gold" if (i, j) == (1, 1) else "t-floor"})"/>'
         for i in range(3) for j in range(3)]
    t.append(arrow_at(CELL * 1.5, CELL * 1.5, 2.5))
    t += [spark_at(CELL * 1.5 + dx, CELL * 1.5 + dy, 1.6, c)
          for (dx, dy, c) in ((-13, -12, "#3ee03e"), (14, -10, "#fff35a"), (-11, 14, "#fff35a"), (13, 13, "#3ee03e"))]
    return f'<svg viewBox="0 0 {3 * CELL} {3 * CELL}" class="px scene" aria-label="금 발판 위에 선 나">{"".join(t)}</svg>'


def common_sheet():
    cards = [
        ("금 발판 위에 서기", pad_scene(),
         "반짝이는 <b>금 블록</b>이 내 자리야. 코드는 꼭 여기서 실행해! 방에 처음 들어오면 저절로 옮겨져."),
        ("C 키로 가이드 보기", f'<span class="big">{kbd("C")}</span>',
         "<b>C</b> 키를 누르면 코드 빌더가 열리고 이 방 가이드가 나와. 닫았으면 다시 <b>C</b>!"),
        ("블록 맞추고 ▶ 누르기",
         '<div class="mini">' + blk("player", '다음 채팅명령어를 입력하면 <span class="sl txt">열쇠</span>',
                                    [blk("blocks", "블록 놓기 …")]) + '<span class="run big">▶</span></div>',
         "가이드 순서대로 블록을 끼우고, 오른쪽 아래 초록 <b>▶</b>를 눌러. 전구 힌트의 숫자는 <b>예시</b>야."),
        ("T 키 → 명령어 치기", f'<span class="big">{kbd("T")}</span>{chat_bar("열쇠")}',
         "<b>T</b> 키로 채팅창을 열고 코드에 쓴 명령어를 똑같이 쳐. 방마다 명령어가 달라(열쇠, 출발, 다리…)."),
    ]
    cs = "".join(f'<li class="win card"><p class="wt"><span class="num">{i}</span>{t}</p><div class="art">{p}</div>'
                 f'<p class="paper">{d}</p></li>' for i, (t, p, d) in enumerate(cards, 1))
    checks = ["<b>금 발판</b> 위에 서 있었나요?",
              "채팅에 친 글자가 코드의 명령어와 <b>똑같나요?</b> (띄어쓰기도!)",
              "코드를 고친 뒤 <b>▶</b>를 다시 눌렀나요?",
              "방이 꼬였으면 입구 옆 <b>보라색 발판</b>(다시 하기)을 밟아요."]
    ck = "".join(f'<li><span class="ck"></span><span>{t}</span></li>' for t in checks)
    return f"""
<section class="sheet">
  {header("연구원 훈련소 · 모든 방에서 똑같아", "코드를 실행하는 4단계")}
  <ol class="cards">{cs}</ol>
  <div class="two">
    <div class="win"><p class="wt">안 될 때 확인!</p><ul class="checks">{ck}</ul></div>
    <div class="win"><p class="wt">화면 아래 글씨</p>
      <div class="screen"><p class="ab y">1번 방 목표 <span>열쇠 구멍 (3, 2)에 블록 놓기</span></p></div>
      <p class="paper">노란 글씨 = 지금 할 일</p>
      <div class="screen"><p class="ab o">반짝이는 금 발판 위에 서서 코드를 실행해!</p></div>
      <p class="paper">주황 글씨 = 금 발판 밖에 있어요. 반짝이는 곳으로!</p>
    </div>
  </div>
</section>"""


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#79553a,#2b1d12);--ink:#1e1e1e;--gui:#c6c6c6;--hi:#ffffff;--lo:#555555;
  --px:Galmuri11,"Gowun Dodum",sans-serif;--tx:"Gowun Dodum","Noto Sans KR",sans-serif}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;background:var(--bg) url("DIRT") 0 0/48px 48px;font:16px/1.5 var(--tx);overflow-x:clip;image-rendering:pixelated}
main{display:grid;gap:28px;justify-items:center;padding:28px 16px}
.px{shape-rendering:crispEdges;image-rendering:pixelated}
.sheet{background:#fff;color:var(--ink);width:min(210mm,100%);padding:0 clamp(12px,3.5vw,10mm) clamp(12px,3vw,9mm);
  display:flex;flex-direction:column;gap:10px;box-shadow:0 0 0 4px #1e1e1e,8px 8px 0 4px #0006}
.hd{margin:0 calc(-1*clamp(12px,3.5vw,10mm));padding:26px clamp(12px,3.5vw,10mm) 14px;display:flex;justify-content:space-between;
  align-items:flex-end;gap:12px;flex-wrap:wrap;background:url("GRASS") 0 0/48px 48px repeat-x,url("DIRT") 0 0/48px 48px #866043;
  border-bottom:4px solid #1e1e1e}
.hd h2{font:700 clamp(30px,5.4vw,44px)/1.05 var(--px);color:#fff;margin:0;text-shadow:3px 3px 0 #3f2a1a}
.hd .nm{display:block;font-size:.62em;color:#ffff55;margin-top:6px}
.kick{margin:0 0 6px;font:13px var(--px);color:#f1e3c8;text-shadow:2px 2px 0 #3f2a1a}
.tip{background:#100010f0;border:3px solid #2d0a6e;box-shadow:0 0 0 2px #100010;padding:6px 12px;display:grid;
  grid-template-columns:auto auto;gap:0 10px;font-family:var(--px);color:#fff}
.tip b{font-size:22px;font-weight:700}.tip span{color:#ffff55;font-size:18px;align-self:center}
.tip small{grid-column:1/-1;color:#aaaaaa;font-size:12px}
.who{margin:0;text-align:right;font:14px var(--px);color:#404040}
.line{display:inline-block;width:8em;border-bottom:3px solid #404040;margin:0 10px 0 4px;vertical-align:-3px}
.line.short{width:5em;margin-right:0}
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;align-items:start}
@media(max-width:640px){.two{grid-template-columns:minmax(0,1fr)}}
.col{display:grid;gap:12px}
.win{background:var(--gui);border:3px solid;border-color:var(--hi) var(--lo) var(--lo) var(--hi);box-shadow:0 0 0 3px #1e1e1e;
  padding:8px 10px 10px;margin:3px}
.wt{margin:0 0 6px;font:700 16px var(--px);color:#404040;display:flex;align-items:center;gap:8px}
.wt small{font:400 12px var(--px);color:#555}
.paper{margin:0;background:#fff;border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b;padding:8px 10px;font-size:16.5px}
.map{width:100%;max-width:340px;display:block;margin:auto;background:#fff;border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b}
.lab{font:700 14px Galmuri11,sans-serif;text-anchor:middle;fill:#404040}
.pit{font:700 17px Galmuri11,sans-serif;text-anchor:middle;fill:#fff}
.legend{margin:6px 0 0;font:12px var(--px);color:#404040;display:flex;flex-wrap:wrap;gap:4px 10px;justify-content:center;align-items:center}
.sw{width:16px;height:16px;vertical-align:-3px;margin-right:4px;shape-rendering:crispEdges}
.think{list-style:none;margin:0;padding:0;display:grid;gap:8px}
.think li{display:flex;gap:8px;align-items:flex-start;background:#fff;border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b;padding:8px 10px;font-size:16.5px}
.num{flex:none;display:inline-grid;place-items:center;width:24px;height:24px;background:#3c8527;color:#fff;font:700 14px var(--px);
  border:2px solid;border-color:#6fc34f #1f4a14 #1f4a14 #6fc34f}
.inv{display:inline-block;width:calc(var(--n)*2em + (var(--n) - 1)*2px);height:2em;vertical-align:middle;margin:0 4px;
  background:#e9e9e9;border:3px solid;border-color:#373737 #fff #fff #373737}
.ani{display:flex;gap:14px;margin-top:6px}
.ws{background:#eef1f5 radial-gradient(#c9d1dc 1px,transparent 1.5px) 0 0/16px 16px;border:2px solid;
  border-color:#8b8b8b #fff #fff #8b8b8b;padding:10px;display:flex}
.b{background:var(--c);color:#fff;border-radius:5px;padding:6px 11px;font:15px/1.4 var(--tx);width:max-content;max-width:100%;
  box-shadow:inset 0 -2px 0 #0003}
.cb{display:flex;flex-direction:column;width:max-content;max-width:100%}
.cb>.top{border-radius:5px 5px 5px 0}.cb>.mid{border-radius:0 5px 5px 0;padding:4px 11px}
.cb>.bot{height:14px;width:70px;padding:0;border-radius:0 0 5px 5px;background:var(--c)}
.in{border-left:16px solid var(--c);padding:4px 0 4px 4px;display:flex;flex-direction:column;gap:4px}
.sl{display:inline-block;background:#fff;color:#222;border-radius:99px;min-height:1.45em;vertical-align:middle;padding:0 8px;
  margin:0 2px;font-size:14px}
.sl.val{min-width:2em;text-align:center}.sl.empty{width:2.4em;box-shadow:inset 0 0 0 2px #0002}.sl.wide{width:4em}
footer{margin-top:auto}
.hotbar{list-style:none;margin:0;padding:3px;display:grid;grid-template-columns:repeat(4,minmax(0,1fr)) minmax(0,.8fr);gap:3px;
  background:#1e1e1e}
.hotbar li{background:#8b8b8b;border:3px solid;border-color:#373737 #fff #fff #373737;display:flex;flex-direction:column;
  align-items:center;gap:4px;padding:6px 4px;font:12.5px/1.3 var(--px);color:#fff;text-shadow:1px 1px 0 #3f3f3f;text-align:center;position:relative}
.hotbar .ico{height:34px;display:flex;align-items:center;gap:4px}
.hotbar .ck{position:absolute;left:4px;top:4px}
.hotbar .tc{background:#e9e9e9;color:#404040;text-shadow:none;border-style:dashed;border-color:#3c8527}
.ck{flex:none;display:inline-block;width:18px;height:18px;background:#fff;border:2px solid;border-color:#373737 #c6c6c6 #c6c6c6 #373737}
.kbd{display:inline-grid;place-items:center;min-width:30px;height:30px;padding:0 6px;background:#e9e9e9;color:#1e1e1e;
  font:700 18px var(--px);border:3px solid;border-color:#fff #555 #555 #fff;box-shadow:0 0 0 2px #1e1e1e,0 4px 0 2px #1e1e1e}
.big .kbd{min-width:64px;height:64px;font-size:36px}
.mc{display:inline-flex;flex-direction:column;gap:2px}.mc i{display:block;width:26px;height:9px;background:var(--c);border-radius:2px}
.mc i+i{margin-left:5px;width:21px}
.run{display:inline-grid;place-items:center;width:24px;height:24px;background:#3c8527;color:#fff;font-size:13px;
  border:2px solid;border-color:#6fc34f #1f4a14 #1f4a14 #6fc34f}
.run.big{width:56px;height:56px;font-size:28px;flex:none}
.chat{display:inline-flex;align-items:center;background:#000000b0;color:#fff;font:14px var(--px);padding:4px 8px;min-width:4.5em}
.chat i{display:inline-block;width:2px;height:15px;background:#fff;margin-left:2px}
.art .chat{font-size:22px;padding:8px 12px;min-width:7em;margin-left:14px}.art .chat i{height:22px}
.cards{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
@media(max-width:520px){.cards{grid-template-columns:minmax(0,1fr)}}
.card .wt{font-size:18px}.card .num{width:30px;height:30px;font-size:17px}
.art{height:128px;display:flex;align-items:center;justify-content:center;background:#fff;border:2px solid;
  border-color:#8b8b8b #fff #fff #8b8b8b;margin-bottom:6px}
.scene{height:110px}.mini{display:flex;align-items:center;gap:14px;transform:scale(.9)}
.checks{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.checks li{display:flex;gap:8px;align-items:flex-start;background:#fff;border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b;padding:7px 9px}
.screen{background:linear-gradient(#8fc7ff,#c8e6ff 60%,#6aad3a 60%,#6aad3a 72%,#866043 72%);padding:26px 8px 10px;margin-bottom:4px;
  border:2px solid #1e1e1e}
.ab{margin:0;text-align:center;font:12.5px var(--px);background:#00000066;padding:4px 6px;text-shadow:2px 2px 0 #3f3f15}
.ab.y{color:#ffff55}.ab.y span{color:#fff;text-shadow:2px 2px 0 #3f3f3f}.ab.o{color:#ffaa00;text-shadow:2px 2px 0 #2a2a00}
.screen+.paper{margin-bottom:8px}
@page{size:A4;margin:0}
@media print{body{background:#fff}main{padding:0;gap:0}
  .sheet{width:210mm;height:297mm;box-shadow:none;break-after:page;padding:0 10mm 9mm}
  .hd{margin:0 -10mm;padding:26px 10mm 14px}.two{grid-template-columns:1fr 1fr}.cards{grid-template-columns:1fr 1fr}}
"""


def main():
    out = use("training")
    sim = Sim(load_funcs(out))
    sim.add_player(0, 1, 5)
    sim.tick(101)
    assert sim.scores.get(("built", "fx")) == 1, "월드가 안 지어짐"
    content = rooms_content()
    sheets = [common_sheet()] + [room_sheet(sim, r, content[r.rid]) for r in out["path_rooms"] if r.rid in content]
    css = CSS.replace("DIRT", bg_svg("dirt")).replace("GRASS", bg_svg("grass"))
    page = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>훈련소 활동지 시안</title>
<meta name="claude:search" content="초등학생용 마인크래프트 코딩 수업 인쇄 활동지. 첫 쪽은 코드를 실행하는 4단계 그림 카드, 다음 쪽부터는 방마다 위에서 본 픽셀 지도, 미션, 인벤토리 칸 모양 빈칸, 블록 코드와 핫바 모양 확인 칸이 있다. 게임 화면처럼 회색 창과 픽셀 글꼴로 꾸민 A4 워크시트.">
<link rel="stylesheet" href="{GALMURI}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Gowun+Dodum&display=swap" rel="stylesheet">
<style>{css}</style></head><body>{defs()}<main>{''.join(sheets)}</main></body></html>"""
    d = os.path.join("out", "worksheet")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "훈련소_활동지_시안.html")
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(page)
    print(path)


if __name__ == "__main__":
    main()
