#!/usr/bin/env python3
"""把设计页、「值得看的」和架构图合成一份 HTML：对一个组件的设计和架构的介绍，带目录，图和文字在一起。

用法：explain.py 名字 设计页目录 架构.als|- OUT.html
  设计页目录  render.py 的 --out（里面有 渲染.md，有 值得看/值得看.json 更好）。没有架构模型时第三个参数写 -。
三部分：设计（有什么、记着的东西谁能改、每样东西怎么变、每个动作的答复和先后并配一张时序图、一直成立的、值得看的）；
架构（组件图和职责表、逐个组件拆开、数据）；全部例子（折叠，每个一张时序图加原来的表）。
文字只出自模型里的名字和注释，加固定的连接句；图由 figures.py 和这里用 D2 画（找 D2 的办法见 figures.py），找不到 D2 时没有图。
模型里没有「谁」这一栏时，时序图里有答复的步骤算“调用方”做的。"""
import html, json, os, pathlib, re, subprocess, sys
name, page_dir, arch, dest = sys.argv[1], pathlib.Path(sys.argv[2]), sys.argv[3], pathlib.Path(sys.argv[4])
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
here = pathlib.Path(__file__).resolve().parent
md = (page_dir / "渲染.md").read_text()
lookf = page_dir / "值得看" / "值得看.json"
look = json.loads(lookf.read_text()) if lookf.exists() else None
import glob, shutil
D2 = os.environ.get("D2") or shutil.which("d2") or next(iter(sorted(glob.glob(os.path.join(os.environ.get("D2_DIR", "d2-trial"), "d2-*/bin/d2")))[-1:]), None)
D2 = D2 if D2 and os.path.exists(D2) else None
work = dest.parent / (dest.stem + "_图"); work.mkdir(parents=True, exist_ok=True)
nums = re.findall(r"^### 场景 (\d+)$", md, re.M)
subprocess.run([sys.executable, "-B", str(here / "figures.py"), str(arch), str(work), str(page_dir / "渲染.md")] + nums, check=True, capture_output=True)
G = json.loads((work / "图.json").read_text())
esc = html.escape

def svg(file):
    if not file or not (work / file).exists(): return "<p class='cap'>（没有找到 D2，这张图没画出来）</p>"
    t = (work / file).read_text()
    t = re.sub(r"<\?xml[^>]*\?>", "", t)
    m = re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', t)
    w = int(float(m.group(1)) * 0.88) if m else 900                     # 按图本身的大小显示，不拉满一行
    return f"<div class='fig'><div style='width:min(100%,{w}px);margin:0 auto'>" + t + "</div></div>"

def d2(text, key, layout="dagre"):
    f = work / f"{key}.d2"; f.write_text(text)
    if D2: subprocess.run([D2, "--layout", layout, "--pad", "30", str(f), str(work / f"{key}.svg")], capture_output=True)
    return svg(f"{key}.svg")

def inline(t):
    t = esc(t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\[([^\]]+)\]\(#([^)]+)\)", lambda m: f"<a href='#{m.group(2)}'>{m.group(1)}</a>", t)
    return t

def md2html(text):
    out, L, i = [], text.split("\n"), 0
    while i < len(L):
        l = L[i]
        if not l.strip(): i += 1; continue
        if l.startswith("|"):
            rows = []
            while i < len(L) and L[i].startswith("|"): rows.append([c.strip() for c in L[i].strip().strip("|").split("|")]); i += 1
            h, body = rows[0], rows[2:]
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in h) + "</tr></thead><tbody>" +
                       "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</tbody></table>")
            continue
        if re.match(r"\s*- ", l):
            out.append("<ul>"); depth = 0
            while i < len(L) and re.match(r"\s*- ", L[i]):
                d = (len(L[i]) - len(L[i].lstrip())) // 2
                while depth < d: out.append("<ul>"); depth += 1
                while depth > d: out.append("</ul>"); depth -= 1
                out.append(f"<li>{inline(L[i].strip()[2:])}</li>"); i += 1
            out.append("</ul>" * (depth + 1)); continue
        if l.startswith(">"): out.append(f"<blockquote>{inline(l[1:].strip())}</blockquote>"); i += 1; continue
        m = re.match(r"(#+) (.*)", l)
        if m: out.append(f"<h{len(m.group(1)) + 1}>{inline(m.group(2))}</h{len(m.group(1)) + 1}>"); i += 1; continue
        out.append(f"<p>{inline(l)}</p>"); i += 1
    return "\n".join(out)

def section(title):
    m = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", md, re.M | re.S)
    return m.group(1).strip("\n") if m else ""

head = "\n".join(l[1:].strip() for l in md.split("\n## ")[0].split("\n") if l.startswith(">"))
scope = re.search(r"在这个范围内找到的一个例子：`([^`]*)`", md)
seq = {g["题"].split()[1]: g for g in G["图"] if g["题"].startswith("三、场景")}      # 场景号 → 图
comp_fig = next((g for g in G["图"] if g["题"].startswith("一、")), None)
open_fig = {g["题"].split("「")[1].rstrip("」"): g for g in G["图"] if g["题"].startswith("二、")}

nav, B = [], []
def h2(id_, t): nav.append((2, id_, t)); B.append(f"<h2 id='{id_}'>{esc(t)}</h2>")
def h3(id_, t): nav.append((3, id_, t)); B.append(f"<h3 id='{id_}'>{esc(t)}</h3>")
def p(t): B.append(f"<p>{t}</p>")

# ══ 一、设计 ══
acts = re.findall(r"^### (.+)$", section("能做什么，各得到什么"), re.M)
rules = section("一直成立的")
n_rules = len([l for l in rules.split("\n") if l.startswith("|")]) - 2
B.append(f"<h1>{esc(name)}：设计和架构</h1>")
if head: B.append(f"<blockquote>{inline(head)}</blockquote>")
p(f"这份说明由脚本从两份模型和求解器的结果生成，没有人改写过措辞：文字出自模型里的名字和注释，图由脚本画出，例子是求解器找到的。"
  f"先讲<b>设计</b>：它对外做什么、答什么、什么一直成立。再讲<b>架构</b>：里面分成哪几块、谁调谁、数据放在哪。最后是全部的例子。")
h2("设计", "一、设计：它对外做什么")
p(f"能做的事有 {len(acts)} 种：" + "、".join(f"<a href='#做-{a}'>{esc(a)}</a>" for a in acts) + f"。一直成立的规则有 {max(n_rules, 0)} 条。" +
  (f"下面的例子都是求解器在这个范围内找到的：<code>{esc(scope.group(1))}</code>。" if scope else ""))
h3("有什么", "有什么")
B.append(md2html(section("有什么")))
if look:
    h3("谁改什么", "记着的东西，谁能改")
    F = look["谁改什么"]
    acts2 = sorted({a for v in F.values() for a in v})
    fs = list(F)
    for _ in range(3):                                                    # 两列按相连的位置来回排，线少交叉
        pos = {a: i for i, a in enumerate(acts2)}
        fs.sort(key=lambda f: sum(pos[a] for a in F[f]) / max(1, len(F[f])))
        pos = {f: i for i, f in enumerate(fs)}
        acts2.sort(key=lambda a: sum(pos[f] for f in fs if a in F[f]) / max(1, sum(1 for f in fs if a in F[f])))
    L = ["direction: right"] + [f'"{a}": {{shape: oval}}' for a in acts2] + [f'"记:{f}": "{f}" {{shape: cylinder}}' for f in fs]
    F = {f: F[f] for f in fs}
    for f, who in F.items(): L += [f'"{a}" -> "记:{f}"' for a in acts2 if a in who]
    p("椭圆是动作，圆柱是系统记着的东西，箭头是“能改”。由求解器逐对问出来的。" + (f"什么都不改的动作：{esc('、'.join(look.get('什么都不改的动作', [])))}。" if look.get("什么都不改的动作") else ""))
    B.append(d2("\n".join(L), "谁改什么"))
    for f, vals in look["来路和出路"].items():
        h3(f"变-{f}", f"「{f}」怎么变")
        L = ["direction: right"]
        ids = [v for v in vals if v != "（没有）"]
        if "（没有）" in vals: L.append('"起": "" {shape: circle; width: 18; height: 18; style.fill: "#0D32B2"}')
        L += [f'"{v}"' for v in ids]
        edges = {}
        for v, d in vals.items():
            for to, a in d["去"]: edges.setdefault((v, to), []).append(a)
        for (a, b), who in edges.items(): L.append(f'"{"起" if a == "（没有）" else a}" -> "{b}": "{"、".join(who)}"')
        notes = [f"{v}：{'；'.join(d['值得看'])}" for v, d in vals.items() if d["值得看"]]
        p("箭头上是让它变的动作。" + ("值得看：" + esc("。".join(notes)) + "。" if notes else ""))
        B.append(d2("\n".join(L), f"变-{f}"))
h3("能做什么", "能做什么，各得到什么")
body = section("能做什么，各得到什么")
for a in acts:
    m = re.search(rf"^### {re.escape(a)}\n(.*?)(?=^### |\Z)", body, re.M | re.S)
    nav.append((4, f"做-{a}", a))
    B.append(f"<h4 id='做-{a}'>{esc(a)}</h4>")
    txt = m.group(1).strip("\n")
    B.append(md2html(txt))
    first = re.search(r"\(#场景-(\d+)\)", txt)
    if first and first.group(1) in seq:
        B.append(f"<p class='cap'>一个例子（<a href='#场景-{first.group(1)}'>场景 {first.group(1)}</a>）：</p>" + svg(seq[first.group(1)]["svg"]))
h3("规则", "一直成立的")
B.append(md2html(rules))
for extra, t in (("另外的场景", "另外的场景"), ("值得看的", "值得看的"), ("脚本没做到的", "脚本没做到的")):
    s_ = section(extra)
    if s_: h3(extra, t); B.append(md2html(re.sub(r"^### ", "#### ", s_, flags=re.M)))

# ══ 二、架构 ══
if comp_fig:
    h2("架构", "二、架构：里面怎么做")
    checked = "；".join(f"{c['命令']}：{c['结论']}" for c in G["查的"])
    p(f"里面分成 {len(G['组件'])} 个组件。先看组件之间的关系，再逐个拆开。求解器查过的结构规则：{esc(checked)}。")
    if G["指出的"]: B.append("<div class='warn'><b>脚本指出的</b><ul>" + "".join(f"<li>{esc(x)}</li>" for x in G["指出的"]) + "</ul></div>")
    h3("组件", "组件")
    p(esc(comp_fig["说明"])); B.append(svg(comp_fig["svg"]))
    B.append("<table><thead><tr><th>组件</th><th>职责</th><th>方法</th></tr></thead><tbody>" + "".join(
        f"<tr><td><a href='#组件-{c['名']}'>{esc(c['名'])}</a></td><td>{esc(c['职责'])}</td><td>{len(c['方法'])} 个</td></tr>" for c in G["组件"]) + "</tbody></table>")
    for c in G["组件"]:
        h3(f"组件-{c['名']}", f"拆开「{c['名']}」")
        g = open_fig[c["名"]]
        p(esc(g["说明"])); B.append(svg(g["svg"]))
        B.append("<p class='cap'>方法：" + "、".join(f"<code>{esc(m)}</code>" for m in c["方法"]) + "</p>")
    if G["列"]:
        h3("数据", "数据")
        p("表的列（出自架构模型里的清单）：" + "、".join(f"<code>{esc(x)}</code>" for x in G["列"]) + "。")

# ══ 三、例子 ══
h2("例子", "三、全部的例子")
p("每个例子一张时序图和原来的表：实线是做了什么，虚线是得到的答复，便条是系统里记着的东西变了什么。点开看。")
for n in nums:
    m = re.search(rf"^### 场景 {n}\n(.*?)(?=^### 场景 |\Z)", md, re.M | re.S)
    txt = m.group(1).strip("\n"); title = txt.split("\n")[0]
    g = seq.get(n)
    B.append(f"<details id='场景-{n}'><summary>场景 {n}　{inline(title)}</summary>" + (svg(g["svg"]) if g else "") + md2html(txt) + "</details>")

css = """body{font-family:"Noto Sans CJK SC","PingFang SC","Microsoft YaHei",sans-serif;margin:0;color:#1f2430;line-height:1.65}
nav{position:fixed;top:0;left:0;width:230px;height:100vh;overflow:auto;background:#f6f7fb;border-right:1px solid #dfe3ee;padding:16px 12px;box-sizing:border-box;font-size:13px}
nav a{display:block;color:#33415c;text-decoration:none;padding:2px 0}nav a.l2{font-weight:700;margin-top:10px}nav a.l3{padding-left:12px}nav a.l4{padding-left:26px;color:#667}
main{margin-left:250px;max-width:1000px;padding:24px 32px 80px}
h1{font-size:26px}h2{margin-top:56px;padding-top:18px;border-top:2px solid #0d32b2;font-size:22px}h3{margin-top:36px;font-size:18px}h4{margin-top:26px;font-size:16px;color:#0d32b2}
table{border-collapse:collapse;margin:10px 0;font-size:14px}th,td{border:1px solid #d5d9e4;padding:5px 9px;text-align:left;vertical-align:top}th{background:#eef1f8}
blockquote{margin:10px 0;padding:8px 14px;background:#f6f7fb;border-left:4px solid #0d32b2}
code{background:#eef1f8;padding:1px 4px;border-radius:3px;font-size:90%}
.fig{margin:12px 0 18px;padding:10px;border:1px solid #e3e6ef;border-radius:6px;background:#fff;overflow:auto}.fig svg{max-width:100%;height:auto}
.cap{color:#556;font-size:14px;margin-bottom:2px}.warn{background:#fff6e5;border:1px solid #f0c36d;border-radius:6px;padding:8px 14px}
details{border:1px solid #e3e6ef;border-radius:6px;margin:8px 0;padding:6px 12px}summary{cursor:pointer;font-weight:600}
:target{scroll-margin-top:12px;outline:2px solid #f0c36d}"""
js = "document.addEventListener('click',e=>{const a=e.target.closest('a[href^=\"#\"]');if(!a)return;const t=document.getElementById(decodeURIComponent(a.getAttribute('href').slice(1)));if(t&&t.tagName==='DETAILS')t.open=true});if(location.hash){const t=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(t&&t.tagName==='DETAILS')t.open=true}"
navh = "".join(f"<a class='l{l}' href='#{i}'>{esc(t)}</a>" for l, i, t in nav)
dest.write_text(f"<!doctype html><meta charset='utf-8'><title>{esc(name)}：设计和架构</title><style>{css}</style><nav><b>{esc(name)}</b>{navh}</nav><main>{''.join(B)}</main><script>{js}</script>")
print("写好了", dest, dest.stat().st_size, "字节；", len(nums), "个场景")
