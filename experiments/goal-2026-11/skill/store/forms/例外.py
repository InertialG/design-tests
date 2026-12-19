"""例外：  先（铺垫：摆好平常会被拦的情形）、平常（一步，带 => 被拦的结果）、例外（同一件事按例外的办法做，一步，带 => 照常的结果）、之后?（例外放行以后看什么）
展开：①平常这样做被拦；②同样的情形按例外的办法做就放行，之后的检查成立。两条规则各管一段时用（平常卡名额、抢修照拿；平常要本人、管理员可以代办）。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "例外"
KEYS = ["先", "平常", "例外", "之后?"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    usual, special = dl.one(f, "平常"), dl.one(f, "例外")
    for k, s in (("平常", usual), ("例外", special)):
        if s["t"] != "do" or not s["exp"]:
            raise dl.FormError(f"「{k}：」要是一个带 => 结果 的动作")
    if usual["exp"] == special["exp"]:
        raise dl.FormError("「平常：」和「例外：」的结果一样，就不是例外了")
    return [
        {"tag": "平常被拦", "title": "平常这样做，被挡下", "steps": pre + [usual]},
        {"tag": "例外放行", "title": "同样的情形按例外的办法做，就放行", "steps": pre + [special] + dl.steps_of(f, "之后")},
    ]
