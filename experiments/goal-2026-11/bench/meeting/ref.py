"""会议室预订的参照：照 source/讨论.md 和 source/接口.md 写，不看任何 Alloy 模型。

接口同图书角的 ref.py，多两样：
  INTERPS                 原文没说死、但一旦定了就要前后一致的地方，每项几种解释
  Ref(params, interp)     interp 是 {项: 取值}；不给就取每项的第一种
measure.py 会对每一组解释各比一遍，模型只要和其中一组在全部序列上都对得上就算对。

状态：(预订们, 现在)。一条预订是 (房间, 开始整点, 时长, 谁, 订的时刻, 状态, 签到了没, 释放的时刻)，
状态是 "有效" / "取消" / "释放"。预订们是 frozenset。

每一步放行不止一种回答的地方（原文没说死，不影响后面怎么算）：
  - 订的时候几条拒绝同时成立，谁先说都行。
  - 订一个已经结束的时段、或时段跨过一天的边界：除了照常的回答（订到或某条拒绝），其他拒绝也行。
  - 管理员取消一个已经开始的预订（第 5 句和第 7 句碰上）：已取消、已经开始都行。
  - 签到：开始之前、已经签过、管理员替别人签：已签到、其他拒绝都行。
原文没说、这里替它定了的（另见 INTERPS）：
  - 取消、签到找不到这个预订（没有，或者已取消、已释放），答其他拒绝；不是自己的、又不是管理员，答其他拒绝。
  - 管理员自己订也受次数、禁订限制。
  - 已经开始但还没释放的时段，别人来订答被占了；释放之后可以订（第 6 句）。
没量的：第 9 句（人数）只体现在“人数不定”；第 11 句（不审批）体现在订到就是有效；第 12 句（重启不丢）。
"""
import itertools

BOOK, CANCEL, CHECKIN, TICK = "订", "取消", "签到", "过"
ACTIVE, CANCELLED, RELEASED = "有效", "取消", "释放"

INTERPS = {
    "每天次数按哪天算": ["时段那天", "订的那天"],
    "取消的算次数": [False, True],
    "释放的算次数": [True, False],
    "禁订看哪一周": ["订的时候", "时段那周"],
    "正好一刻钟就释放": [True, False],
    "订已开始的时段": ["照样到点释放", "订到就算签到", "从订的时候起算"],
}


def all_interps():
    keys = list(INTERPS)
    for vals in itertools.product(*(INTERPS[k] for k in keys)):
        yield dict(zip(keys, vals))


class Ref:
    def __init__(self, params, interp=None):
        self.p = params
        self.i = {k: v[0] for k, v in INTERPS.items()}
        self.i.update(interp or {})
        self.H = params["每天整点数"]; self.W = params["每周天数"]

    def initial(self):
        return (frozenset(), 0)

    # 时间
    def day_of_q(self, q): return q // (4 * self.H)
    def week_of_q(self, q): return q // (4 * self.H * self.W)

    def release_q(self, b):
        base = b[1] * 4
        if self.i["订已开始的时段"] == "从订的时候起算":
            base = max(base, b[4])      # 订的是已经开始的时段：一刻钟从订的那一刻算
        return base + self.p["释放刻数"] + (0 if self.i["正好一刻钟就释放"] else 1)

    def requests(self, state, dom):
        books, now = state
        cur_h = now // 4
        out = []
        limit_q = dom["最大刻"]
        for who in dom["人"]:
            for room in dom["房间"]:
                for start in range(max(0, cur_h - 1), cur_h + 3):
                    for hours in dom["时长"]:
                        if (start + hours) * 4 <= limit_q:
                            out.append((BOOK, (("谁", who), ("房间", room), ("开始", start), ("时长", hours)), False))
        targets = sorted({(b[0], b[1]) for b in books})
        targets.append((dom["房间"][0], cur_h + 3))           # 一个没有的预订
        for who in dom["人"]:
            for room, start in targets:
                if start * 4 <= limit_q:
                    out.append((CANCEL, (("谁", who), ("房间", room), ("开始", start)), False))
                    out.append((CHECKIN, (("谁", who), ("房间", room), ("开始", start)), False))
        for n in dom["几刻钟"]:
            if now + n <= limit_q:
                out.append((TICK, (("几刻钟", n),), False))
        return out

    def _find(self, books, room, start):
        return [b for b in books if b[0] == room and b[1] == start and b[5] == ACTIVE]

    def _counts_today(self, books, who, start, now):
        n = 0
        for b in books:
            if b[3] != who: continue
            if b[5] == CANCELLED and not self.i["取消的算次数"]: continue
            if b[5] == RELEASED and not self.i["释放的算次数"]: continue
            if self.i["每天次数按哪天算"] == "时段那天":
                same = self.day_of_q(b[1] * 4) == self.day_of_q(start * 4)
            else:
                same = self.day_of_q(b[4]) == self.day_of_q(now)
            n += same
        return n

    def _releases_this_week(self, books, who, start, now):
        wk = self.week_of_q(now) if self.i["禁订看哪一周"] == "订的时候" else self.week_of_q(start * 4)
        return sum(1 for b in books if b[3] == who and b[5] == RELEASED and self.week_of_q(b[7]) == wk)

    def step(self, state, req):
        kind, args, _ = req
        a = dict(args)
        books, now = state
        admins = self.admins
        if kind == BOOK:
            who, room, start, hours = a["谁"], a["房间"], a["开始"], a["时长"]
            no = []
            if hours < 1 or hours > self.p["最长小时"]:
                no.append("超时长")
            s, e = start, start + hours
            if any(b[0] == room and b[5] == ACTIVE and b[1] < e and s < b[1] + b[2] for b in books):
                no.append("被占了")
            if self._counts_today(books, who, start, now) >= self.p["每天次数"]:
                no.append("超次数了")
            if self._releases_this_week(books, who, start, now) >= self.p["禁订次数"]:
                no.append("被禁订")
            # 整段已经过去、跨过一天的边界：原文没说，可以当成请求本身不对，和别的拒绝谁先说都行。
            odd = e * 4 <= now or self.day_of_q(s * 4) != self.day_of_q(e * 4 - 1)
            if no:
                return [(r, state) for r in no] + ([("其他拒绝", state)] if odd else [])
            late = self.i["订已开始的时段"] == "订到就算签到" and s * 4 < now
            ok = ("订到", (books | {(room, start, hours, who, now, ACTIVE, late, -1)}, now))
            return [ok, ("其他拒绝", state)] if odd else [ok]
        if kind == CANCEL:
            who, room, start = a["谁"], a["房间"], a["开始"]
            found = self._find(books, room, start)
            if not found:
                return [("其他拒绝", state)]
            b = found[0]
            if who != b[3] and who not in admins:
                return [("其他拒绝", state)]
            cancelled = (books - {b} | {b[:5] + (CANCELLED,) + b[6:]}, now)
            if now >= start * 4:
                if who in admins:
                    return [("已取消", cancelled), ("已经开始", state)]
                return [("已经开始", state)]
            return [("已取消", cancelled)]
        if kind == CHECKIN:
            who, room, start = a["谁"], a["房间"], a["开始"]
            found = self._find(books, room, start)
            if not found:
                return [("其他拒绝", state)]
            b = found[0]
            if who != b[3] and who not in admins:
                return [("其他拒绝", state)]
            done = (books - {b} | {b[:6] + (True,) + b[7:]}, now)
            unclear = who != b[3] or now < start * 4 or b[6]
            if unclear:
                return [("已签到", done), ("其他拒绝", state)]
            return [("已签到", done)]
        if kind == TICK:
            now2 = now + a["几刻钟"]
            nb = set()
            for b in books:
                if b[5] == ACTIVE and not b[6] and now2 >= self.release_q(b):
                    b = b[:5] + (RELEASED, False, self.release_q(b))
                nb.add(b)
            return [(None, (frozenset(nb), now2))]
        raise KeyError(kind)

    def feature(self, state, req):
        """这一步哪些条件成立：出序列时按 (种类, 条件, 回答) 去覆盖，比按状态类粗得多。"""
        kind, args, _ = req
        a = dict(args)
        books, now = state
        if kind == BOOK:
            s, e = a["开始"], a["开始"] + a["时长"]
            return (kind,
                    a["时长"] < 1 or a["时长"] > self.p["最长小时"],
                    any(b[0] == a["房间"] and b[5] == ACTIVE and b[1] < e and s < b[1] + b[2] for b in books),
                    self._counts_today(books, a["谁"], s, now) >= self.p["每天次数"],
                    self._releases_this_week(books, a["谁"], s, now) >= self.p["禁订次数"],
                    e * 4 <= now, s * 4 <= now, self.day_of_q(s * 4) != self.day_of_q(e * 4 - 1),
                    a["谁"] in self.admins)
        if kind in (CANCEL, CHECKIN):
            f = self._find(books, a["房间"], a["开始"])
            b = f[0] if f else None
            return (kind, bool(f), bool(b) and b[3] == a["谁"], a["谁"] in self.admins,
                    bool(b) and now >= b[1] * 4, bool(b) and b[6])
        if kind == TICK:
            n2 = now + a["几刻钟"]
            rel = any(b[5] == ACTIVE and not b[6] and n2 >= self.release_q(b) for b in books)
            return (kind, rel, self.day_of_q(now) != self.day_of_q(n2), self.week_of_q(now) != self.week_of_q(n2))
        raise KeyError(kind)

    def observe(self, state):
        books, _ = state
        return {"预订表": sorted((b[0], b[1], b[2], b[3]) for b in books if b[5] == ACTIVE)}

    def canon_state(self, state, dom):
        return self.canon(state, None, dom)

    def canon(self, state, req, dom):
        """普通人互换、房间互换后相同就相同（管理员不和普通人换）。"""
        books, now = state
        plain = [p for p in dom["人"] if p not in dom["管理员"]]
        best = None
        for pp in itertools.permutations(plain):
            mp = dict(zip(plain, pp))
            for rr in itertools.permutations(dom["房间"]):
                mr = dict(zip(dom["房间"], rr))
                f = lambda v: mp.get(v, mr.get(v, v))
                bs = tuple(sorted(tuple(f(x) if isinstance(x, str) else x for x in b) for b in books))
                r = None if req is None else (req[0], tuple((k, f(v) if isinstance(v, str) else v) for k, v in req[1]), req[2])
                key = (bs, now, r)
                if best is None or key < best:
                    best = key
        return best

    admins = ()

    def with_domain(self, dom):
        self.admins = tuple(dom["管理员"])
        return self
