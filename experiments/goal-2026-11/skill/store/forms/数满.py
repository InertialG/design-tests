"""数满 N：  先?（铺垫）、起?（{i} 从几数起，默认 1）、每次（一步或几步，可用 {i}：数一个；几步时一起算一个，如“排队、叫到”）、之前（数到 N−1 个时成立的步骤）、之后（数过 N 个时成立的步骤）、刚好（之前|之后：正好数到 N 个算哪边）
展开：每次做 N−1 遍、正好 N 遍、N+1 遍，三个用例，分别查之前／刚好那一边／之后。管“攒够 N 个（隔 N 章、满 N 次）才算数／才提醒”这类按个数而不是按时间的门槛。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "数满"
KEYS = ["先?", "起?", "每次", "之前", "之后", "刚好"]


def expand(f, D):
    try:
        n = int(f["arg"])
    except ValueError:
        raise dl.FormError("写成“数满 30：”，数字是门槛的个数")
    if n < 1:
        raise dl.FormError("数满 后面的数至少是 1")
    start = int(f["parts"]["起"][0][0]) if "起" in f["parts"] else 1
    edge = (f["parts"].get("刚好") or [("", 0)])[0][0]
    if edge not in ("之前", "之后"):
        raise dl.FormError("「刚好：」要写 之前 或 之后（正好数到 N 个算哪边）")
    pre, before, after = dl.steps_of(f, "先"), dl.steps_of(f, "之前"), dl.steps_of(f, "之后")
    if not dl.asserted(before) or not dl.asserted(after):
        raise dl.FormError("「之前：」「之后：」都要有带期望的步骤")

    def times(k):
        out = []
        for j in range(k):
            out += [dict(s, grp="每次") for s in dl.steps_of(f, "每次", {"i": start + j})]
        return out

    return [
        {"tag": "差一个", "title": f"只数到 {n - 1} 个，还差一个", "steps": pre + times(n - 1) + before},
        {"tag": "正好", "title": f"正好数到 {n} 个", "steps": pre + times(n) + (before if edge == "之前" else after)},
        {"tag": "多一个", "title": f"数到 {n + 1} 个", "steps": pre + times(n + 1) + after},
    ]
