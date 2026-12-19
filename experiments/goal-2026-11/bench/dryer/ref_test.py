"""把 source/讨论.md 能直接验的句子直译成参照的测试，用原文的数（1440 分钟、60、10、8、2、2）。每组解释都跑。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ref import Ref, all_interps, JOIN, OPEN, QUIT, REMOVE, TICK
P = {"每天分钟数": 1440, "烘干时长": 60, "等候时限": 10, "队长上限": 8, "每天次数": 2, "爽约上限": 2}
J = lambda w: (JOIN, (("谁", w),), False)
O = lambda w, m: (OPEN, (("谁", w), ("机器", m)), False)
Q = lambda w: (QUIT, (("谁", w),), False)
R_ = lambda b, w: (REMOVE, (("谁", b), ("被移的人", w)), False)
T = lambda n: (TICK, (("几分钟", n),), False)
PEOPLE = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸", "子", "丑", "管"]

def go(R, steps):
    s = R.initial()
    for req, want in steps:
        alts = R.step(s, req); rs = [r for r, _ in alts]
        assert want is None or want in rs, (req, want, rs)
        s = dict(alts)[want] if want is not None else alts[0][1]
    return s

for it in all_interps():
    R = Ref(P, it).with_domain({"管理员": ["管"], "人": PEOPLE})
    s = go(R, [(J("甲"), "排上了")])                                                  # 3：空着就直接轮到
    assert R.observe(s)["机器"] == [("一号机", "等开机", "甲", 0)], R.observe(s)        # 2：先一号机
    s = go(R, [(J("甲"), "排上了"), (J("乙"), "排上了"), (J("丙"), "排上了")])
    o = R.observe(s)
    assert [m[2] for m in o["机器"]] == ["甲", "乙"] and o["队"] == [(1, "丙")], o       # 2：一条队，先来先烘
    s = go(R, [(J("甲"), "排上了"), (O("甲", "一号机"), "开机了"), (T(60), None)])     # 4：六十分钟自己停
    assert R.observe(s)["机器"] == [], R.observe(s)
    s = go(R, [(J("甲"), "排上了"), (O("甲", "一号机"), "开机了"), (J("乙"), "排上了"), (O("乙", "二号机"), "开机了"), (J("丙"), "排上了"), (T(60), None)])
    assert ("一号机", "等开机", "丙", 60) in R.observe(s)["机器"], R.observe(s)          # 4：空出来给下一个
    s = go(R, [(J("甲"), "排上了"), (T(11), None)])                                      # 5：过了十分钟就爽约
    assert R.observe(s)["机器"] == [], R.observe(s)
    go(R, [(J("甲"), "排上了"), (T(9), None), (O("甲", "一号机"), "开机了")])           # 5：十分钟内能开
    for occ in ([], [(O("甲", "一号机"), "开机了")]):                                    # 6：占着就不能再排
        go(R, [(J("甲"), "排上了")] + occ + [(J("甲"), "已经占着位置")])
    if it["队长算谁"] == "只算排队的":                                                   # 7
        go(R, [(J(p), "排上了") for p in PEOPLE[:10]] + [(J(PEOPLE[10]), "队满了")])
    else:
        go(R, [(J(p), "排上了") for p in PEOPLE[:8]] + [(J(PEOPLE[8]), "队满了")])
    day = [(J("甲"), "排上了"), (O("甲", "一号机"), "开机了"), (T(60), None)]           # 8：每天两次
    go(R, day * 2 + [(J("甲"), "超次数了")])
    go(R, [(J("管"), "排上了"), (O("管", "一号机"), "开机了"), (T(60), None)] * 3)       # 11：管理员不受次数限制
    miss = [(J("甲"), "排上了"), (T(11), None)]                                          # 9：一天爽约两次
    s = go(R, miss * 2)
    assert R.observe(s)["禁排"] == ["甲"] and "被禁排" in [r for r, _ in R.step(s, J("甲"))]
    go(R, miss * 2 + [(T(1440), None), (J("甲"), "排上了")])                             # 9：当天
    go(R, [(J("甲"), "排上了"), (Q("甲"), "已退出"), (J("甲"), "排上了")])             # 10：没开机前随时退出
    s = go(R, [(J("甲"), "排上了"), (Q("甲"), "已退出")])
    assert R.observe(s)["禁排"] == []                                                    # 10：不算爽约
    go(R, [(J("甲"), "排上了"), (O("甲", "一号机"), "开机了"), (Q("甲"), "已经在烘")])  # 10
    s = go(R, [(J("甲"), "排上了"), (O("甲", "一号机"), "开机了"), (J("乙"), "排上了"), (J("丙"), "排上了"),
               (R_("管", "甲"), "已移出")])                                              # 11：正在烘的也能停
    assert ("一号机", "等开机", "丙", 0) in R.observe(s)["机器"], R.observe(s)
    go(R, [(J("甲"), "排上了"), (J("乙"), "排上了"), (J("丙"), "排上了"), (R_("管", "丙"), "已移出")])
    go(R, [(J("甲"), "排上了"), (R_("乙", "甲"), "不是管理员")])
print("ok")
