"""名下：  先?（铺垫：东西已经归在某个人名下）、本人（参数=归的那个人，如 谁=小王）、别人（同一个参数=不相干的人，如 谁=小李）、管事?（同一个参数=能替所有人做主的人，如 谁=老陈）、逐个（每行一步动作，做事的人写成 {谁}，带 => 本人做时照常的结果）、被挡（别人做时的结果名，如 不在你名下）、不变（几步“看”：别人做完以后东西原样）
展开：①别人把“逐个”里每样都做一遍，每样都得到“被挡”的结果，之后“不变”的检查成立；②本人做同样这几样，都照常；③（有管事时）管事的人做同样这几样，也都照常。管“东西归谁谁才能动，别人动不了（管事的人例外）”这种对许多动作都一样的规矩。"""
import sys, re

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "名下"
KEYS = ["先?", "本人", "别人", "管事?", "逐个", "被挡", "不变"]


def _val(f, k):
    t = f["parts"][k][0][0].strip()
    m = re.fullmatch(r"(\S+?)=(\S+)", t)
    if not m:
        raise dl.FormError(f"「{k}：」写成 参数=值，如 谁=小王")
    return m.group(1), m.group(2)


def expand(f, D):
    pre = dl.steps_of(f, "先")
    (p1, owner), (p2, other) = _val(f, "本人"), _val(f, "别人")
    if p1 != p2 or owner == other:
        raise dl.FormError("「本人：」「别人：」要是同一个参数的两个不同的值")
    boss = None
    if "管事" in f["parts"]:
        p3, boss = _val(f, "管事")
        if p3 != p1 or boss in (owner, other):
            raise dl.FormError("「管事：」要是同一个参数、和本人别人都不同的值")
    blocked = f["parts"]["被挡"][0][0].strip()
    good = dl.steps_of(f, "逐个", {"谁": owner})
    if not good or any(s["t"] != "do" or not s["exp"] for s in good):
        raise dl.FormError("「逐个：」下面每行一个带 => 照常结果 的动作，做事的人写成 {谁}")
    if any(s["exp"] == blocked for s in good):
        raise dl.FormError("「逐个：」里照常的结果不能和「被挡：」一样")
    bad = [dict(s, exp=blocked) for s in dl.steps_of(f, "逐个", {"谁": other})]
    same = dl.steps_of(f, "不变")
    if not same or any(s["t"] != "look" for s in same):
        raise dl.FormError("「不变：」下面写一步或几步“看”")
    out = [{"tag": "别人都挡", "title": f"{other}来做，每样都提醒{blocked}，东西原样", "steps": pre + bad + same},
           {"tag": "本人照常", "title": f"{owner}自己做同样这几样，都照常", "steps": pre + good}]
    if boss:
        out.append({"tag": "管事照常", "title": f"{boss}来做同样这几样，也都照常",
                    "steps": pre + dl.steps_of(f, "逐个", {"谁": boss})})
    return out
