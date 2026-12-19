"""候补 N：  先?（铺垫：登记好人、发一个有 N 个名额的东西）、每次（一步，可用 {i}：第 i 个人占一个名额，带 => 结果）、排队（一步，可用 {i}：多出来的第 i 个人，带 => 排上队那种结果）、腾出（一步，可用 {i}：占着的第 i 个人让出来）、在内（一步“看”，可用 {i}：第 i 个人占上了）、不在内（一步“看”，可用 {i}：第 i 个人没占上）、退队?（一步，可用 {i}：排着队的第 i 个人自己不排了）
展开：①满了以后又来两个，都去排队、都没占上；②前面让出一个，排第一的自动补上，排第二的还在外面；③（有退队时）排第一的先不排了，再让出一个，补上的是排第二的。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "候补"
KEYS = ["先?", "每次", "排队", "腾出", "在内", "不在内", "退队?"]


def expand(f, D):
    try:
        n = int(f["arg"])
    except ValueError:
        raise dl.FormError("写成“候补 3：”")
    if n < 1:
        raise dl.FormError("名额至少 1")
    one = lambda k, i: dl.one(f, k, {"i": i})
    for k in ("在内", "不在内"):
        if one(k, 1)["t"] != "look":
            raise dl.FormError(f"「{k}：」要是一步“看”")
    if one("排队", 1)["t"] != "do" or not one("排队", 1)["exp"]:
        raise dl.FormError("「排队：」要是一个带 => 结果 的动作")
    a, b = n + 1, n + 2
    full = dl.steps_of(f, "先") + [one("每次", i) for i in range(1, n + 1)] + [one("排队", a), one("排队", b)]
    out = [
        {"tag": "满了排队", "title": f"{n} 个名额满了，又来两个都去排队",
         "steps": full + [one("不在内", a), one("不在内", b)]},
        {"tag": "让出补上", "title": "让出一个，排第一的补上，排第二的还在外面",
         "steps": full + [one("腾出", 1), one("在内", a), one("不在内", b), one("不在内", 1)]},
    ]
    if f["parts"].get("退队"):
        out.append({"tag": "退队再补", "title": "排第一的先不排了，再让出一个，补上的是排第二的",
                    "steps": full + [one("退队", a), one("腾出", 1), one("在内", b), one("不在内", a)]})
    return out
