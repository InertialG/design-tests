"""图书角的参照：照 source/design.dl 写，不看任何 Alloy 模型。

接口（bench/tools 里的脚本只用这几个）：
  Ref(params)                      params 见 case.json 的 params
  .initial()                       开头的状态
  .requests(state, dom)            这一刻能来的全部请求；dom 是 case.json 的 domain
  .step(state, req)                允许的走法：[(回答或 None, 下一刻的状态), …]，不止一个就是原文没说死
  .observe(state)                  原文里的「查看」：{查看名: 值}
  .canon(state, req)               人、书互换后相同就相同的键；用来给序列去重

请求是 (种类, ((参数名, 值), …), 存不进去)。状态是 (书架, 借阅, 今天)：书架是书的 frozenset，
借阅是 (书, 谁, 借的那天) 的 frozenset。

原文没说死、这里放行了不止一种的地方（脚本 tools/loose.py 会把它们实际出现的地方印出来）：
  - 借书时几条拒绝同时成立，除“超期先于借满”（要求 3 撞 1）外谁先说都行。
原文没说、这里替它定了的地方（只有一种回答，但不是原文的字面）：
  - 拒绝在先：已经不让借/还了，就答拒绝，不答“没存上”（这时本来也没有要写的东西）。
  - 上架时存不进去答“没存上”，书架不变。要求 5 的“凡出错”只列了借书、还书；
    原话“出了毛病要告诉我，别悄悄吞了”对上架一样成立。
  - 自己借着的书再借一次，答“被人借走了”（要求 6 只说“已经被借走的也借不了”）。
  - 时间只到天：借出那天算第 0 天，过满 14 天（今天 − 借的那天 ≥ 14）算超期（要求 2“刚好：之后”）。
没量的：要求 4（重启不丢）、要求 7（两个人同时借）。
"""
import itertools

SHELVE, BORROW, RETURN, ADVANCE = "上架", "借书", "还书", "过天"


class Ref:
    def __init__(self, params):
        self.limit = params["借书上限"]
        self.after = params["超期天数"]

    def initial(self):
        return (frozenset(), frozenset(), 0)

    def requests(self, state, dom):
        out = []
        for b in dom["书"]:
            for f in (False, True):
                out.append((SHELVE, (("书", b),), f))
        for p in dom["人"]:
            for b in dom["书"]:
                for f in (False, True):
                    out.append((BORROW, (("谁", p), ("书", b)), f))
                    out.append((RETURN, (("谁", p), ("书", b)), f))
        for d in dom["天数"]:
            out.append((ADVANCE, (("天数", d),), False))
        return out

    # ── 判定 ──
    def _overdue(self, state, who):
        _, loans, today = state
        return any(w == who and today - day >= self.after for _, w, day in loans)

    def _held(self, state, who):
        return [b for b, w, _ in state[1] if w == who]

    def step(self, state, req):
        kind, args, fail = req
        a = dict(args)
        shelf, loans, today = state
        if kind == SHELVE:
            if a["书"] in shelf:
                return [("已经有了", state)]
            if fail:
                return [("没存上", state)]
            return [("上架了", (shelf | {a["书"]}, loans, today))]
        if kind == BORROW:
            who, book = a["谁"], a["书"]
            no = []
            if book not in shelf:
                no.append("没这本书")
            if any(b == book for b, _, _ in loans):
                no.append("被人借走了")
            overdue = self._overdue(state, who)
            if overdue:
                no.append("有书超期未还")
            if len(self._held(state, who)) >= self.limit and not overdue:  # 超期先于借满
                no.append("借满了")
            if no:
                return [(r, state) for r in no]
            if fail:
                return [("没存上", state)]
            return [("借到", (shelf, loans | {(book, who, today)}, today))]
        if kind == RETURN:
            who, book = a["谁"], a["书"]
            mine = [l for l in loans if l[0] == book and l[1] == who]
            if not mine:
                return [("没借过", state)]
            if fail:
                return [("没存上", state)]
            return [("还了", (shelf, loans - set(mine), today))]
        if kind == ADVANCE:
            return [(None, (shelf, loans, today + a["天数"]))]
        raise KeyError(kind)

    # ── 查看 ──
    def observe(self, state):
        _, loans, _ = state
        people = sorted({w for _, w, _ in loans})
        return {
            "在借": {p: sorted(b for b, w, _ in loans if w == p) for p in people},
            "超期名单": sorted(p for p in people if self._overdue(state, p)),
            "在借总数": len(loans),
        }

    # ── 去重 ──
    def canon(self, state, req, dom):
        """把人、书各自重新编号，取字典序最小的那种写法。年龄满了超期天数之后都一样。"""
        shelf, loans, today = state
        kind, args, fail = req
        best = None
        for pp in itertools.permutations(dom["人"]):
            mp = dict(zip(dom["人"], pp))
            for bb in itertools.permutations(dom["书"]):
                mb = dict(zip(dom["书"], bb))
                s = tuple(sorted(mb[b] for b in shelf))
                l = tuple(sorted((mb[b], mp[w], min(today - d, self.after)) for b, w, d in loans))
                r = (kind, tuple((k, mp.get(v, mb.get(v, v))) for k, v in args), fail)
                key = (s, l, r)
                if best is None or key < best:
                    best = key
        return best
