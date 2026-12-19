#!/usr/bin/env python3
"""从架构模型的组件层和设计页上的场景出图：先组件图，再逐个组件拆开；场景表画成时序图。explain.py 调它。

用法：figures.py 架构.als|- OUT_DIR [渲染.md 场景号…]        （没有架构模型时第一个参数写 -）
出 OUT_DIR/图.json（每张图的标题、说明、SVG 文件名，组件清单，脚本指出的问题）、每张图的 .d2 和 .svg、架构图.md（mermaid 写法，备用）、
组件.als 和求解结果（组件层的三条断言单独成一个小模型来查，几秒）。
画图用 D2（环境变量 D2，或 PATH 上的 d2，或 $D2_DIR 下的）；找不到时只出 .d2 和 mermaid 文字，不出 SVG。只出 SVG，不出 PNG。
组件层的约定见 references/architecture.md：abstract sig 组件 { 可依赖 }、fun 归属、fact 组件之间、abstract sig 外部、fun 用。
框的先后按连线关系排过（两列之间按相连位置的平均值来回排），线少交叉。一张图超过 LIMIT 个框就在「指出的」里报出来。"""
import glob, html, json, os, pathlib, re, shutil, subprocess, sys

S = pathlib.Path(__file__).resolve().parent


def find_d2():
    c = os.environ.get("D2") or shutil.which("d2") or next(iter(sorted(glob.glob(os.path.join(os.environ.get("D2_DIR", "d2-trial"), "d2-*/bin/d2")))[-1:]), None)
    return c if c and os.path.exists(c) else None
LIMIT = 12          # 一张图里最多几个框
arch, out = sys.argv[1], pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
raw = pathlib.Path(arch).read_text() if arch != "-" else ""
A = re.sub(r"(--|//).*", "", raw)


def members(parent):
    r = []
    for m in re.finditer(rf"one\s+sig\s+([^{{]+?)\s+extends\s+{parent}\b", A): r += [x.strip() for x in m.group(1).split(",")]
    return r
def note_of(name):
    m = re.search(rf"one\s+sig\s+[^{{\n]*\b{re.escape(name)}\b[^\n]*--\s*(.*)", raw)
    return m.group(1).strip() if m else ""
def block(kind, name):
    m = re.search(rf"{kind}\s+{name}\b[^{{]*\{{", A)
    if not m: return ""
    d, i = 1, m.end()
    while d: d += {"{": 1, "}": -1}.get(A[i], 0); i += 1
    return A[m.end():i - 1]
def pairs(expr):
    r = []
    for m in re.finditer(r"(\([^)]*\)|[^\s()+=]+)\s*->\s*(\([^)]*\)|[^\s()+=]+)", expr):
        for a in re.findall(r"[^\s()+]+", m.group(1)):
            for b in re.findall(r"[^\s()+]+", m.group(2)): r.append((a, b))
    return r

comps, methods, ext = members("组件"), members("方法"), members("外部")
routes = members("路由") or members("入口")
calls, own = pairs(block("fact", "谁调谁")), dict(pairs(block("fun", "归属")))
allow, uses, handle = set(pairs(block("fact", "组件之间"))), pairs(block("fun", "用")), pairs(block("fun", "处理"))
problems = []

res = ''
D = []
checks = []
if comps:
    # ── 求解器查：只取结构那一部分，单独成一个小模型 ──
    struct = ["abstract sig 方法 { 调: set 方法 }", f"one sig {', '.join(methods)} extends 方法 {{}}",
              "fact 谁调谁 {" + block("fact", "谁调谁") + "}",
              "abstract sig 组件 { 可依赖: set 组件 }", f"one sig {', '.join(comps)} extends 组件 {{}}",
              "fun 归属: 方法 -> 组件 {" + block("fun", "归属") + "}", "fact 组件之间 {" + block("fact", "组件之间") + "}"]
    asserts = re.findall(r"^assert\s+(\S+)\s*\{(.*)\}\s*$", A, re.M)
    mine = [(n, b) for n, b in asserts if "归属" in b or "可依赖" in b]
    struct += [f"assert {n} {{{b}}}\ncheck {n} for 3" for n, b in mine]
    (out / "组件.als").write_text("\n".join(struct) + "\n")
    r = subprocess.run([sys.executable, "-B", str(S / "alloy_run.py"), str(out / "组件.als"), "--out", str(out / "_alloy"), "--timeout", "120"], capture_output=True, text=True)
    (out / "组件.log").write_text(r.stdout + r.stderr)
    checks = json.loads((out / "_alloy" / "results.json").read_text()) if (out / "_alloy" / "results.json").exists() else []

    # 实际的调用上提到组件
    actual = {}
    for a, b in calls:
        ca, cb = own.get(a), own.get(b)
        if ca and cb and ca != cb: actual.setdefault((ca, cb), []).append((a, b))
    short = lambda m: m.split("_", 1)[1] if "_" in m and m[0].isupper() else m      # 类名开头的去掉类名；函数套函数的照写
    D = []   # (标题, 说明, mermaid, d2)


    def too_big(n, title):
        if n > LIMIT:
            problems.append(f"「{title}」有 {n} 个框，超过 {LIMIT} 个：这张图说不清。多半该在设计上把它拆开，而不是把图画大。")

    # ── 第一张：组件图 ──
    M = ["flowchart TB", "  classDef ext fill:#eef,stroke:#557", "  classDef store fill:#efe,stroke:#575", "  classDef bad stroke:#c00,stroke-width:3px"]
    d2 = ["direction: down"]
    for e in ext: M.append(f'  X_{e}(["{e}"]):::ext'); d2.append(f"{e}: {{shape: person}}")
    for c in comps:
        n = sum(1 for m in methods if own.get(m) == c)
        M.append(f'  {c}["<b>{c}</b><br/>{note_of(c)}<br/><i>{n} 个方法</i>"]')
        d2.append(f'{c}: "{c}\\n{note_of(c)}"' + (" {shape: cylinder}" if "存储" in c or "表" in note_of(c) else ""))
    for e, c in uses: M.append(f"  X_{e} --> {c}"); d2.append(f"{e} -> {c}")
    k = 0; bad_links = []
    for (a, b) in sorted(allow | set(actual)):
        cs = actual.get((a, b), [])
        names = "、".join(sorted({short(y) for _, y in cs})[:3]) + ("…" if len({y for _, y in cs}) > 3 else "")
        if (a, b) not in allow:
            M.append(f'  {a} -->|"没声明：{names}"| {b}'); bad_links.append(k); d2.append(f'{a} -> {b}: "没声明：{names}" {{style.stroke: red}}')
            problems.append(f"{a} 调了 {b} 的 {names}，但组件之间没有声明这条依赖。")
        elif not cs:
            M.append(f'  {a} -.->|"声明了，没有调用"| {b}'); d2.append(f'{a} -> {b}: "声明了，没有调用" {{style.stroke-dash: 4}}')
            problems.append(f"声明了 {a} 可以依赖 {b}，但没有一处调用用到它。")
        else:
            M.append(f'  {a} -->|"{names}"| {b}'); d2.append(f'{a} -> {b}: "{names}"')
        k += 1
    for i in bad_links: M.append(f"  linkStyle {i + len(uses)} stroke:#c00,stroke-width:3px")
    too_big(len(comps) + len(ext), "组件图")
    res = "；".join(f"{c['命令']}：{c['结论']}" for c in checks) or "（求解器没跑成）"
    D.append(("一、组件", f"每个框是一个组件和它的职责。箭头是“可以依赖”，上面写的是实际调到的方法；虚线是声明了却没用到的，红线是没声明却调了的。求解器查的结果：{res}。", "\n".join(M), "\n".join(d2)))

    # ── 之后：逐个组件拆开 ──
    def order(left, right, edges):
        """两列之间的线尽量不交叉：每一列按另一列里相连的东西的平均位置排，来回两遍。"""
        for _ in range(3):
            pos = {x: i for i, x in enumerate(left)}
            key = lambda y: (sum(pos[a] for a, b in edges if b == y and a in pos) / max(1, sum(1 for a, b in edges if b == y and a in pos)))
            right = sorted(right, key=lambda y: (key(y), right.index(y)))
            pos = {y: i for i, y in enumerate(right)}
            key2 = lambda x: (sum(pos[b] for a, b in edges if a == x and b in pos) / max(1, sum(1 for a, b in edges if a == x and b in pos)))
            left = sorted(left, key=lambda x: (key2(x), left.index(x)))
        return left, right

    for c in comps:
        ms = [m for m in methods if own.get(m) == c]
        rts = [(rt, m) for rt, m in handle if m in ms]
        inn = [(own[a], b, short(a)) for a, b in calls if b in ms and own.get(a) and own[a] != c]      # 别的组件调进来
        outs = [(a, own[b], short(b)) for a, b in calls if a in ms and own.get(b) and own[b] != c]     # 调出去
        callers = list(dict.fromkeys([f"入口 {rt}" for rt, _ in rts] + [o for o, _, _ in inn]))
        in_edges = [(f"入口 {rt}", m) for rt, m in rts] + [(o, b) for o, b, _ in inn]
        callers, ms = order(callers, ms, in_edges)
        callees = list(dict.fromkeys(o for _, o, _ in outs))
        _, callees = order(ms, callees, [(a, o) for a, o, _ in outs])
        M = ["flowchart LR", "  classDef other fill:#f4f4f4,stroke:#999,stroke-dasharray:3", "  classDef entry fill:#eef,stroke:#557"]
        d2 = ["# layout: dagre", "direction: right"]
        for x in callers:
            if x.startswith("入口 "): M.append(f'  R_{x[3:]}(["{x[3:]}"]):::entry'); d2.append(f'"{x}": "{x[3:]}" {{shape: oval}}')
            else: M.append(f'  I_{x}["{x}"]:::other'); d2.append(f'"来自{x}": "{x}" {{style.stroke-dash: 3}}')
        M.append(f'  subgraph {c}'); d2.append(f"{c}: {{")
        for m in ms: M.append(f'    {m}["{short(m)}"]'); d2.append(f'  {m}: "{short(m)}"')
        M.append("  end"); d2.append("}")
        for o in callees: M.append(f'  O_{o}["{o}"]:::other'); d2.append(f'"去{o}": "{o}" {{style.stroke-dash: 3}}')
        for m in ms:                                       # 线按目标的次序声明
            for rt, mm in rts:
                if mm == m: M.append(f"  R_{rt} --> {m}"); d2.append(f'"入口 {rt}" -> {c}.{m}')
            for o, b, lab in inn:
                if b == m: M.append(f'  I_{o} -->|"{lab}"| {b}'); d2.append(f'"来自{o}" -> {c}.{b}: "{lab}"')
        for a, b in calls:
            if a in ms and b in ms: M.append(f"  {a} --> {b}"); d2.append(f"{c}.{a} -> {c}.{b}")
        for m in ms:
            for a, o, lab in outs:
                if a == m: M.append(f'  {a} -->|"{lab}"| O_{o}'); d2.append(f'{c}.{a} -> "去{o}": "{lab}"')
        too_big(len(ms) + len(callers) + len(callees), f"组件「{c}」")
        D.append((f"二、拆开「{c}」", f"{note_of(c)}。中间的框是它自己的方法；左边是谁调进来（椭圆是对外的入口，虚线框是别的组件），右边是它调出去的组件。线上写的是对方的方法名。", "\n".join(M), "\n".join(d2)))

# ── 场景画成时序图 ──
if len(sys.argv) > 4:
    page = pathlib.Path(sys.argv[3]).read_text()
    for n in sys.argv[4:]:
        m = re.search(rf"^### 场景 {n}\n\n(.*?)\n\n(?:开始时：(.*?)\n\n)?((?:\|.*\n)+)", page, re.M)
        if not m: continue
        title, start, table = m.group(1), m.group(2), m.group(3)
        rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in table.strip().splitlines()]
        head, body = rows[0], rows[2:]
        col = {h: i for i, h in enumerate(head)}
        who_c = col.get("谁"); do_c, got_c, ch_c = col["做"], col["得到"], col["之后变了什么"]
        args = [i for i, h in enumerate(head) if i not in (col["步"], who_c, do_c, got_c, ch_c)]
        people = []
        who_of = lambda r_: (r_[who_c] if who_c is not None else ("调用方" if r_[got_c] else "")) or "（没有人）"   # 模型里没有“谁”时：有答复的算调用方做的
        for r_ in body:
            w = who_of(r_)
            if w not in people: people.append(w)
        M = ["sequenceDiagram", "  autonumber"] + [f"  actor P{i} as {p}" for i, p in enumerate(people) if p != "（没有人）"] + ["  participant S as 系统"]
        if start: M.append(f"  Note over S: 开始时：{start}")
        for r_ in body:
            w = who_of(r_)
            a = "，".join(f"{head[i]} {r_[i]}" for i in args if r_[i])
            label = r_[do_c] + (f"（{a}）" if a else "")
            if w == "（没有人）":
                M.append(f"  Note over S: {label or '（什么都没做）'}")
            else:
                p = f"P{people.index(w)}"
                M.append(f"  {p}->>S: {label}")
                if r_[got_c]: M.append(f"  S-->>{p}: {r_[got_c]}")
            if r_[ch_c] and r_[ch_c] != "（没变）": M.append(f"  Note right of S: {r_[ch_c]}")
        q = lambda x: '"' + x.replace('"', "'") + '"'
        d2 = ["shape: sequence_diagram"] + [q(p) for p in people if p != "（没有人）"] + ["系统"]
        if start: d2.append(f"系统.{q('开始时：' + start)}")
        for r_ in body:
            w = who_of(r_)
            a = "，".join(f"{head[i]} {r_[i]}" for i in args if r_[i])
            label = r_[do_c] + (f"（{a}）" if a else "")
            if w == "（没有人）": d2.append(f"系统.{q(label or '（什么都没做）')}")
            else:
                d2.append(f"{q(w)} -> 系统: {q(label)}")
                if r_[got_c]: d2.append(f"系统 -> {q(w)}: {q(r_[got_c])} {{style.stroke-dash: 4}}")
            if r_[ch_c] and r_[ch_c] != "（没变）":
                for one in r_[ch_c].split("；"): d2.append(f"系统.{q(one.strip())}")
        D.append((f"三、场景 {n} 画成时序图", f"{title}。和页上那张表是同一个例子：实线是做了什么，虚线是得到的答复，方框是系统里记着的东西变了什么。", "\n".join(M), "\n".join(d2)))

md = ["# 架构图", "", f"出自 `{arch}`。由脚本直接画出，没有人摆过。一张图最多 {LIMIT} 个框。", ""]
if problems: md += ["## 脚本指出的", ""] + [f"- {p}" for p in problems] + [""]
for t, note, mm, d in D: md += [f"## {t}", "", note, "", "```mermaid", mm, "```", ""]
(out / "架构图.md").write_text("\n".join(md))
for i, (t, _, _, d) in enumerate(D):
    if d: (out / f"{i:02d}.d2").write_text(d + "\n")
D2 = find_d2()
if D2:
    parts = []
    for i, (t, n, _, d) in enumerate(D):
        if not d: continue
        f = out / f"{i:02d}.d2"; g = out / f"{i:02d}.svg"
        lay = "dagre" if d.startswith("# layout: dagre") else "elk"
        r2 = subprocess.run([D2, "--layout", lay, "--theme", os.environ.get("D2_THEME", "0"), "--pad", "30", str(f), str(g)], capture_output=True, text=True)
        svg = g.read_text() if g.exists() else f"<pre>{html.escape(r2.stderr[-500:])}</pre>"
        svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
        parts.append(f"<h2>{html.escape(t)}</h2><p>{html.escape(n)}</p><div class='fig'>{svg}</div>")
    pb = ("<h2>脚本指出的</h2><ul>" + "".join(f"<li>{html.escape(p)}</li>" for p in problems) + "</ul>" if problems else "")
    (out / "架构图-d2.html").write_text(f"<!doctype html><meta charset='utf-8'><title>架构图的样品（D2）</title><style>body{{font-family:sans-serif;max-width:1200px;margin:2em auto;padding:0 1em}}h2{{margin-top:2.5em;border-top:1px solid #ddd;padding-top:1em}}p,li{{color:#333}}.fig svg{{max-width:100%;height:auto}}</style><h1>架构图的样品（D2）</h1><p>由脚本从架构模型和求解器的结果直接画出，没有人摆过。一张图最多 {LIMIT} 个框。</p>{pb}{''.join(parts)}")
(out / "图.json").write_text(json.dumps({
    "图": [{"题": t, "说明": n, "svg": f"{i:02d}.svg" if d else None} for i, (t, n, _, d) in enumerate(D)],
    "指出的": problems, "查的": checks,
    "组件": [{"名": c, "职责": note_of(c), "方法": [m for m in methods if own.get(m) == c]} for c in comps],
    "外部": [{"名": e, "说明": note_of(e)} for e in ext], "列": members("列"), "入口": handle}, ensure_ascii=False, indent=1))
print(f"{len(D)} 张图；求解器：{res}")
for p in problems: print(" -", p)
