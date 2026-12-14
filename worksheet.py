# 훈련소 인쇄용 활동지(A4) 생성기: 공통 '코드 실행 4단계' 카드와 방별 지도·빈칸 코드 쪽을 만든다
"""python3 worksheet.py → out/worksheet/훈련소_활동지_시안.html

방 지도는 생성기가 실제로 지은 블록(검사용 Sim으로 setup을 돌린 결과)에서 그린다.
정답 숫자는 쓰지 않는다: 아이가 지도에서 세어 빈칸에 쓴다."""
import html
import os

import engine as E
import training
from test_worlds import Sim, load_funcs, use

# MakeCode for Minecraft 블록 색(대략)
C = {"player": "#0078d7", "blocks": "#5c9c26", "agent": "#d83b01", "loops": "#107c10", "logic": "#00838f"}
CELL = 22
TILE = {"smooth_stone": "#e6e6e0", "yellow_wool": "#f2d531", "light_blue_wool": "#6cc3ef", "orange_wool": "#f39a2b",
        "pink_wool": "#f4a3c0", "white_wool": "#ffffff", "light_gray_wool": "#c9c9c9", "lime_wool": "#86cc3f",
        "gold_block": "#f6c343", "crying_obsidian": "#4b2a7a"}


def blank(w=2.4):
    return f'<span class="bl" style="width:{w}em"></span>'


def slot(w=2):
    return f'<span class="sl" style="width:{w}em"></span>'


# ---------------------------------------------------------------- 방 지도

def room_map(sim, r):
    """북쪽(문)이 위. 열 = 서→동(a), 줄 = 북→남(b)."""
    cols = list(range(-r.hw - 1, r.hw + 2))
    rows = list(range(r.L + 1, -1, -1))
    w, h = len(cols) * CELL, len(rows) * CELL
    top = 26  # 위 '문' 글자 자리
    out = [f'<svg class="map" viewBox="-4 0 {w + 8} {h + top + 26}" role="img" aria-label="{html.escape(r.label)} 지도">']
    pad = None
    for i, b in enumerate(rows):
        for j, a in enumerate(cols):
            x, z = r.w(b, a)
            X, Y = j * CELL, top + i * CELL
            y0, y1 = sim.get(x, 0, z), sim.get(x, 1, z)
            wall = b in (0, r.L + 1) or abs(a) == r.hw + 1
            if wall:
                if y1 == "iron_bars":
                    out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="#6b6f75"/>')
                    out += [f'<line x1="{X + k}" y1="{Y + 2}" x2="{X + k}" y2="{Y + CELL - 2}" stroke="#c9ced6" stroke-width="2"/>'
                            for k in (6, 11, 16)]
                elif y1 == "air":  # 입구
                    out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="#e6e6e0"/>')
                else:
                    out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="var(--wall)"/>')
                continue
            if y0 == "air":
                if sim.get(x, -1, z) == E.W.style.key_glow:  # 열쇠 구멍
                    out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="#26282c"/>'
                               f'<circle cx="{X + 11}" cy="{Y + 11}" r="6.5" fill="none" stroke="#ffd84a" stroke-width="3"/>')
                else:  # 구덩이
                    out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="#1f2b3b"/>')
                continue
            fill = TILE.get(y0, "#e6e6e0")
            out.append(f'<rect x="{X}" y="{Y}" width="{CELL}" height="{CELL}" fill="{fill}" stroke="#bdbdb5" stroke-width=".6"/>')
            if y1 != "air":  # 낮은 벽
                out.append(f'<rect x="{X + 2}" y="{Y + 2}" width="{CELL - 4}" height="{CELL - 4}" rx="2" fill="#9aa0a6" '
                           f'stroke="#6b7076" stroke-width="1.5"/>')
            if y0 == "crying_obsidian":
                out.append(f'<text x="{X + 11}" y="{Y + 16}" class="ic">↺</text>')
            if (x, z) == r.pad:
                pad = (X, Y)
    # 구덩이 이름
    def hole(b, a):
        x, z = r.w(b, a)
        return sim.get(x, 0, z) == "air" and sim.get(x, -1, z) != E.W.style.key_glow
    pit = [i for i, b in enumerate(rows) if all(hole(b, a) for a in range(-r.hw, r.hw + 1))]
    if pit:
        cy = top + (pit[0] + pit[-1] + 1) * CELL / 2
        out.append(f'<text x="{w / 2}" y="{cy + 5}" class="pit">구덩이</text>')
    # 나(금 발판 위, 문 쪽을 봄)와 반짝이
    X, Y = pad
    cx, cy = X + 11, Y + 11
    out.append(f'<circle cx="{cx}" cy="{cy}" r="8" fill="#fff" stroke="#1b1b1b" stroke-width="1.6"/>'
               f'<path d="M{cx} {cy - 6} l5 7 h-3.2 v4 h-3.6 v-4 h-3.2z" fill="#1b1b1b"/>')
    for (dx, dy, s) in ((-9, -9, 4), (10, -8, 3.2), (-8, 10, 3)):
        out.append(spark(cx + dx, cy + dy, s))
    out.append(f'<text x="{w / 2}" y="18" class="lab">문 (앞)</text>')
    out.append(f'<text x="{w / 2}" y="{top + h + 18}" class="lab">입구</text>')
    out.append("</svg>")
    return "".join(out)


def spark(x, y, s):
    return (f'<path d="M{x} {y - s} L{x + s * .3} {y - s * .3} L{x + s} {y} L{x + s * .3} {y + s * .3} L{x} {y + s} '
            f'L{x - s * .3} {y + s * .3} L{x - s} {y} L{x - s * .3} {y - s * .3}Z" fill="#3fbf3f"/>')


# ---------------------------------------------------------------- 블록 코드 모양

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


# ---------------------------------------------------------------- 방별 쪽

def rooms_content():
    """1~4번 방 활동지 글. 숫자 정답은 빈칸."""
    get = lambda item: blk("agent", f'에이전트가 블록 또는 아이템 가져오기 <span class="sl txt">{item}</span> 1번 칸')
    tp = blk("agent", "에이전트가 플레이어에게 텔레포트")
    return {
        "1-1": dict(
            cmd="열쇠",
            mission="바닥의 금 블록이 <b>(0, 0)</b>이야. 노란 줄이 가로, 하늘색 줄이 세로. "
                    "빛나는 열쇠 구멍 <b>(3, 2)</b>에 블록을 놓으면 문이 열려!",
            think=[f"지도에서 금 블록부터 <b>노란 줄</b>을 따라 3칸, <b>하늘색 줄</b>을 따라 2칸 세어 봐. 열쇠 구멍에 동그라미!",
                   f"높이는 왜 <b>-1</b>일까? 바닥은 내 발보다 {blank()} 칸 아래에 있어."],
            code=on_chat("열쇠", [blk("blocks", f'블록 놓기 <span class="sl txt">레드스톤 블록</span> 위치 '
                                              f'~{slot()} ~<span class="sl num">-1</span> ~{slot()}')])),
        "2-1": dict(
            cmd="출발",
            mission="초록 길을 따라 에이전트를 보내서, 길 끝 열쇠 구멍에 블록을 놓아. "
                    "금 발판에 서면 문 쪽(위)을 봐. 에이전트도 그쪽을 보고 출발해.",
            think=["지도의 초록 길 위에 연필로 화살표를 그려 봐.",
                   f"앞으로 {blank()} 칸 → ( 왼쪽 / 오른쪽 ) 돌기 → 앞으로 {blank()} 칸 → 아래에 놓기"],
            code=on_chat("출발", [get("레드스톤 블록"), tp,
                                 blk("agent", f"에이전트가 이동 앞으로 {slot()}"),
                                 blk("agent", f"에이전트가 회전 {slot(3.4)}"),
                                 blk("agent", f"에이전트가 이동 앞으로 {slot()}"),
                                 blk("agent", "에이전트가 블록놓기 아래로")])),
        "4-1": dict(
            cmd="다리",
            mission="구덩이 위 다리가 끊어졌어! 에이전트가 판자를 한 칸씩 놓아서 다리를 이어야 해. "
                    "'앞으로 1, 아래에 놓기'를 몇 번 해야 할까?",
            think=[f"지도에서 구덩이를 세어 봐. 앞으로 {blank()} 칸이야.",
                   f"'앞으로 1, 아래에 놓기'를 {blank()} 번 → <b>반복</b> 블록으로 감싸면 한 번만 쓰면 돼!"],
            code=on_chat("다리", [get("참나무 판자"), tp,
                                 blk("loops", f"반복 {slot()} 번", [blk("agent", "에이전트가 이동 앞으로 1"),
                                                                 blk("agent", "에이전트가 블록놓기 아래로")])])),
        "3-1": dict(
            cmd="암호 □",
            mission="탐정 부엉이의 수수께끼! <b>'다리가 4개인 동물 2마리, 다리는 모두 몇 개?'</b> "
                    "정답을 치면 열쇠 구멍에 블록이 놓이고, 틀리면 '틀렸어!'가 나와.",
            think=[f"그림의 다리를 세어 봐. 모두 {blank()} 개. {animals()}",
                   f"일부러 틀린 숫자를 쳐 보면 무슨 말이 나올까? {blank(6)}"],
            code=on_chat("암호", [blk("logic", f'만약 <span class="sl txt">num1</span> = {slot()} 이면',
                                     [blk("blocks", '블록 놓기 <span class="sl txt">레드스톤 블록</span> 위치 '
                                                    '~<span class="sl num">0</span> ~<span class="sl num">-1</span> '
                                                    '~<span class="sl num">-2</span>')],
                                     tail="아니면",
                                     tail_kids=[blk("player", '말하기 <span class="sl txt">틀렸어!</span>')])],
                         arg=' <span class="sl txt">num1</span>')),
    }


def animals():
    """다리 4개인 동물 두 마리(세기용 그림)."""
    one = lambda x: (f'<rect x="{x}" y="6" width="34" height="16" rx="6" fill="#f4a3c0" stroke="#1b1b1b" stroke-width="1.4"/>'
                     f'<circle cx="{x + 36}" cy="10" r="7" fill="#f4a3c0" stroke="#1b1b1b" stroke-width="1.4"/>'
                     + "".join(f'<rect x="{x + lx}" y="21" width="4" height="9" fill="#1b1b1b"/>' for lx in (3, 10, 21, 28)))
    return f'<svg class="ani" viewBox="0 0 100 32" aria-label="다리 4개인 동물 두 마리">{one(2)}{one(52)}</svg>'


CONCEPT = {1: "좌표", 2: "에이전트", 3: "조건", 4: "반복"}


def steps_strip(cmd):
    items = ["금 발판 위에 서기", "C 키로 가이드 보기", "블록 맞추고 ▶ 누르기", f"T 키 → <b>{cmd}</b> 치기"]
    return "".join(f'<li><span class="box"></span>{t}</li>' for t in items)


def room_sheet(sim, r, c):
    zone = training.ZONES[r.zone - 1][0]
    think = "".join(f"<li>{t}</li>" for t in c["think"])
    return f"""
<section class="sheet">
  <header class="hd"><div><p class="zone">구역 {r.zone} · {zone}</p>
    <h2>{r.label} <span class="nm">{html.escape(r.title)}</span></h2></div>
    <div class="tag">{CONCEPT[r.concept]} {'★' * r.stars}</div></header>
  <p class="who">이름 <span class="bl" style="width:7em"></span> 날짜 <span class="bl" style="width:5em"></span></p>
  <div class="two">
    <figure>{room_map(sim, r)}
      <figcaption><span class="sw" style="background:#f6c343"></span>금 발판(나)
        <span class="sw" style="background:#26282c;box-shadow:inset 0 0 0 3px #ffd84a"></span>열쇠 구멍
        <span class="sw" style="background:#4b2a7a"></span>다시 하기</figcaption></figure>
    <div>
      <h3>미션</h3><p class="mis">{c['mission']}</p>
      <h3>생각해 보기</h3><ol class="th">{think}</ol>
    </div>
  </div>
  <h3>내 코드 <small>빈칸은 지도를 보고 채워!</small></h3>
  <div class="code">{c['code']}</div>
  <footer class="ft"><ol class="st">{steps_strip(c['cmd'])}</ol>
    <div class="stamp">문<br>열림!</div></footer>
</section>"""


# ---------------------------------------------------------------- 공통 카드

def pad_pic():
    t = []
    for i in range(3):
        for j in range(3):
            f = "#f6c343" if (i, j) == (1, 1) else "#e6e6e0"
            t.append(f'<rect x="{j * 34}" y="{i * 34}" width="34" height="34" fill="{f}" stroke="#bdbdb5"/>')
    t.append('<circle cx="51" cy="51" r="11" fill="#fff" stroke="#1b1b1b" stroke-width="2"/>'
             '<path d="M51 42 l7 10 h-4.5 v6 h-5 v-6 h-4.5z" fill="#1b1b1b"/>')
    t += [spark(x, y, s) for (x, y, s) in ((36, 36, 6), (68, 38, 5), (38, 68, 4.5), (70, 70, 3.5))]
    return f'<svg viewBox="-2 -2 106 106" class="pic" aria-label="금 발판 위에 선 나">{"".join(t)}</svg>'


def key_pic(k):
    return (f'<svg viewBox="0 0 64 64" class="key"><rect x="3" y="5" width="58" height="54" rx="10" fill="#d9dce1"/>'
            f'<rect x="3" y="3" width="58" height="50" rx="10" fill="#fff" stroke="#1b1b1b" stroke-width="2.5"/>'
            f'<text x="32" y="38" class="kt">{k}</text></svg>')


def common_sheet():
    cards = [
        ("금 발판 위에 서기", pad_pic(),
         "반짝이는 <b>금 블록</b>이 내 자리야. 코드는 꼭 여기서 실행해! 방에 처음 들어오면 저절로 옮겨져."),
        ("C 키로 가이드 보기", key_pic("C"),
         "<b>C</b> 키를 누르면 코드 빌더가 열리고 이 방 가이드가 나와. 닫았으면 다시 <b>C</b>!"),
        ("블록 맞추고 ▶ 누르기",
         '<div class="mini">' + blk("player", '다음 채팅명령어를 입력하면 <span class="sl txt">열쇠</span>',
                                    [blk("blocks", "블록 놓기 …")]) + '<span class="run">▶</span></div>',
         "가이드 순서대로 블록을 끼우고, 오른쪽 아래 초록 <b>▶</b>를 눌러. 전구 힌트의 숫자는 <b>예시</b>야."),
        ("T 키 → 명령어 치기",
         f'<div class="chat">{key_pic("T")}<div class="bar">열쇠<span class="cur"></span></div></div>',
         "<b>T</b> 키로 채팅창을 열고 코드에 쓴 명령어를 똑같이 쳐. 방마다 명령어가 달라(열쇠, 출발, 다리…)."),
    ]
    cs = "".join(f'<li class="card"><p class="n">{i}</p><h3>{t}</h3><div class="art">{p}</div><p>{d}</p></li>'
                 for i, (t, p, d) in enumerate(cards, 1))
    checks = ["<b>금 발판</b> 위에 서 있었나요?",
              "채팅에 친 글자가 코드의 명령어와 <b>똑같나요?</b> (띄어쓰기도!)",
              "코드를 고친 뒤 <b>▶</b>를 다시 눌렀나요?",
              "방이 꼬였으면 입구 옆 <b>보라색 발판</b>(다시 하기)을 밟아요."]
    ck = "".join(f'<li><span class="box"></span>{t}</li>' for t in checks)
    return f"""
<section class="sheet">
  <header class="hd"><div><p class="zone">코딩 탈출 작전 · 연구원 훈련소</p><h2>코드를 실행하는 4단계</h2></div></header>
  <ol class="cards">{cs}</ol>
  <div class="two">
    <div class="ok"><h3>안 될 때 확인!</h3><ul class="ck">{ck}</ul></div>
    <div class="bars"><h3>화면 아래 글씨</h3>
      <p class="mc y"><b>1번 방 목표</b> 열쇠 구멍 (3, 2)에 블록 놓기</p><p>노란 글씨 = 지금 할 일</p>
      <p class="mc o">반짝이는 금 발판 위에 서서 코드를 실행해!</p><p>주황 글씨 = 금 발판 밖에 있어요. 반짝이는 곳으로!</p>
    </div>
  </div>
</section>"""


CSS = """
:root{color-scheme:light dark;--bg:light-dark(#dff0cf,#16210f);--wall:#8fd14f;--zone:#3a8f2a;--ink:#1b1b1b}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);font:16px/1.5 "Gowun Dodum","Noto Sans KR",sans-serif;overflow-x:clip}
main{display:grid;gap:24px;justify-items:center;padding:24px 16px}
.sheet{background:#fff;color:var(--ink);width:min(210mm,100%);padding:clamp(14px,4vw,12mm);border-radius:6px;
  box-shadow:0 2px 14px #0003;display:flex;flex-direction:column;gap:10px}
h2,h3,.n,.tag,.stamp,.kt,.lab,.pit{font-family:Jua,"Gowun Dodum",sans-serif;font-weight:400}
h2{font-size:clamp(28px,5vw,40px);line-height:1.05;margin:0}h3{font-size:21px;margin:4px 0}
h3 small{font:15px "Gowun Dodum",sans-serif;color:#555;margin-left:6px}
.nm{color:var(--zone)}
.hd{display:flex;justify-content:space-between;align-items:end;gap:12px;border-bottom:5px solid var(--wall);padding-bottom:8px}
.zone{margin:0 0 4px;color:#555;font-size:15px}
.tag{background:var(--zone);color:#fff;border-radius:99px;padding:4px 14px;font-size:20px;white-space:nowrap}
.who{margin:0;text-align:right;color:#444}
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:18px;align-items:start}
@media(max-width:640px){.two{grid-template-columns:minmax(0,1fr)}}
figure{margin:0}.map{width:100%;max-width:330px;display:block;margin:auto}
figcaption{font-size:14px;color:#444;display:flex;flex-wrap:wrap;gap:4px 10px;justify-content:center;align-items:center}
.sw{display:inline-block;width:14px;height:14px;border-radius:2px;vertical-align:-2px;margin-right:4px}
.lab{font-size:15px;text-anchor:middle;fill:#333}.pit{font-size:16px;text-anchor:middle;fill:#fff}
.ic{font-size:14px;text-anchor:middle;fill:#fff}
.mis{margin:0 0 6px;font-size:17px}
.th{margin:0;padding-left:1.3em;display:grid;gap:10px;font-size:17px}
.bl{display:inline-block;border-bottom:2px solid #333;height:1.3em;vertical-align:-4px;margin:0 3px}
.ani{width:150px;display:block;margin-top:6px}
.code{display:flex;justify-content:flex-start;padding:4px 0}
.b{background:var(--c);color:#fff;border-radius:6px;padding:7px 12px;font-size:15px;line-height:1.4;width:max-content;max-width:100%}
.cb{display:flex;flex-direction:column;width:max-content;max-width:100%}
.cb>.top{border-radius:6px 6px 6px 0}.cb>.mid{border-radius:0 6px 6px 0;padding:5px 12px}
.cb>.bot{height:14px;width:70px;padding:0;border-radius:0 0 6px 6px;background:var(--c)}
.in{border-left:16px solid var(--c);padding:4px 0 4px 4px;display:flex;flex-direction:column;gap:4px}
.sl{display:inline-block;background:#fff;color:#222;border-radius:99px;min-height:1.4em;vertical-align:middle;
  padding:0 8px;margin:0 2px;font-size:14px}
.sl.num{min-width:2em;text-align:center}
.ft{display:flex;gap:14px;align-items:center;justify-content:space-between;margin-top:auto;border-top:2px dashed #bbb;padding-top:10px}
.st,.ck{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px 16px;font-size:16px}
.ck{flex-direction:column;gap:8px}
.box{display:inline-block;width:18px;height:18px;border:2px solid #333;border-radius:4px;vertical-align:-3px;margin-right:6px}
.stamp{flex:none;width:78px;height:78px;border:3px dashed #c33;border-radius:50%;display:grid;place-items:center;
  text-align:center;color:#c33;font-size:16px;line-height:1.1}
.cards{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
@media(max-width:520px){.cards{grid-template-columns:minmax(0,1fr)}}
.card{border:3px solid var(--wall);border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:6px}
.card p{margin:0;font-size:16px}.card .n{font-size:30px;line-height:1;color:var(--zone)}
.art{height:120px;display:grid;place-items:center}
.pic{height:116px}.key{height:64px}.kt{font-size:30px;text-anchor:middle;fill:#1b1b1b}
.mini{display:flex;align-items:center;gap:12px;transform:scale(.85)}
.run{background:#2e9e3e;color:#fff;border-radius:10px;width:46px;height:46px;display:grid;place-items:center;font-size:24px}
.chat{display:flex;align-items:center;gap:10px}
.bar{background:#2b2b2b;color:#fff;padding:8px 14px;border-radius:4px;font-size:20px;min-width:140px}
.cur{display:inline-block;width:2px;height:20px;background:#fff;vertical-align:-3px;margin-left:2px}
.ok,.bars{border:3px solid var(--wall);border-radius:12px;padding:12px}
.bars p{margin:0 0 6px;font-size:15px}
.mc{background:#3b3b3b;padding:6px 10px;border-radius:4px;font-size:16px!important;text-align:center}
.mc.y{color:#ffe14d}.mc.y b{font-weight:400}.mc.o{color:#ffaa00}
@page{size:A4;margin:0}
@media print{body{background:#fff}main{padding:0;gap:0}
  .sheet{width:210mm;height:297mm;box-shadow:none;border-radius:0;break-after:page;padding:12mm}
  .two{grid-template-columns:1fr 1fr}.cards{grid-template-columns:1fr 1fr}}
"""


def main():
    out = use("training")
    sim = Sim(load_funcs(out))
    sim.add_player(0, 1, 5)
    sim.tick(101)
    assert sim.scores.get(("built", "fx")) == 1, "월드가 안 지어짐"
    content = rooms_content()
    sheets = [common_sheet()] + [room_sheet(sim, r, content[r.rid]) for r in out["path_rooms"] if r.rid in content]
    page = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>훈련소 활동지 시안</title>
<meta name="claude:search" content="초등학생용 마인크래프트 코딩 수업 인쇄 활동지. 첫 쪽은 코드를 실행하는 4단계 그림 카드, 다음 쪽부터는 방마다 위에서 본 지도, 미션, 빈칸을 채우는 블록 코드와 확인 도장 칸이 있다. A4로 인쇄하는 워크시트.">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Gowun+Dodum&family=Jua&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body><main>{''.join(sheets)}</main></body></html>"""
    d = os.path.join("out", "worksheet")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "훈련소_활동지_시안.html")
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(page)
    print(path)


if __name__ == "__main__":
    main()
