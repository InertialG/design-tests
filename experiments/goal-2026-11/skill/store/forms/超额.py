"""超额 N：  先?（铺垫）、每次（一步，可用 {i}：第 i 次，带 => 照常的结果）、超出（一步，第 N+1 次，带 => 照样收下但不算数的结果）、之后?（超出以后看什么：算数的还是 N 个的样子、记录里多了这一条）、腾出?（一步：撤掉前面算数的一个）、腾出后?（腾出以后成立的步骤：原来不算数的那一条补上算数）
展开：①做满 N 次都照常算数，第 N+1 次不挡、照样收下，只是不算数，之后的检查成立；②（有腾出时）满了、多出一次不算数的，再撤掉前面一个，腾出后的检查成立。
管“超过上限不拦人、只是不算”（每周最多 5 场算分、第 6 场照录不计分；每天前 3 次有积分、之后照做不加分）。和“上限”的区别：上限的第 N+1 次被挡、什么都不记。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "超额"
KEYS = ["先?", "每次", "超出", "之后?", "腾出?", "腾出后?"]


def expand(f, D):
    try:
        n = int(f["arg"])
    except ValueError:
        raise dl.FormError("写成“超额 5：”，数字是算数的个数")
    if n < 1:
        raise dl.FormError("超额 后面的数至少是 1")
    pre = dl.steps_of(f, "先")
    each = [dict(dl.one(f, "每次", {"i": i, "n": n}), grp="每次") for i in range(1, n + 1)]
    over = dl.one(f, "超出", {"i": n + 1, "n": n})
    if over["t"] != "do" or not over["exp"] or not each[0].get("exp"):
        raise dl.FormError("「每次：」「超出：」都要是带 => 结果 的动作")
    if over["exp"] == each[0]["exp"]:
        raise dl.FormError("「超出：」的结果要和「每次：」不一样（照收但不算数的那种结果），否则就看不出不算数")
    after = dl.steps_of(f, "之后", {"n": n})
    cases = [{"tag": "多一次不算", "title": f"前 {n} 次都照常算数，第 {n + 1} 次照样收下、只是不算数", "steps": pre + each + [over] + after}]
    if "腾出" in f["parts"]:
        free = dl.one(f, "腾出", {"n": n})
        later = dl.steps_of(f, "腾出后", {"n": n})
        if not dl.asserted(later):
            raise dl.FormError("有「腾出：」时要写「腾出后：」，带期望的步骤")
        cases.append({"tag": "腾出补上", "title": f"多出来不算数的那一次，前面撤掉一个以后补上算数", "steps": pre + each + [over, free] + later})
    return cases
