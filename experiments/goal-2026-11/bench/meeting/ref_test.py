"""把 source/讨论.md 的每一句能直接验的，直译成参照的测试。用原文的数（24 整点、7 天、2 小时、2 次、1 刻、3 次）。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ref import Ref, all_interps, BOOK, CANCEL, CHECKIN, TICK
P = {"每天整点数": 24, "每周天数": 7, "最长小时": 2, "每天次数": 2, "释放刻数": 1, "禁订次数": 3}
B = lambda w, r, s, h: (BOOK, (("谁", w), ("房间", r), ("开始", s), ("时长", h)), False)
C = lambda w, r, s: (CANCEL, (("谁", w), ("房间", r), ("开始", s)), False)
K = lambda w, r, s: (CHECKIN, (("谁", w), ("房间", r), ("开始", s)), False)
T = lambda n: (TICK, (("几刻钟", n),), False)

def go(R, steps):
    s = R.initial()
    for req, want in steps:
        alts = R.step(s, req); rs = [r for r, _ in alts]
        assert want is None or want in rs, (req, want, rs)
        s = dict(alts)[want] if want is not None else alts[0][1]
    return s

for it in all_interps():
    R = Ref(P, it).with_domain({"管理员": ["管"]})
    go(R, [(B("甲", "大", 9, 2), "订到"), (B("乙", "大", 10, 1), "被占了")])             # 3
    go(R, [(B("甲", "大", 9, 3), "超时长")])                                              # 2
    go(R, [(B("甲", "大", 9, 1), "订到"), (B("甲", "小", 10, 1), "订到"), (B("甲", "电", 11, 1), "超次数了")])  # 4
    go(R, [(B("甲", "大", 9, 1), "订到"), (C("甲", "大", 9), "已取消")])                 # 5
    go(R, [(B("甲", "大", 1, 1), "订到"), (K("甲", "大", 1), None), (T(4), None), (C("甲", "大", 1), "已经开始")])  # 5
    s = go(R, [(B("甲", "大", 1, 1), "订到"), (T(6), None)])                              # 6：开始后过了一刻
    assert R.observe(s)["预订表"] == [], R.observe(s)
    go(R, [(B("甲", "大", 1, 1), "订到"), (T(6), None), (B("乙", "大", 1, 1), "订到")])  # 6：别人接着订
    s = go(R, [(B("甲", "大", 1, 1), "订到"), (T(4), None), (K("甲", "大", 1), "已签到"), (T(4), None)])
    assert len(R.observe(s)["预订表"]) == 1                                                # 签了到不释放
    go(R, [(B("甲", "大", 9, 1), "订到"), (C("管", "大", 9), "已取消")])                 # 7
    go(R, [(B("甲", "大", 9, 1), "订到"), (C("乙", "大", 9), "其他拒绝")])
    steps = []
    for d in range(3):                                                                    # 8：三天各被释放一次
        steps += [(B("甲", "大", 24 * d + 1, 1), "订到"), (T(96), None)]
    s = go(R, steps)
    assert "被禁订" in [r for r, _ in R.step(s, B("甲", "大", 24 * 3 + 1, 1))]
print("ok")
