#!/usr/bin/env python3
"""dl.py — 设计语言的检查、编译、运行、报告、积累。

  dl.py check  项目目录      设计文件有什么问题、还缺什么、哪些要求可能互相撞
  dl.py cases  项目目录      把设计编译成测试用例（design/cases.json、design/cases.md），并查用例够不够硬
  dl.py run    项目目录      对着 driver.py 跑全部用例和手写测试，写出 report.md，并报出能不能交
  dl.py finish 项目目录      把这一遍里套不上形态的东西、实现时发现的缺口记进技能的 store/

项目目录的约定：
  design/design.dl     设计文件（唯一的来源）
  design/gaps.md       实现时发现设计没说的事（可无）
  driver.py            测试和程序之间的那一层（见 SKILL.md“驱动”）
  tests/manual/        手写测试（unittest，可无）
  report.md            run 写出来的测试报告
"""
import sys, os, re, json, hashlib, importlib.util, tempfile, shutil, datetime, unittest, pathlib, itertools, traceback

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.modules.setdefault("dl", sys.modules[__name__])   # 积累的形态文件里 import dl 拿到的就是这一份
STORE = SKILL / "store"
WEIGHTS = ["很在意", "一般", "不在意"]
UNITS = {"秒": 1, "分钟": 60, "分": 60, "小时": 3600, "天": 86400, "周": 604800}
OPS = ["不小于", "不大于", "不含", "依次", "为空", "是", "含", "共"]
START = "2026-01-05 09:00:00"   # 周一


# ───────────────────────── 读文件 ─────────────────────────

class Node:
    def __init__(self, text, line, indent):
        self.text, self.line, self.indent, self.kids = text, line, indent, []


def read_tree(path, problems):
    root = Node("", 0, -1)
    stack = [root]
    for n, raw in enumerate(pathlib.Path(path).read_text().splitlines(), 1):
        if not raw.strip() or raw.strip().startswith("#"):
            continue
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            problems.append(f"第 {n} 行：缩进用了制表符，改成两个空格一层")
        sp = len(raw) - len(raw.lstrip(" "))
        if sp % 2:
            problems.append(f"第 {n} 行：缩进不是两个空格的整数倍")
        ind = sp // 2
        while stack[-1].indent >= ind:
            stack.pop()
        node = Node(raw.strip(), n, ind)
        stack[-1].kids.append(node)
        stack.append(node)
    return root


def split_key(text):
    """'键：值' → (键, 值)；没有冒号 → (text, None)"""
    m = re.match(r"^([^：:「]+?)\s*[：:]\s*(.*)$", text)
    return (m.group(1).strip(), m.group(2).strip()) if m else (text.strip(), None)


def norm_step(s):
    """半角括号、逗号、箭头换成设计语言自己的写法。「」里面的是值，原样留着。"""
    out, depth = [], 0
    for seg in re.split(r"([「」])", s):
        if seg == "「":
            depth += 1
        elif seg == "」":
            depth = max(0, depth - 1)
        elif depth == 0:
            seg = seg.replace("(", "（").replace(")", "）").replace(",", "，").replace("＝", "=").replace("→", "=>")
        out.append(seg)
    return "".join(out).strip()


def split_top(s, sep="，"):
    """按 sep 拆开，但「」里面的不拆（值里要有逗号时用「」括起来）。"""
    parts, buf, depth = [], "", 0
    for ch in s or "":
        if ch == "「":
            depth += 1
        elif ch == "」":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    parts.append(buf)
    return parts


def parse_args(s):
    args = {}
    for part in [p.strip() for p in split_top(s) if p.strip()]:
        if "=" not in part:
            raise ValueError(f"参数要写成 名=值：{part}")
        k, v = part.split("=", 1)
        v = v.strip()
        if v.startswith("「") and v.endswith("」"):
            v = v[1:-1]
        args[k.strip()] = v
    return args


def parse_step(text):
    t = norm_step(text)
    if t == "重启":
        return {"t": "restart"}
    m = re.match(r"^故障\s+(\S+)$", t)
    if m:
        return {"t": "fault", "name": m.group(1)}
    m = re.match(r"^过\s*(\d+)\s*(秒|分钟|分|小时|天|周)$", t)
    if m:
        return {"t": "wait", "n": int(m.group(1)), "unit": m.group(2)}
    m = re.match(r"^到\s*(\d{4}-\d{2}-\d{2})(?:\s+(\d{2}:\d{2})(?::(\d{2}))?)?$", t)
    if m:
        return {"t": "at", "when": f"{m.group(1)} {m.group(2) or '00:00'}:{m.group(3) or '00'}"}
    # 看 的期望值照原样留着（里面的半角逗号、→ 是程序真会印出来的字），只规范前面的名字和参数
    m = re.match(r"^看\s+([^（(\s]+)(?:[（(](.*?)[）)])?\s*(" + "|".join(OPS) + r")\s*(.*)$", text.strip())
    if m:
        return {"t": "look", "name": m.group(1), "args": parse_args(norm_step(m.group(2) or "")), "op": m.group(3), "val": m.group(4).strip()}
    if t.startswith("看 ") or t.startswith("看　"):
        raise ValueError(f"看 的写法是：看 查看名（参数=值） 是/含/不含/共 N 条/依次 甲、乙/为空/不小于 N/不大于 N —— {text}")
    m = re.match(r"^([^（\s=]+)(?:（(.*?)）)?(?:\s*=>\s*(.+))?$", t)
    if m:
        return {"t": "do", "name": m.group(1), "args": parse_args(m.group(2)), "exp": (m.group(3) or "").strip() or None}
    raise ValueError(f"读不懂这一步：{text}")


# ───────────────────────── 设计 ─────────────────────────

class Design:
    def __init__(self):
        self.name = self.about = ""
        self.start = START
        self.daemon = False
        self.actions, self.queries, self.faults, self.data = {}, {}, {}, {}
        self.wishes = []          # {n, weight, mine, text, quote, forms:[...], others:[...], bumps:[...], line}
        self.notdo = []
        self.problems, self.raw = [], ""


def load_forms():
    forms = dict(CORE_FORMS)
    d = STORE / "forms"
    for p in sorted(d.glob("*.py")) if d.exists() else []:
        try:
            spec = importlib.util.spec_from_file_location("dlform_" + p.stem, p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            forms[mod.NAME] = {"keys": mod.KEYS, "expand": mod.expand, "doc": (mod.__doc__ or "").strip(), "src": "积累"}
        except Exception as e:
            print(f"（store/forms/{p.name} 载入失败，跳过：{e}）", file=sys.stderr)
    return forms


def parse_design(path):
    D = Design()
    P = D.problems
    D.raw = pathlib.Path(path).read_text()
    forms = load_forms()
    root = read_tree(path, P)
    for nd in root.kids:
        t = nd.text
        m = re.match(r"^(动作|查看)\s+([^（：:\s]+)(?:[（(](.*?)[）)])?\s*[：:]\s*(?:「(.*)」)?\s*$", t)
        if m:
            kind, name, params, say = m.groups()
            ent = {"params": [p.strip() for p in re.split("[，,、]", params or "") if p.strip()], "say": say or "", "line": nd.line}
            if kind == "动作":
                ent["outcomes"], ent["onfault"] = [], {}
                for k in nd.kids:
                    key, val = split_key(k.text)
                    if key == "结果":
                        ent["outcomes"] = [x.strip() for x in re.split("[、，,]", val or "") if x.strip()]
                    else:
                        P.append(f"第 {k.line} 行：动作下面只认“结果：甲、乙”")
                if not ent["outcomes"]:
                    P.append(f"第 {nd.line} 行：动作 {name} 没有写“结果：…”（它可能给出的每一种结果，头一个是顺利的那种）")
                D.actions[name] = ent
            else:
                D.queries[name] = ent
            continue
        m = re.match(r"^(故障|数据)\s+(\S+?)\s*[：:]\s*(.*)$", t)
        if m:
            (D.faults if m.group(1) == "故障" else D.data)[m.group(2)] = {"say": m.group(3).strip("「」 "), "line": nd.line}
            continue
        m = re.match(r"^要求\s*(\d+)\s*[（(](.+?)[）)]\s*[：:]\s*(.+)$", t)
        if m:
            attrs = [a.strip() for a in re.split("[，,、]", m.group(2))]
            w = {"n": int(m.group(1)), "weight": None, "mine": "我定的" in attrs, "text": m.group(3).strip(),
                 "quote": "", "forms": [], "others": [], "bumps": [], "line": nd.line}
            for a in attrs:
                if a in WEIGHTS:
                    w["weight"] = a
                elif a != "我定的":
                    P.append(f"第 {nd.line} 行：要求的括号里只认 很在意／一般／不在意，和“我定的”；不认「{a}」")
            if not w["weight"]:
                P.append(f"第 {nd.line} 行：要求 {w['n']} 没写在意程度（很在意／一般／不在意）")
                w["weight"] = "一般"
            if any(x["n"] == w["n"] for x in D.wishes):
                P.append(f"第 {nd.line} 行：要求 {w['n']} 这个编号用过了")
            for k in nd.kids:
                key, val = split_key(k.text)
                head = key.split()[0] if key else ""
                whole = k.text.strip()
                if re.match(r"^(例|时限)\s", whole) and whole[-1] in "：:":   # 标题、到点时刻里可以有冒号（11:59），整行都是头
                    key, val = whole[:-1].strip(), None
                    head = key.split()[0]
                if key == "原话":
                    w["quote"] = (val or "").strip("「」 ")
                elif key == "其他":
                    w["others"].append({"text": val or "", "line": k.line})
                elif head == "撞":
                    w["bumps"].append({"with": [int(x) for x in re.findall(r"\d+", key)], "text": val or ""})
                elif head in forms:
                    w["forms"].append(parse_form(k, head, key[len(head):].strip(), val, forms[head], P))
                else:
                    P.append(f"第 {k.line} 行：要求下面不认「{key}」。能用的：原话、撞、其他、" + "、".join(forms))
            D.wishes.append(w)
            continue
        key, val = split_key(t)
        if key == "系统":
            D.name, _, D.about = (val or "").partition("——")
            D.name, D.about = D.name.strip(), D.about.strip()
        elif key == "起始时间":
            try:
                D.start = parse_step("到 " + val)["when"]
            except Exception:
                P.append(f"第 {nd.line} 行：起始时间写成 2026-01-05 09:00 这样")
        elif key == "常驻":
            D.daemon = (val == "是")
        elif key == "不做":
            D.notdo.append(val or "")
        else:
            P.append(f"第 {nd.line} 行：顶层不认「{t[:20]}」。顶层能写：系统、起始时间、常驻、动作、查看、故障、数据、要求、不做")
    if not D.name:
        P.append("没有“系统：名字 —— 一句话”这一行")
    D.manual = manual_wishes(pathlib.Path(path).resolve().parent.parent)
    validate(D, forms)
    return D, forms


def manual_wishes(proj):
    """tests/manual/ 里已经写了手写测试的要求编号 → 测试个数（只看文档串第一行“要求 N｜…”，不导入）。"""
    got = {}
    d = proj / "tests" / "manual"
    for p in sorted(d.glob("test*.py")) if d.exists() else []:
        for m in re.finditer(r'"""\s*要求\s*(\d+)\s*[｜|]', p.read_text(errors="replace")):
            got[int(m.group(1))] = got.get(int(m.group(1)), 0) + 1
    return got


def parse_form(nd, name, arg, inline, fdef, P):
    """形态 = 名字 + 头上的参数 + 若干“键：步骤”。键下面可以是一行，也可以是缩进的几行。"""
    f = {"name": name, "arg": arg, "parts": {}, "line": nd.line, "title": ""}
    keys = fdef["keys"]
    if keys == ["*"]:                      # 例：孩子直接就是步骤，头上的参数是标题
        f["title"] = arg
        f["parts"]["步"] = [(k.text, k.line) for k in nd.kids]
        for k in nd.kids:
            if k.kids:
                P.append(f"第 {k.line} 行：例子里的步骤不能再往下缩进")
        if inline:
            P.append(f"第 {nd.line} 行：例 的冒号后面不写东西，步骤一行一步写在下面")
        return f
    if inline and "_" in keys:             # 一行写完的形态（总是、凡出错）
        f["parts"]["_"] = [(inline, nd.line)]
    for k in nd.kids:
        key, val = split_key(k.text)
        base = key.rstrip("?")
        if base not in [x.rstrip("?") for x in keys]:
            P.append(f"第 {k.line} 行：{name} 下面不认「{key}」。能用的键：" + "、".join(x for x in keys if x != "_"))
            continue
        lines = ([(val, k.line)] if val else []) + [(c.text, c.line) for c in k.kids]
        f["parts"].setdefault(base, []).extend(lines)
    for x in keys:
        if not x.endswith("?") and x != "_" and x not in f["parts"]:
            P.append(f"第 {nd.line} 行：{name} 少了「{x}：」")
    return f


def validate(D, forms):
    P = D.problems
    for w in D.wishes:
        for f in w["forms"]:
            try:
                for c in forms[f["name"]]["expand"](f, D):
                    for s in c["steps"]:
                        check_step(s, D, f["line"])
            except FormError as e:
                P.append(f"第 {f['line']} 行（要求 {w['n']} 的 {f['name']}）：{e}")
            except ValueError as e:
                P.append(f"第 {f['line']} 行（要求 {w['n']} 的 {f['name']}）：{e}")


def check_step(s, D, line):
    P = D.problems
    def args_ok(ent, kind):
        extra = [a for a in s["args"] if a not in ent["params"]]
        miss = [a for a in ent["params"] if a not in s["args"] and not a.endswith("?")]
        ok = [p.rstrip("?") for p in ent["params"]]
        extra = [a for a in s["args"] if a not in ok]
        miss = [a for a in ent["params"] if not a.endswith("?") and a not in s["args"]]
        if extra or miss:
            msg = f"第 {line} 行附近：{kind} {s['name']} 的参数对不上（声明的是 {'、'.join(ent['params']) or '无'}"
            P.append(msg + (f"；多了 {'、'.join(extra)}" if extra else "") + (f"；少了 {'、'.join(miss)}" if miss else "") + "）")
    if s["t"] == "do":
        a = D.actions.get(s["name"])
        if not a:
            P.append(f"第 {line} 行附近：没有声明动作「{s['name']}」")
            return
        args_ok(a, "动作")
        if s["exp"] and s["exp"] not in a["outcomes"]:
            P.append(f"第 {line} 行附近：动作 {s['name']} 的结果里没有「{s['exp']}」（有：{'、'.join(a['outcomes'])}）")
    elif s["t"] == "look":
        q = D.queries.get(s["name"])
        if not q:
            P.append(f"第 {line} 行附近：没有声明查看「{s['name']}」")
            return
        args_ok(q, "查看")
        if s["op"] in ("共", "不小于", "不大于") and not re.search(r"-?\d+", s["val"]):
            P.append(f"第 {line} 行附近：「{s['op']}」后面要有个数")
        if s["op"] in ("是", "含", "不含", "依次") and not s["val"]:
            P.append(f"第 {line} 行附近：「{s['op']}」后面要写值")
    elif s["t"] == "fault" and s["name"] not in D.faults:
        P.append(f"第 {line} 行附近：没有声明故障「{s['name']}」")


# ───────────────────────── 形态 ─────────────────────────

class FormError(ValueError):
    pass


def steps_of(f, key, sub=None):
    out = []
    for text, line in f["parts"].get(key, []):
        if sub:
            for k, v in sub.items():
                text = text.replace("{" + k + "}", str(v))
        s = parse_step(text)
        out.append(s)
    return out


def one(f, key, sub=None):
    ss = steps_of(f, key, sub)
    if len(ss) != 1:
        raise FormError(f"「{key}：」要正好一步")
    return ss[0]


def asserted(steps):
    return [s for s in steps if (s["t"] == "do" and s["exp"]) or s["t"] == "look"]


def form_example(f, D):
    """例 标题：下面一行一步。照写的直译成一个用例。"""
    steps = steps_of(f, "步")
    if not f["title"]:
        raise FormError("例 要有标题：“例 还一本就能再借：”")
    return [{"tag": "例", "title": f["title"], "steps": steps, "kind": "例子直译"}]


def form_limit(f, D):
    """上限 N：  先?（铺垫）、每次（一步，可用 {i}）、超出（一步，第 N+1 次）、之后?（超出以后看什么）、腾出?（一步，腾出一个位置）
    展开：①做满 N 次都照常，第 N+1 次得到“超出”的结果，之后的检查成立；②（有腾出时）腾出一个以后，原来被挡的那一步照常。"""
    m = re.match(r"^(\d+)$", f["arg"])
    if not m:
        raise FormError("写成“上限 3：”，数字是正好允许的个数")
    n = int(m.group(1))
    pre = steps_of(f, "先")
    each = [dict(one(f, "每次", {"i": i, "n": n}), grp="每次") for i in range(1, n + 1)]
    over = one(f, "超出", {"i": n + 1, "n": n})
    if over["t"] != "do" or not over["exp"]:
        raise FormError("「超出：」要是一个带 => 结果 的动作")
    after = steps_of(f, "之后", {"n": n})
    cases = [{"tag": "满了再来", "title": f"做满 {n} 次都照常，第 {n + 1} 次被挡", "steps": pre + each + [over] + after}]
    if "腾出" in f["parts"]:
        free = one(f, "腾出", {"n": n})
        again = dict(over, exp=each[0].get("exp"))
        cases.append({"tag": "腾出再来", "title": f"满了以后腾出一个，就又可以了", "steps": pre + each + [over, free, again]})
    return cases


def form_deadline(f, D):
    """时限 N 单位：  先?（铺垫）、之前（没到点时成立的步骤）、之后（过了点成立的步骤）、刚好（之前|之后：正好到点算哪边）、粒度?（默认 1 分钟）
    期限是钟点而不是一段时长时，写成“时限 到 次日 12:00：”（当天／次日／N 天后，从“先”做完那一刻的日子算）。
    展开：差一个粒度没到点、正好到点、过点一个粒度，三个用例。"""
    g = f["parts"].get("粒度", [("1 分钟", 0)])[0][0]
    gm = re.match(r"^(\d+)\s*(秒|分钟|分|小时|天|周)$", g)
    if not gm:
        raise FormError("粒度写成“粒度：1 天”")
    gs = int(gm.group(1)) * UNITS[gm.group(2)]
    gg = g.replace(" ", "")
    cm = re.match(r"^到\s*(当天|次日|第二天|(\d+)\s*天后)\s*(\d{1,2})\s*[:：]\s*(\d{2})$", f["arg"])
    if cm:
        return deadline_clock(f, D, cm, gs, gg)
    m = re.match(r"^(\d+)\s*(秒|分钟|分|小时|天|周)$", f["arg"])
    if not m:
        raise FormError("写成“时限 3 天：”，或者到某个钟点为止写成“时限 到 次日 12:00：”")
    n, unit = int(m.group(1)), m.group(2)
    total = n * UNITS[unit]
    g = f["parts"].get("粒度", [("1 分钟", 0)])[0][0]
    gm = re.match(r"^(\d+)\s*(秒|分钟|分|小时|天|周)$", g)
    if not gm:
        raise FormError("粒度写成“粒度：1 天”")
    gs = int(gm.group(1)) * UNITS[gm.group(2)]
    edge = (f["parts"].get("刚好") or [("", 0)])[0][0]
    if edge not in ("之前", "之后"):
        raise FormError("「刚好：」要写 之前 或 之后（正好到点的那一刻算哪边）")
    pre, before, after = steps_of(f, "先"), steps_of(f, "之前"), steps_of(f, "之后")
    if not asserted(before) or not asserted(after):
        raise FormError("「之前：」「之后：」都要有带期望的步骤")
    gg = g.replace(" ", "")
    def wait(sec, say):
        return {"t": "wait", "n": sec, "unit": "秒", "say": say}
    return [
        {"tag": "没到点", "title": f"差 {gg} 不到 {n} {unit}", "steps": pre + [wait(total - gs, f"过了 {n} {unit}差 {gg}")] + before},
        {"tag": "正好到点", "title": f"正好 {n} {unit}", "steps": pre + [wait(total, f"过了正好 {n} {unit}")] + (before if edge == "之前" else after)},
        {"tag": "过了点", "title": f"过了 {n} {unit}再多 {gg}", "steps": pre + [wait(total + gs, f"过了 {n} {unit}零 {gg}")] + after},
    ]


def deadline_clock(f, D, cm, gs, gg):
    """时限 到 次日 12:00：从“先”做完时的日子起算，到那天那个钟点。"""
    word, ndays, hh, mm = cm.groups()
    days = {"当天": 0, "次日": 1, "第二天": 1}.get(word, int(ndays or 0))
    edge = (f["parts"].get("刚好") or [("", 0)])[0][0]
    if edge not in ("之前", "之后"):
        raise FormError("「刚好：」要写 之前 或 之后（正好到点的那一刻算哪边）")
    pre, before, after = steps_of(f, "先"), steps_of(f, "之前"), steps_of(f, "之后")
    if not asserted(before) or not asserted(after):
        raise FormError("「之前：」「之后：」都要有带期望的步骤")
    now = datetime.datetime.strptime(D.start, "%Y-%m-%d %H:%M:%S")
    for s in pre:
        if s["t"] == "wait":
            now += datetime.timedelta(seconds=s["n"] * UNITS[s["unit"]])
        elif s["t"] == "at":
            now = datetime.datetime.strptime(s["when"], "%Y-%m-%d %H:%M:%S")
    target = datetime.datetime.combine(now.date() + datetime.timedelta(days=days), datetime.time(int(hh), int(mm)))
    if target - datetime.timedelta(seconds=gs) <= now:
        raise FormError(f"「先」做完是 {now:%m-%d %H:%M}，离{word} {int(hh)}:{mm} 不到一个粒度：把起始时间或「先」里的时间往前挪")
    if ndays:   # “2 天后”单看不知道从哪天数起：把落在哪一天写出来
        word = f"{int(ndays)} 天后（{target.month} 月 {target.day} 日）"
    label = f"{word} {int(hh)}:{mm}"
    def to(t, say):
        return {"t": "wait", "n": int((t - now).total_seconds()), "unit": "秒", "say": say}
    def day(t):   # 差一个粒度可能落在前一天：按那一刻真正所在的日子说
        k = (t.date() - now.date()).days
        return {0: "当天", 1: "次日"}.get(k, f"{t.month} 月 {t.day} 日")
    gd = datetime.timedelta(seconds=gs)
    return [
        {"tag": "没到点", "title": f"{label} 差 {gg}", "steps": pre + [to(target - gd, f"到了{day(target - gd)} {target - gd:%H:%M}（差 {gg} 到 {int(hh)}:{mm}）")] + before},
        {"tag": "正好到点", "title": f"正好{label}", "steps": pre + [to(target, f"到了{day(target)} {int(hh)}:{mm} 整")] + (before if edge == "之前" else after)},
        {"tag": "过了点", "title": f"{label} 过了 {gg}", "steps": pre + [to(target + gd, f"到了{day(target + gd)} {target + gd:%H:%M}（过了 {int(hh)}:{mm} {gg}）")] + after},
    ]


def form_precond(f, D):
    """前提：  先?（铺垫）、条件（先要做到的步骤）、然后（做到了以后成立的步骤）、否则（没做到时成立的步骤）
    展开：有条件、没条件，两个用例。"""
    pre = steps_of(f, "先")
    cond = steps_of(f, "条件")
    what = "、".join(say_step(x, D, bare=True) for x in cond if x["t"] == "do") or "前提"
    return [
        {"tag": "有前提", "title": f"先{what}，就可以", "steps": pre + cond + steps_of(f, "然后")},
        {"tag": "没前提", "title": f"没有先{what}，就不行", "steps": pre + steps_of(f, "否则")},
    ]


def form_keep(f, D):
    """留存：  先（做了什么）、之后（关掉重开以后看什么）
    展开：做完、重启、再看，一个用例。"""
    after = steps_of(f, "之后")
    if not asserted(after):
        raise FormError("「之后：」要有带期望的步骤")
    return [{"tag": "重开还在", "title": "关掉重开以后还在", "steps": steps_of(f, "先") + [{"t": "restart"}] + after}]


def form_fault(f, D):
    """出错 故障名：  先?（铺垫）、当（一步动作，写出出错时它给的结果）、之后（出错以后看什么）、再来?（故障过去以后再做的步骤）
    展开：一个用例。"""
    if f["arg"] not in D.faults:
        raise FormError(f"没有声明故障「{f['arg']}」")
    when = one(f, "当")
    if when["t"] != "do" or not when["exp"]:
        raise FormError("「当：」要是一个带 => 结果 的动作")
    after = steps_of(f, "之后")
    if not asserted(after):
        raise FormError("「之后：」要有带期望的步骤（出了错以后，留下来的东西是什么样）")
    return [{"tag": "出错", "title": f"{D.faults[f['arg']]['say'] or f['arg']}",
             "steps": steps_of(f, "先") + [{"t": "fault", "name": f["arg"]}, when] + after + steps_of(f, "再来")}]


def form_always(f, D):
    """总是：看 查看名（参数） 期望    —— 一行。每个用例里每做完一个动作都查一遍。"""
    s = one(f, "_")
    if s["t"] != "look":
        raise FormError("总是 后面要是一个“看 …”")
    return [{"tag": "总是", "title": "任何时候都成立", "steps": [s], "invariant": True}]


def form_anyfault(f, D):
    """凡出错 故障名 => 结果：动作甲、动作乙    —— 一行。
    对列出的每个动作：找一个它顺利完成的用例，在那一步让故障发生，要求它给出这个结果、不留半截；故障过去后原样再做一次，后面全照旧。"""
    m = re.match(r"^(\S+)\s*=>\s*(\S+)$", norm_step(f["arg"]))
    if not m:
        raise FormError("写成“凡出错 存不进去 => 没存上：动作甲、动作乙”")
    names = [x.strip() for x in re.split("[、，,]", f["parts"].get("_", [("", 0)])[0][0]) if x.strip()]
    if not names:
        raise FormError("冒号后面列出动作名")
    return [{"tag": "凡出错·" + a, "title": "", "steps": [], "twin": {"action": a, "fault": m.group(1), "exp": m.group(2)}} for a in names]


CORE_FORMS = {
    "例": {"keys": ["*"], "expand": form_example},
    "上限": {"keys": ["先?", "每次", "超出", "之后?", "腾出?"], "expand": form_limit},
    "时限": {"keys": ["先?", "之前", "之后", "刚好", "粒度?"], "expand": form_deadline},
    "前提": {"keys": ["先?", "条件", "然后", "否则"], "expand": form_precond},
    "留存": {"keys": ["先", "之后"], "expand": form_keep},
    "出错": {"keys": ["先?", "当", "之后", "再来?"], "expand": form_fault},
    "总是": {"keys": ["_"], "expand": form_always},
    "凡出错": {"keys": ["_"], "expand": form_anyfault},
}
for _k, _v in CORE_FORMS.items():
    _v["doc"], _v["src"] = (_v["expand"].__doc__ or "").strip(), "固定"


# ───────────────────────── 编译 ─────────────────────────

def compile_cases(D, forms):
    cases, twins, notes = [], [], []
    for w in D.wishes:
        for fi, f in enumerate(w["forms"], 1):
            try:
                out = forms[f["name"]]["expand"](f, D)
            except (FormError, ValueError):
                continue
            for c in out:
                c.update(id=f"{w['n']}.{fi}.{c['tag']}", wish=w["n"], form=f["name"])
                c.setdefault("kind", "固定形态")
                (twins if c.get("twin") else cases).append(c)
    for c in twins:
        tw = c["twin"]
        act = D.actions.get(tw["action"])
        if not act or tw["fault"] not in D.faults or tw["exp"] not in (act["outcomes"] if act else []):
            notes.append(f"要求 {c['wish']} 的 凡出错：动作「{tw['action']}」、故障「{tw['fault']}」或结果「{tw['exp']}」没有声明（结果要写进那个动作的“结果：”里）")
            continue
        ok = act["outcomes"][0]
        best = None
        for src in cases:
            if src.get("invariant") or any(s["t"] == "fault" for s in src["steps"]):
                continue
            for i, s in enumerate(src["steps"]):
                if s["t"] == "do" and s["name"] == tw["action"] and s["exp"] == ok:
                    if best is None or len(src["steps"]) < len(best[0]["steps"]):
                        best = (src, i)
                    break
        if not best:
            notes.append(f"要求 {c['wish']} 的 凡出错：没有哪个用例里「{tw['action']}」是顺利完成（=> {ok}）的，展不开；先有一个这样的例")
            continue
        src, i = best
        st = src["steps"]
        c["steps"] = st[:i] + [{"t": "fault", "name": tw["fault"]}, dict(st[i], exp=tw["exp"], grp=None), dict(st[i], grp=None)] + st[i + 1:]
        c["title"] = f"{D.faults[tw['fault']]['say'] or tw['fault']}，正赶上「{say_step(st[i], D, bare=True)}」"
        c["from"] = src["id"]
        cases.append(c)
    cases.sort(key=lambda c: (c["wish"], c["id"]))
    return cases, notes


def wish_hash(w):
    """要求的意思有没有变：不算行号（前面插了几行，行号挪了，意思没变）。"""
    def strip(x):
        if isinstance(x, dict):
            return {k: strip(v) for k, v in x.items() if k != "line"}
        if isinstance(x, (list, tuple)):
            if len(x) == 2 and isinstance(x[0], str) and isinstance(x[1], int):
                return x[0]
            return [strip(v) for v in x]
        return x
    return hashlib.sha1(json.dumps(strip([w["text"], w["forms"], w["others"]]), ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:8]


def step_sig(s, with_exp=False):
    d = {k: v for k, v in s.items() if k not in ("grp",) and (with_exp or k not in ("exp", "op", "val"))}
    return json.dumps(d, ensure_ascii=False, sort_keys=True)


def opposed(s, e1, e2):
    """同一处的两个期望是不是真的不能同时成立。动作：结果不同就是。看：只有明摆着相反的才算
    （含 X / 不含 X，是 A / 是 B，共 N / 共 M，为空 / 含 或 共 N>0，依次 不同）。"""
    if s["t"] == "do":
        return True
    o1, _, v1 = e1.partition(" ")
    o2, _, v2 = e2.partition(" ")
    pair = {o1, o2}
    if pair == {"含", "不含"}:
        return v1 == v2
    if o1 == o2 and o1 in ("是", "共", "依次"):
        return v1 != v2
    if "为空" in pair and pair & {"含", "共"}:
        other = v2 if o1 == "为空" else v1
        return not (("共" in pair) and other.strip().rstrip("条 ").strip() == "0")
    return False


def find_clashes(cases):
    """两个用例走了完全一样的步骤，最后一步的期望却不同：两条要求打架。"""
    out, seen = [], {}
    for c in cases:
        if c.get("invariant"):
            continue
        st = c["steps"]
        for i, s in enumerate(st):
            if not ((s["t"] == "do" and s["exp"]) or s["t"] == "look"):
                continue
            # 前面的步骤连同它们的动作结果、这一步本身（不含期望）作为键
            key = "|".join(step_sig(x, x["t"] == "do") for x in st[:i] if x["t"] != "look") + "||" + step_sig(s)
            exp = s.get("exp") if s["t"] == "do" else f"{s['op']} {s['val']}"
            if key in seen and seen[key][0] != exp and seen[key][1]["wish"] != c["wish"] and opposed(s, seen[key][0], exp):
                out.append((seen[key][1], c, s, seen[key][0], exp))
            seen.setdefault(key, (exp, c))
    return out


# ───────────────────────── 说人话 ─────────────────────────

def fill(tpl, args):
    """{参数} 换成值。〔…〕是可无的一段：里面的参数有没给的，整段去掉；都给了，去掉括号留下内容。
    〔给了时的话｜没给时的话〕：参数都给了用前一半，否则用后一半。"""
    try:
        def opt(m):
            have, _, miss = m.group(1).partition("｜")
            names = re.findall(r"\{(.+?)\}", have)
            return have if all(str(args.get(n, "")).strip() for n in names) else miss
        tpl = re.sub(r"〔(.*?)〕", opt, tpl)
        return re.sub(r"\{(.+?)\}", lambda m: str(args.get(m.group(1), "")), tpl)
    except Exception:
        return tpl


def say_dur(sec):
    for u, k in (("天", 86400), ("小时", 3600), ("分钟", 60)):
        if sec >= k and sec % k == 0:
            return f"{sec // k} {u}"
    parts, rest = [], sec
    for u, k in (("天", 86400), ("小时", 3600), ("分钟", 60), ("秒", 1)):
        if rest >= k:
            parts.append(f"{rest // k} {u}")
            rest %= k
    return " ".join(parts) or "0 秒"


def say_step(s, D, bare=False):
    if s["t"] == "do":
        a = D.actions.get(s["name"], {})
        base = fill(a.get("say", ""), s["args"]) if a.get("say") else s["name"] + ("（" + "，".join(f"{k}={v}" for k, v in s["args"].items()) + "）" if s["args"] else "")
        return base if bare or not s["exp"] else f"{base} → {s['exp']}"
    if s["t"] == "look":
        q = D.queries.get(s["name"], {})
        base = fill(q.get("say", ""), s["args"]) if q.get("say") else s["name"] + ("（" + "，".join(f"{k}={v}" for k, v in s["args"].items()) + "）" if s["args"] else "")
        v = s["val"]
        tail = {"是": f"是「{v}」", "含": f"里有「{v}」", "不含": f"里没有「{v}」", "共": f"一共 {v}".rstrip("条 ") + " 条" if "条" in v or v.strip().isdigit() else f"一共 {v}",
                "依次": f"依次是 {v}", "为空": "是空的", "不小于": f"不小于 {v}", "不大于": f"不大于 {v}"}[s["op"]]
        return f"看{base}：{tail}"
    if s["t"] == "wait":
        return s.get("say") or "过了 " + say_dur(s["n"] * UNITS[s["unit"]])
    if s["t"] == "at":
        return "到了 " + s["when"][:16]
    if s["t"] == "restart":
        return "把程序关掉重开"
    if s["t"] == "fault":
        return "（这时候出了状况：" + (D.faults.get(s["name"], {}).get("say") or s["name"]) + "）"
    return "?"


def say_case(c, D):
    out, i, st = [], 0, c["steps"]
    while i < len(st):
        j = i
        while j < len(st) and st[j].get("grp") and st[j].get("grp") == st[i].get("grp"):
            j += 1
        if j - i > 4:
            out += [say_step(st[i], D), f"……（同样的做法一共 {j - i} 次）", say_step(st[j - 1], D)]
            i = j
        else:
            out.append(say_step(st[i], D))
            i += 1
    return "；".join(out)


# ───────────────────────── 跑 ─────────────────────────

class NullDriver:
    @staticmethod
    def do(action, args, ctx):
        return ""

    @staticmethod
    def look(query, args, ctx):
        return ""


def load_driver(path):
    path = pathlib.Path(path).resolve()
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("dl_driver", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def num(x):
    m = re.search(r"-?\d+(?:\.\d+)?", str(x))
    return float(m.group(0)) if m else None


def judge_look(s, got):
    op, val = s["op"], s["val"]
    lst = [str(x).strip() for x in got] if isinstance(got, (list, tuple)) else None
    text = "、".join(lst) if lst is not None else ("" if got is None else str(got).strip())
    if op == "是":
        return text == val or (num(val) is not None and re.fullmatch(r"-?\d+(\.\d+)?", val) and num(text) == num(val) and re.fullmatch(r"-?\d+(\.\d+)?", text or "x") is not None)
    if op == "含":
        return val in text
    if op == "不含":
        return val not in text
    if op == "为空":
        return text in ("", "0")
    if op == "共":
        n = int(num(val))
        if lst is not None:
            return len(lst) == n
        if isinstance(got, int):
            return got == n
        return len([l for l in text.splitlines() if l.strip()]) == n
    if op == "依次":
        want = [x.strip() for x in re.split("[、，,]", val) if x.strip()]
        have = lst if lst is not None else [l.strip() for l in text.splitlines() if l.strip()]
        return len(want) == len(have) and all(w in h for w, h in zip(want, have))
    if op in ("不小于", "不大于"):
        g = num(text)
        return g is not None and (g >= num(val) if op == "不小于" else g <= num(val))
    return False


def show(got):
    if isinstance(got, (list, tuple)):
        return "、".join(str(x) for x in got) if got else "（空）"
    return "（空）" if got in (None, "") else str(got)


def run_case(c, drv, D, invariants, inv_fail):
    tmp = tempfile.mkdtemp(prefix="dl-")
    now = datetime.datetime.strptime(D.start, "%Y-%m-%d %H:%M:%S")
    ctx = {"datadir": tmp, "now": D.start, "fault": None}
    fault = None
    try:
        if hasattr(drv, "setup"):
            drv.setup(ctx)
        for i, s in enumerate(c["steps"], 1):
            ctx["now"] = now.strftime("%Y-%m-%d %H:%M:%S")
            if s["t"] == "wait":
                now += datetime.timedelta(seconds=s["n"] * UNITS[s["unit"]])
            elif s["t"] == "at":
                now = datetime.datetime.strptime(s["when"], "%Y-%m-%d %H:%M:%S")
            elif s["t"] == "restart":
                if hasattr(drv, "restart"):
                    drv.restart(ctx)
            elif s["t"] == "fault":
                fault = s["name"]
            elif s["t"] == "do":
                ctx["fault"], fault = fault, None
                got = drv.do(s["name"], dict(s["args"]), ctx)
                ctx["fault"] = None
                if s["exp"] and str(got).strip() != s["exp"]:
                    return False, f"第 {i} 步「{say_step(s, D, bare=True)}」应该是「{s['exp']}」，实际是「{show(got)}」"
                for inv in invariants:
                    if inv["id"] in inv_fail:
                        continue
                    g = drv.look(inv["steps"][0]["name"], dict(inv["steps"][0]["args"]), ctx)
                    if not judge_look(inv["steps"][0], g):
                        inv_fail[inv["id"]] = f"在「{c['title'] or c['id']}」这个场景里，做完「{say_step(s, D, bare=True)}」之后就不成立了，实际是「{show(g)}」"
            elif s["t"] == "look":
                got = drv.look(s["name"], dict(s["args"]), ctx)
                if not judge_look(s, got):
                    return False, f"第 {i} 步「{say_step(s, D)}」不成立，实际是「{show(got)}」"
        return True, ""
    except Exception as e:
        return False, f"跑的时候出错：{type(e).__name__}: {e}"
    finally:
        try:
            if hasattr(drv, "teardown"):
                drv.teardown(ctx)
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)


def run_all(cases, drv, D):
    invs = [c for c in cases if c.get("invariant")]
    inv_fail, res, ran = {}, {}, 0
    for c in cases:
        if c.get("invariant"):
            continue
        res[c["id"]] = run_case(c, drv, D, invs, inv_fail)
        ran += 1
    for c in invs:
        res[c["id"]] = (c["id"] not in inv_fail and ran > 0, inv_fail.get(c["id"], "" if ran else "没有别的用例可以带着它查"))
    return res


def soft_cases(cases, D):
    """对着一个什么都不做的空驱动跑：能过的用例就是太软。"""
    res = run_all(cases, NullDriver, D)
    soft = [c for c in cases if res[c["id"]][0] and not c.get("invariant")]
    soft += [c for c in cases if not c.get("invariant") and not asserted(c["steps"]) and c not in soft]
    return soft


def run_manual(proj):
    d = proj / "tests" / "manual"
    out = []
    if not d.exists():
        return out
    sys.path.insert(0, str(proj))
    suite = unittest.defaultTestLoader.discover(str(d), pattern="test*.py", top_level_dir=str(d))

    def walk(s):
        for t in s:
            if isinstance(t, unittest.TestSuite):
                yield from walk(t)
            else:
                yield t
    for t in walk(suite):
        r = unittest.TestResult()
        t.run(r)
        doc = (getattr(t, "_testMethodDoc", None) or "").strip()
        m = re.match(r"^要求\s*(\d+)\s*[｜|]\s*(.+)", doc)
        bad = r.failures + r.errors
        lines = [l.strip() for l in doc.splitlines()[1:] if l.strip()]
        out.append({"id": (m.group(1) if m else "?") + ".手写." + t.id().split(".")[-1], "wish": int(m.group(1)) if m else None,
                    "title": m.group(2).strip() if m else t.id(), "say": "；".join(lines), "ok": r.wasSuccessful() and not r.skipped,
                    "fail": (bad[0][1].strip().splitlines()[-1] if bad else ("被跳过" if r.skipped else "")), "kind": "手写",
                    "nodoc": not m or not lines})
    return out


# ───────────────────────── 命令 ─────────────────────────

def design_path(proj):
    p = proj / "design" / "design.dl"
    if not p.exists():
        sys.exit(f"找不到 {p}")
    return p


# 这几种不管数量和时间的边界；套了别的形态（上限／时限／前提，或积累出来的）就不再提示“话里有数量”
QUIET_FORMS = ("例", "总是", "留存", "出错", "凡出错")


def gaps_and_hints(D, forms, cases, notes):
    gaps, hints = list(notes), []
    used_a, used_q, used_f, reached = set(), set(), set(), set()
    for c in cases:
        for s in c["steps"]:
            if s["t"] == "do":
                used_a.add(s["name"])
                if s["exp"]:
                    reached.add((s["name"], s["exp"]))
            elif s["t"] == "look":
                used_q.add(s["name"])
            elif s["t"] == "fault":
                used_f.add(s["name"])
    for w in D.wishes:
        if not w["forms"] and not w["others"]:
            gaps.append(f"要求 {w['n']}「{w['text'][:24]}」下面什么都没有：它还编不出用例")
    for a, ent in D.actions.items():
        if a not in used_a:
            gaps.append(f"动作「{a}」没有任何用例用到")
        for o in ent["outcomes"]:
            if a in used_a and (a, o) not in reached:
                gaps.append(f"动作「{a}」的结果「{o}」没有任何用例走到：什么情况下会这样？补一个例，或者它不该存在")
    for q in D.queries:
        if q not in used_q:
            gaps.append(f"查看「{q}」没有任何用例用到")
    for f in D.faults:
        if f not in used_f:
            gaps.append(f"故障「{f}」没有任何用例用到（出错／凡出错）")
    names = [f["name"] for w in D.wishes for f in w["forms"]]
    if D.data and "留存" not in names:
        gaps.append("声明了数据，却没有一条“留存”：关掉重开以后东西还在不在，没有人查")
    if "出错" not in names and "凡出错" not in names:
        gaps.append("没有一条“出错”或“凡出错”：出了问题该怎样，没有人查")
    if not any(n in names for n in ("上限", "时限", "前提")) :
        hints.append("没有用到 上限／时限／前提：和时间、先后、数量有关的要求，是不是都写成了例？能套形态的套形态，边界才会被自动测到")
    for w in D.wishes:
        fn = [f["name"] for f in w["forms"]]
        if re.search(r"\d|最多|至少|超过|不超过|以内|之内|之前|之后|每天|每周|每个月|过期|到期|上限", w["text"]) and not any(n not in QUIET_FORMS for n in fn) and not w["others"]:
            hints.append(f"要求 {w['n']} 的话里有数量或时间，下面却只有例：边界那一下（正好等于、差一点、多一点）有没有测到？")
        one_by_nature = any(n in fn for n in ("留存", "出错", "凡出错"))   # 这几种形态本来就只展开一个场景，没有“反过来”
        if w["weight"] == "很在意" and not one_by_nature and len([c for c in cases if c["wish"] == w["n"]]) + max(len(w["others"]), D.manual.get(w["n"], 0)) < 2:
            hints.append(f"要求 {w['n']} 是很在意的，却只有不到两个用例：反过来的情形（不该发生的时候确实没发生）测了吗？")
        if not w["mine"] and not w["quote"]:
            hints.append(f"要求 {w['n']} 不是“我定的”，却没有“原话：”")
    # 可能互相撞的要求：同一个动作，在两条要求里被期望出不同的结果
    # （只看每个用例“落点”的那一步：最后一个带期望的步骤，且它是动作）
    by = {}
    for c in cases:
        a = asserted(c["steps"])
        if a and a[-1]["t"] == "do" and not c.get("twin"):
            by.setdefault(a[-1]["name"], {}).setdefault(c["wish"], set()).add(a[-1]["exp"])
    done = {frozenset([w["n"], x]) for w in D.wishes for b in w["bumps"] for x in b["with"]}
    stated = {w["n"] for w in D.wishes if not w["mine"]}
    pairs = set()
    for a, m in by.items():
        for x, y in itertools.combinations(sorted(m), 2):
            if x in stated and y in stated and m[x] != m[y] and frozenset([x, y]) not in done:
                pairs.add((x, y, a))
    bumps = {}
    for x, y, a in sorted(pairs):
        bumps.setdefault((x, y), []).append("都管着：" + a)
    # 说同一样东西、又有一条说得很死（必须、一直、绝不……）：多半是“一律”撞上“例外”，字面上看不出来
    for (x, y), terms in word_pairs(D, done).items():
        bumps.setdefault((x, y), []).append("都说到：" + "、".join(terms))
    return gaps, hints, bumps


ABSOLUTE = re.compile(r"必须|一直|绝不|绝对|永远|千万|一律|只能|任何|从不|不许|决不|无论")


def word_pairs(D, done):
    """两条他说过的要求，提到同一个设计里的词（数据、动作、查看、参数的名字），其中至少一条话说得很死。
    只看不太常见的词：五条以上要求都提到的词不算。"""
    vocab = set()
    for name, d in D.data.items():
        vocab.add(name)
        vocab |= {t.strip() for t in re.split(r"[、，,；;：:（）()的和与]", d["say"]) if 2 <= len(t.strip()) <= 4}
    for name, a in list(D.actions.items()) + list(D.queries.items()):
        if len(name) >= 2:
            vocab.add(name)
        vocab |= {x for x in a["params"] if len(x) >= 2}
    ws = [w for w in D.wishes if not w["mine"]]
    said = {w["n"]: w["text"] + w["quote"] for w in ws}
    has = {n: {v for v in vocab if v in s} for n, s in said.items()}
    df = {}
    for g in has.values():
        for v in g:
            df[v] = df.get(v, 0) + 1
    out = {}
    for a, b in itertools.combinations(sorted(said), 2):
        if frozenset([a, b]) in done or not (ABSOLUTE.search(said[a]) or ABSOLUTE.search(said[b])):
            continue
        share = sorted(v for v in has[a] & has[b] if df[v] <= 5 and not any(v != u and v in u for u in has[a] & has[b]))
        if share:
            out[(a, b)] = share
    return out


def cmd_check(proj):
    D, forms = parse_design(design_path(proj))
    cases, notes = compile_cases(D, forms)
    gaps, hints, bumps = gaps_and_hints(D, forms, cases, notes)
    clashes = find_clashes(cases)
    print(f"系统：{D.name}　要求 {len(D.wishes)} 条（很在意 {sum(w['weight'] == '很在意' for w in D.wishes)}，我定的 {sum(w['mine'] for w in D.wishes)}）　用例 {len(cases)} 个")
    print(f"\n问题（{len(D.problems) + len(clashes)}）—— 现在就改")
    for p in D.problems:
        print("  ✘ " + p)
    for a, b, s, e1, e2 in clashes:
        print(f"  ✘ 打架：用例 {a['id']} 和 {b['id']} 走的步骤一模一样，「{say_step(s, D, bare=True)}」一个要「{e1}」一个要「{e2}」。两条要求不能都成立：问人留哪条")
    print(f"\n还缺（{len(gaps)}）—— 交去实现之前要清空：补上，或者去掉声明")
    for g in gaps:
        print("  · " + g)
    print(f"\n撞一撞（{len(bumps)} 对）—— 对每一对想一个两条同时管得着的场景：结果说得清吗？")
    for (x, y), why in bumps.items():
        print(f"  · 要求 {x} × 要求 {y}（{'；'.join(why)}）")
    if bumps:
        print("    “都说到”的：拿一条说得很死的，放进另一条的场景里，还成立吗？（“必须连续”遇上“插一章叫 12.5”）")
        print("    说得清：在其中一条下面写一行“撞 另一条的编号：这种时候怎样”，最好再加一个例。说不清又有一条是很在意的：拿这个场景去问人")
    print(f"\n提示（{len(hints)}）")
    for h in hints:
        print("  · " + h)
    return 1 if D.problems or clashes else 0


def cmd_cases(proj):
    D, forms = parse_design(design_path(proj))
    if D.problems:
        for p in D.problems:
            print("✘ " + p)
        sys.exit("设计文件还有问题，先 check")
    cases, notes = compile_cases(D, forms)
    out = proj / "design" / "cases.json"
    old = json.loads(out.read_text()) if out.exists() else None
    hashes = {str(w["n"]): wish_hash(w) for w in D.wishes}
    out.write_text(json.dumps({"system": D.name, "hashes": hashes, "cases": cases}, ensure_ascii=False, indent=1))
    lines = [f"# {D.name}：编译出来的用例\n", "由 dl.py cases 生成，不要手改；要改就改 design.dl 再编译。\n"]
    for w in D.wishes:
        lines.append(f"\n## 要求 {w['n']}（{w['weight']}{'，我定的' if w['mine'] else ''}）：{w['text']}\n")
        for c in [c for c in cases if c["wish"] == w["n"]]:
            lines.append(f"- `{c['id']}` {c['title']}〔{c['kind']}·{c['form']}〕\n  " + say_case(c, D))
        for o in w["others"]:
            lines.append(f"- 〔要手写〕其他：{o['text']}")
    (proj / "design" / "cases.md").write_text("\n".join(lines) + "\n")
    print(f"用例 {len(cases)} 个 → {out}，读起来的样子在 design/cases.md")
    for n in notes:
        print("  还缺：" + n)
    soft = soft_cases(cases, D)
    print(f"\n太软的用例（{len(soft)}）—— 一个什么都不做的程序也能过，等于没测：")
    for c in soft:
        print(f"  · {c['id']} {c['title']}：加一步正面的检查（看得到某样东西、某个动作成功）")
    others = [(w["n"], o["text"]) for w in D.wishes for o in w["others"]]
    left, seen = [], dict(D.manual)
    for n, t in others:
        if seen.get(n, 0) > 0:
            seen[n] -= 1
        else:
            left.append((n, t))
    print(f"\n要手写的（还差 {len(left)}，共 {len(others)}）—— 每条在 tests/manual/ 里写一个测试，文档串第一行“要求 N｜一句话”，下面几行用人话写场景和期望：")
    for n, t in left:
        print(f"  · 要求 {n}：{t}")
    if old:
        oid, nid = {c["id"]: c for c in old["cases"]}, {c["id"]: c for c in cases}
        add, gone = sorted(set(nid) - set(oid)), sorted(set(oid) - set(nid))
        chg = sorted(i for i in set(nid) & set(oid) if nid[i]["steps"] != oid[i]["steps"])
        moved = sorted(n for n in hashes if n in old.get("hashes", {}) and old["hashes"][n] != hashes[n])
        if add or gone or chg or moved:
            print(f"\n和上一次编译比：新增 {len(add)}，没了 {len(gone)}，变了 {len(chg)}")
            for tag, ids in (("新增", add), ("没了", gone), ("变了", chg)):
                if ids:
                    print(f"  {tag}：" + "、".join(ids))
            if moved:
                print("  这些要求改过了，它们下面的手写测试要重看：要求 " + "、".join(moved))
    return 0


def tally(cases, manual):
    t = {"固定形态": 0, "例子直译": 0, "手写": len(manual)}
    by = {}
    for c in cases:
        t[c["kind"]] = t.get(c["kind"], 0) + 1
        by[c["form"]] = by.get(c["form"], 0) + 1
    return t, by


def cmd_run(proj, driver=None):
    D, forms = parse_design(design_path(proj))
    if D.problems:
        sys.exit("设计文件还有问题，先 check")
    cases, notes = compile_cases(D, forms)
    saved = proj / "design" / "cases.json"
    if not saved.exists() or json.loads(saved.read_text())["cases"] != json.loads(json.dumps(cases, ensure_ascii=False)):
        sys.exit("design.dl 在上次编译之后改过了：先跑 dl.py cases，看它报的差别")
    drv = load_driver(driver or proj / "driver.py")
    res = run_all(cases, drv, D)
    manual = run_manual(proj)
    rows = [dict(id=c["id"], wish=c["wish"], title=c["title"], say=say_case(c, D), ok=res[c["id"]][0], fail=res[c["id"]][1], kind=c["kind"], form=c["form"]) for c in cases]
    rows += [dict(m, form="手写") for m in manual]
    total, passed = len(rows), sum(r["ok"] for r in rows)

    def block(w):
        mine = [r for r in rows if r["wish"] == w["n"]]
        ok = sum(r["ok"] for r in mine)
        state = "没有测到" if not mine else ("都对上了" if ok == len(mine) else f"{len(mine) - ok} 个场景没对上")
        out = [f"### {w['text']}", f"结果：试了 {len(mine)} 个场景，{state}。"]
        if w["quote"]:
            out.append(f"你当时说的是：「{w['quote']}」")
        for b in w["bumps"]:
            if b["text"]:
                out.append(f"说明：{b['text']}")
        for r in mine:
            mark = "✔" if r["ok"] else "✘"
            head = f"{r['title']}：" if r["title"] else ""
            out.append(f"- {mark} {head}{r['say']}" + ("" if r["ok"] else f"\n  　没对上：{r['fail']}"))
        return "\n".join(out) + "\n"

    stated = [w for w in D.wishes if not w["mine"]]
    mine_w = [w for w in D.wishes if w["mine"]]
    L = [f"# 测试报告：{D.name}", "", D.about, "",
         f"这份报告是对着做出来的程序实际跑出来的：一共试了 {total} 个场景，{passed} 个和预期一致" + ("。" if passed == total else f"，{total - passed} 个不一致（下面标 ✘ 的）。"),
         "每一条先写你要的是什么，再列出试过的场景：做了什么 → 程序给出什么。✔ 是程序的表现和这里写的一致。", ""]
    for title, ws in (("## 一、你最在意的", [w for w in stated if w["weight"] == "很在意"]),
                      ("## 二、你提过的其他要求", [w for w in stated if w["weight"] != "很在意"]),
                      ("## 三、你没提、我替你定下的", mine_w)):
        if ws:
            L += [title, ""] + [block(w) for w in ws]
    if D.notdo:
        L += ["## 四、这次没做的", ""] + [f"- {x}" for x in D.notdo] + [""]
    report = proj / "report.md"
    report.write_text("\n".join(L))
    t, by = tally(cases, manual)
    (proj / "design" / "results.json").write_text(json.dumps({"rows": rows, "tally": t, "by_form": by}, ensure_ascii=False, indent=1))

    print(f"跑了 {total} 个：通过 {passed}，没过 {total - passed} → {report}")
    for r in rows:
        if not r["ok"]:
            print(f"  ✘ {r['id']} {r['title']}：{r['fail']}")
    print(f"用例来历：固定形态展开 {t['固定形态']}，设计里的例子直译 {t['例子直译']}，手写 {t['手写']}　（按形态：" + "、".join(f"{k} {v}" for k, v in sorted(by.items())) + "）")
    # 能不能交
    gaps, hints, bumps = gaps_and_hints(D, forms, cases, notes)
    block_ = []
    if passed < total:
        block_.append(f"{total - passed} 个场景没过")
    for w in D.wishes:
        if not [r for r in rows if r["wish"] == w["n"]]:
            block_.append(f"要求 {w['n']} 一个跑过的场景都没有")
        need = len(w["others"])
        have = len([m for m in manual if m["wish"] == w["n"]])
        if have < need:
            block_.append(f"要求 {w['n']} 有 {need} 条“其他”，手写测试只有 {have} 个")
    for m in manual:
        if m["nodoc"]:
            block_.append(f"手写测试 {m['id']} 的文档串不合格式（第一行“要求 N｜一句话”，下面用人话写场景和期望），报告里没法说它测了什么")
    if gaps:
        block_.append(f"check 的“还缺”还有 {len(gaps)} 条")
    soft = soft_cases(cases, D)
    if soft:
        block_.append(f"{len(soft)} 个用例太软：" + "、".join(c["id"] for c in soft))
    print("\n能不能交：" + ("能。" if not block_ else "还不能 ——"))
    for b in block_:
        print("  · " + b)
    return 1 if block_ else 0


def cmd_finish(proj):
    D, forms = parse_design(design_path(proj))
    cases, _ = compile_cases(D, forms)
    manual = run_manual(proj)
    t, by = tally(cases, manual)
    run = proj.resolve().name
    today = datetime.date.today().isoformat()
    STORE.mkdir(exist_ok=True)
    with open(STORE / "usage.jsonl", "a") as f:
        f.write(json.dumps({"run": run, "date": today, "system": D.name, "wishes": len(D.wishes), "tally": t, "by_form": by}, ensure_ascii=False) + "\n")
    n_mis = 0
    with open(STORE / "misfits.jsonl", "a") as f:
        for w in D.wishes:
            for o in w["others"]:
                tests = [m["title"] for m in manual if m["wish"] == w["n"]]
                f.write(json.dumps({"run": run, "date": today, "wish": w["text"], "other": o["text"], "tests": tests}, ensure_ascii=False) + "\n")
                n_mis += 1
    gp = proj / "design" / "gaps.md"
    early = []
    if gp.exists():
        for line in gp.read_text().splitlines():
            m = re.match(r"^\s*[-*]?\s*下次早问[：:]\s*(.+)$", line)
            if m:
                early.append(m.group(1).strip())
    if early:
        with open(STORE / "probes.md", "a") as f:
            for e in early:
                f.write(f"- {e}　〔{run}，{today}〕\n")
    print(f"记进 store/：usage 1 行（固定形态 {t['固定形态']}，例子直译 {t['例子直译']}，手写 {t['手写']}）；套不上形态的 {n_mis} 条 → misfits.jsonl；下次早问 {len(early)} 条 → probes.md")
    print("接下来照 SKILL.md“积累”一节：读 misfits.jsonl，同一类出现两次的，写成 store/forms/ 里的一个新形态。")
    return 0


def cmd_forms():
    for name, f in load_forms().items():
        print(f"【{name}】〔{f['src']}〕\n  " + f["doc"].replace("\n", "\n  ") + "\n")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["forms"]:
        sys.exit(cmd_forms())
    if len(a) < 2 or a[0] not in ("check", "cases", "run", "finish"):
        sys.exit(__doc__)
    proj = pathlib.Path(a[1])
    sys.exit({"check": cmd_check, "cases": cmd_cases, "run": cmd_run, "finish": cmd_finish}[a[0]](proj))
