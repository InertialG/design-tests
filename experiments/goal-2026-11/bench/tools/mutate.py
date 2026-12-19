#!/usr/bin/env python3
"""模型自己的检查有多硬（bench/README.md 指标 5）。

对一个模型自动埋错，每次埋一处，跑模型自己的全部 check 和 run，和没埋之前比：
  有 check 从“成立”变成“有反例”，或有 run 从“有解”变成“无解”（反过来也算），或者编译不过 = 抓到。
埋错的办法（每处一个变体）：
  cmp     比较号 >= ↔ >、<= ↔ <
  ovr     ++ 换成 +
  order   判定函数里相邻两条 “条件 => 回答 else” 对调先后
  frame   fact step 里去掉一行（这一样状态从此不受约束）
  lone    字段声明上的 lone 去掉
对照表里列的参数（会被尺子填值的 fun）不动；只埋第 1–4 段（第 5 段的分段注释或第一条命令之前），检查和场景不动。

用法：mutate.py 模型.als [--map 对照表.json] [--max N] [--secs 900] [--skip 命令,命令] [--out 结果.json]
没抓到的变体写进结果，可以再用 measure.py 量一遍，分成“真的偏离了”和“行为没变”。"""
import sys, os, re, json, argparse, tempfile, shutil, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import mask_comments, run_alloy


def drop_commands(text, names):
    """去掉名字在 names 里的 check / run（整条命令，可以跨行）。"""
    m_ = mask_comments(text)
    spans = []
    for m in re.finditer(r"^[ \t]*(?:check|run)\s+(\w+)", m_, re.M):
        if m.group(1) not in names:
            continue
        i, d = m.start(), 0
        while i < len(m_):
            c = m_[i]; d += (c == "{") - (c == "}")
            if c == "\n" and d == 0 and not re.match(r"[ \t]+(for|expect)\b", m_[i + 1:i + 40]): break
            i += 1
        spans.append((m.start(), min(i + 1, len(text))))
    for a_, b_ in reversed(spans):
        text = text[:a_] + text[b_:]
    return text


def mutants(text, skip_funs=()):
    m_ = mask_comments(text)
    out = []
    protected = []
    for f in skip_funs:
        mm = re.search(rf"\bfun\s+{re.escape(f)}\s*:\s*Int\s*\{{[^}}]*\}}", m_)
        if mm: protected.append((mm.start(), mm.end()))
    # 只在模型本身（第 1–4 段）埋：第 5、6 段是检查和场景，埋在那里是改了考题，不是改了系统。
    cut = re.search(r"^--\s*═+\s*5", text, re.M) or re.search(r"^[ \t]*(?:check|run)\b", m_, re.M)
    end = cut.start() if cut else len(m_)
    ok = lambda i: i < end and not any(a <= i < b for a, b in protected)
    for m in re.finditer(r">=|<=|(?<![=<>!-])>(?![=>])|(?<![=<>!-])<(?![=:<])", m_):
        if not ok(m.start()): continue
        rep = {">=": ">", "<=": "<", ">": ">=", "<": "<="}[m.group(0)]
        line = text.count("\n", 0, m.start()) + 1
        out.append(("cmp", line, text[:m.start()] + rep + text[m.end():]))
    for m in re.finditer(r"\+\+", m_):
        if not ok(m.start()): continue
        line = text.count("\n", 0, m.start()) + 1
        out.append(("ovr", line, text[:m.start()] + "+" + text[m.end():]))
    lines = text.split("\n"); mlines = m_.split("\n")
    arm = re.compile(r"^(\s*)(.+?)\s*=>\s*(\w+)\s+else\s*$")
    for i in range(len(mlines) - 1):
        a, b = arm.match(mlines[i]), arm.match(mlines[i + 1])
        if a and b and ok(sum(len(x) + 1 for x in mlines[:i])):
            nl = lines[:]
            nl[i], nl[i + 1] = lines[i + 1], lines[i]
            out.append(("order", i + 1, "\n".join(nl)))
    fm = re.search(r"\bfact\s+step\s*\{", m_)
    if fm:
        d = 0
        for j in range(fm.end() - 1, len(m_)):
            d += {"{": 1, "}": -1}.get(m_[j], 0)
            if d == 0: break
        l0, l1 = m_.count("\n", 0, fm.end()), m_.count("\n", 0, j)
        for i in range(l0, l1 + 1):
            if "'" in mlines[i] and "=" in mlines[i] and "always" not in mlines[i]:
                nl = lines[:]; nl[i] = ""
                out.append(("frame", i + 1, "\n".join(nl)))
    for m in re.finditer(r"\bvar\s+\w+\s*:\s*(lone)\s", m_):
        if not ok(m.start()): continue
        line = text.count("\n", 0, m.start()) + 1
        out.append(("lone", line, text[:m.start(1)] + "set" + text[m.end(1):]))
    return out


def outcomes(path, secs):
    work = tempfile.mkdtemp(prefix="bench_mut_")
    try:
        out = os.path.join(work, "out")
        try:
            run_alloy(path, out, secs)
        except RuntimeError as e:
            return None, str(e)
        r = json.load(open(os.path.join(out, "receipt.json"), encoding="utf-8"))
        res = {}
        for name, c in r["commands"].items():
            sol = c.get("solution") or []
            sat = any(s_.get("instances") for s_ in sol)
            res[name] = (c.get("type", "?"), sat)
        return res, None
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model"); ap.add_argument("--map"); ap.add_argument("--max", type=int, default=0)
    ap.add_argument("--secs", type=int, default=900); ap.add_argument("--out"); ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--kinds", help="逗号分隔，只埋这几种（cmp,ovr,order,frame,lone）")
    ap.add_argument("--skip", help="逗号分隔的命令名：太慢的命令不跑（结果里要写明去掉了哪些）")
    ap.add_argument("--dump", help="没抓到的变体写到这个目录，好再用 measure.py 量")
    a = ap.parse_args()
    text = open(a.model, encoding="utf-8").read()
    if a.skip:
        text = drop_commands(text, set(a.skip.split(",")))
    skip = []
    if a.map:
        mp = json.load(open(a.map, encoding="utf-8"))
        skip = [v["fun"] for v in mp.get("params", {}).values() if "fun" in v]
    ms = mutants(text, skip)
    if a.kinds:
        ms = [x for x in ms if x[0] in a.kinds.split(",")]
    if a.max and len(ms) > a.max:
        step = len(ms) / a.max
        ms = [ms[int(i * step)] for i in range(a.max)]
    work = tempfile.mkdtemp(prefix="bench_mutsrc_", dir=os.path.dirname(os.path.abspath(a.model)))
    try:
        base_p = os.path.join(work, "base.als"); open(base_p, "w", encoding="utf-8").write(text)
        base, err = outcomes(base_p, a.secs)
        if base is None:
            print("原模型跑不起来：" + err[:1500]); sys.exit(2)
        def go(k):
            kind, line, t = ms[k]
            p = os.path.join(work, f"m{k}.als"); open(p, "w", encoding="utf-8").write(t)
            res, err = outcomes(p, a.secs)
            if res is None:
                if "退出码 124" in err or "退出码 137" in err or "OutOfMemoryError" in err:
                    # 到时没跑完或内存不够：不知道抓没抓到，不算抓到（只是变慢的埋错不该给模型加分）
                    return {"kind": kind, "line": line, "caught": None, "by": "到时没跑完"}
                return {"kind": kind, "line": line, "caught": True, "by": "编译不过"}
            changed = [n for n in base if n in res and res[n][1] != base[n][1]]
            if not changed and a.dump:
                os.makedirs(a.dump, exist_ok=True)
                open(os.path.join(a.dump, f"{kind}_L{line}.als"), "w", encoding="utf-8").write(t)
            return {"kind": kind, "line": line, "caught": bool(changed), "by": changed[:5]}
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            rows = list(ex.map(go, range(len(ms))))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    done = [r for r in rows if r["caught"] is not None]
    n_c = sum(bool(r["caught"]) for r in done)
    by_kind = {}
    for r in done:
        k = by_kind.setdefault(r["kind"], [0, 0]); k[0] += bool(r["caught"]); k[1] += 1
    n_to = len(rows) - len(done)
    print(f"{os.path.basename(a.model)}：埋了 {len(rows)} 处，跑完 {len(done)} 处，模型自己的检查和 run 抓到 {n_c} 处（"
          + "，".join(f"{k} {c}/{t}" for k, (c, t) in by_kind.items()) + "）"
          + (f"；{n_to} 处到时没跑完，不计" if n_to else ""))
    for r in rows:
        if r["caught"] is None:
            print(f"  没跑完：{r['kind']} 第 {r['line']} 行")
        elif not r["caught"]:
            print(f"  没抓到：{r['kind']} 第 {r['line']} 行")
    if a.out:
        json.dump({"model": a.model, "skipped": a.skip, "rows": rows}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
