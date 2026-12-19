"""撤销：  先?（铺垫）、记（一步，带 => 结果：记错了的那一条）、撤（一步，带 => 结果：把它撤掉）、不算（撤了以后像没记过：带期望的步骤）、留痕?（撤了以后记录里还看得到它：带期望的步骤）、再撤?（同一条再撤一次，带 => 被挡的结果）
展开：①记了→撤掉→不算数（有留痕时再查记录里还在）；②（有再撤时）记了→撤掉→再撤被挡→仍然不算数。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "撤销"
KEYS = ["先?", "记", "撤", "不算", "留痕?", "再撤?"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    rec, undo = dl.one(f, "记"), dl.one(f, "撤")
    if rec["t"] != "do" or not rec["exp"] or undo["t"] != "do" or not undo["exp"]:
        raise dl.FormError("「记：」和「撤：」都要是一个带 => 结果 的动作")
    gone = dl.steps_of(f, "不算")
    if not dl.asserted(gone):
        raise dl.FormError("「不算：」要有带期望的步骤（撤掉以后库存、名单回到没记过的样子）")
    trace = dl.steps_of(f, "留痕")
    out = [{"tag": "撤了不算", "title": "记错了撤掉，就当没记过" + ("，但记录里还留着" if trace else ""),
            "steps": pre + [rec, undo] + gone + trace}]
    if "再撤" in f["parts"]:
        again = dl.one(f, "再撤")
        if again["t"] != "do" or not again["exp"]:
            raise dl.FormError("「再撤：」要是一个带 => 结果 的动作")
        out.append({"tag": "再撤被挡", "title": "撤过的再撤一次，被挡下，账不再变",
                    "steps": pre + [rec, undo, again] + gone})
    return out
