#!/usr/bin/env python3
"""把 Alloy 的文本实例（run.sh 输出目录里的 *-solution-0.txt）印成能读的样子。
用法：show.py 实例.txt [只看的名字片段…]
第 0 刻印全部非空的关系；之后每一刻只印和上一刻不一样的。不随时间变的 one sig、整数全集不印。"""
import re, sys
path, only = sys.argv[1], sys.argv[2:]
states, cur = [], None
for line in open(path, encoding="utf-8"):
    line = line.rstrip("\n")
    m = re.match(r"-+State (\d+)( \(loop\))?-+", line)
    if m:
        cur = {}; states.append((m.group(1), bool(m.group(2)), cur)); continue
    if cur is None or "=" not in line: continue
    k, v = line.split("=", 1)
    if k in ("univ", "Int", "seq/Int", "String", "none"): continue
    k = k.replace("this/", "").replace("<:", ".")
    cur[k] = v.replace("$", "")
def trivial(k, v):  # 从头到尾都是 X={X0} 的 one sig
    return v == "{%s0}" % k and all(st.get(k) == v for _, _, st in states)
prev = None
for idx, loop, st in states:
    print(f"── 第 {idx} 刻" + ("（序列从这里绕回）" if loop else ""))
    n = 0
    for k, v in st.items():
        if only and not any(o in k for o in only): continue
        if prev is None:
            if v == "{}" or trivial(k, v): continue
        elif prev.get(k) == v: continue
        print(f"   {k} = {v}"); n += 1
    if n == 0: print("   （和上一刻一样）")
    prev = st
