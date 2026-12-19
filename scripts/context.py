#!/usr/bin/env python3
"""一条场景没过、一处结构对不上时，把“这一处为什么是这样”摆到一起：架构模型里的那几行、设计模型里对着的那几行、
提议.md 和 偏好.md 里提到它们的条目，末尾是按角色能做什么。只读、不求解、不判对错。

用法：context.py 设计.als 架构.als 名字… [--notes 文件…]
  名字     gen_goals.py 的目标名（走借书_链_借书_3、…_2与3、…_3_判_X_1），或两份模型里任何一个有定义的名字
           （pred、fun、assert、fact、sig、原子）。目标名前面带的序号（003_）会去掉。
  --notes  另外要翻的文件（实现约定.md 之类）。缺省翻设计模型旁边的 提议.md、偏好.md，有哪份翻哪份。

怎么找的（都按名字，没有对照表）：
  架构这边  目标点到的链的那几行，和这几行一层层调到的 判_ / fun。
  设计那边  架构里前提带着这个入口、这个返回码的断言，体里提到的设计模型的名字（多数断言都带的那些不算，比如 inv）；
            设计模型里提到这些名字的行，和这些行调到的 pred / fun。
  条目      提议.md 按 “## ” 分条，偏好.md 按空行分段，提到上面任何一个名字的就列出来；带“状态”的行照抄。
找不到对着的设计名字、没有条目提到，都照实说，不猜。按名字找有它的边：条目里只用人话、没写模型里的名字的，找不到。"""
import argparse, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib, gen_goals

WORD = r"[^\s\[\](){}.,:|=<>+\-&!#'@~*^/;]+"
KEY = set("""abstract after all always and as assert before but check disj else enum eventually exactly expect extends fact for fun
historically iden iff implies in Int let lone module no none not once one open or pred releases run seq set sig since some String
steps sum this triggered univ until var plus minus mul div rem""".split())


class Model:
    def __init__(self, path):
        self.path = pathlib.Path(path); self.text = self.path.read_text()
        self.raw = self.text.splitlines(); self.masked = alloy_lib.mask_comments(self.text)
        self.mlines = self.masked.splitlines() + [""] * (len(self.raw) - len(self.masked.splitlines()))
        self.blocks, self.atoms = {}, {}            # 名 → (类, 起行, 止行)；名 → 声明所在行
        starts = [0]
        for l in self.text.splitlines(True): starts.append(starts[-1] + len(l))
        self.starts = starts
        for m in re.finditer(rf"^[ \t]*(pred|fun|assert|fact)\s+([^\s\[{{:]+)[^{{\n]*\{{", self.masked, re.M):
            end = alloy_lib.body_end(self.masked, m.end() - 1)
            self.blocks[m.group(2)] = (m.group(1), self.line_of(m.start()), self.line_of(end - 1), m.end(), end - 1)
        for m in re.finditer(r"^[ \t]*((?:var |abstract |one |lone |some )*)sig\s+([^{]+?)\s*(?:extends\b[^{]*|in\b[^{]*)?\{", self.masked, re.M):
            for n in m.group(2).split(","):
                if n.strip(): self.atoms[n.strip()] = self.line_of(m.start(2))
        self.names = set(self.blocks) | set(self.atoms)
        self.short = {}                              # Borrow.outcome 也认 outcome
        for n in self.blocks:
            if "." in n: self.short.setdefault(n.split(".")[-1], n)

    def line_of(self, pos):
        lo, hi = 0, len(self.starts) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            lo, hi = (mid, hi) if self.starts[mid] <= pos else (lo, mid)
        return lo

    def words(self, text):
        out = set()
        for w in re.findall(WORD, text):
            if w in self.names: out.add(w)
            elif w in self.short: out.add(self.short[w])
        return out

    def body(self, name):
        _, _, _, a, b = self.blocks[name]; return self.masked[a:b]

    def rows(self, name):
        """块体里一行一条：[(行号, 去注释的这一行在体里的部分)]。"""
        _, _, _, a, b = self.blocks[name]; out = []
        for i in range(self.line_of(a), self.line_of(b) + 1):
            seg = self.masked[max(a, self.starts[i]):min(b, self.starts[i + 1])].strip()
            if seg: out.append((i, seg))
        return out

    def reach(self, seeds):
        seen, todo = set(), list(seeds)
        while todo:
            n = todo.pop()
            if n in seen: continue
            seen.add(n)
            if n in self.blocks and self.blocks[n][0] in ("pred", "fun"): todo += self.words(self.body(n)) - seen
        return seen

    def above(self, i):
        """第 i 行正上方连着的整行注释。"""
        j = i
        while j > 0 and self.raw[j - 1].strip().startswith(("--", "//")): j -= 1
        return list(range(j, i))

    def show(self, idx, mark=()):
        return [f"  {'>' if i in mark else ' '} {i + 1:>4}  {self.raw[i].rstrip()}" for i in idx]

    def decl(self, name):
        """名字的声明：块不超过 8 行就整块，否则只给头一行；带上方的注释。"""
        if name in self.blocks:
            _, a, b = self.blocks[name][:3]
            return self.above(a) + (list(range(a, b + 1)) if b - a < 8 else [a])
        a = self.atoms[name]; return self.above(a) + [a]


def parse_goal(name, arch):
    """目标名 → (走X, 链, [分支号], 判_名 或 None)；不是目标名返回 None。"""
    ws = sorted((n for n in arch.blocks if n.startswith("走") and name.startswith(n + "_")), key=len, reverse=True)
    for w in ws:
        rest = name[len(w) + 1:]
        for c in sorted((n for n in arch.blocks if n.startswith("链_") and rest.startswith(n + "_")), key=len, reverse=True):
            m = re.fullmatch(r"(\d+)与(\d+)|(\d+)(?:_(判_.+)_\d+)?", rest[len(c) + 1:])
            if m: return w, c, [int(x) for x in (m.group(1), m.group(2), m.group(3)) if x], m.group(4)
        return w, None, [], None
    return None


def entries(path):
    """笔记按条切：有 “## ” 的按它切，没有的按空行切。[(标题或 None, [行])]。"""
    L = path.read_text().splitlines()
    if any(l.startswith("## ") for l in L):
        out, cur = [], None
        for l in L:
            if l.startswith("## "): cur = (l[3:].strip(), []); out.append(cur)
            elif cur: cur[1].append(l)
        return out
    out, cur = [], []
    for l in L + [""]:
        if l.strip(): cur.append(l)
        elif cur: out.append((None, cur)); cur = []
    return out


def mentions(line, names, short=True):
    hit = set()
    for n in names:
        for k in ({n, n.split(".")[-1]} if short else {n}):
            if len(k) < 3 and k.isascii(): continue
            if re.search(rf"(?<![A-Za-z0-9_]){re.escape(k)}(?![A-Za-z0-9_])", line) if k.isascii() else k in line: hit.add(n)
    return hit


def one(name, design, arch, notes, goals):
    out = [f"═════ {name} ═════"]
    g = goals.get(name) or goals.get(re.sub(r"^\d+_", "", name))
    if g: name = g[0]
    seeds_a, seeds_d, marks, show_a = set(), set(), set(), []
    core = set()                                  # 拿去翻笔记的名字：只要这一处自己的，不要一路调下去的
    codes, entry = set(), set()
    pg = parse_goal(name, arch) if g else None
    if g:
        out.append(f"目标（{g[1]}）：{g[2]}")
        w, c, ks, guard = pg
        seeds_a |= {w}; entry = set(re.findall(r"\.入'\s*(?:=|in)\s*(\w+)", arch.body(w)))
        if c:
            rows = arch.rows(c); last = max(ks)
            idx = [i for i, _ in rows[:last]]; marks = {rows[k - 1][0] for k in ks if k <= len(rows)}
            show_a = arch.above(arch.blocks[c][1]) + [arch.blocks[c][1]] + idx
            for k in ks:
                seg = rows[k - 1][1]; seeds_a |= arch.words(seg); core |= arch.words(seg) | {c}
                codes |= arch.words(re.sub(r"^else\s+", "", seg).split("=>")[-1]) & set(arch.atoms)
            for _, seg in rows[:last]: seeds_a |= arch.words(seg.split("=>")[0])
            what = (f"第 {ks[0]} 行和第 {ks[1]} 行的条件同时成立：模型说先写的那一行赢" if len(ks) == 2
                    else f"走到第 {ks[0]} 行：前面 {ks[0] - 1} 行的条件都不成立" + (f"，{guard} 的条件照目标摆" if guard else ""))
            out.append(f"架构模型 {arch.path.name}，{c}（一行一个分支，先写的先判）。{what}。")
            if guard: seeds_a.add(guard); core.add(guard)
        else:
            show_a = arch.decl(w); out.append(f"架构模型 {arch.path.name}，入口 {w}（没有判断链）。")
            core |= entry | (arch.words(arch.body(w)) & set(arch.atoms))
    elif name in arch.names or name in arch.short:
        n = name if name in arch.names else arch.short[name]
        seeds_a.add(n); core.add(n); show_a = arch.decl(n); out.append(f"架构模型 {arch.path.name} 里的 {n}：")
        if n in arch.atoms: codes.add(n)
    elif name in design.names or name in design.short:
        seeds_d.add(name if name in design.names else design.short[name])
    else:
        return out + ["  不是目标名（gen_goals.py --list 看全部），两份模型里也没有叫这个的 pred / fun / assert / fact / sig。"], False
    ra = arch.reach(seeds_a - ({pg[0]} if pg and pg[1] else set())) | seeds_a      # 有链时不从 走X 的整个体往下找：那是整个入口，不是这一行
    out += arch.show(show_a, marks)
    more = sorted(n for n in ra - seeds_a | (seeds_a & set(arch.blocks)) if n in arch.blocks and arch.blocks[n][1] not in show_a and arch.blocks[n][0] in ("pred", "fun")
                  and not n.startswith(("走", "链_")))
    for n in more:
        out += [f"  调到的 {n}："] + arch.show(arch.decl(n))
    # 过到设计那边：前提带这个入口、这个返回码的断言提到的设计名字
    asserts = [n for n, b in arch.blocks.items() if b[0] == "assert"]
    if seeds_a and asserts:
        common = {w for w in design.names if sum(w in design.words(arch.body(a)) for a in asserts) * 2 > len(asserts)}
        def has(a, ws): return any(re.search(rf"(?<![\w]){re.escape(x)}(?![\w])", arch.body(a)) for x in ws)
        via = [a for a in asserts if (codes and has(a, codes) and (not entry or has(a, entry))) or (not codes and entry and has(a, entry))
               or (name in arch.blocks and a == name)]
        group = [x for x in asserts if has(x, entry)] if entry else asserts      # 同一个入口的断言里比：别的入口也给这个回答，不妨碍它是这一行的
        cnt = lambda w: sum(w in design.words(arch.body(x)) for x in group)
        for a in via: seeds_d |= {w for w in design.words(arch.body(a)) - common if cnt(w) <= len(via)}   # 只在这几条断言里出现的名字才算对着这一处
        if via: out.append("对着设计的断言（refine.py 查的）：" + "、".join(via))
        elif g: out.append("  架构里没有哪条断言的前提带着这个入口和返回码：对着设计的哪一处，这里找不出来。")
        if via and not seeds_d: out.append("  这几条断言里没有只属于这一处的设计名字（回答没写进断言，或几个返回码对着同一个回答）：设计那边要自己找。")
    core |= seeds_d
    if seeds_d:
        out.append(f"设计模型 {design.path.name}，提到 {'、'.join(sorted(seeds_d))} 的地方：")
        cmd = {i for x, y in alloy_lib.command_spans(design.text) for i in range(design.line_of(x), design.line_of(max(x, y - 1)) + 1)}
        own = {design.atoms[n] for n in seeds_d if n in design.atoms} | {design.blocks[n][1] for n in seeds_d if n in design.blocks}
        hits = [i for i, ml in enumerate(design.mlines) if mentions(ml, seeds_d) and i not in cmd and i not in own]
        shown, called = set(), set()
        for n in sorted(seeds_d): shown |= set(design.decl(n))
        for i in hits:
            blk = [(n, b) for n, b in design.blocks.items() if b[1] <= i <= b[2]]
            if blk:                                   # 块里的一行：带上块头、头上的注释、它前面的各行（先后就在这里）
                n, b = blk[0]; shown |= set(design.above(b[1])) | set(range(b[1], i + 1))
            else: shown.add(i)
            called |= design.words(design.mlines[i]) - seeds_d
            if blk: core.add(blk[0][0])
            if blk: core |= {w for w in design.words(design.mlines[i]) if w in design.blocks and design.blocks[w][0] in ("pred", "fun") and w != blk[0][0]}
        out += design.show(sorted(shown), set(hits))
        ncmd = sum(1 for i in cmd if mentions(design.mlines[i], seeds_d))
        core |= {m.group(1) for i in cmd if mentions(design.mlines[i], seeds_d) for m in [re.match(r"\s*(?:run|check)\s+([^\s{]+)", design.mlines[i])] if m}
        if ncmd: out.append(f"  另有 {ncmd} 行 run / check 提到（设计模型自己钉着它的场景和检查；改了先后，这些会先变）")
        rd = design.reach({n for n in called if n in design.blocks and design.blocks[n][0] in ("pred", "fun")})
        rest = sorted((n for n in rd if n in design.blocks and design.blocks[n][1] not in shown and design.blocks[n][0] in ("pred", "fun")), key=lambda n: design.blocks[n][1])
        if rest:
            out.append("  这几行调到的：")
            for n in rest: out += design.show(design.decl(n))
        seeds_d = rd | seeds_d
    names = {n for n in core | codes if n not in KEY and not n.startswith("走") and len(n) > 1}
    out.append("翻笔记用的名字：" + "、".join(sorted(names)))
    for p in notes:
        es = entries(p); hits = []
        for title, L in es:
            hit = [j for j, l in enumerate(L) if mentions(l, names, False)]
            if hit or (title and mentions(title, names, False)): hits.append((title, L, hit))
        out.append(f"{p.name}：{len(es)} 条里 {len(hits)} 条提到这些名字（按名字找的；只用人话写、没写模型里名字的条目找不到，所以其余的也要读）")
        for title, L, hit in hits:
            out.append(f"  ▸ {title or L[0][:60]}")
            last = None
            for j in hit[:6]:
                st = next((L[k].strip() for k in range(j, -1, -1) if re.match(r"\s*\**状态", L[k]) or L[k].startswith("#")), None)
                st = st if st and not st.startswith("#") else next((l.strip() for l in L[:j] if re.match(r"\s*\**状态", l) and not any(x.startswith("#") for x in L[:j])), None)
                if st and st != last and st != L[j].strip():
                    out.append(f"      {st[:200]}" + ("　← 否掉过的，不要再提一遍" if "否了" in st else "　← 人还没同意，不要当成人说过的话往上搭" if "待答" in st else ""))
                    last = st
                out.append(f"      {L[j].strip()[:300]}")
            if len(hit) > 6: out.append(f"      …另有 {len(hit) - 6} 行提到")
    if not notes: out.append("设计模型旁边没有 提议.md、偏好.md。")
    out += ["接下来能做什么（references/code.md）：",
            "  · 程序和架构模型不一样：这是两份描述之间的差别，哪一边都可能错。说清是哪两处、各自从哪来。",
            "  · 设计模型不许改。它说的做不到，或它没说到：报上去（不一致在哪、你会怎么定、为什么），不要自己定了往下做。",
            "  · 架构模型里归实现方定的（一个名字、两个检查的先后、一张表放哪）：出一份改架构模型的 diff，精化重查过了再让代码依赖它。",
            "  · 上面列出的条目里否掉的不要再提；待答的是前一个 agent 的读法，照模型里现在的写法做，放进下一次的通知。"]
    return out, True


def main():
    ap = argparse.ArgumentParser(description="一个目标或一个名字为什么是这样：模型里的行、对着的设计、提议和偏好里的条目")
    ap.add_argument("design"); ap.add_argument("arch"); ap.add_argument("names", nargs="+"); ap.add_argument("--notes", nargs="+", default=[])
    a = ap.parse_args()
    design, arch = Model(a.design), Model(a.arch)
    notes = [p for p in (design.path.parent / "提议.md", design.path.parent / "偏好.md") if p.exists()] + [pathlib.Path(p) for p in a.notes]
    miss = [str(p) for p in notes if not p.exists()]
    if miss: sys.exit("没有这些文件：" + "、".join(miss))
    gen_goals.load(arch.text)
    goals = {g[0]: g for g in gen_goals.goals()}
    ok = True
    for n in a.names:
        lines, found = one(n, design, arch, notes, goals)
        print("\n".join(lines)); print(); ok &= found
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
