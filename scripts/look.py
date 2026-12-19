#!/usr/bin/env python3
"""从一份设计模型里算出“值得看的地方”：不是错，是读模型的人和写模型的 agent 该停下来看一眼的地方。

用法：look.py 设计.als [--out DIR] [--talk 讨论的文字.md] [--jobs N] [--timeout 秒]
  DIR 缺省 ./_look；里面有 值得看.md（render.py 把它接在页上）、值得看.json、求解器的中间结果。
算五样：
  谁改什么   每个动作能不能改每样记着的东西（问求解器）。一样东西谁都能改、一个动作什么都不改，都值得看。
  来路和出路 取值是封闭清单的那些记着的东西：每个值从哪个值、经哪个动作来，又能经哪个动作去哪（问求解器）。
             走不到的值、没有出路的值、一旦有了就再也不会没有的东西，各标出来。
  前提       一个动作在什么情况下既做不成也没有答复：动作谓词里、答复之前的条件（从文字读的，没有问求解器）。
  例外       动作里“按条件做不同的事”的那几行（从文字读的）。同一种答复背后做的事不一样，读页的人从答复上看不出来。
  新名字     模型里的动作和记着的东西，名字在讨论的文字里找不到的（给了 --talk 才算；只比字面）。
每一条后面跟着模型里那一行的注释；没有注释的写“没有注释”。写模型的人对每一条要么在模型里写下理由，要么提出来谈。
“走不到”“不能改”都只是在 run 出场景 的范围内。
记着的东西和一步的记录怎么分：看「停」。什么都没发生的那一步里，记着的东西不变（甲.乙' = 甲.乙），一步的记录是空的（no 甲.乙'）。
  「这一步」的字段之外，「停」（连同它用到的不带参数的谓词）写成空的字段也算一步的记录：分层以后请求和答复放在层的来往记录里，
  它们和「这一步」的字段一样是输入和产出，不进“谁改什么”和“来路和出路”，在“前提”里当输入看。"""
import argparse, json, pathlib, re, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, behave

STEP, DO, GOT, STILL = behave.STEP, behave.DO, behave.GOT, behave.STILL
ID = behave.ID
NONE = "（没有）"


def step_fields(text):
    """「停」那一步里写成空的字段：{(所在, 字段)}。「停」用到的不带参数的谓词也算进去。"""
    decl = behave.decls(text)
    seen, todo, body = set(), [STILL], ""
    while todo:
        n = todo.pop()
        if n in seen or n not in decl or decl[n]["类"] != "pred" or decl[n]["形参"]: continue
        seen.add(n); body += " " + decl[n]["体"]
        todo += [w for w in re.findall(r"[^\W\d]\w*", decl[n]["体"]) if w in decl]
    return set(re.findall(rf"(?<![\w'])no\s+({ID})\.({ID})'", body))


def state_fields(text):
    """记着的东西，也就是不是一步的记录的 var 字段：[{名, 所在, 式, 域, 值域, 取值, 元}]。元(x) 给出一个元素的这个字段怎么写。"""
    m_ = alloy_lib.mask_comments(text)
    blank = step_fields(text)
    out = []
    for m in re.finditer(rf"^((?:(?:abstract|one|lone|some)\s+)*)sig\s+([^{{]+?)\s*\{{", m_, re.M):
        owner = re.split(r"\s+(?:extends|in)\s+", m.group(2))[0].split(",")[0].strip()
        if owner == STEP: continue
        body = m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1]
        for f in behave.split_top_char(body, ","):
            k = re.match(rf"\s*var\s+({ID})\s*:\s*(.+?)\s*$", f, re.S)
            if not k: continue
            name, typ = k.group(1), " ".join(k.group(2).split())
            if (owner, name) in blank: continue
            d = {"名": name, "所在": owner, "型": typ, "单个": "one" in m.group(1).split(), "取值": []}
            t = re.fullmatch(rf"(?:({ID})\s*->\s*)?(lone|one)\s+({ID})", typ)
            if t:
                vals = behave.members(text, t.group(3))
                if len(vals) >= 2:
                    d.update(取值=vals, 可空=t.group(2) == "lone", 域=t.group(1) or owner, 经=bool(t.group(1)))
            out.append(d)
    names = [d["名"] for d in out]
    for d in out:
        d["式"] = d["名"] if names.count(d["名"]) == 1 else f"({d['所在']} <: {d['名']})"
    return out


def elem(d, primed):
    f = d["式"] + ("'" if primed else "")
    return f"{d['所在']}.{f}[x]" if d.get("经") else f"x.{f}"


def action_pred(sh, a):
    return next((e for e in sh.entries if e in sh.decl and re.search(rf"{STEP}\.{DO}'\s*=\s*{re.escape(a)}(?![\w'])", sh.decl[e]["体"])), None)


def frame_like(sh, name, fields):
    """一个不带参数的谓词，体里给记着的东西的下一刻写了值：是“什么不变”一类，不是前提。"""
    d = sh.decl.get(name)
    return bool(d) and any(re.search(rf"(?<![\w']){re.escape(f)}'", d["体"]) for f in fields)


def preconditions(sh, a, fields):
    """动作谓词里、第一处按答复分支之前的条件：不提记着的东西的下一刻，也不只是说哪个输入有没有。[(式, 注释)]。"""
    p = action_pred(sh, a)
    if not p: return None
    d = sh.decl[p]
    REC = "(?:" + "|".join([rf"{STEP}\.{ID}"] + [re.escape(o) + r"\." + re.escape(f) for o, f in sorted(step_fields(sh.text))]) + ")"      # 一步的记录里的一个字段
    out = []
    for masked, raw in zip(d["体"].splitlines(), d["体原文"].splitlines()):
        s = masked.strip()
        if not s: continue
        if s.startswith("let ") or "=>" in s or s.startswith(("all ", "some ", "no ", "one ", "lone ")) and "|" in s: break
        cm = re.search(r"--(.*)$", raw)
        for part in behave.split_top(s, "and"):
            part = part.strip()
            if not part: continue
            if re.match(rf"{STEP}\.({DO}|{GOT})'\s*=", part) or re.fullmatch(rf"no\s+{STEP}\.{GOT}'", part): continue
            if re.fullmatch(rf"(no|one|lone|some)\s+{REC}'", part): continue
            if re.match(rf"{REC}'\s*=(?!>)", part): continue                     # 这一步记下的东西等于什么：是这一步的产出，不是前提
            rest = re.sub(rf"{REC}'", "", part)
            if "'" in rest: continue                                   # 给下一刻写值：是这一步做的事，不是前提
            if re.fullmatch(ID, part) and (frame_like(sh, part, fields) or part not in sh.decl or re.search(rf"{STEP}\.{ID}'", sh.decl[part]["体"]) and not re.sub(rf"(no|one|lone)\s+{STEP}\.{ID}'", "", sh.decl[part]["体"]).replace("and", "").strip()):
                continue
            out.append((part, cm.group(1).strip() if cm else ""))
    return out


def exceptions(sh, a):
    """动作谓词里带 => 的行，条件不是“得到哪种答复”的：[(行, 注释)]。"""
    p = action_pred(sh, a)
    if not p: return []
    d = sh.decl[p]
    chain_names = {c["名"] for c in sh.chains}
    lt = behave.lets(behave.flat(d["体"]))
    by_result = {n for n, v in lt.items() if any(re.search(rf"(?<![\w']){re.escape(c)}(?![\w'])", v) for c in chain_names)}
    out = []
    for masked, raw in zip(d["体"].splitlines(), d["体原文"].splitlines()):
        s = masked.strip()
        if "=>" not in s: continue
        cond = s.split("=>")[0]
        words = set(re.findall(rf"{ID}'?", cond))
        if re.search(rf"{STEP}\.{GOT}'", cond) or words & (by_result | chain_names): continue
        cm = re.search(r"--(.*)$", raw)
        out.append((s.rstrip("{").strip(), cm.group(1).strip() if cm else ""))
    return out


def compute(text, out, talk=None, jobs=6, timeout=900, quiet=False):
    """返回 (页上的行, 数据)。"""
    t0 = time.time()
    out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    sh = behave.Shape(text)
    F = state_fields(text)
    fnames = [d["名"] for d in F]
    gs = []
    def ask(kind, formula, **kw):
        gs.append(dict({"编号": f"看{len(gs) + 1:03d}", "类": kind, "公式": formula}, **kw))
    for a in sh.actions:
        for d in F:
            ask("改", f"eventually ({STEP}.{DO}' = {a} and {d['式']}' != {d['式']})", 动作=a, 字段=d["名"])
    gs, _ = behave.solve(sh, gs, out / "改", jobs, timeout, quiet=True) if gs else ([], {})
    can = {(g["动作"], g["字段"]): g["结论"] for g in gs}
    g2 = []
    def ask2(formula, **kw):
        g2.append(dict({"编号": f"变{len(g2) + 1:03d}", "公式": formula}, **kw))
    for d in F:
        if not d["取值"]: continue
        movers = [a for a in sh.actions if can.get((a, d["名"])) != "走不到"]
        vals = ([NONE] if d["可空"] else []) + d["取值"]
        for s in vals:
            for t in vals:
                if s == t: continue
                for a in movers:
                    was = f"no {elem(d, False)}" if s == NONE else f"{elem(d, False)} = {s}"
                    now = f"no {elem(d, True)}" if t == NONE else f"{elem(d, True)} = {t}"
                    ask2(f"eventually ({STEP}.{DO}' = {a} and some x: {d['域']} | {was} and {now})", 字段=d["名"], 从=s, 到=t, 动作=a)
    g2, _ = behave.solve(sh, g2, out / "变", jobs, timeout, quiet=True) if g2 else ([], {})
    unsure = [g for g in gs + g2 if g["结论"] not in ("走得到", "走不到")]

    J = {"范围": sh.scope, "谁改什么": {}, "来路和出路": {}, "前提": {}, "例外": {}, "新名字": None, "没结论的": len(unsure)}
    P = ["## 值得看的", "",
         "下面是脚本从模型里算出来的、值得停下来看一眼的地方。它们不是错。每一条后面是模型里那一行的注释；写着“没有注释”的，模型里没有说为什么这样。"
         f"“改不了”“走不到”只是在这个范围内：`{sh.scope}`。", ""]
    mark = lambda r: {"走得到": "改", "走不到": ""}.get(r, "？")
    if F:
        P += ["### 哪个动作能改哪样记着的东西", "", "| 记着的 | " + " | ".join(sh.actions) + " |", "|---|" + "---|" * len(sh.actions)]
        for d in F:
            J["谁改什么"][d["名"]] = [a for a in sh.actions if can.get((a, d["名"])) == "走得到"]
            P.append(f"| {d['名']} | " + " | ".join(mark(can.get((a, d["名"]))) for a in sh.actions) + " |")
        idle = [a for a in sh.actions if all(can.get((a, d["名"])) == "走不到" for d in F)]
        never = [d["名"] for d in F if all(can.get((a, d["名"])) == "走不到" for a in sh.actions)]
        P.append("")
        if idle: P += ["- 什么都不改的动作：" + "、".join(idle) + "。", ""]
        if never: P += ["- 哪个动作都不改的东西：" + "、".join(never) + "。", ""]
        J["什么都不改的动作"], J["没人改的"] = idle, never
    for d in F:
        if not d["取值"]: continue
        mine = [g for g in g2 if g["字段"] == d["名"] and g["结论"] == "走得到"]
        P += [f"### 「{d['名']}」的每个值：怎么来，怎么走", "", "| 值 | 怎么来 | 怎么走 | 值得看 |", "|---|---|---|---|"]
        J["来路和出路"][d["名"]] = {}
        for v in ([NONE] if d["可空"] else []) + d["取值"]:
            ins = [(g["从"], g["动作"]) for g in mine if g["到"] == v]
            outs = [(g["到"], g["动作"]) for g in mine if g["从"] == v]
            note = []
            if v != NONE and not ins: note.append("走不到")
            if v != NONE and not outs: note.append("没有出路：到了这里就不再变")
            if v == NONE and not ins: note.append("一旦有了就不会再没有：只增不减")
            J["来路和出路"][d["名"]][v] = {"来": ins, "去": outs, "值得看": note}
            P.append(f"| {v} | " + "；".join(f"{s}（{a}）" for s, a in ins) + " | " + "；".join(f"（{a}）{t}" for t, a in outs) + " | " + "；".join(note) + " |")
        P.append("")
    P += ["### 动作的前提", "", "不满足时，这个动作既做不成、也没有答复。从动作的写法里读出来的，没有问求解器。", ""]
    for a in sh.actions:
        pre = preconditions(sh, a, fnames)
        if pre is None: continue
        J["前提"][a] = [{"式": x, "注释": c} for x, c in pre]
        P.append(f"- **{a}**：" + ("；".join(f"`{x}`（{c or '没有注释'}）" for x, c in pre) if pre else "没有，任何时候都有答复或都做得成"))
    P += ["", "### 动作里的例外", "", "同一个动作里按条件做不同的事。答复一样时，从答复上看不出做的事不一样。从动作的写法里读出来的。", ""]
    n = 0
    for a in sh.actions:
        ex = exceptions(sh, a)
        J["例外"][a] = [{"行": x, "注释": c} for x, c in ex]
        for x, c in ex:
            n += 1; P.append(f"- **{a}**：`{x}`（{c or '没有注释'}）")
    if not n: P.append("（没有）")
    P += ["", "### 讨论里找不到的名字", ""]
    if talk is None:
        P.append("（没有给讨论的文字，这一条没算。）")
    else:
        new = {"动作": [a for a in sh.actions if a not in talk], "记着的东西": [f for f in fnames if f not in talk]}
        J["新名字"] = new
        P.append("只比字面：名字在讨论的文字里一个字不差地出现才算有。找不到的多半是写模型时引入的，引入了什么、为什么，值得说一句。")
        P.append("")
        for k, v in new.items(): P.append(f"- {k}：" + ("、".join(v) or "都找得到"))
    if unsure:
        P += ["", f"有 {len(unsure)} 个问题求解器没有给出结论（超时或出错），表里记成“？”或漏掉了。"]
    J["秒"] = round(time.time() - t0)
    P += ["", f"（这一节问了求解器 {len(gs) + len(g2)} 个问题，用了 {J['秒']} 秒。）", ""]
    (out / "值得看.md").write_text("\n".join(P) + "\n")
    (out / "值得看.json").write_text(json.dumps(J, ensure_ascii=False, indent=1))
    if not quiet: print(f"值得看的：问了 {len(gs) + len(g2)} 个问题，{J['秒']} 秒", flush=True)
    return P, J


def main():
    ap = argparse.ArgumentParser(description="从设计模型里算出值得看的地方", usage=__doc__)
    ap.add_argument("model"); ap.add_argument("--out", default="_look"); ap.add_argument("--talk")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    talk = pathlib.Path(a.talk).read_text() if a.talk else None
    P, _ = compute(pathlib.Path(a.model).read_text(), a.out, talk, a.jobs, a.timeout)
    print("\n".join(P))
    return 0


if __name__ == "__main__":
    sys.exit(main())
