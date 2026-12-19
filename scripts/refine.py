#!/usr/bin/env python3
"""查精化：把设计模型机械改写后接上架构模型，架构模型里的每条 check 一个进程、并行求解。

用法：refine.py 设计.als 架构.als [--only 断言名…] [--why 断言名…] [--no-probe] [--no-reverse | --reverse-only] [--out DIR] [--jobs N] [--timeout 秒]
  --out       缺省 ./_refine；里面有拼好的 合并.als、每条命令的子目录、refine.json
  --only      只查这几条断言（改了一处，只重查它够得着的）
  --no-probe  不跑探针（见下）
  --changed-since 旧架构.als   只重查这次改动够得着的断言：拿旧的架构模型（比如 git show HEAD:…/架构.als 存出来的）和现在的比，
              改的是某个入口的 走X、链、判，就只重查前提里是那个入口的断言（正向、探针、反向）；改了 sig、字段、fact、架静，
              或者分不清，就全部重查。脚本把理由和挑中的断言印出来。设计模型和同一个 --out 里上次查全部断言（不带 --only、--no-probe、--no-reverse、--reverse-only，成不成立都算）时的不同，或者没有那一趟，就全部重查；只改注释、空白不算。
              依据是“别的入口改了不影响这个入口的断言”，条件是 架静 不带条件；收工前整跑一趟。“没漏”和必备断言这一趟不查。
  --no-reverse  不跑反向的断言（见下）
  --reverse-only  只跑反向的断言（可以和 --only 断言名… 合用）：补了一处“钉住”之后只重查反向，不把正向再跑一遍。
              正向、探针、没漏这一趟都不查，改动要是动了入口的步子本身，还得整跑一趟。refine.json 这一趟只有反向的结果。
  --why       这几条断言的反向出了反例，想知道是入口的哪几行定不住：只跑这几条的反向，再把它的入口（走X）的体按语句拆开，
              每句单独查一遍「前提 and 设计环境 and 结论 implies 这一句」，列出哪几句不成立。不成立的句子要么是架构真的更窄，
              要么它说的那个字段没被钉住。走X 的体是 some v: S { … } 时拆不开（各句共用 v），只报整条。

约定（写模型的人照这个写，脚本不认别的名字）：
  - 新写法的设计模型（references/rules.md：pred init、fact step、fact environment）：init 照旧，另有 pred 设计开头；
    fact step 改成 pred 设计每一步，fact environment 改成 pred 设计环境（都去掉 always）。见 references/architecture.md。
  - 旧写法：设计模型里名叫「开头」的 fact 改成 pred 设计开头；名叫「每一步」的 fact（体是 always ( … )）改成 pred 设计每一步（去掉 always）。
    架构模型的断言里用这两个谓词说“经抽象函数看过去，是设计允许的”。
  - 设计模型里的 check / run 全部去掉。
  - 范围不在脚本里：架构模型自己带 check 命令，每条断言一条，范围写在命令上。脚本只跑 check（架构里的 run 不跑）。
  - 一步模拟（缺省的写法，见 references/architecture.md「One step from any state」）：架构的开头写成 pred 架开头，另有
    lone sig 任意开头 {} 和 fact 从开头 { no 任意开头 implies 架开头 }；断言写成
    (some 任意开头 and inv and 架.入' = X and 架.ret' = R) implies (设计每一步 and …)，不带 always，步数只够走一步；
    另有一条 assert 保持 { (some 任意开头 and inv) implies after inv }。
    声明了 任意开头 而开头还是 fact、或者没有 fact 从开头，脚本报错。
设计模型的合法状态（强制，只对新写法）：一步模拟靠“从任意合法状态走一步”，合法状态就是设计模型的 pred inv。所以开跑前先查
  设计模型有 pred inv；inv 的每一项是一条有名字的规则 P；每条 P 各有两条归纳检查（rules.md K1）：
  { init implies P } 和 { inv implies after P }（前提里可以再带别的，如 inv and ranges；整条写成 init implies inv、
  inv implies after inv 也算）；然后把这些检查在设计模型上跑一遍，都成立才往下查架构。缺哪条、哪条不成立，报出来就停。
  结果按设计模型的内容记在 --out 下的 设计归纳.json 里，设计模型没改就不重跑。
没漏（一步模拟的架构才有，--only 时不跑）：脚本另查一条“有入口的一步，总落在某条精化断言的前提里”。出反例说明架构有一个入口、
  或者某个入口的一种返回码，没有哪条断言管它。
探针：断言形如「前提 implies 结论」（或 always (前提 implies 结论)；甲 implies (乙 implies 丙) 的前提是 甲 and 乙）时，脚本另跑一条 run { 前提 }（带 always 的是
  run { eventually (前提) }），范围同这条 check。没有实例 = 前提在这个范围里摆不出来，断言空成立：多半是步数或个数不够，
  或者抽象函数把这种情形排除了。前提摆得出来不等于断言不空（它可能只在一部分情形下摆得出来），放宽照做。
  没有顶层 implies 的断言不探，记成「无前提」。
反向（一步模拟的架构才有）：上面的断言说“架构走的每一步设计都允许”。架构把该接的请求挡在外面、或者某种局面下根本走不动，
  这些断言照样成立（那一步不存在，没有东西可查）。所以每条形如
      (前提，里面有 架.入' = X) implies (结论，里面有 设计每一步)
  的断言，脚本另出一条反过来的：
      (前提 and 设计环境 and 结论) implies 架一步
  意思是：从任意合法状态，环境允许的这个请求、设计照自己的规则走了这一步并给了这个回答，那么架构照它记下的入口、返回码
  和抽象函数对过来的下一刻，也是它自己的一步。架一步 是 fact 架每一步 里 always ( … ) 括号里的那个式子；反向的断言在
  另一份合并模型（--out 下的 反向.als）里查，那一份里 fact 架每一步 换成了 pred 架一步，轨迹不再被架构的步子约束。
  出反例有两种：架构在这种局面下走不出这一步（写窄了，要修）；或者架构下一刻有抽象函数和前提都没钉住的东西
  （记参数的字段、架构自己的状态），求解器给它填了一个架构不会写的值。后一种要把它钉住：记参数的字段在抽象请求里
  按种类写全（没有这种请求时为空），架构自己的状态由前提里的返回码或一条架构的 fact 定下来。
  结果在 refine.json 里记在 "反__断言名" 下。
  驱动替外面做的入口（别的组件、运维、时钟：架构模型里为了出场景替它们写的步子）单列：架构模型里写
      fun 驱动入口: set Entry { 甲 + 乙 }
  这些入口的反向出反例另成一组报，不算进退出码。它们不过，说的是“驱动只做了设计的环境里的一部分”（设计许外面做的事，
  驱动没去做，那些局面就不会出现在场景里），不是这个组件写窄了。照样是要看的发现。
退出码：全部成立、没有空成立、都查完了才是 0。正向或反向出反例、“没漏”出反例、空成立、没查完，都是 1。
  只有驱动入口的反向出反例不算（它们单列）。
输出：每条断言成立与否、秒数；出反例的打印轨迹里架构模型声明的 var 字段的值（按字段名照原样打印，所属 sig 是 one sig 时省掉第一列）。
refine.json：{断言名: {"成立": 真/假/null, "结论", "秒", "反例": [每个状态一行] 或 null,
              "前提": 有实例/没有/超时/出错/无前提/没探}}。成立而前提「没有」的，另列为空成立。"""
import argparse, json, pathlib, re, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, instance


def is_new_form(text):
    """设计模型是不是 references/rules.md 的写法（pred init + fact step）。"""
    m_ = alloy_lib.mask_comments(text)
    return bool(re.search(r"^[ \t]*fact\s+step\s*\{", m_, re.M)) and bool(re.search(r"^[ \t]*pred\s+init\b", m_, re.M))


def _fact_to_pred(text, fact, pred, must_always=True):
    """fact NAME { always { … } } 或 { always ( … ) } → pred PRED { … }（去掉 always 这一层）。"""
    m_ = alloy_lib.mask_comments(text)
    starts = list(re.finditer(rf"^[ \t]*fact\s+{fact}\s*\{{", m_, re.M))
    if len(starts) != 1:
        sys.exit(f"设计模型里要有且只有一个 fact {fact}（找到 {len(starts)} 个）")
    m = starts[0]
    end = alloy_lib.body_end(m_, m.end() - 1)
    inner = m_[m.end():end - 1]
    k = re.match(r"(\s*)always\s*([{(])", inner)
    if not k:
        if must_always:
            sys.exit(f"设计模型的 fact {fact} 的体要是 always {{ … }} 或 always ( … )")
        # 体不是以 always 开头：前面是不随时间变的话（世界），它们留作 fact；最后那个顶层的 always { … } 才是每一刻的环境
        d, at = 0, None
        for g in re.finditer(r"[({\[]|[)}\]]|\balways\b", inner):
            t = g.group(0)
            if t in "({[": d += 1
            elif t in ")}]": d -= 1
            elif d == 0:
                at = g.start(); break
        if at is None:      # 整个都不随时间变：原样留作 fact
            return text + f"\npred {pred} {{}}\n"
        tail = inner[at:]
        k2 = re.match(r"always\s*([{(])", tail)
        if not k2 or alloy_lib.body_end(tail.replace("(", "{").replace(")", "}"), k2.end() - 1) != len(tail.rstrip()):
            sys.exit(f"设计模型的 fact {fact}：不随时间变的话写在前面，最后是一个 always {{ … }}；现在 always 后面还有别的，脚本拆不开")
        o = m.end()      # inner 在 text 里的起点（mask 不改位置）
        return (text[:m.start()] + f"fact {fact}_不随时间变的 {{" + text[o:o + at] + "}\n"
                + f"pred {pred} {{ " + text[o + at + len("always"):end - 1].strip() + " }" + text[end:])
    return text[:m.start()] + f"pred {pred} {{" + k.group(1) + k.group(2) + text[m.end() + k.end():]


def rewrite_design(text):
    """设计模型的机械改写：去命令；fact 开头 → pred 设计开头；fact 每一步 { always (…) } → pred 设计每一步 { (…) }。
    新写法（references/rules.md）：pred init 照旧，另加 pred 设计开头 { init }；fact step → pred 设计每一步；
    fact environment → pred 设计环境（架构模型的断言可以把它放进前提）；fact world 照旧是 fact。"""
    text = alloy_lib.strip_commands(text)
    if is_new_form(text):
        text = _fact_to_pred(text, "step", "设计每一步")
        if re.search(r"^[ \t]*fact\s+environment\s*\{", alloy_lib.mask_comments(text), re.M):
            text = _fact_to_pred(text, "environment", "设计环境", must_always=False)
        else:
            text += "\npred 设计环境 {}\n"
        return text + "\npred 设计开头 { init }\n"
    m_ = alloy_lib.mask_comments(text)
    starts = [m for m in re.finditer(r"^[ \t]*fact\s+开头\s*\{", m_, re.M)]
    if len(starts) != 1:
        sys.exit(f"设计模型里要有且只有一个 fact 开头（找到 {len(starts)} 个）")
    text = text[:starts[0].start()] + "pred 设计开头 {" + text[starts[0].end():]
    m_ = alloy_lib.mask_comments(text)
    starts = [m for m in re.finditer(r"^[ \t]*fact\s+每一步\s*\{", m_, re.M)]
    if len(starts) != 1:
        sys.exit(f"设计模型里要有且只有一个 fact 每一步（找到 {len(starts)} 个）")
    m = starts[0]
    end = alloy_lib.body_end(m_, m.end() - 1)
    inner = m_[m.end():end - 1]
    k = re.match(r"(\s*)always\b", inner)
    if not k:
        sys.exit("设计模型的 fact 每一步 的体要是 always ( … )")
    return text[:m.start()] + "pred 设计每一步 {" + k.group(1) + text[m.end() + k.end():]


ANY, START, FROM = "任意开头", "架开头", "从开头"     # 约定：一步模拟的三个名字
PROBE = "探__"


def one_step(arch):
    """架构模型是不是一步模拟的写法（声明了 sig 任意开头）。是的话顺带查配套的两样在不在。"""
    m_ = alloy_lib.mask_comments(arch)
    if not re.search(rf"^[ \t]*(?:\w+\s+)*sig\s+{ANY}\b", m_, re.M):
        return False
    if not re.search(rf"^[ \t]*lone\s+sig\s+{ANY}\b", m_, re.M):
        sys.exit(f"sig {ANY} 要声明成 lone sig {ANY} {{}}")
    if re.search(rf"^[ \t]*fact\s+{START}\b", m_, re.M) or not re.search(rf"^[ \t]*pred\s+{START}\b", m_, re.M):
        sys.exit(f"架构模型声明了 {ANY}，开头就要写成 pred {START}（现在是 fact 或没有）：写成 fact 的话任意一刻仍被钉在开头上")
    if not re.search(rf"^[ \t]*fact\s+{FROM}\b", m_, re.M):
        sys.exit(f"架构模型声明了 {ANY}，还要有 fact {FROM} {{ no {ANY} implies {START} }}")
    return True


def scene_scope(arch, scene="出场景"):
    """run 出场景 {} for … 的范围（gen_goals.py、reach.py 都从这里取）。一步模拟的架构，这条范围里要写 0 任意开头：
    不写的话场景会从任意一刻出发，驱动没法在真程序上摆出那个状态，“经架构走得到”也不再是从开头走得到。"""
    m = re.match(rf"run\s+{scene}\s*\{{\s*\}}\s*(for\b.*)$", alloy_lib.command_text(arch, "run", scene) or "")
    if not m:
        sys.exit(f"架构模型里要有一条 run {scene} {{}} for …（范围取自这条）")
    if one_step(arch) and not re.search(rf"\b0\s+{ANY}\b", m.group(1)):
        sys.exit(f"架构模型用了 {ANY}，run {scene} 的范围里要写 0 {ANY}（场景得从开头出发）：{m.group(1)}")
    return m.group(1)


def _wrapped(s):
    """s 是不是整个被一对括号（圆或花）包住。"""
    return s[:1] in "({" and alloy_lib.body_end(s.replace("(", "{").replace(")", "}"), 0) == len(s)


def _strip_parens(s):
    """去掉包住整个式子的括号（一层或多层）。"""
    s = s.strip()
    while _wrapped(s):
        s = s[1:-1].strip()
    return s


def raw_body(text, name):
    """assert 名 { … } 或 check 名 { … } 的体，原样。"""
    m = re.search(rf"^[ \t]*(?:assert|check)\s+{re.escape(name)}\s*\{{", text, re.M)
    return text[m.end():alloy_lib.body_end(text, m.end() - 1) - 1] if m else ""


def premise(text, name):
    """断言 name 的前提：("now" 或 "always", 式子)；没有顶层 implies 是 None。text 是去了注释的模型。
    认两种写法：assert 名 { … } 配 check 名 for …；check 名 { … } for …。"""
    r = split(text, name)
    return r and r[:2]


def split(text, name):
    """断言 name 拆成 (kind, 前提, 结论)；没有顶层 implies 是 None。"""
    m = re.search(rf"^[ \t]*(?:assert|check)\s+{re.escape(name)}\s*\{{", text, re.M)
    if not m:
        return None
    body = _strip_parens(text[m.end():alloy_lib.body_end(text, m.end() - 1) - 1])
    kind = "now"
    k = re.match(r"always\b\s*", body)
    if k:
        rest = body[k.end():].strip()
        if not _wrapped(rest):
            return None
        kind, body = "always", _strip_parens(rest)
    pre = []
    while True:       # 甲 implies (乙 implies 丙)：前提是 甲 and 乙，一层一层剥
        cut = _implies_at(body)
        if cut is None:
            break
        pre.append(body[:cut[0]].strip())
        body = _strip_parens(body[cut[0] + cut[1]:])
    return (kind, " and ".join(f"({x})" for x in pre), body) if pre else None


STEP_FACT, STEP_PRED, REV = "架每一步", "架一步", "反__"


def reverse_model(merged):
    """合并模型里的 fact 架每一步 { [some 不走 or] always ( D ) } 换成 pred 架一步 { D }；命令全去掉。认不出这个形状是 None。"""
    text = alloy_lib.strip_commands(merged)
    m_ = alloy_lib.mask_comments(text)
    m = re.search(rf"^[ \t]*fact\s+{STEP_FACT}\s*\{{", m_, re.M)
    if not m:
        return None
    end = alloy_lib.body_end(m_, m.end() - 1)
    k = re.fullmatch(r"\s*(?:some\s+\w+\s+or\s+)?always\b\s*(.+?)\s*", m_[m.end():end - 1], re.S)
    if not k or not _wrapped(k.group(1)):
        return None
    return text[:m.start()] + f"pred {STEP_PRED} {{ {k.group(1)} }}" + text[end:]


DRIVER = "驱动入口"
ENTRY_OF = {}        # 断言名 → (入口, 拆开的断言, 范围)，reverses() 填


def driver_entries(arch):
    """fun 驱动入口: set Entry { 甲 + 乙 } 里列的入口；没有这个 fun 是空集。"""
    m = re.search(rf"^[ \t]*fun\s+{DRIVER}\b[^{{]*\{{([^}}]*)\}}", alloy_lib.mask_comments(arch), re.M)
    return {x.strip() for x in m.group(1).split("+") if x.strip()} if m else set()


def entry_of(pre):
    """前提里 架.入' = X 的 X。"""
    m = re.search(r"\.入'\s*=\s*(\w+)", pre)
    return m and m.group(1)


def statements(body):
    """一个谓词的体按语句拆开：括号配平、行尾不是连接词、下一行不以连接词开头，才算一句完。"""
    out, cur, d = [], [], 0
    lines = [l for l in body.splitlines() if l.strip()]
    for i, l in enumerate(lines):
        cur.append(l.strip())
        d += sum(l.count(c) for c in "({[") - sum(l.count(c) for c in ")}]")
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if d == 0 and not re.search(r"(\band|\bor|\bimplies|=>|\belse|\||,)$", l.strip()) and not re.match(r"(and|or|else|implies|=>|\})", nxt):
            out.append(" ".join(cur)); cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def conjuncts(st, defs, depth=3):
    """一句话拆到最小的“且”：顶层的 and 拆开（句里有 =>、or、implies 的不拆）；一项只是一个不带参数的 pred 名时换成它的体再拆。"""
    st = _strip_parens(st)
    parts, d, last = [], 0, 0
    for m in re.finditer(r"[(\[{]|[)\]}]|(?<![\w'])(and|or|implies|else)(?!\w)|=>", st):
        t = m.group(0)
        if t in "([{": d += 1
        elif t in ")]}": d -= 1
        elif d == 0 and t != "and":
            return [st]
        elif d == 0:
            parts.append(st[last:m.start()]); last = m.end()
    parts.append(st[last:])
    out = []
    for x in (y.strip() for y in parts if y.strip()):
        if depth and x in defs:
            for y in statements(defs[x]):
                out += conjuncts(y, defs, depth - 1)
        elif len(parts) > 1 and depth:
            out += conjuncts(x, defs, depth - 1)
        else:
            out.append(x)
    return out


def why(arch, rtext, name, sp, scope, out, jobs, timeout):
    """反向断言 name 出反例时：它的入口 走X 的哪几句定不住。"""
    m_ = alloy_lib.mask_comments(arch)
    e = entry_of(sp[1])
    body = None
    for m in re.finditer(r"^[ \t]*pred\s+(走[^\s\[{]*)\s*\{", m_, re.M):
        b = m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1]
        if re.search(rf"\.入'\s*=\s*{re.escape(e)}\b", b):
            walk, body = m.group(1), b
            break
    if body is None:
        print(f"  {name}：没找到写着 入' = {e} 的 走X"); return
    quant = ""
    q = re.match(r"\s*(some\b[^{|]*)\{", body)
    if q and body.rstrip().endswith("}"):
        quant, body = " ".join(q.group(1).split()), body[q.end():body.rstrip().rfind("}")]
    elif re.match(r"\s*(some|all|one|lone)\b[^{|]*[{|]", body):
        print(f"  {name}：{walk} 的体带量词，各句共用它的变量，拆不开"); return
    defs = {m.group(1): m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1]
            for m in re.finditer(r"^[ \t]*pred\s+([^\s\[{]+)\s*\{", m_, re.M)}
    sts = [c for st in statements(body) for c in conjuncts(st, defs)]
    if quant:       # 每句各自“存在”，比整体弱：不成立的一定有问题，成立的不保证能同时成立
        print(f"  {name}：{walk} 的体带量词（{quant}），每句套着它单独查；都成立时是几句合起来才定不住", flush=True)
        sts = [f"{quant} {{ {st} }}" for st in sts]
    model = out / f"为什么_{re.sub(r'[^\w]+', '_', name)}.als"
    model.write_text(rtext + "\n" + "\n".join(f"check 句{i + 1} {{ ({sp[1]} and 设计环境 and ({sp[2]})) implies ({st}) }} {scope}" for i, st in enumerate(sts)) + "\n")
    rs = alloy_lib.run_many(model, alloy_lib.commands(model), out / f"为什么_{name}", jobs, timeout)
    print(f"  {name}：{walk} 的 {len(sts)} 句里，{sum(1 for r in rs if r['结论'] != '成立')} 句定不住", flush=True)
    for st, r in zip(sts, rs):
        if r["结论"] != "成立":
            print(f"    {'✗' if r['结论'] == '出反例' else '!'} {st[:300]}" + ("" if r["结论"] == "出反例" else f"　（{r['结论']}）"), flush=True)


def reverses(arch, cmds):
    """每条认得出的精化断言反过来的那一条：{断言名: "check 反__名 { … } for …"}。"""
    m_ = alloy_lib.mask_comments(arch)
    out = {}
    for c in cmds:
        sp = split(m_, c["名字"])
        k = re.search(r"\bfor\b[^{}]*$", alloy_lib.command_text(arch, "check", c["名字"]) or "")
        if not sp or not k or sp[0] != "now" or not re.search(r"\.入'\s*=", sp[1]) or not has_step(sp[2], pred_defs(m_)):
            continue
        ENTRY_OF[c["名字"]] = (entry_of(sp[1]), sp, k.group(0))
        out[c["名字"]] = (f"check {REV}{c['名字']} {{ ({sp[1]} and 设计环境 and ({sp[2]})) implies {STEP_PRED} }} {k.group(0)}\n"
                          f"run {PROBE}{REV}{c['名字']} {{ {sp[1]} and 设计环境 and ({sp[2]}) }} {k.group(0)}")
    return out


def _implies_at(body):
    """顶层第一个 implies 的位置；没有，或者它在量词里面（all m: X | 甲 implies 乙），是 None。
    顶层另有 or、iff、else、||、<=> 时也是 None：implies 比 or、iff 绑得紧（甲 or 乙 implies 丙 是 甲 or (乙 implies 丙)），
    带 else 的是三分支，都不是“前提 implies 结论”。体里换行并列的几句（Alloy 当“且”）这里分不出，会切错，探针那条命令会报语法错。"""
    d = 0
    for m in re.finditer(r"[(\[{]|[)\]}]|(?<![\w'])(or|iff|else)(?!\w)|\|\||<=>", body):
        t = m.group(0)
        if t in "([{": d += 1
        elif t in ")]}": d -= 1
        elif d == 0:
            return None
    d = 0
    for i, ch in enumerate(body):
        d += (ch in "([{") - (ch in ")]}")
        if d == 0 and body.startswith("implies", i) and not re.match(r"[\w']", body[i - 1:i] or " ") and not re.match(r"\w", body[i + 7:i + 8] or " "):
            return i, 7
        if d == 0 and body.startswith("=>", i):       # 不带 else 的 => 就是 implies（带 else 的上面已经不切了）
            return i, 2
        if d == 0 and ch == "|":
            return None
    return None


def probes(arch, cmds):
    """每条 check 的探针命令文本：{断言名: "run 探__名 { 前提 } for …"}。"""
    m_ = alloy_lib.mask_comments(arch)
    out = {}
    for c in cmds:
        p = premise(m_, c["名字"])
        k = re.search(r"\bfor\b[^{}]*$", alloy_lib.command_text(arch, "check", c["名字"]) or "")
        if not p or not k:
            continue
        f = p[1] if p[0] == "now" else f"eventually ({p[1]})"
        out[c["名字"]] = f"run {PROBE}{c['名字']} {{ {f} }} {k.group(0)}"
    return out


INV_EXTRA = set()      # 归纳检查的前提里除 inv 之外带的谓词名（inv_checks 填）


def inv_checks(design):
    """设计模型里 inv 的各项和它们的归纳检查：([规则名], {规则名: [缺的]}, [要跑的检查名])。没有 pred inv 就退出。"""
    m_ = alloy_lib.mask_comments(design)
    m = re.search(r"^[ \t]*pred\s+inv\s*\{", m_, re.M)
    if not m:
        sys.exit("设计模型里没有 pred inv：合法状态要写成 inv（references/rules.md K1），架构的一步模拟从它出发")
    body = m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1]
    rules = [x for x in re.split(r"\band\b|\n", body) if x.strip()]
    bad = [x.strip() for x in rules if not re.fullmatch(r"\s*\w+\s*", x)]
    if bad:
        sys.exit("pred inv 的每一项要是一条有名字的规则（pred P），这些不是：" + "；".join(bad))
    rules = [x.strip() for x in rules]
    if not rules:
        sys.exit("设计模型的 pred inv 是空的：合法状态就成了任意状态，一步模拟靠不上任何规则。先照 references/rules.md K1 写规则")
    checks, scopes, short, extra = {}, {}, [], set()
    for a, b in alloy_lib.command_spans(design):
        c = " ".join(m_[a:b].split())
        k = re.match(r"check\s+(\w+)\s*\{(.*)\}\s*(for\b.*)?$", c)
        if k:
            checks[k.group(1)] = k.group(2).strip(); scopes[k.group(1)] = k.group(3) or ""
        else:
            k = re.match(r"check\s+(\w+)\s*(for\b.*)?$", c)
            g = k and re.search(rf"^[ \t]*assert\s+{k.group(1)}\s*\{{", m_, re.M)
            if g:
                checks[k.group(1)] = " ".join(m_[g.end():alloy_lib.body_end(m_, g.end() - 1) - 1].split()); scopes[k.group(1)] = k.group(2) or ""

    def max_steps(scope):
        n = re.search(r"(?:(\d+)\s*\.\.\s*)?(\d+)\s+steps\b", scope)
        return int(n.group(2)) if n else 10       # 不写步数，Alloy 缺省 10

    def find(kind, p):
        """前提只许是 init，或 inv 再“且”上几个有名字的谓词（取值范围之类，列出来给人看）；
        inv and no Borrow、inv and 1 = 0 这种夹带的前提不算归纳检查。step 的步数不到 2 时 after 就是这一刻自己，检查恒真，也不算。"""
        out = []
        for n, f in checks.items():
            if kind == "init":
                ok = re.fullmatch(rf"\(?\s*init\s*\)?\s+(?:implies|=>)\s+\(?\s*(?:{p}|inv)\s*\)?", f)
            else:
                ok = re.fullmatch(rf"\(?\s*inv((?:\s+and\s+\w+)*)\s*\)?\s+(?:implies|=>)\s+after\s+\(?\s*(?:{p}|inv)\s*\)?", f)
                if ok and max_steps(scopes[n]) < 2:
                    short.append(n); ok = None
                if ok:
                    extra.update(x for x in re.split(r"\s+and\s+", ok.group(1)) if x.strip())
            if ok:
                out.append(n)
        return out
    miss, run = {}, []
    for p in rules:
        i, st = find("init", p), find("step", p)
        if not i or not st:
            miss[p] = (["init implies " + p] if not i else []) + (["inv implies after " + p] if not st else [])
        run += i + st
    if short:
        print("  ! 这些“走一步保持”的检查步数不到 2（after 就是这一刻自己，恒真），不算数：" + "、".join(sorted(set(short))), flush=True)
    INV_EXTRA.clear(); INV_EXTRA.update(extra)
    return rules, miss, sorted(set(run))


def require_inv(design_path, out, jobs, timeout):
    """强制：设计模型的 inv 齐全且归纳成立，否则退出。"""
    design = pathlib.Path(design_path).read_text()
    rules, miss, names = inv_checks(design)
    if miss:
        sys.exit("设计模型的 inv 里这些规则缺归纳检查（references/rules.md K1）：\n" + "\n".join(f"  {p}：缺 {{ {' }、{ '.join(v)} }}" for p, v in miss.items()))
    memo = out / "设计归纳.json"      # 每条归纳检查按形状记（alloy_lib.command_keys）：只改名字、注释，或只改了别的命令，不重跑
    dmodel = out / "设计.als"; dmodel.write_text(design)
    keys = {c["名字"]: c for c in alloy_lib.keyed(alloy_lib.commands(dmodel), alloy_lib.command_keys(design))}
    done = json.loads(memo.read_text()).get("成立", []) if memo.exists() else []
    cmds = [c for n, c in keys.items() if c["类型"] == "check" and n in names and c["形状"] not in done]
    if not cmds:
        print(f"设计模型的 inv：{len(rules)} 条规则，归纳检查 {len(names)} 条，都按现在的形状查过、成立", flush=True)
    else:
        print(f"设计模型的 inv：{len(rules)} 条规则，先跑它的归纳检查 {len(cmds)} 条" + (f"（其余 {len(names) - len(cmds)} 条形状没变，上次成立）" if len(cmds) < len(names) else ""), flush=True)
        t = time.time()
        res = alloy_lib.run_many(dmodel, cmds, out / "设计归纳", jobs, timeout)
        bad = [f"{r['命令']}（{r['结论']}）" for r in res if r["结论"] != "成立"]
        ok = {c["形状"] for c, r in zip(cmds, res) if r["结论"] == "成立"}
        now = {c["形状"] for n, c in keys.items() if n in names}
        memo.write_text(json.dumps({"成立": sorted((set(done) & now) | ok), "规则": rules, "检查": names}, ensure_ascii=False))
        if bad:
            sys.exit("设计模型自己的归纳检查没有都成立，inv 还不能当合法状态用，先修设计模型：" + "、".join(bad))
        print(f"    都成立（{time.time() - t:.0f} 秒）", flush=True)
    if INV_EXTRA:
        print("    归纳的前提里除 inv 之外还带着：" + "、".join(sorted(INV_EXTRA)) + "。inv 只在这些也成立的状态上被证过；"
              "架构的断言要带同样的前提，这些范围算进“没查的”", flush=True)


def one_step_steps(arch):
    """一步模拟的检查用几个状态：取架构模型里第一条不带 0 任意开头、步数写成一个数的 check 的步数；没有就是 3。"""
    m_ = alloy_lib.mask_comments(arch)
    for a, b in alloy_lib.command_spans(arch):
        c = " ".join(m_[a:b].split())
        k = re.search(r"\bfor\b[^{}]*$", c)
        if c.startswith("check") and k and not re.search(rf"\b0\s+{ANY}\b", k.group(0)):
            n = re.search(r"(?<![.\d])(\d+)\s+steps\b", k.group(0))
            if n:
                return int(n.group(1))
    return 3


LEAK = "没漏__"


def flat_and(f):
    """式子按顶层的“且”拆到底（包着的括号剥掉再拆）。"""
    f = _strip_parens(f)
    parts, d, last = [], 0, 0
    for m in re.finditer(r"[(\[{]|[)\]}]|(?<![\w'])(and|or|implies|iff|else)(?!\w)|=>|\|\||&&|<=>", f):
        t = m.group(0)
        if t in "([{": d += 1
        elif t in ")]}": d -= 1
        elif d == 0 and t not in ("and", "&&"):
            return [" ".join(f.split())]
        elif d == 0:
            parts.append(f[last:m.start()]); last = m.end()
    parts.append(f[last:])
    return [" ".join(f.split())] if len(parts) == 1 else [y for x in parts for y in flat_and(x)]


def has_step(conc, defs):
    """结论里有没有 设计每一步（直接写的，或者它调的谓词里写的）。"""
    return bool(re.search(r"\b设计每一步\b", conc)) or any(
        w in defs and re.search(r"\b设计每一步\b", defs[w]) for w in set(re.findall(r"[^\s\[\](){}.,:|=<>+\-&!#']+", conc)))


def pred_defs(m_):
    return {m.group(1): m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1]
            for m in re.finditer(r"^[ \t]*pred\s+([^\s\[{]+)[^{\n]*\{", m_, re.M)}


def leak_check(arch, cmds):
    """有入口的一步，总落在某条精化断言的前提里：(各条前提共有的部分 and some 架.入') implies (前提1 or 前提2 …)。
    出反例 = 架构有一个入口、或者某个入口的一种返回码、或者某条断言自己多带的前提之外的状态，没有哪条断言管它。
    断言们用了几种范围就各查一条（小范围里摆不出的返回码，在大范围那条里查）。返回 [命令文本]。"""
    m_ = alloy_lib.mask_comments(arch)
    defs = pred_defs(m_)
    pres, scopes, sig = [], [], None
    for c in cmds:
        sp = split(m_, c["名字"])
        k = re.search(r"\bfor\b[^{}]*$", alloy_lib.command_text(arch, "check", c["名字"]) or "")
        e = sp and re.search(r"(\w+)\.入'\s*=", sp[1])
        if sp and k and sp[0] == "now" and e and has_step(sp[2], defs):
            pres.append(sp[1]); sig = sig or e.group(1)
            if " ".join(k.group(0).split()) not in scopes:
                scopes.append(" ".join(k.group(0).split()))
    if not pres:
        return []
    common = None
    for x in pres:
        cs = [c for c in flat_and(x) if not re.search(r"\.(入|ret)'", c)]
        common = cs if common is None else [c for c in common if c in cs]
    lhs = " and ".join([f"({c})" for c in common] + [f"some {sig}.入'"])
    return [f"check {LEAK}{i + 1} {{ ({lhs}) implies ({' or '.join(pres)}) }} {sc}" for i, sc in enumerate(scopes)]


def other_facts(arch):
    """架构模型里除 fact 架每一步、fact 从开头 之外的全部 fact（匿名的记行号）。两个方向的检查都把它们当真：
    不管它带不带 '、是不是经谓词说的、说的是这一刻还是下一刻，都在缩小状态或步子。"""
    m_ = alloy_lib.mask_comments(arch)
    out = []
    for m in re.finditer(r"^[ \t]*fact\b[ \t]*([^\s{]*)\s*\{", m_, re.M):
        if m.group(1) not in (STEP_FACT, FROM):
            out.append(m.group(1) or f"〈没名字，第 {m_.count(chr(10), 0, m.start()) + 1} 行〉")
    return out


def _blocks(arch):
    """架构模型切成有名字的块：{(种类, 名字): 压掉空白的原文}，另有 ("余", "") 是块以外的全部文字（sig 声明、别的命令……）。
    种类：pred、fun、fact、assert、check。"""
    m_ = alloy_lib.mask_comments(arch)
    out, spans = {}, []
    for m in re.finditer(r"^[ \t]*(pred|fun|fact|assert)\b[ \t]*([^\s\[{:]*)[^{\n]*\{", m_, re.M):
        e = alloy_lib.body_end(m_, m.end() - 1)
        if any(a <= m.start() < b for a, b in spans):
            continue
        spans.append((m.start(), e)); out[(m.group(1), m.group(2) or f"@{m.start()}")] = " ".join(m_[m.start():e].split())
    for a, b in alloy_lib.command_spans(arch):
        c = " ".join(m_[a:b].split())
        k = re.match(r"check\s+(\w+)", c)
        if k and not any(x <= a < y for x, y in spans):
            spans.append((a, b)); out[("check", k.group(1))] = c
    rest, last = [], 0
    for a, b in sorted(spans):
        rest.append(m_[last:a]); last = b
    out[("余", "")] = " ".join("".join(rest + [m_[last:]]).split())
    return out


def changed_since(old, new, cmds):
    """架构模型从 old 改到 new，哪些断言要重查：(None 表示全部 或 [断言名], 理由)。
    规矩（保守的一头从宽）：
      - 块以外的文字（sig、字段声明）、任何 fact、名叫 架静 的谓词改了：全部。
      - 某条 assert / check 自己改了：那一条。
      - pred / fun 改了：它够得着哪些入口的 走X（走X 的体一层层调下去），就重查前提里是这些入口的断言；
        哪条断言的体直接或间接调了它，也重查；fact 调了它：全部。
    依据：一条断言的前提把这一步钉在入口 X 上，别的入口的 走Y 改了不影响它，条件是这一步之后总能原地不动（架静 不带条件）。"""
    A, B = _blocks(old), _blocks(new)
    diff = {k for k in set(A) | set(B) if A.get(k) != B.get(k)}
    if not diff:
        return [], "架构模型没有变化"
    if ("余", "") in diff:
        return None, "块以外的文字（sig、字段声明等）变了"
    if any(k[0] == "fact" for k in diff):
        return None, "fact 变了：" + "、".join(k[1] for k in diff if k[0] == "fact")
    if ("pred", STILL_PRED) in diff:
        return None, f"{STILL_PRED} 变了"
    names = {k[1] for k in B if k[0] in ("pred", "fun")}
    body = {k[1]: v for k, v in B.items() if k[0] in ("pred", "fun")}

    def reach(text):
        seen, todo = set(), [text]
        while todo:
            for w in set(re.findall(r"[^\s\[\](){}.,:|=<>+\-&!#']+", todo.pop())):
                if w in names and w not in seen:
                    seen.add(w); todo.append(body[w])
        return seen
    touched = {k[1] for k in diff if k[0] in ("pred", "fun")}
    if any(touched & reach(v) for k, v in B.items() if k[0] == "fact" and k[1] != STEP_FACT):
        return None, "改的谓词被 fact 用到（不经 架每一步）：" + "、".join(sorted(touched))
    entries = set()
    for n in names:
        if n.startswith("走") and (n in touched or touched & reach(body[n])):
            entries |= set(re.findall(r"\.入'\s*=\s*(\w+)", body[n]))
            if re.search(r"\.入'\s+in\b", body[n]):
                return None, f"{n} 的入口写成 in 一个集合，分不出是哪几个"
    m_ = alloy_lib.mask_comments(new)
    pick = []
    for c in cmds:
        n = c["名字"]
        sp = split(m_, n)
        own = ("assert", n) in diff or ("check", n) in diff or bool(touched & reach(raw_body(m_, n)))
        e = sp and entry_of(sp[1])
        if own or (e and e in entries) or (not e and entries):      # 前提没把入口钉住的断言（保持、环境、静）管着所有入口，改了哪个都要重查
            pick.append(n)
    why_ = "改了 " + "、".join(sorted(k[1] for k in diff if k[1])) + (("；够得着的入口：" + "、".join(sorted(entries))) if entries else "")
    return pick, why_


STILL_PRED = "架静"


def var_fields(text):
    """模型里声明的 var 字段名。"""
    m_ = alloy_lib.mask_comments(text)
    return {n.strip() for m in re.finditer(r"\bvar\s+([^:]+?)\s*:", m_) for n in m.group(1).split(",")}


def show(v):
    return "{" + ", ".join(str(x) for x in v) + "}" if len(v) != 1 else str(v[0])


def trace(inst, names):
    """每个状态一行：这些 var 字段里不空的。"""
    out = []
    for i, st in enumerate(inst["状态"]):
        parts = []
        for k in sorted(k for k in inst["字段"] if k in names or k.split(".")[-1] in names):
            ts = st.get(k, [])
            if not ts:
                continue
            drop = inst["sig"].get(inst["字段"][k]["属于"], {}).get("one")
            vals = ["->".join(str(a) for a in (t[1:] if drop else t)) for t in ts]
            parts.append(f"{k}={show(vals)}")
        loop = "（回到这里）" if inst["回到"] == i and i else ""
        out.append(f"状态 {i}{loop}：" + ("  ".join(parts) or "—"))
    return out


def main():
    ap = argparse.ArgumentParser(description="设计模型 + 架构模型 → 查精化")
    ap.add_argument("design"); ap.add_argument("arch")
    ap.add_argument("--only", nargs="+"); ap.add_argument("--out", default="_refine"); ap.add_argument("--no-probe", action="store_true")
    ap.add_argument("--no-reverse", action="store_true"); ap.add_argument("--reverse-only", action="store_true"); ap.add_argument("--changed-since", metavar="旧架构.als"); ap.add_argument("--why", nargs="+", metavar="断言名")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args()
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    arch = pathlib.Path(a.arch).read_text()
    model = out / "合并.als"
    one_step(arch)
    if is_new_form(pathlib.Path(a.design).read_text()):
        require_inv(a.design, out, a.jobs, a.timeout)
    rewritten = rewrite_design(pathlib.Path(a.design).read_text())
    snap = out / "设计快照.als"      # 上一次查了全部断言的那趟（成不成立都算）用的设计模型（改写后）；--changed-since 拿它判断设计改没改
    def same_design(old, new):
        """只改注释、空白不算改；只改名字也不算，条件是改掉的和改成的名字架构里都没出现（架构照名字引用设计，按字面比）。"""
        (a, na), (b, nb) = alloy_lib.shape(old), alloy_lib.shape(new)
        if a != b:
            return False
        moved = {x for pair in alloy_lib.renames(na, nb) for x in pair}
        return not (moved & set(alloy_lib.tokens(arch)))
    merged = rewritten + "\n-- ───── 以下是架构模型 ─────\n" + arch
    model.write_text(merged)
    cmds = [c for c in alloy_lib.commands(model) if c["类型"] == "check"]
    if not cmds:
        sys.exit("架构模型里没有 check 命令：每条断言写一条 check，范围写在命令上")
    if a.changed_since:
        pick, reason = changed_since(pathlib.Path(a.changed_since).read_text(), arch, cmds)
        if not snap.exists() or not same_design(snap.read_text(), rewritten):      # 以“设计每一步”为结论的断言都可能变
            pick, reason = None, ("设计模型和上次整跑时不同" if snap.exists() else f"{out} 里没有上次整跑的设计快照，看不出设计模型改没改")
        if pick is None:
            print(f"和 {a.changed_since} 比：{reason} → 全部重查", flush=True)
        elif not pick:
            print(f"和 {a.changed_since} 比：{reason}；没有断言够得着这处改动，不用重查", flush=True)
            return 0
        else:
            print(f"和 {a.changed_since} 比：{reason} → 只重查 {len(pick)} 条（共 {len(cmds)} 条）：" + "、".join(pick), flush=True)
            a.only = sorted(set(a.only or []) | set(pick))
    if a.why:
        a.only = sorted(set(a.only or []) | set(a.why))
    if a.only:
        miss = set(a.only) - {c["名字"] for c in cmds}
        if miss:
            sys.exit("架构模型里没有这些 check：" + "、".join(sorted(miss)))
        cmds = [c for c in cmds if c["名字"] in a.only]
    names = var_fields(arch)
    if a.reverse_only and (a.no_reverse or not one_step(arch)):
        sys.exit("--reverse-only：要一步模拟的架构，且不能同时给 --no-reverse")
    fwd = [] if a.reverse_only else cmds      # 只跑反向时，正向断言、探针、没漏、三条必备断言都不查（它们在上一趟整跑里查过）
    pr = {} if a.no_probe or a.reverse_only else probes(arch, cmds)
    leak = leak_check(arch, cmds) if one_step(arch) and not a.only and not a.reverse_only else []
    lacking = []
    if one_step(arch) and not a.only and not a.reverse_only:
        am = alloy_lib.mask_comments(arch)
        bodies = [b for b in (split(am, c["名字"]) for c in cmds) if b] + [("", "", raw_body(am, c["名字"])) for c in cmds]
        text_of = " \n ".join(" ".join(str(x) for x in b) for b in bodies)
        for word, what in (("设计开头", "assert 开头 { no 任意开头 implies 设计开头 }（架构的开头是设计的开头）"),
                           ("after inv", "assert 保持 { (some 任意开头 and inv) implies after inv }（架构走一步后 inv 还成立）"),
                           ("设计环境", "assert 环境 { (some 任意开头 and inv) implies 设计环境 }（架构只发环境允许的请求）")):
            if not re.search(r"\b" + word.replace(" ", r"\s+") + r"\b", text_of):
                lacking.append(what)
        if not leak:
            lacking.append("至少一条形如 (… and 架.入' = X …) implies (设计每一步 and …) 的精化断言（一条都没认出来：没漏、反向都出不了）")
    pcmds = []
    if pr or leak:      # 探针接在后面，原有命令的序号不变
        model.write_text(merged + "\n-- ───── 探针：每条断言的前提摆不摆得出来 ─────\n" + "\n".join(pr.values()) + "\n" + "\n".join(leak) + "\n")
        byname = {c["名字"]: c for c in alloy_lib.commands(model)}
        pcmds = [byname[PROBE + n] for n in pr] + [byname[f"{LEAK}{i + 1}"] for i in range(len(leak))]
    print(("只跑反向；正向的 " if a.reverse_only else "") + f"{len(cmds)} 条断言" + ("不重跑" if a.reverse_only else "") + (f"，{len(pcmds)} 条探针" if pcmds else "") + f"，{a.jobs} 条并行", flush=True)
    t = time.time()
    res = {}

    pres, leaks, res_leaks = {}, [], {}

    def each(r):
        if r["命令"].startswith(LEAK):
            leaks.append(r)
            return
        if r["命令"].startswith(PROBE):
            n = r["命令"][len(PROBE):]
            pres[n] = r["结论"]
            if r["结论"] != "有实例":
                print(f"{'∅' if r['结论'] == '没有' else '!'} {n} 的前提：{'摆不出来' if r['结论'] == '没有' else r['结论']}（{r['秒']} 秒）", flush=True)
                if r.get("错误"):
                    print("      " + r["错误"].replace("\n", "\n      "), flush=True)
            return
        tr = trace(instance.load(r["实例"]), names) if r["实例"] else None
        res[r["命令"]] = {"成立": {"成立": True, "出反例": False}.get(r["结论"]), "结论": r["结论"], "秒": r["秒"], "反例": tr}
        if r.get("错误"):
            res[r["命令"]]["错误"] = r["错误"]
        mark = {"成立": "✓", "出反例": "✗"}.get(r["结论"], "!")
        print(f"{mark} {r['命令']}：{r['结论']}（{r['秒']} 秒）", flush=True)
        for l in (tr or [])[-3:]:
            print("      " + l, flush=True)
        if r.get("错误"):
            print("      " + r["错误"].replace("\n", "\n      "), flush=True)
    alloy_lib.run_many(model, pcmds + fwd, out, a.jobs, a.timeout, each)     # 探针在前：它们快，空成立早知道
    res = {c["名字"]: res[c["名字"]] for c in fwd}
    for n, r in res.items():
        r["前提"] = pres.get(n) or ("没探" if a.no_probe else "无前提")
    empty = [n for n, r in res.items() if r["成立"] and r["前提"] == "没有"]
    unsure = [n for n, r in res.items() if r["成立"] and r["前提"] in ("超时", "出错")]
    (out / "refine.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    n_ok = sum(1 for r in res.values() if r["成立"] is True); n_bad = sum(1 for r in res.values() if r["成立"] is False)
    print(f"共 {time.time() - t:.0f} 秒；{len(res)} 条：成立 {n_ok}，出反例 {n_bad}，其他 {len(res) - n_ok - n_bad}；结果在 {out / 'refine.json'}")
    if empty:
        print(f"  ! 空成立 {len(empty)} 条（前提在这条 check 的范围里摆不出来，成立不说明什么；先看步数和个数，再看抽象函数）：" + "、".join(empty))
    if unsure:
        print(f"  ! 前提没探完 {len(unsure)} 条（不知道是不是空成立）：" + "、".join(unsure))
    leaked = False
    for lk in leaks:
        res_leak = {"成立": {"成立": True, "出反例": False}.get(lk["结论"]), "结论": lk["结论"], "秒": lk["秒"],
                    "反例": trace(instance.load(lk["实例"]), names) if lk["实例"] else None}
        if lk["结论"] == "出反例":
            leaked = True
            print("  ! 有入口、或某个入口的某种返回码、或某条断言多带的前提之外的状态，没有哪条精化断言管它（它做什么都没人查）。反例里这一步走的是：", flush=True)
            for l in res_leak["反例"][:2]:
                print("      " + l, flush=True)
        elif lk["结论"] != "成立":
            print(f"  ! “每个入口的每种返回码都有断言管着”没查完（{lk['结论']}）", flush=True)
            unsure = unsure + [lk["命令"]]
        res_leaks[lk["命令"]] = res_leak
    if lacking:
        print("  ! 一步模拟要有、而架构模型里没有被 check 的：\n      " + "\n      ".join(lacking), flush=True)
    if one_step(arch):
        nf = other_facts(arch)
        if nf:
            print("  架构模型的 fact（两个方向都把它们当真；架构在这里写窄了，哪条检查都看不出。只该放结构、抽象函数和“钉住”用的话）：" + "、".join(nf), flush=True)
    bare = [n for n, r in res.items() if r["前提"] == "无前提"]
    if bare:
        print("  没有顶层 implies、没探的：" + "、".join(bare))
    rev_bad = 0
    n_fwd = len(res)
    res.update(res_leaks)
    if one_step(arch) and not a.no_reverse:
        rv = reverses(arch, cmds)
        rtext = reverse_model(merged)
        if rtext is None:
            print(f"  ! 反向没查：fact {STEP_FACT} 不是 always ( … ) 的形状，取不出架构的一步")
            rev_bad = 1
        elif not rv:
            if not a.only:
                print("  ! 反向一条都没出：没有哪条断言认得出“前提里有 架.入' = X、结论里有 设计每一步”", flush=True)
                rev_bad = 1
        else:
            rmodel = out / "反向.als"
            rmodel.write_text(rtext + "\n-- ───── 反向：设计允许的这一步，架构也走得出 ─────\n" + "\n".join(rv.values()) + "\n")
            rcmds = alloy_lib.commands(rmodel)
            print(f"反向 {len(rcmds)} 条（设计允许的这一步，架构也走得出）", flush=True)
            t = time.time()

            rpre = {}

            def reach_(r):
                if r["命令"].startswith(PROBE):
                    rpre[r["命令"][len(PROBE + REV):]] = r["结论"]
                    return
                n = r["命令"][len(REV):]
                tr = trace(instance.load(r["实例"]), names) if r["实例"] else None
                res[REV + n] = {"成立": {"成立": True, "出反例": False}.get(r["结论"]), "结论": r["结论"], "秒": r["秒"], "反例": tr, "实例": r["实例"]}
                if r["结论"] != "成立":
                    print(f"{'✗' if r['结论'] == '出反例' else '!'} 反 {n}：{r['结论']}（{r['秒']} 秒）" + (f"　实例 {r['实例']}（steps.py 看）" if r["实例"] else ""), flush=True)
                    for l in (tr or [])[:2]:
                        print("      " + l, flush=True)
                    if r.get("错误"):
                        print("      " + r["错误"].replace("\n", "\n      "), flush=True)
            alloy_lib.run_many(rmodel, rcmds, out / "反向", a.jobs, a.timeout, reach_)
            for n in rv:
                res[REV + n]["前提"] = rpre.get(n)
            rempty = [n for n in rv if res[REV + n]["成立"] and rpre.get(n) != "有实例"]
            if rempty:
                print("  ! 反向里空成立或前提没探完的（设计的这一步经抽象函数摆不出来：抽象函数把它排除了，或者范围不够）：" + "、".join(f"{n}（{rpre.get(n)}）" for n in rempty), flush=True)
            drv = driver_entries(arch)
            failed = [n for n in rv if res[REV + n]["成立"] is not True]
            fdrv = [n for n in failed if ENTRY_OF[n][0] in drv]
            for n in rv:
                res[REV + n]["驱动入口"] = ENTRY_OF[n][0] in drv
            rev_bad = len(failed) - sum(1 for n in fdrv if res[REV + n]['成立'] is False) + len(rempty)      # 驱动入口出反例单列，不算进退出码
            skipped = [c["名字"] for c in cmds if c["名字"] not in rv]
            print(f"    {time.time() - t:.0f} 秒；成立 {len(rv) - len(failed)}，不成立或没查完 {len(failed)}" + (f"；没有反向的（前提里没有入口、或结论里没有 设计每一步）：{'、'.join(skipped)}" if skipped else ""), flush=True)
            if [n for n in failed if n not in fdrv]:
                print("  ! 组件自己的入口，反向不成立（架构比设计窄，或者下一刻有字段没钉住；--why 名字 看是入口的哪几句）：" + "、".join(n for n in failed if n not in fdrv), flush=True)
            if fdrv:
                print(f"  驱动替外面做的入口，反向不成立 {len(fdrv)} 条（驱动只做了设计的环境里的一部分；这些局面不会出现在场景里）：" + "、".join(fdrv), flush=True)
            for n in (a.why or []):
                if n in failed:
                    why(arch, rtext, n, ENTRY_OF[n][1], ENTRY_OF[n][2], out, a.jobs, a.timeout)
                elif n in rv:
                    print(f"  {n}：反向成立，没有要拆的", flush=True)
            (out / "refine.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    (out / "refine.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    if not a.only and not a.reverse_only and not a.no_reverse and not a.no_probe:
        snap.write_text(rewritten)      # 这趟查了全部断言：没挑中的断言，在设计不变时上次的结论仍然算数
    return 0 if n_ok == n_fwd and not empty and not unsure and not rev_bad and not leaked and not lacking else 1


if __name__ == "__main__":
    sys.exit(main())
