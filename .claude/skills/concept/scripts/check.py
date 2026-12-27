#!/usr/bin/env python3
"""コンセプト立案の成果物を機械的に点検する（形式だけ。内容の良し悪しは見ない）。

使い方:
  python3 check.py output/<案件名> --route A     商品・サービス
  python3 check.py output/<案件名> --route B     組織
  python3 check.py output/<案件名>               ある分だけ点検
"""
import argparse, re, sys, unicodedata
from pathlib import Path

COMMON = ["0-brief", "2-question-matrix", "2-reframing", "3-insight", "3-competitor",
          "3-benefit", "3-insight-story", "4-mission", "4-vision", "4-vision-story",
          "4-pyramid", "5-three-points", "5-patterns", "5-keyphrase", "1-check", "1-structure"]
ROUTES = {"A": COMMON + ["6-concept-sheet", "6-marketing-text"], "B": COMMON + ["6-values"]}

# 各ファイルに必ずある欄名
LABELS = {
    "0-brief": ["種別", "ターゲット", "指定コンセプト", "入力された事実", "足りない情報"],
    "1-check": ["顧客目線", "ならでは", "スケール", "シンプル", "キャッチコピー", "アイデア", "テーマ", "最も弱い条件", "総合判定"],
    "1-structure": ["なぜ存在するか", "中心のコンセプト", "構成要素", "やらないこと", "判断基準", "一貫性", "対価の理由"],
    "2-question-matrix": ["与えられている問い", "自由度", "インパクト", "分類", "リフレーミング", "良問"],
    "2-reframing": ["CENTRAL QUESTION", "全体の問い", "主観の問い", "理想の問い", "動詞の問い", "破壊の問い", "目的の問い", "利他の問い", "自由の問い", "次へ持っていくもの"],
    "3-insight": ["ターゲット", "心理A", "心理B", "発見", "共感", "採用インサイト"],
    "3-competitor": ["カテゴリー", "ジョブ", "タイム", "弱点", "狙うべき弱点"],
    "3-benefit": ["ファクト", "メリット", "ベネフィット", "キーベネフィット"],
    "3-insight-story": ["CUSTOMER", "COMPETITOR", "COMPANY", "CONCEPT", "4行ストーリー", "しかし", "そこで", "文章化"],
    "4-mission": ["手段", "普遍性", "固有性", "ミッション"],
    "4-vision": ["修正前", "修正後", "象限", "ゾーン", "ビジョン", "見える情景", "反対意見"],
    "4-vision-story": ["MISSION", "CONCEPT", "VISION", "そもそも", "いつか", "そのためにいま"],
    "4-pyramid": ["CUSTOMER", "COMPETITOR", "COMPANY", "MISSION", "CONCEPT", "VISION"],
    "5-three-points": ["A 顧客", "B 目的", "C 役割", "新しい意味の核心"],
    "5-patterns": ["変革話法", "比較強調法", "不の解消法", "メタファー法", "反転法", "矛盾法", "デモクラタイズ", "パーソナライズ", "スライド法", "記号化", "構文の適切さ", "おすすめの構文", "おすすめの理由", "有望な3案"],
    "5-keyphrase": ["選んだ型", "削ぎ落とす過程", "2つの概念", "確定コンセプト", "採用した構文", "なぜこの構文か", "おすすめとの違い", "採用しなかった構文", "3回テスト", "1週間テスト"],
    **{f"5-syntax-{k}": ["書き出した材料", "コンセプト案", "いちばんの案", "選んだ理由", "点検", "この構文の限界", "採用した案"]
       for k in ("01-change", "02-compare", "03-pain", "04-metaphor", "05-reverse", "06-paradox", "07-democratize", "08-personalize", "10-symbol")},
    "5-slide": ["基本の組み合わせ", "時間", "場所", "対象", "便益", "有望な3案"],
    "6-concept-sheet": ["TARGET", "INSIGHT", "CONCEPT", "IMAGE", "KEY BENEFIT", "SUB BENEFIT", "FACT", "OTHERS"],
    "6-marketing-text": ["CONCEPT & NAMING", "IMAGE", "TEXT", "ダメ押し", "調査前の確認"],
    "6-values": ["MISSION", "VISION", "VALUES", "発掘", "理想的な行動", "選定", "バリュー", "全体の見直し"],
    "6-kpi": ["数値目標", "言語目標", "同時に満たす形", "束ねるコンセプト"],
}
# 確定コンセプトと同じ文言が入っているべきファイル
SAME_CONCEPT = ["1-check", "1-structure", "3-insight-story", "4-vision-story", "4-pyramid",
                "6-concept-sheet", "6-marketing-text", "6-values"]
SYNTAX = ["変革話法", "比較強調法", "不の解消法", "メタファー法", "反転法", "矛盾法", "デモクラタイズ", "パーソナライズ", "スライド法", "記号化"]
SHEETS = dict(zip(SYNTAX, ["01-change", "02-compare", "03-pain", "04-metaphor", "05-reverse", "06-paradox", "07-democratize", "08-personalize", None, "10-symbol"]))
CONTRAST = re.compile(r"けれ?ど|だけど|けれども|のに|しかし|一方で|が、|でも")


def norm(s):
    """句読点・空白・強調記号の違いを無視して比べる。"""
    s = unicodedata.normalize("NFKC", re.sub(r"<[^>]+>", "", s))
    return re.sub(r"[\s、。,.，．・「」『』*\"'“”！!]", "", s)


def label(text, name):
    m = re.search(r"\*\*" + re.escape(name) + r"\*\*[ \t]*[：:][ \t]*(.*)", text)
    return m.group(1).strip() if m else ""


def tables(text):
    """Markdown の表を [[セル…], …]（見出し行と区切り行を除く）で返す。"""
    out, cur = [], []
    for line in text.splitlines() + [""]:
        if line.strip().startswith("|"):
            cur.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif cur:
            out.append(cur[:1] + [r for r in cur[1:] if not all(re.fullmatch(r":?-+:?", c or "-") for c in r)])
            cur = []
    return out


def section(text, name):
    m = re.search(r"^##\s*" + re.escape(name) + r"\s*\n(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    return m.group(1).strip() if m else ""


def check_syntax(docs):
    """構文の適切さの表と、採用した構文・しなかった構文の書き漏れを見る。"""
    ng = []
    find = lambda words: [s for s in SYNTAX if s in words]
    best = []
    if "5-patterns" in docs:
        ideas = next((t for t in tables(docs["5-patterns"]) if "コンセプト案" in t[0]), [[]])
        if "当てはめ" not in ideas[0]:
            ng.append("5-patterns: 10の構文に「当てはめ」の欄がない")
        else:
            at = ideas[0].index("当てはめ")
            for r in ideas[1:]:
                parts = [x.strip() for x in r[at].split("／")] if len(r) > at else []
                if len(parts) != (1 if r[0][:1] in "⑦⑧" else 2) or not all(parts):
                    ng.append(f"5-patterns: 当てはめの書き方が違う（A／B の2つ。⑦⑧は1つ）: {r[0]}")
        table = next((t for t in tables(docs["5-patterns"]) if "材料" in t[0]), None)
        scores = {}
        for r in table[1:] if table else []:
            marks = [c.strip("*")[:1] for c in r[1:6]]
            if len(r) != 7 or not find(r[0]) or any(m not in ("○", "△", "×") for m in marks) or not r[6]:
                ng.append(f"5-patterns: 構文の適切さに空欄か○△×以外がある: {r[0]}")
            else:
                scores[find(r[0])[0]] = marks
        if table and len(table) != 11:
            ng.append(f"5-patterns: 構文の適切さが{len(table) - 1}行（10行のはず）")
        best = find(label(docs["5-patterns"], "おすすめの構文"))
        if len(best) != 1:
            ng.append("5-patterns: おすすめの構文は1つだけ書く")
        elif best[0] in scores:
            # ○の数 → インサイト → 競合との違い → 核心 の順に比べる
            rank = lambda m: (m.count("○"), *("×△○".index(x) for x in m[1:4]))
            usable = {k: rank(m) for k, m in scores.items() if m[0] != "×"}
            if best[0] not in usable:
                ng.append(f"5-patterns: 材料が×の「{best[0]}」をおすすめにしている")
            elif usable[best[0]] < max(usable.values()):
                top = "・".join(k for k, v in usable.items() if v == max(usable.values()))
                ng.append(f"5-patterns: 適切さの評価が最も高いのは「{top}」だが、おすすめは「{best[0]}」")
    if "5-keyphrase" in docs:
        used = find(label(docs["5-keyphrase"], "採用した構文"))
        if not used:
            ng.append("5-keyphrase: 採用した構文が読み取れない")
        else:
            table = next((t for t in tables(docs["5-keyphrase"]) if "採用しなかった構文" in t[0][0]), [[]])
            listed = [s for r in table[1:] if len(r) > 1 and r[1] for s in find(r[0])]
            left = [s for s in SYNTAX if s not in used and s not in listed]
            if left:
                ng.append(f"5-keyphrase: 採用しなかった理由がない構文: {'・'.join(left)}")
            if best and used != best and label(docs["5-keyphrase"], "おすすめとの違い")[:2] in ("", "なし"):
                ng.append(f"5-keyphrase: おすすめ「{best[0]}」と違う構文なのに、いきさつがない")
        if not label(docs["5-keyphrase"], "なぜこの構文か"):
            ng.append("5-keyphrase: 「なぜこの構文か」が空欄")
        final = label(docs["5-keyphrase"], "確定コンセプト")
        for s in used:
            if not SHEETS[s]:
                continue
            sheet = docs.get(f"5-syntax-{SHEETS[s]}")
            if sheet is None:
                ng.append(f"5-syntax-{SHEETS[s]}: 採用した構文「{s}」のシートがない")
            elif norm(label(sheet, "採用した案")) != norm(final):
                ng.append(f"5-syntax-{SHEETS[s]}: 「採用した案」が確定コンセプトと違う")
        for s, slug in SHEETS.items():
            if slug and s not in used and label(docs.get(f"5-syntax-{slug}", ""), "採用した案")[:2] not in ("", "なし"):
                ng.append(f"5-syntax-{slug}: 採用していない構文なのに「採用した案」がある")
    for name, text in docs.items():
        if not name.startswith("5-syntax-"):
            continue
        table = next((t for t in tables(text) if "コンセプト案" in t[0]), [[]])
        ideas = [norm(r[-3]) for r in table[1:] if len(r) == len(table[0]) and all(r)]
        if len(ideas) < 3:
            ng.append(f"{name}: 空欄のない案が{len(ideas)}つ（3つ以上）")
        for lb in ("いちばんの案", "採用した案"):
            v = label(text, lb)
            if not v or (v[:2] != "なし" and norm(v) not in ideas):
                ng.append(f"{name}: 「{lb}」が表の案と一致しない: {v}")
        marks = next((t for t in tables(text) if t[0][0] == "点検"), [[]])
        if len(marks) < 4 or any(r[1].strip("*")[:1] not in ("○", "△", "×") or not r[2] for r in marks[1:]):
            ng.append(f"{name}: 点検に空欄か○△×以外がある")
    return ng


def check(folder, route):
    ng, warn = [], []
    docs = {p.stem: p.read_text(encoding="utf-8") for p in folder.glob("*.md")}
    for f in ROUTES.get(route, []):
        if f not in docs:
            ng.append(f"{f}: ファイルがない")

    for name, text in docs.items():
        for lb in LABELS.get(name, []):
            if norm(lb) not in norm(text):
                ng.append(f"{name}: 欄「{lb}」がない")
        if re.search(r"<br>…|^…$|^\*\*[^*\n]+\*\*[ \t]*[：:][ \t]*（1[行文]", text, re.M):
            ng.append(f"{name}: テンプレートの記入例が残っている")

    get = lambda n: docs.get(n, "")

    if "2-question-matrix" in docs:
        rows = [r for t in tables(get("2-question-matrix")) for r in t[1:]]
        if len(rows) < 5:
            ng.append(f"2-question-matrix: 問いが{len(rows)}件（元の問い＋4件以上）")
        want = {("低", "大"): "悪問", ("高", "大"): "良問", ("低", "小"): "愚問", ("高", "小"): "クイズ"}
        for r in rows:
            if len(r) >= 5:
                exp = want.get((r[1].strip("*")[:1], r[3].strip("*")[:1]))
                if exp and exp not in r[4]:
                    ng.append(f"2-question-matrix: 「{r[0]}」は{exp}のはず")

    if "2-reframing" in docs:
        rows = [r for t in tables(get("2-reframing")) for r in t[1:]]
        for r in rows:
            ideas = [x for x in re.split(r"<br\s*/?>", r[-1]) if x.strip(" ・")]
            if len(ideas) < 2:
                ng.append(f"2-reframing: 「{r[0]}」のアイデアが2つ未満")
        if len(rows) != 8:
            ng.append(f"2-reframing: 視点が{len(rows)}行（8行のはず）")

    if "3-insight" in docs:
        ins = label(get("3-insight"), "採用インサイト")
        if not CONTRAST.search(ins):
            ng.append(f"3-insight: 採用インサイトが「AだけどB」になっていない: {ins}")

    if "3-competitor" in docs:
        layers = [r[0] for t in tables(get("3-competitor")) for r in t[1:]]
        if sum("ジョブ" in x for x in layers) < 2:
            ng.append("3-competitor: ジョブの競合が2つ未満")

    if "4-pyramid" in docs and "再設計" in label(get("4-pyramid"), "モード"):
        fix = [r for t in tables(section(get("4-pyramid"), "不具合と書き換え")) for r in t[1:]]
        if not fix:
            ng.append("4-pyramid: 再設計なのに「不具合と書き換え」の表がない")
        for r in fix:
            if len(r) < 4 or not all(r[:4]):
                ng.append(f"4-pyramid: 不具合と書き換えに空欄がある: {r[0]}")
            elif norm(r[1]) == norm(r[3]):
                ng.append(f"4-pyramid: 「{r[0]}」が書き換わっていない")
        if not section(get("4-pyramid"), "変わる商品内容"):
            ng.append("4-pyramid: 再設計なのに「変わる商品内容」がない")

    ng += check_syntax(docs)

    if "5-patterns" in docs:
        rows = [r for t in tables(get("5-patterns")) if "コンセプト案" in t[0] for r in t[1:]]
        if sum(bool(r[1]) for r in rows if len(r) > 1) < 10:
            ng.append("5-patterns: 10構文が埋まっていない")

    if "5-keyphrase" in docs:
        final = label(get("5-keyphrase"), "確定コンセプト")
        if not final:
            ng.append("5-keyphrase: 確定コンセプトが読み取れない")
        else:
            for n in SAME_CONCEPT:
                if n in docs and norm(final) not in norm(docs[n]):
                    ng.append(f"{n}: 確定コンセプト「{final}」と文言が違う")
            if len(norm(final)) > 25:
                warn.append(f"5-keyphrase: 確定コンセプトが{len(norm(final))}文字。長くないか確認")
            given = re.search(r"指定コンセプト\**\s*[：:]\s*(.+)", get("0-brief"))
            q = re.search(r"「(.+?)」", given.group(1)) if given else None
            if q and "なし" not in given.group(1)[:3] and norm(q.group(1)) != norm(final):
                warn.append(f"5-keyphrase: 指定コンセプト「{q.group(1)}」と確定が違う")

    # ミッション・ビジョンも、後の工程で同じ文言になっているか
    for src, name, users in (("4-mission", "ミッション", ["4-vision", "4-vision-story", "4-pyramid", "6-values"]),
                             ("4-vision", "ビジョン", ["4-vision-story", "4-pyramid", "6-values"])):
        words = label(get(src), name)
        if words:
            for n in users:
                if n in docs and norm(words) not in norm(docs[n]):
                    ng.append(f"{n}: {name}「{words}」と文言が違う")

    if "6-concept-sheet" in docs:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", get("6-concept-sheet"), re.S)
        body = lambda c: norm(re.sub(r"<b>.*?</b>", "", c, count=1, flags=re.S))
        key = [c for c in cells if "KEY BENEFIT" in c]
        sub = [c for c in cells if "SUB BENEFIT" in c]
        fact = [c for c in cells if "<b>FACT" in c]
        if len(key) != 1:
            ng.append(f"6-concept-sheet: KEY BENEFIT が{len(key)}個（1個のはず）")
        if len(sub) < 2:
            ng.append(f"6-concept-sheet: SUB BENEFIT が{len(sub)}個（2個以上）")
        if len(fact) != len(key) + len(sub):
            ng.append("6-concept-sheet: 便益とファクトが対になっていない")
        if "【入力】" in get("6-concept-sheet"):
            ng.append("6-concept-sheet: 【入力】の印が残っている（仮説だけに印を付ける）")
        for c in key + sub:
            if len(body(c)) > 40:
                ng.append(f"6-concept-sheet: 便益が長い（{len(body(c))}文字。20字前後が目安）: {body(c)[:20]}…")
        for c in fact:
            if len(body(c)) > 100:
                ng.append(f"6-concept-sheet: FACT が長い（{len(body(c))}文字）: {body(c)[:20]}…")
        for c in cells:
            if not body(c):
                ng.append(f"6-concept-sheet: 空欄がある: {norm(c)[:20]}")

    if "6-marketing-text" in docs:
        t = section(get("6-marketing-text"), "TEXT")
        n = len(re.sub(r"\s", "", t))
        (ng if not 200 <= n <= 300 else warn).append(
            f"6-marketing-text: TEXT {n}文字" + ("" if 200 <= n <= 300 else "（200〜300文字に収める）"))
        if "【" in t:
            ng.append("6-marketing-text: TEXT に【入力】【仮説】の印が残っている")

    if "6-values" in docs:
        tb = next((t for t in tables(get("6-values")) if "発掘" in t[0][0]), None)
        if not tb:
            ng.append("6-values: 策定シートの表がない")
        else:
            picked = [r for r in tb[1:] if len(r) >= 6 and r[3].strip("*").startswith("採用")]
            kinds = "".join(r[1] for r in tb[1:])
            if not 3 <= len(picked) <= 8:
                ng.append(f"6-values: 採用が{len(picked)}件（3〜8件）")
            if "残す" not in kinds or "変える" not in kinds:
                ng.append("6-values: 残す行動・変える行動の両方が必要")
            mvv = next((t for t in tables(get("6-values")) if any("VALUES" in c for c in t[0])), [[]])
            shown = norm(" ".join(" ".join(r) for r in mvv))
            words = [norm(r[5]) for r in picked if norm(r[5])]
            for w in {w for w in words if words.count(w) > 1}:
                ng.append(f"6-values: 複数の行動を1つのバリューに詰め込んでいる: {w}")
            for r in tb[1:]:
                if "【仮説】" in r[0]:
                    ng.append(f"6-values: 入力にない行動が発掘欄にある: {r[0][:25]}")
            if len(picked) == len(tb) - 1:
                ng.append("6-values: 何も落としていない（選定になっていない）")
            for r in picked:
                if norm(r[5]) and norm(r[5]) not in shown:
                    ng.append(f"6-values: MVV の表に「{r[5]}」がない")
                if not norm(r[5]):
                    ng.append(f"6-values: 「{r[2]}」のバリューが空欄")
    return ng, warn, len(docs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--route", choices=["A", "B"])
    a = ap.parse_args()
    if not a.folder.is_dir():
        sys.exit(f"フォルダがありません: {a.folder}")
    ng, warn, n = check(a.folder, a.route)
    if n == 0:
        sys.exit("点検するファイルがありません")
    for w in warn:
        print("[情報]", w)
    for x in ng:
        print("[NG]  ", x)
    print(f"結果: {n}ファイル / NG {len(ng)}件")
    sys.exit(1 if ng else 0)


if __name__ == "__main__":
    main()
