#!/usr/bin/env python3
"""精化的另一个方向：设计模型里走得到的每种行为，经架构模型也要走得到。

用法：reach.py 设计.als 架构.als [--only 名字…] [--trace] [--guide] [--out DIR] [--jobs N] [--timeout 秒]
  --out    缺省 ./_reach；里面有 设计/（设计模型单独求解）、架构/（拼上架构模型求解）、reach.json
  --only   （新写法）只跑设计模型里这几条 run：改了一处，只重跑它够得着的。reach.json 里就只有这几条。
  --trace  （新写法）全部 run 都从开头走整条轨迹。缺省是：架构模型用一步模拟（声明了 任意开头）时，形如
           「scene and eventually (只说一刻的式子)」的 run（每种请求的每种回答、两条拒绝同时成立，rules.md K3、K7）
           改成从任意合法状态走一步来重放：some 任意开头 and inv and 设计环境 and 设计每一步 and scene 去掉 init 的部分 and 那个式子，
           个数取 出场景 的，步数取一步模拟的检查用的。这样摆不出来的，从开头更走不到（合法状态包含走得到的状态）。
           多步的场景（式子里还有 eventually、after、'）照旧从开头走整条轨迹。一步的每条几秒，整条轨迹的每条几十秒到几分钟。
           一步重放问的是“有这种局面时架构给不给得出这个回答”，不问架构自己走不走得到这种局面；后一半由精化
           （架构的每一步是设计的一步，且守着 inv）和设计自己走得到来担保，--trace 是直接走一遍的旁证。
  --guide  （新写法）给架构那一遍加引导，只为快（范例上只快了一点：236 秒对 302 秒，各跑一次）：设计实例里各种请求出现的先后，照样要求架构按这个先后来，
           两个请求之间隔几步不管（架构自己多出来的步插得进去）。引导只会让搜索变窄，所以带引导没找到实例的
           不下结论，自动不带引导重跑一遍，以那一遍为准。不要用钉死“第几步来什么”的引导：架构比设计多一步
           （设计里是请求的一个参数，架构里要先走一步改配置），钉死的引导就答“没有实例”，看上去像架构比设计窄。

做法：行为目标由 behave.py 按规则从设计模型生成（每个动作的每种结果、先后函数里每两条同时成立、一个条件的每种情形）。
  1. 先在设计模型上求解：走得到的才算“设计有这种行为”。
  2. 这些目标再接到「设计模型（机械改写）+ 架构模型」后面求解。这时每一步由架构模型的 fact 决定，设计的状态和
     这一步.做 / 这一步.得 由架构模型的抽象函数给出；目标之后改成一直 架静。范围取架构模型的 run 出场景 {} for …。
  3. 设计走得到、经架构走不到的，是发现：架构比设计窄（少了一个分支、一种状态到不了），或者抽象函数把它排除了，
     或者只是架构这边的范围不够（步数、个数），逐个看是哪一种。
前提：架构模型的抽象函数要把 这一步.做、这一步.得 钉住（写成架构状态的函数）。没钉住时每个目标都走得到，这个检查就是空的；
脚本会先查一个“做 = 甲 而架构这一步没有入口”的目标，走得到就报出来。
超时记成「没查完」，不算走不到。
重放时都要求那一步（走轨迹的是每一步）是设计的一步（设计每一步）：设计算出的回答和架构记的返回码之间没有直接的等式，
靠的是“这一步是设计的一步”加上 refine.py 的正向断言（返回码 R 对应回答 O）。不加这一条，架构把一个拒绝分支删掉、照样办成，
这里也报走得到。一步重放不问架构从开头走不走得到这种局面：架构的开头写窄了（比如开头就规定没有书），它看不出，
gen_goals.py 从开头出的场景才看得出。
新写法下设计的 run 是原样拿来的：run 的式子自己把请求钉在第几刻（after after some X）时，和钉死的引导是一回事，
架构多一步就走不到。这种 run 在设计模型里改成只说先后（eventually (some A and after eventually some B)）。
输出：reach.json {"设计范围", "架构范围", "目标": [{编号, 规则, 说明, 公式, 设计, 架构}], "经架构走不到": […], "没查完": […]}"""
import argparse, json, pathlib, re, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, behave, instance, refine

ARCH_STILL, ENTRY = "架静", "入"


def say(sh, g):
    """一个目标用人的词怎么说。"""
    if g["规则"] == "一": return f"{g['动作']} → " + ("（这个动作没提到的结果）" if g.get("其余") else g["结果"] or "（不给答复）")
    c = sh.chains[g["先后"]]; rows = c["行"]
    if g["规则"] == "二": return f"{c['名']}：{rows[g['两条'][0]]['结果']}、{rows[g['两条'][1]]['结果']} 的条件同时成立"
    s = c["情形"][g["情形"]]
    return f"{c['名']}：「{s['条件名']}」只有 {s['叫'][g['第几种']]} 成立，走到 {rows[g['走到']]['结果']}"


def _body(cmd):
    """「run 名 { … } for …」里花括号中的式子。"""
    i = cmd.index("{"); d = 0
    for j in range(i, len(cmd)):
        d += (cmd[j] == "{") - (cmd[j] == "}")
        if d == 0:
            return cmd[i + 1:j].strip()
    return None


def guide(inst, kinds):
    """设计实例里请求出现的先后 → 只管先后、中间可以隔任意步的式子；实例里没有请求是 None。"""
    seq = [ks for ks in ([k for k in kinds if st.get(k)] for st in inst["成员"]) if ks]
    f = None
    for ks in reversed(seq):
        now = " and ".join(f"some {k}" for k in ks)
        f = f"({now} and after eventually {f})" if f else f"({now})"
    return f"eventually {f}" if f else None


TEMPORAL = re.compile(r"\b(eventually|always|after|until|releases|once|before|historically|since|triggered)\b|'")


def one_moment(body, defs={}):
    """run 的式子形如 scene and eventually (P)、P 只说一刻：返回 P；不是就 None。
    P 调的 pred / fun（一层层展开）里有时态词的，也不算只说一刻。"""
    m = re.fullmatch(r"scene\s+and\s+eventually\b\s*(.+)", body.strip(), re.S)
    if not m:
        return None
    p = refine._strip_parens(m.group(1))
    seen, todo = set(), [p]
    while todo:
        t = todo.pop()
        if TEMPORAL.search(t):
            return None
        for w in set(re.findall(r"[^\s\[\](){}.,:|=<>+\-&!#']+", t)):
            if w in defs and w not in seen:
                seen.add(w); todo.append(defs[w])
    return p


def scene_rest(design_masked):
    """pred scene { init and … } 里 init 之后的部分（没有 pred scene、或不是这个形状，None）。"""
    m = re.search(r"^pred\s+scene\s*\{", design_masked, re.M)
    if not m:
        return None
    body = design_masked[m.end():alloy_lib.body_end(design_masked, m.end() - 1) - 1].strip()
    k = re.match(r"init\s+and\b(.+)", body, re.S)
    return k.group(1).strip() if k else ("" if body == "init" else None)


def reach_new_form(design, arch, out, a):
    """新写法（references/rules.md）：行为就是设计模型自己的 run（K3 要求每种请求的每种回答一条，另有场景和两两）。
    1. 设计模型单独跑它的 run，有实例的算“设计走得到”；2. 同一个式子接到「改写过的设计 + 架构」后面，用架构的 run 出场景 的范围再跑。
    探针：有请求而架构这一步没有入口（抽象函数没把请求钉在入口上，这个检查就是空的）。"""
    t0 = time.time()
    scope = refine.scene_scope(arch)
    m_ = alloy_lib.mask_comments(design)
    cmds, skipped_runs = [], []
    defs = {m.group(1): m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1]
            for m in re.finditer(r"^[ \t]*(?:pred|fun)\s+([^\s\[{:]+)[^{\n]*\{", m_, re.M)}
    for s, e in alloy_lib.command_spans(design):
        c = " ".join(m_[s:e].split())
        k = re.match(r"run\s+(\w+)\s*\{", c)
        if k: cmds.append((k.group(1), _body(c)))
        else:
            k = re.match(r"run\s+(\w+)\s+for\b", c)      # run 谓词名 for …：式子就是调这个谓词
            if k: cmds.append((k.group(1), k.group(1)))
            elif re.match(r"run\b", c): skipped_runs.append(c[:60])
    if a.only:
        miss = set(a.only) - {n for n, _ in cmds}
        if miss: sys.exit("设计模型里没有这些 run：" + "、".join(sorted(miss)))
        cmds = [(n, b) for n, b in cmds if n in a.only]
    if skipped_runs:
        print(f"  ! 设计模型里有 {len(skipped_runs)} 条没有名字的 run，没法重放（给它起个名字）：" + "；".join(skipped_runs), flush=True)
    print(f"一、在设计模型上跑它自己的 {len(cmds)} 条 run", flush=True)
    dmodel = out / "设计.als"; dmodel.write_text(design)
    names = {n for n, _ in cmds}
    dran = alloy_lib.run_many(dmodel, [c for c in alloy_lib.commands(dmodel) if c["类型"] == "run" and c["名字"] in names], out / "设计", a.jobs, a.timeout)
    dres = {r["命令"]: r["结论"] for r in dran}
    have = [(n, b) for n, b in cmds if dres.get(n) == "有实例"]
    base = refine.rewrite_design(design) + "\n-- ───── 以下是架构模型（去掉了命令） ─────\n" + alloy_lib.strip_commands(arch)
    def through(goals, sub, scope=scope):
        cmodel = out / f"{sub}.als"
        cmodel.write_text(base + "\n" + "\n".join(f"run {n} {{ {b} }} {scope}" for n, b in goals) + "\n")
        return {r["命令"]: r["结论"] for r in alloy_lib.run_many(cmodel, alloy_lib.commands(cmodel), out / sub, a.jobs, a.timeout)}
    # 一步重放：只说一刻的 run，从任意合法状态走一步
    stepped = {}
    rest = scene_rest(m_)
    if not a.trace and refine.one_step(arch) and rest is not None:
        one = [(n, one_moment(b, defs)) for n, b in have]
        one = [(n, p) for n, p in one if p]
        if one:
            n_steps = refine.one_step_steps(arch)
            sc1 = re.sub(r"[\d.]+\s+steps\b", f"{n_steps} steps", re.sub(rf"\b0\s+{refine.ANY}\s*,?\s*", "", scope))
            sc1 = re.sub(r",\s*$", "", re.sub(r"\bbut\s*$", "", sc1.strip()).strip())
            if not re.search(r"\bsteps\b", sc1):       # 出场景 的范围没写步数：补上一步模拟用的
                sc1 += (", " if " but " in f" {sc1} " else " but ") + f"{n_steps} steps"
            base += f"\npred 场景_不看开头 {{ {rest} }}\n"
            print(f"二、设计走得到的 {len(have)} 条里 {len(one)} 条只说一刻：从任意合法状态走一步来重放（{sc1}）", flush=True)
            stepped = through([(n, f"some {refine.ANY} and inv and 设计环境 and 设计每一步 and 场景_不看开头 and ({p})") for n, p in one], "架构_一步", sc1)
            have = [(n, b) for n, b in have if n not in stepped]
            print(f"    摆得出 {sum(1 for v in stepped.values() if v == '有实例')} 条，摆不出 {sum(1 for v in stepped.values() if v == '没有')} 条；余下 {len(have)} 条从开头走整条轨迹", flush=True)
    goals = [(n, f"({b}) and always 设计每一步") for n, b in have] + [("探针_", "eventually (some Request and no 架.入')")]
    have = have + [(n, None) for n in stepped]
    guided = {}
    if a.guide:
        kinds = re.findall(r"\bsig\s+(\w+)\s+extends\s+Request\b", m_)
        inst = {r["命令"]: r["实例"] for r in dran}
        gd = {n: guide(instance.load(inst[n]), kinds) for n, _ in goals[:-1]}
        gg = [(n, f"({b}) and {gd[n]}") for n, b in goals[:-1] if gd[n]]
        print(f"三、走整条轨迹的 {len(goals) - 1} 条，其中 {len(gg)} 条带引导接上架构模型跑", flush=True)
        guided = {n: v for n, v in through(gg, "架构_带引导").items() if v == "有实例"}
        goals = [(n, b) for n, b in goals if n not in guided]
        print(f"    带引导走得到 {len(guided)} 条；其余 {len(goals) - 1} 条不带引导重跑（带引导没找到不算走不到）", flush=True)
    else:
        print(f"三、{len(goals) - 1} 条接上架构模型，从开头走整条轨迹", flush=True)
    cres = {**stepped, **guided, **through(goals, "架构")}
    probe = cres.pop("探针_", None)
    miss = [n for n, _ in have if cres.get(n) == "没有"]
    undone = [n for n, _ in cmds if dres.get(n) in ("超时", "出错")] + [n for n, _ in have if cres.get(n) in ("超时", "出错")]
    (out / "reach.json").write_text(json.dumps({"架构范围": scope, "探针": probe, "设计": dres, "架构": cres, "带引导走到的": sorted(guided), "一步重放的": sorted(stepped),
                                                "经架构走不到": miss, "没查完": undone}, ensure_ascii=False, indent=1))
    print(f"{time.time() - t0:.0f} 秒；设计走得到 {len(have)} 条；经架构走得到 {sum(1 for v in cres.values() if v == '有实例')}，走不到 {len(miss)}，没查完 {len(undone)}；结果在 {out / 'reach.json'}")
    if probe == "有实例":
        print("  ! 这个检查是空的：有一刻设计来了请求而架构这一步没有入口，抽象函数没有把请求钉在入口上。")
    elif probe != "没有":
        print(f"  ! 探针没查完（{probe}）：不知道抽象函数有没有把请求钉在入口上。")
    for n in miss: print(f"  经架构走不到　{n}")
    for n in undone: print(f"  没查完　{n}")
    return 0 if not miss and not undone and probe == "没有" else 1


def main():
    ap = argparse.ArgumentParser(description="设计走得到的行为，经架构也要走得到")
    ap.add_argument("design"); ap.add_argument("arch"); ap.add_argument("--out", default="_reach")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--only", nargs="+"); ap.add_argument("--guide", action="store_true"); ap.add_argument("--trace", action="store_true")
    a = ap.parse_args()
    design, arch = pathlib.Path(a.design).read_text(), pathlib.Path(a.arch).read_text()
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    if refine.is_new_form(design):
        return reach_new_form(design, arch, out, a)
    if a.only or a.guide or a.trace: sys.exit("--only、--guide、--trace 只用于新写法的设计模型（references/rules.md）")
    sh = behave.Shape(design)
    t0 = time.time()
    print("一、在设计模型上求解", flush=True)
    gs, _ = behave.solve(sh, behave.goals(sh), out / "设计", a.jobs, a.timeout)
    have = [g for g in gs if g["结论"] == "走得到"]
    scope = refine.scene_scope(arch, behave.SCENE)
    if not re.search(rf"^pred\s+{ARCH_STILL}\b", alloy_lib.mask_comments(arch), re.M): sys.exit(f"架构模型里没有 pred {ARCH_STILL}（约定：这一步什么都不发生）")
    base = refine.rewrite_design(design) + "\n-- ───── 以下是架构模型（去掉了命令） ─────\n" + alloy_lib.strip_commands(arch)
    sh2 = behave.Shape(design); sh2.scope = scope
    still = re.compile(rf"always {re.escape(behave.STILL)}\)$")
    g2 = [dict(g, 公式=still.sub(f"always {ARCH_STILL})", g["公式"])) for g in have]
    for g in g2: g.pop("结论", None); g.pop("秒", None)
    # 空检查的探针：设计说做了一个动作，而架构这一步没有入口。抽象函数钉住了 这一步.做 的话，这个走不到。
    probe = {"编号": "探针", "规则": "探", "公式": f"eventually (some {behave.STEP}.{behave.DO} and no 架.{ENTRY})"}
    print(f"二、设计走得到的 {len(g2)} 个，接上架构模型求解", flush=True)
    g2, _ = behave.solve(sh2, g2 + [probe], out / "架构", a.jobs, a.timeout, base=base)
    pr = g2.pop()
    by = {g["编号"]: g for g in g2}
    rows = [{"编号": g["编号"], "规则": g["规则"], "说明": say(sh, g), "公式": g["公式"], "设计": g["结论"],
             "架构": by[g["编号"]]["结论"] if g["编号"] in by else None} for g in gs]
    miss = [r for r in rows if r["架构"] == "走不到"]
    undone = [r for r in rows if r["设计"] in ("超时", "出错") or r["架构"] in ("超时", "出错")]
    (out / "reach.json").write_text(json.dumps({"设计范围": sh.scope, "架构范围": sh2.scope, "探针": pr["结论"], "目标": rows,
                                                "经架构走不到": [r["说明"] for r in miss], "没查完": [r["说明"] for r in undone]}, ensure_ascii=False, indent=1))
    print(f"{time.time() - t0:.0f} 秒；设计走得到 {len(have)} 个；经架构走得到 {sum(1 for r in rows if r['架构'] == '走得到')}，走不到 {len(miss)}，没查完 {len(undone)}；结果在 {out / 'reach.json'}")
    if pr["结论"] == "走得到":
        print(f"  ! 这个检查是空的：有一步 {behave.STEP}.{behave.DO} 有值而 架.{ENTRY} 没有，说明抽象函数没有把 {behave.STEP}.{behave.DO} 钉在架构的入口上。")
    elif pr["结论"] != "走不到":
        print(f"  ! 探针没查完（{pr['结论']}）：不知道抽象函数有没有钉住 {behave.STEP}.{behave.DO}。")
    for u in sh.unknown: print(f"  没认出　{u}")
    for r in miss: print(f"  经架构走不到　{r['说明']}")
    for r in undone: print(f"  没查完　{r['说明']}（设计 {r['设计']}，架构 {r['架构']}）")
    return 0 if not miss and not undone and pr["结论"] == "走不到" else 1


if __name__ == "__main__":
    sys.exit(main())
