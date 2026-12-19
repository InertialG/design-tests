"""洗衣房烘干机排队的参照：照 source/讨论.md 和 source/接口.md 写，不看任何 Alloy 模型。

接口同会议室的 ref.py：initial / requests / step / observe / feature / canon_state / with_domain，
INTERPS 是原文没说死、但定了就要前后一致的地方（每项几种解释），measure.py 每组各比一遍。

状态：(现在, 队, 机器, 次数, 爽约)
  队     在排、还没轮到的人，元组，队头在前
  机器   (一号机的, 二号机的)，每台 None 或 (状态, 谁, 起点)，状态是 "等开机" / "在烘"
  次数   frozenset {((谁, 第几天), 几次)}，按 INTERPS["次数怎么数"] 记
  爽约   frozenset {((谁, 第几天), 几次)}

“过”一分钟一分钟地走；每一分钟 t 先停烘满的（起点 + 烘干时长 <= t），再拿掉爽约的，再把空机器给队头（先一号机），起点是 t。
请求在两次“过”之间来，看到的是“过”走完之后的样子。

每一步放行不止一种回答的地方（原文没说死，不影响后面怎么算）：
  - 排队：几条拒绝同时成立，谁先说都行。
  - 开机：不是“在排、还没轮到”的人来开（没占位置、在另一台等、正在烘），没轮到你、其他拒绝都行。
  - 移出：被移的人没占位置，已移出、其他拒绝都行；下命令的不是管理员、被移的又没占位置，不是管理员、其他拒绝都行。
原文没说、这里替它定了的：
  - 管理员被禁排也不能排（第 11 句只免了次数）。管理员能移出自己。
  - 被管理员停掉的那次不算“烘完”。
  - 禁排到第二天开头自动解（“当天”）。
没量的：第 12 句之外的界面；人数（第 1 句只写死了机器）。
"""
import itertools

JOIN, OPEN, QUIT, REMOVE, TICK = "排队", "开机", "退出", "移出", "过"
WAIT, RUN = "等开机", "在烘"
M = ("一号机", "二号机")

INTERPS = {
    "时限那一刻": ["还能开", "已爽约"],
    "次数怎么数": ["排上", "开机", "烘完算开始那天", "烘完算烘完那天"],
    "队长算谁": ["只算排队的", "连机器上的"],
    "移出算爽约": [False, True],
}


def all_interps():
    keys = list(INTERPS)
    for vals in itertools.product(*(INTERPS[k] for k in keys)):
        yield dict(zip(keys, vals))


def _inc(fs, key, n=1):
    d = dict(fs)
    d[key] = d.get(key, 0) + n
    return frozenset(d.items())


class Ref:
    admins = ()

    def __init__(self, params, interp=None):
        self.p = params
        self.i = {k: v[0] for k, v in INTERPS.items()}
        self.i.update(interp or {})
        self.D, self.T, self.W = params["每天分钟数"], params["烘干时长"], params["等候时限"]

    def with_domain(self, dom):
        self.admins = tuple(dom["管理员"])
        self.people = tuple(dom["人"])
        return self

    def initial(self):
        return (0, (), (None, None), frozenset(), frozenset())

    def day(self, t):
        return t // self.D

    # ── 小工具 ──
    def where(self, state, who):
        """这个人现在在哪：None / ("队", 第几个) / (状态, 机器号)。"""
        now, q, ms, _, _ = state
        if who in q:
            return ("队", q.index(who))
        for k, m in enumerate(ms):
            if m and m[1] == who:
                return (m[0], k)
        return None

    def count(self, state, who):
        now, _, _, cnt, _ = state
        return dict(cnt).get((who, self.day(now)), 0)

    def banned(self, state, who):
        now, _, _, _, ns = state
        return dict(ns).get((who, self.day(now)), 0) >= self.p["爽约上限"]

    def full(self, state):
        _, q, ms, _, _ = state
        n = len(q) + (sum(1 for m in ms if m) if self.i["队长算谁"] == "连机器上的" else 0)
        return n >= self.p["队长上限"]

    def assign(self, state, t):
        now, q, ms, cnt, ns = state
        ms = list(ms)
        for k in range(len(ms)):
            if ms[k] is None and q:
                ms[k] = (WAIT, q[0], t)
                q = q[1:]
        return (now, q, tuple(ms), cnt, ns)

    def free(self, state, k):
        now, q, ms, cnt, ns = state
        ms = list(ms); ms[k] = None
        return (now, q, tuple(ms), cnt, ns)

    def add_count(self, state, who, day):
        now, q, ms, cnt, ns = state
        if who in self.admins:
            return state
        return (now, q, ms, _inc(cnt, (who, day)), ns)

    def add_noshow(self, state, who, day):
        now, q, ms, cnt, ns = state
        return (now, q, ms, cnt, _inc(ns, (who, day)))

    # ── 请求 ──
    def requests(self, state, dom):
        now = state[0]
        out = []
        for p in dom["人"]:
            out.append((JOIN, (("谁", p),), False))
            out.append((QUIT, (("谁", p),), False))
            for m in M:
                out.append((OPEN, (("谁", p), ("机器", m)), False))
        bys = [dom["管理员"][0]] + [p for p in dom["人"] if p not in dom["管理员"]][:1]
        for b in bys:
            for p in dom["人"]:
                out.append((REMOVE, (("谁", b), ("被移的人", p)), False))
        for n in dom["几分钟"]:
            if now + n <= dom["最大分钟"]:
                out.append((TICK, (("几分钟", n),), False))
        return out

    def step(self, state, req):
        kind, args, _ = req
        a = dict(args)
        now = state[0]
        if kind == JOIN:
            who = a["谁"]
            no = []
            if self.where(state, who) is not None:
                no.append("已经占着位置")
            if self.full(state):
                no.append("队满了")
            if who not in self.admins and self.count(state, who) >= self.p["每天次数"]:
                no.append("超次数了")
            if self.banned(state, who):
                no.append("被禁排")
            if no:
                return [(r, state) for r in no]
            s = state
            if self.i["次数怎么数"] == "排上":
                s = self.add_count(s, who, self.day(now))
            s = (s[0], s[1] + (who,), s[2], s[3], s[4])
            return [("排上了", self.assign(s, now))]
        if kind == OPEN:
            who, m = a["谁"], M.index(a["机器"])
            w = self.where(state, who)
            if w == (WAIT, m):
                _, q, ms, cnt, ns = state
                ms = list(ms); ms[m] = (RUN, who, now)
                s = (now, q, tuple(ms), cnt, ns)
                if self.i["次数怎么数"] == "开机":
                    s = self.add_count(s, who, self.day(now))
                return [("开机了", s)]
            if w is not None and w[0] == "队":
                return [("没轮到你", state)]
            return [("没轮到你", state), ("其他拒绝", state)]
        if kind == QUIT:
            who = a["谁"]
            w = self.where(state, who)
            if w is None:
                return [("其他拒绝", state)]
            if w[0] == RUN:
                return [("已经在烘", state)]
            return [("已退出", self._take_out(state, who, w, False))]
        if kind == REMOVE:
            by, who = a["谁"], a["被移的人"]
            w = self.where(state, who)
            if by not in self.admins:
                return [("不是管理员", state)] + ([("其他拒绝", state)] if w is None else [])
            if w is None:
                return [("已移出", state), ("其他拒绝", state)]
            return [("已移出", self._take_out(state, who, w, self.i["移出算爽约"]))]
        if kind == TICK:
            s = state
            for t in range(now + 1, now + a["几分钟"] + 1):
                s = (t,) + s[1:]
                for k in range(2):
                    m = s[2][k]
                    if m and m[0] == RUN and m[2] + self.T <= t:
                        s = self.free(s, k)
                        c = self.i["次数怎么数"]
                        if c == "烘完算开始那天":
                            s = self.add_count(s, m[1], self.day(m[2]))
                        elif c == "烘完算烘完那天":
                            s = self.add_count(s, m[1], self.day(t))
                for k in range(2):
                    m = s[2][k]
                    if m and m[0] == WAIT and t >= m[2] + self.W + (0 if self.i["时限那一刻"] == "已爽约" else 1):
                        s = self.add_noshow(self.free(s, k), m[1], self.day(t))
                s = self.assign(s, t)
            return [(None, s)]
        raise KeyError(kind)

    def _take_out(self, state, who, w, noshow):
        now, q, ms, cnt, ns = state
        if w[0] == "队":
            s = (now, tuple(x for x in q if x != who), ms, cnt, ns)
        else:
            s = self.free(state, w[1])
        if noshow and w[0] != RUN:
            s = self.add_noshow(s, who, self.day(now))
        return self.assign(s, now)

    # ── 查看 ──
    def observe(self, state):
        now, q, ms, cnt, ns = state
        return {
            "队": [(i + 1, p) for i, p in enumerate(q)],
            "机器": sorted((M[k], m[0], m[1], m[2]) for k, m in enumerate(ms) if m),
            "禁排": sorted(p for p in self.people if self.banned(state, p)),
        }

    # ── 出序列用 ──
    def feature(self, state, req):
        kind, args, _ = req
        a = dict(args)
        now, q, ms, cnt, ns = state
        if kind == JOIN:
            who = a["谁"]
            return (kind, self.where(state, who) is not None and self.where(state, who)[0], self.full(state),
                    self.count(state, who) >= self.p["每天次数"], self.banned(state, who),
                    sum(1 for m in ms if m is None), len(q), who in self.admins)
        if kind in (OPEN, QUIT):
            w = self.where(state, a["谁"])
            here = None
            if kind == OPEN and w and w[0] != "队":
                here = w[1] == M.index(a["机器"])
            wait_left = None
            if w and w[0] == WAIT:
                wait_left = now - ms[w[1]][2]
            return (kind, w and w[0], here, wait_left)
        if kind == REMOVE:
            w = self.where(state, a["被移的人"])
            return (kind, a["谁"] in self.admins, w and w[0], a["谁"] == a["被移的人"], len(q) > 0)
        if kind == TICK:
            n = now + a["几分钟"]
            fin = any(m and m[0] == RUN and m[2] + self.T <= n for m in ms)
            late = tuple(sorted(n - (m[2] + self.W) for m in ms if m and m[0] == WAIT))
            return (kind, fin, tuple(max(-1, min(1, x)) for x in late), self.day(now) != self.day(n), len(q) > 0)
        raise KeyError(kind)

    def canon_state(self, state, dom):
        plain = [p for p in dom["人"] if p not in dom["管理员"]]
        best = None
        for pp in itertools.permutations(plain):
            mp = dict(zip(plain, pp))
            f = lambda v: mp.get(v, v)
            now, q, ms, cnt, ns = state
            d = self.day(now)
            key = (now, tuple(f(x) for x in q),
                   tuple(None if m is None else (m[0], f(m[1]), m[2]) for m in ms),
                   tuple(sorted((f(p), dd, n) for (p, dd), n in cnt if dd >= d - 1)),
                   tuple(sorted((f(p), dd, n) for (p, dd), n in ns if dd == d)))
            if best is None or key < best:
                best = key
        return best
