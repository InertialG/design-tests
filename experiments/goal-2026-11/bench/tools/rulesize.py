#!/usr/bin/env python3
"""规则本身的长短（bench/README.md 指标 8）：行数、字数、编号规则条数（形如 **S1 …** 的）。
用法：rulesize.py rules.md [更多…]"""
import sys, re
for p in sys.argv[1:]:
    t = open(p, encoding="utf-8").read()
    rules = re.findall(r"^\s*-\s+\*\*([A-Z]\d+)\b", t, re.M)
    print(f"{p}：{t.count(chr(10))} 行，{len(re.sub(r'\s', '', t))} 字，编号规则 {len(rules)} 条")
