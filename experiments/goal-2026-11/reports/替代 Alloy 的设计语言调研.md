# 先试 ProB 上的经典 B，Alloy 留作对照

调研的结论是：没有哪一种语言能在去掉“绕”的同时把十几项条件全部保住。卡住大多数候选的有两条，一是中文标识符，二是开放集合。TLA+、PlusCal、Quint、P、Ivy 的标识符都只收 ASCII。开放集合方面，只有经典 B/Event-B 的延迟集合和 Ivy 的未解释类型接近 Alloy 那种“求解器自己添成员”的做法。两条都满足、同时又能把组件直接写出来的，只有 **ProB 上的经典 B**。它的 `MACHINE … OPERATIONS` 把状态和操作写在一个单元里，操作带输入参数和命名返回值（`rr <-- deliver(cc, ee)`），按先后的拒绝就是一串 `IF … ELSIF … ELSE`。ProB 还提供了现成的“不许发生”检查（`-mc`/`-cbc`）、“必须走得到”检查（`GOAL`/`-goal`）、迹精化检查（`-refchk`），以及按操作覆盖生成测试；它的 B 词法明确收录中日韩表意文字，2026 年仍在发版。B 的短板也很清楚：精化只查一个方向，单元之间的承诺没有现成的 assume-guarantee 检查，命令行能不能直接导出 JSON 序列没有确认，AI 写经典 B 的可靠性也没有任何测量数据。第二个值得做的不是换语言，而是**留在 Alloy，在前面加一层薄的生成器**，自动产出“其余不变”、全局 fact、动作名单和步记录。所有能力都保得住，代价是多了一样要维护的东西。Quint、P、FizzBee 各自在 agent 工具链或组件写法上更好看，但都至少丢掉一项硬条件，下文逐项说明。本次调研只读了文档、源码和论文，没有实际运行任何工具。

## “绕”是 Alloy 的定型做法，官方近期不会改

先说明我接受的前提：现在的痛点出在源码形态上，也就是动作不能挂在 sig 下面，动作名单、步记录和“其余不变”都靠手写；求解器能力本身没有问题。

Alloy 的最新版是 6.2.0（标签打于 2024-05-21，发布页的日期是 2025-01-09），之后没有 6.3 或 7 的发布标签 ([GitHub tags](https://github.com/AlloyTools/org.alloytools.alloy/tags))。6.2 新增了命令行、LSP、Electrod 全语言支持和可视化方面的改进，**没有任何动作、事件或自动帧条件** ([GitHub releases](https://github.com/AlloyTools/org.alloytools.alloy/releases))。官方教材的做法正是你们现在嫌绕的那一套：每个动作写成一个带 guard、effect 和手写“no effect”行的谓词，再用 `always (e1 or … or stutter)` 连起来 ([Practical Alloy: Behavioral modeling](https://practicalalloy.github.io/chapters/behavioral-modeling/index.html))。要显示“这一步做了什么”，教材给的是 `enum Event` 加上每个事件一个 `*_happens` 派生函数，并承认这会让模型“systematically larger and somewhat tedious to write” ([Practical Alloy: event depiction](https://practicalalloy.github.io/chapters/behavioral-topics/topics/event-depiction/index.html))。2018 年 Electrum 曾提出一个 action 层，专门用来消除这种“tedious, error-prone handling of traces and frame conditions”，但它只停留在 Electrum 1 的一个分支上，Alloy 6 没有收进去 ([ABZ 2018](https://abz-conf.org/publication/brunelcchmt18/)；[Electrum 主页](http://haslab.github.io/Electrum/))。

在 Alloy 内部能做的减法有三种，都只能减轻，消除不了。第一种，用教材里的派生函数写法替换你们现在带 `var` 字段的步记录 sig。派生关系只在可视化时才计算，比存在量词调用用的变量更少 ([haslab modelling tips](https://haslab.github.io/formal-software-design/modelling-tips/index.html))；但名单和每个事件的函数仍然要手写。第二种，用 `let unchanged[x] { x = (x)' }` 宏缩短帧条件。教材自己就不鼓励这样做，因为宏会让类型错误变得“cryptic” ([Practical Alloy: Macro system](https://practicalalloy.github.io/chapters/behavioral-topics/topics/macros/index.html))。第三种，`x.pred[y]` 这种接收者写法只是把第一个参数换了个位置 ([alloy.readthedocs.io](https://alloy.readthedocs.io/en/latest/language/predicates-and-functions.html))，并不能把动作封装到 sig 下面。更根本的问题是，**Alloy 对漏写帧的变量不报错，变量会悄悄取任意值**，而 TLC 会报错 ([Alloy discourse: Alloy 6 vs TLA+](https://alloytools.discourse.group/t/alloy-6-vs-tla/329))。对由 agent 写的模型来说，这是一个静默的风险点，比“绕”本身更值得在意。

Alloy 一侧的两个扩展都不适合直接拿来用。Dash/Dash+ 给 Alloy 加上了 Statecharts 风格的 `trans … from … on … when … goto … do`，再翻译成普通 Alloy 交给 Alloy Analyzer 检查 ([SoSyM 2023](https://uwspace.uwaterloo.ca/items/c817b27b-c8ad-4ba5-8cb0-189965ebf47b/full))。这是最接近“Alloy 加上声明在组件下的操作”的方案。但它目前的代码库 `WatForm/dashplus` 没有发过版，要求 Java ≥ 25，只有 3 星、0 fork，语法还在变动 ([GitHub dashplus](https://github.com/WatForm/dashplus))。它的形态是状态层次，跟“组件加操作列表”不一样；它会不会自动生成帧条件和步记录，也没能从原文确认。Forge 有很好的测试词汇（`assert … is necessary for`、`test expect { … is sat }`）和可编程的可视化，但它本身是 Alloy 6 的受限子集，**同样没有动作构造**；命令行输出是文本，文档里没有写机器可读的格式或退出码 ([Forge docs](https://forge-fm.github.io/forge-documentation/5.0/building-models/alloy-user-overview/)；[Forge running](https://forge-fm.github.io/forge-documentation/5.0/running-models/running/))。

“自己写一层生成器”已经有先例：Dash 翻译成 Alloy，2025 年一篇硕士论文的 Conceptual DSL 把带动作的 concept 编译成 Alloy，生成的动作体依次是触发条件、效果，以及“frame conditions preserving the previous state of the remaining fields” ([arXiv 2503.05849](https://arxiv.org/abs/2503.05849))。Event-B→Alloy 的编码同样要补上不变量的等式 ([arXiv 0805.3256](https://arxiv.org/pdf/0805.3256))。不过没有找到一个仍在维护、可以直接拿来用的通用生成器。

## 十二条要求逐项对照：没有全绿的语言

下表把每个候选对照你们列出的能力。“是”表示原生支持，“部分”表示要靠惯用法或有明显限制，“否”表示没有找到。依据都在后文和各节的引用里。

| 能力 | Alloy 6 | 经典 B (ProB) | Event-B (ProB/Rossi) | Quint | TLA+/PlusCal | P | FizzBee | Ivy |
|---|---|---|---|---|---|---|---|---|
| 组件+操作直接写 | 否 | 是（带返回值） | 部分（无输出参数） | 部分（模块级 action，`any{}` 一行） | 否 | 是（machine+事件，回复靠消息） | 是（role、func 可返回） | 是（action 可 returns） |
| 自动查“不许发生” | 是 | 是 | 是 | 是 | 是 | 部分（默认随机，PEx 穷举） | 是 | 部分（默认要归纳不变量；mc/bmc 自动） |
| 自动查“必须走得到”并给序列 | 是（run） | 是（GOAL） | 是 | 是（observation，2026-11 新增） | 部分（取反惯用法） | 否（取反惯用法） | 是（exists） | 部分（取反惯用法） |
| 开放集合 | 是 | 是（延迟集合） | 是（载体集） | 否 | 否 | 否 | 部分（symmetry nominal） | 是（未解释类型） |
| 精化（细对粗） | 部分（手写） | 是（迹精化） | 是 | 部分（手写） | 是（INSTANCE…WITH） | 是（`refines` 测试） | 否 | 部分（monitor/implement） |
| 精化反方向 | 部分（手写） | 否 | 否 | 部分（逐场景 observation） | 否 | 否 | 部分（逐场景 exists） | 否 |
| 拆成带承诺的单元 | 部分 | 部分（INCLUDES/SEES 等） | 部分（分解插件未查到） | 部分（import，无参数化实例） | 部分 | 部分（module、assert … in） | 否（单文件、无 import） | 是（isolate 假设/保证） |
| 按先后写拒绝 | 部分 | 是（IF/ELSIF） | 部分（拆成多个事件） | 是 | 是 | 是 | 是 | 是 |
| 无界面运行、机器可读序列 | 是（你们在用） | 部分（JSON 迹可回放，导出未确认） | 是（Rossi 的 counterexample.json） | 是（ITF JSON） | 是（`-dumpTrace json`） | 是（`.trace.json`） | 部分（只有 .dot/HTML） | 否（文本或二进制） |
| 中文标识符 | 是（推断） | 是（词法明确收录） | 未查到 | 否 | 否 | 否 | 是（仅语法层面） | 否 |
| 从模型出测试对真实代码 | 部分（自建） | 是（mcm/cbc 测试生成，XML） | 是 | 是（MBT、`--mbt` 记录动作名） | 是（迹验证论文、业界实践） | 是（PObserve） | 是（MBT 适配器） | 是（ivy_to_cpp 测试器） |
| AI 写得可靠的证据 | 有少量测量 | 无 | 一篇 FSE 2026 | 官方 agent 工具，无测量 | 测量最多、结果偏弱 | 官方 PeasyAI，无测量 | 无 | 无 |
| 2026 年底仍在维护 | 是（但最近一版是 2024/25） | 是（1.16.x） | ProB 是；Rodin 有；Rossi 很新 | 是（每月发版） | 是 | 是 | 是（0.x） | 单人维护 |

从表里能读出三点。其一，**中文标识符和开放集合一起，把 Quint、TLA+、P、Ivy 都挡在了门外**；要用它们，就得把名字挪进字符串或注释，把集合改成显式列出的有限值域。其二，**精化的反方向（粗模型的每条行为都能由细模型走到）在所有工具里都不是原生功能**，只能逐个场景写见证；你们在 Alloy 里手写的那一套，换到哪里都还得手写。其三，**“步记录”在几乎所有基于迹的工具里都是免费的**，因为迹本身就是一串带名字的操作。真正把“答了什么”也免费给出的，只有带返回值的 B 操作，以及 Ivy 和 FizzBee 中有返回值的 func/action。

## ProB 上的经典 B：唯一同时过“形态、中文、开放集合”三关的候选

ProB 的语法摘要列出了 `MACHINE` 的各个子句：`SETS`、`VARIABLES`、`INVARIANT`、`INITIALISATION`、`OPERATIONS`，以及“x <-- OP(x)”这种带返回值的调用形式 ([ProB 语法摘要](https://prob.hhu.de/w/index.php?title=Summary_of_B_Syntax))。下面这个 EventStore 的写法是根据这些子句拼出来的草图，不是官方例子，也没有运行过：

```
MACHINE EventStore
SETS EVENT; CLIENT; RESULT = {written, unauthorized, rate_limited}
VARIABLES running, log
INVARIANT running : BOOL & log : seq(EVENT)
INITIALISATION running := FALSE || log := []
OPERATIONS
  start = PRE running = FALSE THEN running := TRUE END;
  stop  = PRE running = TRUE  THEN running := FALSE END;
  rr <-- deliver(cc, ee) = PRE cc : CLIENT & ee : EVENT & running = TRUE THEN
    IF cc /: authorised THEN rr := unauthorized
    ELSIF over_limit(cc) THEN rr := rate_limited
    ELSE log := log <- ee || rr := written END
  END
END
```

这样一来，你们现在手写的四样东西都不用写了：操作就声明在机器里；动作名单就是 `OPERATIONS`；ProB 的每条迹都是带参数和返回值的操作调用序列，等于自带步记录；B 的替换语义里没被赋值的变量自动保持不变，“其余不变”也就不用写了。这一点是 B 语言的标准语义，本次没有找到专门的文档原句。`EVENT`、`CLIENT` 是**延迟集合**，ProB 用 `-p DEFAULT_SETSIZE <n>` 或 `-card` 给它们填入匿名成员 ([ProB CLI](https://prob.hhu.de/w/index.php?title=Using_the_Command-Line_Version_of_ProB))，效果接近 Alloy 的 scope。

检查能力是现成的。`-mc`/`-model_check` 做显式状态模型检查，`-cbc all` 对每个操作做基于约束的不变量检查；`DEFINITIONS GOAL == P` 或 `-goal <PRED>` 让模型检查器搜到满足 P 的状态就停下并给出序列；`-cbc_sequence` 为一串给定的操作求出可执行的输入 ([ProB CLI](https://prob.hhu.de/w/index.php?title=Using_the_Command-Line_Version_of_ProB))。精化用 `-refchk`/`-ref_check` 做**迹精化**：细模型的每条迹（包括参数和返回值）都必须是粗模型允许的。但 ProB 不检查粘合不变量。经典 B 的 PRE 会被当成 SELECT 处理，所以官方说这项检查用在经典 B 上“has to be used with care”，用在 Event-B 风格的机器上更合适；这一页本身也标注了可能过时 ([ProB Refinement Checking](https://prob.hhu.de/w/index.php?title=Refinement_Checking))。测试方面，`-mcm_tests`/`-cbc_tests` 按操作覆盖生成 XML 测试集 ([ProB Test Case Generation](https://prob.hhu.de/w/index.php?title=Test_Case_Generation))。B 的词法规则明确收录 U+4E00–U+9FA5 的中日韩表意文字，以及平假名和片假名，从 1.9.0 起支持 Unicode 标识符 ([ProB BParser.scc](https://raw.githubusercontent.com/hhu-stups/probparsers/develop/bparser/src/main/sablecc/BParser.scc)；[ProB 发布历史](https://prob.hhu.de/w/index.php/ProB_Release_History))。要注意，这个范围只到 Unicode 1.1，更晚加入的汉字不在里面。维护方面，1.16.0（2026-08-04）、1.16.1（2026-08-27）、1.16.2-beta1（2026-11-18）陆续发布，由杜塞尔多夫大学 Leuschel 组维护 ([ProB 发布历史](https://prob.hhu.de/w/index.php/ProB_Release_History))。

代价有四处。**机器可读序列没有完全落实**：ProB 能回放 ProB2 的 JSON 迹（`-trace_replay json`），也能写 XML 日志（`-logxml`），但纯 probcli 有没有直接导出 JSON 迹的开关，本次没有确认 ([ProB CLI](https://prob.hhu.de/w/index.php?title=Using_the_Command-Line_Version_of_ProB))。**“目标不可达”时的退出码和消息没有查到**，而你们的“必须走得到”检查正要靠这一点来判定失败。**单元承诺**只有 `INCLUDES/SEES/USES/EXTENDS/PROMOTES` 这类结构性组合，没有 assume-guarantee 检查。**AI 写经典 B 的可靠性没有任何测量数据**；同一族里只有一篇关于 Event-B agent 的 FSE 2026 论文，摘要页上没有给数字 ([arXiv 2605.17475](https://arxiv.org/abs/2605.17475))。另外，ProB 还能经 alloy2b 加载 Alloy 模型 ([ProB Alloy](https://prob.hhu.de/w/index.php/Alloy))，迁移期间可以拿来交叉核对，但它对 Alloy 6 的 `var` 和时序部分覆盖到什么程度没有查到。

Event-B 是同一族里更“正统”的那一支，精化是一等公民。但据背景知识（本次没有找到来源），它的事件没有输出参数，“答了什么”又得放回状态变量里，按先后的拒绝也要拆成多个 guard 互斥的事件，这就把“绕”带了回来。纯文本工具链 Rossi 有 Rust 写的解析器、LSP，以及带 JSON 反例的 ProB 门禁，但它是 2026 年才出现的项目，只有 8 星，维护者不明 ([eventb-rossi/rossi](https://github.com/eventb-rossi/rossi)；[项目模板](https://github.com/eventb-rossi/eventb-project-template))。

## Quint、P、FizzBee、Ivy：各有一处很强，但都丢一项硬条件

**Quint** 在 agent 工具链和命令行契约上最好。动作是模块级的 `action`，`step = any { start, stop, deliver }` 一行就是名单 ([quint.sh](https://quint.sh/docs/language-basics))。v0.34.0（2026-11-22）新增了一等的 `invariant` 和 `observation`，`quint run --observation O` 在走不到 O 时以退出码 1 失败 ([Quint v0.34.0](https://github.com/quint-co/quint/releases/tag/v0.34.0)；[Quint CLI](https://quint.sh/docs/quint))。迹以 ITF JSON 输出，`--mbt` 会逐步记下 `mbt::actionTaken` ([Quint CLI](https://quint.sh/docs/quint))。官方的 quint-llm-kit 提供了技能、MCP 和 LSP ([quint-llm-kit](https://github.com/quint-co/quint-llm-kit))；Thoughtworks 技术雷达 2026-11 把它列在 Assess，理由是 agent 写规格时人更容易审 ([Thoughtworks Radar](https://www.thoughtworks.com/radar/languages-and-frameworks/quint))。但它的**标识符只能是 `[a-zA-Z_][a-zA-Z0-9_]*`** ([Quint 语言手册](https://quint.sh/docs/lang))，没有开放集合，每个变量每步必须恰好赋值一次（帧条件换了个形式而已），`--observation` 走的是随机模拟，找不到见证并不证明见证不存在。精化方面，官方明说不支持参数化实例，要做精化证明“you would be better off with TLA+” ([Quint 语言手册](https://quint.sh/docs/lang))。observation 上线还不到一周，语言仍在为“更适合 LLM”而改。

**P** 是业界背书最强的：AWS 自 2019 年起开发，S3、DynamoDB、EC2 等团队在用；PObserve 拿生产日志去对照 P 的规格 ([CACM 2025](https://cacm.acm.org/practice/systems-correctness-practices-at-amazon-web-services/))。一次 `p check` 就写出 `.trace.json` ([Using P](https://p-org.github.io/P/getstarted/usingP/))，语法里有 `test … refines …` ([PParser.g4](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/CompilerCore/Parser/PParser.g4))，官方还有 PeasyAI，经 MCP 接入 Claude Code ([P README](https://github.com/p-org/P))。不过 P 的形态是“机器收消息、回消息”，deliver 的回答是一条回复事件，不是返回值。**默认检查器只随机探索一条调度**，穷举要切到 PEx（需要 Java 17）；没有原生的见证构造；词法只收 ASCII ([PLexer.g4](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/CompilerCore/Parser/PLexer.g4))；成员要么显式 `new` 出来，要么来自 `choose`，是封闭世界。`refines` 的语义文档里只写了“will be added later” ([P module system](https://p-org.github.io/P/manual/modulesystem/))。

**FizzBee** 在“不绕”这一点上最直接：`role` 就像类，`self.` 是状态，`action` 是操作，`func` 能返回值 ([FizzBee Roles](https://fizzbee.io/design/tutorials/roles/))；`exists assertion` 原生检查“必须走得到”；词法收录中日韩字符 ([FizzLexer.g4](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/parser/FizzLexer.g4))；还有 MBT 适配器。但它**没有 import，一个规格就是一个文件**，所以拆单元无从谈起；没有精化；迹只有 `.dot` 和 HTML；开放集合只能用 `symmetry.nominal(limit=…)` 近似 ([FizzBee 语言参考](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md))。成熟度也要打个问号：v0.5.4（2026-10）的发布说明承认，`exists` 断言此前在某些模式下会被“silently reported as passed” ([FizzBee releases](https://api.github.com/repos/fizzbee-io/fizzbee/releases?per_page=5))。对一个靠“必须走得到”把关的流程来说，这种静默通过是最怕的。

**Ivy** 在语义上最像“带动作的 Alloy”：有关系和函数，有未解释类型（开放集合），`action deliver(e) returns (r)` 直接带回答，`isolate … with` 是真正的 assume-guarantee 单元，还有不干扰检查，`ivy_to_cpp target=test` 能为单个 isolate 生成随机测试器 ([Ivy 语言参考](https://github.com/kenmcmil/ivy/blob/HEAD/doc/language.md)；[Ivy specification](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/specification.md))。但它的标识符只收 ASCII，而且首字母大小写有语义（大写是变量） ([ivy_lexer.py](https://github.com/kenmcmil/ivy/blob/HEAD/ivy/ivy_lexer.py))；默认检查要人写归纳不变量，自动化的 `mc`/`bmc` 要先用 `interpret` 把类型变成有限集；迹是文本或二进制 `.a2g`，没有 JSON；没有见证命令；实际上只有 McMillan 一人在维护 ([Ivy commands](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md))。

其余候选可以直接排除，各有一个决定性的理由。**纯 TLA+/PlusCal** 在形态上不比 Alloy 好（照样是 `Next` 析取加 `UNCHANGED`），而且只收 ASCII ([tla+.jj](https://raw.githubusercontent.com/tlaplus/tlaplus/master/tlatools/org.lamport.tlatools/javacc/tla%2B.jj))；它的长处是前向精化原生、`-dumpTrace json`，以及业界最多的迹验证实践。**Stateright** 自 2025-07 起没有提交。**XState/@xstate/test** 不是求解器，只做路径枚举和随机测试 ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md))。**Rebeca** 只有基本类型和数组，表达不了关系，也没有精化 ([CoreRebecaTypeSystem](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/java/org/rebecalang/compiler/utils/CoreRebecaTypeSystem.java))。**VDM（VDMJ）** 的类写法很直接，也收中文，但 QuickCheck 只有在找到反例时才给出确定结论，在论文里只对约 28% 的证明义务给出了有用结果 ([arXiv 2410.02046](https://arxiv.org/abs/2410.02046v1))，没有可达性检查，也没有精化。**USE/OCL** 的行为检查要先“filmstrip”成只有不变量的模型，无界面运行的方法也没有查到 ([Doan 2016](https://www.db.informatik.uni-bremen.de/publications/Doan_2016_HOFM.pdf))。**ASMETA** 的标识符靠首字母大小写区分种类，中文无法满足；而且每步只有一个 `main rule`，又回到了“哪个操作触发了”要另行编码的局面 ([ASMETA docs](https://asmeta.github.io/asmetadocs/print.html))。**SysML v2** 没有标准的检查器 ([SysML v2 Release](https://github.com/Systems-Modeling/SysML-v2-Release))。**Smithy/TypeSpec** 能把“组件、操作、封闭的错误列表”写得很漂亮，但完全没有行为检查 ([smithy.io](https://smithy.io/2.0/spec/service-types.html))；它们最多只能当渲染层或接口清单，不能替代求解器。

## AI 写得可靠：证据只说明要靠工具回路，不说明哪种语言更好

没有任何研究在相同任务上比较过 Alloy、TLA+、Quint、P、B。已有的测量结果大多是一个方向：一次性生成在所有语言上都弱，加上解析器或检查器的反馈回路才变得可用。2026 年的 NL→TLA+ 基准测了 30 个模型，最好成绩只有 26.6% 语法通过、8.6% 语义通过 ([arXiv 2606.05792](https://arxiv.org/abs/2606.05792))。SysMoBench 的作者报告，前沿模型的语法分接近 100%，但与真实代码的一致性只有约 46%。典型的失败是写出“教科书版协议”而不是真实系统，或者 guard 过严，把真实系统会进入的状态变成了不可达 ([SIGOPS 2026](https://www.sigops.org/2026/can-llms-model-real-world-systems-in-tla/))。Alloy 方面，2025 年的推理模型在英文→Alloy 公式任务上做对了 107/220 到 158/220 ([arXiv 2502.15441](https://arxiv.org/html/2502.15441v1))；双 agent 修复的效果超过了专门的 Alloy 修复工具 ([arXiv 2404.11050](https://arxiv.org/abs/2404.11050))。

这些证据对选型的含义是：**语言换不来可靠性，可靠性来自你们已经有的那两道闸**，即求解器反馈和“从模型出场景去对真实代码”。“不像真实系统”的模型能通过所有语法和不变量检查，只有对真实代码的一致性检查才能抓住它。所以换语言时更该看的是，新工具能不能让这两道闸更硬：见证检查失败时退出码是不是可靠，迹是不是结构化的，动作名有没有自动记录。从这个角度看，Quint 的 `--observation` 退出码和 `--mbt` 动作记录是加分项；FizzBee 的静默通过史和 ProB 的“目标不可达退出码未知”是要先验证的风险点。至于 agent 工具，P（PeasyAI）和 Quint（quint-llm-kit）有官方出品，Alloy 只有社区的 MCP 服务器 ([alloy-mcp-server](https://claudemarket.ai/mcp/joel6603/alloy-mcp-server))，B 一侧什么都没有。但你们自己的流程本来就是直接调命令行，这一项的权重不高。

## 先试什么、排除什么、哪些还没验证

**先试经典 B + ProB。** 试法要小：把现有一个 Alloy 组件（比如 EventStore）由 agent 改写成一个 `MACHINE`，用中文命名操作和集合，然后用 probcli 跑通五件事：一个 `-mc` 不变量检查、一个 `GOAL` 见证、一个故意走不到的 `GOAL`（看退出码和输出能不能让脚本判定失败）、一个 `-refchk` 对一个更粗的机器，以及一次迹导出（确认能不能拿到 JSON 或其它结构化格式）。这五项里任何一项不过，就说明 B 补不上 Alloy 现有的能力。**同时把“Alloy + 薄生成器”当对照方案估一下工作量**：输入是“组件、状态、操作（guard、效果、回答）”这样的描述，输出是帧条件、`always (… or stutter)` fact、`enum Event` 和 `*_happens` 派生函数。它不丢任何现有能力，还顺带堵上“漏写帧条件不报错”这个静默风险；代价是新增一件要维护的东西。按照约定，这一条我只提议，要你来定。我的倾向是：B 的五项试验只要有两项以上不过，就转向生成器方案。如果更看重“组件写法”而不在乎精化和开放集合，FizzBee 可以作为一个半天的旁支试验，但不建议作为主线。

**可以排除的**：纯 TLA+/PlusCal（形态没有改善，且只收 ASCII）、Forge（没有动作构造）、Dash（研究代码，可作参考，不宜作依赖）、Stateright（已停更）、XState（不是求解器）、Rebeca（数据表达力不够）、VDM（检查不完备）、USE/OCL、ASMETA、SysML v2、Smithy/TypeSpec。Quint、P、Ivy 不是因为能力差而被排除，而是因为不收中文标识符、也没有开放集合。如果哪天这两条可以放宽（比如名字放进字符串、集合改成显式的有限值域），Quint 会是第一个值得重新考虑的。

**没有查到或没有运行验证的地方**如下。所有工具都没有实际运行过，probcli 的本地运行被权限策略拦下了。中文标识符在每个工具上都只核对到词法或语法层；可视化、迹输出和代码生成这几条链路能不能完整走通中文名，都没有测过，Alloy 自己的中文支持也只是从 JFlex 规则推断出来的。ProB 有关“目标不可达”时的退出码、纯 probcli 有没有 JSON 迹导出、alloy2b 对 Alloy 6 时序部分的覆盖，都没有查到。Event-B 的事件“没有输出参数”来自背景知识，没有找到来源。Dash 会不会自动生成帧条件和步记录没有确认。P 的 `refines` 具体是什么语义，有没有文档化，也不清楚。精化的反方向在所有工具里都没有找到原生检查。没有任何关于 AI 写经典 B、Quint、P、FizzBee 或 Ivy 的测量数据，也没有在相同任务上比较不同语言的研究。所有工具都没有找到中小型模型的检查耗时数据。

## Conclusion

这次调研改变了问题的提法。“绕”并不是 Alloy 缺一个语言特性，而是关系式建模和操作式建模之间的一道缝：操作式语言（B、Quint、P、FizzBee）把操作、名单和步记录都白给了，但大多不收中文名，也不让求解器自己添成员；Alloy 正好相反。B 是少数横跨这道缝的语言，它既是操作式的，又有延迟集合，所以值得先试。可就算 B 全部过关，精化的反方向和单元承诺这两项也还是要手写，这一点哪种语言都一样。

更值得记住的一点是，换语言最大的收益可能不在少写几行，而在于**漏写的帧条件不会再静默地变成任意值**。B 的替换语义、Quint 的“每个变量恰好赋值一次”、TLC 的报错都堵住了这个口子，Alloy 没有。对一个由 agent 写模型、由人只看渲染页面的流程来说，这种静默的漏洞比源码绕不绕更危险。所以无论最后是换成 B，还是留在 Alloy 加生成器，都应该把“帧条件由机器保证”当作要先达到的目标。
