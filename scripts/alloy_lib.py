"""几个脚本共用的 Alloy 小工具：找 Alloy、列命令、一条命令一个进程并行跑、处理模型文本（去注释、去命令、按花括号取体）。

找 Alloy：环境变量 ALLOY_JAR、ALLOY_JAVA；没设时依次试 $ALLOY_TOOLS/alloy.jar、$ALLOY_TOOLS/jdk-*/bin/java、
PATH 上的 java。找不到就报错，说明要设哪两个变量。

跑命令一律用 -t xml（-t json 会漏掉一部分原子）、-s glucose；每条命令一个 java 进程、一个独立的输出子目录，带超时。
命令按序号选（-c <序号>，从 0 起），不按名字：名字可能没有（run$3）、重复、或者一个是另一个的前缀。

每个 java 进程带两样（java_cmd）：
  -XX:ActiveProcessorCount=1  求解器是单线程的，但 JVM 按机器的全部核起 GC 和编译线程，一条求解吃两到三个核，
      几处同时求解就把机器打满。只当有一个核以后 CPU 时间少三分之一到三分之二，墙钟不变慢（16 核上量的）。
      要换成别的选项设 ALLOY_JAVA_OPTS（设成空串就是什么都不加）。
  -Djava.io.tmpdir=<输出目录旁的一个临时目录>  Alloy 每个进程把求解器的原生库（约 17 MB）解到临时目录，正常退出才删；
      超时被杀的不删，放宽一遍能留下几百个。这里每个进程一个目录（TMPDIR 也指到它，求解器自己的临时文件跟着走），
      跑完或被杀都删。继承来的 _JAVA_OPTIONS / JAVA_TOOL_OPTIONS 里若也设了 java.io.tmpdir，JVM 会以它为准，
      所以起子进程前把那一项去掉（_env）。"""
import atexit, glob, hashlib, json, os, pathlib, re, shutil, signal, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

TOOLS = pathlib.Path(os.environ.get("ALLOY_TOOLS", "alloy-tools"))


def find():
    """返回 (java, jar)。"""
    jar = os.environ.get("ALLOY_JAR") or (str(TOOLS / "alloy.jar") if (TOOLS / "alloy.jar").exists() else None)
    java = os.environ.get("ALLOY_JAVA")
    if not java:
        cands = sorted(glob.glob(str(TOOLS / "jdk-*" / "bin" / "java")))
        java = cands[-1] if cands else shutil.which("java")
    miss = [n for n, v in (("ALLOY_JAR（alloy.jar 的路径）", jar), ("ALLOY_JAVA（java 可执行文件的路径）", java)) if not v or not os.path.exists(v)]
    if miss:
        sys.exit("找不到 Alloy：请设置环境变量 " + "、".join(miss) + "。没设时会依次试 $ALLOY_TOOLS/alloy.jar、"
                 "$ALLOY_TOOLS/jdk-*/bin/java、PATH 上的 java。")
    return java, jar


def java_cmd(tmp=None):
    """[java, 选项…, "-jar", jar]。tmp 给了就让这个进程把临时文件放在那里。"""
    java, jar = find()
    opts = os.environ.get("ALLOY_JAVA_OPTS", "-XX:ActiveProcessorCount=1").split()
    return [java, *opts, *([f"-Djava.io.tmpdir={tmp}"] if tmp else []), "-jar", jar]


def _env(tmp):
    """子进程的环境：TMPDIR 指到 tmp，并去掉继承来的 java.io.tmpdir（不去掉的话 JVM 以它为准，被杀的进程留下的目录清不到）。"""
    env = dict(os.environ, TMPDIR=tmp)
    for k in ("_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS"):
        if k in env:
            kept = [t for t in env[k].split() if not t.startswith("-Djava.io.tmpdir=")]
            if kept:
                env[k] = " ".join(kept)
            else:
                del env[k]
    return env


def _err(text):
    """从 Alloy 的输出里取出错误说明（去掉 Java 栈）。"""
    keep = [l for l in text.splitlines() if l.strip() and not l.startswith("\tat ") and not l.startswith("c ")]
    return "\n".join(keep[-12:])


def commands(model):
    """模型里的命令，照 Alloy 自己的顺序：[{"序号", "类型"(check/run), "名字"}]。模型有错就退出并打印错误。"""
    with tempfile.TemporaryDirectory(prefix="alloy-cmd-") as tmp:
        r = subprocess.run(java_cmd(tmp) + ["commands", str(model)], capture_output=True, text=True, env=_env(tmp))
    out = []
    for l in r.stdout.splitlines():
        m = re.match(r"^\s*(\d+)\s*\.\s+(Check|Run)\s+(\S+)", l)
        if m:
            out.append({"序号": int(m.group(1)), "类型": m.group(2).lower(), "名字": m.group(3)})
    if r.returncode != 0:
        sys.exit(f"Alloy 读不了 {model}：\n" + _err(r.stdout + r.stderr))
    mine = len(command_spans(pathlib.Path(model).read_text()))
    if mine != len(out):
        sys.exit(f"Alloy 列出 {len(out)} 条命令，文本里数到 {mine} 条，对不上：\n" + r.stdout[-2000:])
    return out


# ───── 并行跑 ─────
_LIVE, _TMP, _LOCK = set(), set(), threading.Lock()


def _kill_all(*_):
    with _LOCK:
        for p in list(_LIVE):
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except Exception:
                pass
        for d in list(_TMP):
            shutil.rmtree(d, ignore_errors=True)


def _on_signal(sig, frame):
    _kill_all()
    sys.exit(128 + sig)


atexit.register(_kill_all)
for _s in (signal.SIGTERM, signal.SIGHUP):
    try:
        signal.signal(_s, _on_signal)
    except Exception:
        pass

CONCLUSION = {("check", True): "出反例", ("check", False): "成立", ("run", True): "有实例", ("run", False): "没有"}


def run_one(model, cmd, out, timeout):
    """跑一条命令。返回 {"命令", "类型", "结论", "秒", "实例", ["错误"]}。
    结论：check 是「成立」或「出反例」，run 是「有实例」或「没有」；另有「超时」「出错」。
    只有回执（receipt.json）里列着这条命令才下结论；没有回执算出错，不算成立。"""
    safe = re.sub(r"[^\w]+", "_", cmd["名字"]).strip("_") or "命令"
    odir = pathlib.Path(out) / f"{cmd['序号']:03d}_{safe}"
    shutil.rmtree(odir, ignore_errors=True)
    odir.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix=".jtmp-", dir=odir.parent)
    res = {"命令": cmd["名字"], "类型": cmd["类型"], "结论": None, "秒": None, "实例": None}
    t = time.time()
    with _LOCK:
        _TMP.add(tmp)
    p = None
    try:
        p = subprocess.Popen(java_cmd(tmp) + ["exec", "-f", "-q", "-s", "glucose", "-t", "xml", "-c", str(cmd["序号"]), "-o", str(odir), str(model)],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True, env=_env(tmp))
        with _LOCK:
            _LIVE.add(p)
        text, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        p.communicate()
        res.update(结论="超时", 秒=round(time.time() - t))
        return res
    finally:
        with _LOCK:
            _LIVE.discard(p); _TMP.discard(tmp)
        shutil.rmtree(tmp, ignore_errors=True)
    res["秒"] = round(time.time() - t)
    rec = odir / "receipt.json"
    listed = rec.exists() and any(c.get("name") == cmd["名字"] for c in json.loads(rec.read_text()).get("commands", {}).values())
    if p.returncode != 0 or not listed:
        res.update(结论="出错", 错误=_err(text or "") or f"java 退出码 {p.returncode}，没有回执")
        return res
    sols = sorted(odir.glob("*-solution-0.xml"))
    res["结论"] = CONCLUSION[(cmd["类型"], bool(sols))]
    res["实例"] = str(sols[0]) if sols else None
    return res


def run_many(model, cmds, out, jobs=6, timeout=900, each=None):
    """并行跑一组命令（每条一个进程）。each(结果) 在每条跑完时调用（用来边跑边打印）。返回结果列表，顺序同 cmds。"""
    def go(c):
        r = run_one(model, c, out, timeout)
        if each:
            each(r)
        return r
    try:
        with ThreadPoolExecutor(max(1, jobs)) as ex:
            return list(ex.map(go, cmds))
    except KeyboardInterrupt:
        _kill_all()
        raise


# ───── 模型文本 ─────
def mask_comments(text):
    """把注释（-- 和 // 到行尾，/* … */）换成等长的空格，换行保留：位置不变，方便在原文上改。"""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith(("--", "//"), i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i)); i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append(re.sub(r"[^\n]", " ", text[i:j])); i = j
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def body_end(masked, i):
    """masked[i] 是 "{"：返回配对的 "}" 之后的位置。"""
    d = 0
    for j in range(i, len(masked)):
        d += {"{": 1, "}": -1}.get(masked[j], 0)
        if d == 0:
            return j + 1
    raise ValueError("花括号不配对")


def command_spans(text):
    """check / run 命令在原文里的 [起, 止)：从行首的 check/run 起，到花括号配平之后的行尾。"""
    m_ = mask_comments(text)
    spans = []
    for m in re.finditer(r"^[ \t]*(check|run)\b", m_, re.M):
        i, d = m.start(), 0
        while i < len(m_):
            c = m_[i]
            d += (c == "{") - (c == "}")
            if c == "\n" and d == 0 and not re.match(r"[ \t]+(for|expect)\b", m_[i + 1:i + 40]):
                break   # 范围写在下一行（缩进的 for …）也算这条命令
            i += 1
        spans.append((m.start(), min(i + 1, len(text))))
    return spans


def strip_commands(text):
    """去掉所有 check / run 命令（多行的也去）。"""
    for a, b in reversed(command_spans(text)):
        text = text[:a] + text[b:]
    return text


def command_text(text, kind, name):
    """取某条命令的原文（去注释、压成一行），没有就是 None。"""
    m_ = mask_comments(text)
    for a, b in command_spans(text):
        s = " ".join(m_[a:b].split())
        if re.match(rf"{kind}\s+{re.escape(name)}\b", s):
            return s
    return None


# ───── 形状：名字换成编号以后的文本（求解结果只认它） ─────
# 固定的词（不当名字）：词法器的全部关键字（从 alloy.jar 的 CompSym / CompParser 里取的），
# 加上 models/util/*.als 里定义的全部 fun / pred 名（util/integer 是自动引入的，plus、minus 这些不能当名字换），
# 加上几样内建的 sig 和常量。多算进来只会把一次改名当成真改动（多重跑一次），少算才会把真改动当成改名，所以宁多勿少。
FIXED = frozenset("""
abstract after all always and as assert before but check disj else enum eventually exactly expect extends fact for fun
historically iden iff implies in Int int let lone module no none not once one open or pred private releases run seq set
sig since some steps String sum this triggered univ until var
acyclic add afterLastIdx allExist allExistNoDuplicates And antisymmetric append at bijection bijective butlast complete
copy dag dec delete div dom elem elems eq equivalence finalIdx first firstIdx flip forest function functional gt gte
hasDups idxOf inc inds indsOf injective innerNodes insert irreflexive isEmpty isFalse isSeq isTrue larger last lastIdx
lastIdxOf leaves lt lte max mid min minus mul Nand neg negate next nexts noDuplicates nonneg nonpos Nor noSelfLoops Not
Or partialOrder plus pos preorder prev prevs ran reflexive rem rest ring rootedAt roots select setAt signum smaller
startsWith stronglyConnected sub subseq subset_ surjective symmetric total totalOrder transitive tree treeRootedAt
undirected weaklyConnected Xor zero Bool True False
""".split())
_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[^\W\d][\w$]*|\d+|\S')


def tokens(text):
    """去掉注释以后的词，空白不算。"""
    return _TOK.findall(mask_comments(text))


def has_open(text):
    return bool(re.search(r"^[ \t]*open\b", mask_comments(text), re.M))


def _blind(toks, names, blind=True):
    out = []
    for t in toks:
        if blind and re.match(r"[^\W\d]", t) and t not in FIXED:
            if t not in names:
                names.append(t)
            out.append(f"#{names.index(t)}")
        else:
            out.append(t)
    return " ".join(out)


def shape(text):
    """(形状摘要, 名字表)。形状：去注释、空白规整，每个名字换成“第几个出现的名字”。
    只改名字（连同派生的名字一起改）、只改注释和空白，形状不变；规则里多一项少一项、把一个名字换成另一个已有的名字，形状都变。
    名字表按首次出现的顺序；两份形状相同时，两张名字表按位置一对就是改名表（renames）。
    模型里有 open 时不换名字（引进来的名字认不全），形状就是去注释、规整空白后的全文，名字表是空的。"""
    names, blind = [], not has_open(text)
    return hashlib.sha256(_blind(tokens(text), names, blind).encode()).hexdigest(), names


def command_keys(text):
    """每条命令一份形状摘要：去掉全部命令的模型 + 这一条命令（命令自己的名字不算）。顺序同 command_spans（文本里的顺序）。
    只改一条命令，只有它自己的摘要变（只改 check X { … } 的标签 X 不算变）；改了命令以外的任何一处，全部都变。返回 [{"文本", "形状", "名字表"}]。"""
    blind = not has_open(text)
    base_names = []
    base = _blind(tokens(strip_commands(text)), base_names, blind)
    out = []
    for a, b in command_spans(text):
        toks = tokens(text[a:b])
        names = list(base_names)
        named = len(toks) > 2 and toks[2] == "{" and re.match(r"[^\W\d]", toks[1]) and toks[1] not in FIXED      # check 名字 { … }：名字只是标签
        body = _blind(toks[:1] + toks[2:] if named else toks, names, blind)      # check 断言名 for …：那是引用，照名字算
        out.append({"文本": " ".join(toks), "形状": hashlib.sha256((base + " ‖ " + body).encode()).hexdigest(), "名字表": names})
    return out


def renames(old, new):
    """形状相同的两份的名字表 → 改名表 [(旧, 新)]。"""
    return [(a, b) for a, b in zip(old, new) if a != b]


DEFINITE = {"成立", "出反例", "有实例", "没有"}


def keyed(results, keys):
    """把命令或结果按顺序配上 command_keys 的摘要（就地加 "形状"、"名字表" 两项；"名字" 是命令名，不动）。"""
    for r, k in zip(results, keys):
        r["形状"], r["名字表"] = k["形状"], k["名字表"]
    return results
