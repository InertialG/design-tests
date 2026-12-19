#!/usr/bin/env python3
"""从架构模型机械生成场景目标，接在设计模型后面交给求解器，走得到的存成通用 JSON 轨迹（instance.py 的格式）。

用法：gen_goals.py 设计.als 架构.als [--out DIR] [--timeout 秒] [--jobs N] [--only 名字…] [--pairs [链或目标名…]] [--list]
  --out    缺省 ./_goals；里面有 目标.als、每个目标的子目录、goals.json、scenarios.json、出处.json（出自哪两份模型，lock.py 用）
  --list   只列目标（名字 | 规则 | 公式），不求解；规则四的也列
  --pairs  规则四（成对）缺省不跑。给链名（链_借书）跑那条链的各对，给目标名跑那一对，不带名字跑全部。
           --only 里点了名的成对目标照跑。

只认架构模型里的几条命名约定（写在示例 架构.als 的文件头），没有对照表：
  走<X>    一个入口；它调的 链_<X> 是一条判断链，一行一个分支「[else] 条件 => 结果」，先写的先判。
           入口写成「<某个 sig>.入' = 原子」或「… .入' in 返回集合的 fun」（字段名 入 是约定）。
  判_<X>   一个守卫，体里一行一个条件（“且”）；体是 some v: S { … } 时是“有一个 v 满足这几行”。整数比较只写在 判_ 的行上。
  架静     这一步什么都不发生。每个目标之后 always 架静。
  run 出场景 {} for …   范围取自这条命令。
规则：
  一、分支　每个 走X 调的每条 链_ 的每一行一个目标；没有链的 走X，它能取的每个入口一个。
  二、条件　分支条件里的 判_Y 有几行，就“恰好第 i 行不成立、其余都成立”各一个。判_Y 是 some v: S {…} 时：
          判_Y 整体不成立，且有一个 v 除第 i 行外都成立。
  三、边界　判_Y 里每个整数比较，“刚好成立”“刚好不成立”各一个（左边挪一格真假就翻）。比较的一边是对一个由 判_Z
          过滤出来的集合计数时，判_Z 的每一行也照二、三出目标：一个元素正好在这一行上卡住（或刚好过），
          同时外层比较停在“这一个元素进出，真假就翻”的那一格。
  四、同时　一条链里每两个分支的条件同时成立、其余分支的条件都不成立，各一个。模型说先写的那个赢；代码把两个检查的
          次序写反了，只有这种场景看得出来。走不到的要逐对看：两个条件本来就不会同时成立，还是范围（步数、个数）不够摆出这种局面。
          缺省不跑：对数按分支数的平方长，没有实例的每对要搜完整个范围，还得人逐对分。一条链里拒绝的先后改了
          （模型里或代码里），用 --pairs 跑那条链涉及的几对。
前三条的每个目标都是“走到这一步之前的分支都没走、这一行的条件照上面摆好，之后一直不动”。
输出：goals.json（{目标名: {规则, 公式, 结论, 秒}}，结论是 走得到/走不到/超时/出错）、
      scenarios.json（{目标名: 通用 JSON 轨迹}，只有走得到的）。"""
import argparse, json, pathlib, re, sys, time
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, instance, refine

ENTRY_FIELD = "入"          # 约定：入口字段名
STILL = "架静"              # 约定：这一步什么都不发生
SCENE = "出场景"            # 约定：范围取自 run 出场景 {} for …

TXT = ""
PRED, FUN = {}, {}


def block(name_re):
    """pred/fun 的 {名: (形参名列表, 体)}；体按花括号配对取。"""
    out = {}
    for m in re.finditer(rf"^[ \t]*(?:pred|fun)\s+({name_re})(?:\[([^\]]*)\])?[^{{\n]*\{{", TXT, re.M):
        i, d = m.end(), 1
        while d: d += {"{": 1, "}": -1}.get(TXT[i], 0); i += 1
        formals = [seg.split(":")[0].strip() for seg in (m.group(2) or "").split(",") if seg.strip()]
        out[m.group(1)] = (formals, TXT[m.end():i - 1].strip())
    return out


def load(arch_text):
    global TXT, PRED, FUN
    TXT = "\n".join(l.rstrip() for l in alloy_lib.mask_comments(arch_text).splitlines())      # 三种注释（--、//、/* */）都去掉
    PRED = block(r"[^\s\[{:]+")
    FUN = {k: v for k, v in PRED.items() if re.search(rf"^[ \t]*fun\s+{re.escape(k)}\b", TXT, re.M)}


def subst(text, formals, actuals):
    m = dict(zip(formals, actuals))
    return re.sub(r"(?<![\w.])(\w+)(?![\w'])", lambda x: m.get(x.group(1), x.group(1)), text) if m else text
def args(s): return [a.strip() for a in s.split(",")] if s else []
def lines(body): return [l.strip() for l in body.splitlines() if l.strip()]


def guard(name, actual):
    """判_ 的条件行（代入实参）；('some', 变量, 域, 行) 或 ('all', None, None, 行)。"""
    formals, body = PRED[name]; body = subst(body, formals, actual)
    m = re.match(r"some (\w+): (.+?) \{(.*)\}$", body, re.S)
    return ("some", m.group(1), m.group(2), lines(m.group(3))) if m else ("all", None, None, lines(body))


OPS = ["<=", ">=", "<", ">"]
ODD = []        # 有比较号、但比较的一边不是一个项的行：没出边界目标，报出来
EDGE = {"<": ("plus[{a}, 1] = {b}", "{a} = {b}"), "<=": ("{a} = {b}", "{a} = plus[{b}, 1]"),
        ">": ("{a} = plus[{b}, 1]", "{a} = {b}"), ">=": ("{a} = {b}", "plus[{a}, 1] = {b}")}   # （刚好成立, 刚好不成立）
def comparison(line):
    """一行里最外层的整数比较 → (左, 符号, 右)；左右是比较两边紧挨着的项（括号里的空格不算断开）。"""
    d = 0
    for i, ch in enumerate(line):
        d += ch in "[({"; d -= ch in "])}"
        if d == 0 and ch in "<>" and line[i - 1] not in "=-<>" and line[i + 1:i + 2] != ">":
            op = line[i:i + 2] if line[i + 1:i + 2] == "=" else ch
            def term(s, rev):
                s, out, d = (s[::-1] if rev else s).lstrip(), "", 0
                for c in s:
                    d += (c in ("])}" if rev else "[({")) - (c in ("[({" if rev else "])}"))
                    if d < 0 or (d == 0 and c == " "): break
                    out += c
                return out[::-1] if rev else out
            a, b = term(line[:i], True), term(line[i + len(op):], False)
            if line[:i].strip() != a or line[i + len(op):].strip() != b:     # 一边不是一个项（#甲 + #乙 >= 3）：照猜的切会出错的边界，不出
                ODD.append(line.strip())
                return None
            return a, op, b
    return None
def edges(line):
    a, op, b = comparison(line); return [e.format(a=a, b=b) for e in EDGE[op]]
def counted(term):
    """项里调的 fun 体若是 #{v: D | 判_Z[…]} 或 {v: D | 判_Z[…]}，返回 (v, D, 判_Z, 实参)。"""
    for f, a in re.findall(r"(\w+)(?:\[([^\]]*)\])?", term):
        if f in FUN:
            m = re.search(r"\{\s*(\w+)\s*:\s*(.+?)\s*\|\s*(判_\w+)\[([^\]]*)\]\s*\}", subst(FUN[f][1], FUN[f][0], args(a)))
            if m: return m.group(1), m.group(2), m.group(3), args(m.group(4))
    return None


def variants(name, actual):
    """把分支条件里的 判_Y 换成什么（规则二、三）：[(规则, 换成的公式)]。"""
    kind, v, dom, ls = guard(name, actual); out = []
    def wrap(i, f):
        rest = " and ".join([f"({l})" for j, l in enumerate(ls) if j != i] + [f])
        return f"(some {v}: {dom} | {rest})" if kind == "some" else f"({rest})"
    if len(ls) > 1:
        for i, l in enumerate(ls):
            f = wrap(i, f"not ({l})")
            out.append((f"二:{name}第{i + 1}行不成立", f"(not {name}{'[' + ', '.join(actual) + ']' if actual else ''} and {f})" if kind == "some" else f))
    for i, l in enumerate(ls):
        if not comparison(l): continue
        t, fl = edges(l)
        out += [(f"三:{name}第{i + 1}行刚好成立", wrap(i, t)), (f"三:{name}第{i + 1}行刚好不成立", wrap(i, fl))]
        a, op, b = comparison(l)
        if counted(b): a, b, op = b, a, {"<": ">", ">": "<", "<=": ">=", ">=": "<="}[op]
        if not counted(a): continue
        cv, cdom, z, zact = counted(a)
        up, down = EDGE[op] if op in ("<", "<=") else EDGE[op][::-1]   # 计数多一个就翻 / 少一个就翻 的那一格
        _, _, _, zl = guard(z, zact)
        for j, zline in enumerate(zl):
            others = [f"({x})" for k, x in enumerate(zl) if k != j]
            cases = ([("刚好在里面", edges(zline)[0], down), ("刚好在外面", edges(zline)[1], up)] if comparison(zline)
                     else [("这一行不成立", f"not ({zline})", up)])
            for tag, inner, outer in cases:
                el = f"(some {cv}: {cdom} | {' and '.join(others + [inner])})"
                out.append((f"三:{name}第{i + 1}行里计数的{z}第{j + 1}行{tag}", wrap(i, f"{outer.format(a=a, b=b)} and {el}")))
    return out


def goals():
    """[(目标名, 规则, 公式)]。"""
    out = []
    for w, (_, body) in PRED.items():
        if not w.startswith("走"): continue
        chains = re.findall(r"(链_\w+)(?:\[([^\]]*)\])?", body)
        if not chains:
            for m in re.finditer(rf"([\w.]+)\.{ENTRY_FIELD}' (=|in) (\w+)", body):
                for e in ([m.group(3)] if m.group(2) == "=" else [x.strip() for x in FUN[m.group(3)][1].split("+")]):
                    out.append((f"{w}_{e}", "一:入口", f"{w} and {m.group(1)}.{ENTRY_FIELD}' = {e}"))
            continue
        for c, a in chains:
            formals, cbody = PRED[c]; rows = []
            for l in lines(subst(cbody, formals, args(a))):
                l = re.sub(r"^else\s+", "", l)
                rows.append(l.split("=>")[0].strip() if "=>" in l else None)
            has = [k for k, x in enumerate(rows) if x]
            for x in range(len(has)):
                for y in range(x + 1, len(has)):
                    i, j = has[x], has[y]
                    both = [f"({rows[k]})" if k in (i, j) else f"not ({rows[k]})" for k in has]
                    out.append((f"{w}_{c}_{i + 1}与{j + 1}", "四:两个分支的条件同时成立", " and ".join([w] + both)))
            for k, cond in enumerate(rows):
                pre = [f"not ({x})" for x in rows[:k]]
                out.append((f"{w}_{c}_{k + 1}", "一:分支", " and ".join([w] + pre + ([f"({cond})"] if cond else []))))
                for m in re.finditer(r"(?:not )?(判_\w+)(?:\[([^\]]*)\])?", cond or ""):
                    for n, (rule, f) in enumerate(variants(m.group(1), args(m.group(2))), 1):
                        out.append((f"{w}_{c}_{k + 1}_{m.group(1)}_{n}", rule, " and ".join([w] + pre + [f"({cond[:m.start()] + f + cond[m.end():]})"])))
    return out


def main():
    ap = argparse.ArgumentParser(description="从架构模型生成场景目标并求解")
    ap.add_argument("design"); ap.add_argument("arch")
    ap.add_argument("--out", default="_goals"); ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--only", nargs="+"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--pairs", nargs="*", metavar="链或目标名")
    a = ap.parse_args()
    arch = pathlib.Path(a.arch).read_text()
    load(arch)
    gs = goals(); names = [g[0] for g in gs]
    dup = [n for n, k in Counter(names).items() if k > 1]
    if dup: sys.exit("目标名重了：" + "、".join(dup))
    for l in dict.fromkeys(ODD):
        print(f"  ! 这一行有比较号，但比较的一边不是一个项，没出边界目标（把那一边括起来，或拆成一个 fun）：{l}", file=sys.stderr)
    if not any(r.startswith(("二", "三")) for _, r, _ in gs):
        print("  ! 一条条件、边界的目标都没出（规则二、三只读 判_X 里一行一个的条件；写在链里或别处的比较它看不见）", file=sys.stderr)
    if a.list:
        for n, rule, g in gs: print(n, "|", rule, "|", g)
        return 0
    if STILL not in PRED: sys.exit(f"架构模型里没有 pred {STILL}（约定：这一步什么都不发生）")
    scope = refine.scene_scope(arch, SCENE)
    pairs = [g[0] for g in gs if g[1].startswith("四")]
    if a.only:
        miss = set(a.only) - set(names)
        if miss: sys.exit("没有这些目标：" + "、".join(sorted(miss)))
        gs = [g for g in gs if g[0] in a.only]
    elif a.pairs != []:       # 没给 --pairs：不跑成对的；给了名字：只跑点到的那几对；--pairs 不带名字：全跑
        want = a.pairs or []
        bad = [w for w in want if w not in pairs and not any(f"_{w}_" in n for n in pairs)]
        if bad: sys.exit("--pairs 里这些既不是成对目标的名字，也不是有成对目标的链：" + "、".join(bad))
        keep = {n for n in pairs if n in want or any(f"_{w}_" in n for w in want)}
        gs = [g for g in gs if not g[1].startswith("四") or g[0] in keep]
        if len(keep) < len(pairs):
            print(f"规则四的 {len(pairs)} 对里跑 {len(keep)} 对（拒绝的先后改了才跑涉及的几对：--pairs 链名或目标名；--list 看全部）", flush=True)
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    model = out / "目标.als"
    model.write_text(refine.rewrite_design(pathlib.Path(a.design).read_text()) + "\n-- ───── 以下是架构模型（去掉了命令） ─────\n"
                     + alloy_lib.strip_commands(arch) + f"\n-- ───── 目标 ─────\npred 目标之后不动 {{ always {STILL} }}\n"
                     + "".join(f"run {n} {{ eventually ({g} and after 目标之后不动) }} {scope}\n" for n, _, g in gs))
    cmds = {c["名字"]: c for c in alloy_lib.commands(model) if c["类型"] == "run"}
    print(f"{len(gs)} 个目标，{a.jobs} 个并行，每个最多 {a.timeout} 秒", flush=True)
    t0 = time.time()
    ran = {r["命令"]: r for r in alloy_lib.run_many(model, [cmds[g[0]] for g in gs], out, a.jobs, a.timeout)}
    word = {"有实例": "走得到", "没有": "走不到", "超时": "超时", "出错": "出错"}
    res, scs = {}, {}
    for n, rule, g in gs:
        r = ran[n]
        res[n] = {"规则": rule, "公式": g, "结论": word[r["结论"]], "秒": r["秒"]}
        if r.get("错误"): res[n]["错误"] = r["错误"]
        if r["实例"]: scs[n] = instance.load(r["实例"])
    (out / "goals.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    (out / "scenarios.json").write_text(json.dumps(scs, ensure_ascii=False))
    import hashlib                                # 出处：这些场景出自哪两份模型（去注释、压空白之后的哈希），给 lock.py 核对
    nh = lambda t: hashlib.sha256(" ".join(alloy_lib.mask_comments(t).split()).encode()).hexdigest()
    (out / "出处.json").write_text(json.dumps({"设计": nh(pathlib.Path(a.design).read_text()), "架构": nh(arch), "目标": sorted(res)}, ensure_ascii=False))
    print(f"{time.time() - t0:.0f} 秒；{len(gs)} 个目标：" + "，".join(f"{k} {v}" for k, v in Counter(r["结论"] for r in res.values()).items())
          + f"；结果在 {out / 'goals.json'}、{out / 'scenarios.json'}")
    excl = [n for n, r in res.items() if r["结论"] == "走不到" and r["规则"].startswith("四")]
    if excl: print(f"  规则四里有 {len(excl)} 对在这个范围内没有同时成立的例子。逐对看：本来就不会同时成立，还是范围（步数、个数）不够：" + "、".join(excl))
    for n, r in res.items():
        if r["结论"] != "走得到" and n not in excl: print(f"  {r['结论']}　{n}　{r['规则']}" + (f"\n    {r['错误']}" if r.get("错误") else ""))
    dead = [n for n, r in res.items() if r["结论"] == "走不到" and r["规则"].startswith("一")]
    if dead: print(f"  ! 分支或入口本身走不到 {len(dead)} 个（模型把它排除了，或者从开头到不了：开头写窄、范围不够）：" + "、".join(dead))
    return 0 if all(r["结论"] in ("走得到", "走不到") for r in res.values()) and not dead else 1


if __name__ == "__main__":
    sys.exit(main())
