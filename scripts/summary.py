#!/usr/bin/env python3
"""求解结果的摘要（只读）：各脚本写的结果文件形状不一样，这里都认，摆成同一种条目。

用法：summary.py 文件或目录… [--bad] [--slow N] [--show 名字]
  不带选项   每个文件一行：哪种结果、几条、各结论几条、秒数合计、不对的几条
  --bad      列出不对的条目（见下），再列要看的（不算错，各脚本自己也只是提一句的）
  --slow N   全部文件里最慢的 N 条；没记秒的不算（reach.json 不记秒）
  --show 名字  打印这一条的全部内容：结论、秒、前提、规则、公式、错误、反例；只有实例 XML 的，说路径还在不在，在就逐个状态印出不空的 var 字段。
             几个文件里都有就都印；没有完全同名的，列出名字里含它的
目录往下找全部 *.json，按内容认，不按文件名（项目里常把结果拷成别的名字）；认不出的跳过，最后说跳过了几个。
秒数合计是各条相加，并行跑时不是墙钟。不写任何文件。
退出码：0 全对；1 有不对的；2 用法错、给的文件认不出、--show 的名字找不到。

认的形状（读进来都成一条条 {名字, 类型, 结论, 秒, 对不对, …}，load(path) 给别的脚本用）：
  条目列表       [{命令, 类型, 结论, 秒, 实例, …}]：alloy_run.py 的 results.json、seam.py 给出方的 结果.json，
                 和项目自己照这个形状写的。check 成立、run 有实例算对
  接缝结果       {"结果": [同上]}（旧版另有 "生成"）：seam.py 的 <out>/_run/<接缝>/接缝.json
  精化           {名字: {成立, 结论, 秒, 反例, 前提}}：refine.py 的 refine.json（含反向 反__ 和 没漏__ 的条目）。成立而前提摆不出来
                 （前提 没有）或没探完（超时、出错）的算不对；反向的前提要“有实例”。和 refine.py 自己报的“空成立”“前提没探完”一样
  目标           {名字: {规则, 公式, 结论, 秒}}：gen_goals.py 的 goals.json，结论是 走得到 / 走不到。和 gen_goals.py 的退出码一样：
                 超时、出错、规则一（分支、入口本身）走不到的算不对；别的规则走不到的列为要看
  走得到（新）   {设计: {名字: 结论}, 架构: {名字: 结论}, 探针, …}：reach.py 新写法的 reach.json
  走得到（旧）   {目标: [{编号, 说明, 设计, 架构, …}], 探针, …}：reach.py 旧写法的 reach.json
                 两种 reach：设计走不到的不算不对（结论记成“设计没有”）；设计走得到、经架构走不到或没查完的算不对；探针要“没有”（旧写法“走不到”）
  别的按名字的    {名字: {结论, …}}：只数结论，不判对错（--bad 列为要看）
另外认得、不摘要的：接缝配置（{models, seams, …}，用 seam.py --list）、refine.py 的 设计归纳.json（只记成立的形状）、
  loosen.py 的 结果库.json（{哈希: {结论, 秒}}，解过的格子，出反例是常态）。
每条的“对”：真 = 对，假 = 不对，None = 要看（不算错）。"""
import argparse, json, os, pathlib, sys, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

GOOD = {"成立", "有实例", "走得到"}


def _ok_record(r):
    if r.get("类型") == "check":
        return r.get("结论") == "成立"
    if r.get("类型") == "run":
        return r.get("结论") == "有实例"
    return r.get("结论") in GOOD


def _is_records(x):
    return isinstance(x, list) and all(isinstance(r, dict) and "结论" in r and ("命令" in r or "编号" in r) for r in x)


def _records(x):
    return [dict(r, 名字=r.get("命令") or r.get("编号"), 对=_ok_record(r)) for r in x]


def _reach(d_, a_, probe, probe_ok):
    """设计、架构两边的结论合成一条。"""
    if d_ in ("超时", "出错"):
        return {"结论": f"设计{d_}", "对": False}
    if d_ in ("没有", "走不到"):
        return {"结论": "设计没有", "对": True}
    if a_ is None:
        return {"结论": "架构没查", "对": False}
    return {"结论": a_ if a_ not in ("没有", "走不到") else "经架构走不到", "对": a_ in GOOD}


def classify(d):
    """(种类, 条目列表 或 None)。认不出是 (None, None)。"""
    if isinstance(d, list):
        if d and _is_records(d):
            return "条目列表", _records(d)
        return None, None
    if not isinstance(d, dict):
        return None, None
    if "seams" in d and "models" in d:
        return "接缝配置（用 seam.py --list）", None
    if set(d) >= {"成立", "检查"} and isinstance(d.get("成立"), list):
        return "设计归纳记录（只有成立的形状）", None
    if d and all(isinstance(v, dict) and set(v) == {"结论", "秒"} for v in d.values()) and all(len(k) >= 32 and all(c in "0123456789abcdef" for c in k) for k in d):
        return "loosen.py 的结果库（解过的格子，不摘要）", None
    if isinstance(d.get("结果"), list) and _is_records(d["结果"]) and set(d) <= {"结果", "生成"}:
        return "接缝结果", _records(d["结果"])
    if isinstance(d.get("设计"), dict) and isinstance(d.get("架构"), dict) and "探针" in d:
        rs = []
        for n, dv in d["设计"].items():
            rs.append(dict(_reach(dv, d["架构"].get(n), None, None), 名字=n, 设计=dv, 架构=d["架构"].get(n)))
        rs.append({"名字": "探针", "结论": f"探针{d['探针']}", "对": d["探针"] == "没有", "说明": "要“没有”：有的话抽象函数没把请求钉在入口上，这个检查是空的"})
        return "走得到（reach.py）", rs
    if isinstance(d.get("目标"), list) and "探针" in d:
        rs = [dict(_reach(r.get("设计"), r.get("架构"), None, None), 名字=r.get("编号"), **{k: v for k, v in r.items() if k not in ("结论", "编号")})
              for r in d["目标"]]
        rs.append({"名字": "探针", "结论": f"探针{d['探针']}", "对": d["探针"] == "走不到", "说明": "要“走不到”：走得到的话抽象函数没钉住这一步做什么，这个检查是空的"})
        return "走得到（reach.py 旧写法）", rs
    if d and all(isinstance(v, dict) and "结论" in v for v in d.values()):
        vs = list(d.values())
        if all("成立" in v for v in vs):
            rs = []
            for n, v in d.items():
                pre = v.get("前提")
                ok = v.get("成立") is True and (pre == "有实例" if n.startswith("反__") else pre not in ("没有", "超时", "出错"))
                r = dict(v, 名字=n, 对=ok)
                if v.get("成立") is True and pre == "没有":
                    r["结论"] = "空成立"
                elif v.get("成立") is True and not ok:
                    r["结论"] = f"成立（前提{pre or '没探'}）"
                rs.append(r)
            return "精化（refine.py）", rs
        if all("规则" in v for v in vs):
            def goal_ok(v):
                if v["结论"] == "走得到":
                    return True
                if v["结论"] == "走不到" and not str(v.get("规则", "")).startswith("一"):
                    return None
                return False
            return "目标（gen_goals.py）", [dict(v, 名字=n, 对=goal_ok(v)) for n, v in d.items()]
        return "按名字的结论（不判对错）", [dict(v, 名字=n, 对=True if v["结论"] in GOOD else None) for n, v in d.items()]
    return None, None


def load(path):
    """一个结果文件 → (种类, 条目列表)；认不出 (None, None)，不是 JSON 也是。"""
    try:
        d = json.loads(pathlib.Path(path).read_text())
    except (ValueError, UnicodeDecodeError):
        return None, None
    return classify(d)


def files(args):
    got, missing = [], []
    for a in args:
        p = pathlib.Path(a)
        if p.is_dir():
            got += [(f, False) for f in sorted(p.rglob("*.json"))]
        elif p.is_file():
            got.append((p, True))
        else:
            missing.append(a)
    return got, missing


def secs(r):
    return r["秒"] if isinstance(r.get("秒"), (int, float)) else None


def show_instance(path, states=True):
    if not path:
        return
    if not os.path.exists(path):
        print(f"  实例：{path}（已经不在了）")
        return
    print(f"  实例：{path}")
    if not states:
        return
    import instance
    inst = instance.load(path)
    var = sorted(k for k, f in inst["字段"].items() if f.get("var"))
    for i, st in enumerate(inst["状态"]):
        parts = [f"{k}={'、'.join('->'.join(map(str, t)) for t in st[k])}" for k in var if st.get(k)]
        mem = inst.get("成员", [{}] * len(inst["状态"]))[i]
        parts += [f"{k}={'、'.join(map(str, v))}" for k, v in sorted(mem.items()) if v]
        loop = "（回到这里）" if inst["回到"] == i and i else ""
        print(f"    {i}{loop}　" + ("；".join(parts) or "（空）"))


def show(f, r):
    print(f"{f}：{r['名字']}　{r['结论']}" + (f"（{r['秒']} 秒）" if secs(r) is not None else ""))
    for k in ("类型", "设计", "架构", "前提", "规则", "说明", "公式", "错误"):
        if r.get(k) is not None:
            print(f"  {k}：" + str(r[k]).replace("\n", "\n    "))
    if r.get("反例"):
        print("  反例：")
        for l in r["反例"]:
            print("    " + l)
    show_instance(r.get("实例"), states=not r.get("反例"))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", metavar="文件或目录")
    ap.add_argument("--bad", action="store_true")
    ap.add_argument("--slow", type=int, metavar="N")
    ap.add_argument("--show", metavar="名字")
    a = ap.parse_args()
    fs, missing = files(a.paths)
    if missing:
        sys.exit("没有这些文件或目录：" + "、".join(missing))
    loaded, skipped, other, rc = [], [], [], 0
    for f, explicit in fs:
        kind, rs = load(f)
        if kind is None:
            if explicit:
                print(f"! {f}：认不出是哪种结果文件（见 summary.py --help 里认的形状）", file=sys.stderr); rc = 2
            skipped.append(f)
        elif rs is None:
            other.append((f, kind))
        else:
            loaded.append((f, kind, rs))
    if a.show:
        hits = [(f, r) for f, _, rs in loaded for r in rs if r["名字"] == a.show]
        for f, r in hits:
            show(f, r)
        if not hits:
            near = sorted({r["名字"] for _, _, rs in loaded for r in rs if a.show in str(r["名字"])})
            print(f"没有叫 {a.show} 的条目" + (f"；名字里含它的：{'、'.join(near[:30])}" + ("…" if len(near) > 30 else "") if near else ""))
            return 2
        return rc
    from collections import Counter
    any_bad = False
    for f, kind, rs in loaded:
        c = Counter(r["结论"] for r in rs)
        ss = [secs(r) for r in rs if secs(r) is not None]
        bad = [r for r in rs if r["对"] is False]
        look = [r for r in rs if r["对"] is None]
        any_bad |= bool(bad)
        mt = time.strftime("%m-%d %H:%M", time.localtime(f.stat().st_mtime))
        print(f"{'✗' if bad else '✓'} {f}（{mt}）{kind}，{len(rs)} 条：" + "，".join(f"{k} {v}" for k, v in c.most_common())
              + (f"；秒数合计 {sum(ss):.0f}（{len(ss)} 条相加）" if ss else "") + (f"；不对 {len(bad)} 条" if bad else "") + (f"；要看 {len(look)} 条" if look else ""))
        if a.bad:
            for r in bad + look:
                extra = r.get("说明") or r.get("规则") or (f"实例 {r['实例']}" if r.get("实例") else "")
                print(f"    {'' if r['对'] is False else '（要看）'}{r['结论']}　{r['名字']}" + (f"　{extra}" if extra else ""))
    for f, kind in other:
        print(f"· {f}：{kind}")
    if a.slow:
        allr = [(secs(r), r["名字"], r["结论"], f) for f, _, rs in loaded for r in rs if secs(r) is not None]
        no = sum(1 for _, _, rs in loaded for r in rs if secs(r) is None)
        print(f"最慢的 {min(a.slow, len(allr))} 条" + (f"（另有 {no} 条没记秒）" if no else "") + "：")
        for s, n, v, f in sorted(allr, key=lambda x: -x[0])[:a.slow]:
            print(f"  {s:>6} 秒　{n}　{v}　{f}")
    if skipped and not all(e for _, e in fs):
        print(f"跳过 {len(skipped)} 个认不出的 JSON（场景、实例、出处这类，或别的形状）")
    if not loaded and not other:
        print("没有找到结果文件"); return 2
    return rc or (1 if any_bad else 0)


if __name__ == "__main__":
    sys.exit(main())
