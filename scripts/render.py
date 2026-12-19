#!/usr/bin/env python3
"""把一份设计模型渲染成给人看的一页：有什么、能做什么各得到什么、一直成立的，每一行都配一个求解器给出的场景。

用法：
  render.py 设计.als [--out DIR] [--loosen 放宽.json] [--talk 讨论的文字.md] [--no-look] [--jobs N] [--timeout 秒]
      出整页（要调求解器）。DIR 缺省 ./_render；里面有 渲染.md、行为/（按规则生成的目标）、命令/（模型自己的命令）。
      页里的内容按这个次序来：
        有什么     每个 sig：封闭（只有列出的成员）、开放（还可以有别的）、单个；成员；字段。清单（不带参数、体是几个名字相加的 fun）。数（返回 Int 的 fun）。
        能做什么   每个动作一节：它能给的每种答复（behave.py 规则一）、几条同时成立时谁先（规则二）、一个条件的每种情形各得到什么（规则三）。
        一直成立的 每条 assert、它旁边的注释原文、查的结果；给了 --loosen 时，还有哪些改动会破它。
        另外的场景 模型里手写的 run（规则出不了的，由写模型的人补在模型里；这里照样出成表）。
        值得看的   look.py 算的：谁能改什么、每个值的来路和出路、动作的前提、动作里的例外、讨论里找不到的名字（给了 --talk 才有这一条）。
                   每条带着模型里的注释或“没有注释”。--no-look 不出这一节（省一两分钟的求解）。
        没做到的   脚本认不出、没查完的，一条一条列出来：超时不算“没有”，认不出不算“没问题”。
        场景       每个场景一张表，一步一行；表下面是场景里出现的东西各自的固定属性。
  render.py MODEL.als --outline      只按语法出目录，不调求解器（架构模型、或还跑不起来的模型用这个）。
  render.py MODEL.als --item 名字    这一项的源文本和紧挨在它上面的注释。名字可以是 sig、字段所在的 sig、fun、pred、fact、assert、命令名。
不改写措辞：名字、注释都照模型原文。场景里的原子按出现的先后重新编号（人0 是第一个出场的人），排了序的 sig（util/ordering）保留原来的序号。
约定：一行「-- 【脚手架】」到下一行「-- 【内容】」之间的东西是为求解器写的辅助，目录里折叠成一行计数（--item 仍可看）。行为表另有约定，见 behave.py。"""
import argparse, json, pathlib, re, sys
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, behave, instance, look

DECL = re.compile(r"^((?:(?:abstract|one|lone|some|var|private)\s+)*)(sig|fun|pred|fact|assert|enum)\b", re.M)
STEP, DO, GOT = behave.STEP, behave.DO, behave.GOT


def line_of(text, pos):
    return text.count("\n", 0, pos)


def comment(line):
    """一行里 -- 之后的注释原文（没有是空串）。// 的注释不取：那是留给改模型的人的，不上页。"""
    m = re.search(r"--|//", line)
    return line[m.end():].strip() if m and m.group(0) == "--" else ""


def parse(text):
    m_ = alloy_lib.mask_comments(text)
    L = text.splitlines()
    items = []
    for m in DECL.finditer(m_):
        kind, mods = m.group(2), m.group(1).split()
        b = m_.find("{", m.end())
        if b < 0: continue
        e = alloy_lib.body_end(m_, b)
        head = " ".join(m_[m.end():b].split())
        it = {"类": kind, "修饰": mods, "头": head, "体": m_[b + 1:e - 1], "起": line_of(text, m.start()), "止": line_of(text, e - 1)}
        if kind == "sig":
            mm = re.match(r"(.*?)(?:\s+(extends|in)\s+(.+))?$", head)
            it["名"] = [x.strip() for x in mm.group(1).split(",")]
            it["父"] = mm.group(3).strip() if mm.group(3) else None
            it["字段"] = fields(it["体"])
        else:
            nm = re.match(r"([^\s\[:{]*)", head).group(1)
            it["名"] = [nm] if nm else []
        items.append(it)
    for a, b in alloy_lib.command_spans(text):
        s = " ".join(m_[a:b].split()); mm = re.match(r"(check|run)\s+([^\s{]+)?", s)
        nm = mm.group(2) if mm.group(2) and mm.group(2) != "for" else None
        items.append({"类": mm.group(1), "修饰": [], "头": s, "名": [nm] if nm else [], "起": line_of(text, a), "止": line_of(text, b - 1)})
    items.sort(key=lambda x: x["起"])
    zones, open_ = [], None
    for i, l in enumerate(L):
        if l.strip().startswith("-- 【脚手架】"): open_ = i
        elif l.strip().startswith("-- 【内容】") and open_ is not None: zones.append((open_, i)); open_ = None
    if open_ is not None: zones.append((open_, len(L)))
    for it in items:
        it["脚手架"] = any(a < it["起"] < b for a, b in zones)
    return items, zones, L


def fields(body):
    out = []
    starts = list(re.finditer(r"(?:^|,)\s*(var\s+)?([\w'][\w']*(?:\s*,\s*[\w']+)*)\s*:(?!:)", body))
    for k, m in enumerate(starts):
        end = starts[k + 1].start() if k + 1 < len(starts) else len(body)
        typ = " ".join(body[m.end():end].split()).rstrip(",").strip()
        for n in m.group(2).split(","):
            out.append(("var " if m.group(1) else "") + f"{n.strip()}: {typ}")
    return out


MULT = {"one": "一个", None: "一个", "lone": "至多一个", "set": "若干个", "some": "至少一个"}
MAP = {"one": "对应一个", "lone": "至多对应一个", "set": "对应若干个", None: "对应若干个", "some": "至少对应一个"}


def field_words(f):
    """「var 态: 订单 -> lone 状态」→「态：每个 订单 至多对应一个 状态；会变」。认不出的写法照原样放在反引号里。"""
    var = f.startswith("var "); name, typ = (f[4:] if var else f).split(":", 1)
    typ = " ".join(typ.split()); T = lambda x: "整数" if x == "Int" else x
    m = re.fullmatch(r"(?:(one|lone|set|some)\s+)?([^\s>-]+)", typ)
    if m: w = f"{MULT[m.group(1)]} {T(m.group(2))}" + ("（可以没有）" if m.group(1) == "set" else "")
    else:
        m = re.fullmatch(r"([^\s>-]+)\s*->\s*(?:(one|lone|set|some)\s+)?([^\s>-]+)", typ)
        w = f"每个 {T(m.group(1))} {MAP[m.group(2)]} {T(m.group(3))}" if m else f"`{typ}`"
    return f"{name.strip()}：{w}" + ("；会变" if var else "")


def above(L, start):
    """紧挨在第 start 行上面的连续注释行（不含脚手架标记和分节线）。"""
    out, i = [], start - 1
    while i >= 0 and L[i].strip().startswith("--") and "【" not in L[i] and not re.search(r"[─=]{3,}|-{5,}", L[i][2:]):
        out.insert(0, L[i]); i -= 1
    return out


def note(it, L):
    """一项旁边的注释：它自己各行行尾的；没有就取紧挨在上面的那一行。"""
    cs = [c for c in (comment(L[i]) for i in range(it["起"], it["止"] + 1)) if c]
    if not cs:
        up = above(L, it["起"])
        cs = [comment(up[-1])] if up else []
    return "；".join(cs)


def head_comment(L):
    """文件开头的那一块 -- 注释：到第一个空行、第一条分节线或第一行不是注释的为止。"""
    out = []
    for l in L:
        s = l.strip()
        if not s and not out: continue
        if not s.startswith("--") or "【" in s or re.search(r"[─=]{3,}|-{5,}", s[2:]): break
        out.append(comment(l))
    return [c for c in out if c]


# ───── 有什么：按语法取 ─────
def things(items, L, skip=()):
    """(东西, 清单, 数) 三段的行。skip 里的 sig 不列（整页里它们在别处出现）。"""
    vis = [it for it in items if not it["脚手架"]]
    sigs = [it for it in items if it["类"] == "sig"]
    kids = {}
    for s in sigs:
        if s["父"]:
            for p in s["父"].split("+"): kids.setdefault(p.strip(), []).append(s)
    def closed(name):
        s = next((x for x in sigs if name in x["名"]), None)
        if not s or "abstract" not in s["修饰"]: return False
        ch = kids.get(name, [])
        return bool(ch) and all("one" in c["修饰"] or all(closed(n) for n in c["名"]) for c in ch)
    def members(name):
        out = []
        for c in kids.get(name, []):
            out += c["名"] if "one" in c["修饰"] else [f"{n}（{'封闭' if closed(n) else '开放'}）" for n in c["名"]]
        return out
    a = []
    for s in vis:
        if s["类"] != "sig" or ("one" in s["修饰"] and s["父"]): continue          # one sig 成员列在父 sig 里
        for n in s["名"]:
            if n in skip: continue
            ms = members(n)
            kind = "单个" if "one" in s["修饰"] else "封闭，只有这些" if closed(n) else "开放，还可以有别的"
            line = f"- **{n}**（{kind}）" + (f"，属于 {s['父']}" if s["父"] else "") + ("：" + "、".join(ms) if ms else "")
            c = comment(L[s["起"]])
            a.append(line + (f"　— {c}" if c else ""))
            left = list(s["字段"])                            # 一行源码一条：同一行声明的几个字段并在一起，带上这一行的注释
            for i in range(s["起"], s["止"] + 1):
                here = [f for f in left if re.search(rf"(?<![\w']){re.escape(f.replace('var ', '').split(':')[0].strip())}\s*:", L[i].split("--")[0])]
                if here:
                    left = [f for f in left if f not in here]; cm = comment(L[i]) if i != s["起"] else ""
                    a.append("  - " + "；".join(field_words(f) for f in here) + (f"　— {cm}" if cm else ""))
            for f in left: a.append(f"  - {field_words(f)}")
    b, c = [], []
    for it in vis:
        if it["类"] != "fun" or "[" in it["头"]: continue
        body = " ".join(it["体"].split()); cm = comment(L[it["起"]])
        tail = f"　— {cm}" if cm else ""
        if re.match(r"[^\s:]+\s*:\s*set\b", it["头"]) and re.fullmatch(r"[\w.']+(\s*\+\s*[\w.']+)*", body):
            b.append(f"- **{it['名'][0]}**：" + "、".join(x.strip() for x in body.split("+")) + tail)
        elif re.match(r"[^\s:]+\s*:\s*(one\s+)?Int\b", it["头"]) and re.fullmatch(r"-?\d+", body):
            c.append(f"- **{it['名'][0]}** = {body}{tail}")
    return a, b, c


def outline(path, text):
    items, zones, L = parse(text)
    vis = [it for it in items if not it["脚手架"]]
    a, b, c = things(items, L)
    out = [f"# {pathlib.Path(path).name}", ""] + [f"> {x}" for x in head_comment(L)] + ["", "## 东西", ""] + (a or ["（没有）"])
    out += ["", "## 清单", ""] + (b or ["（没有）"]) + ["", "## 数", ""] + (c or ["（没有）"])
    out += ["", "## 入口（每一步能做的事）", ""]
    entries = []
    for f in (it for it in items if it["类"] == "fact"):
        m = re.fullmatch(r"\s*always\s*\(\s*(.*?)\s*\)\s*", f["体"], re.S)
        if m and re.fullmatch(r"[\w']+(\s+or\s+[\w']+)*", " ".join(m.group(1).split())):
            entries.append((f, " ".join(m.group(1).split()).split(" or ")))
    for f, names in entries:
        out.append(f"出自 fact {f['名'][0] if f['名'] else '（无名）'}：")
        for n in (x.strip() for x in names):
            p = next((it for it in items if it["类"] == "pred" and n in it["名"]), None)
            cm = comment(L[p["起"]]) if p else ""
            out.append(f"- **{n}**" + (f"　— {cm}" if cm else ""))
    if not entries: out.append("（没找到：约定是一条 fact 的体为 always ( 谓词 or 谓词 … )）")
    out += ["", "## 断言", ""]
    asserts = [it for it in vis if it["类"] == "assert"]
    for it in asserts:
        cm = note(it, L)
        out.append(f"- **{it['名'][0]}**" + (f"　— {cm}" if cm else ""))
    if not asserts: out.append("（没有）")
    cmds = [it for it in items if it["类"] in ("check", "run")]
    out += ["", "## 命令", "", f"check {sum(1 for x in cmds if x['类'] == 'check')} 条，run {sum(1 for x in cmds if x['类'] == 'run')} 条"
            + ("：run " + "、".join(x["名"][0] if x["名"] else "（无名）" for x in cmds if x["类"] == "run") if any(x["类"] == "run" for x in cmds) else "")]
    rest = Counter(it["类"] for it in vis if it["类"] in ("pred", "fun", "fact"))
    out += ["", "## 其余", "", "、".join(f"{k} {v} 个" for k, v in rest.items()) + "（用 --item 名字 看）" if rest else "（没有）"]
    sc = [it for it in items if it["脚手架"]]
    if zones:
        c2 = Counter(it["类"] for it in sc)
        out += ["", f"【脚手架】{len(zones)} 段，{len(sc)} 项（" + "、".join(f"{k} {v}" for k, v in c2.items()) + "）：" + "、".join(n for it in sc for n in it["名"])]
    return "\n".join(out) + "\n"


def item(path, text, name):
    items, zones, L = parse(text)
    hits = [it for it in items if name in it["名"]]
    if not hits:
        for it in items:          # 字段名：给出所在的 sig
            if it["类"] == "sig" and any(re.match(rf"(var )?{re.escape(name)}:", f) for f in it["字段"]): hits.append(it)
    if not hits:
        sys.exit(f"{path} 里没有叫 {name} 的东西")
    out = [f"# {name}", ""]
    for it in hits:
        up = above(L, it["起"])
        out += [f"{it['类']}，第 {it['起'] + 1}–{it['止'] + 1} 行" + ("（【脚手架】）" if it["脚手架"] else ""), "", "```alloy"] \
            + up + L[it["起"]:it["止"] + 1] + ["```", ""]
    return "\n".join(out)


# ───── 场景：一个实例 → 一张表 ─────
class Scene:
    """把 instance.py 的通用轨迹排成“一步一行”的表。"""
    SETS = set()          # 声明成 set / some 的字段名（整页渲染时从模型里取）：这些字段的变化写成 +/−

    def __init__(self, inst):
        self.i, self.F, self.S = inst, inst["字段"], inst["状态"]
        self.rec = [k for k, v in self.F.items() if v["属于"] == STEP]
        ordered = set()
        for k, v in self.F.items():
            if v["属于"].startswith("ordering/") or "/Ord" in v["属于"]:
                for t in self.S[0].get(k, []): ordered.update(x for x in t[1:] if isinstance(x, str))
        self.keep = ordered
        self.sig_of = {}
        for s, v in inst["sig"].items():
            if not v["one"]:
                for a in v["原子"]:
                    if isinstance(a, str) and re.fullmatch(re.escape(s) + r"\d+", a): self.sig_of[a] = s
        self.new, self.count, self.seen = {}, Counter(), []

    def nm(self, a):
        """原子的显示名：按出场先后重新编号；排了序的保留原号。"""
        if not isinstance(a, str) or a not in self.sig_of or a in self.keep:
            if isinstance(a, str) and a in self.sig_of and a not in self.seen: self.seen.append(a)
            return str(a)
        if a not in self.new:
            s = self.sig_of[a]; self.new[a] = f"{s}{self.count[s]}"; self.count[s] += 1; self.seen.append(a)
        return self.new[a]

    def short(self, k): return k.split(".", 1)[1] if "." in k else k

    def vals(self, st, k):
        """字段在这个状态的值（去掉所属 one sig 那一列）。"""
        one = self.i["sig"].get(self.F[k]["属于"], {}).get("one")
        return [t[1:] if one else t for t in st.get(k, [])]

    def show(self, tuples):
        return "、".join(sorted("→".join(self.nm(x) for x in t) for t in tuples)) if tuples else ""

    def changes(self, a, b):
        out = []
        for k, meta in self.F.items():
            if not meta["var"] or meta["属于"] == STEP or "/" in meta["属于"]: continue
            A, B = {tuple(t) for t in self.vals(a, k)}, {tuple(t) for t in self.vals(b, k)}
            if A == B: continue
            one = self.i["sig"].get(meta["属于"], {}).get("one")
            name = self.short(k)
            keys = sorted({t[:-1] for t in A | B}, key=str)
            for key in keys:
                x, y = sorted(t[-1:] for t in A if t[:-1] == key), sorted(t[-1:] for t in B if t[:-1] == key)
                if x == y: continue
                label = (f"{'→'.join(self.nm(v) for v in key)} 的 " if key else "") + name
                if len(x) <= 1 and len(y) <= 1 and (key or (len(A) <= 1 and len(B) <= 1)) and self.short(k) not in self.SETS:
                    out.append(f"{label}：{self.show(x) or '无'} → {self.show(y) or '无'}")
                else:
                    plus, minus = [t for t in y if t not in x], [t for t in x if t not in y]
                    out.append(f"{label}：" + " ".join(([f"+{self.show(plus)}"] if plus else []) + ([f"−{self.show(minus)}"] if minus else [])))
        return out

    def table(self):
        """(开始时的一行, 表的各行（Markdown）, 涉及的东西各行)。"""
        S = self.S
        start = []
        for k, meta in self.F.items():
            if meta["var"] and meta["属于"] != STEP and "/" not in meta["属于"] and S[0].get(k):
                start.append(f"{self.short(k)} = {self.show(self.vals(S[0], k))}")
        rows = []
        for i in range(1, len(S)):
            rec = {k: self.vals(S[i], k) for k in self.rec if S[i].get(k)}
            ch = self.changes(S[i - 1], S[i])
            if rec or ch: rows.append((i, rec, ch))
        cols = [k for k in self.rec if self.short(k) not in (DO, GOT) and any(k in r for _, r, _ in rows)]
        do = next((k for k in self.rec if self.short(k) == DO), None); got = next((k for k in self.rec if self.short(k) == GOT), None)
        md = ["| 步 | 做 | " + " | ".join(self.short(k) for k in cols) + (" | " if cols else "") + "得到 | 之后变了什么 |",
              "|" + "---|" * (4 + len(cols))]
        for n, (i, rec, ch) in enumerate(rows, 1):
            md.append(f"| {n} | {self.show(rec.get(do, [])) or '（什么都没做）'} | " + " | ".join(self.show(rec.get(k, [])) or "" for k in cols) + (" | " if cols else "")
                      + f"{self.show(rec.get(got, [])) or '（不给答复）'} | {'；'.join(ch) or '（没变）'} |")
        if not rows: md.append("| — | （什么都没发生） |" + " |" * (2 + len(cols)))
        # 涉及的东西：出过场的原子的固定属性（不会变的字段），顺着属性再带出别的原子
        def rank(a):
            s = self.sig_of.get(a, ""); n = self.new.get(a, str(a))
            return (list(self.i["sig"]).index(s) if s in self.i["sig"] else 999, int(re.search(r"(\d+)$", n).group(1)) if re.search(r"\d+$", n) else 0)
        self.seen = sorted(self.seen, key=rank)          # 先按 sig、再按序号，顺着属性带出来的排在后面
        about, k0 = [], 0
        subs = {s: v for s, v in self.i["sig"].items() if v.get("子集于")}
        while k0 < len(self.seen):
            a = self.seen[k0]; k0 += 1
            # 子集 sig（sig 会员 in 顾客）：这个原子是不是，两种都写出来，读的人才看得出两个场景差在哪
            parts = [("是 " if a in v["原子"] else "不是 ") + s for s, v in subs.items() if self.sig_of.get(a) in v["子集于"]]
            for k, meta in self.F.items():
                if meta["var"] or "/" in meta["属于"]: continue
                vs = [t[1:] for t in S[0].get(k, []) if t and t[0] == a]
                if vs: parts.append(f"{self.short(k)} {self.show(vs)}")
            if parts: about.append(f"- {self.nm(a)}：" + "，".join(parts))
        for k, meta in self.F.items():                       # 单个东西上不会变的字段（配置.白名单 这类）：整个写出来
            if meta["var"] or "/" in meta["属于"] or meta["属于"] == STEP or not self.i["sig"].get(meta["属于"], {}).get("one"): continue
            about.append(f"- {self.short(k)}：{self.show(self.vals(S[0], k)) or '没有'}")
        return ("，".join(start), md, about)

    def last(self):
        """最后一个做了事的步：(做, 得)。"""
        do = next((k for k in self.rec if self.short(k) == DO), None); got = next((k for k in self.rec if self.short(k) == GOT), None)
        for st in reversed(self.S):
            if do and st.get(do):
                g = self.vals(st, got) if got else []
                return self.vals(st, do)[0][0], (g[0][0] if g else None)
        return None, None


# ───── 整页 ─────
def stale_checks(path, text, lo):
    """放宽之后改过的规则（它自己，或者它用到的东西）：放宽的结论是旧的。放宽.json 里没记指纹（旧版本出的）就认不出，返回空。"""
    if not lo or not lo.get("指纹"): return set()
    import loosen
    cut = loosen.Cut(text)
    return {c["名字"] for c in alloy_lib.commands(path) if c["类型"] == "check" and c["名字"] in lo["指纹"] and cut.key(c["序号"]) != lo["指纹"][c["名字"]]}


def page(path, text, out, loosen=None, jobs=6, timeout=900, talk=None, look_too=True):
    out = pathlib.Path(out).resolve(); out.mkdir(parents=True, exist_ok=True)
    sh = behave.Shape(text)
    items, zones, L = parse(text)
    Scene.SETS = {f.split(":")[0].replace("var ", "").strip() for it in items if it["类"] == "sig" for f in it["字段"]
                  if re.match(r"(set|some)\b", f.split(":", 1)[1].strip()) and "->" not in f}
    print(f"按规则出行为目标并求解……", flush=True)
    gs, scs = behave.solve(sh, behave.goals(sh), out / "行为", jobs, timeout)
    cmds = [c for c in alloy_lib.commands(path) if not (c["类型"] == "run" and c["名字"] == behave.SCENE)]
    print(f"跑模型自己的 {len(cmds)} 条命令……", flush=True)
    ran = alloy_lib.run_many(path, cmds, out / "命令", jobs, timeout) if cmds else []
    if cmds: (out / "命令" / "results.json").write_text(json.dumps(ran, ensure_ascii=False, indent=1))
    scenes, undone = [], list(sh.unknown)          # scenes: [(编号, 标题, Scene)]

    def scene(title, inst):
        scenes.append((len(scenes) + 1, title, Scene(inst)))
        return f"[场景 {len(scenes)}](#场景-{len(scenes)})"

    P = [f"# {pathlib.Path(path).parent.name or pathlib.Path(path).stem}：{pathlib.Path(path).name}", ""]
    P += [f"> {x}" for x in head_comment(L)]
    P += ["", f"这一页由脚本从模型和求解器的结果生成，没有人改写过措辞。表里每个“场景”都是求解器在这个范围内找到的一个例子：`{sh.scope}`（出自{sh.scope_from}）。", ""]
    a, b, c = things(items, L, skip=(STEP,))
    P += ["## 有什么", ""] + (a or ["（没有）"])
    if b: P += ["", "### 清单", ""] + b
    if c: P += ["", "### 数", ""] + c

    P += ["", "## 能做什么，各得到什么", ""]
    by_act = {x: [g for g in gs if g["规则"] == "一" and g["动作"] == x] for x in sh.actions}
    chain_act = {}
    for ci, ch in enumerate(sh.chains):          # 这个先后函数属于哪个动作：看它的场景里最后一步做的是什么
        for g in gs:
            if g.get("先后") == ci and g["编号"] in scs:
                chain_act[ci] = Scene(scs[g["编号"]]).last()[0]; break
        if ci not in chain_act:
            m = re.search(rf"{STEP}\.{DO}'\s*=\s*([^\s)]+)", sh.decl[ch["动作谓词"]]["体"])
            chain_act[ci] = m.group(1) if m else None
    for act in sh.actions:
        pred = next((e for e in sh.entries if e in sh.decl and re.search(rf"{STEP}\.{DO}'\s*=\s*{re.escape(act)}(?![\w'])", sh.decl[e]["体"])), None)
        cm = sh.decl[pred]["注释"] if pred else ""
        P += [f"### {act}", ""] + ([f"{cm}", ""] if cm else [])
        P += ["| 得到 | 例子 |", "|---|---|"]
        any_row = False
        for g in by_act[act]:
            label = "（模型里这个动作没提到的结果）" if g.get("其余") else g["结果"] or "（不给答复）"
            if g["结论"] == "走得到":
                P.append(f"| {label} | {scene(f'{act} → {label}', scs[g['编号']])} |"); any_row = True
                if g.get("其余"): undone.append(f"{act} 能得到它的谓词里没提到的结果（见上面那个场景）：多半是这个动作没把「{GOT}」钉住")
            elif g["结论"] != "走不到":
                P.append(f"| {label} | 没查完（{g['结论']}） |"); any_row = True
                undone.append(f"{act} 能不能得到 {label}：{g['结论']}（{g['秒']} 秒）")
        if not any_row: P.append("| （这个动作在范围内一次也做不成） | |")
        for ci, ch in enumerate(sh.chains):
            if chain_act.get(ci) != act: continue
            rows = ch["行"]
            P += ["", f"几条同时成立时按这个先后答复（出自 `{ch['名']}`" + (f"；{ch['注释']}" if ch["注释"] else "") + "）：", ""]
            P += [f"{k + 1}. {r['结果']}" + ("" if r["条件"] else "（上面几条都不成立时）") for k, r in enumerate(rows)]
            pairs = [g for g in gs if g["规则"] == "二" and g["先后"] == ci]
            if pairs:
                P += ["", "| 同时成立的两条 | 得到 | 例子 |", "|---|---|---|"]
                never = []
                for g in pairs:
                    i, j = g["两条"]; two = f"{rows[i]['结果']}、{rows[j]['结果']}"
                    if g["结论"] == "走得到":
                        got = Scene(scs[g["编号"]]).last()[1]
                        P.append(f"| {two} | {got} | {scene(f'{act}：{two} 同时成立', scs[g['编号']])} |")
                    elif g["结论"] == "走不到": never.append(two.replace("、", " 与 "))
                    else:
                        P.append(f"| {two} | 没查完（{g['结论']}） | |"); undone.append(f"{act}：{two} 同时成立时谁先：{g['结论']}")
                if never: P += ["", "在这个范围内没有找到同时成立的例子（可能本来就不会同时成立，也可能是范围不够）：" + "；".join(never) + "。"]
            for si, s in enumerate(ch["情形"]):
                P += ["", f"「{s['条件名']}」有 {len(s['原文'])} 种成立的情形，各自单独成立时：", "", "| 情形 | 得到 | 例子 |", "|---|---|---|"]
                for di, d in enumerate(s["叫"]):
                    hit = False
                    for g in gs:
                        if g["规则"] == "三" and g["先后"] == ci and g["情形"] == si and g["第几种"] == di:
                            if g["结论"] == "走得到":
                                got = Scene(scs[g["编号"]]).last()[1]
                                title = f"{act}：「{s['条件名']}」只有这一种成立：{d}。得到 {got}"
                                P.append(f"| {d} | {got} | {scene(title, scs[g['编号']])} |"); hit = True
                            elif g["结论"] != "走不到":
                                P.append(f"| {d} | 没查完（{g['结论']}） | |"); hit = True
                                undone.append(f"{act}：「{s['条件名']}」只有 {d} 成立、走到 {rows[g['走到']]['结果']}：{g['结论']}")
                    if not hit: P.append(f"| {d} | （这个范围内没有它单独成立的例子） | |")
        P.append("")

    # 一直成立的
    lo = json.loads(pathlib.Path(loosen).read_text()) if loosen else None
    by_hand = {v["说明"] for v in lo["改动"] if v["规则"] == "手"} if lo else set()
    stale = stale_checks(path, text, lo)
    if stale: undone.append(f"放宽是在改模型之前做的：{len(stale)} 条规则（或它们用到的东西）之后改过，表里标了「旧」。重跑 loosen.py（解过的会沿用）")
    asserts = {it["名"][0]: it for it in items if it["类"] == "assert" and it["名"]}
    checked = {r["命令"]: r for r in ran if r["类型"] == "check"}
    P += ["## 一直成立的", ""]
    if asserts:
        P += ["| 规则 | 模型里的说明 | 查的结果 |" + (" 哪些改动会破它 |" if lo else ""), "|---|---|---|" + ("---|" if lo else "")]
        for n, it in asserts.items():
            r = checked.get(n)
            if not r: res = "没有对应的 check，没查"; undone.append(f"断言 {n} 没有对应的 check 命令")
            elif r["结论"] == "成立": res = "成立"
            elif r["结论"] == "出反例": res = "**不成立**：" + scene(f"{n} 的反例", instance.load(r["实例"]))
            else: res = f"没查完（{r['结论']}）"; undone.append(f"断言 {n}：{r['结论']}（{r['秒']} 秒）")
            extra = ""
            if lo:
                by = [("手工：" if x in by_hand else "") + x for x in lo["断言"].get(n, [])]
                if by: extra = " " + "；".join(by[:3]) + (f" 等 {len(by)} 处" if len(by) > 3 else "") + (f"（另有 {lo['没查全的'][n]} 处改动没查这条）" if n in lo.get("没查全的", {}) else "")
                elif n in lo.get("不参加的", {}): extra = " 没放宽：没改的模型上它就没成立"
                elif n in lo.get("没查完的断言", []): extra = " 没查完：没见到破它的改动，但有的改动没查完"; undone.append(f"放宽：规则「{n}」有改动没查完，不能说它破不了")
                elif n not in lo["断言"]: extra = " 没放宽：放宽的时候模型里还没有这条"; undone.append(f"放宽：规则「{n}」不在放宽结果里（放宽之后模型改过，重跑 loosen.py）")
                else: extra = " **没有：试过的改动一处也破不了它**"
                extra += ("（旧：放宽之后改过）" if n in stale else "") + " |"
            P.append(f"| {n} | {note(it, L)} | {res} |{extra}")
    else: P.append("（模型里没有 assert）")
    if lo:
        free = [v for v in lo["改动"] if not v["拦住的"] and not v.get("没查完") and not v.get("略过") and v.get("能改", True) and not v.get("只查")]
        undone += [f"放宽「{v['说明']}」：只拿 {'、'.join(v['只查'])} 查了它，一条都没倒" for v in lo["改动"] if v.get("只查") and not v["拦住的"] and not v.get("没查完") and v.get("能改", True)]
        nh = sum(1 for v in lo["改动"] if v["规则"] == "手")
        only = sum(1 for v in lo["改动"] if v.get("只查"))
        P += ["", "### 没有哪条规则拦得住的改动", "", f"逐个改模型再查规则，一共试了 {len(lo['改动'])} 处：按规则改的 {len(lo['改动']) - nh} 处（清单去掉一个成员、先后里去掉一条）" + (f"，手工挑的 {nh} 处" if nh else "")
              + (f"（其中 {only} 处只拿它点名的规则查）" if only else "") + "。下面这些改了之后所有规则照样成立" + ("，原来走得到的场景也都还走得到" if "场景" in lo else "") + "，也就是模型里没有东西钉住它们：", ""]
        seen = [v for v in free if v.get("场景拦住的")]
        free = [v for v in free if not v.get("场景拦住的")]
        P += [f"- {'手工：' if v['规则'] == '手' else ''}{v['说明']}" for v in free] or ["（没有）"]
        if "场景" in lo:
            P += ["", "### 只有场景拦得住的改动", "", "这些改了之后所有规则也照样成立，但有原来走得到的场景走不到了：一种答复没有了，或者一个动作做不成了。"
                  "规则说的都是不许发生什么，看不见少了什么。模型里没有规则说这几样是为了守住什么。", ""]
            P += [f"- {'手工：' if v['规则'] == '手' else ''}{v['说明']}　→　走不到了：{'、'.join(v['场景拦住的'])}" for v in seen] or ["（没有）"]
            undone += [f"放宽「{v['说明']}」：{len(v['场景没出结论'])} 条场景限时内既没走到也没查完（{'、'.join(v['场景没出结论'][:3])}{' 等' if len(v['场景没出结论']) > 3 else ''}）" for v in lo["改动"] if v.get("场景没出结论")]
            undone += [f"场景「{n}」在没改的模型上{r}，放宽时没拿它当检查" for n, r in lo["场景"]["基线"].items() if r not in ("走得到", "走不到")]
        else:
            P += ["", "（这次放宽没有重跑场景：让一种答复走不到了的改动，如果有，也列在上面。）"]
        for v in lo["改动"]:
            if v.get("没查完"): undone.append(f"放宽「{v['说明']}」：有 {len(v['没查完'])} 条规则没查完")
            if not v.get("能改", True): undone.append(f"放宽「{v['说明']}」：改不成，没查" + (f"（{v['错误']}）" if v.get("错误") else ""))

    # 另外的场景
    runs = [r for r in ran if r["类型"] == "run"]
    P += ["", "## 另外的场景", "", "模型里手写的 run：按规则出不来、由写模型的人补的。", ""]
    if runs:
        its = {it["名"][0]: it for it in items if it["类"] == "run" and it["名"]}
        P += ["| 名字 | 模型里的说明 | 结果 |", "|---|---|---|"]
        for r in runs:
            it = its.get(r["命令"])
            if r["结论"] == "有实例": res = scene(r["命令"], instance.load(r["实例"]))
            elif r["结论"] == "没有": res = "**这个范围内走不到**"
            else: res = f"没查完（{r['结论']}）"; undone.append(f"run {r['命令']}：{r['结论']}（{r['秒']} 秒）")
            P.append(f"| {r['命令']} | {note(it, L) if it else ''} | {res} |")
    else: P.append("（没有）")

    tables = {n: sc.table() for n, _, sc in scenes}
    neg = {}                                                 # 表里看得见的负数：多半是模型没把这个量限定在实际的范围里
    for n, _, sc in scenes:
        for k, meta in sc.F.items():
            if "/" in meta["属于"]: continue
            shown = [t for st in sc.S for t in st.get(k, [])] if meta["var"] else [t for t in sc.S[0].get(k, []) if t and (t[0] in sc.seen or sc.i["sig"].get(meta["属于"], {}).get("one"))]
            if any(isinstance(x, int) and x < 0 for t in shown for x in t): neg.setdefault(sc.short(k), []).append(n)
    for k, ns in neg.items():
        undone.append(f"「{k}」在场景里出现了负数（场景 {'、'.join(map(str, ns[:5]))}{' 等' if len(ns) > 5 else ''}）：读的人看不懂。在模型里把它限定在实际的范围内（例如 >= 0），或者在注释里说明负数是什么意思")
    if look_too:
        print("算值得看的地方……", flush=True)
        P += [""] + look.compute(text, out / "值得看", talk, jobs, timeout)[0]
    P += ["", "## 脚本没做到的", ""] + ([f"- {u}" for u in undone] or ["（没有：约定都认出来了，都查完了）"])

    P += ["", "## 场景", "", "每张表一步一行。「之后变了什么」是这一步前后模型里记着的东西的差别。表下面是出过场的东西各自不会变的属性。", ""]
    for n, title, sc in scenes:
        start, md, about = tables[n]
        P += [f"### 场景 {n}", "", f"{title}", ""] + ([f"开始时：{start}", ""] if start else []) + md + ([""] + about if about else []) + [""]
    (out / "渲染.md").write_text("\n".join(P) + "\n")
    print(f"写好了 {out / '渲染.md'}：{len(scenes)} 个场景，{len(undone)} 件没做到的")
    return 0


def main():
    ap = argparse.ArgumentParser(description="把模型渲染成给人看的一页", usage=__doc__)
    ap.add_argument("model"); ap.add_argument("--out", default="_render"); ap.add_argument("--loosen")
    ap.add_argument("--outline", action="store_true"); ap.add_argument("--item")
    ap.add_argument("--jobs", type=int, default=6); ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--talk"); ap.add_argument("--no-look", action="store_true")
    a = ap.parse_args()
    text = pathlib.Path(a.model).read_text()
    if a.item: print(item(a.model, text, a.item), end=""); return 0
    if a.outline: print(outline(a.model, text), end=""); return 0
    talk = pathlib.Path(a.talk).read_text() if a.talk else None
    return page(pathlib.Path(a.model).resolve(), text, a.out, a.loosen, a.jobs, a.timeout, talk, not a.no_look)


if __name__ == "__main__":
    sys.exit(main())
