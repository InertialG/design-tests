"""扣减 N：  先（铺垫：手上正好有 N 个）、扣（一步动作，不带 =>，用 {k} 表示扣几个）、照常（扣了还有剩时的结果）、扣光?（正好扣到 0 时的结果，不写就同“照常”）、不够（扣得比有的多时被挡的结果）、剩（一步“看”，用 {k} 表示该剩几个，如 看 剩余（东西=鸡蛋） 是 {k}）
展开：①扣 N+1 个被挡，还剩 N；②正好扣 N 个可以，剩 0；③（N≥2 时）扣 N−1 个可以，剩 1。管“不能扣成负数”这类数量下限（库存、余额、名额的余数）。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "扣减"
KEYS = ["先", "扣", "照常", "扣光?", "不够", "剩"]


def expand(f, D):
    try:
        n = int(f["arg"])
    except ValueError:
        raise dl.FormError("写成“扣减 6：”，N 是手上正好有的数")
    if n < 1:
        raise dl.FormError("N 至少是 1")
    pre = dl.steps_of(f, "先")
    word = lambda k: (f["parts"][k][0][0].strip() if k in f["parts"] else None)
    ok, empty, short = word("照常"), word("扣光") or word("照常"), word("不够")

    def take(k, exp):
        s = dl.one(f, "扣", {"k": k})
        if s["t"] != "do" or s["exp"]:
            raise dl.FormError("「扣：」要是一个不带 => 的动作，结果写在 照常／扣光／不够 里")
        return dict(s, exp=exp)

    def left(k):
        s = dl.one(f, "剩", {"k": k})
        if s["t"] != "look":
            raise dl.FormError("「剩：」要是一步“看”")
        return s

    out = [{"tag": "扣多了", "title": f"有 {n} 个，扣 {n + 1} 个被挡下，一个不扣", "steps": pre + [take(n + 1, short), left(n)]},
           {"tag": "正好扣光", "title": f"有 {n} 个，正好扣 {n} 个可以", "steps": pre + [take(n, empty), left(0)]}]
    if n >= 2:
        out.append({"tag": "差一个", "title": f"有 {n} 个，扣 {n - 1} 个可以，还剩 1 个", "steps": pre + [take(n - 1, ok), left(1)]})
    return out
