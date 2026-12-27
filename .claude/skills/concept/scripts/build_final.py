#!/usr/bin/env python3
"""各章の中間ファイルをテンプレートに差し込み、1つの Markdown にまとめる（文言は変えない）。
一部のシートは、教科書の図の形に置き換える（FIGURES）。

使い方:
  python3 build_final.py output/<案件名> --route A [-o 出力先.md]   商品・サービス
  python3 build_final.py output/<案件名> --route B [-o 出力先.md]   組織

テンプレートの書き方（templates/final-*.md）:
  {{3-insight}}                 3-insight.md の全文（見出しは2段下げる）
  {{3-insight#採用インサイト}}    「採用インサイト：」の値だけ
  {{3-insight-story#図}}        図だけ（文章は入れない）
  {{構文シート}}                5-syntax-*.md をあるだけ
  {{案件名}} {{目次}}
"""
import argparse, math, re, sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
NAMES = {"A": "final-product.md", "B": "final-organization.md"}


def kind(line):
    if not line.strip():
        return "blank"
    if line.startswith("|"):
        return "table"
    if line.startswith("<"):
        return "html"
    if line.startswith("#"):
        return "heading"
    if re.match(r"\s*([-*・]|\d+\.)\s", line) or line.startswith("  "):
        return "list"
    return "text"


def tidy(text):
    """見出しを2段下げ、プレビューで行がつながらないよう空行を補う。"""
    out = []
    for line in text.strip().splitlines():
        k = kind(line)
        if k == "heading":
            line = "##" + line
        if out and k != "blank":
            p = kind(out[-1])
            if p != "blank" and (p != k or k in ("text", "heading")):
                out.append("")
        out.append(line)
    return "\n".join(out)


ORANGE = "#C8571B"


def reframing_grid(text):
    """リフレーミングシートの表を、教科書の図2-7と同じ3×3のマスに置き換える。"""
    lines = text.splitlines()
    idx = [i for i, l in enumerate(lines) if l.startswith("|")]
    rows = [[c.strip() for c in lines[i].strip().strip("|").split("|")] for i in idx][2:]
    center = value(text, "CENTRAL QUESTION")
    if len(rows) != 8 or not center:
        return text
    head = f"background:{ORANGE};color:#fff;border:1px solid #333;text-align:center;vertical-align:middle;padding:14px 10px"
    body = "background:#fff;color:#222;border:1px solid #333;text-align:left;vertical-align:middle;padding:14px 12px"
    gap = '<td style="border:none;background:transparent;width:2%;padding:0"></td>'
    top = lambda r: f'<td width="32%" style="{head}"><b>{r[0]}</b><br><small>{r[1]}</small></td>'
    bottom = lambda r: f'<td style="{body}">{r[2]}</td>'
    mid = (f'<td width="32%" rowspan="2" style="{head}"><small>CENTRAL QUESTION</small><br><br>'
           f"<b>{center}</b></td>")
    tr = lambda cells: '<tr style="border:none;background:transparent">' + cells + "</tr>"
    space = tr('<td colspan="5" style="border:none;background:transparent;height:14px;padding:0"></td>')
    r = rows
    grid = ['<table style="width:100%;border:none;border-collapse:collapse">',
            tr(gap.join(top(x) for x in r[0:3])), tr(gap.join(bottom(x) for x in r[0:3])), space,
            tr(gap.join([top(r[3]), mid, top(r[4])])), tr(gap.join([bottom(r[3]), gap[:0], bottom(r[4])])), space,
            tr(gap.join(top(x) for x in r[5:8])), tr(gap.join(bottom(x) for x in r[5:8])),
            "</table>"]
    out = lines[:idx[0]] + grid + lines[idx[-1] + 1:]
    return "\n".join(l for l in out if not l.startswith("**CENTRAL QUESTION**"))


def structure_flower(text):
    """構成要素の表を、教科書の図1-6と同じ「中心の円と、それを囲む円」の図に置き換える。理由は図の下の表に残す。
    円の数は要素の数に合わせる。長さの単位は cqw（図の内側の幅に対する％）で、表示幅が変わっても形が崩れない。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    rows = rows[2:]
    why, concept = value(text, "なぜ存在するか"), value(text, "中心のコンセプト")
    n = len(rows)
    if n < 5 or any(len(r) != 3 for r in rows) or not why or not concept:
        return text
    # 隣どうしが接する円を、上に2つ並ぶ向きで置く
    angles = [math.radians(-90 - 180 / n + 360 / n * i) for i in range(n)]
    ratio = math.sin(math.pi / n)
    ring = 48 / (max(abs(math.cos(a)) for a in angles) + ratio)
    r = ring * ratio
    top = ring * -min(math.sin(a) for a in angles) + r + 2
    height = top + ring * max(math.sin(a) for a in angles) + r + 2
    core = ring - r * 0.9

    def fit(words, radius, width, extra, sizes):
        """円からはみ出さない最大の文字サイズ。extra は見出しなどの高さ。"""
        length = sum(0.6 if ord(c) < 128 else 1 for c in words)
        for size in sizes:
            half = (math.ceil(length / (width / size - 1)) * 1.45 * size + extra) / 2
            if half < radius and math.sqrt(radius ** 2 - half ** 2) >= width * 0.36:
                return size
        return sizes[-1]

    def circle(x, y, radius, width, style, content, dx=0, dy=0):
        """dx, dy は、中心の円に文字がかからないよう外側へ寄せる量。"""
        return (f'<div style="position:absolute;left:{x - radius:.2f}cqw;top:{y - radius:.2f}cqw;width:{2 * radius:.2f}cqw;height:{2 * radius:.2f}cqw;'
                f'box-sizing:border-box;border-radius:50%;display:flex;align-items:center;justify-content:center;text-align:center;{style}">'
                f'<div style="position:relative;left:{dx:.2f}cqw;top:{dy:.2f}cqw;width:{width:.2f}cqw;flex:none;line-height:1.45">{content}</div></div>')

    sizes = [x / 100 for x in range(165, 95, -5)]
    size = min(fit(x[1], r, r * 1.56, 3.2, sizes) for x in rows)
    wide = core * 1.35
    why_size = fit(why, core * 0.85, wide, 6, sizes)
    big = min(3.4, wide / max(len(concept), 1) * 0.98) if len(concept) <= 14 else 2.8
    fig = [f'<div style="max-width:960px;margin:0 auto;box-sizing:border-box;border:14px solid {ORANGE};background:#fff;color:#222;container-type:inline-size">',
           f'<div style="position:relative;height:{height:.2f}cqw">',
           circle(50, top, core, wide, f"background:{ORANGE};color:#fff",
                  f'<div style="font-size:{why_size}cqw">{why}</div><div style="font-size:{big:.2f}cqw;margin-top:1cqw"><b>{concept}</b></div>')]
    fig += [circle(50 + ring * math.cos(a), top + ring * math.sin(a), r, r * 1.56, "border:1px dashed #333",
                   f'<div style="color:{ORANGE};font-size:1.6cqw;margin-bottom:0.5cqw">{x[0]}</div><div style="font-size:{size}cqw">{x[1]}</div>',
                   r * 0.09 * math.cos(a), r * 0.09 * math.sin(a))
            for a, x in zip(angles, rows)]
    fig += ["</div>", "</div>"]
    reasons = ["| 構成要素 | コンセプトから見た理由 |", "| --- | --- |"] + [f"| {x[0]} | {x[2]} |" for x in rows]
    before = [l for l in lines[:first] if not l.startswith(("**なぜ存在するか**", "**中心のコンセプト**"))]
    return "\n".join(before + fig + ["", "**コンセプトから見た理由**", ""] + reasons + lines[last:])


def quadrants(axes, cells, round=False):
    """4象限の図（図2-3・図3-4）。axes は上・下・左・右の言葉、cells は左上・右上・左下・右下の (見出し, 中身)。右上を強調する。
    round=True なら、マスを図4-8のような円にする。"""
    axis = "1px solid #333"

    def td(content="", style="", attr=""):
        return f'<td{attr} style="border:none;background:transparent;color:#222;padding:0;{style}">{content}</td>'

    def tr(*cells):
        return '<tr style="border:none;background:transparent">' + "".join(cells) + "</tr>"

    def quad(i):
        if round:
            color = f"background:{ORANGE};color:#fff" if i == 1 else "background:#e6e6e6;color:#222"
            return td(f'<div style="width:86%;aspect-ratio:1;margin:0 auto;border-radius:50%;container-type:inline-size;display:flex;align-items:center;justify-content:center;{color}">'
                      f'<div style="width:78cqw;font-size:min(1em,5cqw);line-height:1.5"><div style="text-align:center;font-size:1.5em"><b>{cells[i][0]}</b></div>{cells[i][1]}</div></div>',
                      "vertical-align:middle;padding:6px 0")
        color = f"background:{ORANGE};color:#fff" if i == 1 else "background:#e6e6e6;color:#222"
        return td(f'<div style="text-align:center;font-size:1.3em"><b>{cells[i][0]}</b></div>{cells[i][1]}',
                  f"{color};vertical-align:middle;padding:16px 14px;height:130px")

    def wide(content, style):
        return tr(td(content, "text-align:center;" + style, ' colspan="8"'))

    side = lambda word: td("<br>".join(word), "text-align:center;vertical-align:middle;font-weight:bold;line-height:1.4", ' rowspan="4"')
    head = lambda ch, align: td(ch, f"text-align:{align};vertical-align:middle;font-size:9px;line-height:1", ' rowspan="2"')
    left, right = td("", f"border-right:{axis}"), td()
    h, v = f"border-bottom:{axis};height:9px", f"border-right:{axis};"
    return "\n".join([
        f'<table style="width:100%;table-layout:fixed;border:14px solid {ORANGE};border-collapse:collapse;background:#fff">',
        tr(*(td("", f"width:{w}%;height:0") for w in (6, 2, 40, 2, 2, 40, 2, 6))),
        wide(f"<b>{axes[0]}</b>", "padding:14px 0 4px"),
        wide("▲", "font-size:9px;line-height:1"),
        tr(side(axes[2]), td(), quad(0), left, right, quad(1), td(), side(axes[3])),
        tr(head("◀", "right"), td("", h), td("", v + h), td("", h), td("", h), head("▶", "left")),
        tr(td("", "height:9px"), left, right, td()),
        tr(td(), quad(2), left, right, quad(3), td()),
        wide("▼", "font-size:9px;line-height:1"),
        wide(f"<b>{axes[1]}</b>", "padding:4px 0 14px"),
        "</table>"])


def question_matrix(text):
    """問いの表を、教科書の図2-3と同じ4象限の図に置き換える。「すぐ浮かぶ答え」は図の下に残す。"""
    lines = text.splitlines()
    idx = [i for i, l in enumerate(lines) if l.startswith("|")]
    rows = [[c.strip() for c in lines[i].strip().strip("|").split("|")] for i in idx][2:]
    groups = {k: [r[0] for r in rows if len(r) == 5 and r[4].strip("*") == k] for k in ("悪問", "良問", "愚問", "クイズ")}
    if not rows or sum(map(len, groups.values())) != len(rows):
        return text
    def words(k):
        qs = groups[k]
        body = "<br>".join(("・" if len(qs) > 1 else "") + q for q in qs) or "―"
        return f'<div style="text-align:{"left" if len(qs) > 1 else "center"};margin-top:8px">{body}</div>'

    fig = quadrants(("インパクト 大きい", "インパクト 小さい", "自由度　低い", "自由度　高い"),
                    [(k, words(k)) for k in ("悪問", "良問", "愚問", "クイズ")])
    answers = ["| 分類 | 問い | すぐ浮かぶ答え |", "| --- | --- | --- |"] + [f"| {r[4]} | {r[0]} | {r[2]} |" for r in rows]
    return "\n".join(lines[:idx[0]] + [fig, "", "**分類の根拠（すぐ浮かぶ答え）**", ""] + answers + lines[idx[-1] + 1:])


LINE = "1px solid #888"


def boxes(stops, box):
    """箱と矢印の図を表で組むための部品。stops は縦の区切り（全体の幅に対する％）、box は {名前: (見出し, 本文)}。"""
    def td(x1, x2, text="", style="", rowspan=1):
        span = stops.index(x2) - stops.index(x1)
        base = "border:none;background:transparent;padding:0;"
        rows = f' rowspan="{rowspan}"' if rowspan > 1 else ""
        return f'<td colspan="{span}"{rows} style="{base}{style}">{text}</td>'

    def head(x1, x2, k, rowspan=1, mark=""):
        return td(x1, x2, f"<small>{mark}{k}</small><br><b>{box[k][0]}</b>",
                  f"background:{ORANGE};color:#fff;border:1px solid #333;text-align:center;padding:8px 4px", rowspan)

    def body(x1, x2, k, rowspan=1):
        text = f"<b>{box[k][1]}</b>" if k == "CONCEPT" else box[k][1]
        return td(x1, x2, text, "background:#fff;color:#222;border:1px solid #333;text-align:center;"
                  "vertical-align:middle;padding:14px 10px;height:90px", rowspan)

    def arrow(x1, x2, ch):
        return td(x1, x2, ch, "color:#888;text-align:center;vertical-align:middle;font-size:20px;line-height:1")

    def tr(*cells):
        return '<tr style="border:none;background:transparent">' + "".join(cells) + "</tr>"

    sizes = "".join(f'<td style="width:{round(b - a, 1)}%;height:0;padding:0;border:none"></td>' for a, b in zip(stops, stops[1:]))
    start = '<table style="width:100%;table-layout:fixed;border:none;border-collapse:collapse">\n' + tr(sizes)
    return td, head, body, arrow, tr, start


def four_cs(text):
    """4つのCの表を、教科書の図3-1と同じ箱と矢印の図に置き換える。"""
    lines = text.splitlines()
    idx = [i for i, l in enumerate(lines) if l.startswith("|")][:6]
    box = {}
    for i in idx[2:]:
        label, _, content = lines[i].strip().strip("|").partition("|")
        m = re.search(r"([A-Z]{4,})\s+(.+)$", label.strip())
        if m:
            box[m.group(1)] = (m.group(2).strip(), content.strip())
    if set(box) != {"CUSTOMER", "COMPETITOR", "COMPANY", "CONCEPT"}:
        return text
    td, head, body, _, tr, start = boxes([0, 4, 8, 16, 24, 28, 44, 54.9, 56, 72, 73.1, 85, 100], box)

    def bubble(word, style=""):
        return ('<span style="display:inline-block;width:54px;height:54px;line-height:54px;border-radius:50%;'
                f'background:#221815;color:#fff;border:1px solid #888;font-size:12px;text-align:center;{style}">{word}</span>')

    def tip(x1, x2, ch, align="center", rowspan=1):
        return td(x1, x2, ch, f"color:#888;text-align:{align};vertical-align:middle;font-size:10px;line-height:1", rowspan)

    fig = "\n".join([
        start,
        tr(td(0, 4), td(4, 28, bubble("しかし"), "text-align:center;vertical-align:bottom;padding-bottom:6px", 2),
           head(28, 72, "CUSTOMER", 1, "① "), td(72, 100)),
        tr(td(0, 4, "", "height:50px"), body(28, 72, "CUSTOMER", 2), td(72, 100)),
        tr(td(0, 16, "", "height:50px"), td(16, 28, "", f"border-top:{LINE};border-left:{LINE}"), td(72, 100)),
        tr(td(0, 16, "", "height:12px"), td(16, 100, "", f"border-left:{LINE}")),
        tr(td(0, 8), tip(8, 24, "▼"), td(24, 100)),
        tr(head(0, 44, "COMPETITOR", 1, "② "), td(44, 56), head(56, 100, "COMPANY", 1, "③ ")),
        tr(body(0, 44, "COMPETITOR", 2),
           td(44, 54.9, bubble("そこで"), f"border-bottom:{LINE};text-align:center;vertical-align:bottom;padding:4px 0 8px;height:66px"),
           tip(54.9, 56, "▶", "center", 2), body(56, 100, "COMPANY", 2)),
        tr(td(44, 54.9, "", "height:66px")),
        tr(td(0, 85, "", "height:22px"), td(85, 100, "", f"border-left:{LINE}")),
        tr(td(0, 28, "", "height:30px"), head(28, 72, "CONCEPT", 2, "④ "), tip(72, 73.1, "◀", "center", 2),
           td(73.1, 85, "", f"border-bottom:{LINE};border-right:{LINE}"), td(85, 100)),
        tr(td(0, 28, "", "height:30px"), td(73.1, 100)),
        tr(td(0, 28), body(28, 72, "CONCEPT"), td(72, 73.1),
           td(73.1, 100, bubble("だから", "margin-top:26px;margin-right:-6px;vertical-align:top") + bubble("つまり", "vertical-align:top"),
              "text-align:center;vertical-align:top;white-space:nowrap")),
        "</table>"])
    return "\n".join(lines[:idx[0]] + [fig] + lines[idx[-1] + 1:])


def table_rows(lines):
    """最初の表の行番号と、セルの中身（見出し行と区切り行を含む）。"""
    first = next((i for i, l in enumerate(lines) if l.startswith("|")), len(lines))
    last = first
    while last < len(lines) and lines[last].startswith("|"):
        last += 1
    return first, last, [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines[first:last]]


def insight_sheet(text):
    """候補の表を図3-4の4象限に、採用インサイトを図3-5の「A だけど B」の図に置き換える。根拠は図の下の表に残す。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    rows = rows[2:]
    kinds = [("独りよがり", ("有", "無"), "「それってあなただけじゃない？」"), ("インサイト", ("有", "有"), "「言われてみたら、そうかも！」"),
             ("理解不能", ("無", "無"), "「何を言っているかわからない」"), ("ただの常識", ("無", "有"), "「そりゃそうだ」")]
    place = {k: marks for k, marks, _ in kinds}
    if not rows or any(len(r) != 8 or place.get(r[6].strip("*")) != (r[4], r[5]) for r in rows):
        return text
    chosen = value(text, "採用インサイト")
    pick = next((r for r in rows if r[3] == chosen), None)
    no = lambda r: r[0] + "." if r[0].isdecimal() else r[0]

    def words(k, voice):
        items = "".join('<div style="margin-top:8px">' + (f"<b>{no(r)} {r[3]}（採用）</b>" if r is pick else f"{no(r)} {r[3]}") + "</div>"
                        for r in rows if r[6].strip("*") == k)
        return f'<div style="text-align:center"><small>{voice}</small></div><div style="text-align:left">{items}</div>'

    fig = quadrants(("発見がある", "発見がない", "共感できない", "共感できる"), [(k, words(k, voice)) for k, _, voice in kinds])
    basis = ["| 候補 | 心理A | 心理B | 分類 | 根拠 |", "| --- | --- | --- | --- | --- |"]
    basis += [f"| {r[0]} | {r[1]} | {r[2]} | {r[6]} | {r[7]} |" for r in rows]
    rest = lines[last:]
    if pick:
        def row(content, style=""):
            return ('<tr style="border:none;background:transparent"><td style="border:none;width:14%;padding:0"></td>'
                    f'<td style="border:none;text-align:center;color:#222;{style}">{content}</td><td style="border:none;width:14%;padding:0"></td></tr>')

        def mind(name, words):
            return row(f'<b style="color:{ORANGE};margin-right:1.5em">{name}</b><b style="font-size:1.2em">{words}</b>', "background:#e6e6e6;padding:22px 16px")

        syntax = [f'<table style="width:100%;table-layout:fixed;border:14px solid {ORANGE};border-collapse:collapse;background:#fff">',
                  row("", "height:24px;padding:0"), mind("心理A", pick[1]), row("だけど", "padding:14px"), mind("心理B", pick[2]),
                  row("", "height:24px;padding:0"), "</table>"]
        at = next(i for i, l in enumerate(rest) if l.startswith("**採用インサイト**")) + 1
        rest = rest[:at] + [""] + syntax + [""] + rest[at:]
    return "\n".join(lines[:first] + [fig, "", "**候補ごとの心理と根拠**", ""] + basis + rest)


LAYERS = [("タイム", "同じ時間を奪い合う競合"), ("ジョブ", "同じ仕事をこなす競合"), ("カテゴリー", "同一カテゴリーの競合")]


def competitor_map(text):
    """競合の表を、教科書の図3-6と同じ3つの円と競合の箱に置き換える。図にない「勝ち筋」は図の下の表に残す。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    rows = rows[2:]
    groups = {k: [r for r in rows if len(r) == 5 and r[0] == k] for k, _ in LAYERS}
    if not all(groups.values()) or sum(map(len, groups.values())) != len(rows):
        return text
    line = "1px solid #333"

    def div(style, content=""):
        return f'<div style="{style}">{content}</div>'

    def bar(style):
        return div("position:absolute;" + style)

    def circle(size, color, top, k, ink, sub, more=""):
        """下の端をそろえて重ねる円。size は外側の円に対する％、top は文字の位置。"""
        name = div(f"position:absolute;top:{top}%;left:0;width:100%;text-align:center;line-height:1.5",
                   f'<b style="color:{ink};font-size:1.3em">{LAYERS[k][0]}</b><br><small style="color:{sub}">{LAYERS[k][1]}</small>')
        return div(f"position:absolute;left:{(100 - size) / 2}%;bottom:0;width:{size}%;height:{size}%;border-radius:50%;background:{color}", name + more)

    circles = div("position:relative;width:88%;aspect-ratio:1;margin:0 auto",
                  circle(100, "#F9E7DA", 7, 0, ORANGE, "#222") + circle(75, "#E4A980", 10, 1, ORANGE, "#222")
                  + circle(50, "#CF7034", 34, 2, "#fff", "#fff")
                  + bar(f"left:50%;top:0;height:4%;border-left:{line}") + bar(f"left:50%;bottom:0;height:10%;border-left:{line}")
                  + bar(f"left:80%;right:-6.9%;top:50%;border-top:{line}"))
    left = {
        "タイム": bar(f"left:50%;right:0;top:50%;bottom:0;border-left:{line};border-top:{line}"),
        "ジョブ": bar(f"left:50%;top:0;bottom:0;border-left:{line}") + circles,
        "カテゴリー": bar(f"left:50%;right:0;top:0;bottom:50%;border-left:{line};border-bottom:{line}"),
    }

    def card(r, more):
        return div(f"border:{line};padding:12px 14px;text-align:center;{more}",
                   div(f"color:{ORANGE};border-bottom:{line};padding-bottom:8px", f"<b>競合：{r[2]}</b>") + div("padding:12px 0 4px", r[3]))

    def group(k):
        cards = "".join(card(r, "margin-top:14px" if i else "") for i, r in enumerate(groups[k]))
        cell = "border:none;background:transparent;color:#222;vertical-align:middle;"
        return ('<tr style="border:none;background:transparent">'
                f'<td style="{cell}width:48%;padding:0;position:relative">{left[k]}</td>'
                f'<td style="{cell}width:52%;padding:7px 20px 7px 0">{div(f"border-left:{line};padding-left:12px", cards)}</td></tr>')

    space = '<tr style="border:none;background:transparent"><td colspan="2" style="border:none;height:12px;padding:0"></td></tr>'
    fig = [f'<table style="width:100%;table-layout:fixed;border:14px solid {ORANGE};border-collapse:collapse;background:#fff">',
           space, *(group(k) for k, _ in LAYERS), space, "</table>"]
    wins = ["| 層 | ジョブ／時間帯 | 競合 | 自社の勝ち筋 |", "| --- | --- | --- | --- |"]
    wins += [f"| {r[0]} | {r[1]} | {r[2]} | {r[4]} |" for k, _ in LAYERS for r in groups[k]]
    return "\n".join(lines[:first] + fig + ["", "**競合ごとの自社の勝ち筋**", ""] + wins + lines[last:])


def benefit_columns(text):
    """強みの表を、教科書の図3-8と同じ3列（FACT／MERIT／BENEFIT）の図に置き換える。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    heads = [re.match(r"(.+?)（(.+)）$", h) for h in rows[0]] if rows else []
    if len(rows) < 3 or any(len(r) != 3 for r in rows) or not all(heads):
        return text

    def tr(cells, style):
        side = lambda i: "border-left:1px dashed #333;" if i else ""
        return ('<tr style="border:none;background:transparent">' + "".join(
            f'<td style="border:none;{side(i)}background:transparent;color:#222;width:33.3%;text-align:center;{style}">{c}</td>'
            for i, c in enumerate(cells)) + "</tr>")

    top = [f'<span style="color:{ORANGE};letter-spacing:0.15em">{en}</span><br>'
           f'<b style="color:{ORANGE};font-size:1.3em">{h.group(1)}</b><br><small>{h.group(2)}</small>'
           for en, h in zip(("FACT", "MERIT", "BENEFIT"), heads)]
    fig = ['<table style="width:100%;table-layout:fixed;border:1px solid #333;border-collapse:collapse;background:#fff">',
           tr(top, "vertical-align:top;padding:20px 12px 16px"),
           *(tr(r, "border-top:1px solid #ccc;vertical-align:middle;padding:14px 16px") for r in rows[2:]), "</table>"]
    return "\n".join(lines[:first] + fig + lines[last:])


def mission_sheet(text):
    """「手段」と「ミッション」を、教科書の図4-6と同じ「表層→本質」の図にする。候補の表は図の下に残す。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    means, mission = value(text, "手段（これまでつくってきたもの）"), value(text, "ミッション")
    if not rows or not means or not mission:
        return text
    td, _, _, _, tr, start = boxes([0, 4, 15, 18, 53, 88, 96, 100], {})
    start = start.replace("border:none", f"border:14px solid {ORANGE};background:#fff", 1)
    dash, stem = "border-bottom:1px dashed #333;", "border-left:2px solid #222;"

    def layer(name, words):
        return tr(td(0, 4), td(4, 15, f"<b>{name}</b>", f"color:{ORANGE};text-align:center;vertical-align:middle;letter-spacing:0.15em"), td(15, 18),
                  td(18, 88, words, "background:#e6e6e6;color:#222;text-align:center;vertical-align:middle;padding:22px 20px"), td(88, 100))

    fig = [start,
           tr(td(0, 100, '<b style="font-size:1.2em;letter-spacing:0.1em">MISSIONの見つけ方</b>', f"color:{ORANGE};text-align:center;padding:20px 0 14px")),
           layer("表層", means),
           tr(td(0, 4), td(4, 53, "", dash), td(53, 96, "これを手段としたときに、本当の目的はなに？", f"{dash}{stem}color:#222;padding:14px 0 14px 14px"), td(96, 100)),
           tr(td(0, 53, "", "height:26px"), td(53, 100, "", stem)),
           tr(td(0, 18), td(18, 88, "▼", "color:#222;text-align:center;font-size:12px;line-height:0.8"), td(88, 100)),
           layer("本質", f'<b style="font-size:1.2em">{mission}</b>'),
           tr(td(0, 100, "", "height:24px")), "</table>"]
    drop = ("**手段（これまでつくってきたもの）**", "**ミッション**")
    keep = lambda part: [l for l in part if not l.startswith(drop)]
    return "\n".join(keep(lines[:first]) + fig + ["", "**本当の目的の候補**", ""] + lines[first:last] + keep(lines[last:]))


def vision_sheet(text):
    """修正前の案を図4-8の4つの円に、ゾーンの判定を図4-9の3つの円に置く。直した経過は図の下の表に残す。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    rows = rows[2:]
    vision, zone = value(text, "ビジョン"), value(text, "ゾーン判定")
    kinds = ("ポエム", "精神論", "事業定義", "ビジョン")

    def kind_of(words):
        found = [k for k in kinds if k in words]
        if found:
            return min(found, key=words.index)
        return "ビジョン" if "未来×具体" in words else ""

    if not rows or not vision or not zone or any(len(r) != 5 or not kind_of(r[1]) for r in rows):
        return text
    drafts = [(i, r) for i, r in enumerate(rows, 1) if r[0] not in ("―", "-", "")]

    def items(k):
        return "".join(f'<div style="margin-top:0.5em">案{i}　{r[0]}</div>' for i, r in drafts if kind_of(r[1]) == k)

    final = f'<div style="margin-top:0.5em;text-align:center"><b>{vision}</b></div>'
    matrix = quadrants(("未来", "現在", "抽象", "具体"),
                       [("ポエム", items("ポエム")), ("VISION", final), ("精神論", items("精神論")), ("事業定義", items("事業定義"))], True)
    near = [i for i, r in drafts if kind_of(r[1]) == "ビジョン"]
    note = ["", "右上の円は採用したビジョン。" + "・".join(f"案{i}" for i in near) + "も右上（未来×具体）に入る。"] if near else []
    steps = ["| 案 | 修正前の案 | 象限 | ゾーン | 直したところ | 修正後 |", "| --- | --- | --- | --- | --- | --- |"]
    steps += [f"| {i} | " + " | ".join(r) + " |" for i, r in enumerate(rows, 1)]

    # 図4-9。長さの単位は cqw（図の内側の幅に対する％）
    def disc(size, color, ink, name, y):
        return (f'<div style="position:absolute;left:{34 - size / 2}cqw;top:{32 - size / 2}cqw;width:{size}cqw;height:{size}cqw;border-radius:50%;background:{color}"></div>',
                f'<div style="position:absolute;left:14cqw;top:{y - 1.5}cqw;width:40cqw;text-align:center;line-height:3cqw;font-size:2cqw;letter-spacing:0.1em;color:{ink}">{name}</div>')

    def label(name, voice, y):
        own = ["ビジョン"] if name in re.split("[（(]", zone)[0] else []
        own += [f"案{i}" for i, r in drafts if name in r[2]]
        who = f'<br><b style="color:{ORANGE}">{"・".join(own)}</b>' if own else ""
        return (f'<div style="position:absolute;left:46cqw;top:{y}cqw;width:22cqw;border-top:1px solid #222"></div>'
                f'<div style="position:absolute;left:45cqw;top:{y - 1}cqw;font-size:1.4cqw;line-height:2cqw">◀</div>'
                f'<div style="position:absolute;left:69.5cqw;top:{y - 2.6}cqw;width:29cqw;font-size:1.8cqw;line-height:1.5">{voice}{who}</div>')

    discs = [disc(56, "#F9E7DA", ORANGE, "Panic Zone", 9), disc(38, "#E4A980", ORANGE, "Stretch Zone", 18.5), disc(19, "#CF7034", "#fff", "Comfort Zone", 32)]
    zones = [f'<div style="max-width:960px;margin:0 auto;box-sizing:border-box;border:14px solid {ORANGE};background:#fff;color:#222;container-type:inline-size">',
             '<div style="position:relative;height:64cqw">', *(d for d, _ in discs), *(n for _, n in discs),
             label("パニック", "無理！<br>絶対にありえない！", 9), label("ストレッチ", "難しい！<br>だけど頑張ればなんとかなるかも", 18.5),
             label("コンフォート", "簡単！<br>すぐにできそう", 32), "</div>", "</div>"]
    rest = lines[last:]
    at = next(i for i, l in enumerate(rest) if l.startswith("**ゾーン判定**")) + 1
    return "\n".join(lines[:first] + [matrix] + note + ["", "**案を直した経過**", ""] + steps + rest[:at] + [""] + zones + [""] + rest[at:])


def vision_timeline(text):
    """MVC の表を、教科書の図4-2と同じ時間軸の図に置き換える。"""
    lines = text.splitlines()
    idx = [i for i, l in enumerate(lines) if l.startswith("|")][:4]
    rows = [[c.strip() for c in lines[i].strip().strip("|").split("|")] for i in idx]
    if len(rows) != 4 or any(len(r) != 3 for r in rows) or [h.split()[-1] for h in rows[0]] != ["MISSION", "CONCEPT", "VISION"]:
        return text
    td, _, _, _, tr, start = boxes([0, 6, 19, 32, 37, 50, 63, 68, 81, 92.8, 94, 100], {})
    start = start.replace("border:none", f"border:14px solid {ORANGE};background:#fff", 1)
    black, dash = "#222", "1px dashed #333"

    def three(make):
        """3つの列に同じ形のセルを置く。"""
        c = [make(k) for k in range(3)]
        return tr(td(0, 6), td(6, 32, *c[0]), td(32, 37), td(37, 63, *c[1]), td(63, 68), td(68, 94, *c[2]), td(94, 100))

    def gray(k):
        time, name = rows[0][k].split()
        words = f"<b>{rows[3][k]}</b>" if name == "CONCEPT" else rows[3][k]
        return (f'<div style="color:{ORANGE};font-size:1.15em;letter-spacing:0.12em">{name}</div><div style="margin-top:8px">{words}</div>',
                f"background:#e6e6e6;color:{black};text-align:center;vertical-align:middle;padding:16px 12px;height:110px")

    axis = "border-bottom:2px solid #222;height:14px;"
    fig = "\n".join([
        start,
        three(lambda k: (f"<b>{rows[0][k].split()[0]}</b>", f"color:{ORANGE};text-align:center;padding:18px 0 6px")),
        tr(td(0, 19, '<span style="margin-right:-5px">●</span>',
              f"color:{black};text-align:right;vertical-align:middle;font-size:11px;line-height:1", 2),
           td(19, 50, "", f"{axis}border-left:{dash}"), td(50, 81, "", f"{axis}border-left:{dash}"),
           td(81, 92.8, "", f"{axis}border-left:{dash}"),
           td(92.8, 94, "▶", f"color:{black};text-align:center;vertical-align:middle;font-size:11px;line-height:1", 2), td(94, 100)),
        tr(td(19, 50, "", f"border-left:{dash};height:14px"), td(50, 81, "", f"border-left:{dash}"),
           td(81, 92.8, "", f"border-left:{dash}"), td(94, 100)),
        three(lambda k: ("", "height:6px")),
        three(gray),
        three(lambda k: ("∧", f"color:{black};text-align:center;vertical-align:bottom;border-bottom:1px solid #333;height:24px;font-size:14px;line-height:0.7")),
        three(lambda k: (rows[2][k], f"color:{black};text-align:center;padding:14px 6px;border-bottom:1px solid #333")),
        three(lambda k: ("", "height:20px")),
        "</table>"])
    return "\n".join(lines[:idx[0]] + [fig] + lines[idx[-1] + 1:])


def pyramid(tables):
    """6マスの表2つを、教科書の図4-10と同じ三角形の配置と矢印に置き換える。"""
    box = {}
    for cell in re.findall(r"<td[^>]*>(.*?)</td>", tables, re.S):
        m = re.match(r"\s*<b>([A-Z]+)｜(.+?)</b>(?:<br>)?(.*)", cell, re.S)
        if m:
            box[m.group(1)] = (m.group(2), m.group(3).strip().replace("\n", " "))
    if set(box) != {"CUSTOMER", "COMPETITOR", "COMPANY", "MISSION", "CONCEPT", "VISION"}:
        return tables

    td, head, body, arrow, tr, start = boxes([0, 15, 17.5, 25, 30, 35, 47.5, 52.5, 65, 70, 82.5, 85, 87.5, 100], box)
    return "\n".join([
        start,
        tr(td(0, 35), head(35, 65, "CUSTOMER"), td(65, 100)),
        tr(td(0, 35, "", "height:50px"), body(35, 65, "CUSTOMER", 2), td(65, 100)),
        tr(td(0, 25, "", "height:50px"), td(25, 35, "", f"border-top:{LINE};border-left:{LINE}"), td(65, 100)),
        tr(td(0, 15), arrow(15, 35, "↓"), td(35, 100)),
        tr(td(0, 17.5), head(17.5, 47.5, "COMPETITOR"), td(47.5, 52.5), head(52.5, 82.5, "COMPANY"), td(82.5, 100)),
        tr(td(0, 17.5), body(17.5, 47.5, "COMPETITOR"), arrow(47.5, 52.5, "→"), body(52.5, 82.5, "COMPANY"), td(82.5, 100)),
        tr(td(0, 52.5), arrow(52.5, 65, "↓"), td(65, 100)),
        tr(head(0, 30, "MISSION"), td(30, 35), head(35, 65, "CONCEPT"), td(65, 70), head(70, 100, "VISION")),
        tr(body(0, 30, "MISSION"), td(30, 35), body(35, 65, "CONCEPT"), arrow(65, 70, "←"), body(70, 100, "VISION")),
        tr(td(0, 15), td(15, 82.5, "", f"border-left:{LINE}"), arrow(82.5, 87.5, "↑"), td(87.5, 100)),
        tr(td(0, 15), td(15, 85, "", f"border-left:{LINE};border-right:{LINE};border-bottom:{LINE};height:8px"), td(85, 100)),
        "</table>"])


def pyramid_sheet(text):
    return re.sub(r"<table>(?:(?!</table>).)*CUSTOMER.*?</table>\s*<table>.*?</table>",
                  lambda m: pyramid(m.group(0)), text, flags=re.S)


def syntax_form(no, kind, a, b):
    """構文ごとの教科書の図（図5-3〜5-13）の、箱とつなぎの言葉の部分。kind はつなぎの言葉を選ぶ手がかり。"""
    def td(content, style, span=1):
        attr = f' colspan="{span}"' if span > 1 else ""
        return f'<td{attr} style="border:none;background:transparent;color:#222;text-align:center;vertical-align:middle;{style}">{content}</td>'

    box = lambda words: td(words, "background:#e6e6e6;padding:20px 14px")
    word = lambda words: td(f"<b>{words}</b>", "padding:12px 2px;white-space:nowrap")
    tr = lambda *cells: '<tr style="border:none;background:transparent">' + "".join(cells) + "</tr>"
    gap = td("", "padding:0")
    if no in "①②③④":
        mid, end = {"①": ("を", "に") if "を" in kind and "から" not in kind else ("から", "へ"), "②": ("ではなく", "") if "ではなく" in kind else ("より", ""),
                    "③": ("要らない", "") if re.search("要らない|いらない|なくていい", kind) else ("のない", ""), "④": ("のような", "")}[no]
        return (4, 36, 16, 36, 8), [tr(gap, box(a), word(mid), box(b), word(end))]
    if no == "⑤":
        return (15, 70, 15), [tr(gap, box(a), gap), tr(gap, word("をひっくり返すと"), gap), tr(gap, box(b), gap)]
    if no == "⑥":
        return (8, 36, 12, 36, 8), [tr(gap, box(a), gap, box(a), gap), tr(gap, word("OR"), word("▶"), word("AND"), gap), tr(gap, box(b), gap, box(b), gap)]
    if no == "⑦":
        return (14, 38, 34, 14), [tr(gap, box(a), word("をすべての人に"), gap)]
    if no == "⑧":
        return (10, 28, 40, 12, 10), [tr(gap, word("ひとりにひとつ"), box(a), word("を"), gap)]
    if no == "⑨":
        slid = td(b, "border:1px dashed #333;padding:20px 14px")
        return (6, 34, 20, 34, 6), [tr(gap, box(a), word("ズラす<br>→"), slid, gap)]
    small = lambda words: td(f'<b style="color:{ORANGE}">{words}</b>', "padding:0 0 8px")
    return (8, 36, 12, 36, 8), [tr(gap, small("意味"), gap, small("数字・記号・単語"), gap), tr(gap, box(a), word("→"), box(b), gap)]


SYNTAX_NAMES = ["① 変革話法", "② 比較強調法", "③ 不の解消法", "④ メタファー法", "⑤ 反転法", "⑥ 矛盾法", "⑦ デモクラタイズ", "⑧ パーソナライズ", "⑨ スライド法", "⑩ 記号化"]


def syntax_fit(text):
    """「構文の適切さ」の表を、○△× を色分けした一覧の図に置き換える（教科書に対応する図はなく、枠と色だけをそろえる）。判断の根拠は図の下の表に残す。"""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.strip() == "## 構文の適切さ"), None)
    if start is None:
        return text
    first, last, rows = table_rows(lines[start:])
    first, last = first + start, last + start
    if len(rows) != 12 or [r[0] for r in rows[2:]] != SYNTAX_NAMES or any(len(r) != 7 or set(r[1:6]) - set("○△×") for r in rows[2:]):
        return text
    best = value(text, "おすすめの構文")[:1]
    color = {"○": f"background:{ORANGE};color:#fff", "△": "background:#F6DCC8", "×": "background:#e6e6e6;color:#777"}
    center = "text-align:center;vertical-align:middle;"
    line = "border-bottom:3px solid #fff;border-right:3px solid #fff;"
    head = cell() + cell() + "".join(cell(f'<b style="color:{ORANGE}">{h}</b>', center + "padding:4px 2px 8px") for h in (*rows[0][1:6], "○の数")) + cell()
    body = []
    for r in rows[2:]:
        on = r[0][0] == best
        name = f"<b>{r[0]}</b>" + ('<br><small>おすすめ</small>' if on else "")
        body.append(cell() + cell(name, (f"background:{ORANGE};color:#fff;" if on else "background:#e6e6e6;") + line + "vertical-align:middle;padding:10px 14px;line-height:1.4")
                    + "".join(cell(f'<b style="font-size:1.2em">{m}</b>', center + line + color[m] + ";padding:8px 2px") for m in r[1:6])
                    + cell(f'<b style="font-size:1.2em">{r[1:6].count("○")}</b>', center + (f"color:{ORANGE}" if on else "")) + cell())
    fig = framed("どの構文がこの案件に合うか", (3, 24, 12.5, 12.5, 14, 12.5, 12.5, 6, 3), [head, *body], 0)
    basis = ["| 構文 | 判断の根拠 |", "| --- | --- |"] + [f"| {r[0]} | {r[6]} |" for r in rows[2:]]
    return "\n".join(lines[:first] + fig + ["", "**判断の根拠**", ""] + basis + lines[last:])


def patterns_sheet(text):
    return syntax_cards(syntax_fit(text))


def syntax_cards(text):
    """10の構文の表を、構文ごとの図（図5-3〜5-13）を2列に並べたものに置き換える。「当てはめ」の欄がない古いファイルでは、箱に A・B・X を入れる。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    if len(rows) != 12 or [r[0] for r in rows[2:]] != SYNTAX_NAMES or len({len(r) for r in rows}) != 1 or len(rows[0]) not in (4, 5):
        return text
    best = value(text, "おすすめの構文")[:1]

    def card(r):
        no, (phrase, mark, note) = r[0][0], r[-3:]
        a, _, b = (r[1] if len(r) == 5 else "X" if no in "⑦⑧" else "A／B").partition("／")
        widths, body = syntax_form(no, phrase, a, b)
        size = "".join(f'<td style="width:{w}%;height:0;padding:0;border:none"></td>' for w in widths)
        tag = f'　<small style="background:{ORANGE};color:#fff;padding:3px 10px">おすすめ</small>' if no == best else ""
        return (f'<td style="width:50%;border:10px solid {ORANGE};background:#fff;color:#222;vertical-align:top;padding:16px 10px;text-align:center">'
                f'<div style="color:{ORANGE};margin-bottom:12px"><b style="font-size:1.2em;letter-spacing:0.1em">{r[0]}</b>{tag}</div>'
                f'<table style="width:100%;table-layout:fixed;border:none;border-collapse:collapse;background:#fff;font-size:0.9em"><tr style="border:none;background:transparent">{size}</tr>{"".join(body)}</table>'
                f'<div style="margin:16px 0 8px"><b style="font-size:1.15em">{phrase}</b>　<b style="color:{ORANGE};font-size:1.3em">{mark}</b></div>'
                f'<div style="text-align:left;font-size:0.85em;line-height:1.6;padding:0 8px">{note}</div></td>')

    cards = [card(r) for r in rows[2:]]
    fig = ['<table style="width:100%;table-layout:fixed;border:none;border-collapse:separate;border-spacing:10px;background:transparent">',
           *('<tr style="border:none;background:transparent">' + "".join(cards[i:i + 2]) + "</tr>" for i in range(0, 10, 2)), "</table>"]
    return "\n".join(lines[:first] + fig + ["", "◎○△ は案の評価。"] + lines[last:])


def syntax_sheet(text):
    """構文シートの案を、教科書の図5-3〜5-13と同じ「灰色の箱とつなぎの言葉」の図にして、表の上に置く。"""
    lines = text.splitlines()
    first, _, rows = table_rows(lines)
    title = re.search(r"構文([①-⑩])\s*(\S+)", lines[0])
    if not title or len(rows) < 3 or any(len(r) != len(rows[0]) for r in rows):
        return text
    used, best = value(text, "採用した案"), value(text, "いちばんの案")
    row = next((r for v in (used, best) for r in rows[2:] if r[-3] == v), None)
    if not row:
        return text
    no, name = title.groups()
    c = row[1:-3]
    kind = c[0] if no in "①②③" else ""
    widths, body = syntax_form(no, kind, *((c[1], c[2]) if no in "①②③" else (c[0], c[1] if len(c) > 1 else "")))
    def cell(content, style, span):
        return f'<td colspan="{span}" style="border:none;background:transparent;color:#222;text-align:center;vertical-align:middle;{style}">{content}</td>'

    tr = lambda *cells: '<tr style="border:none;background:transparent">' + "".join(cells) + "</tr>"
    n = len(widths)
    fig = [f'<table style="width:100%;table-layout:fixed;border:14px solid {ORANGE};border-collapse:collapse;background:#fff">',
           tr(*(f'<td style="width:{w}%;height:0;padding:0;border:none"></td>' for w in widths)),
           tr(cell(f'<b style="font-size:1.2em;letter-spacing:0.1em">{no} {name}</b>', f"color:{ORANGE};padding:18px 0 14px", n)), *body,
           tr(cell(f'<small>{"採用した案" if row[-3] == used else "いちばんの案（採用はしていない）"}</small><br><b style="font-size:1.2em">{row[-3]}</b>', "padding:18px 12px 20px", n)),
           "</table>"]
    return "\n".join(lines[:first] + fig + [""] + lines[first:])


def framed(title, widths, rows, space=12):
    """オレンジの外枠と見出しの図（図5-1・5-2）。widths は列の幅（％）、rows は1行ずつの <td> の並び、space は行のあいだの余白。"""
    row = lambda cells: f'<tr style="border:none;background:transparent">{cells}</tr>'
    blank = f'<td colspan="{len(widths)}" style="border:none;height:%dpx;padding:0"></td>'
    out = [f'<table style="width:100%;table-layout:fixed;border:14px solid {ORANGE};border-collapse:collapse;background:#fff">',
           row("".join(f'<td style="width:{w}%;height:0;padding:0;border:none"></td>' for w in widths)),
           row(f'<td colspan="{len(widths)}" style="border:none;color:{ORANGE};text-align:center;padding:20px 0 16px"><b style="font-size:1.3em;letter-spacing:0.12em">{title}</b></td>')]
    for i, cells in enumerate(rows):
        out += ([row(blank % space)] if i and space else []) + [row(cells)]
    return out + [row(blank % 24), "</table>"]


def cell(words="", style=""):
    return f'<td style="border:none;background:transparent;color:#222;padding:0;{style}">{words}</td>'


CONDITIONS = {"①": "「顧客目線」で書けているか", "②": "「ならでは」の発想はあるか",
              "③": "「スケール」は見込めるか", "④": "「シンプル」な言葉になっているか"}


def check_sheet(text):
    """点検シートの4条件の表を、教科書の図1-10「機能するコンセプトの条件」の形に置き換える。右側に判定と理由を書き、最も弱い条件に印を付ける。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    if (len(rows) != 6 or [r[0][:1] for r in rows[2:]] != list(CONDITIONS)
            or any(len(r) != 4 or r[1] not in ("○", "△", "×") for r in rows[2:])):
        return text
    weak = value(text, "最も弱い条件")[:1]
    body = []
    for name, mark, why, fix in rows[2:]:
        no, en = name[0], name.split()[-1]
        tag = f'<div style="margin-top:8px"><b style="background:{ORANGE};color:#fff;font-size:0.8em;padding:3px 10px">最も弱い条件</b></div>' if no == weak else ""
        advice = f'<div style="margin-top:8px"><b style="color:{ORANGE}">直すなら</b>　{fix}</div>' if fix.strip("―—- ") else ""
        body.append(cell() + cell(f'<b style="color:{ORANGE};font-size:1.8em">{"①②③④".index(no) + 1}</b>', "background:#e6e6e6;text-align:center;vertical-align:middle;padding:16px 0")
                    + cell(f'<b style="font-size:1.1em">{CONDITIONS[no]}</b><br><span style="color:{ORANGE};letter-spacing:0.15em">{en}?</span>{tag}',
                           "background:#e6e6e6;vertical-align:middle;padding:16px 10px 16px 0;line-height:1.6")
                    + cell(f'<b style="font-size:2em;color:{"#222" if mark == "○" else ORANGE}">{mark}</b>', "text-align:center;vertical-align:middle")
                    + cell(why + advice, "vertical-align:middle;padding:10px 0;line-height:1.6") + cell())
    return "\n".join(lines[:first] + framed("機能するコンセプトの条件", (3, 7, 29, 9, 49, 3), body) + ["", "**コンセプトと似て非なるもの**", ""] + lines[last:])


def three_points(text):
    """3点整理の表を、教科書の図5-1と同じ図に置き換える。核心に選んだ行は、左の見出しをオレンジにする。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    core = re.split("[（(]", value(text, "新しい意味の核心"))[0]
    names, ends = ("顧客", "目的", "役割"), ("が", "ために", "の役割を担う")
    if len(rows) != 5 or any(len(r) != 2 for r in rows) or any(n not in r[0] for n, r in zip(names, rows[2:])):
        return text
    picked = [n for n in names[1:] if n in core or "両方" in core]
    body = []
    for n, end, r in zip(names, ends, rows[2:]):
        words = r[1][:-len(end)] if r[1].endswith(end) else r[1]
        color = f"background:{ORANGE};color:#fff" if n in picked else "background:#e6e6e6"
        body.append(cell() + cell(f'<b style="font-size:1.15em;letter-spacing:0.15em">{n}</b>', f"{color};text-align:center;vertical-align:middle;padding:20px 4px")
                    + cell() + cell(words, "background:#e6e6e6;text-align:center;vertical-align:middle;padding:20px 18px")
                    + cell(f"<b>{end}</b>", "vertical-align:middle;padding-left:16px") + cell())
    note = ["", f"オレンジの見出しは、新しい意味の核心に選んだ「{'」と「'.join(picked)}」。"] if picked else []
    return "\n".join(lines[:first] + framed("コンセプトの3点整理法", (5, 15, 2, 57, 18, 3), body) + note + lines[last:])


def keyphrase_types(text):
    """キーフレーズの候補を、教科書の図5-2と同じ3類型の図に置く。削ぎ落とす過程は、上から下への流れにする。良い点・弱い点は図の下の表に残す。"""
    lines = text.splitlines()
    first, last, rows = table_rows(lines)
    kinds = [("目的型", "「動詞」で記述"), ("役割型", "「名詞」で記述"), ("連結型", "「動詞」+「名詞」で記述")]
    chosen, concept, steps = value(text, "選んだ型"), value(text, "確定コンセプト"), value(text, "削ぎ落とす過程")
    names = [k for k, _ in kinds]
    if len(rows) < 3 or any(len(r) != 5 or r[1] not in names for r in rows[2:]) or not concept or not chosen.startswith(tuple(names)):
        return text

    def phrases(kind):
        out = []
        for r in rows[2:]:
            if r[1] == kind:
                used = re.sub("（指定）$", "", r[0]) == concept
                out.append(f'<div style="margin:14px 0">' + (f'<b style="color:{ORANGE};font-size:1.1em">{r[0]}</b><br><small>（採用）</small>' if used else r[0]) + "</div>")
        return "".join(out) or "―"

    def three(make):
        gap = cell()
        return gap + gap.join(cell(*make(k, how)) for k, how in kinds) + gap

    on = lambda k: f"background:{ORANGE};color:#fff" if chosen.startswith(k) else "background:#e6e6e6"
    fig = framed("キーフレーズの3類型", (3, 29.5, 2.75, 29.5, 2.75, 29.5, 3), [
        three(lambda k, how: (f'<b style="font-size:1.3em;letter-spacing:0.15em">{k}</b>', f"{on(k)};text-align:center;padding:20px 4px")),
        three(lambda k, how: (f"<b>{how}</b>", f"{on(k)};text-align:center;padding:12px 4px")),
        three(lambda k, how: (phrases(k), "border:1px solid #333;text-align:center;vertical-align:middle;padding:10px 14px;height:150px"))])
    flow = []
    parts = [s.strip() for s in steps.split("→") if s.strip()]
    if len(parts) > 1:
        down = '<div style="line-height:1.8">↓</div>'
        parts[-1] = f'<b style="font-size:1.3em">{parts[-1]}</b>'
        flow = ["**削ぎ落とす過程**", "", '<div style="text-align:center;max-width:760px;margin:0 auto 24px">' + down.join(f"<div>{s}</div>" for s in parts) + "</div>", ""]
    before = [l for l in lines[:first] if not (flow and l.startswith("**削ぎ落とす過程**"))]
    return "\n".join(before + flow + fig + ["", "**候補の比較**", ""] + lines[first:])


GRAY = "#d3d3d3"


def panel(label, words, size="", colspan=1):
    """灰色の台紙に置く白い枠（図6-1・6-9）。label は枠の上に置くオレンジの見出し。"""
    return (f'<td colspan="{colspan}" style="border:1px solid #aaa;background:#fff;color:#222;text-align:center;vertical-align:top;padding:14px 18px 20px;{size}">'
            f'<div style="color:{ORANGE};letter-spacing:0.12em;margin-bottom:10px">{label}</div>{words}</td>')


def sheet(rows):
    """白い枠を並べる灰色の台紙。rows は1行ずつの <td> の並び。"""
    row = lambda cells: f'<tr style="border:none;background:transparent">{cells}</tr>'
    return [f'<table style="width:100%;table-layout:fixed;border:12px solid {GRAY};border-collapse:separate;border-spacing:12px;background:{GRAY}">',
            *(row(c) for c in rows), "</table>"]


def concept_sheet(text):
    """コンセプトシートの表を、教科書の図6-1・6-5と同じ「灰色の台紙に白い枠」の図に置き換える。"""
    m = re.search(r"<table>.*?</table>", text, re.S)
    if not m:
        return text
    rows = []
    for tr in re.findall(r"<tr>(.*?)</tr>", m.group(0), re.S):
        cells = re.findall(r"<td[^>]*>\s*<b>([A-Z ]+)｜(.+?)</b>(?:<br>)?(.*?)</td>", tr, re.S)
        if len(cells) not in (1, 2) or len(cells) != tr.count("<td"):
            return text
        out = ""
        for en, ja, words in cells:
            words = words.strip().replace("\n", " ")
            if en == "CONCEPT":
                words = f'<div style="font-size:1.6em;line-height:1.5">{words}</div>'
            elif en == "IMAGE":
                words = f'<div style="padding:34px 8%;text-align:left">{words}</div>'
            elif en == "OTHERS":
                words = f'<div style="text-align:left">{words}</div>'
            elif en in ("KEY BENEFIT", "SUB BENEFIT"):
                words = f"<b>{words}</b>"
            out += panel(f"{en} ｜ <b>{ja}</b>", words, colspan=3 - len(cells))
        rows.append(out)
    return text[:m.start()] + "\n".join(sheet(rows)) + text[m.end():]


def marketing_sheet(text):
    """マーケティングコンセプトを、教科書の図6-9・6-10と同じ3つの枠に、構成の表を図6-9の「上から下への流れ」に置き換える。"""
    parts = re.split(r"^## (.+)$", text, flags=re.M)
    doc = {k.strip(): v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    if not all(doc.get(k) for k in ("CONCEPT & NAMING", "IMAGE", "TEXT", "構成")):
        return text
    first, last, rows = table_rows(doc["構成"].splitlines())
    if len(rows) < 4 or any(len(x) != 2 for x in rows):
        return text
    lines = lambda k: "<br>".join(l.strip() for l in doc[k].splitlines() if l.strip())
    top = sheet([panel("CONCEPT &amp; NAMING", f'<b style="font-size:1.5em;line-height:1.6">{lines("CONCEPT & NAMING")}</b>'),
                 panel("IMAGE", f'<div style="padding:34px 8%;text-align:left">{lines("IMAGE")}</div>'),
                 panel("TEXT", f'<div style="padding:10px 8% 14px;text-align:left;line-height:2">{lines("TEXT")}</div>')])
    down = '<div style="font-size:1.3em;line-height:1.7">↓</div>'
    flow = sheet([panel("TEXT の構成", down.join(f'<div style="padding:0 8%"><b style="font-size:1.1em">{a}</b><br>{b}</div>' for a, b in rows[2:]))])
    other = doc["構成"].splitlines()
    out = [parts[0].strip(), "", *top, "", "## 構成", "", *other[:first], *flow, *other[last:]]
    for k, v in zip(parts[1::2], parts[2::2]):
        if k.strip() not in ("CONCEPT & NAMING", "IMAGE", "TEXT", "構成"):
            out += ["", f"## {k.strip()}", v.strip()]
    return "\n".join(out)


def mvv_figure(box, concept):
    """図6-13。3つの箱の下から、コンセプトがバリューを支える。"""
    td, _, _, _, tr, start = boxes([0, 32, 34, 44, 50, 56, 66, 68, 100], {})
    head = lambda a, b, name, color: td(a, b, name, f"background:{color};color:#fff;border:1px solid #333;text-align:center;letter-spacing:0.15em;padding:14px 4px")
    body = lambda a, b, words, more="": td(a, b, words, f"background:#fff;color:#222;border:1px solid #333;text-align:center;vertical-align:middle;padding:18px 12px;height:110px;{more}")
    up = lambda a, b, side: td(a, b, "↑", f"color:#222;text-align:{side};font-size:24px;line-height:1;padding:10px 0")
    left = '<div style="display:inline-block;text-align:left;line-height:1.9">' + box["VALUES"] + "</div>"
    order = [(0, 32, "① ", "MISSION"), (34, 66, "③ ", "VALUES"), (68, 100, "② ", "VISION")]
    gap = [td(32, 34), td(66, 68)]
    weave = lambda c: tr(c[0], gap[0], c[1], gap[1], c[2])
    return [start, weave([head(a, b, no + k, ORANGE) for a, b, no, k in order]),
            weave([body(a, b, left if k == "VALUES" else box[k]) for a, b, _, k in order]),
            tr(td(0, 34), up(34, 44, "right"), up(44, 56, "center"), up(56, 66, "left"), td(66, 100)),
            tr(td(0, 34), head(34, 66, "CONCEPT", "#707070"), td(66, 100)),
            tr(td(0, 34), body(34, 66, concept, "height:80px"), td(66, 100)), "</table>"]


def values_flow(rows):
    """図6-17。発掘した行動 → 理想的な行動 → バリュー の3列。採用しなかった行動は薄い字にする。"""
    head = lambda name: f'<div style="background:{ORANGE};color:#fff;text-align:center;letter-spacing:0.15em;padding:14px 4px;margin-bottom:12px">{name}</div>'
    item = lambda words, more="": f'<div style="text-align:center;padding:7px 4px;line-height:1.5;{more}">{words}</div>'
    group = lambda name, kind: head(name) + ("".join(item(r[0]) for r in rows if kind in r[1]) or item("―"))
    ideal = head("理想的な行動") + "".join(item(r[2], "" if r[3].startswith("採用") else "color:#999") for r in rows)
    done = list(dict.fromkeys(r[5] for r in rows if r[3].startswith("採用")))
    value_list = head("バリュー") + "".join(item(f"<b>{v}</b>") for v in done)
    td = lambda words, color, side="": f'<td style="width:33.3%;border:none;{side}background:{color};color:#222;vertical-align:top;padding:20px 16px">{words}</td>'
    dash = "border-left:1px dashed #333;"
    return ['<table style="width:100%;table-layout:fixed;border:1px solid #333;border-collapse:collapse;background:#fff">',
            '<tr style="border:none;background:transparent">'
            + td(group("残すべき行動", "残す") + '<div style="height:20px"></div>' + group("変えるべき行動", "変える"), "#e6e6e6")
            + td(ideal, "#f3f3f3", dash) + td(value_list, "#fff", dash) + "</tr>", "</table>"]


def values_sheet(text):
    """MVV の表を図6-13に、策定シートの表を図6-17に置き換える。選定の理由は図の下の表に残す。"""
    lines = text.splitlines()
    first, last, mvv = table_rows(lines)
    concept = re.search(r"^（土台のコンセプト[：:]\s*(.+)）$", text, re.M)
    names = [h.split()[-1] for h in mvv[0]] if mvv else []
    first2, last2, rows = table_rows(lines[last:])
    first2, last2 = first2 + last, last2 + last
    body = rows[2:]
    if (names != ["MISSION", "VISION", "VALUES"] or len(mvv) != 3 or len(mvv[2]) != 3 or not concept or not body
            or any(len(r) != 6 or ("残す" in r[1]) == ("変える" in r[1]) or not r[3].startswith(("採用", "不採用")) for r in body)):
        return text
    middle = [l for l in lines[last:first2] if l != concept.group(0)]
    reasons = ["| 発掘した行動 | 区分 | 選定 | 理由 | バリュー |", "| --- | --- | --- | --- | --- |"] + [f"| {r[0]} | {r[1]} | {r[3]} | {r[4]} | {r[5]} |" for r in body]
    note = ["", "「理想的な行動」の薄い字は、採用しなかった行動。", "", "**選定の理由**", ""]
    return "\n".join(lines[:first] + mvv_figure(dict(zip(names, mvv[2])), concept.group(1)) + middle
                     + values_flow(body) + note + reasons + lines[last2:])


# 最終出力で、図の形に置き換えるファイル
FIGURES = {"1-check": check_sheet, "1-structure": structure_flower, "2-question-matrix": question_matrix, "2-reframing": reframing_grid,
           "3-insight": insight_sheet, "3-competitor": competitor_map, "3-benefit": benefit_columns,
           "3-insight-story": four_cs, "4-mission": mission_sheet, "4-vision": vision_sheet,
           "4-vision-story": vision_timeline, "4-pyramid": pyramid_sheet,
           "5-three-points": three_points, "5-patterns": patterns_sheet, "5-keyphrase": keyphrase_types,
           "6-concept-sheet": concept_sheet, "6-marketing-text": marketing_sheet, "6-values": values_sheet}
SYNTAX_SHEETS = "5-syntax-*.md"


def value(text, name):
    if name == "VALUES":
        m = re.search(r"^\|[^\n]*VALUES[^\n]*\n\|[-| :]+\n\|(.+)\|\s*$", text, re.M)
        return m.group(1).split("|")[-1].strip() if m else ""
    m = re.search(r"^(?:- )?(?:\*\*)?" + re.escape(name) + r"(?:\*\*)?\s*[：:]\s*(.+)$", text, re.M)
    return m.group(1).strip().replace("|", "｜") if m else ""


def toc(text):
    """章へのリンクと、その章に入るシート名。"""
    lines = []
    for m in re.finditer(r"^(##|###) (.+)$", text, re.M):
        title = m.group(2).strip()
        if title in ("まとめ", "目次"):
            continue
        if m.group(1) == "##":
            slug = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
            lines.append([f"- [{title}](#{slug})", []])
        else:
            lines[-1][1].append(re.sub(r"[：（].*", "", title))
    return "\n".join(h + ("：" + "／".join(c) if c else "") for h, c in lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--route", choices=["A", "B"], required=True)
    ap.add_argument("-o", "--output", type=Path)
    a = ap.parse_args()
    text = (TEMPLATES / NAMES[a.route]).read_text(encoding="utf-8")
    problems = []

    def fill(m):
        key, _, name = m.group(1).partition("#")
        if key == "案件名":
            return a.folder.resolve().name
        if key == "目次":
            return m.group(0)
        if key == "構文シート":  # あるものだけを番号順に入れる
            return "\n\n".join(tidy(syntax_sheet(p.read_text(encoding="utf-8"))) for p in sorted(a.folder.glob(SYNTAX_SHEETS)))
        path = a.folder / f"{key}.md"
        if not path.exists():
            problems.append(f"{key}.md がない")
            return ""
        doc = path.read_text(encoding="utf-8")
        if name == "図":
            m = re.search(r"<table.*?</table>", FIGURES[key](doc), re.S)
            if not m:
                problems.append(f"{key}.md を図にできない")
            return m.group(0) if m else ""
        if not name:
            return tidy(FIGURES.get(key, str)(doc))
        v = value(doc, name)
        if not v:
            problems.append(f"{key}.md に「{name}」がない")
        return v

    text = re.sub(r"\{\{(.+?)\}\}", fill, text)
    if problems:
        sys.exit("まとめられません:\n" + "\n".join(problems))
    text = text.replace("{{目次}}", toc(text))
    out = a.output or a.folder / "最終出力.md"
    out.write_text(text, encoding="utf-8")
    print(f"作成: {out}（{len(text)}文字）")


if __name__ == "__main__":
    main()
