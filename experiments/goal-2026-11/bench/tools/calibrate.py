#!/usr/bin/env python3
"""校准尺子（bench/README.md「开发集、留出集、校准」）：
题目录 models/ 下，good*.als 必须三项（放宽、卡过头、空转）都是 0；其余每个必须至少有一项不是 0。
一个一个跑（每个模型内部两路并行），结果写到 题目录/calibration.md。

用法：calibrate.py 题目录 对照表.json [--alt]"""
import sys, os, json, subprocess, glob, time, argparse
HERE = os.path.dirname(os.path.abspath(__file__))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("case"); ap.add_argument("map"); ap.add_argument("--alt", action="store_true")
    a = ap.parse_args()
    seqf = os.path.join(a.case, "seqs.json")
    subprocess.run([sys.executable, os.path.join(HERE, "seqs.py"), a.case, "--out", seqf], check=True, capture_output=True)
    rows = []
    for m in sorted(glob.glob(os.path.join(a.case, "models", "*.als"))):
        name = os.path.basename(m)
        keep = f"/tmp/bench_cal_{name[:-4]}"
        t0 = time.time()
        r = subprocess.run([sys.executable, os.path.join(HERE, "measure.py"), a.case, m, a.map, "--seqs", seqf, "--keep", keep, "--secs", "1800"]
                           + (["--alt"] if a.alt else []), capture_output=True, text=True)
        res = json.load(open(os.path.join(keep, "result.json"), encoding="utf-8")) if r.returncode == 0 else None
        v = subprocess.run([sys.executable, os.path.join(HERE, "vacuity.py"), m], capture_output=True, text=True)
        vac = v.stdout.count("  空转：")
        if res is None:
            rows.append((name, "出错", r.stdout[-500:] + r.stderr[-1500:], 0)); continue
        loose, tight = len(res["loose"]), len(res["tight"])
        caught = loose + tight + vac > 0
        ok = (not caught) if name.startswith(("good", "equiv")) else caught
        first = (res["loose"] + res["tight"])[:1]
        detail = first[0].get("diff", "走不通：" + first[0]["requests"]) if first else (v.stdout.strip().splitlines()[-1] if vac else "")
        rows.append((name, f"放宽 {loose}，卡过头 {tight}，空转 {vac}", ("✓ " if ok else "✗ ") + detail, round(time.time() - t0)))
        print(rows[-1], flush=True)
    with open(os.path.join(a.case, "calibration.md"), "w", encoding="utf-8") as f:
        f.write(f"# 校准结果（{time.strftime('%Y-%m-%d %H:%M')}）\n\ngood、equiv 开头的必须全是 0（equiv 是对外行为和 good 一样、只有内部状态不同的变体），其余必须至少一项不是 0。✓ 是符合，✗ 是不符合。\n\n")
        f.write("| 模型 | 结果 | 第一处 | 秒 |\n|---|---|---|---|\n")
        for n, res, d, s in rows:
            f.write(f"| {n} | {res} | {d.replace('|', '/')} | {s} |\n")

if __name__ == "__main__":
    main()
