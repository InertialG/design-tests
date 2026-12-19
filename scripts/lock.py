#!/usr/bin/env python3
"""把“这一趟是拿什么查过的”记成一份锁，之后说出哪些变了。只读文件、算哈希；不求解、不跑驱动、不判对错。

补的是版本控制看不到的两处：场景在下划线开头的目录里（不进版本控制），没人记它出自哪一版模型；
驱动、结构比对、手写测试是实现方写的，它们后来被谁改过、改的时候场景还过不过，没人记。

用法：
  lock.py write 锁.json --design 设计.als --arch 架构.als [--scenarios scenarios.json] [--verifier 文件或目录…] [--note 一句话]
  lock.py check 锁.json

  write  由收活的一方在场景全过、结构对得上之后写（不是实现方写）：记下两份模型、每条场景、每个验证物此刻的哈希。
         场景旁边有 gen_goals.py 留的 出处.json 时，先核对场景确实出自这两份模型；不是就不写。
         锁放在组件目录里、进版本控制（design/<组件>/锁.json）；里面的路径相对锁文件。
  check  和锁比，列出不同的地方：
           设计模型   按字节比（谁实现谁不许动它）；另说明是不是只动了注释和空白
           架构模型   去掉注释和空白再比；变了，锁着的场景就出自旧的那版
           场景       少了哪几条、多了哪几条、哪几条内容变了
           验证物     哪个文件变了、没了，目录里多了什么
         有不同退出码 1，没有 0，锁读不了 2。
一处不同是一个发现，不是判决：驱动为了多比一样东西而改是正当的。每处不同在通知里说一句为什么，查过之后重新 write。
它不是逐条确认：不记谁同意过哪一行，只记哪些文件和上一次全过时不一样了。"""
import argparse, datetime, hashlib, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib

STAMP = "出处.json"          # gen_goals.py 写在 scenarios.json 旁边


def h(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()
def norm(text): return h(" ".join(alloy_lib.mask_comments(text).split()))      # 注释、空白不算；名字算（场景里有名字，驱动照名字调代码）
def model(p): t = p.read_bytes(); return {"字节": h(t), "去注释": norm(t.decode()), "形状": alloy_lib.shape(t.decode())[0]}
def each(scs): return {n: h(json.dumps(v, ensure_ascii=False, sort_keys=True)) for n, v in scs.items()}


def files(p):
    """一个文件，或目录下的所有文件（只不算字节码；下划线开头的子目录照算，测试的支撑代码常放在那里）。"""
    if p.is_file(): return [p]
    return sorted(f for f in p.rglob("*") if f.is_file() and f.suffix != ".pyc" and "__pycache__" not in f.parts)


def rel(p, base):
    import os
    return os.path.relpath(p.resolve(), base.resolve())


def write(a):
    lock = pathlib.Path(a.lock); base = lock.parent
    design, arch = pathlib.Path(a.design), pathlib.Path(a.arch)
    out = {"写于": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "备注": a.note or "",
           "设计": {"路径": rel(design, base), **model(design)}, "架构": {"路径": rel(arch, base), **model(arch)}}
    if a.scenarios:
        sp = pathlib.Path(a.scenarios); stamp = sp.parent / STAMP; src = None
        if stamp.exists():
            src = json.loads(stamp.read_text())
            bad = [k for k in ("设计", "架构") if src.get(k) != out[k]["去注释"]]
            if bad:
                sys.exit(f"{sp} 不是从现在这份{'、'.join(bad)}模型出的（{stamp} 记的哈希对不上）。重新跑 gen_goals.py 和驱动，过了再锁。")
        else:
            print(f"  ! {sp.parent} 里没有 {STAMP}（旧版 gen_goals.py 出的，或场景挪过地方）：锁里记不下这些场景出自哪一版模型，只记它们现在的内容")
        out["场景"] = {"路径": rel(sp, base), "出处核对过": bool(src), "各条": each(json.loads(sp.read_text()))}
    vs = {}
    for v in a.verifier or []:
        p = pathlib.Path(v)
        if not p.exists(): sys.exit(f"没有 {v}")
        vs[rel(p, base)] = {rel(f, base): h(f.read_bytes()) for f in files(p)}
    out["验证物"] = vs
    lock.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n")
    print(f"锁写在 {lock}：两份模型" + (f"，{len(out['场景']['各条'])} 条场景" if a.scenarios else "，没有场景")
          + f"，验证物 {sum(len(x) for x in vs.values())} 个文件。把它提交进版本控制。")
    if not vs: print("  ! 没给 --verifier：驱动、结构比对、手写测试以后被改了，这份锁看不出来")
    return 0


def check(a):
    lock = pathlib.Path(a.lock); base = lock.parent
    try: L = json.loads(lock.read_text())
    except Exception as e:
        print(f"锁读不了：{e}"); return 2
    diff, note = [], []
    cur = {}
    for k in ("设计", "架构"):
        p = base / L[k]["路径"]
        if not p.exists(): diff.append(f"{k}模型 {L[k]['路径']} 没了"); continue
        cur[k] = model(p)
    if "设计" in cur and cur["设计"]["字节"] != L["设计"]["字节"]:
        diff.append("设计模型改了，只动了注释或空白（它按字节比：谁实现谁不许动它，动了要说是谁、为什么）" if cur["设计"]["去注释"] == L["设计"]["去注释"]
                    else "设计模型改了，只改了名字（形状没变，求解结论照旧；它按字节比，照样算改了：说是谁、为什么，场景里的名字要跟着换）"
                    if cur["设计"]["形状"] == L["设计"].get("形状")
                    else "设计模型改了。实现方不许动它；是讨论里改的话：它自己的检查、精化（refine.py 会全部重查）、场景都要重来，再重新锁")
    if "架构" in cur and cur["架构"]["去注释"] != L["架构"]["去注释"]:
        diff.append("架构模型改了：锁着的场景出自旧的那版。精化重查（refine.py --changed-since 挑得出哪几条），gen_goals.py 重出场景，驱动重跑，再重新锁")
    elif "架构" in cur and cur["架构"]["字节"] != L["架构"]["字节"]:
        note.append("架构模型只动了注释或空白，场景不用重出")
    if "场景" in L:
        sp = base / L["场景"]["路径"]; old = L["场景"]["各条"]
        if not sp.exists():
            note.append(f"场景文件 {L['场景']['路径']} 不在（它在不进版本控制的目录里，换了机器或清过就没有）：比不了，照锁着的模型重出")
        else:
            new = each(json.loads(sp.read_text()))
            gone, more = sorted(set(old) - set(new)), sorted(set(new) - set(old))
            chg = sorted(n for n in set(old) & set(new) if old[n] != new[n])
            if gone: diff.append(f"场景少了 {len(gone)} 条：" + "、".join(gone[:12]) + ("…" if len(gone) > 12 else ""))
            if more: diff.append(f"场景多了 {len(more)} 条：" + "、".join(more[:12]) + ("…" if len(more) > 12 else ""))
            if chg: diff.append(f"场景内容变了 {len(chg)} 条：" + "、".join(chg[:12]) + ("…" if len(chg) > 12 else ""))
            stamp = sp.parent / STAMP
            if stamp.exists() and cur.get("设计") and cur.get("架构"):
                src = json.loads(stamp.read_text())
                bad = [k for k in ("设计", "架构") if src.get(k) != cur[k]["去注释"]]
                if bad: diff.append(f"现在的场景文件不是从现在这份{'、'.join(bad)}模型出的（{STAMP}）：重出")
        if not L["场景"].get("出处核对过"): note.append("写锁时场景没有出处记录，它们出自哪一版模型没核对过")
    for root, old in L.get("验证物", {}).items():
        p = base / root
        new = {rel(f, base): h(f.read_bytes()) for f in files(p)} if p.exists() else {}
        for f in sorted(set(old) | set(new)):
            if f not in new: diff.append(f"验证物没了：{f}")
            elif f not in old: diff.append(f"验证物多了：{f}")
            elif old[f] != new[f]: diff.append(f"验证物改了：{f}")
    if not L.get("验证物"): note.append("锁里没有验证物：驱动、结构比对、手写测试改没改，看不出来")
    head = f"锁 {lock}（写于 {L.get('写于', '?')}" + (f"，{L['备注']}" if L.get("备注") else "") + "）"
    if not diff:
        print(head + "：没有不同。"); [print("  · " + n) for n in note]; return 0
    print(head + f"：{len(diff)} 处不同")
    for d in diff: print("  ≠ " + d)
    for n in note: print("  · " + n)
    print("每处不同是一个发现，不是判决：在通知里各说一句是谁改的、为什么；该重查的重查过、场景全过之后，由收活的一方重新 write。")
    return 1


def main():
    ap = argparse.ArgumentParser(description="记下一趟检查用的模型、场景和验证物，之后说出哪些变了")
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write"); w.add_argument("lock"); w.add_argument("--design", required=True); w.add_argument("--arch", required=True)
    w.add_argument("--scenarios"); w.add_argument("--verifier", nargs="+"); w.add_argument("--note")
    c = sub.add_parser("check"); c.add_argument("lock")
    a = ap.parse_args()
    return write(a) if a.cmd == "write" else check(a)


if __name__ == "__main__":
    sys.exit(main())
