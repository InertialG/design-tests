#!/usr/bin/env python3
"""把一个实例按刻印出来：第 0 刻全印（就是起点，看归纳的反例先看它到不到得了），之后每一刻只印变了的。
请求、在用的空位这些 var sig 的成员也算在内（instance.py 的「成员」）。

用法：steps.py 实例.xml"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import instance


def fmt(ts):
    return "{" + ", ".join("->".join(str(x) for x in t) if isinstance(t, list) else str(t) for t in sorted(ts, key=str)) + "}"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    d = instance.load(sys.argv[1])
    prev = None
    for i, (st, mem) in enumerate(zip(d["状态"], d.get("成员") or [{}] * len(d["状态"]))):
        cur = {**{k: [[a] for a in v] for k, v in mem.items()}, **st}
        keys = sorted(cur) if prev is None else sorted(k for k in cur if cur[k] != prev.get(k))
        mark = "（回到这里）" if d.get("回到") == i else ""
        print(f"── 第 {i} 刻{mark}")
        for k in keys:
            print(f"  {k} = {fmt(cur[k])}")
        prev = cur


if __name__ == "__main__":
    main()
