# 훈련소·최종 탈출 답지(A4) 생성기: 막힌 아이에게 한 장씩 주는 연구원 답지와 선생님용 전체 답지를 만든다
"""python3 answer_sheet.py → out/answers/연구원_답지.html, out/answers/전체_답지.html (인쇄하면 A4)
최종 탈출은 같은 폴더의 최종탈출_연구원_답지.html, 최종탈출_전체_답지.html.

정답 블록은 answers.py의 ANSWERS를 MakeCode 화면처럼 그린다. 에이전트·채팅 블록 글자는
게임 안 한국어 화면(사용자 화면 사진)을 따랐고, 나머지 블록 글자는 가이드에 쓴 이름을 따랐다.
정답이 다 들어 있으니 아이에게는 막힌 방 카드 한 장만 준다."""
import html
import os

import answers as A
import copy_code
import final
import guides
import training
import worksheet as W
from test_worlds import use

# 블록 이름 → (게임 안 한국어 이름, 칸 색)
ITEM = {"redstone_block": ("레드스톤 블록", "#b3170e"), "oak_planks": ("참나무 판자", "#b8945f"),
        "glowstone": ("발광석", "#e8b65a"), "red_wool": ("빨간색 양털", "#b02e26"),
        "yellow_wool": ("노란색 양털", "#fed83d"), "blue_wool": ("파란색 양털", "#3c44aa"),
        "diamond_block": ("다이아몬드 블록", "#5decf5"), "gold_block": ("금 블록", "#f8d12f"),
        "lapis_block": ("청금석 블록", "#1f4ea3"), "emerald_block": ("에메랄드 블록", "#2ecc71")}
VAR = "#a80000"  # MakeCode 변수 색


# ---------------------------------------------------------------- 블록 조각

def num(v):
    return f'<span class="sl val">{v}</span>'


def text(t):
    return f'<span class="sl txt"><q>{html.escape(t)}</q></span>'


def dd(t):
    """블록 안 드롭다운(블록 색보다 어둡게)."""
    return f'<span class="dd">{t}</span>'


def item(b):
    name, col = ITEM[b]
    return f'<span class="it"><i style="--k:{col}"></i>{name}</span>'


def pos(x, y, z):
    return f'<span class="pos">~{num(x)} ~{num(y)} ~{num(z)}</span>'


def hx(cat, inner):
    """조건 블록(육각형)."""
    return f'<span class="hx" style="--c:{W.C[cat]}">{inner}</span>'


def cblock(cat, arms):
    """C자 블록. arms = [(글, [안쪽 블록 html])]: 첫 칸은 머리, 나머지는 '아니면' 같은 중간 칸."""
    parts = "".join(f'<div class="b {"top" if i == 0 else "mid"}">{lab}</div><div class="in">{"".join(kids)}</div>'
                    for i, (lab, kids) in enumerate(arms))
    return f'<div class="cb" style="--c:{W.C[cat]}">{parts}<div class="b bot"></div></div>'


def cond(c):
    k = c[0]
    if k == "detect":
        return hx("agent", f"에이전트가 감지 {dd('블록')} {dd(c[1])}")
    if k == "inspect_down":
        return hx("logic", f"{hx('agent', '에이전트가 살펴보기 ' + dd('블록') + ' ' + dd('아래로'))} = {item(c[1])}")
    if k == "test":
        return hx("blocks", f"블록 테스트 {item(c[1])} 위치 {pos(*c[2:])}")
    if k == "and":
        return hx("logic", f"{cond(c[1])} 그리고 {cond(c[2])}")
    if k == "num":
        return hx("logic", f'<span class="var">num1</span> {c[1]} {num(c[2])}')
    raise ValueError(c)


def stmt(node):
    k = node[0]
    agent = lambda t: W.blk("agent", t)
    if k == "get":
        return agent(f"에이전트가 블록 또는 아이템 가져오기: 이름 {item(node[1])} 개수 {num(64)} 슬롯 {num(node[2])}")
    if k == "tp_agent":
        return agent("에이전트가 플레이어에게 텔레포트")
    if k == "tp_dir":
        return agent(f"에이전트가 텔레포트 위치 {pos(0, 0, 0)} 방향 {dd(node[1])}")
    if k == "move":
        return agent(f"에이전트가 이동 방향 {dd(node[1])} 거리 {num(node[2])}")
    if k == "turn":
        return agent(f"에이전트가 회전 {dd(node[1])}")
    if k == "place":
        return agent(f"에이전트가 블록놓기 {dd('아래로')}")
    if k == "slot":
        return agent(f"에이전트가 슬롯 선택 {num(node[1])}")
    if k == "repeat":
        return cblock("loops", [(f"반복 {num(node[1])} 회", [stmt(b) for b in node[2]])])
    if k == "if":
        arms = [(f"{'만약' if i == 0 else '아니면 만약'} {cond(c)} 이면", [stmt(b) for b in body])
                for i, (c, body) in enumerate(node[1])]
        if node[2]:
            arms.append(("아니면", [stmt(b) for b in node[2]]))
        return cblock("logic", arms)
    if k == "put":
        return W.blk("blocks", f"블록 놓기 {item(node[1])} 위치 {pos(*node[2:])}")
    if k == "put_world":
        return W.blk("blocks", f'블록 놓기 {item(node[1])} 위치 <span class="pos">월드 {num(node[2])} '
                               f'{num(node[3])} {num(node[4])}</span>')
    if k == "ptp":
        return W.blk("player", f"플레이어 순간이동 위치 {pos(*node[1:])}")
    if k == "say":
        return W.blk("player", f"말하기 {text(node[1])}")
    raise ValueError(node)


def event(code):
    if code[0] == "walk":
        return cblock("player", [("플레이어가 걸을 때", [stmt(b) for b in code[1]])])
    _, cmd, param, body = code
    arg = ' <span class="var">num1</span>' if param else ""
    return cblock("player", [(f"다음 채팅명령어를 입력하면: {text(cmd)}{arg}", [stmt(b) for b in body])])


# ---------------------------------------------------------------- 답지 글

def run_steps(ans):
    """실행 순서 한 줄(코드 빌더 → ▶ → 금 발판에서 채팅)."""
    steps = [f"{W.kbd('C')} 블록을 그림처럼 맞추기", '초록 <span class="run">▶</span> 누르기']
    if ans["say"] is None:
        steps.append("금 발판에서 출발해서 천천히 걷기")
    else:
        steps += [f"금 발판에서 {W.kbd('T')} {W.chat_bar(html.escape(s))}" for s in ans["say"]]
    return "".join(f'<li><span class="num">{i}</span>{t}</li>' for i, t in enumerate(steps, 1))


def badge(r):
    # 최종 탈출은 날개 번호 = 개념 번호, 통제실은 봉인마다 맡은 날개의 개념
    concept = r.concept if hasattr(r, "concept") else (
        final.CONTROL_ORDER[r.stage - 1] if r.track == final.CONTROL else r.track)
    cname, ccol = W.CONCEPT[concept]
    return f'<span class="tip"><b style="color:{ccol}">{cname}</b><span>{"★" * r.stars}</span></span>'


def kid_card(r):
    ans = A.ANSWERS[r.rid]
    return card(r, ans, f"구역 {r.zone} {training.ZONES[r.zone - 1][0]}", guides.ROOMS[r.rid]["goal"])


def stand(r):
    """최종 탈출 방에서 서는 자리와 볼 방향. 방 앞쪽은 늘 나가는 문 쪽이다."""
    d = next(n for n, v in A.DIRS.items() if v == r.facing)
    x, z = r.pad
    return f"금 발판(좌표 {x}, 1, {z}) 위에서 나가는 문 쪽({d})을 봐요"


def final_card(r):
    ans = A.FINAL[r.rid]
    return card(r, ans, f"최종 탈출 · {final.TRACKS[r.track]['name']}", ans["goal"],
                f'\n  <p class="ln"><b>서는 곳</b>{stand(r)}</p>')


def card(r, ans, place, goal, where=""):
    note = f'<p class="ln"><b>풀이</b>{html.escape(ans["note"])}</p>' if ans.get("note") else ""
    return f"""
<section class="card">
  <header class="ch"><div><p class="kick">연구원 답지 · {place}</p>
    <h2>{r.label} <span class="nm">{html.escape(r.title)}</span></h2></div>{badge(r)}</header>
  <p class="ln"><b>할 일</b>{html.escape(goal)}</p>{where}
  <div class="win"><p class="wt">정답 코드</p><div class="ws">{event(ans['code'])}</div></div>
  <ol class="how">{run_steps(ans)}</ol>
  {note}
  <p class="back">✂ 다 쓰면 선생님께 돌려줘요</p>
</section>"""


def teacher_entry(r, answers=A.ANSWERS):
    ans = answers[r.rid]
    where = f'<p class="nt">{stand(r)}</p>' if answers is A.FINAL else ""
    say = "걷기" if ans["say"] is None else " → ".join(f"“{s}”" for s in ans["say"])
    note = f'<p class="nt">{html.escape(ans["note"])}</p>' if ans.get("note") else ""
    return f"""
<article class="ent">
  <h3><b>{r.label}</b> {html.escape(r.title)} {badge(r)}</h3>
  <p class="say">채팅 {html.escape(say)}</p>{where}{note}
  <div class="ws">{event(ans['code'])}</div>
</article>"""


def teacher_intro():
    return f"""
<section class="intro">
  <header class="ch"><div><p class="kick">코딩 탈출 작전 · 연구원 훈련소 v{training.VERSION}</p>
    <h2>전체 답지 <span class="nm">선생님용 · 40개 방</span></h2></div></header>
  <div class="win"><p class="wt">이렇게 써요</p><ol class="steps">
    <li>아이 화면의 코드 빌더 가이드에는 정답 코드가 없어요. 전구 힌트는 에이전트 준비 단계에만 있어요.</li>
    <li>막힌 아이가 있으면 먼저 그 아이 노트북에서, 아이가 방 안에 서 있을 때 <code>/function guide/hint</code> → 단계마다 전구에 코드 예시가 있는 그 방 <b>힌트판</b>이 열려요.</li>
    <li>그래도 막히면 그 방의 <b>연구원 답지</b> 한 장만 잘라서 주고, 다 쓰면 돌려받아요.</li>
    <li>이 전체 답지는 아이에게 보여 주지 마세요.</li>
  </ol></div>
</section>"""


def final_intro():
    line = lambda t: f"<li><b>{final.TRACKS[t]['name']}</b>: {html.escape(final.CONTROL_CLUE[t])}</li>"
    cross = "".join(f"<li>{src}-3 방에서 나오는 단서 → <b>{html.escape(final.CROSS[to])}</b></li>"
                    for src, to in final.GIVES.items())
    return f"""
<section class="intro">
  <header class="ch"><div><p class="kick">코딩 탈출 작전 · 최종 탈출 v{final.VERSION} (버전 A)</p>
    <h2>전체 답지 <span class="nm">선생님용 · 16개 방</span></h2></div></header>
  <div class="win"><p class="wt">이렇게 써요</p><ol class="steps">
    <li>코드는 그 방 <b>금 발판</b> 위에서 <b>나가는 문 쪽</b>을 보고 실행해요. 채팅 명령 이름은 예시라서 다른 말로 바꿔도 돼요.</li>
    <li>순서: 네 날개의 방 3개씩(12개) → 로비 가운데 엘리베이터 → 통제실 C-1 → C-2 → C-3 → C-4 → 출구.</li>
    <li>막힌 아이에게는 이 답지 대신 그 방의 <b>연구원 답지</b> 한 장만 주세요.</li></ol></div>
  <div class="win"><p class="wt">날개끼리 주고받는 단서</p><ul class="steps">{cross}</ul></div>
  <div class="win"><p class="wt">통제실 단서 (각 날개 방 3을 열면 모두에게 나와요)</p>
    <ul class="steps">{"".join(line(t) for t in final.CONTROL_ORDER)}</ul></div>
</section>"""


EXTRA = """
@page{size:A4;margin:10mm}
.b{font-size:13.5px;padding:3px 10px}
.sl{font-size:13px}.sl q{quotes:"\\201C" "\\201D"}.sl q::before,.sl q::after{color:#c62828}
.dd{display:inline-block;background:color-mix(in srgb,var(--c) 70%,#000);border-radius:99px;padding:0 9px;margin:0 2px}
.dd::after{content:" ▾";font-size:.8em}
.it{display:inline-flex;align-items:center;gap:5px;background:#5c9c26;color:#fff;border-radius:99px;padding:1px 9px 1px 4px;margin:0 2px;
  box-shadow:inset 0 0 0 1px #0002}
.it::after{content:"▾";font-size:.8em}
.it i{display:inline-block;width:16px;height:16px;background:var(--k);border:2px solid;
  border-color:color-mix(in srgb,var(--k) 55%,#fff) color-mix(in srgb,var(--k) 60%,#000) color-mix(in srgb,var(--k) 60%,#000) color-mix(in srgb,var(--k) 55%,#fff)}
.pos{display:inline-block;background:#69b090;border-radius:99px;padding:1px 6px;margin:0 2px}
.var{display:inline-block;background:VAR;color:#fff;border-radius:99px;padding:0 9px;margin:0 2px;box-shadow:inset 0 0 0 1px #fff6}
.hx{display:inline-flex;align-items:center;flex-wrap:wrap;gap:2px;background:var(--c);color:#fff;padding:3px 15px;margin:1px 2px;
  clip-path:polygon(11px 0,calc(100% - 11px) 0,100% 50%,calc(100% - 11px) 100%,11px 100%,0 50%)}
.hx .hx{background:color-mix(in srgb,var(--c) 88%,#fff)}
.ws{overflow:hidden}
main{gap:14px}
.card,.intro{background:#fff;color:var(--ink);width:min(190mm,100%);padding:0 5mm 4mm;display:flex;flex-direction:column;gap:6px;
  border:2px dashed #555;break-inside:avoid}
.ch{margin:0 -5mm;padding:10px 5mm 6px;display:flex;justify-content:space-between;align-items:flex-end;gap:10px;flex-wrap:wrap;
  background:url("GRASS") 0 0/48px 48px repeat-x,url("DIRT") 0 0/48px 48px #866043;border-bottom:4px solid #1e1e1e}
.ch h2{font:700 24px/1.1 var(--px);color:#fff;margin:0;text-shadow:3px 3px 0 #3f2a1a}
.ch .nm{font-size:.7em;color:#ffff55}
.ch .kick{margin:0 0 4px}
.tip{display:inline-grid;grid-template-columns:auto auto;align-items:center}
.ln{margin:0;display:flex;gap:10px;align-items:baseline;font-size:15.5px}
.ln b{flex:none;font:700 13px var(--px);background:#3c8527;color:#fff;padding:2px 8px}
.how{list-style:none;margin:0;padding:6px 8px;display:flex;flex-wrap:wrap;gap:6px 16px;align-items:center;background:#e9e9e9;
  border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b;font-size:14.5px}
.how li{display:flex;align-items:center;gap:6px}
.how .num{width:20px;height:20px;font-size:12px}
.how .kbd{min-width:24px;height:24px;font-size:14px;box-shadow:0 0 0 2px #1e1e1e,0 3px 0 2px #1e1e1e;margin:0 4px}
.how .chat{font-size:14px}
.steps{margin:0;padding:6px 8px 6px 28px;background:#fff;border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b;display:grid;gap:6px;
  font-size:15px}
.steps .kbd{min-width:24px;height:24px;font-size:14px;box-shadow:0 0 0 2px #1e1e1e,0 3px 0 2px #1e1e1e;margin-right:2px}
.steps .chat{font-size:14px}
.steps code{background:#eee;padding:1px 5px;border-radius:3px}
.back{margin:0;text-align:right;font:12px var(--px);color:#666}
.sheetwrap{width:min(190mm,100%);background:#fff;padding:0 5mm 5mm;columns:2;column-gap:5mm;column-rule:1px dashed #bbb}
.ent{break-inside:avoid;padding:6px 0 10px;border-bottom:1px solid #ddd}
.ent h3{margin:0;font:700 16px var(--px);display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.ent h3 .tip{padding:1px 6px;border-width:2px}.ent h3 .tip b{font-size:13px}.ent h3 .tip span{font-size:12px}
.ent .say{margin:2px 0;font-size:13px;color:#333}
.ent .nt{margin:2px 0;font-size:12.5px;color:#00695c}
.ent .ws{padding:6px;zoom:.74}
@media print{body{background:#fff}main{display:block;padding:0}.card,.intro{width:100%;margin:0 0 4mm}.sheetwrap{width:100%;padding:0}
  .intro{border-style:solid;margin-bottom:4mm}}
"""


def page(title, desc, body):
    css = (W.CSS + EXTRA).replace("DIRT", W.bg_png("dirt")).replace("GRASS", W.bg_png("grass")).replace("VAR", VAR)
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="claude:search" content="{desc}">
<link rel="stylesheet" href="{W.GALMURI}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Gowun+Dodum&display=swap" rel="stylesheet">
<style>{css}</style></head><body><main>{body}</main></body></html>"""


def main():
    rooms = use("training")["path_rooms"]
    assert [r.rid for r in rooms if r.rid not in A.ANSWERS] == [], "정답이 없는 방이 있음"
    kids = page("연구원 답지", "마인크래프트 코딩 수업 훈련소 40개 방의 정답 블록 코드 카드. 방마다 한 장씩 잘라 막힌 아이에게 준다.",
                "".join(kid_card(r) for r in rooms))
    teacher = page("전체 답지", "마인크래프트 코딩 수업 훈련소 40개 방의 선생님용 전체 정답 블록 코드 모음.",
                   teacher_intro() + '<div class="sheetwrap">' + "".join(teacher_entry(r) for r in rooms) + "</div>")
    out = use("final")
    frooms = [r for t in (1, 2, 3, 4) for r in out["wings"][t]] + out["seals"]
    assert [r.rid for r in frooms] == list(A.FINAL), "최종 탈출 정답이 방과 안 맞음"
    fkids = page("최종 탈출 연구원 답지", "마인크래프트 코딩 수업 최종 탈출 16개 방의 정답 블록 코드 카드.",
                 "".join(final_card(r) for r in frooms))
    fteacher = page("최종 탈출 전체 답지", "마인크래프트 코딩 수업 최종 탈출 16개 방의 선생님용 정답 블록 코드와 단서 모음.",
                    final_intro() + '<div class="sheetwrap">' + "".join(teacher_entry(r, A.FINAL) for r in frooms) + "</div>")
    d = os.path.join("out", "answers")
    os.makedirs(d, exist_ok=True)
    paths = []
    for name, doc in (("연구원_답지.html", kids), ("전체_답지.html", teacher),
                      ("최종탈출_연구원_답지.html", fkids), ("최종탈출_전체_답지.html", fteacher),
                      ("최종탈출_전체_코드_복사용.txt", copy_code.script(frooms))):
        paths.append(os.path.join(d, name))
        with open(paths[-1], "w", encoding="utf-8") as fp:
            fp.write(doc)
    print("\n".join(paths))
    return paths


if __name__ == "__main__":
    main()
