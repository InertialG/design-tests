"""新指纹的原型：sig 的字段、fact 按引用切开；声明过的名字按出现次序换成编号（改名不作废）。只算文本，不求解。"""
import hashlib, re, sys, pathlib
sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[4] / 'scripts'))
import alloy_lib, behave, loosen
TOK = loosen.TOK
TEMPORAL = {"always", "eventually", "after", "until", "once", "before", "historically", "since", "releases", "triggered"}
SIG = re.compile(r"^((?:(?:abstract|one|lone|some|var|private)\s+)*)sig\s+([^{]*?)\{", re.M)


def fields_of(body):
    out, pend = [], []
    for seg in behave.split_top_char(body, ","):
        seg = " ".join(seg.split())
        if not seg: continue
        if ":" not in seg: pend.append(seg); continue
        left, typ = seg.split(":", 1)
        names = pend + [left]; pend = []
        names = [TOK.findall(n)[-1] for n in names if TOK.findall(n)]
        var = bool(re.match(r"\s*var\b", " ".join([seg] if not out else [seg])) or re.match(r"var\b", left.strip()))
        t = typ.strip()
        free = (t.startswith(("set ", "lone ", "seq ")) or "->" in t) and not re.search(r"\b(one|some)\b", t)
        out.append({"名": names, "文": seg, "型": t, "松": free})
    return out


class Cut2:
    def __init__(self, text, slice_=True, alpha=True):
        self.slice_, self.alpha = slice_, alpha
        m_ = alloy_lib.mask_comments(text)
        spans = [(a, b, "cmd", None, None) for a, b in alloy_lib.command_spans(text)]
        for m in re.finditer(rf"^(fun|pred|assert)\s+({behave.ID})", m_, re.M):
            k = m_.find("{", m.end())
            if k >= 0: spans.append((m.start(), alloy_lib.body_end(m_, k), m.group(1), m.group(2), None))
        for m in re.finditer(r"^fact\b[^{\n]*\{", m_, re.M):
            spans.append((m.start(), alloy_lib.body_end(m_, m.end() - 1), "fact", None, None))
        for m in SIG.finditer(m_):
            e = alloy_lib.body_end(m_, m.end() - 1)
            k = e
            while k < len(m_) and m_[k] in " \t\n": k += 1
            app = None
            if k < len(m_) and m_[k] == "{":
                e2 = alloy_lib.body_end(m_, k); app = " ".join(m_[k:e2].split()); e_all = e2
            else: e_all = e
            head = " ".join(m.group(2).split())
            hm = re.split(r"\s+(extends|in)\s+", head, 1)
            names = [x.strip() for x in hm[0].split(",")]
            parents = TOK.findall(hm[2]) if len(hm) == 3 else []
            spans.append((m.start(), e_all, "sig", None, {"名": names, "父": parents, "头": " ".join((m.group(1) + " sig " + head).split()), "字段": fields_of(m_[m.end():e - 1]), "附": app}))
        self.defs, self.asserts, self.cmds, self.facts, self.sigs, rest, at, self.order = {}, {}, [], [], [], [], 0, {}
        for a, b, kind, name, extra in sorted(spans, key=lambda s: (s[0], -s[1])):
            if a < at: continue
            rest.append(m_[at:a]); at = b
            s = " ".join(m_[a:b].split())
            if kind == "cmd": self.cmds.append(s)
            elif kind == "assert": self.asserts[name] = self.asserts.get(name, "") + "\n" + s
            elif kind == "fact": self.facts.append((a, s))
            elif kind == "sig": extra["位"] = a; self.sigs.append(extra)
            else: self.defs[name] = self.defs.get(name, "") + "\n" + s; self.order.setdefault(name, a)
        rest.append(m_[at:])
        self.rest = " ".join("".join(rest).split())
        self.refs = {n: set(TOK.findall(s)) & set(self.defs) for n, s in self.defs.items()}
        self.whole = all(TOK.fullmatch(n) for n in self.defs)
        self.signames = {n for s in self.sigs for n in s["名"]}
        self.fieldnames = {n for s in self.sigs for f in s["字段"] for n in f["名"]}
        self.varnames = {n for s in self.sigs for f in s["字段"] if f["文"].startswith("var ") for n in f["名"]} | {n for s in self.sigs if re.search(r"\bvar\b", s["头"].split(" sig ")[0] + " ") for n in s["名"]}
        self.declared = self.signames | self.fieldnames | set(self.defs) | set(self.asserts)
        self.root_old = None

    def close(self, words):
        seen, todo = set(), [w for w in set(words) if w in self.defs]
        while todo:
            n = todo.pop()
            if n not in seen: seen.add(n); todo += self.refs[n] - seen
        return seen

    def key(self, idx):
        cmd = self.cmds[idx]
        m = re.match(rf"check\s+({behave.ID})", cmd)
        a = self.asserts.get(m.group(1), "") if m else ""
        everything = not self.slice_ or not self.whole
        W = set(TOK.findall(self.rest + " " + cmd + " " + a))
        defs, sigs, flds, facts = set(), set(), set(), set()       # 取进来的：def 名、sig 序号、(sig 序号, 字段序号)、fact 序号
        ftoks = []
        for _, s in self.facts:
            t = set(TOK.findall(s)); d = self.close(t)
            for n in d: t |= set(TOK.findall(self.defs[n]))
            ftoks.append(t)
        if everything:
            defs, sigs, facts = set(self.defs) if not self.whole else None, set(range(len(self.sigs))), set(range(len(self.facts)))
            flds = {(i, j) for i, s in enumerate(self.sigs) for j in range(len(s["字段"]))}
            W2 = set(W)
            for _, s in self.facts: W2 |= set(TOK.findall(s))
            for s in self.sigs: W2 |= set(TOK.findall(s["头"] + " " + (s["附"] or "") + " " + " ".join(f["文"] for f in s["字段"])))
            if defs is None: defs = self.close(W2)
        else:
            changed = True
            while changed:
                changed = False
                for n in self.close(W) - defs:
                    defs.add(n); W |= set(TOK.findall(self.defs[n])); changed = True
                for i, s in enumerate(self.sigs):
                    if i not in sigs and (set(s["名"]) & W or any(p in W and self._in(p, sigs) for p in s["父"])):
                        sigs.add(i); W |= set(TOK.findall(s["头"] + " " + (s["附"] or ""))); changed = True
                    if i in sigs:
                        for j, f in enumerate(s["字段"]):
                            if (i, j) not in flds and (set(f["名"]) & W or not f["松"] or s["附"]):
                                flds.add((i, j)); W |= set(TOK.findall(f["文"])); changed = True
                sym = {n for i in sigs for n in self.sigs[i]["名"]} | {n for i, j in flds for n in self.sigs[i]["字段"][j]["名"]}
                for k, t in enumerate(ftoks):
                    if k in facts: continue
                    mine = t & (self.signames | self.fieldnames)
                    timed = bool(t & TEMPORAL) or "'" in self.facts[k][1] or bool(t & self.varnames)
                    if mine & sym or not mine or timed:
                        facts.add(k); W |= t; changed = True
            mat = " ".join([self.rest, cmd, a] + [self.defs[n] for n in defs] + [self.facts[k][1] for k in facts] + [self.sigs[i]["头"] + (self.sigs[i]["附"] or "") for i in sigs])
            if re.search(r"\b(univ|iden)\b|\*\s*[\w(~^]", mat):
                self.slice_ = False; r = self.key(idx); self.slice_ = True; return r
        parts = [(-1, self.rest)]
        for i in sorted(sigs):
            s = self.sigs[i]
            parts.append((s["位"], s["头"] + " { " + " , ".join(f["文"] for j, f in enumerate(s["字段"]) if (i, j) in flds) + " } " + (s["附"] or "")))
        parts += [self.facts[k] for k in facts]
        parts += [(self.order[n], self.defs[n]) for n in defs]
        body = "\x00".join([p for _, p in sorted(parts)] + [cmd, a])
        if self.alpha:
            ids = {}
            def sub(mo):
                w = mo.group(0)
                if w not in self.declared: return w
                return ids.setdefault(w, f"§{len(ids)}")
            body = TOK.sub(sub, body)
        return hashlib.sha1(body.encode()).hexdigest()

    def _in(self, p, sigs):
        return any(p in self.sigs[i]["名"] for i in sigs)


def cells(text, mk):
    """这一版模型放宽时的每一格的指纹（基线 + 规则做的改动 × check）。"""
    try:
        c0 = mk(text)
        idx = [i for i, c in enumerate(c0.cmds) if c.startswith("check")]
        out = [c0.key(i) for i in idx]
        base = dict(zip(idx, out))
        for _, _, t in loosen.variants(text):
            c = mk(t)
            if len(c.cmds) != len(c0.cmds): continue
            for i in idx:
                k = c.key(i)
                if k != base[i]: out.append(k)
        return out
    except Exception as ex:
        return None
