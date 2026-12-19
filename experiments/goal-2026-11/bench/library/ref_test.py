"""把 source/design.dl 里的例子逐条直译成参照的测试。用原文的数（上限 3 本、14 天）。
跑法：python3 ref_test.py，全过打印 ok。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ref import Ref, SHELVE, BORROW, RETURN, ADVANCE

R = Ref({"借书上限": 3, "超期天数": 14})

def go(steps):
    """steps: [(请求, 期望回答或 None 表示不管), …]；返回最后的状态。期望回答必须在允许集合里。"""
    s = R.initial()
    for req, want in steps:
        alts = R.step(s, req)
        replies = [r for r, _ in alts]
        if want is not None:
            assert want in replies, (req, want, replies)
            s = dict((r, n) for r, n in alts)[want]
        else:
            s = alts[0][1]
    return s

sh = lambda b, f=False: (SHELVE, (("书", b),), f)
br = lambda p, b, f=False: (BORROW, (("谁", p), ("书", b)), f)
rt = lambda p, b, f=False: (RETURN, (("谁", p), ("书", b)), f)
adv = lambda d: (ADVANCE, (("天数", d),), False)
look = lambda s: R.observe(s)

# 要求 1：三本封顶
s = go([(sh("书1"), "上架了"), (sh("书2"), "上架了"), (sh("书3"), "上架了"), (sh("书4"), "上架了"),
        (br("小明", "书1"), "借到"), (br("小明", "书2"), "借到"), (br("小明", "书3"), "借到"),
        (br("小明", "书4"), "借满了")])
assert look(s)["在借"]["小明"] == ["书1", "书2", "书3"]
go([(sh("书1"), None), (sh("书2"), None), (sh("书3"), None), (sh("书4"), None),
    (br("小明", "书1"), "借到"), (br("小明", "书2"), "借到"), (br("小明", "书3"), "借到"),
    (rt("小明", "书1"), "还了"), (br("小明", "书4"), "借到")])
# 要求 2：满 14 天上名单，刚好 14 天也算
s = go([(sh("三体"), "上架了"), (br("小红", "三体"), "借到"), (adv(13), None)])
assert "小红" not in look(s)["超期名单"]
s = go([(sh("三体"), "上架了"), (br("小红", "三体"), "借到"), (adv(14), None)])
assert look(s)["超期名单"] == ["小红"]
# 要求 3：超期的先还再借；既借满又超期，先说超期
pre = [(sh("三体"), None), (sh("球状闪电"), None), (br("小红", "三体"), "借到"), (adv(15), None)]
go(pre + [(rt("小红", "三体"), "还了"), (br("小红", "球状闪电"), "借到")])
go(pre + [(br("小红", "球状闪电"), "有书超期未还")])
s = R.initial()
for b in "ABCD": s = R.step(s, sh(b))[0][1]
for b in "ABC": s = R.step(s, br("小明", b))[0][1]
s = R.step(s, adv(14))[0][1]
assert [r for r, _ in R.step(s, br("小明", "D"))] == ["有书超期未还"]
# 要求 4：留存（参照没有重启，只看登记还在）
s = go([(sh("三体"), None), (br("小红", "三体"), "借到")])
assert look(s)["在借"]["小红"] == ["三体"]
# 要求 5：存不进去就说没存上，什么都没变
s0 = go([(sh("三体"), None), (br("小红", "三体"), "借到")])
for req in (br("小明", "三体", True), rt("小红", "三体", True)):
    alts = R.step(s0, req)
    if req[0] == RETURN:
        assert alts == [("没存上", s0)], alts
s1 = go([(sh("三体"), None)])
assert R.step(s1, br("小明", "三体", True)) == [("没存上", s1)]
# 要求 6
go([(br("小明", "不存在的书"), "没这本书")])
s = go([(sh("三体"), None), (br("小红", "三体"), "借到"), (br("小明", "三体"), "被人借走了")])
assert "小明" not in look(s)["在借"] and look(s)["在借"]["小红"] == ["三体"]
go([(sh("三体"), None), (rt("小明", "三体"), "没借过")])
go([(sh("三体"), "上架了"), (sh("三体"), "已经有了")])
print("ok")
