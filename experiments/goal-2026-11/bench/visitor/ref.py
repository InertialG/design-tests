"""访客通行证的参照：照 source/讨论.md 和 source/接口.md 写，不看任何 Alloy 模型。

接口同会议室、烘干机的 ref.py。

状态：(现在, 证们, 进门)
  证们  frozenset {(客人, 开始, 申请人, 时长, 批了没, 刷过几次)}，只放还挂着的（没撤、没作废、没失效）
  进门  frozenset {(客人, 时刻)}（同一刻刷两次在查看里是一条）

“过”一小时一小时地走；每一刻 t 先拿掉没批、到了开始的（作废），再拿掉过了结束的（失效）。
请求看到的是“过”走完之后的样子；申请完、批完也照同样的规则立刻收拾一遍（开始时刻就是现在、又没人批的，按解释可能立刻作废）。

每一步放行不止一种回答的地方（原文没说死，不影响后面怎么算）：
  - 申请、撤：几条拒绝同时成立，谁先说都行。
  - 申请开始时刻已经过去，或者收下也会立刻作废（普通员工申请开始就是现在的）：其他拒绝，或者照常收下（等批 / 已生效）；同时有别的拒绝时，其他拒绝也行。
  - 批：下命令的不是前台、证又找不到，不是前台、其他拒绝都行；批一张已经批过的，已批、其他拒绝都行。
  - 刷：客人有一张在时间里但还没批的证，没有能用的证、其他拒绝都行。
原文没说、这里替它定了的：
  - 申请人必须是员工（序列里只让员工申请）；客人不能发请求，除了刷。
  - 撤、批找不到这张证（没有，或者已经作废、失效、撤了）：其他拒绝。
"""
import itertools

APPLY, APPROVE, REVOKE, SWIPE, TICK = "申请", "批", "撤", "刷", "过"

INTERPS = {
    "结束那一刻": ["已失效", "还能用"],
    "开始那一刻没批": ["作废", "还能批"],
    "正好提前满额": ["收", "不收"],
    "刷满的算挂着": [True, False],
    "前台占名额": [True, False],
    "叠不叠看待批的": [True, False],
}


def all_interps():
    keys = list(INTERPS)
    for vals in itertools.product(*(INTERPS[k] for k in keys)):
        yield dict(zip(keys, vals))


class Ref:
    desk = ()

    def __init__(self, params, interp=None):
        self.p = params
        self.i = {k: v[0] for k, v in INTERPS.items()}
        self.i.update(interp or {})

    def with_domain(self, dom):
        self.desk = tuple(dom.get("前台", dom.get("管理员", ())))
        return self

    def initial(self):
        return (0, frozenset(), frozenset())

    # ── 小工具 ──
    def end(self, c):
        return c[1] + c[3]

    def dead(self, c, t):
        """这张证在时刻 t 还挂不挂着。"""
        if not c[4]:
            if (t >= c[1]) if self.i["开始那一刻没批"] == "作废" else (t > c[1]):
                return True
        return (t >= self.end(c)) if self.i["结束那一刻"] == "已失效" else (t > self.end(c))

    def tidy(self, state):
        now, cs, ent = state
        return (now, frozenset(c for c in cs if not self.dead(c, now)), ent)

    def in_time(self, c, t):
        return c[1] <= t and ((t < self.end(c)) if self.i["结束那一刻"] == "已失效" else (t <= self.end(c)))

    def overlap(self, s1, d1, s2, d2):
        if self.i["结束那一刻"] == "已失效":
            return s1 < s2 + d2 and s2 < s1 + d1
        return s1 <= s2 + d2 and s2 <= s1 + d1

    def held(self, cs, who):
        n = 0
        for c in cs:
            if c[2] != who:
                continue
            if not self.i["刷满的算挂着"] and c[5] >= self.p["每张最多刷几次"]:
                continue
            n += 1
        return n

    def find(self, cs, g, s):
        f = [c for c in cs if c[0] == g and c[1] == s]
        return f[0] if f else None

    # ── 请求 ──
    def requests(self, state, dom):
        now, cs, _ = state
        out = []
        far = self.p["最多提前天数"] * self.p["每天小时数"]
        starts = sorted({now - 1, now, now + 1, now + far, now + far + 1} - {-1})
        for who in dom["申请的人"]:
            for g in dom["客人"]:
                for s in starts:
                    for d in dom["时长"]:
                        out.append((APPLY, (("谁", who), ("客人", g), ("开始", s), ("时长", d)), False))
        targets = sorted({(c[0], c[1]) for c in cs}) + [(dom["客人"][0], now + 1)]
        for who in dom["员工"]:
            for g, s in targets:
                out.append((APPROVE, (("谁", who), ("客人", g), ("开始", s)), False))
                out.append((REVOKE, (("谁", who), ("客人", g), ("开始", s)), False))
        for g in dom["客人"]:
            out.append((SWIPE, (("客人", g),), False))
        for n in dom["几小时"]:
            if now + n <= dom["最大时刻"]:
                out.append((TICK, (("几小时", n),), False))
        return out

    def step(self, state, req):
        kind, args, _ = req
        a = dict(args)
        now, cs, ent = state
        if kind == APPLY:
            who, g, s, d = a["谁"], a["客人"], a["开始"], a["时长"]
            desk = who in self.desk
            no = []
            if d > self.p["最长时长"]:
                no.append("太长了")
            far = self.p["最多提前天数"] * self.p["每天小时数"]
            if (s - now > far) if self.i["正好提前满额"] == "收" else (s - now >= far):
                no.append("太早了")
            if any(c[0] == g and (c[4] or self.i["叠不叠看待批的"]) and self.overlap(s, d, c[1], c[3]) for c in cs) \
                    or self.find(cs, g, s):
                no.append("时间叠了")
            if (not desk or self.i["前台占名额"]) and self.held(cs, who) >= self.p["每人最多挂几张"]:
                no.append("挂太多了")
            if d < 1:
                no.append("其他拒绝")
            new = (g, s, who, d, desk, 0)
            # 开始已经过去，或者收下也会立刻作废（没批、开始就是现在）：答其他拒绝也行，状态一样
            past = s < now or self.dead(new, now)
            if no:
                return [(r, state) for r in dict.fromkeys(no + (["其他拒绝"] if past else []))]
            ok = ("已生效" if desk else "等批", self.tidy((now, cs | {new}, ent)))
            return [ok, ("其他拒绝", state)] if past else [ok]
        if kind == APPROVE:
            who, g, s = a["谁"], a["客人"], a["开始"]
            c = self.find(cs, g, s)
            if who not in self.desk:
                return [("不是前台", state)] + ([("其他拒绝", state)] if c is None else [])
            if c is None:
                return [("其他拒绝", state)]
            if c[4]:
                return [("已批", state), ("其他拒绝", state)]
            return [("已批", self.tidy((now, cs - {c} | {c[:4] + (True,) + c[5:]}, ent)))]
        if kind == REVOKE:
            who, g, s = a["谁"], a["客人"], a["开始"]
            c = self.find(cs, g, s)
            if c is None:
                return [("其他拒绝", state)]
            no = []
            if who != c[2] and who not in self.desk:
                no.append("不是你的")
            if c[5] > 0:
                no.append("已经进过")
            if no:
                return [(r, state) for r in no]
            return [("已撤", (now, cs - {c}, ent))]
        if kind == SWIPE:
            g = a["客人"]
            ok = [c for c in cs if c[0] == g and c[4] and self.in_time(c, now)]
            usable = [c for c in ok if c[5] < self.p["每张最多刷几次"]]
            if usable:
                c = usable[0]
                return [("进去了", (now, cs - {c} | {c[:5] + (c[5] + 1,)}, ent | {(g, now)}))]
            if ok:
                return [("刷满了", state)]
            pending = any(c[0] == g and not c[4] and self.in_time(c, now) for c in cs)
            return [("没有能用的证", state)] + ([("其他拒绝", state)] if pending else [])
        if kind == TICK:
            s = state
            for t in range(now + 1, now + a["几小时"] + 1):
                s = self.tidy((t,) + s[1:])
            return [(None, s)]
        raise KeyError(kind)

    # ── 查看 ──
    def observe(self, state):
        now, cs, ent = state
        return {
            "通行证表": sorted((c[0], c[1], c[2], c[3], "已批" if c[4] else "待批", c[5]) for c in cs),
            "进门记录": sorted(ent),
        }

    # ── 出序列用 ──
    def feature(self, state, req):
        """这一步哪些条件成立（粗分）：出序列时按 (种类, 条件, 回答) 去覆盖。"""
        kind, args, _ = req
        a = dict(args)
        now, cs, ent = state
        if kind == APPLY:
            s, d, who, g = a["开始"], a["时长"], a["谁"], a["客人"]
            far = self.p["最多提前天数"] * self.p["每天小时数"]
            same = [c for c in cs if c[0] == g]
            return (kind, d > self.p["最长时长"], max(-1, min(1, s - now - far)), s < now,
                    any(c[4] and self.overlap(s, d, c[1], c[3]) for c in same),
                    any(not c[4] and self.overlap(s, d, c[1], c[3]) for c in same),
                    any(s == self.end(c) or c[1] == s + d for c in same),
                    self.held(cs, who) >= self.p["每人最多挂几张"], who in self.desk)
        if kind in (APPROVE, REVOKE):
            c = self.find(cs, a["客人"], a["开始"])
            return (kind, c is not None, a["谁"] in self.desk, c is not None and c[2] == a["谁"],
                    c is not None and c[4], c is not None and c[5] > 0, c is not None and max(-1, min(1, now - c[1])))
        if kind == SWIPE:
            mine = [c for c in cs if c[0] == a["客人"]]
            return (kind, any(c[4] and self.in_time(c, now) and c[5] < self.p["每张最多刷几次"] for c in mine),
                    any(c[4] and self.in_time(c, now) and c[5] >= self.p["每张最多刷几次"] for c in mine),
                    any(not c[4] and self.in_time(c, now) for c in mine),
                    any(now == self.end(c) for c in mine))
        if kind == TICK:
            n = now + a["几小时"]
            return (kind, any(not c[4] and n >= c[1] for c in cs), any(n >= self.end(c) for c in cs),
                    any(n == c[1] or n == self.end(c) for c in cs))
        raise KeyError(kind)

    def canon_state(self, state, dom):
        plain = [p for p in dom["员工"] if p not in self.desk]
        guests = list(dom["客人"])
        best = None
        for pp in itertools.permutations(plain):
            for gg in itertools.permutations(guests):
                mp = dict(zip(plain, pp)); mp.update(zip(guests, gg))
                f = lambda v: mp.get(v, v)
                now, cs, ent = state
                key = (now, tuple(sorted((f(c[0]), c[1], f(c[2])) + c[3:] for c in cs)),
                       tuple(sorted((f(g), t) for g, t in ent)))
                if best is None or key < best:
                    best = key
        return best
