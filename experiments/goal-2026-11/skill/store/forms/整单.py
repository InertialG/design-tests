"""整单：  先?（铺垫）、整单（一步动作：一次办好几样，其中一样有问题，带 => 被挡的结果）、不变（几步“看”：其余几样、钱、记录都和之前一样）、改好?（一步：把有问题的那样去掉或改对再做，带 => 照常的结果）、之后?（改好以后看什么）
展开：①一次办好几样、其中一样有问题时整个被挡，别的几样一样也没动；②（有改好时）改好再做一次就照常，之后的检查成立。管“要么全办、要么全不办”的一单多样（一单几样货、一次登记几个人）。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "整单"
KEYS = ["先?", "整单", "不变", "改好?", "之后?"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    whole = dl.one(f, "整单")
    if whole["t"] != "do" or not whole["exp"]:
        raise dl.FormError("「整单：」要是一个带 => 被挡结果 的动作")
    same = dl.steps_of(f, "不变")
    if not same or any(s["t"] != "look" for s in same):
        raise dl.FormError("「不变：」下面写一步或几步“看”，查别的几样都没动")
    out = [{"tag": "整单被挡", "title": "一单里有一样不行，整单都不记，别的几样一样没动", "steps": pre + [whole] + same}]
    if "改好" in f["parts"]:
        fix = dl.one(f, "改好")
        if fix["t"] != "do" or not fix["exp"]:
            raise dl.FormError("「改好：」要是一个带 => 照常结果 的动作")
        if fix["exp"] == whole["exp"]:
            raise dl.FormError("「改好：」的结果和「整单：」一样，就没改好")
        out.append({"tag": "改好照常", "title": "把不行的那样改好再记，就照常", "steps": pre + [whole, fix] + dl.steps_of(f, "之后")})
    return out
