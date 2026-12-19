"""查无：  先?（铺垫：登记好真的那个人／那样东西）、真（参数=真的值，如 谁=小明）、错（参数=敲错的值，如 谁=小名）、逐个（每行一步动作，参数里用 {真错} 占位，带 => 照常的结果）、被挡（敲错时的结果名，如 查无此人）、不变（几步“看”：敲错以后什么都没变）
展开：①把“逐个”里每个动作都用敲错的值做一遍，每个都得到“被挡”的结果，之后“不变”的检查成立；②同样这些动作用真的值做一遍，每个都照常。管“名字敲错／东西不存在时提醒、什么都不记”这种对许多动作都一样的规矩。"""
import sys, re

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "查无"
KEYS = ["先?", "真", "错", "逐个", "被挡", "不变"]


def _val(f, k):
    t = f["parts"][k][0][0].strip()
    m = re.fullmatch(r"(\S+?)=(\S+)", t)
    if not m:
        raise dl.FormError(f"「{k}：」写成 参数=值，如 谁=小明")
    return m.group(1), m.group(2)


def expand(f, D):
    pre = dl.steps_of(f, "先")
    (p1, real), (p2, wrong) = _val(f, "真"), _val(f, "错")
    if p1 != p2 or real == wrong:
        raise dl.FormError("「真：」「错：」要是同一个参数的两个不同的值")
    blocked = f["parts"]["被挡"][0][0].strip()
    bad = dl.steps_of(f, "逐个", {"真错": wrong})
    good = dl.steps_of(f, "逐个", {"真错": real})
    if not bad or any(s["t"] != "do" or not s["exp"] for s in good):
        raise dl.FormError("「逐个：」下面每行一个带 => 照常结果 的动作，参数里用 {真错}")
    same = dl.steps_of(f, "不变")
    if not same or any(s["t"] != "look" for s in same):
        raise dl.FormError("「不变：」下面写一步或几步“看”")
    bad = [dict(s, exp=blocked) for s in bad]
    return [{"tag": "敲错都挡", "title": f"敲成「{wrong}」时，每样都提醒{blocked}，什么都没记", "steps": pre + bad + same},
            {"tag": "敲对照常", "title": f"同样这几样用「{real}」做，都照常", "steps": pre + good}]
