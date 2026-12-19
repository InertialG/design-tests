#!/usr/bin/env python3
"""把 图书角.als + goals.als 交给 Alloy，每个 run 出一条最短的场景，转成 design.dl 里的「例」。
用法：gen.py OUT_PROJECT   （在里面写 design/design.dl，并拷进 example 的 app.py、driver.py）"""
import json, glob, os, re, shutil, subprocess, sys, pathlib, time
HERE = pathlib.Path(__file__).resolve().parent
JAVA = os.environ.get("ALLOY_JAVA", "java")
JAR = os.environ.get("ALLOY_JAR", "alloy.jar")
EX = HERE.parent / "skill" / "example"
PEOPLE = ["小明", "小红", "小刚"]
BOOKS = ["三体", "球状闪电", "流浪地球", "乡村教师", "带上她的眼睛"]
GROUPS = [("得_", "每种结果都走到一次"), ("撞_", "两个挡借书的条件同时成立时先说哪个"),
          ("界_", "数量和期限的边界"), ("坏_", "存不进去时明说没存上，过后再做照常")]

def name(atom):
    k, i = atom.split("$"); i = int(i)
    return PEOPLE[i] if k == "人" else BOOKS[i] if k == "书" else k

def one(rel):
    return name(rel[0][0]) if rel else None

def scenario(sol):
    steps, last, who = [], None, []
    for inst in sol["instances"]:
        v = inst["values"]; s = v["这一步$0"]; last = v["账$0"]
        act = one(s["做"])
        if not act:
            continue
        p, b, r = one(s["谁"]), one(s["哪本"]), one(s["得"])
        if p and p not in who: who.append(p)
        if act == "过天":
            steps.append(f"过 {s['几天'][0][0]} 天"); continue
        if s["故障"] and r == "没存上":      # 故障只在真写账时才看得出来；被别的理由挡下的那一步不带
            steps.append("故障 存不进去")
        args = {"上架": f"书={b}", "借书": f"谁={p}，书={b}", "还书": f"谁={p}，书={b}"}[act]
        steps.append(f"{act}（{args}） => {r}")
    # 末尾：照模型最后的账，看一遍
    today = int(last["今天"][0][0]); day = {name(b): int(d) for b, d in last["借日"]}
    hold = {}
    for p, b in last["在借"]: hold.setdefault(name(p), []).append(name(b))
    for p in who:
        mine = hold.get(p, [])
        steps.append(f"看 在借（谁={p}） " + (f"共 {len(mine)} 条" if mine else "为空"))
        late = any(today - day[b] >= 14 for b in mine)
        steps.append(f"看 超期名单 {'含' if late else '不含'} {p}")
    steps.append(f"看 在借总数 是 {len(last['在借'])}")
    return steps

def main(out):
    out = pathlib.Path(out); work = HERE / "_gen"
    model = "".join(l for l in open(HERE / "图书角.als") if not l.startswith("check ")) + open(HERE / "goals.als").read()
    (HERE / "_gen.als").write_text(model)
    t = time.time()
    r = None if (work / "receipt.json").exists() and "--reuse" in sys.argv else subprocess.run([JAVA, "-jar", JAR, "exec", "-f", "-q", "-s", "glucose", "-t", "json", "-c", "*", "-o", str(work), str(HERE / "_gen.als")],
                       capture_output=True, text=True)
    secs = time.time() - t
    rec = json.load(open(work / "receipt.json"))
    goals = re.findall(r"^run (\S+)", open(HERE / "goals.als").read(), re.M)
    got, none = {}, []
    for g in goals:
        f = work / f"{g}-solution-0.json"
        if f.exists(): got[g] = scenario(json.load(open(f)))
        else: none.append(g)
    head = [l.rstrip("\n") for l in open(EX / "design" / "design.dl")]
    head = head[1:head.index(next(l for l in head if l.startswith("要求")))]
    # 原设计没给「上架」写存不进去的结果（要求 5 只点了借书、还书）；模型里写账的动作都会，这里补上
    lines = [l.replace("结果：上架了、已经有了", "结果：上架了、已经有了、没存上") for l in head]
    n = 0
    for pre, title in GROUPS:
        n += 1
        lines += [f"要求 {n}（一般，我定的）：{title}"]
        for g, st in got.items():
            if g.startswith(pre):
                lines += [f"  例 {g[2:].replace('_', '、')}："] + ["    " + s for s in st]
        lines += [""]
    (out / "design").mkdir(parents=True, exist_ok=True)
    (out / "design" / "design.dl").write_text("\n".join(lines) + "\n")
    for f in ("app.py", "driver.py"): shutil.copy(EX / f, out / f)
    print(f"求解 {secs:.0f} 秒；{len(goals)} 个目标，出了场景 {len(got)} 个，找不到 {len(none)} 个：{'、'.join(none) or '无'}")

if __name__ == "__main__":
    main(sys.argv[1])
