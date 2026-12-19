#!/usr/bin/env python3
"""跑一个 Alloy 模型里的 check / run 命令：每条一个进程、并行、带超时（放在一次里跑，大模型十分钟出不来）。

用法：alloy_run.py MODEL.als [--only 命令名…] [--kind check|run] [--stale] [--out DIR] [--jobs N] [--timeout 秒]
  --only     只跑这几条（按命令名；没名字的 run 在 Alloy 里叫 run$<n>）
  --kind     只跑全部 check，或全部 run（分开计时：只跑检查的用时是这个模型的一项指标）
  --out      输出目录，缺省 ./_alloy/<模型名>；每条命令一个子目录（回执和实例 XML），另有 results.json
  --stale    只跑上次没有结论的：results.json 里已有同一形状（alloy_lib.command_keys：名字换成编号，注释、空白不算，
             每条命令只看去掉全部命令的模型和它自己）的结论的命令不再跑，照抄上次的结论。只改名字、注释，或只改了别的命令，都不重跑
  --jobs     同时跑几条，缺省 6
  --timeout  每条的秒数上限，缺省 900
每条打印一行：check 是「成立」或「出反例」，run 是「有实例」或「没有」；另有「超时」「出错」。
results.json 是一个列表，每条：命令、类型、结论、秒、实例（实例 XML 的路径，没有是 null）、形状、名字表（这条命令的形状摘要和名字表）。
照抄上次的结论时，实例路径还是上次的，实例里的原子名是上次的名字（改名表由两张名字表按位置对出来）。
实例 XML 用 instance.py 转成 JSON。找 Alloy 的办法见 alloy_lib.py（环境变量 ALLOY_JAR、ALLOY_JAVA）。"""
import argparse, json, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib

MARK = {"成立": "✓", "有实例": "✓", "出反例": "✗", "没有": "✗", "超时": "…", "出错": "!"}


def line(r):
    s = f"{MARK.get(r['结论'], '?')} {r['类型']} {r['命令']}：{r['结论']}（{r['秒']} 秒）"
    if r.get("错误"):
        s += "\n    " + r["错误"].replace("\n", "\n    ")
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("model")
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--kind", choices=["check", "run"])
    ap.add_argument("--stale", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    model = pathlib.Path(a.model).resolve()
    out = pathlib.Path(a.out or f"_alloy/{model.stem}").resolve()
    cmds = alloy_lib.commands(model)
    alloy_lib.keyed(cmds, alloy_lib.command_keys(model.read_text()))
    if a.only:
        unknown = set(a.only) - {c["名字"] for c in cmds}
        if unknown:
            sys.exit("模型里没有这些命令：" + "、".join(sorted(unknown)))
        cmds = [c for c in cmds if c["名字"] in a.only]
    if a.kind:
        cmds = [c for c in cmds if c["类型"] == a.kind]
    old = {}
    if a.stale and (out / "results.json").exists():
        old = {r["形状"]: r for r in json.loads((out / "results.json").read_text()) if r.get("形状") and r["结论"] in alloy_lib.DEFINITE}
    todo = [c for c in cmds if c["形状"] not in old]
    print(f"{model.name}：{len(cmds)} 条命令" + (f"，{len(cmds) - len(todo)} 条上次有结论、不重跑" if a.stale else "") + f"，{a.jobs} 条并行，每条最多 {a.timeout} 秒")
    t = time.time()
    for c in cmds:
        if c["形状"] in old:
            ren = alloy_lib.renames(old[c["形状"]].get("名字表", []), c["名字表"])
            print(line(dict(old[c["形状"]], 命令=c["名字"])) + "，上次的" + (f"；改名 {len(ren)} 处：" + "、".join(f"{x}→{y}" for x, y in ren[:6]) + ("…" if len(ren) > 6 else "") if ren else ""), flush=True)
    res = alloy_lib.keyed(alloy_lib.run_many(model, todo, out, a.jobs, a.timeout, each=lambda r: print(line(r), flush=True)), todo)
    got = iter(res)
    res = [dict(old[c["形状"]], 命令=c["名字"], 名字表=c["名字表"]) if c["形状"] in old else next(got) for c in cmds]
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    from collections import Counter
    print(f"共 {time.time() - t:.0f} 秒；" + "，".join(f"{k} {v}" for k, v in Counter(r["结论"] for r in res).items()) + f"；结果在 {out / 'results.json'}")
    return 1 if any(r["结论"] in ("出错", "超时") for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())
