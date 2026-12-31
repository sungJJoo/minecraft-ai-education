# 최종 탈출 활동지(A4) 생성기: 숨은 블록을 감지하는 방 4개(3-1, 3-2, 3-3, C-4)에 감지할 블록을 적은 쪽을 만든다
"""python3 final_worksheet.py → out/worksheet/최종탈출_활동지_감지.html
모양과 지도는 훈련소 활동지(worksheet.py)를 그대로 쓴다. 감지할 블록은 answers.FINAL의 정답 코드에서 읽는다."""
import html
import os

import answers as A
import answer_sheet as S
import worksheet as W
from test_worlds import Sim, load_funcs, use

W.TEX["wall"] = W.tex("#5b5d66", 2)
W.TEX["cover"] = W.tex("#3a3d45", 14, "bevel")
W.TILE["deepslate_tiles"] = "cover"


def detect_block(rid):
    """정답 코드의 '블록 테스트'가 찾는 블록(방마다 한 가지)."""
    found = set()

    def walk(nodes):
        for n in nodes:
            if n[0] == "repeat":
                walk(n[2])
            elif n[0] == "if":
                found.update(c[1] for c, _ in n[1])
    walk(A.FINAL[rid]["code"][3])
    (b,) = found
    return b


def pos(*v):
    return " ".join("~" + (W.slot() if x is None else f'<span class="sl val">{x}</span>') for x in v)


def test_and_place(name, x=0, z=0):
    return W.blk("logic", f'만약 블록 테스트 <span class="sl txt">{name}</span> 위치 {pos(x, -2, z)} 이면',
                 [W.blk("blocks", f'블록 놓기 <span class="sl txt">레드스톤 블록</span> 위치 {pos(x, -1, z)}')])


def content(rid, name):
    jump = W.on_chat("판별", [W.blk("loops", f"반복 {W.slot()} 번", [
        W.blk("player", f"플레이어 순간이동 위치 {pos(None, 0, None)}"), test_and_place(name)])])
    if rid == "3-2":
        return dict(
            mission="금 발판에 <b>선 채로</b> 풀어. 어두운 타일 5개 가운데 진짜만 골라 레드스톤 블록으로 바꿔!",
            think=["지도에서 금 발판(0, 0)부터 어두운 타일 5개까지 세어 (가로, 세로)로 적어 봐."
                   + '<div class="five">' + "".join(f"<span>({W.box()},{W.box()})</span>" for _ in range(5)) + "</div>",
                   "아래 '만약' 블록은 타일마다 하나씩, 모두 <b>5개</b> 필요해. 숫자만 바꾸면 돼."],
            code=W.on_chat("판별", [test_and_place(name, None, None),
                                   W.blk("logic", "타일 4개도 똑같이 이어 붙이기 …")]))
    n = "6" if rid != "3-1" else "5"
    return dict(
        mission=f"어두운 타일 {n}칸 위를 <b>순간이동</b>으로 하나씩 지나가며, 진짜만 골라 레드스톤 블록으로 바꿔!",
        think=[f"금 발판에서 첫 타일까지, 또 타일에서 다음 타일까지 {W.box()} 칸이야.",
               f"같은 일을 {W.box()} 번 → <b>반복</b> 블록으로 감싸!"],
        code=jump)


def compass(r):
    """지도 위쪽(문)과 오른쪽이 월드 좌표로 어느 쪽인지."""
    x0, z0 = r.w(0, 0)

    def word(b, a):
        x, z = r.w(b, a)
        return f"가로(x) {x - x0:+d}" if x != x0 else f"세로(z) {z - z0:+d}"
    return "<br>".join(f"{name}으로 한 칸 = <b>{word(*v)}</b>" for name, v in
                       (("문 쪽", (1, 0)), ("오른쪽", (0, 1)), ("왼쪽", (0, -1))))


def sheet(sim, r):
    b = detect_block(r.rid)
    name, color = S.ITEM[b]
    c = content(r.rid, name)
    badge = f'<div class="tip"><b style="color:{W.CONCEPT[3][1]}">조건</b><span>{"★" * r.stars}</span></div>'
    think = "".join(f'<li><span class="num">{i}</span><div>{t}</div></li>' for i, t in enumerate(c["think"], 1))
    steps = W.steps("판별").replace("가이드 보기", "코드 빌더 열기")
    return f"""
<section class="sheet">
  {W.header("최종 탈출 활동지", r.label, r.title, badge)}
  <p class="who">이름 <span class="line"></span> 날짜 <span class="line short"></span></p>
  <div class="win find"><p class="wt">이 방에서 감지할 블록</p><div class="fi">{W.block_icon(color, 64, 5)}
    <p><b>{html.escape(name)}</b><br>어두운 타일 <b>바로 밑</b>에 숨어 있어. 타일 위에 섰을 때 <b>~0 ~-2 ~0</b> 자리야.</p>
    <p>있으면 <b>진짜</b>! 타일을 레드스톤 블록으로 바꾸기<br>없으면 <b>가짜</b>! 그냥 지나가기</p></div></div>
  <div class="two">
    <div class="col"><div class="win"><p class="wt">위에서 본 방</p>{W.room_map(sim, r)}
      <p class="legend">{W.swatch("gold")}금 발판(나) {W.swatch("cover")}어두운 타일 {W.swatch("cry")}다시 하기</p></div>
      <div class="win"><p class="wt">방향</p><p class="paper">{compass(r)}</p></div></div>
    <div class="col">
      <div class="win"><p class="wt">미션</p><p class="paper">{c['mission']}</p></div>
      <div class="win"><p class="wt">생각해 보기</p><ol class="think">{think}</ol></div>
    </div>
  </div>
  <div class="win"><p class="wt">내 코드 <small>빈칸은 지도를 보고 채워!</small></p><div class="ws">{c['code']}</div></div>
  <footer>{steps}</footer>
</section>"""


EXTRA = """
.fi{display:grid;grid-template-columns:auto 1.25fr 1fr;gap:14px;align-items:center;background:#fff;padding:8px 12px;
  border:2px solid;border-color:#8b8b8b #fff #fff #8b8b8b}
.fi p{margin:0;font-size:15px}.fi p:nth-of-type(1)>b:first-child{font:700 22px var(--px)}
.map{max-height:74mm;margin:0 auto;display:block}
.sheet{gap:7px}.hd h2{font-size:34px}.fi p{line-height:1.4}.col{gap:8px}
.five{display:flex;flex-wrap:wrap;gap:4px 10px;margin-top:4px}.five span{white-space:nowrap}.five .inv{margin:0 2px}
@media print{.hd{padding:18px 10mm 8px}.sheet>:not(.hd){zoom:.88}}
@media(max-width:640px){.fi{grid-template-columns:auto 1fr}.fi p:last-child{grid-column:1/-1}}
"""


def main():
    out = use("final")
    sim = Sim(load_funcs(out))
    sim.add_player(0, 1, 5)
    sim.tick(101)
    rooms = out["wings"][3] + [out["seals"][3]]
    css = (W.CSS + EXTRA).replace("DIRT", W.bg_png("dirt")).replace("GRASS", W.bg_png("grass"))
    page = f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>최종 탈출 활동지</title><link rel="stylesheet" href="{W.GALMURI}">
<link href="https://fonts.googleapis.com/css2?family=Gowun+Dodum&display=swap" rel="stylesheet">
<style>{css}</style></head><body><main>{''.join(sheet(sim, r) for r in rooms)}</main></body></html>"""
    d = os.path.join("out", "worksheet")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "최종탈출_활동지_감지.html")
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(page)
    print(path)
    return path


if __name__ == "__main__":
    main()
