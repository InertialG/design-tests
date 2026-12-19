#!/usr/bin/env python3
"""逐个放宽设计模型，看两头：哪处改动没有规则拦得住，哪条规则没有改动碰得倒。

用法：loosen.py 设计.als [--out DIR] [--jobs N] [--timeout 秒] [--hand 手工改动.json] [--quick 秒 | --full] [--fresh] [--list]
                 [--no-scenes] [--scene-timeout 秒]
  --out    缺省 ./_loosen；里面有 放宽.json、结果库.json（解过的问题和结论，重跑时沿用）、基线/、每处改动一个子目录
  --hand   手工的改动（规则做不出来的那些）：和按规则的改动一样查，一样进 放宽.json 和页。格式见下
  --quick  每格先给这么多秒找反例，缺省 30；没出结果的，只把下结论用得着的格子查完（见「限时少说什么」）
  --full   不限时，每格都查完：要「哪些改动会破这条规则」的名单是全的时候用，要多花一倍以上的时间
  --fresh  不沿用 结果库.json
  --list   只列会做哪些改动、要解多少格，不求解
  --no-scenes      不重跑场景（见「场景」）
  --scene-timeout  每条场景的秒数上限，缺省 120

改动从哪来：
  甲、清单去掉一个成员　每个不带参数、返回 set、体是几个名字相加的 fun，逐个去掉一个成员；只有一个成员的换成 none。
  乙、先后里去掉一条　　每个返回 one 结果、体是「条件 => 结果 else … else 结果」的 fun，逐个去掉一条有条件的行（这条拒绝不再生效）。
  手、--hand 给的文件　　[{"说明": "上限多一件", "原文": "模型里正好出现一次的一段", "换成": "换成的一段", "只查": ["断言名", …]}, …]
      规则不改数、不改动作体；这些要人挑着改（alloy.md）。写进这个文件，结果就和别的改动列在一起。
      「只查」可以不写：写了就只拿这几条断言查这处改动（专为碰倒某条断言的改动用它，省掉其余的格子）；
      这样的改动不参加「没人拦的」那一头，列出的断言一条都没倒时报成没做成。
两头都看：
  - 一处改动之后所有 check 照样成立：模型里没有东西钉住它。这是发现，要么补一条规则，要么说明它为什么不用钉。
  - 一条 check 被所有改动碰过都不倒：它可能只是把动作里写死的东西又说了一遍，或者步数不够。这条要人另想一处改动（--hand）。
省时间的办法（都不改结论）：
  - 先把没改的模型查一遍（基线/）。基线就不成立的 check 不参加。每条的秒数用来估总时间、定每格的超时
    （没给 --timeout 时取 180 秒和基线 4 倍加 60 秒里大的；基线本身最多 1800 秒）。
  - 一格（一处改动 × 一条 check）要解的问题只由这几样决定：这条命令、它查的断言、它们和所有 fact / sig 用到的 fun / pred。
    改动没碰到这些的，和基线是同一个问题，沿用基线的结论，不再解。只被一条断言用到的清单改了，只重查那一条。
  - 解过的问题记在 结果库.json。模型改了一条断言再重跑，只有那条断言的格子要重解；改了动作或 fact，全部重解。
时间花在哪：几乎全在「改了也照样成立」的格子上（要把范围查完），出反例的格子几秒就出来。所以总时间约等于
  要解的格数 × 基线里那条 check 的秒数 ÷ 并行数；脚本在基线之后会打印这个估计。
限时少说什么：一处改动已经被拦住、一条规则也已经被碰倒之后，它们交叉的那一格如果限时内没出结果，就不再查，
  记成「略过」。两头的结论（没人拦的、没被碰倒的）不受影响；只是「哪些改动会破这条规则」的名单可能不全，页上会注明。
超时的记成「没查完」，不算拦住也不算没拦住。改了之后模型读不了的记成「改不成」。
场景：规则说的都是“不许发生什么”，只有放宽了什么的改动碰得倒它们。一处改动让一种答复、一个动作再也走不到了，
  哪条规则都不倒，只有场景看得见。所以所有 check 都拦不住的改动，再拿场景查一遍：
  - 场景是模型里手写的 run，加上按规则出的“每个动作 × 每种答复”（behave.py 的规则一；模型合固定写法才有）。
  - 先在没改的模型上各跑一遍。手写的 run 在这里就没有实例的，算失败（退出码 1）。
  - 没改时走得到的那些，原样跑在改过的模型上。目标只出一次，取自没改的模型：在改过的模型上重新出，
    去掉的那种答复就不在目标里了，正好漏掉“这个答复走不到了”。
  - 有场景变成走不到的，这处改动记成「只有场景拦住的」：答复或动作在不在有东西管，但没有规则说它是为了守住什么。
  限时内既没走到也没查完的记成没出结论，不算拦住。结论同样记进 结果库.json；只改断言时场景全部沿用。
输出：放宽.json
  {"改动": [{"编号", "规则", "说明", "拦住的": [断言名…], "没查完": […], "略过": […], "能改": 真假, "秒": {断言名: 秒},
            "场景拦住的": [走不到了的场景…], "场景没出结论": […]}],
   "断言": {断言名: [破得了它的改动的说明…]}, "没被碰倒的": [断言名…], "没人拦的": [规则和场景都拦不住的改动的说明…],
   "只有场景拦住的": {改动的说明: [走不到了的场景…]}, "场景": {"基线": {场景: 结论}, "限时秒"}（--no-scenes 时没有这两项）,
   "没查完的断言": [没见反例、但有格子没查完的…], "没查全的": {断言名: 略过了几处改动}, "不参加的": {断言名: 基线的结论},
   "基线": {断言名: {"结论", "秒"}}, "指纹": {断言名: 放宽时这条 check 要解的问题的指纹；render.py 用它认出放宽之后改过的规则},
   "格": {"总", "沿用", "解了", "略过"}, "限时秒": 每格先给的秒数（--full 时没有）, "用时秒"}"""
import argparse, hashlib, json, pathlib, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor, wait
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, behave

TOK = re.compile(r"[^\W\d]\w*")


def variants(text):
    """按规则做的改动：[(规则, 说明, 改过的全文)]。"""
    m_ = alloy_lib.mask_comments(text)
    results = behave.members(text, behave.RESULTS)
    out = []
    for m in re.finditer(rf"^fun\s+({behave.ID})\s*:\s*([^{{\n]*)\{{", m_, re.M):
        e = alloy_lib.body_end(m_, m.end() - 1)
        a, b, name, ret = m.end(), e - 1, m.group(1), " ".join(m.group(2).split())
        body = " ".join(m_[a:b].split())
        if ret.startswith("set ") and re.fullmatch(r"[\w.']+(\s*\+\s*[\w.']+)*", body):
            ms = [x.strip() for x in body.split("+")]
            for i, x in enumerate(ms):
                rest = ms[:i] + ms[i + 1:]
                out.append(("甲", f"清单「{name}」去掉 {x}", text[:a] + " " + (" + ".join(rest) if rest else "none") + " " + text[b:]))
    for m in re.finditer(rf"^fun\s+({behave.ID})\s*(?:\[[^\]]*\])?\s*:\s*one\s+{behave.RESULTS}\s*\{{", m_, re.M):
        e = alloy_lib.body_end(m_, m.end() - 1)
        a, b, name = m.end(), e - 1, m.group(1)
        rows = []
        for p in behave.split_top(behave.flat(m_[a:b]), "else"):
            k = behave.top_index(p, "=>")
            rows.append((p[:k].strip(), p[k + 2:].strip()) if k >= 0 else (None, p.strip()))
        if len(rows) < 2 or any(r not in results for _, r in rows) or any(c is None for c, _ in rows[:-1]): continue
        for i, (c, r) in enumerate(rows):
            if c is None: continue
            rest = rows[:i] + rows[i + 1:]
            if rest[-1][0] is not None: continue          # 没有“其余”那一行的函数，去掉一条就不是全函数了：不改
            new = " else ".join(f"{cc} => {rr}" if cc else rr for cc, rr in rest)
            out.append(("乙", f"「{name}」里去掉「{r}」这一条（这条拒绝不再生效）", text[:a] + "\n  " + new + "\n" + text[b:]))
    return out


def hand(text, path):
    """--hand 文件里的改动：[(规则, 说明, 改过的全文 或 None, 错误, 只查)]。"""
    try:
        items = json.loads(pathlib.Path(path).read_text())
        assert isinstance(items, list) and all(isinstance(h, dict) for h in items)
    except Exception as ex:
        sys.exit(f"--hand {path} 读不了（要一个 JSON 列表，每项有 说明、原文、换成）：{ex}")
    out = []
    for i, h in enumerate(items, 1):
        how, old, new = h.get("说明") or f"手工改动 {i}", h.get("原文") or "", h.get("换成") or ""
        n = text.count(old) if old else 0
        out.append(("手", how, text.replace(old, new) if n == 1 else None, None if n == 1 else f"「原文」在模型里出现 {n} 次，要正好一次", list(h.get("只查") or [])))
    return out


class Cut:
    """一份模型按段切开：fun / pred / assert 各段、各条命令、其余（sig、fact、open …）。用来算一条命令要解的问题的指纹。"""
    def __init__(self, text):
        m_ = alloy_lib.mask_comments(text)
        spans = [(a, b, "cmd", None) for a, b in alloy_lib.command_spans(text)]
        for m in re.finditer(rf"^(fun|pred|assert)\s+({behave.ID})", m_, re.M):
            k = m_.find("{", m.end())
            if k >= 0: spans.append((m.start(), alloy_lib.body_end(m_, k), m.group(1), m.group(2)))
        self.defs, self.asserts, self.cmds, root, at = {}, {}, [], [], 0
        for a, b, kind, name in sorted(spans):
            if a < at: continue                              # 落在前一段里面的：算前一段的
            root.append(m_[at:a]); at = b
            s = " ".join(m_[a:b].split())
            if kind == "cmd": self.cmds.append(s)
            elif kind == "assert": self.asserts[name] = self.asserts.get(name, "") + "\n" + s
            else: self.defs[name] = self.defs.get(name, "") + "\n" + s      # 同名的（重载）并在一起
        root.append(m_[at:])
        self.root = " ".join("".join(root).split())
        self.refs = {n: set(TOK.findall(s)) & set(self.defs) for n, s in self.defs.items()}
        self.whole = all(TOK.fullmatch(n) for n in self.defs)   # 有的名字不是一个完整的词（带了别的符号）：按词找引用会漏，这时一律当作都用到

    def close(self, words):
        seen, todo = set(), [w for w in set(words) if w in self.defs]
        while todo:
            n = todo.pop()
            if n not in seen:
                seen.add(n); todo += self.refs[n] - seen
        return seen

    def key(self, idx):
        """第 idx 条命令要解的问题的指纹。按名字找引用，只会多算不会少算：指纹相同，问题一定相同。"""
        cmd = self.cmds[idx]
        m = re.match(rf"check\s+({behave.ID})", cmd)
        a = self.asserts.get(m.group(1), "") if m else ""
        need = self.close(TOK.findall(self.root + " " + cmd + " " + a)) if self.whole else set(self.defs)
        return hashlib.sha1("\x00".join([self.root, cmd, a] + [n + self.defs[n] for n in sorted(need)]).encode()).hexdigest()


def scene_pass(design, text, free, out, store, remember, jobs, limit):
    """没人拦的改动拿场景再查一遍（文件头「场景」）。free 是那些改动（要有 编号、说明、全文、模型）。
    返回 {"基线": {场景: 结论}, "坏的": [基线就没有实例的手写 run], "改动": {编号: {"走不到了": […], "没出结论": […]}}}。"""
    runs = {f"run {c['名字']}": c for c in alloy_lib.commands(design) if c["类型"] == "run"}
    try:
        sh = behave.Shape(text)
        goals = {f"{g['动作']} × {g['结果'] or ('别的答复' if g.get('其余') else '不给答复')}": g for g in behave.goals(sh) if g["规则"] == "一"}
    except SystemExit:
        sh, goals = None, {}                                 # 不合固定写法（层的模型没有动作）：只有手写的 run

    def solve(model, mtext, d, names):
        cut = Cut(mtext)
        body = "\x00".join([cut.root] + [n + cut.defs[n] for n in sorted(cut.defs)])     # 断言不在里面：只改断言，场景沿用
        key = {n: "场景" + hashlib.sha1((body + "\x00" + (cut.cmds[runs[n]["序号"]] if n in runs else goals[n]["公式"] + sh.scope)).encode()).hexdigest() for n in names}
        res = {n: store[key[n]]["结论"] for n in names if key[n] in store}
        todo = [n for n in names if n not in res]
        word = {"有实例": "走得到", "没有": "走不到"}
        rs = [n for n in todo if n in runs]
        if rs:
            for n, r in zip(rs, alloy_lib.run_many(model, [runs[n] for n in rs], d / "run", jobs, limit)):
                res[n] = word.get(r["结论"], r["结论"]); remember(key[n], res[n], r["秒"])
        gs = [dict(goals[n], 名=n) for n in todo if n in goals]
        if gs:
            try:
                for g in behave.solve(sh, gs, d / "行为", jobs, limit, base=alloy_lib.strip_commands(mtext), quiet=True)[0]:
                    res[g["名"]] = g["结论"]; remember(key[g["名"]], g["结论"], g["秒"])
            except SystemExit as ex:
                for g in gs: res[g["名"]] = "出错"
        return res

    base = solve(design, text, out / "场景" / "基线", list(runs) + list(goals))
    ok = [n for n, r in base.items() if r == "走得到"]
    bad = [n for n in runs if base[n] == "走不到"]
    print(f"四、场景：{len(runs)} 条手写的 run" + (f"，{len(goals)} 个按规则出的“动作 × 答复”" if goals else "（模型没有固定写法的动作，没有按规则出的）")
          + f"；没改的模型上走得到 {len(ok)}。{len(free)} 处没人拦的改动各重跑这 {len(ok)} 条，每条最多 {limit} 秒", flush=True)
    for n, r in base.items():
        if n in bad: print(f"  ! {n}：没改的模型上就没有实例。手写的场景走不通，算失败", flush=True)
        elif r not in ("走得到", "走不到"): print(f"  ? {n}：没改的模型上{r}，不拿它当检查", flush=True)
    got = {}
    for v in free:
        r = solve(v["模型"], v["全文"], out / v["编号"] / "场景", ok)
        lost, unk = [n for n in ok if r[n] == "走不到"], [n for n in ok if r[n] not in ("走得到", "走不到")]
        got[v["编号"]] = {"走不到了": lost, "没出结论": unk}
        if lost: print(f"  场景拦住　{v['说明']} ← 走不到了：{'、'.join(lost)}", flush=True)
        if unk: print(f"  没出结论　{v['说明']}：{'、'.join(unk)}（{limit} 秒内既没走到也没查完）", flush=True)
    return {"基线": base, "坏的": bad, "改动": got}


def main():
    ap = argparse.ArgumentParser(description="放宽设计模型，看哪条规则拦得住")
    ap.add_argument("design"); ap.add_argument("--out", default="_loosen"); ap.add_argument("--hand")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--timeout", type=int); ap.add_argument("--quick", type=int, default=30); ap.add_argument("--full", action="store_true")
    ap.add_argument("--fresh", action="store_true"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--no-scenes", action="store_true"); ap.add_argument("--scene-timeout", type=int, default=120)
    a = ap.parse_args()
    if a.full or a.quick <= 0: a.quick = None
    text = pathlib.Path(a.design).read_text()
    vs = [{"规则": r, "说明": h, "全文": t, "错": None} for r, h, t in variants(text)]
    if a.hand: vs += [{"规则": r, "说明": h, "全文": t, "错": e, "只查": only} for r, h, t, e, only in hand(text, a.hand)]
    for i, v in enumerate(vs, 1): v.update(编号=f"改动{i:03d}", 拦住的=set(), 没查完=set(), 略过=set(), 能改=v["全文"] is not None, 秒={})
    checks = [c for c in alloy_lib.commands(a.design) if c["类型"] == "check"]
    for v in vs:
        miss = [n for n in v.get("只查") or [] if n not in {c["名字"] for c in checks}]
        if miss and v["能改"]: v["能改"] = False; v["错"] = "「只查」里的 " + "、".join(miss) + " 不是模型里的 check"
    cut0 = Cut(text)
    if len(cut0.cmds) <= max([c["序号"] for c in checks], default=-1): sys.exit("命令数对不上：脚本切出来的命令比 Alloy 列的少")
    key0 = {c["序号"]: cut0.key(c["序号"]) for c in checks}
    for v in vs:
        if v["能改"]: v["cut"] = Cut(v["全文"]); v["同"] = {c["序号"] for c in checks if len(v["cut"].cmds) == len(cut0.cmds) and v["cut"].key(c["序号"]) == key0[c["序号"]]}
    if a.list:
        want = lambda v: [c for c in checks if not v.get("只查") or c["名字"] in v["只查"]]
        for v in vs: print(f"{v['编号']} | {v['规则']} | {v['说明']}" + (f" | 要重查 {sum(1 for c in want(v) if c['序号'] not in v['同'])} 条" if v["能改"] else f" | 改不成：{v['错']}"))
        n = sum(1 for v in vs if v["能改"] for c in want(v) if c["序号"] not in v["同"])
        print(f"{len(vs)} 处改动，{len(checks)} 条 check，要解 {n} 格；另外 {sum(1 for v in vs if v['能改'] for c in want(v) if c['序号'] in v['同'])} 格和基线是同一个问题")
        return 0
    if not checks: sys.exit("模型里没有 check 命令：没有规则可查")
    if not vs: sys.exit("没有可放宽的地方：模型里没有清单（不带参数、返回 set、体是名字相加的 fun），没有先后函数，也没给 --hand")
    out = pathlib.Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    lib = out / "结果库.json"
    store = json.loads(lib.read_text()) if lib.exists() and not a.fresh else {}
    lock, t0 = threading.Lock(), time.time()
    count = {"沿用": 0, "解了": 0, "略过": 0}

    def solve(model, key, c, d, limit):
        """解一格：(结论, 秒)。解过的直接取。"""
        with lock: hit = store.get(key)
        if hit:
            with lock: count["沿用"] += 1
            return hit["结论"], hit["秒"]
        res = alloy_lib.run_one(model, c, d, limit)
        with lock:
            count["解了"] += 1
            if res["结论"] in ("成立", "出反例"):
                store[key] = {"结论": res["结论"], "秒": res["秒"]}; lib.write_text(json.dumps(store, ensure_ascii=False))
        return res["结论"], res["秒"]

    # 一、基线
    print(f"一、先查没改的模型：{len(checks)} 条 check，{a.jobs} 个并行", flush=True)
    with ThreadPoolExecutor(max(1, a.jobs)) as ex:
        got = list(ex.map(lambda c: solve(a.design, key0[c["序号"]], c, out / "基线", a.timeout or 1800), checks))
    base = {c["序号"]: {"结论": r, "秒": s} for c, (r, s) in zip(checks, got)}
    count.update(沿用=0, 解了=0)                              # 下面只数改动的格子，基线不算在里面
    out_of = {c["名字"]: base[c["序号"]]["结论"] for c in checks if base[c["序号"]]["结论"] != "成立"}
    ok = [c for c in checks if base[c["序号"]]["结论"] == "成立"]
    for n, r in out_of.items(): print(f"  ! {n}：基线就{'不成立（出反例）' if r == '出反例' else '没查完（' + r + '）'}，不参加放宽", flush=True)
    if not ok: sys.exit("基线里没有一条 check 成立：先把模型修好再放宽")
    names = list(dict.fromkeys(c["名字"] for c in ok))
    limit = {c["序号"]: a.timeout or max(180, 4 * base[c["序号"]]["秒"] + 60) for c in ok}

    # 二、每处改动写成一份模型，确认 Alloy 读得了
    def prep(v):
        if not v["能改"]: return
        d = out / v["编号"]; d.mkdir(exist_ok=True)
        v["模型"] = d / "模型.als"; v["模型"].write_text(v["全文"])
        try:
            got = [c for c in alloy_lib.commands(v["模型"]) if c["类型"] == "check"]
            if [(c["序号"], c["名字"]) for c in got] != [(c["序号"], c["名字"]) for c in checks]: raise SystemExit("改了之后命令对不上")
        except SystemExit as ex:
            v["能改"] = False; v["错"] = str(ex)[-400:]
    with ThreadPoolExecutor(max(1, a.jobs)) as ex: list(ex.map(prep, vs))
    cells = [(v, c) for v in vs if v["能改"] for c in ok if not v.get("只查") or c["名字"] in v["只查"]]
    same = [(v, c) for v, c in cells if c["序号"] in v["同"]]
    todo = sorted([(v, c) for v, c in cells if c["序号"] not in v["同"]], key=lambda vc: base[vc[1]["序号"]]["秒"])
    with lock: count["沿用"] += len(same)
    known = sum(1 for v, c in todo if v["cut"].key(c["序号"]) in store)
    est = sum(base[c["序号"]]["秒"] for v, c in todo if v["cut"].key(c["序号"]) not in store) / max(1, a.jobs)
    print(f"二、{len(vs)} 处改动，{len(ok)} 条 check，共 {len(cells)} 格：{len(same)} 格和基线是同一个问题，{known} 格以前解过，"
          f"要解 {len(todo) - known} 格；估计 {est / 60:.0f} 分钟上下（按基线每条的秒数算，出反例的更快）" + (f"；每格先给 {a.quick} 秒" if a.quick else ""), flush=True)
    tripped, done = set(), [0]

    def mark(v, c, r, s):
        with lock:
            n = c["名字"]; v["秒"][n] = s; done[0] += 1
            if r == "出反例":
                if n not in v["拦住的"]: print(f"  拦住　{v['说明']} ← {n}（{s} 秒）", flush=True)
                v["拦住的"].add(n); tripped.add(n)
            elif r == "略过": v["略过"].add(n); count["略过"] += 1
            elif r != "成立": v["没查完"].add(n)

    def first(vc):
        v, c = vc; lim = limit[c["序号"]]; q = min(lim, a.quick) if a.quick else lim
        r, s = solve(v["模型"], v["cut"].key(c["序号"]), c, out / v["编号"], q)
        if r == "超时" and q < lim: return vc                 # 留给第二遍
        mark(v, c, r, s)

    def second(vc):
        v, c = vc
        with lock: need = not v["拦住的"] or c["名字"] not in tripped
        if not need: return mark(v, c, "略过", None)
        mark(v, c, *solve(v["模型"], v["cut"].key(c["序号"]), c, out / v["编号"], limit[c["序号"]]))

    def run(fn, items, what):
        with ThreadPoolExecutor(max(1, a.jobs)) as ex:
            fs = {ex.submit(fn, x) for x in items}; res, n = [], len(fs)
            while fs:
                fin, fs = wait(fs, timeout=120)
                res += [f.result() for f in fin]
                if fs: print(f"  …{what}：还剩 {len(fs)}/{n} 格，已过 {(time.time() - t0) / 60:.0f} 分钟", flush=True)
            return res
    try:
        for v, c in same: mark(v, c, "成立", 0)
        later = [x for x in run(first, todo, "第一遍" if a.quick else "求解") if x]
        if later:
            print(f"三、{len(later)} 格在 {a.quick} 秒内没出结果：只查下结论用得着的", flush=True)
            run(second, later, "第二遍")
    except KeyboardInterrupt:
        alloy_lib._kill_all(); raise

    by = {n: [v["说明"] for v in vs if n in v["拦住的"]] for n in names}
    loose = [v for v in vs if v["能改"] and not v["拦住的"] and not v["没查完"] and not v["略过"] and not v.get("只查")]   # 哪条 check 都拦不住的
    sc = None
    if not a.no_scenes:
        def remember(key, r, sec):
            if r in ("走得到", "走不到"):
                with lock: store[key] = {"结论": r, "秒": sec}; lib.write_text(json.dumps(store, ensure_ascii=False))
        try:
            sc = scene_pass(a.design, text, loose, out, store, remember, a.jobs, a.scene_timeout)
        except KeyboardInterrupt:
            alloy_lib._kill_all(); raise
        for v in loose: v["场景拦住的"], v["场景没出结论"] = sc["改动"][v["编号"]]["走不到了"], sc["改动"][v["编号"]]["没出结论"]
    by_scene = {v["说明"]: v["场景拦住的"] for v in loose if v.get("场景拦住的")}
    free = [v["说明"] for v in loose if not v.get("场景拦住的")]
    flat = [v for v in vs if v["能改"] and v.get("只查") and not v["拦住的"] and not v["没查完"]]          # 专为碰倒某几条写的改动，一条都没倒
    open_ = {n: sum(1 for v in vs if n in v["没查完"]) for n in names}
    part = {n: k for n in names if (k := sum(1 for v in vs if n in v["略过"]))}
    never = [n for n in names if not by[n] and not open_[n] and n not in part]
    unsure = [n for n in names if not by[n] and (open_[n] or n in part)]
    rec = [{"编号": v["编号"], "规则": v["规则"], "说明": v["说明"], "拦住的": sorted(v["拦住的"], key=names.index), "没查完": sorted(v["没查完"], key=names.index),
            "略过": sorted(v["略过"], key=names.index), "能改": v["能改"], "秒": v["秒"], **({"错误": v["错"]} if v["错"] else {}), **({"只查": v["只查"]} if v.get("只查") else {}),
            **({"场景拦住的": v["场景拦住的"], "场景没出结论": v["场景没出结论"]} if "场景拦住的" in v else {})} for v in vs]
    count["总"] = len(cells)
    (out / "放宽.json").write_text(json.dumps({"改动": rec, "断言": by, "没被碰倒的": never, "没人拦的": free, **({"只有场景拦住的": by_scene, "场景": {"基线": sc["基线"], "限时秒": a.scene_timeout}} if sc else {}), "没查完的断言": unsure, "没查全的": part, "不参加的": out_of,
                                              "基线": {c["名字"]: base[c["序号"]] for c in checks}, "指纹": {c["名字"]: key0[c["序号"]] for c in checks}, "格": count, "限时秒": a.quick, "用时秒": round(time.time() - t0)}, ensure_ascii=False, indent=1))
    print(f"{time.time() - t0:.0f} 秒（{len(cells)} 格：沿用 {count['沿用']}，解了 {count['解了']}，略过 {count['略过']}）；结果在 {out / '放宽.json'}")
    print(f"规则{'和场景都' if sc else ''}拦不住的改动（{len(free)}）：" + ("" if free else "无") + ("" if sc else "　（没有重跑场景：让答复走不到了的改动也在里面）"))
    for x in free: print("  " + x)
    if sc:
        print(f"只有场景拦得住的改动（{len(by_scene)}）：" + ("没有规则说它是为了守住什么，只是有答复或动作走不到了" if by_scene else "无"))
        for x, lost in by_scene.items(): print(f"  {x} ← {'、'.join(lost)}")
    print(f"一处改动也碰不倒的规则（{len(never)}）：" + ("" if never else "无"))
    for x in never: print("  " + x)
    for n in unsure: print(f"  没查完　规则「{n}」没见反例，但有 {open_[n]} 格没查完：不能说它碰不倒")
    bad = [v for v in vs if not v["能改"] or v["没查完"]]
    for v in bad: print(f"  没做成　{v['说明']}：" + (f"改不成（{v['错']}）" if not v["能改"] else "没查完 " + "、".join(sorted(v["没查完"]))))
    for v in flat: print(f"  没做成　{v['说明']}：只查了 {'、'.join(v['只查'])}，一条都没倒")
    if part: print(f"  每格先限时 {a.quick} 秒：{len(part)} 条规则的「哪些改动会破它」可能不全（共略过 {count['略过']} 格）；要全的用 --full")
    return 0 if not bad and not flat and not out_of and not unsure and not (sc and sc["坏的"]) else 1


if __name__ == "__main__":
    sys.exit(main())
