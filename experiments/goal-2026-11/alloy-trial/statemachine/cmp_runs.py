#!/usr/bin/env python3
"""比两个模型整文件跑的结果：每条命令 SAT/UNSAT 是否一样、各用了多少毫秒。
用法：cmp_runs.py 旧的输出目录 新的输出目录（run.sh 的 _out_<模型名>，里面有 receipt.json）
只在一边有的命令单列（改写法时去掉或新加的）。"""
import sys, json, os
def load(d):
    r = json.load(open(os.path.join(d, "receipt.json"), encoding="utf-8"))
    out = {}
    for n, c in r["commands"].items():
        sol = c.get("solution") or []
        out[n] = (c.get("type"), any(s.get("instances") for s in sol), sum(s.get("duration", 0) for s in sol))
    return out
a, b = load(sys.argv[1]), load(sys.argv[2])
same = diff = 0; ta = tb = 0
for n in a:
    if n not in b: continue
    ta += a[n][2]; tb += b[n][2]
    if a[n][1] != b[n][1]:
        diff += 1; print(f"  结果不同：{a[n][0]} {n}  旧 {'有实例' if a[n][1] else '无实例'} → 新 {'有实例' if b[n][1] else '无实例'}")
    else:
        same += 1
only_a = [n for n in a if n not in b]; only_b = [n for n in b if n not in a]
print(f"共同的命令 {same + diff} 条，结果相同 {same}，不同 {diff}；这些命令求解合计 旧 {ta/1000:.0f} 秒 → 新 {tb/1000:.0f} 秒")
if only_a: print("  只在旧的：" + "、".join(only_a))
if only_b: print("  只在新的：" + "、".join(only_b))
slow = sorted(((b[n][2] - a[n][2], n) for n in a if n in b), reverse=True)[:3]
print("  变慢最多：" + "，".join(f"{n} +{d/1000:.0f}s" for d, n in slow if d > 0))
