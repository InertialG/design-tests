#!/usr/bin/env python3
"""往 app.py 里一次埋一个错，看一套用例抓不抓得到。用法：mutate.py PROJECT…"""
import json, pathlib, shutil, subprocess, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
DL = HERE.parent / "skill" / "scripts" / "dl.py"
M = [  # 名字，原文，改成
 ("上限放到4本", 'sum(l["who"] == who for l in d["loans"]) >= 3', 'sum(l["who"] == who for l in d["loans"]) >= 4'),
 ("上限收到2本", 'sum(l["who"] == who for l in d["loans"]) >= 3', 'sum(l["who"] == who for l in d["loans"]) >= 2'),
 ("正好14天不算超期", '.total_seconds() >= 14 * 86400', '.total_seconds() > 14 * 86400'),
 ("15天才算超期", '>= 14 * 86400', '>= 15 * 86400'),
 ("13天就算超期", '>= 14 * 86400', '>= 13 * 86400'),
 ("借满先于超期", None, None),
 ("超期先于被人借走", None, None),
 ("超期先于没这本书", None, None),
 ("不查被人借走", 'if any(l["book"] == book for l in d["loans"]): print("被人借走了"); return 3', 'pass'),
 ("不查没这本书", 'if book not in d["books"]: print("没这本书"); return 3\n            if any', 'if any'),
 ("超期照借", 'if overdue(d, who): print("有书超期未还"); return 3', 'pass'),
 ("别人超期也挡我", 'if overdue(d, who): print', 'if any(overdue(d, l["who"]) for l in d["loans"]): print'),
 ("谁都能替人还", 'if not (l["who"] == who and l["book"] == book)]', 'if not (l["book"] == book)]'),
 ("说还了其实没还", 'd["loans"] = keep; save(d); print("还了")', 'save(d); print("还了")'),
 ("重复上架不拦", 'if a[1] in d["books"]: print("已经有了"); return 3', 'pass'),
 ("借书存不进去假装成功", '"at": now().isoformat()}); save(d); print("借到")', '"at": now().isoformat()})\n            try: save(d)\n            except OSError: pass\n            print("借到")'),
 ("还书存不进去假装成功", 'd["loans"] = keep; save(d); print("还了")', 'd["loans"] = keep\n            try: save(d)\n            except OSError: pass\n            print("还了")'),
 ("上架存不进去假装成功", 'd["books"].append(a[1]); save(d); print("上架了")', 'd["books"].append(a[1])\n            try: save(d)\n            except OSError: pass\n            print("上架了")'),
 ("超期名单列出所有在借的人", 'for l in d["loans"] if overdue(d, l["who"])}', 'for l in d["loans"]}'),
 ("超期名单总是空的", 'for w in sorted({l["who"] for l in d["loans"] if overdue(d, l["who"])}): print(w)', 'pass'),
 ("还书后借日不清：按最早那次算", None, None),
 ("总数多报一", 'print(len(d["loans"])); return 0', 'print(len(d["loans"]) + 1); return 0'),
]
L_MISS = '            if book not in d["books"]: print("没这本书"); return 3\n'
L_TAKEN = '            if any(l["book"] == book for l in d["loans"]): print("被人借走了"); return 3\n'
L_LATE = '            if overdue(d, who): print("有书超期未还"); return 3\n'
L_FULL = '            if sum(l["who"] == who for l in d["loans"]) >= 3: print("借满了"); return 3\n'

def mutant(src, name, a, b):
    if name == "借满先于超期": return src.replace(L_LATE + L_FULL, L_FULL + L_LATE)
    if name == "超期先于被人借走": return src.replace(L_TAKEN + L_LATE, L_LATE + L_TAKEN)
    if name == "超期先于没这本书": return src.replace(L_MISS + L_TAKEN + L_LATE, L_LATE + L_MISS + L_TAKEN)
    if name.startswith("还书后借日不清"):   # 再借同一本时沿用头一次的日子
        return src.replace('d["loans"].append({"who": who, "book": book, "at": now().isoformat()})',
                           'd.setdefault("first", {}).setdefault(book, now().isoformat()); d["loans"].append({"who": who, "book": book, "at": d["first"][book]})')
    return src.replace(a, b)

def fails(proj):
    r = subprocess.run([sys.executable, str(DL), "run", str(proj)], capture_output=True, text=True)
    rows = json.load(open(proj / "design" / "results.json"))["rows"]
    return [x for x in rows if not x.get("ok", x.get("pass", True))], r.stdout

def main(projects):
    src = (HERE.parent / "skill" / "example" / "app.py").read_text()
    table = {}
    for p in projects:
        p = pathlib.Path(p)
        for name, a, b in [("（不埋错）", "", "")] + M:
            new = src if not a and name == "（不埋错）" else mutant(src, name, a, b)
            if name != "（不埋错）" and new == src: sys.exit(f"埋错没埋进去：{name}")
            with tempfile.TemporaryDirectory() as t:
                q = pathlib.Path(t) / "p"; shutil.copytree(p, q, ignore=shutil.ignore_patterns("__pycache__"))
                (q / "app.py").write_text(new)
                bad, _ = fails(q)
                table.setdefault(name, {})[p.name] = len(bad)
    names = [pathlib.Path(p).name for p in projects]
    print("埋的错".ljust(20) + "".join(n.rjust(12) for n in names))
    for name, row in table.items():
        print(name.ljust(20) + "".join((str(row[n]) if row[n] else "没抓到").rjust(12) for n in names))
    for n in names:
        print(f"{n}：{sum(1 for k, r in table.items() if k != '（不埋错）' and r[n])}/{len(M)} 抓到")

if __name__ == "__main__":
    main(sys.argv[1:])
