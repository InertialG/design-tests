#!/usr/bin/env python3
"""从参照出序列：在 case.json 给的范围里按参照做广度优先，每个「状态类 × 请求 × 回答」留最短的一条路径。
同时检查范围本身：每种回答都要走得到，走不到就报出来（范围把情况藏住了，要先改题）。
另外印出参照放行了不止一种回答的地方（原文没说死的），按回答组合归类。

用法：seqs.py 题目录 [--out 序列.json]
序列的格式：[[请求, 回答], …]，请求是 [种类, [[参数名, 值], …], 存不进去]。"""
import sys, os, json, importlib.util, argparse, collections

def load(case_dir):
    case = json.load(open(os.path.join(case_dir, "case.json"), encoding="utf-8"))
    spec = importlib.util.spec_from_file_location("ref", os.path.join(case_dir, case["ref"]))
    mod = importlib.util.module_from_spec(spec); sys.modules["ref"] = mod; spec.loader.exec_module(mod)
    ref = mod.Ref(case["params"])
    if hasattr(ref, "with_domain"):
        ref.with_domain(case["domain"])
    return case, ref

def generate(case, ref):
    dom, depth = case["domain"], case["max_depth"]
    s0 = ref.initial()
    seen_state = {s0: []}
    seen_key = {ref.canon_state(s0, dom) if hasattr(ref, "canon_state") else s0}           # 状态 → 到它的最短路径（同一状态只展开一次）
    frontier = [s0]
    keep = {}                       # (状态类, 请求类, 回答) → 路径
    loose = collections.Counter()
    for d in range(depth):
        nxt = []
        for s in frontier:
            path = seen_state[s]
            for req in ref.requests(s, dom):
                alts = ref.step(s, req)
                if len(alts) > 1:
                    loose[(req[0], tuple(sorted(str(r) for r, _ in alts)))] += 1
                key0 = ref.feature(s, req) if hasattr(ref, "feature") else ref.canon(s, req, dom)
                for reply, n in alts:
                    k = (key0, reply)
                    p = path + [(req, reply)]
                    if k not in keep:
                        keep[k] = p
                    sk = ref.canon_state(n, dom) if hasattr(ref, "canon_state") else n
                    if sk not in seen_key:
                        seen_key.add(sk)
                        seen_state[n] = p
                        nxt.append(n)
        frontier = nxt
    # 贪心覆盖：取一条还没覆盖的类的最短路径，走完再沿着没覆盖的转移往下延长，直到 max_len 步。
    # 一条序列沿途经过的每个类都算覆盖了。
    max_len = case.get("max_len", depth + 4)
    uncovered = set(keep)
    order = sorted(keep, key=lambda k: (len(keep[k]), str(keep[k])))
    out = []
    for k in order:
        if k not in uncovered:
            continue
        seq, st = [], s0
        for req, reply in keep[k]:
            uncovered.discard(((ref.feature(st, req) if hasattr(ref, "feature") else ref.canon(st, req, dom)), reply))
            st = dict(ref.step(st, req))[reply] if reply is not None else ref.step(st, req)[0][1]
            seq.append((req, reply))
        while len(seq) < max_len:
            pick = None
            for req in ref.requests(st, dom):
                c = ref.feature(st, req) if hasattr(ref, "feature") else ref.canon(st, req, dom)
                for reply, n in ref.step(st, req):
                    if (c, reply) in uncovered:
                        pick = (req, reply, n, c); break
                if pick: break
            if not pick:
                break
            req, reply, n, c = pick
            uncovered.discard((c, reply)); seq.append((req, reply)); st = n
        out.append(seq)
    # case.json 的 extra：题里点名要的边界序列，回答由参照走出来（不止一种时取第一种）
    for e in case.get("extra", []):
        seq, st = [], s0
        for q in e["requests"]:
            req = (q[0], tuple(tuple(x) for x in q[1]), q[2])
            reply, st = ref.step(st, req)[0]
            seq.append((req, reply))
        out.append(seq)
    # 再深一步看看：只在下一层才出现的类，说明 max_depth 不够（这些情况没有序列走到）
    deeper = set()
    for s in frontier:
        for req in ref.requests(s, dom):
            key0 = ref.feature(s, req) if hasattr(ref, "feature") else ref.canon(s, req, dom)
            for reply, _ in ref.step(s, req):
                if (key0, reply) not in keep:
                    deeper.add((key0, reply))
    covered_extra = set()
    for seq in out:
        st = s0
        for req, reply in seq:
            covered_extra.add(((ref.feature(st, req) if hasattr(ref, "feature") else ref.canon(st, req, dom)), reply))
            st = dict(ref.step(st, req))[reply] if reply is not None else ref.step(st, req)[0][1]
    generate.deeper_missing = sorted(map(str, deeper - covered_extra))
    return out, loose, len(seen_state), len(keep)

def keep_keys(case, ref):
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("--out")
    a = ap.parse_args()
    case, ref = load(a.case)
    seqs, loose, nstates, nall = generate(case, ref)
    got = {r for (_, r) in keep_keys(case, ref)} | {r for p in seqs for _, r in p if r is not None}
    for p in seqs:  # 序列上每一步参照放行的回答也算走得到
        st = ref.initial()
        for q, r in p:
            alts = ref.step(st, q); got |= {x for x, _ in alts if x is not None}
            st = dict(alts)[r] if r is not None else alts[0][1]
    missing = [r for r in case["replies"] if r not in got]
    lens = collections.Counter(len(p) for p in seqs)
    print(f"状态 {nstates} 个；要覆盖的类 {nall} 个，贪心覆盖用 {len(seqs)} 条序列；长度分布 {dict(sorted(lens.items()))}")
    print("走不到的回答：" + ("、".join(missing) if missing else "无"))
    dm = getattr(generate, "deeper_missing", [])
    print(f"再深一步才出现、序列没走到的类：{len(dm)} 个" + ("（max_depth 不够，或者补 extra）" if dm else ""))
    for x in dm[:8]:
        print("  " + x)
    print("参照放行了不止一种回答的地方（原文没说死）：")
    for (kind, rs), n in sorted(loose.items()):
        print(f"  {kind}：{' / '.join(rs)}（{n} 处）")
    if a.out:
        json.dump([[[[q[0], [list(x) for x in q[1]], q[2]], r] for q, r in p] for p in seqs],
                  open(a.out, "w", encoding="utf-8"), ensure_ascii=False)
    sys.exit(1 if missing else 0)

if __name__ == "__main__":
    main()
