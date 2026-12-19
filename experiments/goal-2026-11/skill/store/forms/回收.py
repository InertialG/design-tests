"""回收：  先?（铺垫）、删（一步，带 => 结果）、不见（删了以后在原处看不到，一步或几步“看”）、在（回收站里看得到，一步或几步“看”）、救（一步，带 => 结果）、回来（救回以后原处又看得到，带期望的步骤）、清空?（一步，彻底清掉）、救不回?（一步，清空以后再救，带 => 结果）
展开：①删了→原处不见、回收站里有→救回来→原处又有，一个用例；②（有清空时）删了→清空→再救救不回、原处也没有，一个用例。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "回收"
KEYS = ["先?", "删", "不见", "在", "救", "回来", "清空?", "救不回?"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    rm = dl.one(f, "删")
    back = dl.one(f, "救")
    if rm["t"] != "do" or not rm["exp"] or back["t"] != "do" or not back["exp"]:
        raise dl.FormError("「删：」和「救：」都要是一个带 => 结果 的动作")
    gone, there, again = dl.steps_of(f, "不见"), dl.steps_of(f, "在"), dl.steps_of(f, "回来")
    if not dl.asserted(gone) or not dl.asserted(there) or not dl.asserted(again):
        raise dl.FormError("「不见：」「在：」「回来：」都要有带期望的步骤")
    out = [{"tag": "删了救回", "title": "删了以后原处不见、回收站里有，救回来又回到原处",
            "steps": pre + [rm] + gone + there + [back] + again}]
    if "清空" in f["parts"]:
        if "救不回" not in f["parts"]:
            raise dl.FormError("写了「清空：」就要写「救不回：」")
        nope = dl.one(f, "救不回")
        if nope["t"] != "do" or not nope["exp"]:
            raise dl.FormError("「救不回：」要是一个带 => 结果 的动作")
        out.append({"tag": "清空以后", "title": "删了又清空回收站，就救不回来了",
                    "steps": pre + [rm] + dl.steps_of(f, "清空") + [nope] + gone})
    return out
