"""筛选：  先（铺垫：放好几样分属不同类、或名字各异的东西）、筛（一个带筛选参数的查看，只写“查看名（参数=值）”，不写期望）、有（应该筛出来的，用、隔开）、没有（不该筛出来的，用、隔开）、全?（同一个查看不带筛选参数，只写“查看名”）
展开：①筛出来的里每个“有”都在、每个“没有”都不在；②（有全时）不筛的时候“有”和“没有”都在。管“只看某一类／按名字搜”。"""
import sys

dl = sys.modules.get("__main__")
if not hasattr(dl, "steps_of"):          # 不是从 dl.py 跑起来的时候
    import dl

NAME = "筛选"
KEYS = ["先", "筛", "有", "没有", "全?"]


def expand(f, D):
    pre = dl.steps_of(f, "先")
    names = lambda k: [x.strip() for x in f["parts"][k][0][0].replace("，", "、").split("、") if x.strip()]
    yes, no = names("有"), names("没有")
    if not yes or not no:
        raise dl.FormError("「有：」「没有：」都至少写一个")
    q = f["parts"]["筛"][0][0].strip()
    looks = [dl.parse_step(f"看 {q} 含 {x}") for x in yes] + [dl.parse_step(f"看 {q} 不含 {x}") for x in no]
    out = [{"tag": "筛出", "title": "只筛出该有的，别的不混进来", "steps": pre + looks}]
    if "全" in f["parts"]:
        a = f["parts"]["全"][0][0].strip()
        out.append({"tag": "不筛", "title": "不筛的时候全都在", "steps": pre + [dl.parse_step(f"看 {a} 含 {x}") for x in yes + no]})
    return out
