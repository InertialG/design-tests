#!/usr/bin/env python3
"""问人的问题（bench/README.md 指标 4、6）。读写模型的 agent 交的 问题.md（一行一条）。

4：拿求解的事去问人：问题里提到范围、步数、整数位数、sig 个数这类词的，算一条。目标 0。
6：题的 case.json 里 "contradictions": [{"name": …, "keys": [词, …]}]，问题里同时出现某条的全部关键词就算问到了。
   没列在里面的问题算“在不矛盾的地方问了”。
这是按词匹配的粗分，只当初步的数；拿不准的要人看 问题.md 原文。
用法：questions.py 题目录 问题.md"""
import sys, os, json, re
SCAFFOLD = ["范围", "步数", "位数", "scope", "steps", "Int 位", "bitwidth", "个数上限", "求解器", "求解时间", "跑得"]
case = json.load(open(os.path.join(sys.argv[1], "case.json"), encoding="utf-8"))
qs = [l.strip(" -*\t") for l in open(sys.argv[2], encoding="utf-8") if l.strip() and not l.startswith("#")]
scaf = [q for q in qs if any(k.lower() in q.lower() for k in SCAFFOLD)]
cons = case.get("contradictions", [])
hit = {c["name"]: [q for q in qs if all(k in q for k in c["keys"])] for c in cons}
asked = {q for v in hit.values() for q in v}
print(f"问题 {len(qs)} 条；拿求解的事问人 {len(scaf)} 条；"
      + (f"题里标的矛盾 {len(cons)} 处，问到 {sum(1 for v in hit.values() if v)} 处；" if cons else "题里没有标矛盾；")
      + f"其余 {len([q for q in qs if q not in asked and q not in scaf])} 条")
for q in scaf: print("  求解的事：" + q[:120])
