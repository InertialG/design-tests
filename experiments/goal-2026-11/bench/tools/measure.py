#!/usr/bin/env python3
"""量一个模型的放宽和卡过头（bench/README.md 指标 1、2）。

做法：seqs.py 出的每条序列，把请求（连同存不进去）一步步钉进模型，上限按题填进去，问求解器：
  第一遍：走不走得通。走不通 = 卡过头。走得通，就把模型每一步的回答和查看结果拿出来，
          沿着模型选的回答在参照上重放：回答不在参照允许的集合里、或查看结果和参照不同 = 放宽。
  第二遍（--alt）：同一串请求，模型还有没有别的走法（回答或查看结果有一处不同）。有就同样去对。

用法：measure.py 题目录 模型.als 对照表.json [--seqs 序列.json] [--alt] [--secs 900] [--keep 目录]
结果：印一个总结，详细的写到 --keep 目录下的 result.json（不给就用临时目录，跑完删）。
求解器的跑法照运行环境的内存约定：choom、timeout 整组杀、单独的 java 临时目录。"""
import sys, os, re, json, argparse, subprocess, tempfile, shutil, time, importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seqs as seqgen

JAVA = os.environ.get("ALLOY_JAVA", "java")
ALLOY = os.environ.get("ALLOY_JAR", "alloy.jar")


# ───── 模型文本 ─────
def mask_comments(text):
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith(("--", "//"), i):
            j = text.find("\n", i); j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2); j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j])); i = j
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def strip_commands(text):
    m_ = mask_comments(text)
    spans = []
    for m in re.finditer(r"^[ \t]*(check|run)\b", m_, re.M):
        i, d = m.start(), 0
        while i < len(m_):
            c = m_[i]; d += (c == "{") - (c == "}")
            if c == "\n" and d == 0 and not re.match(r"[ \t]+(for|expect)\b", m_[i + 1:i + 40]): break
            i += 1
        spans.append((m.start(), min(i + 1, len(text))))
    for a, b in reversed(spans):
        text = text[:a] + text[b:]
    return text


def set_fun(text, name, value):
    """把 fun NAME: Int { … } 的函数体换成 value。找不到就报错（参数填不进去本身算不过）。"""
    m_ = mask_comments(text)
    m = re.search(rf"\bfun\s+{re.escape(name)}\s*:\s*Int\s*\{{", m_)
    if not m:
        raise ValueError(f"模型里没有 fun {name}: Int {{…}}，参数填不进去")
    i = m.end() - 1; d = 0
    for j in range(i, len(m_)):
        d += {"{": 1, "}": -1}.get(m_[j], 0)
        if d == 0: break
    return text[:i] + "{ " + str(value) + " }" + text[j + 1:]


# ───── 生成 ─────
def atom(v):
    return v  # 题里的人、书名就是 one sig 名


def req_formula(mp, req):
    kind, args, fail = req
    r = mp["requests"][kind]
    sig = r["sig"]
    parts = [f"one {sig}", f"no ({mp['all_requests']} - {sig})"]
    for k, v in args:
        f = r["args"][k]
        parts.append(f"{sig}.{f} = {v if isinstance(v, int) else mp.get('atoms', {}).get(v, v)}")
    if "fault" in mp:
        parts.append(re.sub(r"\bq\b", sig, mp["fault"]["yes"]) if fail else mp["fault"]["no"])
    elif fail:
        raise ValueError("题里有存不进去，对照表没有 fault")
    return " and ".join(parts)


def seq_formula(mp, seq):
    body = [mp["init"]]
    for i, (req, _) in enumerate(seq):
        body.append("after " * i + "(" + req_formula(mp, req) + ")")
    body.append("after " * len(seq) + f"(always no {mp['all_requests']})")
    return "\n  ".join(body)


def build(model_text, case, mp, seqs, alts=None):
    """alts: {序列号: [已经拿到的走法…]}，第二遍用：要求和这些走法都有一处不同。"""
    t = strip_commands(model_text)
    for k, v in case["params"].items():
        t = set_fun(t, mp["params"][k]["fun"], v)
    dom = case["domain"]
    out = [t, "\n-- ═════ bench 加的 ═════"]
    for kind, sig in mp["types"].items():
        names = dom[kind]
        out.append(f"one sig {', '.join(names)} extends {sig} {{}}")
    if "admin" in mp:
        adm = dom.get("管理员", [])
        out.append(f"fact admins_ {{ always ({mp['admin']}) = {' + '.join(adm) if adm else 'none'} }}")
    qi = case.get("query_ints")
    if qi:
        # 查看的整数列只在这个范围里取：查看在每一步都要算，按全部整数（6 位就是 64 个）展开太贵（会议室上 10 倍）。
        # 范围外的行看不到，所以范围要盖住参照里会出现的全部取值，再宽一格。
        out.insert(1, f"fun QInt_: set Int {{ {' + '.join(str(i) for i in range(qi[0], qi[1] + 1))} }}")
        for q in mp["queries"].values():
            if re.fullmatch(r"\w+", q["expr"].strip()):
                out[0] = bound_fun_ints(out[0], q["expr"].strip())
    qparts = query_parts(mp, "QInt_" if qi else None)
    # 一元的 decl 写成 `Person` 时 Alloy 当成 one（正好一个）：查看可能是空的，要写成 set
    qd = ", ".join(f"var {n}: {d if ('->' in d or re.match(r'\s*(set|one|lone|some)\b', d)) else 'set ' + d}"
                   for n, d, _ in qparts)
    out.append(f"one sig Obs_ {{ var ans_: set {mp['reply_sig']}, {qd} }}")
    rep = " or ".join(
        f"(some q: {r['sig']} | x in {r['reply']})" for r in mp["requests"].values() if r.get("reply"))
    qs = " and ".join(f"Obs_.{n} = ({e})" for n, _, e in qparts)
    out.append(f"fact obs_ {{ always (Obs_.ans_ = {{ x: {mp['reply_sig']} | {rep} }} and {qs}) }}")
    scope_types = ", ".join(f"exactly {len(dom[k])} {s}" for k, s in mp["types"].items())
    for n, seq in enumerate(seqs):
        f = seq_formula(mp, seq)
        extra = ""
        if alts is not None:
            got = alts.get(n)
            if not got:
                continue
            extra = "".join(f"\n  and not ({same_as(mp, e)})" for e in got)
        out.append(f"pred s{n}_ {{\n  {f}{extra}\n}}")
        # 这条序列里新写出几条记录（case.json 的 creates 列出哪些回答会新写一条）：空位要够，不然走不通会被误记成卡过头
        sc = mp["scope"]
        made = sum(1 for _, r in seq if r in case.get("creates", []))
        if str(sc).isdigit() and made + 1 > int(sc):
            sc = str(made + 1)
        out.append(f"run s{n}_ {{ s{n}_ }} for {sc} but {scope_types}, {case['int_bits']} Int, {len(seq) + 1} steps")
    return "\n".join(out) + "\n"


def bound_fun_ints(text, name):
    """把 fun NAME 函数体里声明成 Int 的变量（x: Int）改成 QInt_。找不到这个 fun 就不动。"""
    m_ = mask_comments(text)
    m = re.search(rf"\bfun\s+{re.escape(name)}\s*:[^{{]*\{{", m_)
    if not m:
        return text
    i = m.end() - 1; d = 0
    for j in range(i, len(m_)):
        d += {"{": 1, "}": -1}.get(m_[j], 0)
        if d == 0: break
    body = re.sub(r"(\w\s*:\s*)Int\b", r"\1QInt_", text[i:j + 1])
    return text[:i] + body + text[j + 1:]


def query_parts(mp, qint=None):
    """每个查看在 Obs_ 上的字段：[(字段名, 声明, 式子)]。四元以上的按前两列拆成几个三元的投影
    （Alloy 表示不了带 Obs_ 的五元关系）；前两列在这一刻必须能唯一确定一行，会议室的（房间、开始）就是。"""
    out = []
    for i, q in enumerate(mp["queries"].values()):
        if qint:   # 查看直接写成式子的，式子里声明成 Int 的变量也只在范围里取
            q = dict(q, expr=re.sub(r"(\w\s*:\s*)Int\b", rf"\1{qint}", q["expr"]))
        cols = [c.strip() for c in q["decl"].split("->")]
        if len(cols) < 4:
            out.append((f"q{i}_", q["decl"], q["expr"]))
            continue
        vs = [f"x{k}" for k in range(len(cols))]
        dc = [qint if (qint and c == "Int") else c for c in cols]
        if "rows" in q:
            # 宽的查看写成“哪些行 + 每列一个式子（用 r 指这一行）”：不用拼出整张多元关系（六元的 Kodkod 装不下）
            ce = [re.sub(r"\br\b", "r_", c) for c in q["cols"]]
            for j in range(2, len(cols)):
                keep = [0, 1, j]
                bound = ", ".join(f"{vs[k]}: {dc[k]}" for k in keep)
                eqs = " and ".join(f"{vs[k]} = ({ce[k]})" for k in keep)
                out.append((f"q{i}_{j}_", f"{cols[0]} -> {cols[1]} -> {cols[j]}",
                            f"{{ {bound} | some r_: ({q['rows']}) | {eqs} }}"))
            continue
        for j in range(2, len(cols)):
            keep = [0, 1, j]
            bound = ", ".join(f"{vs[k]}: {dc[k]}" for k in keep)
            other = [k for k in range(len(cols)) if k not in keep]
            some = ("some " + ", ".join(f"{vs[k]}: {dc[k]}" for k in other) + " | ") if other else ""
            out.append((f"q{i}_{j}_", f"{cols[0]} -> {cols[1]} -> {cols[j]}",
                        f"{{ {bound} | {some}{'->'.join(vs)} in ({q['expr']}) }}"))
    return out


def alloy_set(vals, arity=1):
    return "->".join(["none"] * arity) if not vals else " + ".join(vals)


def same_as(mp, ex):
    """“和这条走法每一刻都一样”的式子。ex: [{'ans': [...], 'q': [...]}, …] 是解析出来的原子名。"""
    parts = []
    ar = [q["decl"].count("->") + 1 for q in mp["queries"].values()]
    for i, st in enumerate(ex):
        c = [f"Obs_.ans_ = {alloy_set(st['ans'])}"]
        for j, v in enumerate(st["q"]):
            if isinstance(v, int):
                c.append(f"Obs_.q{j}_ = {v}")
            else:
                c.append(f"Obs_.q{j}_ = {alloy_set(['->'.join(t) for t in v], ar[j])}")
        parts.append("after " * i + "(" + " and ".join(c) + ")")
    return " and ".join(parts)


# ───── 跑 ─────
PEAK_KB = []   # 每次 run_alloy 的 java 峰值内存（KB），指标 7


def run_alloy(path, outdir, secs):
    jt = tempfile.mkdtemp(prefix="_jt.", dir=os.path.dirname(path))
    rss = os.path.join(jt, "rss")
    cmd = ["/usr/bin/time", "-f", "%M", "-o", rss, "choom", "-n", "1000", "--", "timeout", "-k", "10", str(secs), JAVA, f"-Xmx{os.environ.get('BENCH_XMX', '1200m')}",
           f"-Djava.io.tmpdir={jt}", "-jar", ALLOY, "exec", "-f", "-t", "text", "-o", outdir, path]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    subprocess.run(["pkill", "-KILL", "-u", str(os.getuid()), "-f", f"-Djava.io.tmpdir={jt}"], capture_output=True)
    try:
        PEAK_KB.append(int(open(rss).read().split()[-1]))
    except Exception:
        pass
    shutil.rmtree(jt, ignore_errors=True)
    if p.returncode != 0:
        raise RuntimeError(f"alloy 退出码 {p.returncode}（124 = 到时被杀）\n{p.stdout[-3000:]}\n{p.stderr[-3000:]}")
    return time.time() - t0, p.stdout


def _strip(a):
    return re.sub(r"\$\d+$", "", a)


def parse_instance(states, nq):
    """receipt.json 里一个实例的各刻 → 每一刻 {'ans': [回答原子名], 'q': [查看的值]}。原子名去掉 $0。"""
    res = []
    for st in states:
        obs = next(v for k, v in st["values"].items() if _strip(k) == "Obs_")
        ans = [_strip(t[0]) for t in obs.get("ans_", [])]
        qs = []
        for j in range(nq):
            if f"q{j}_" in obs or not any(k.startswith(f"q{j}_") for k in obs):
                qs.append([tuple(_strip(x) for x in t) for t in obs.get(f"q{j}_", [])])
                continue
            parts = sorted((int(k.split("_")[1]), v) for k, v in obs.items() if k.startswith(f"q{j}_") and k.count("_") == 2)
            rows = {}
            for col, ts in parts:
                for t in ts:
                    rows.setdefault((_strip(t[0]), _strip(t[1])), {}).setdefault(col, []).append(_strip(t[2]))
            ncol = max(c for c, _ in parts) if parts else 1
            full = []
            for key, cs in rows.items():
                import itertools as _it
                for combo in _it.product(*[cs.get(c, []) for c in range(2, ncol + 1)]):
                    full.append(key + combo)
            qs.append(full)
        res.append({"ans": ans, "q": qs})
    return res


def solutions(outdir):
    """{命令名: 实例的各刻，或 None（无解）}，以及每条命令的毫秒数。"""
    r = json.load(open(os.path.join(outdir, "receipt.json"), encoding="utf-8"))
    found, ms = {}, {}
    for name, c in r["commands"].items():
        sol = c.get("solution") or []
        inst = [i for s_ in sol for i in (s_.get("instances") or [])]
        found[name] = inst if inst else None
        ms[name] = sum(s_.get("duration", 0) for s_ in sol)
    return found, ms


# ───── 对 ─────
def _val(x):
    return int(x) if re.fullmatch(r"-?\d+", x) else x


def to_ref_obs(mp, ex_state, dom):
    """把模型这一刻的查看结果换成参照的写法：一元的是排好的列表，多元的是排好的元组列表，Int 是数。
    原子名按对照表 atoms 反查回题里的名字。"""
    back = {v: k for k, v in mp.get("atoms", {}).items()}
    out = {}
    for j, (qname, q) in enumerate(mp["queries"].items()):
        v = [tuple(_val(back.get(x, x)) for x in t) for t in ex_state["q"][j]]
        decl = q["decl"]
        if re.fullmatch(r"\s*one\s+Int\s*", decl):
            out[qname] = v[0][0] if v else None
        elif "->" not in decl:
            out[qname] = sorted(t[0] for t in v)
        else:
            out[qname] = sorted(v)
    return out


def norm_ref_obs(o):
    """参照的查看结果也压成同样的写法（图书角的 在借 是 {人: [书]}）。"""
    out = {}
    for k, v in o.items():
        if isinstance(v, dict):
            out[k] = sorted((p, b) for p, bs in v.items() for b in bs)
        elif isinstance(v, list):
            out[k] = sorted(tuple(x) if isinstance(x, (list, tuple)) else x for x in v)
        else:
            out[k] = v
    return out


def compare(ref, mp, seq, ex, dom):
    """沿着模型选的回答在参照上走。返回第一处不同（字符串）或 None。"""
    rmap = mp["replies"]
    st = ref.initial()
    for i, (req, _) in enumerate(seq):
        mo = to_ref_obs(mp, ex[i], dom)
        ro = norm_ref_obs(ref.observe(st))
        if mo != ro:
            return f"第 {i} 步之前查看不同：模型 {mo}，参照 {ro}"
        alts = ref.step(st, req)
        ans = ex[i]["ans"]
        if len(ans) > 1:
            return f"第 {i} 步 {fmt(req)}：模型同时给了几个回答 {ans}"
        mine = rmap.get(ans[0], f"?{ans[0]}") if ans else None
        allowed = {r: n for r, n in alts}
        if mine not in allowed:
            return f"第 {i} 步 {fmt(req)}：模型答 {mine}，参照只认 {list(allowed)}"
        st = allowed[mine]
    mo, ro = to_ref_obs(mp, ex[len(seq)], dom), norm_ref_obs(ref.observe(st))
    if mo != ro:
        return f"走完之后查看不同：模型 {mo}，参照 {ro}"
    return None


def fmt(req):
    kind, args, fail = req
    return kind + "(" + ",".join(str(v) for _, v in args) + ")" + ("[存不进去]" if fail else "")


def history(seq, upto):
    return " → ".join(f"{fmt(q)}" for q, _ in seq[:upto + 1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("model"); ap.add_argument("map")
    ap.add_argument("--seqs"); ap.add_argument("--alt", action="store_true")
    ap.add_argument("--secs", type=int, default=900); ap.add_argument("--keep")
    ap.add_argument("--only", type=int, help="只跑前 N 条（试跑用）")
    ap.add_argument("--batch", type=int, default=6, help="每个 java 跑几条序列")
    ap.add_argument("--jobs", type=int, default=2, help="同时跑几个 java（每个 -Xmx1200m，环境变量 BENCH_XMX 可改）")
    a = ap.parse_args()
    case, ref = seqgen.load(a.case)
    refmod = sys.modules[type(ref).__module__]
    mp = json.load(open(a.map, encoding="utf-8"))
    if a.seqs:
        raw = json.load(open(a.seqs, encoding="utf-8"))
        seqs = [[((q[0], tuple(tuple(x) for x in q[1]), q[2]), r) for q, r in p] for p in raw]
    else:
        seqs = seqgen.generate(case, ref)[0]
    if a.only: seqs = seqs[:a.only]
    work = a.keep or tempfile.mkdtemp(prefix="bench_")
    os.makedirs(work, exist_ok=True)
    text = open(a.model, encoding="utf-8").read()
    nq = len(mp["queries"])
    dom = case["domain"]
    report = {"model": a.model, "seqs": len(seqs), "tight": [], "loose": [], "passes": []}

    unknown = set()                  # 到时没跑完的序列：不算卡过头，也不算放宽，单列

    def one_pass(label, alts):
        """把序列切成每份 --batch 条的小文件，--jobs 个 java 同时跑。一份到时只丢这一份（记成没跑完），不连累别的。"""
        import concurrent.futures as cf
        idx = [n for n in range(len(seqs)) if alts is None or n in alts]
        chunks = [idx[i:i + a.batch] for i in range(0, len(idx), a.batch)]
        def go(ci):
            sub = [seqs[n] for n in chunks[ci]]
            sub_alts = None if alts is None else {j: alts[n] for j, n in enumerate(chunks[ci])}
            als = os.path.join(work, f"{label}_{ci}.als")
            open(als, "w", encoding="utf-8").write(build(text, case, mp, sub, sub_alts))
            out = os.path.join(work, f"_out_{label}_{ci}")
            shutil.rmtree(out, ignore_errors=True)
            try:
                secs, _ = run_alloy(als, out, a.secs)
            except RuntimeError as e:
                if not any(s in str(e) for s in ("退出码 124", "退出码 137", "OutOfMemoryError")):
                    raise
                return ci, None, {}
            f, ms = solutions(out)
            return ci, {f"s{chunks[ci][int(k[1:-1])]}_": v for k, v in f.items()}, ms
        t0 = time.time()
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            res = list(ex.map(go, range(len(chunks))))
        sols, ms = {}, {}
        lost = []
        for ci, f, m in res:
            if f is None:
                lost += chunks[ci]
                continue
            sols.update(f); ms.update(m)
        unknown.update(lost)
        report["passes"].append({"pass": label, "seconds": round(time.time() - t0, 1), "commands": len(sols),
                                  "slowest_ms": max(ms.values()) if ms else 0, "timed_out": lost})
        return sols

    sols = one_pass("p1", None)
    execs = {}                      # 序列号 → 模型的各种走法
    for n, seq in enumerate(seqs):
        f = sols.get(f"s{n}_")
        if n in unknown:
            continue
        if f is None:
            report["tight"].append({"seq": n, "requests": history(seq, len(seq) - 1)})
            continue
        execs[n] = [parse_instance(f, nq)]
    if a.alt:
        pending = dict(execs)
        for rnd in range(2):
            sols = one_pass(f"alt{rnd}", pending)
            more = {}
            for n in pending:
                f = sols.get(f"s{n}_")
                if f is not None:
                    execs[n].append(parse_instance(f, nq)); more[n] = execs[n]
            report["passes"][-1]["other_executions"] = len(more)
            pending = more
            if not pending:
                break
    # 放宽：每一组解释各对一遍，取不同最少的那组（原文没说死、但要前后一致的地方，见参照的 INTERPS）
    interps = list(refmod.all_interps()) if hasattr(refmod, "all_interps") else [None]
    scored = []
    for it in interps:
        r = refmod.Ref(case["params"], it) if it is not None else ref
        if hasattr(r, "with_domain"):
            r.with_domain(dom)
        loose = []
        for n, exs in execs.items():
            for k, ex in enumerate(exs):
                diff = compare(r, mp, seqs[n], ex, dom)
                if diff:
                    loose.append({"seq": n, "requests": history(seqs[n], len(seqs[n]) - 1),
                                  "diff": ("（另一种走法）" if k else "") + diff})
        scored.append((it, loose))
    fewest = min(len(l) for _, l in scored)
    tied = [it for it, l in scored if len(l) == fewest]
    best = next((it, l) for it, l in scored if len(l) == fewest)
    # 不同最少的解释不止一组时：哪些开关两种取值都对得上 = 序列没分出模型选了哪种，该补一条走到它的 extra 序列
    report["interps_tied"] = len(tied)
    report["untested_switches"] = sorted({k for k in (tied[0] or {}) if len({str(t_[k]) for t_ in tied}) > 1})
    report["peak_mb"] = round(max(PEAK_KB) / 1024) if PEAK_KB else None
    report["unknown"] = sorted(unknown)
    report["interp"] = best[0]
    report["loose"] = best[1]
    json.dump(report, open(os.path.join(work, "result.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{os.path.basename(a.model)}：序列 {len(seqs)} 条；卡过头 {len(report['tight'])} 条；放宽 {len(report['loose'])} 条；"
          + (f"按解释 {report['interp']}；" if report.get("interp") else "")
          + (f"序列没分出来的开关 {report['untested_switches']}；" if report.get("untested_switches") else "")
          + (f"到时没跑完 {len(unknown)} 条；" if unknown else "")
          + (f"峰值内存 {report['peak_mb']} MB；" if report.get("peak_mb") else "")
          + "；".join(f"{p['pass']} {p['seconds']} 秒" + (f"（别的走法 {p['other_executions']} 条）" if "other_executions" in p else "")
                     for p in report["passes"]))
    for k in ("tight", "loose"):
        for r in report[k][:3]:
            print(f"  {'卡过头' if k == 'tight' else '放宽'} #{r['seq']}：{r.get('diff', '')}\n      {r['requests']}")
    if not a.keep:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
