"""在一个仓库的提交历史上回放：每次提交改到的 .als，新版本有多少格的指纹是上一版没有的（要重解的）。几种指纹各算一遍。"""
import subprocess, sys, json, collections
sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
import cut2, loosen
repo, sub = sys.argv[1], sys.argv[2]
git = lambda *a: subprocess.run(["git", "-C", repo, "-c", "core.quotepath=off", *a], capture_output=True, text=True).stdout
MODES = {"现有": lambda t: loosen.Cut(t), "只换编号": lambda t: cut2.Cut2(t, False, True), "只切开": lambda t: cut2.Cut2(t, True, False), "两样都做": lambda t: cut2.Cut2(t, True, True)}
commits = git("log", "--reverse", "--format=%h", "--", sub).split()
tot = collections.Counter(); rows = []; skipped = 0; per = collections.defaultdict(collections.Counter)
for c in commits:
    files = [l.split("\t") for l in git("show", "--name-status", "--format=", c, "--", sub).splitlines() if l.endswith(".als")]
    row = collections.Counter()
    for st in files:
        if st[0] != "M": continue
        path = st[-1]
        new, old = git("show", f"{c}:{path}"), git("show", f"{c}~1:{path}")
        res = {}
        for name, mk in MODES.items():
            a, b = cut2.cells(new, mk), cut2.cells(old, mk)
            if a is None or b is None: res = None; break
            res[name] = (len(a), sum(1 for k in a if k not in set(b)))
        if res is None or not res["现有"][0]: skipped += res is None; continue
        row["格"] += res["现有"][0]
        for name in MODES: row[name] += res[name][1]; per[path.split("/")[2]][name] += res[name][1]
        per[path.split("/")[2]]["格"] += res["现有"][0]
        if len(sys.argv) > 3: print(c, path, {n: v[1] for n, v in res.items()}, res["现有"][0])
    if row: rows.append((c, dict(row))); tot.update(row)
print(json.dumps({"提交数": len(commits), "读不了的文件次数": skipped, "合计": dict(tot), "按组件": {k: dict(v) for k, v in per.items()}}, ensure_ascii=False, indent=1))
