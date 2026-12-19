#!/usr/bin/env python3
"""把 Alloy 的一个实例（-t xml 的输出）转成通用 JSON。不认识任何具体模型；别的脚本和项目自己的驱动都从这里读。

用法：instance.py 实例.xml [--out 文件.json]      （不给 --out 打到标准输出）

输出：
  {"状态": [ {字段名: [元组, …]}, … ],   每个状态一个字典（时态模型里一步一个；不是时态模型就只有一个）
   "回到": k,                             轨迹最后一个状态之后回到第 k 个（时态模型的回环）；不是时态模型时只有一个状态，k 是 0
   "sig":  {sig 名: {"one": 真假, "原子": [原子, …]}},   取自第一个状态；不含内建的 Int、String 等。
                                          子集 sig（sig 甲 in 乙）另有 "子集于": [乙, …]
   "字段": {字段名: {"属于": sig 名, "var": 真假}},
   "成员": [ {var sig 名: [原子, …]}, … ]}   每个状态里 var sig（请求、在用的空位、开关）各有哪些原子；sig 里这类标 "var": true
  元组是原子的列表，第一个原子是字段所属 sig 的那个原子（Alloy 的写法）。

原子名的规则（统一，所有脚本都照这个）：
  - one sig 的原子去掉后缀：eventstore$0 → eventstore，这一步$0 → 这一步
  - 别的原子把 $ 去掉：授权$0 → 授权0，事件$12 → 事件12
  - 整数原子换成 JSON 整数："3" → 3
sig 名去掉 this/ 前缀。两个 sig 上有同名的字段时，这两个字段都写成「sig名.字段名」，不同名的照旧只写字段名。
skolem 常量不输出。"""
import json, pathlib, sys
import xml.etree.ElementTree as ET


def _sig_name(label):
    return label[5:] if label.startswith("this/") else label


def load(path):
    insts = list(ET.parse(path).getroot().iter("instance"))
    if not insts:
        raise ValueError(f"{path} 里没有 <instance>")
    first = insts[0]
    sigs, ones = {}, set()
    by_id = {}
    for s in first.iter("sig"):
        by_id[s.get("ID")] = s
        if s.get("builtin") == "yes":
            continue
        one = s.get("one") == "yes"
        atoms = [a.get("label") for a in s.findall("atom")]
        if one:
            ones.update(atoms)
        sigs[_sig_name(s.get("label"))] = {"one": one, "原子": atoms}
        sub = [t.get("ID") for t in s.findall("type")]
        if sub: sigs[_sig_name(s.get("label"))]["_子集于"] = sub

    def nm(a):
        if a in ones:
            return a.split("$")[0]
        try:
            return int(a)
        except ValueError:
            return a.replace("$", "")
    for v in sigs.values():
        v["原子"] = [nm(a) for a in v["原子"]]
        if "_子集于" in v: v["子集于"] = [_sig_name(by_id[i].get("label")) for i in v.pop("_子集于") if i in by_id]

    labels = {}
    for f in first.iter("field"):
        labels.setdefault(f.get("label"), set()).add(f.get("parentID"))

    def key(f):
        owner = _sig_name(by_id[f.get("parentID")].get("label")) if f.get("parentID") in by_id else "?"
        return (f.get("label") if len(labels[f.get("label")]) == 1 else f"{owner}.{f.get('label')}"), owner

    var_sigs = {_sig_name(s.get("label")) for s in first.iter("sig") if s.get("var") == "yes" and s.get("builtin") != "yes"}
    fields, states, members = {}, [], []
    for inst in insts:
        members.append({_sig_name(s.get("label")): [nm(a.get("label")) for a in s.findall("atom")]
                        for s in inst.iter("sig") if _sig_name(s.get("label")) in var_sigs})
        st = {}
        for f in inst.iter("field"):
            k, owner = key(f)
            fields[k] = {"属于": owner, "var": f.get("var") == "yes"}
            st.setdefault(k, []).extend([nm(a.get("label")) for a in t.iter("atom")] for t in f.iter("tuple"))
        states.append(st)
    tl, ll = first.get("tracelength"), first.get("looplength")
    back = int(tl) - int(ll) if tl and ll else None
    for k in var_sigs:
        if k in sigs:
            sigs[k]["var"] = True
    return {"状态": states, "回到": back, "sig": sigs, "字段": fields, "成员": members}


def main():
    args = sys.argv[1:]
    if not args or args[0].startswith("-"):
        sys.exit(__doc__)
    j = json.dumps(load(args[0]), ensure_ascii=False, indent=1)
    if "--out" in args:
        pathlib.Path(args[args.index("--out") + 1]).write_text(j)
    else:
        print(j)


if __name__ == "__main__":
    main()
