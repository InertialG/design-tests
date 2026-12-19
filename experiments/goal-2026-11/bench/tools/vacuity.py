#!/usr/bin/env python3
"""查模型自己的检查有没有空转（bench/README.md 指标 3）。

每条 `check 名 { A implies B } for 范围`，改写成 `run 名__前提 { A } for 同一个范围`，跑一遍：
前提在它自己的范围里一条实例都没有，这条检查就是空转（永远“成立”，什么也没查）。
最外层不是 implies 的检查（前提就是“任意一刻”），只要 fact 本身有解就不空转，另用一条 `run {} for 同一个范围` 查。

用法：vacuity.py 模型.als [--secs 900]"""
import sys, os, re, argparse, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from measure import mask_comments, strip_commands, run_alloy, solutions


def checks(text):
    """[(名字, 前提或 None, 范围)]"""
    m_ = mask_comments(text)
    out = []
    for m in re.finditer(r"^[ \t]*check\s+(\w+)\s*\{", m_, re.M):
        i = m.end() - 1; d = 0
        for j in range(i, len(m_)):
            d += {"{": 1, "}": -1}.get(m_[j], 0)
            if d == 0: break
        body = m_[i + 1:j]
        rest = m_[j + 1:m_.find("\n", j) if m_.find("\n", j) >= 0 else len(m_)]
        sm = re.match(r"\s*for\s+(.*\S)", rest)
        scope = sm.group(1) if sm else "3"
        out.append((m.group(1), top_implies(body), scope))
    return out


def top_implies(body):
    """最外层（不在括号、花括号里）的第一个 implies 之前的部分。没有就是 None。"""
    d = 0
    for m in re.finditer(r"[(){}\[\]]|\bimplies\b|=>", body):
        t = m.group(0)
        if t in "({[": d += 1
        elif t in ")}]": d -= 1
        elif d == 0:
            return body[:m.start()].strip()
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model"); ap.add_argument("--secs", type=int, default=900)
    a = ap.parse_args()
    text = open(a.model, encoding="utf-8").read()
    cs = checks(text)
    base = strip_commands(text)
    lines = [base, "\n-- ═════ bench：每条检查的前提 ═════"]
    for name, pre, scope in cs:
        lines.append(f"run {name}__pre {{ {pre if pre else ''} }} for {scope}")
    work = tempfile.mkdtemp(prefix="bench_vac_")
    try:
        als = os.path.join(work, "vac.als")
        open(als, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        secs, _ = run_alloy(als, os.path.join(work, "out"), a.secs)
        sols, _ = solutions(os.path.join(work, "out"))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    vac = [n for n, _, _ in cs if sols.get(f"{n}__pre") is None]
    print(f"{os.path.basename(a.model)}：检查 {len(cs)} 条，空转 {len(vac)} 条，{secs:.0f} 秒")
    for n in vac:
        pre = next(p for x, p, _ in cs if x == n)
        print(f"  空转：{n}（前提：{pre or '无，fact 本身无解'}）")
    sys.exit(1 if vac else 0)


if __name__ == "__main__":
    main()
