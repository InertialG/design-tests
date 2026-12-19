#!/usr/bin/env python3
"""改了写法以后，和改之前逐条比结论：只快不对没用（references/rules.md「跑得慢」）。

用法：alloy_cmp.py 旧的/results.json 新的/results.json
两边都有的命令逐条比「结论」（成立 / 出反例 / 有实例 / 没有 / 超时 / 出错），印出不同的和合计用时；有不同时退出码 1。"""
import json, sys


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    old = {r["命令"]: r for r in json.load(open(sys.argv[1], encoding="utf-8"))}
    new = {r["命令"]: r for r in json.load(open(sys.argv[2], encoding="utf-8"))}
    both = [k for k in old if k in new]
    diff = [k for k in both if old[k]["结论"] != new[k]["结论"]]
    so = sum(old[k].get("秒") or 0 for k in both); sn = sum(new[k].get("秒") or 0 for k in both)
    print(f"两边都有的命令 {len(both)} 条，结论不同 {len(diff)} 条；用时 旧 {so:.0f} 秒 → 新 {sn:.0f} 秒")
    for k in diff:
        print(f"  {k}：{old[k]['结论']} → {new[k]['结论']}")
    only = sorted(set(old) ^ set(new))
    if only:
        print("只在一边有的命令：" + "、".join(only))
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
