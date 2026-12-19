"""叫法：  先?（铺垫：登记好那个人／那样东西，连同外号、编号）、叫法（一行，用、隔开：同一个人／东西的几种叫法，如 3、老王、王）、做（一步或几步，参数里用 {叫法} 占位，动作带 => 照常的结果）、看（几步“看”：做完以后该成立的，查的时候用全名）
展开：每种叫法一个用例：用这种叫法做同一件事，结果和用全名做一样，之后的检查成立。管“敲编号、外号、名字开头几个字都能认出同一个人”这种“别每次打全名”的要求。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "叫法"
KEYS = ["先?", "叫法", "做", "看"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    names = [x.strip() for x in f["parts"]["叫法"][0][0].replace("，", "、").split("、") if x.strip()]
    if len(names) < 2:
        raise dl.FormError("「叫法：」至少写两种，用、隔开")
    look = dl.steps_of(f, "看")
    if not look or any(s["t"] != "look" for s in look):
        raise dl.FormError("「看：」下面写一步或几步“看”")
    out = []
    for i, n in enumerate(names, 1):
        act = dl.steps_of(f, "做", {"叫法": n})
        if not act or not any(s["t"] == "do" and s["exp"] for s in act):
            raise dl.FormError("「做：」下面至少一步带 => 照常结果 的动作，参数里用 {叫法}")
        out.append({"tag": f"叫法{i}", "title": f"敲「{n}」来指他，和敲全名一样", "steps": pre + act + look})
    return out
