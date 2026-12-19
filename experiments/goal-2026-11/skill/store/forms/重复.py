"""重复：  先?（铺垫）、记（一步动作，带 => 照常的结果：头一次记）、再记（同样的东西再记一次，一步，带 => 被挡的结果）、不变（几步“看”：再记以后和只记一次时一样）、改用?（一步：换个说法再做——改分、换个名字、加个记号，带 => 照常的结果）、之后?（改用以后看什么）
展开：①记一次照常→再记被挡→看到的和只记一次一样；②（有改用时）被挡以后按正当的办法再做就照常，之后的检查成立。管“同一样东西不许记两遍”（同一题记两次分、同名登记、同名题目、补交已交过的）。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "重复"
KEYS = ["先?", "记", "再记", "不变", "改用?", "之后?"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    first, again = dl.one(f, "记"), dl.one(f, "再记")
    for k, s in (("记", first), ("再记", again)):
        if s["t"] != "do" or not s["exp"]:
            raise dl.FormError(f"「{k}：」要是一个带 => 结果 的动作")
    if first["exp"] == again["exp"]:
        raise dl.FormError("「再记：」的结果和「记：」一样，就没挡住")
    same = dl.steps_of(f, "不变")
    if not same or any(s["t"] != "look" for s in same):
        raise dl.FormError("「不变：」下面写一步或几步“看”，查再记以后和只记一次时一样")
    out = [{"tag": "再记被挡", "title": "同样的再记一遍，被挡下，还是只算一次", "steps": pre + [first, again] + same}]
    if "改用" in f["parts"]:
        fix = dl.one(f, "改用")
        if fix["t"] != "do" or not fix["exp"]:
            raise dl.FormError("「改用：」要是一个带 => 照常结果 的动作")
        out.append({"tag": "改用照常", "title": "被挡以后换个正当的办法，就照常", "steps": pre + [first, again, fix] + dl.steps_of(f, "之后")})
    return out
