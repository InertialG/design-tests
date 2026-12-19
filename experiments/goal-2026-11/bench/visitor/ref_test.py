"""把 source/讨论.md 能直接验的句子直译成参照的测试，用原文的数（24、8、3、3、4）。每组解释都跑。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ref import Ref, all_interps, APPLY, APPROVE, REVOKE, SWIPE, TICK
P = {"每天小时数": 24, "最长时长": 8, "最多提前天数": 3, "每人最多挂几张": 3, "每张最多刷几次": 4}
A = lambda w, g, s, d: (APPLY, (("谁", w), ("客人", g), ("开始", s), ("时长", d)), False)
B = lambda w, g, s: (APPROVE, (("谁", w), ("客人", g), ("开始", s)), False)
R = lambda w, g, s: (REVOKE, (("谁", w), ("客人", g), ("开始", s)), False)
S = lambda g: (SWIPE, (("客人", g),), False)
T = lambda n: (TICK, (("几小时", n),), False)

def go(Rf, steps):
    s = Rf.initial()
    for req, want in steps:
        alts = Rf.step(s, req); rs = [r for r, _ in alts]
        assert want is None or want in rs, (req, want, rs)
        s = dict(alts)[want] if want is not None else alts[0][1]
    return s

for it in all_interps():
    Rf = Ref(P, it).with_domain({"前台": ["台"]})
    s = go(Rf, [(A("甲", "客1", 10, 2), "等批")])                                   # 1、4
    assert Rf.observe(s)["通行证表"] == [("客1", 10, "甲", 2, "待批", 0)]
    go(Rf, [(A("甲", "客1", 10, 9), "太长了")])                                     # 2
    go(Rf, [(A("甲", "客1", 10, 8), "等批")])
    go(Rf, [(A("甲", "客1", 73, 1), "太早了")])                                     # 3
    go(Rf, [(A("甲", "客1", 71, 1), "等批")])
    go(Rf, [(A("台", "客1", 10, 2), "已生效")])                                     # 4
    s = go(Rf, [(A("甲", "客1", 10, 2), "等批"), (T(11), None)])                     # 5
    assert Rf.observe(s)["通行证表"] == []
    go(Rf, [(A("甲", "客1", 10, 2), "等批"), (B("台", "客1", 10), "已批"), (T(10), None), (S("客1"), "进去了")])
    go(Rf, [(A("台", "客1", 10, 4), "已生效"), (A("甲", "客1", 12, 2), "时间叠了")])  # 6
    go(Rf, [(A("台", "客1", 10, 4), "已生效"), (A("甲", "客2", 12, 2), "等批")])
    go(Rf, [(A("甲", "客1", 10, 1), "等批"), (A("甲", "客2", 10, 1), "等批"), (A("甲", "客3", 10, 1), "等批"),
            (A("甲", "客4", 10, 1), "挂太多了")])                                       # 7：等批的也算
    s = go(Rf, [(A("台", "客1", 10, 4), "已生效"), (T(9), None), (S("客1"), "没有能用的证"), (T(1), None)]
           + [(S("客1"), "进去了")] * 4 + [(S("客1"), "刷满了")])                       # 8
    assert len(Rf.observe(s)["进门记录"]) == 1                                          # 同一刻几次是一条
    s = go(Rf, [(A("台", "客1", 10, 4), "已生效"), (T(15), None)])                       # 9
    assert Rf.observe(s)["通行证表"] == []
    go(Rf, [(A("甲", "客1", 10, 2), "等批"), (R("甲", "客1", 10), "已撤")])              # 10
    go(Rf, [(A("甲", "客1", 10, 2), "等批"), (R("台", "客1", 10), "已撤")])
    go(Rf, [(A("甲", "客1", 10, 2), "等批"), (R("乙", "客1", 10), "不是你的")])
    go(Rf, [(A("台", "客1", 10, 4), "已生效"), (T(10), None), (S("客1"), "进去了"), (R("台", "客1", 10), "已经进过")])
    go(Rf, [(A("甲", "客1", 10, 2), "等批"), (B("乙", "客1", 10), "不是前台")])
print("ok")
