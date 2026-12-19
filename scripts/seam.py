#!/usr/bin/env python3
"""接缝检查：一个模型（用的一方）当 fact 用的邻居的话，原文搬到邻居（给的一方）的设计模型上当 check 查。

用法：seam.py 接缝.json                 生成全部接缝文件（内容没变就不重写），印出每条搬了几句
      seam.py 接缝.json --solve [名字…]  生成并求解（缺省全部）；只求解没有现成结论的命令，--again 全部重来
      seam.py 接缝.json --list [名字…]   只照 接缝.json 列出每条接缝（缺省全部）：谁靠谁、搬哪句、用给出方哪些 check（uses）、
                                         范围（没写时取自给出方的检查）、hyp、场景。不生成、不求解、不写文件，配置写了一半也能列
      seam.py 接缝.json --status         不求解，只核对：现在的模型生成的每条命令都按它现在的形状求解过、
                                         检查成立且每条场景有实例；还列出各模型里没被哪条接缝搬过的 靠 谓词和 fact。有一样不齐退出码 1
  新旧按命令认、按形状认（alloy_lib.command_keys）：名字换成首次出现的编号、去注释、规整空白，每条命令只看去掉全部命令的
  生成文件和它自己。所以只改名字（两边的模型、词汇对应里一起改）、只改注释，结论照旧，--status 印出改名表；
  只改一条场景，只有它要重解。求解以外认名字的东西（存下来的实例里的原子名）不跟着改，按改名表自己对。
  --jobs N --timeout 秒   同 alloy_run.py

生成的文件 = 给的一方的模型（去掉命令） + 词汇对应（手写） + 搬来的辅助定义 + pred seamAssumed { 搬来的原文 }
             + check seam_holds { inv [and 前提] implies seamAssumed [and seamSame] } + 每条场景一条 run seam_reachN { init and … }。
原文是从用的一方的模型里按名字现取的，正文一字不改，所以两边说的是同一句，不靠抄。

接缝.json（路径都相对于这个文件）：
  {"models": {"本体": "eventstore/设计.als", "授权": "授权/设计.als", …},
   "words": "接缝/词",       词汇对应的目录，每条接缝一个 <用的一方>靠<给的一方>.als
   "out": "接缝",            生成的文件放这里，求解结果在 <out>/_run/<名字>/
   "giver_results": "../_给出方",   可不写：给出方 check 的结果放哪，缺省 <out>/_run/_给出方；几份草稿配置指到同一处就不重跑
   "seams": [{"user": "本体", "giver": "授权",
              "name": "本体靠授权_表",  可不写，缺省 <user>靠<giver>；同一对有不止一条时要写。词汇对应文件叫 <name>.als
              "take": ["pred", "靠存储_表怎么变"] | ["fact", "旧写法里单立的 fact"] | ["fact", "environment"] | ["literal", "Alloy 原文"],
              "sentences": [1, 3] | "except": [2],   可不写：只搬 pred / fact 的第几句 / 除了第几句（从 1 数；括号外另起一行算一句，
                                                     运算符结尾或开头的行接着上一句；--status 对每条 靠 谓词按句数，每句都有去处才算搬过）
              "helpers": ["asked", "givenIdFrom"],   用的一方的 fun / pred，原文正文跟着搬过去（被搬的句子用到的）
              "sigs": {"Verdict": "Ask"},             辅助定义的声明（参数、返回）里的类型名换成给的一方的 sig；正文不动
              "rename": {"matched": "u_matched"},     辅助定义和给的一方撞名时整词换掉（搬的句子里同样换）
              "hyp": "no Cred.inUse.source & EventStoreSrc",   检查的前提除 inv 之外还要的；应当是另一条接缝的 literal 原文
              "scope": "for … 2 steps",               缺省取给的一方第一条 inv implies … 2 steps 的检查的范围
              "runs": [{"body": "eventually (…)", "scope": "for … 7 steps"}],   场景：前提不是空的、对应有内容
              "uses": ["recordOnce_any", "tasksInOrder_step"]}]}   新写法（2026-12-13 起，见下）；[] = 靠给出方的定义就成立
一条假定靠谁：哪个组件的 check 真说了这句就用哪个（holo 2026-12-13：接缝“主要功能就是确保fact有据可依，至于来自哪里，这个不是接缝组件的问题”）。
同一条 靠X 里的句子可以按 sentences / except 分给几个给出方，不必经过转述它的那一个。
新写法（写了 uses 的接缝）：生成的文件里给的一方只留声明（sig、fact world、接缝够得着的 pred / fun），不带 fact environment、
fact step；pred seamGiven { 每条用到的 check 的结论 }，check seam_holds { seamGiven [and hyp] implies seamAssumed [and seamSame] }，
run seam_premise { seamGiven } 看前提不是空的（uses 是空的：check seam_holds { seamAssumed }，没有 seamGiven 和 seam_premise，至少要一条 runs）；runs 的 body 和 seamGiven 一起在一刻上解（从开头走不走得到归给的一方自己的 run）。
结论怎么取：inv implies C → C；inv implies after P、P 是 inv 的一项 → P and after P；inv and R implies C → R implies C；前提里没有 inv 的不收。
--status 还要用到的 check 和给的一方 inv 的归纳检查在它现在的模型上都成立（结果记在 <out>/_run/_给出方/<名字>/，--solve 补跑）；
接缝的范围比用到的 check 查过的宽时说出来。
词汇对应文件里可以有 pred seamSame { … }：用的一方照着邻居算的函数 = 邻居真给的（手写，标【对应】），检查的结论带上它。
词汇对应里做了决定的地方标【对应】：这些是剩下要人认的话，--status 数出来。"""
import argparse, hashlib, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import alloy_lib

KEEP_FACTS = {"world", "environment", "step"}


def defn(text, kind, name):
    """按名字取一个 pred / fun / fact 的原文（从行首的关键字到配对的右花括号）。kind 为 None 时 pred、fun 都认。"""
    m_ = alloy_lib.mask_comments(text)
    kinds = kind or "pred|fun"
    hits = list(re.finditer(rf"^[ \t]*(?:{kinds})\s+(?:\w+\.)?{re.escape(name)}\b[^{{]*\{{", m_, re.M))
    if len(hits) != 1:
        sys.exit(f"找 {kind or 'pred/fun'} {name}：找到 {len(hits)} 处，要正好一处")
    h = hits[0]
    return text[h.start():alloy_lib.body_end(m_, h.end() - 1)], h.end() - 1 - h.start()


def body_of(text, kind, name):
    """pred / fact 花括号里的正文；fact 的正文是 always { … } 或 always ( … ) 时去掉这一层。"""
    whole, brace = defn(text, kind, name)
    if kind == "pred" and "[" in alloy_lib.mask_comments(whole[:brace]):
        sys.exit(f"pred {name} 带参数，搬过去参数就没了；对邻居的假定写成不带参数的谓词（references/rules.md C6）")
    inner = whole[brace + 1:-1]
    k = re.fullmatch(r"\s*(?:always\s+)?([^\s{}()\[\]]+)\s*", alloy_lib.mask_comments(inner))
    if kind == "fact" and k:      # fact 靠X { always 靠X_谓词 }：取那个谓词的正文
        return body_of(text, "pred", k.group(1))
    k = re.match(r"\s*always\s*([({])", alloy_lib.mask_comments(inner))
    if kind == "fact" and k:
        m_ = alloy_lib.mask_comments(inner)
        i = k.end() - 1
        if m_[i] == "{":
            end = alloy_lib.body_end(m_, i)
        else:
            depth, end = 0, None
            for j in range(i, len(m_)):
                depth += {"(": 1, ")": -1}.get(m_[j], 0)
                if depth == 0:
                    end = j + 1; break
        if m_[end:].strip():
            sys.exit(f"fact {name}：always 后面还有别的，拆不开；把它写成 fact {name} {{ always <谓词名> }}，搬那个谓词")
        inner = inner[i + 1:end - 1]
    return inner.strip("\n").rstrip()


def words(s, text):
    for old, new in s.get("rename", {}).items():
        text = re.sub(rf"(?<![\w$]){re.escape(old)}(?![\w$])", new, text)
    return text


_CONT_END = re.compile(r"(?:\band|\bor|\bimplies|\biff|\bin|\bnot|\belse|=>|&&|\|\||[=+\-&.,|:<>!(\[{])$")
_CONT_START = re.compile(r"^(?:and\b|or\b|implies\b|iff\b|else\b|=>|<=>|&&|\|\||[)\]}+&.|=,])")


def sentences(body):
    """pred / fact 正文里的句子：括号外另起一行的算新的一句（Alloy 把一块里并列的式子当 and）。
    上一行以运算符结尾、或这一行以运算符开头的，算接着上一句。返回各句的原文（带行尾注释）。"""
    m_ = alloy_lib.mask_comments(body)
    out, depth, prev, pos = [], 0, "", 0
    for line in m_.split("\n"):
        a, b = pos, pos + len(line); pos = b + 1
        s = line.strip()
        if not s:
            continue
        if not out or (depth == 0 and not _CONT_END.search(prev) and not _CONT_START.match(s)):
            out.append([a, b])
        out[-1][1] = b
        depth += sum(s.count(c) for c in "([{") - sum(s.count(c) for c in ")]}")
        prev = s
    return [body[a:b] for a, b in out]


def take_sentences(s, name, body):
    """take 里的 sentences / except（从 1 数）：只搬那几句 / 除了那几句。返回 (正文, 搬了的句号集合或 None=全部)。"""
    if "sentences" not in s and "except" not in s:
        return body, None
    if "sentences" in s and "except" in s:
        sys.exit(f"接缝 {name}：sentences 和 except 只写一个")
    ss = sentences(body)
    want = set(s["sentences"]) if "sentences" in s else set(range(1, len(ss) + 1)) - set(s["except"])
    bad = sorted(i for i in set(s.get("sentences", [])) | set(s.get("except", [])) if not 1 <= i <= len(ss))
    if bad or not want:
        sys.exit(f"接缝 {name}：{s['take'][0]} {s['take'][1]} 有 {len(ss)} 句，sentences / except 给的 {bad or '一句都不剩'} 不对")
    return "\n".join(ss[i - 1] for i in sorted(want)), want


def seam_name(s):
    return s.get("name") or f"{s['user']}靠{s['giver']}"


def step_scope(giver_text, name):
    m_ = alloy_lib.mask_comments(giver_text)
    for a, b in alloy_lib.command_spans(giver_text):
        c = " ".join(m_[a:b].split())
        k = re.match(r"check\s+\w+\s*\{\s*inv\b.*\}\s*(for\b.*\b2\s+steps?)\s*$", c)
        if k:
            return k.group(1)
    sys.exit(f"接缝 {name}：给的一方没有 inv implies … 2 steps 的检查可以借范围，在 接缝.json 里给 scope")


GIVEN_FACTS = {"world"}        # 新写法的接缝里给出方只留声明和 fact world；environment、step 是它的规则，不带


def top_split(masked, word):
    """masked 里第一个不在括号里的 word 的位置，没有是 None。"""
    d = 0
    for m in re.finditer(rf"[(\[{{]|[)\]}}]|\b{word}\b", masked):
        g = m.group()
        if g in "([{":
            d += 1
        elif g in ")]}":
            d -= 1
        elif d == 0:
            return m.start(), m.end()
    return None


def check_of(gt, name):
    """给出方的 check name { … }：(正文原文, 范围)。"""
    m_ = alloy_lib.mask_comments(gt)
    for a, b in alloy_lib.command_spans(gt):
        k = re.match(rf"[ \t]*check\s+{re.escape(name)}\s*\{{", m_[a:b])
        if k:
            i = a + k.end() - 1; j = alloy_lib.body_end(m_, i)
            return gt[i + 1:j - 1], " ".join(m_[j:b].split())
    return None, None


def inv_items(gt):
    m_ = alloy_lib.mask_comments(gt)
    m = re.search(r"^[ \t]*pred\s+inv\s*\{", m_, re.M)
    return set(re.findall(r"[\w$]+", m_[m.end():alloy_lib.body_end(m_, m.end() - 1) - 1])) - {"and"} if m else set()


def promise(gt, name, seam):
    """声明使用的一条 check 给接缝的前提：(这一句, 它查过的范围)。
    check X { inv implies C }：C（这条 check 在给出方的任意合法状态上证过 C）。
    C 是 after P、P 是 inv 的一项：P and after P（P 由归纳成立，after P 是这条 check）。
    check X { inv and R implies C }：R implies C。前提里没有 inv 的（init implies P 之类）不收：它只说了开头那一刻。"""
    body, scope = check_of(gt, name)
    if body is None:
        sys.exit(f"接缝 {seam}：给出方没有叫 {name} 的 check（uses 只认给出方的 check：它对外的承诺。给出方自己的 靠 谓词是它对别人的假定，不算）")
    k = re.search(r"(?:(\d+)\s*\.\.\s*)?(\d+)\s+steps\b", scope or "")
    if k and int(k.group(2)) < 2:
        sys.exit(f"接缝 {seam}：{name} 只查到 {k.group(2)} 步，带 ' 和 after 的话在 1 步里恒真（references/rules.md K1），当不了承诺")
    m_ = alloy_lib.mask_comments(body)
    cut = top_split(m_, "implies")
    if not cut:
        return f"({' '.join(m_.split())})", scope
    prem = [x.strip() for x in re.split(r"\band\b", m_[:cut[0]]) if x.strip()]
    concl = " ".join(m_[cut[1]:].split())
    if "inv" not in prem:
        sys.exit(f"接缝 {seam}：{name} 的前提里没有 inv（{' and '.join(prem)}），它没说任意合法状态上的事，当不了承诺")
    rest = [x for x in prem if x != "inv"]
    k = re.fullmatch(r"after\s+([\w$]+)", concl)
    if k and k.group(1) in inv_items(gt) and not rest:
        return f"({k.group(1)} and after {k.group(1)})", scope
    return (f"(({' and '.join(rest)}) implies ({concl}))" if rest else f"({concl})"), scope


def scope_map(s):
    """for 3 but 2 A, 4 Int, 1..5 steps → ({"": 3, "A": 2, "Int": 4}, 步数)。读不懂的是 None。"""
    k = re.fullmatch(r"for\s+(?:(\d+)\s*(?:but\s+(.*))?|(.*))", " ".join((s or "").split()))
    if not k:
        return None
    d = {"": int(k.group(1)) if k.group(1) else 3}
    for part in filter(None, re.split(r"\s*,\s*", (k.group(2) or k.group(3) or "").strip())):
        g = re.fullmatch(r"(?:exactly\s+)?(?:\d+\s*\.\.\s*)?(\d+)\s+(\w+)", part)
        if not g:
            return None
        if g.group(2) != "steps":
            d[g.group(2)] = int(g.group(1))
    return d


def wider(seam_scope, used):
    """接缝的范围在哪些 sig 上比用到的 check 查过的宽（宽出来的那部分，给出方没证过）。"""
    a = scope_map(seam_scope); out = []
    for name, sc in used:
        b = scope_map(sc)
        if a is None or b is None:
            out.append(f"{name} 的范围比不了"); continue
        if a[""] > b[""]:
            out.append(f"{name} 缺省个数 {a['']}>{b['']}")
        for sig in sorted((set(a) | set(b)) - {""}):
            x, y = a.get(sig, a[""]), b.get(sig, b[""])
            if sig == "Int":
                x, y = a.get("Int", 4), b.get("Int", 4)
            if x > y:
                out.append(f"{name} {sig} {x}>{y}")
    return out


def declarations(gt, keep_from):
    """给出方的模型只留声明：去掉命令、fact environment、fact step（还有别的 fact 就停），
    再去掉 keep_from 这些文字（接缝用到的话）一层层够不着的 pred / fun / assert。"""
    text = alloy_lib.strip_commands(gt)
    m_ = alloy_lib.mask_comments(text)
    blocks = []
    for k in re.finditer(r"^[ \t]*(?:private\s+)?(pred|fun|fact|assert)\b\s*(?:[\w$]+\.)?([\w$]*)[^{]*\{", m_, re.M):
        blocks.append((k.group(1), k.group(2), k.start(), alloy_lib.body_end(m_, k.end() - 1)))
    other = [n or "（无名）" for kind, n, *_ in blocks if kind == "fact" and n not in GIVEN_FACTS | {"environment", "step"}]
    if other:
        sys.exit("给出方有 world、environment、step 以外的 fact：" + "、".join(other) + "，分不出是规则还是给定，新写法的接缝搬不了（references/rules.md：全模型最多三个 fact）")
    defs = {}
    for kind, n, a, b in blocks:
        if kind in ("pred", "fun", "assert"):
            defs.setdefault(n, []).append((a, b))
    need, todo = set(), [keep_from] + [m_[a:b] for kind, n, a, b in blocks if kind == "fact" and n in GIVEN_FACTS]
    while todo:
        for w in set(re.findall(r"[\w$]+", alloy_lib.mask_comments(todo.pop()))):
            if w in defs and w not in need:
                need.add(w); todo += [m_[a:b] for a, b in defs[w]]
    cut = sorted([(a, b) for kind, n, a, b in blocks if (kind == "fact" and n not in GIVEN_FACTS) or (kind != "fact" and n not in need)], reverse=True)
    for a, b in cut:
        e = text.find("\n", b); e = len(text) if e < 0 else e      # 同一行后面的注释一起去掉
        text = text[:a] + text[e:]
    return re.sub(r"\n{3,}", "\n\n", text), len(cut)


def give_checks(gt):
    """给出方的哪些 check 是接缝要它成立的：声明用的之外，inv 各项的归纳检查（承诺都是“在合法状态上”，合法要靠归纳）。"""
    import refine
    rules, miss, names = refine.inv_checks(gt)
    if miss:
        sys.exit("给出方的 inv 缺归纳检查（references/rules.md K1）：" + "、".join(miss))
    return names


def build(spec, base, s):
    name = seam_name(s)
    ut = (base / spec["models"][s["user"]]).read_text()
    gt = (base / spec["models"][s["giver"]]).read_text()
    if s.get("uses") != [] and not re.search(r"^[ \t]*pred\s+inv\b", alloy_lib.mask_comments(gt), re.M):
        sys.exit(f"接缝 {name}：给的一方的模型里没有 pred inv（references/rules.md K1）")
    kind, what = s["take"]
    if kind in ("pred", "fact"):
        body, chosen = take_sentences(s, name, body_of(ut, kind, what))
        if chosen:
            what += " 第 " + "、".join(map(str, sorted(chosen))) + " 句"
    elif kind == "literal":
        if "sentences" in s or "except" in s:
            sys.exit(f"接缝 {name}：literal 不按句取，sentences / except 只对 pred、fact")
        body = "  " + what if what else ""
    else:
        sys.exit(f"接缝 {name}：take 只认 pred、fact、literal（{kind}）")
    helpers = []
    for h in s.get("helpers", []):
        whole, brace = defn(ut, None, h)
        head = whole[:brace]
        for old, new in s.get("sigs", {}).items():
            head = re.sub(rf"(?<![\w$]){re.escape(old)}(?![\w$])", new, head)
        helpers.append(words(s, head + whole[brace:]))
    body = words(s, body)
    for old in s.get("sigs", {}):
        if re.search(rf"(?<![\w$]){re.escape(old)}(?![\w$])", alloy_lib.mask_comments(body)):
            sys.exit(f"接缝 {name}：搬的正文里用到 {old}；sigs 只换辅助定义的声明，正文里的名字要在词汇对应里定义")
    vf = base / spec["words"] / f"{name}.als"
    if not vf.exists():
        sys.exit(f"接缝 {name}：没有词汇对应文件 {vf}")
    vocab = vf.read_text().rstrip()
    same = " and seamSame" if re.search(r"^[ \t]*pred\s+seamSame\b", alloy_lib.mask_comments(vocab), re.M) else ""
    scope = s.get("scope") or step_scope(gt, name)
    src = spec["models"][s["user"]]
    if "uses" in s:
        return build_uses(spec, s, name, gt, vocab, helpers, body, same, scope, src, kind, what)
    hyp = f"(inv and {s['hyp']})" if s.get("hyp") else "inv"
    out = [alloy_lib.strip_commands(gt).rstrip(), "",
           f"-- ═════ 接缝：{s['user']}当 fact 用的话，放到{s['giver']}的模型上查（seam.py 生成，别手改）═════",
           vocab, f"-- ↓ {src} 的原文（{kind} {what if kind != 'literal' else ''}）".replace("（literal ）", "（接缝.json 里给的）"),
           *helpers, "pred seamAssumed {", body, "}",
           f"check seam_holds {{ {hyp} implies (seamAssumed{same}) }} {scope}"]
    init = "scene" if re.search(r"^[ \t]*pred\s+scene\b", alloy_lib.mask_comments(gt), re.M) else "init"
    for i, r in enumerate(s.get("runs", [])):
        if not r.get("scope"):
            sys.exit(f"接缝 {name}：第 {i + 1} 条场景没写 scope（场景要走几步，各条不一样，不替你猜）")
        out.append(f"run seam_reach{i + 1} {{ {init} and {r['body']} }} {r['scope']}")
    text = "\n".join(out) + "\n"
    n = len(sentences(body))
    return name, text, n, len(s.get("runs", [])), vocab.count("【对应】"), {}


def build_uses(spec, s, name, gt, vocab, helpers, body, same, scope, src, kind, what):
    """新写法：接缝里只有给出方的声明，前提是声明使用的那几条 check 的结论（promise），证用的一方那句话。"""
    if not s["uses"] and not s.get("runs"):
        sys.exit(f"接缝 {name}：uses 是空的（这句话靠给出方的定义就成立），要至少一条 runs 说明词汇对应有内容")
    used = [(u, *promise(gt, u, name)) for u in s["uses"]]
    given = "\n".join(f"  {p}   -- {u}" for u, p, _ in used)
    prem = " and ".join((["seamGiven"] if used else []) + ([s["hyp"]] if s.get("hyp") else []))
    head = [f"-- ↓ {s['giver']}的承诺：接缝.json 里 uses 列的 check，结论原文取自它的模型", "pred seamGiven {", given, "}"] if used else \
           [f"-- uses 是空的：这句话靠{s['giver']}的声明（sig、fact world、pred / fun 的定义）就该成立，不用它的 check"]
    tail = [f"-- ═════ 接缝：{s['user']}当 fact 用的话，拿{s['giver']}声明使用的 check 来证（seam.py 生成，别手改）═════",
            vocab, *head,
            f"-- ↓ {src} 的原文（{kind} {what if kind != 'literal' else ''}）".replace("（literal ）", "（接缝.json 里给的）"),
            *helpers, "pred seamAssumed {", body, "}",
            f"check seam_holds {{ {prem + ' implies ' if prem else ''}(seamAssumed{same}) }} {scope}"]
    if prem:
        tail.append(f"run seam_premise {{ {prem} }} {scope}      -- 前提不是空的（给出方的规则不在这里，承诺合起来可能自相矛盾）")
    for i, r in enumerate(s.get("runs", [])):
        if not r.get("scope"):
            sys.exit(f"接缝 {name}：第 {i + 1} 条场景没写 scope")
        tail.append(f"run seam_reach{i + 1} {{ {prem + ' and ' if prem else ''}{r['body']} }} {r['scope']}      -- 词汇对应有内容（从开头走不走得到，归给出方自己的 run）")
    keep = "\n".join(tail)
    decl, dropped = declarations(gt, keep)
    text = decl.rstrip() + f"\n\n-- （给出方的命令、fact environment、fact step 和接缝用不到的 {dropped} 段 pred / fun / assert 没带进来）\n" + keep + "\n"
    n = len(sentences(body))
    return name, text, n, len(s.get("runs", [])), vocab.count("【对应】"), {"uses": [u for u, *_ in used], "wider": wider(scope, [(u, sc) for u, _, sc in used])}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def load_results(rf, solved):
    """上次求解的结果，按命令的形状摘要（alloy_lib.command_keys）索引：{形状: 结果}。
    旧版记的是生成文件全文的哈希（"生成"）：solved（磁盘上那份生成文件，可以是 None）正是当时求解的那份时，
    拿它补算各条命令的形状；对不上就当没有。"""
    if not rf.exists():
        return {}
    d = json.loads(rf.read_text())
    res = d.get("结果", [])
    if "生成" in d:
        if solved is None or d["生成"] != digest(solved) or len(res) != len(alloy_lib.command_spans(solved)):
            return {}
        alloy_lib.keyed(res, alloy_lib.command_keys(solved))
    return {r["形状"]: r for r in res if r.get("形状")}


def judge(r):
    return r["结论"] == ("成立" if r["类型"] == "check" else "有实例")


def unchecked(spec, base):
    """各模型里 靠 开头的谓词、三个之外的 fact，没被哪条接缝搬过的；按句搬的（sentences / except），每一句都有去处才算搬过。"""
    taken = {}      # (用的一方, 名字) → 搬过的句号集合；None = 整个
    def mark(key, chosen):
        if chosen is None or taken.get(key, set()) is None:
            taken[key] = None
        else:
            taken[key] = taken.get(key, set()) | chosen
    for s in spec["seams"]:
        kind, what = s["take"][:2]
        if kind not in ("pred", "fact"):
            continue
        ut = (base / spec["models"][s["user"]]).read_text()
        chosen = take_sentences(s, seam_name(s), body_of(ut, kind, what))[1]
        who = (base / spec["models"][s["user"]]).resolve()      # 按文件认：同一份模型可以在 models 里有几个名字
        mark((who, what), chosen)
        if kind == "fact":      # 搬的是 fact 靠X { always 靠X_谓词 } 时，那个谓词也算搬过（句号是那个谓词的）
            whole, brace = defn(ut, "fact", what)
            k = re.fullmatch(r"\s*(?:always\s+)?([^\s{}()\[\]]+)\s*", alloy_lib.mask_comments(whole[brace + 1:-1]))
            if k:
                mark((who, k.group(1)), chosen)
    def done(who, kind, n, text):
        if (who, n) not in taken:
            return False
        if taken[(who, n)] is None:
            return True
        return taken[(who, n)] >= set(range(1, len(sentences(body_of(text, kind, n))) + 1))
    miss = []
    seen = set()
    for alias, path in spec["models"].items():
        who = (base / path).resolve()
        if who in seen:
            continue
        seen.add(who)
        text = who.read_text()
        m_ = alloy_lib.mask_comments(text)
        for k in re.finditer(r"^[ \t]*(pred|fact)\b\s*([^\s\[{]*)", m_, re.M):
            kind, n = k.groups()
            n = n or f"（无名，第 {m_.count(chr(10), 0, k.start()) + 1} 行）"
            if (kind == "pred" and n.startswith("靠")) or (kind == "fact" and n not in KEEP_FACTS):
                if done(who, kind, n, text):
                    continue
                if kind == "fact":      # 正文只是调用几个都被搬过的谓词（上层的 fact 单元照承诺 { always { 甲承诺 and 乙承诺 } }）也算搬过
                    rest = set(re.findall(r"[^\s{}()]+", m_[k.end():alloy_lib.body_end(m_, m_.index("{", k.end()))])) - {"{", "}", "always", "and"}
                    if rest and all(done(who, "pred", w, text) for w in rest):
                        continue
                part = taken.get((who, n))
                if part:
                    total = len(sentences(body_of(text, kind, n)))
                    left = sorted(set(range(1, total + 1)) - part)
                    miss.append(f"{alias} 的 {kind} {n} 第 {'、'.join(map(str, left))} 句（共 {total} 句）")
                else:
                    miss.append(f"{alias} 的 {kind} {n}")
    return sorted(set(miss), key=miss.index)


def giver_store(root, g):
    return root / g


def giver_state(spec, base, out, givers):
    """{给出方: {check 名: 结论}}：按给出方现在的模型、每条命令的形状查记录；没有现成结论的不列。"""
    st = {}
    for g, names in givers.items():
        gt = (base / spec["models"][g]).read_text()
        rf = giver_store(out, g) / "结果.json"
        have = {r["形状"]: r for r in json.loads(rf.read_text())} if rf.exists() else {}
        st[g] = {}
        for (a_, b_), k in zip(alloy_lib.command_spans(gt), alloy_lib.command_keys(gt)):
            n = k["文本"].split()[1] if len(k["文本"].split()) > 1 else ""
            if n in names and k["形状"] in have:
                st[g][n] = have[k["形状"]]["结论"]
    return st


def solve_giver(spec, base, out, g, names, a):
    """在给出方自己的模型上跑接缝靠的那几条 check（没有现成结论的），记进 <out>/_run/_给出方/<给出方>/结果.json。"""
    model = (base / spec["models"][g]).resolve(); gt = model.read_text()
    ro = giver_store(out, g); ro.mkdir(parents=True, exist_ok=True); rf = ro / "结果.json"
    have = {r["形状"]: r for r in json.loads(rf.read_text())} if rf.exists() and not a.again else {}
    allc = alloy_lib.keyed(alloy_lib.commands(model), alloy_lib.command_keys(gt))
    cmds = [c for c in allc if c["名字"] in names]
    todo = [c for c in cmds if c["形状"] not in have or have[c["形状"]]["结论"] not in alloy_lib.DEFINITE]
    if todo:
        print(f"给出方 {g}：跑接缝靠的 check {len(todo)} 条（共 {len(cmds)} 条，其余形状没变）", flush=True)
        for r in alloy_lib.keyed(alloy_lib.run_many(model, todo, ro, a.jobs, a.timeout), todo):
            have[r["形状"]] = r
            print(f"  {'✓' if r['结论'] == '成立' else '✗'} {g} {r['命令']}：{r['结论']}（{r['秒']} 秒）", flush=True)
    now = {c["形状"] for c in allc}      # 只留给出方现在的模型里还有的
    rf.write_text(json.dumps([r for k, r in have.items() if k in now], ensure_ascii=False, indent=1))
    return {c["名字"]: have[c["形状"]]["结论"] for c in cmds if c["形状"] in have}


def list_seams(spec, base, pick):
    """--list：照 接缝.json 列出每条接缝的内容，不生成、不求解、不写文件。"""
    names = [s.get("name") or f"{s.get('user', '?')}靠{s.get('giver', '?')}" for s in spec["seams"]]
    if pick and set(pick) - set(names):
        sys.exit("接缝.json 里没有这些：" + "、".join(sorted(set(pick) - set(names))) + "。有的是：" + "、".join(names))
    texts = {}
    for s, name in zip(spec["seams"], names):
        if pick and name not in pick:
            continue
        kind, what = (s.get("take") or [None, None])[:2]
        if kind == "literal":
            w = " ".join((what or "").split())
            took = "literal：" + (w[:100] + "…" if len(w) > 100 else w or "（空）")
        else:
            took = f"{kind} {what}"
            if "sentences" in s:
                took += " 第 " + "、".join(map(str, s["sentences"])) + " 句"
            if "except" in s:
                took += "，除了第 " + "、".join(map(str, s["except"])) + " 句"
        if "uses" not in s:
            used = "没写 uses（旧写法：带着给出方的规则，前提是它的 inv）"
        elif not s["uses"]:
            used = f"uses 是空的：靠{s.get('giver', '?')}的定义"
        else:
            used = f"{len(s['uses'])} 条 check：" + "、".join(s["uses"])
        if s.get("scope"):
            scope = s["scope"]
        else:
            gm = spec.get("models", {}).get(s.get("giver"))
            try:
                if gm not in texts:
                    texts[gm] = (base / gm).read_text()
                scope = step_scope(texts[gm], name) + f"（没写，取自{s.get('giver', '?')}的 inv … 2 steps 检查）"
            except (SystemExit, OSError, TypeError) as e:
                scope = f"没写，也取不出来（{e}）"
        print(f"{name}：{s.get('user', '（没写 user）')} 靠 {s.get('giver', '（没写 giver）')}")
        print(f"  搬：{took}")
        print(f"  用：{used}")
        print(f"  范围：{scope}")
        if s.get("hyp"):
            print(f"  另要的前提 hyp：{' '.join(s['hyp'].split())}")
        if s.get("helpers"):
            print(f"  辅助定义：{'、'.join(s['helpers'])}")
        print(f"  场景 {len(s.get('runs', []))} 条" + "".join(f"\n    {' '.join(r.get('body', '').split())}　{r.get('scope') or '（没写范围）'}" for r in s.get("runs", [])))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("spec")
    ap.add_argument("--solve", nargs="*", metavar="名字")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--again", action="store_true")
    ap.add_argument("--list", nargs="*", metavar="名字")
    ap.add_argument("--jobs", type=int, default=4); ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    sp = pathlib.Path(a.spec).resolve(); base = sp.parent
    spec = json.loads(sp.read_text())
    if a.list is not None:
        if a.solve is not None or a.status or a.again:
            sys.exit("--list 只列内容，不和 --solve、--status、--again 一起用")
        return list_seams(spec, base, a.list)
    out = base / spec["out"]; out.mkdir(parents=True, exist_ok=True)
    groot = base / spec["giver_results"] if spec.get("giver_results") else out / "_run" / "_给出方"
    names = [seam_name(s) for s in spec["seams"]]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        sys.exit("接缝重名：" + "、".join(dup) + "（同一对用的一方和给的一方有不止一条时，给每条写 name，词汇对应文件跟着叫 <name>.als）")
    built = [build(spec, base, s) for s in spec["seams"]]
    lits = {}      # 各接缝搬的原文（去注释、规整空白）→ 接缝名：hyp 和哪条一样，就由哪条守着
    for s, n in zip(spec["seams"], names):
        kind, what = s["take"][:2]
        raw = (what or "") if kind == "literal" else take_sentences(s, n, body_of((base / spec["models"][s["user"]]).read_text(), kind, what))[0]
        if raw.strip():
            lits.setdefault(" ".join(alloy_lib.mask_comments(raw).split()), n)
    bad = []
    givers = {}      # 新写法的接缝要给出方哪些 check 成立：{给出方: {check 名}}
    for s, (name, text, n, r, marks, ex) in zip(spec["seams"], built):
        if ex and ex["uses"]:
            gt = (base / spec["models"][s["giver"]]).read_text()
            givers.setdefault(s["giver"], set()).update(ex["uses"], give_checks(gt))
    gstate = giver_state(spec, base, groot, givers)
    for s, (name, text, n, r, marks, ex) in zip(spec["seams"], built):
        f = out / f"{name}.als"
        guard = ""
        if s.get("hyp"):
            h = " ".join(alloy_lib.mask_comments(s["hyp"]).split())
            guard = f"；前提由接缝 {lits[h]} 守着" if h in lits else "；前提没有接缝守着"
        if a.status:
            keys = alloy_lib.command_keys(text)
            have = load_results(out / "_run" / name / "接缝.json", f.read_text() if f.exists() else None)
            stale = [k["文本"].split()[1] for k in keys if k["形状"] not in have]
            if stale:
                bad.append(f"{name}：{'、'.join(stale)} 没有按现在的模型求解过（seam.py --solve {name}）"); continue
            wrong = [f"{have[k['形状']]['命令']} {have[k['形状']]['结论']}" for k in keys if not judge(have[k["形状"]])]
            if wrong:
                bad.append(f"{name}：" + "、".join(wrong)); continue
            ren = sorted({x for k in keys for x in alloy_lib.renames(have[k["形状"]].get("名字表", []), k["名字表"])})
            note = ""
            if ex and not ex["uses"]:
                note += f"；uses 是空的：靠的是{s['giver']}的定义"
            elif ex:
                need = set(ex["uses"]) | set(give_checks((base / spec["models"][s["giver"]]).read_text()))
                gs = gstate[s["giver"]]
                unrun = [c for c in sorted(need) if c not in gs]
                wrong_g = [f"{c} {gs[c]}" for c in sorted(need) if c in gs and gs[c] != "成立"]
                if unrun or wrong_g:
                    bad.append(f"{name}：靠的{s['giver']}的 check 不齐（" + "；".join(filter(None, [
                        "、".join(wrong_g), unrun and f"{len(unrun)} 条没有按{s['giver']}现在的模型查过：" + "、".join(unrun[:5]) + ("…" if len(unrun) > 5 else "")]))
                        + f"）。接缝本身{'不用' if not stale else '也要'}重解；seam.py --solve {name} 只跑没有现成结论的"); continue
                note += f"；用{s['giver']}的 {len(ex['uses'])} 条 check（{'、'.join(ex['uses'])}），连同它的归纳检查都成立"
                if ex["wider"]:
                    note += f"；范围比用到的 check 宽（{'、'.join(ex['wider'])}），宽出来的部分算进“没查的”"
            if ren:
                note += f"；上次求解以后只改了名字（{'、'.join(f'{x}→{y}' for x, y in ren[:8])}{'…' if len(ren) > 8 else ''}），结论照旧"
            if not f.exists() or f.read_text() != text:
                note += "；生成的文件文字旧了（只差名字、注释或空白），不带参数跑一次 seam.py 重写"
            print(f"✓ {name}：{n} 句，{r} 条场景，【对应】{marks} 处{guard}{note}")
        else:
            prev = f.read_text() if f.exists() else None
            if prev != text:
                rf = out / "_run" / name / "接缝.json"      # 旧版的求解记录只认全文：重写文件之前拿当时那份补算形状，换成新版的记法
                if rf.exists() and "生成" in json.loads(rf.read_text()):
                    rf.write_text(json.dumps({"结果": list(load_results(rf, prev).values())}, ensure_ascii=False, indent=1))
                f.write_text(text)
            print(f"{name}：搬了 {n} 句，{r} 条场景，【对应】{marks} 处{guard}" + (f"；用{s['giver']}的 check：{'、'.join(ex['uses'])}" if ex and ex["uses"] else f"；uses 是空的，靠{s['giver']}的定义" if ex else ""))
    if a.solve is not None:
        pick = [x for x in built if not a.solve or x[0] in a.solve]
        if a.solve and len(pick) != len(a.solve):
            sys.exit("接缝.json 里没有这些：" + "、".join(set(a.solve) - {x[0] for x in pick}))
        for g, names in givers.items():      # 先把新写法的接缝靠的给出方 check 补齐（按形状，已有结论的不重跑）
            if any(x[0] in {x_[0] for x_ in pick} and x[5] and s["giver"] == g for s, x in zip(spec["seams"], built)):
                for c, r in solve_giver(spec, base, groot, g, names, a).items():
                    if r != "成立":
                        bad.append(f"给出方 {g} 的 {c}：{r}（接缝靠它，它不成立接缝就不算数）")
        for name, text, *_ in pick:
            model = out / f"{name}.als"; ro = out / "_run" / name; ro.mkdir(parents=True, exist_ok=True)
            cmds = alloy_lib.keyed(alloy_lib.commands(model), alloy_lib.command_keys(text))
            have = {} if a.again else load_results(ro / "接缝.json", text)
            todo = [c for c in cmds if c["形状"] not in have or have[c["形状"]]["结论"] not in alloy_lib.DEFINITE]
            res = alloy_lib.keyed(alloy_lib.run_many(model, todo, ro, a.jobs, a.timeout), todo) if todo else []
            got = iter(res)
            allres = [dict(have[c["形状"]], 命令=c["名字"], 名字表=c["名字表"], 上次的=True) if c not in todo else next(got) for c in cmds]
            (ro / "接缝.json").write_text(json.dumps({"结果": [{k: v for k, v in x.items() if k != "上次的"} for x in allres]}, ensure_ascii=False, indent=1))
            for x in allres:
                ok = judge(x)
                print(f"  {'✓' if ok else '✗'} {name} {x['命令']}：{x['结论']}" + ("（上次的结论，形状没变）" if x.get("上次的") else f"（{x['秒']} 秒）"), flush=True)
                if not ok and x["类型"] == "check":
                    bad.append(f"{name}：检查出反例，实例在 {x.get('实例')}")
                elif not ok:
                    bad.append(f"{name}：{x['命令']} {x['结论']}")
    miss = unchecked(spec, base)
    if miss:
        print("没被哪条接缝搬过的假定（没查过，算进“没查的”）：" + "、".join(miss))
    for b in bad:
        print("! " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
