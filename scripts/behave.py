#!/usr/bin/env python3
"""从设计模型按规则生成“行为目标”，交给求解器；每个走得到的目标留下一个场景。render.py 用它出给人看的页，reach.py 用它查架构。

用法：behave.py 设计.als [--out DIR] [--jobs N] [--timeout 秒] [--list]
  --out   缺省 ./_behave；里面有 行为.als、每个目标的子目录、行为.json、场景.json
  --list  只列目标（编号 | 规则 | 说明 | 公式），不求解

约定（脚本只认这些；缺了就报错说缺哪一条，不猜）：
  one sig 这一步 { var 做: lone 动作, var 得: lone 结果, … }     动作、结果 是两个封闭清单（abstract sig + one sig 成员）
  pred 停                                                          这一步什么都不发生；目标之后一直 停，场景才短
  fact 每一步 { always ( 做甲 or 做乙 or … or 停 ) }
  fun 某某[…]: one 结果 { 条件 => 结果 else 条件 => 结果 else 结果 }   几条拒绝的先后写在一个函数里，由某个 做甲 直接调用
  run 出场景 {} for …                                              范围取自这条命令；没有就取模型里用得最多的范围，并说明
规则：
  一、每个动作 × 每种结果（外加“没有结果”）。走得到的，就是这个动作能给的答复。
      动作的谓词里（连同它用到的 pred / fun）提到的结果各一个目标；没提到的合成一个目标「得到的是没提到的某一种」，
      省得一个一个把范围查完。这个目标走得到是发现：这个动作没把「得」钉住。
  二、先后函数里每两条的条件同时成立、其余不成立，各一个。看谁先。
  三、先后函数用到的有名字的条件，体是“甲 or 乙 or …”时：每一种单独成立、走到每一条，各一个。看每种情形各得到什么。
认不出的（先后函数的写法不对、没被动作直接调用、条件里有量词拆不开）列在 行为.json 的「没认出」里，不当作没有。
输出：行为.json（{范围, 动作, 结果, 先后: […], 目标: […], 没认出: […]}），场景.json（{目标编号: instance.py 的通用轨迹}）。"""
import argparse, json, pathlib, re, sys, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, instance

STEP, DO, GOT, ACTIONS, RESULTS, STILL, SCENE, EVERY = "这一步", "做", "得", "动作", "结果", "停", "出场景", "每一步"
ID = r"[^\s\[\]{}():,.|=<>+\-&!#~^*@/\"]+"          # 一个名字（中文也算）


def split_top(s, word):
    """按括号外的关键词 word 切开。"""
    parts, d, last, i, n = [], 0, 0, 0, len(s)
    pat = re.compile(rf"(?<![\w']){re.escape(word)}(?![\w'])")
    while i < n:
        c = s[i]
        if c in "([{": d += 1
        elif c in ")]}": d -= 1
        elif d == 0:
            m = pat.match(s, i)
            if m:
                parts.append(s[last:i]); last = i = m.end(); continue
        i += 1
    parts.append(s[last:])
    return [p.strip() for p in parts]


def top_index(s, tok):
    d = 0
    for i, c in enumerate(s):
        if c in "([{": d += 1
        elif c in ")]}": d -= 1
        elif d == 0 and s.startswith(tok, i): return i
    return -1


def split_args(s):
    return [a for a in split_top_char(s, ",") if a] if s.strip() else []


def split_top_char(s, ch):
    parts, d, last = [], 0, 0
    for i, c in enumerate(s):
        if c in "([{": d += 1
        elif c in ")]}": d -= 1
        elif d == 0 and c == ch:
            parts.append(s[last:i].strip()); last = i + 1
    parts.append(s[last:].strip())
    return parts


def decls(text):
    """pred / fun：{名: {类, 形参, 返回, 体, 行, 注释}}。体是去了注释的原文。"""
    m_ = alloy_lib.mask_comments(text)
    L = text.splitlines()
    out = {}
    for m in re.finditer(rf"^(pred|fun)\s+({ID})\s*(?:\[([^\]]*)\])?([^{{\n]*)\{{", m_, re.M):
        e = alloy_lib.body_end(m_, m.end() - 1)
        formals = []
        for seg in split_args(m.group(3) or ""):
            formals += [x.strip() for x in seg.split(":")[0].split(",")] if ":" in seg else [seg.strip()]
        # 「a, b: T」被逗号切成 「a」「b: T」，上面两种情况都取到名字
        ln = m_.count("\n", 0, m.start())
        cm = re.search(r"(--)(.*)$", L[ln])                  # 只有 -- 的注释上页；// 是留给改模型的人的
        out[m.group(2)] = {"类": m.group(1), "形参": formals, "返回": " ".join(m.group(4).replace(":", " ").split()),
                           "体": m_[m.end():e - 1], "体原文": text[m.end():e - 1], "行": ln, "注释": cm.group(2).strip() if cm else ""}
    return out


def members(text, parent):
    """封闭清单的成员：one sig 甲, 乙 extends parent。"""
    m_ = alloy_lib.mask_comments(text)
    out = []
    for m in re.finditer(rf"\bone\s+sig\s+([^{{]+?)\s+extends\s+{re.escape(parent)}\b", m_):
        out += [x.strip() for x in m.group(1).split(",") if x.strip()]
    return out


def scope_of(text):
    """(范围, 来源说明)。"""
    s = alloy_lib.command_text(text, "run", SCENE)
    if s:
        m = re.match(rf"run\s+{SCENE}\s*\{{\s*\}}\s*(for\b.*)$", s)
        if m: return m.group(1), f"run {SCENE}"
    m_ = alloy_lib.mask_comments(text)
    tails = []
    for a, b in alloy_lib.command_spans(text):
        s = " ".join(m_[a:b].split())
        k = s.rfind("}")
        t = re.search(r"\bfor\b.*$", s[k + 1:] if k >= 0 else s)
        if t: tails.append(t.group(0))
    if not tails:
        sys.exit(f"模型里没有 run {SCENE} {{}} for …，也没有带范围的命令：不知道按多大的范围出场景")
    top = Counter(tails).most_common(1)[0][0]
    return top, f"模型里用得最多的范围（没有 run {SCENE} {{}} for …）"


def subst(text, formals, actuals):
    m = {f: (a if re.fullmatch(r"[\w.']+", a) else f"({a})") for f, a in zip(formals, actuals)}
    return re.sub(r"(?<![\w.'])([\w]+)(?![\w'])", lambda x: m.get(x.group(1), x.group(1)), text) if m else text


def calls(s, names):
    """s 里对这些名字的调用：[(名, 实参列表, 起, 止)]，按出现的先后。"""
    out = []
    for nm in sorted(names, key=len, reverse=True):
        for m in re.finditer(rf"(?<![\w'.]){re.escape(nm)}(?![\w'])", s):
            if any(a <= m.start() < b for _, _, a, b in out): continue
            end, av = m.end(), []
            k = end
            while k < len(s) and s[k] == " ": k += 1
            if k < len(s) and s[k] == "[":
                d, j = 0, k
                while j < len(s):
                    d += (s[j] == "[") - (s[j] == "]")
                    if d == 0: break
                    j += 1
                av, end = split_args(s[k + 1:j]), j + 1
            out.append((nm, av, m.start(), end))
    return sorted(out, key=lambda x: x[2])


def flat(s): return " ".join(s.split())


def let_end(s):
    """let 的绑定到哪里为止：括号外的第一个 |，或者第一个接在完整式子后面的 {（那是体的开头；紧跟在 = 或运算符后面的 { 是集合式）。"""
    d = 0
    for i, c in enumerate(s):
        if d == 0 and (c == "|" or (c == "{" and re.search(r"[\w')\]}]\s*$", s[:i]))): return i
        if c in "([{": d += 1
        elif c in ")]}": d -= 1
    return -1


def lets(body):
    """动作体里 let 甲 = …, 乙 = … 绑的名字（后面跟 | 和跟 { 的两种写法都认）：{名: 式子}。"""
    out = {}
    for m in re.finditer(r"(?<![\w'])let(?![\w'])", body):
        k = let_end(body[m.end():])
        if k < 0: continue
        for seg in split_top_char(body[m.end():m.end() + k], ","):
            j = top_index(seg, "=")
            if j > 0 and re.fullmatch(r"[\w']+", seg[:j].strip()): out[seg[:j].strip()] = seg[j + 1:].strip()
    return out


def bound(body):
    """动作体里量词绑的名字（代不进目标里的）。"""
    out = set()
    for m in re.finditer(r"(?<![\w'])(?:some|all|one|no|lone|sum)\s+((?:disj\s+)?[\w']+(?:\s*,\s*[\w']+)*)\s*:", body): out.update(x.strip() for x in m.group(1).replace("disj", "").split(","))
    for m in re.finditer(r"\{\s*([\w']+(?:\s*,\s*[\w']+)*)\s*:", body): out.update(x.strip() for x in m.group(1).split(","))
    return out


class Shape:
    """设计模型里脚本要用的东西；缺约定就退出并说缺什么。"""
    def __init__(self, text):
        self.text = text
        m_ = alloy_lib.mask_comments(text)
        self.decl = decls(text)
        miss = []
        rec = re.search(rf"\bone\s+sig\s+{STEP}\s*\{{", m_)
        body = m_[rec.end():alloy_lib.body_end(m_, rec.end() - 1) - 1] if rec else ""
        if not rec: miss.append(f"one sig {STEP}（每一步做了什么的记录）")
        if rec and not re.search(rf"\bvar\s+{DO}\s*:\s*lone\s+{ACTIONS}\b", body): miss.append(f"{STEP} 里的 var {DO}: lone {ACTIONS}")
        if rec and not re.search(rf"\bvar\s+{GOT}\s*:\s*lone\s+{RESULTS}\b", body): miss.append(f"{STEP} 里的 var {GOT}: lone {RESULTS}")
        self.actions, self.results = members(text, ACTIONS), members(text, RESULTS)
        if not self.actions: miss.append(f"封闭清单 {ACTIONS}（abstract sig {ACTIONS} {{}} 加 one sig 甲, 乙 extends {ACTIONS} {{}}）")
        if not self.results: miss.append(f"封闭清单 {RESULTS}（abstract sig {RESULTS} {{}} 加 one sig 甲, 乙 extends {RESULTS} {{}}）")
        if STILL not in self.decl: miss.append(f"pred {STILL}（这一步什么都不发生）")
        f = re.search(rf"^fact\s+{EVERY}\s*\{{", m_, re.M)
        self.entries = []
        if f:
            fb = m_[f.end():alloy_lib.body_end(m_, f.end() - 1) - 1]
            k = re.fullmatch(r"\s*always\s*\(\s*(.*?)\s*\)\s*", fb, re.S)
            if k: self.entries = [x.strip() for x in flat(k.group(1)).split(" or ")]
        if not self.entries: miss.append(f"fact {EVERY} {{ always ( 做甲 or 做乙 or … or {STILL} ) }}")
        if miss: sys.exit("这份模型不合约定，出不了行为表。缺：\n  " + "\n  ".join(miss))
        self.scope, self.scope_from = scope_of(text)
        self.unknown = []
        self.chains = self._chains()

    def _chains(self):
        """先后函数：返回值是 one 结果 的 fun，体是 条件 => 结果 else … 。"""
        out = []
        preds = [n for n, d in self.decl.items() if d["类"] == "pred"]
        acts = [e for e in self.entries if e != STILL and e in self.decl]
        for name, d in self.decl.items():
            if d["类"] != "fun" or d["返回"] != f"one {RESULTS}": continue
            rows, ok = [], True
            parts = split_top(flat(d["体"]), "else")
            for i, p in enumerate(parts):
                k = top_index(p, "=>")
                cond, res = (p[:k].strip(), p[k + 2:].strip()) if k >= 0 else (None, p.strip())
                if res not in self.results or (cond is None and i != len(parts) - 1): ok = False
                rows.append({"条件": cond, "结果": res})
            if not ok or len(rows) < 2:
                self.unknown.append(f"fun {name} 返回 one {RESULTS}，但体不是「条件 => 结果 else … else 结果」这种一条一条的写法：它的先后没有出表")
                continue
            callers, local = [], []
            for a in acts:
                body = flat(self.decl[a]["体"]); lt = lets(body); bd = bound(body)
                for nm, av, _, _ in calls(body, [name]):
                    if len(av) != len(d["形参"]): continue
                    for _ in range(6):          # let 绑的名字代成它的式子（可以一层套一层）
                        av = [subst(x, list(lt), list(lt.values())) for x in av]
                    left = sorted({w for x in av for w in re.findall(r"[\w']+", x) if w in bd or w in lt})
                    if left: local.append(f"{a} 里的 {'、'.join(left)}")
                    elif (a, av) not in callers: callers.append((a, av))
            if local:
                self.unknown.append(f"fun {name} 的实参用了动作体里量词绑的名字（{'；'.join(local)}），脚本代不进去：它的先后没有出表。把实参写成 {STEP} 的字段。")
            if not callers:
                if not local: self.unknown.append(f"fun {name} 没有被 fact {EVERY} 里的哪个动作直接调用（或实参个数对不上）：它的先后没有出表")
                continue
            for a, av in callers:
                conds = [subst(r["条件"], d["形参"], av) if r["条件"] else None for r in rows]
                c = {"名": name, "动作谓词": a, "注释": d["注释"], "行": [{"条件": r["条件"], "公式": f, "结果": r["结果"]} for r, f in zip(rows, conds)], "情形": []}
                # 规则三要的：条件里调用的有名字的谓词，体是 甲 or 乙 or …
                seen = set()
                for j, f in enumerate(conds):
                    if not f: continue
                    for nm, pav, s, e in calls(f, preds):
                        key = (nm, tuple(pav))
                        if key in seen: continue
                        seen.add(key)
                        pd = self.decl[nm]
                        if len(pav) != len(pd["形参"]): continue
                        body = pd["体"]
                        lines = [l.strip() for l in body.splitlines() if l.strip()]
                        if any(not l.startswith("or") or not re.match(r"or(?![\w'])", l) for l in lines[1:]): continue      # 多行的“且”，不是“或”
                        fb = flat(body)
                        ds = split_top(fb, "or")
                        if len(ds) < 2: continue
                        if top_index(fb, "|") >= 0:
                            self.unknown.append(f"pred {nm} 的体里有量词或 let，按 or 拆不开：它的几种情形没有出表")
                            continue
                        whole = flat(f[:s] + "§" + f[e:])
                        # 每种情形叫什么：是一个有名字的谓词就用它的名字；一行一种、行尾有注释就用注释；都没有才用原文
                        notes = [re.search(r"(--)(.*)$", o) for o, k in zip(pd["体原文"].splitlines(), body.splitlines()) if k.strip()]
                        notes = [x.group(2).strip() if x else "" for x in notes] if len(lines) == len(ds) else [""] * len(ds)
                        label = []
                        for x, nt in zip(ds, notes):
                            cs = calls(x, list(self.decl))
                            label.append(cs[0][0] if len(cs) == 1 and cs[0][2] == 0 and cs[0][3] == len(x) else nt or f"`{x}`")
                        c["情形"].append({"条件名": nm, "实参": pav, "原文": ds, "叫": label, "公式": [subst(x, pd["形参"], pav) for x in ds],
                                         "所在行": j, "整行": {"§": "正", "not §": "反"}.get(whole)})
                out.append(c)
        return out


def mentioned(sh, a):
    """动作 a 的谓词体里（连同它用到的 pred / fun 的体）提到的结果。找不到这个动作的谓词时返回 None。"""
    pred = next((e for e in sh.entries if e in sh.decl and re.search(rf"{STEP}\.{DO}'\s*=\s*{re.escape(a)}(?![\w'])", sh.decl[e]["体"])), None)
    if not pred: return None
    seen, todo, words = set(), [pred], set()
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.add(n); ws = set(re.findall(r"[^\W\d]\w*", sh.decl[n]["体"])); words |= ws; todo += [w for w in ws if w in sh.decl]
    return [r for r in sh.results if r in words]


def goals(sh):
    """[{编号, 规则, …说明字段, 公式}]。"""
    out = []
    def add(rule, f, **kw):
        out.append(dict({"编号": f"行为{len(out) + 1:03d}", "规则": rule, "公式": f}, **kw))
    for a in sh.actions:
        # 规则一：每个动作的每种结果。动作的谓词里没提到的结果不一个一个出（别的动作才给的结果，各要把范围查完），
        # 合成一个目标「得到的是它没提到的某种结果」：走不到，就是都走不到；走得到，是发现。
        ment = mentioned(sh, a)
        for r in (sh.results if ment is None else ment) + [None]:
            got = f"{STEP}.{GOT} = {r}" if r else f"no {STEP}.{GOT}"
            add("一", f"eventually ({STEP}.{DO} = {a} and {got} and always {STILL})", 动作=a, 结果=r)
        if ment is not None and len(ment) < len(sh.results):
            got = f"some {STEP}.{GOT}" + (f" and {STEP}.{GOT} not in ({' + '.join(ment)})" if ment else "")
            add("一", f"eventually ({STEP}.{DO} = {a} and {got} and always {STILL})", 动作=a, 结果=None, 其余=True)
    for ci, c in enumerate(sh.chains):
        rows = c["行"]; cond = [i for i, r in enumerate(rows) if r["公式"]]
        def taken(k):
            return [f"not ({rows[t]['公式']})" for t in cond if t < k] + ([f"({rows[k]['公式']})"] if rows[k]["公式"] else [])
        for x in range(len(cond)):
            for y in range(x + 1, len(cond)):
                i, j = cond[x], cond[y]
                fs = [c["动作谓词"]] + [f"({rows[t]['公式']})" if t in (i, j) else f"not ({rows[t]['公式']})" for t in cond]
                add("二", f"eventually ({' and '.join(fs)} and after always {STILL})", 先后=ci, 两条=[i, j])
        for si, s in enumerate(c["情形"]):
            for di, d in enumerate(s["公式"]):
                alone = [f"({d})"] + [f"not ({o})" for k, o in enumerate(s["公式"]) if k != di]
                for k in range(len(rows)):
                    if s["整行"] == "正" and k > s["所在行"]: continue          # 这个条件成立，就走不到它后面的行
                    if s["整行"] == "反" and k == s["所在行"]: continue         # 这一行要它不成立
                    fs = [c["动作谓词"]] + taken(k) + alone
                    add("三", f"eventually ({' and '.join(fs)} and after always {STILL})", 先后=ci, 情形=si, 第几种=di, 走到=k)
    return out


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text)
    return path


def solve(sh, gs, out, jobs=6, timeout=900, base=None, quiet=False):
    """把目标接在 base（缺省：去了命令的设计模型）后面求解。返回 (目标列表（加了 结论、秒）, {编号: 轨迹})。"""
    out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    model = out / "行为.als"
    head = (base if base is not None else alloy_lib.strip_commands(sh.text)) + "\n-- ───── 按规则生成的行为目标 ─────\n"
    line = lambda g: f"run {g['编号']} {{ {g['公式']} }} {sh.scope}\n"
    model.write_text(head + "".join(line(g) for g in gs))
    bad = {}
    try:
        cmds = {c["名字"]: c for c in alloy_lib.commands(model) if c["类型"] == "run"}
    except SystemExit as ex:
        # 有的目标 Alloy 读不了（多半是公式里留着动作体里的局部名字）。逐个试，读不了的记成出错，其余照跑：一条坏的不该让整页出不来。
        try:
            alloy_lib.commands(_write(out / "_试" / "底.als", head + f"run 底 {{}} {sh.scope}\n"))
        except SystemExit:
            raise ex                                         # 不是目标的问题：模型本身读不了
        def probe(g):
            try: alloy_lib.commands(_write(out / "_试" / f"{g['编号']}.als", head + line(g)))
            except SystemExit as e2: return str(e2)[-300:]
        with ThreadPoolExecutor(max(1, jobs)) as pool:
            bad = {g["编号"]: e for g, e in zip(gs, pool.map(probe, gs)) if e}
        model.write_text(head + "".join(line(g) for g in gs if g["编号"] not in bad))
        cmds = {c["名字"]: c for c in alloy_lib.commands(model) if c["类型"] == "run"}
        if not quiet: print(f"  ! {len(bad)} 个目标 Alloy 读不了，记成出错，其余照跑", flush=True)
    if not quiet: print(f"{len(gs)} 个行为目标，{jobs} 个并行，每个最多 {timeout} 秒", flush=True)
    ran = {r["命令"]: r for r in alloy_lib.run_many(model, [cmds[g["编号"]] for g in gs if g["编号"] not in bad], out, jobs, timeout)}
    word = {"有实例": "走得到", "没有": "走不到", "超时": "超时", "出错": "出错"}
    scs = {}
    for g in gs:
        r = ran.get(g["编号"]) or {"结论": "出错", "秒": 0, "实例": None, "错误": "这个目标 Alloy 读不了：" + bad[g["编号"]]}
        g["结论"], g["秒"] = word[r["结论"]], r["秒"]
        if r.get("错误"): g["错误"] = r["错误"]
        if r["实例"]: scs[g["编号"]] = instance.load(r["实例"])
    return gs, scs


def main():
    ap = argparse.ArgumentParser(description="从设计模型按规则生成行为目标并求解")
    ap.add_argument("design"); ap.add_argument("--out", default="_behave")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--timeout", type=int, default=900); ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    sh = Shape(pathlib.Path(a.design).read_text())
    gs = goals(sh)
    if a.list:
        for g in gs: print(g["编号"], "|", g["规则"], "|", {k: v for k, v in g.items() if k not in ("编号", "规则", "公式")}, "|", g["公式"])
        for u in sh.unknown: print("没认出：", u)
        return 0
    t0 = time.time()
    gs, scs = solve(sh, gs, a.out, a.jobs, a.timeout)
    out = pathlib.Path(a.out).resolve()
    (out / "行为.json").write_text(json.dumps({"范围": sh.scope, "范围出自": sh.scope_from, "动作": sh.actions, "结果": sh.results,
                                              "先后": sh.chains, "目标": gs, "没认出": sh.unknown}, ensure_ascii=False, indent=1))
    (out / "场景.json").write_text(json.dumps(scs, ensure_ascii=False))
    print(f"{time.time() - t0:.0f} 秒；" + "，".join(f"{k} {v}" for k, v in Counter(g["结论"] for g in gs).items()) + f"；结果在 {out / '行为.json'}")
    for g in gs:
        if g["结论"] in ("超时", "出错"): print(f"  {g['结论']}　{g['编号']}　{g['公式']}" + (f"\n    {g['错误']}" if g.get("错误") else ""))
    for u in sh.unknown: print("没认出：", u)
    return 0 if all(g["结论"] in ("走得到", "走不到") for g in gs) else 1


if __name__ == "__main__":
    sys.exit(main())
