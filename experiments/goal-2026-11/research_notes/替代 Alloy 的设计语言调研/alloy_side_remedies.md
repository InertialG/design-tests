# Alloy-side remedies for writing behaviour (actions, events, state machines)

Research date: 2026-11-26. Sources were only read, never run. Fetches went through a summarising fetch tool, so quotes are as that tool reported them. Several PDFs (the Dash papers and poster, and the Electrum action-layer paper) could not be read as text, so their contents are listed under Gaps instead of being guessed.

## 1. Alloy 6 itself: releases, first-class actions, recommended idioms, receiver syntax

### Takeaway
The latest Alloy release found is 6.2.0. GitHub tags it May 21, 2024, and the release entry is dated Jan 9, 2025. Since 6.0, the releases have added tooling: a CLI, an LSP server, full Electrod support, visualizer improvements, and `var$`/`static$` meta signatures. None of them added first-class actions, events, transitions, automatic frame conditions, or component modules. The official idiom is exactly the pattern the team complains about: event predicates with guard, effect and hand-written frame; one `always (e1 or … or stutter)` fact; and, for visualisation, a hand-written `enum Event` plus `*_happens` derived functions.

### Cited Findings
- **Releases.** Tags: v6.0.0 (Nov 3, 2021), v6.1.0 (Jun 8, 2023), v6.2.0 (May 21, 2024). There is also a tag `v6.3.0-begin` (May 21, 2024), whose commit message is "Final cleanup for draft 6.2.0". No 6.2.x, 6.3 or 7 release tag exists. — [GitHub tags](https://github.com/AlloyTools/org.alloytools.alloy/tags)
- **Release date conflict.** The Releases page dates "Alloy 6.2.0" 09 Jan 2025, while the tag is dated May 21, 2024. The tag was probably made earlier than the published release, but that is not confirmed. — [GitHub releases](https://github.com/AlloyTools/org.alloytools.alloy/releases)
- **What 6.2.0 added.** From the release notes:
  - "Addition of a command-line interface" (`java -jar alloy.jar help`) and an embedded LSP server (`lsp` option).
  - "The Electrod backend now handles all of Alloy (incl. integers)".
  - Meta capabilities adapted to the mutable parts of the language, via new `static$` and `var$` signatures.
  - Visualizer: a colour-blind-friendly palette; highlighting of differences between consecutive states in Text view; colour preservation along a trace; an option to hide Skolem elements; a warning for in-line implicit conjunctions.

  The release notes say nothing about actions or events. — [GitHub releases](https://github.com/AlloyTools/org.alloytools.alloy/releases)
- **What 6.1.0 added.** The tag exists (Jun 2023), but the fetched release page showed no separate 6.1 notes. — [GitHub tags](https://github.com/AlloyTools/org.alloytools.alloy/tags)
- **Alloy 6 language summary.** `var` marks a sig or field as mutable. `e'` is the next-state value. The language has future and past LTL operators, plus `;` for sequencing (`run { p; q; r }`). Instances are infinite lasso traces. The default is `for 10 steps`; `for M..N steps` is bounded and `for 1.. steps` is unbounded. Unbounded checking uses NuSMV or nuXmv, which the user "must install". The page describes no event or action construct. It says only that some keywords are "reserved for possible future extensions", without naming any feature. — [alloytools.org/alloy6.html](https://alloytools.org/alloy6.html)
- **Practical Alloy, action idiom.** Each action is a parametrised predicate with a guard and an effect. Every mutable relation the action does not change needs an explicit "no effect" line, because unconstrained relations "can change freely". Example from the book:

  ```alloy
  pred restore [f : File] {
    f in trashed
    trashed' = trashed - f
    uploaded' = uploaded
    shared' = shared
  }
  ```

  The transition fact is `always` over a disjunction of the actions and `stutter`. `stutter` consists only of frame conditions. The book justifies it as "a simple way to make sure all behaviors can be extended to infinite traces". Receiver syntax is not mentioned; every call uses parameter lists. — [Practical Alloy: Behavioral modeling](https://practicalalloy.github.io/chapters/behavioral-modeling/index.html)
- **Practical Alloy, recording and showing which event happened.** The idiom is called "An idiom for event depiction":
  - `enum Event { Empty, Upload, …, Stutter }`.
  - One derived function per event, for example `fun upload_happens : Event -> File { { e : Upload, f : File | upload[f] } }`.
  - A function `events` that unions all of them and projects away the parameters.
  - Visualizer theme settings: turn off "Hide unconnected nodes" and "Show as labels", and show parameters as an `args` attribute.

  Further points from the book:
  - The idiom also allows `always some events` in place of the transitions fact, and checks such as `check { always lone events }`.
  - The book admits the idiom makes models "systematically larger and somewhat tedious to write", and says an Alloy extension could automate it. No planned feature is mentioned.
  - On performance, derived relations used only for depiction are computed only when an instance is visualised. Used in formulas, they need fewer variables than existentially quantified predicate calls.

  — [Practical Alloy: event depiction](https://practicalalloy.github.io/chapters/behavioral-topics/topics/event-depiction/index.html)
- **The same idiom in the earlier course book.** *Formal Software Design with Alloy 6* (Brunel, Chemouil, Cunha, Macedo; © 2021) describes the same `enum Event` / `*_happens` / `events` idiom. It says the idiom adds no performance penalty, and that a predicate and its derived function may share a name. — [haslab Formal Software Design: modelling tips](https://haslab.github.io/formal-software-design/modelling-tips/index.html)
- **Frame-condition shortcut: macros.** Example: `let unchanged[x] { x = (x)' }`. Macros are untyped, so one definition works for sets and for relations, as in `unchanged[uploaded]` or `unchanged[g.shared]`. The drawbacks: typing errors become "cryptic", arguments are substituted as text (so precedence pitfalls apply), and "the use of macros is rather discouraged". — [Practical Alloy: Macro system](https://practicalalloy.github.io/chapters/behavioral-topics/topics/macros/index.html)
- **Other relevant Practical Alloy topics.** The book also has topics titled "Pointwise effects", "Mutable top-level signatures", "Meta-capabilities", "Encoding trace scenarios" and "Inductive invariants". There is no topic titled "frame conditions" or "receiver syntax". — [Practical Alloy contents](https://practicalalloy.github.io/)
- **Receiver syntax.** The community docs (alloy.readthedocs.io) say: "The initial argument to a predicate can be passed in via a `.` join". They give `pred[x, y, z]` and `x.pred[y, z]` and call the two "equivalent". The page does not document the declaration form `pred S.op[...] { … this … }`, and does not use the phrase "syntactic sugar". — [alloy.readthedocs.io: predicates and functions](https://alloy.readthedocs.io/en/latest/language/predicates-and-functions.html)

### Inferences
- Alloy 6.2 adds nothing that lets operations be declared under a component, generates frame conditions, or records the step taken. The team's step-record sig is a heavier variant of the official `enum Event` + `*_happens` idiom. Switching to the book's derived-function idiom would remove the `var` step-record fields (it needs no extra state variables), but the names list and the per-event functions would still be written by hand.
- The 6.2 CLI (`java -jar alloy.jar exec`, which the team already uses) and the LSP server are the main tooling gains since 6.0.
- From the documented call equivalence, receiver syntax looks like a convenience for the first argument only. It gives no encapsulation or namespacing of operations under a sig. This is inferred; it is not stated as "sugar" in any source found.

### Gaps
- No official Alloy roadmap was found that mentions planned actions or events. The "reserved for possible future extensions" keywords are not named on alloytools.org/alloy6.html.
- Separate 6.1.0 release notes were not found.
- No primary documentation of `pred S.op[...]` with `this` was found in the sources read. It is described in Jackson's *Software Abstractions*, but that book was not checked.
- Nothing newer than 6.2.0 was found as of November 2026.

## 2. Electrum action layer (ABZ 2018)

### Takeaway
"Proposition of an Action Layer for Electrum" was a 6-page ABZ 2018 short paper by Brunel, Chemouil, Cunha, Hujsa, Macedo and Tawa. It proposed an "action" layer to remove the tedious, error-prone handling of events, traces and frame conditions. It existed only as a prototype on an `actions` branch of Electrum 1. Neither Electrum 2 nor Alloy 6 shipped it. No stated reason for dropping it was found.

### Cited Findings
- **Bibliographic details.** Brunel, Chemouil, Cunha, Hujsa, Macedo, Tawa, *Proposition of an Action Layer for Electrum*, ABZ 2018, LNCS 10817, pp. 397–402. — [Springer](https://link.springer.com/chapter/10.1007/978-3-319-91271-4_30); [ABZ page](https://abz-conf.org/publication/brunelcchmt18/)
- **Abstract.** Electrum adds mutable sigs and fields, LTL with past, and primed variables "in the style of TLA+". Its analysis is bounded (SAT) or unbounded (LTL model checking). "Specifying events still requires tedious, error-prone handling of traces and frame conditions, as in Alloy", and the paper proposes an "action" layer to address this. — [ABZ page](https://abz-conf.org/publication/brunelcchmt18/)
- **Electrum homepage history.** Versions are 0.1 (Mar 2016) through 1.2 (Apr 2019), then 2.0 (Oct 2019, "Rebased to Alloy Analyzer 5") and 2.1 (Nov 2020); the page links 2.1.5. A section "Prototype: Electrum with actions" says an "extension of Electrum 1, with actions, is currently under study", and points to the 2018 paper and an `actions` branch of the Electrum 1 repository. The page does not mention Alloy 6. — [Electrum homepage](http://haslab.github.io/Electrum/)
- **Implementation paper.** The Electrum Analyzer tool paper appeared at ASE 2018, pp. 884–887. — [ACM DL](https://dl.acm.org/doi/10.1145/3238147.3240475)

### Inferences
- Electrum 2 and Alloy 6 took over Electrum's `var` and temporal logic but not the action layer. The official books instead teach the hand-written `enum Event` idiom (section 1), which suggests the maintainers settled on an idiom rather than a language feature.

### Gaps
- The concrete syntax of the proposed layer (keywords, how frames were derived, how actions appeared in traces) was not obtained, because the full text is paywalled or not text-extractable.
- No explicit statement was found of why actions were not carried into Alloy 6. Not found.

## 3. Dash and Dash+ (Waterloo, Nancy Day's group)

### Takeaway
Dash adds Statecharts-style labelled control states to Alloy: hierarchical OR-states, concurrent AND-states (`conc`), and transitions with `from` / `on` / `when` / `goto` / `do` / `send`. Dash+ adds replicated (parameterised) concurrent processes and buffers. Models are translated to plain Alloy and checked with the Alloy Analyzer. The current code base is `WatForm/dashplus`: MIT licence, 1,097 commits, Java ≥ 25, Gradle, a CLI jar. It also offers a Dash→TLA+ translator and a predicate-abstraction tool. It has no releases and almost no community uptake (3 stars, 0 forks).

### Cited Findings
- **Dash journal paper.** Serna, Day, Esmaeilsabzali, "Dash: declarative behavioural modelling in Alloy with control state hierarchy", *Software and Systems Modeling* 22(2):733–749, DOI 10.1007/s10270-022-01012-1 (online 2022, issue April 2023). From the abstract:
  - Dash takes hierarchy, concurrency and communication from Statecharts, and relational logic from Alloy for data and operations.
  - Its semantics are given by translation to Alloy.
  - It is evaluated by model checking case studies in the Alloy Analyzer.

  — [UWSpace record](https://uwspace.uwaterloo.ca/items/c817b27b-c8ad-4ba5-8cb0-189965ebf47b/full)
- **Syntax.**
  - The transition template uses `trans`, `from`, `on`, `when`, `goto`, `do`, `send`, and every part is optional.
  - AND-states are introduced with `conc`; OR-states and basic states need no keyword.
  - The running example is a heating system, with fragments such as `conc state Controller { … trans … on furnaceFault goto Error }`.

  These points come from search snippets of the 2017 MODRE paper, the 2017 poster and the grammar PDF; the full text was not readable. — [2017 SeDaFa MODRE paper](https://cs.uwaterloo.ca/~nday/pdf/refereed/2017-SeDaFa-modre.pdf); [DASH poster](https://asimod.in.tum.de/2017/posters/DASH_Poster.pdf); [Dash grammar 2017](https://cs.uwaterloo.ca/~nday/artifacts/2017-modre/2017-06-16-dash-grammar.pdf)
- **Dash+ paper.** Hossain and Day, "Dash+: Extending Alloy with Hierarchical States and Replicated Processes for Modelling Transition Systems", IEEE RE Workshops (REW) 2021, pp. 21–29, DOI 10.1109/REW53955.2021.00010. — [UWSpace](https://uwspace.uwaterloo.ca/items/edb65de8-09b2-4402-80e8-31607ff24f3a/full)
- **Dash+ thesis.** Hossain's MMath thesis (2022-09-27) covers replicated AND-states and buffers for communication between them. It states: "Our implementation is fully integrated into the Alloy Analyzer". — [UWSpace thesis](https://uwspace.uwaterloo.ca/handle/10012/18817)
- **Earlier distribution: Analyzer fork.** Nancy Day announced it on the Alloy forum on 2022-02-25: a fork `WatForm/org.alloytools.alloy`, default branch `dash`, offering "editing/translation/execution" inside Alloy Analyzer 6.
  - Daniel Jackson replied on 2022-03-11. He called the work an interesting experiment and asked whether a smaller extension of Alloy 6 plus a modelling pattern could do the job.
  - Day replied that the team might refactor Dash so that only transitions, without hierarchy, are in the language "to avoid cluttering the language".

  — [Alloy discourse thread](https://alloytools.discourse.group/t/dash-extension-to-alloy-analyzer/230)
- **Current repository, WatForm/dashplus.**
  - Builds with `./gradlew <cli>` (for example `dpalloy`, `dashtoalloy`) to `app/build/libs/watform-dashplus.jar`. Requires Java ≥ 25 (Gradle 9.1.0); a Nix dev shell is also offered.
  - Run with `java -jar watform-dashplus.jar <args>`. There is a TLA+ translator (`ca.uwaterloo.watform.dashtotla.Main`) and predicate abstraction (`…predabstraction.Main`).
  - Integration tests run against a "catalyst-corpus".
  - 1,097 commits, MIT licence, no releases, 3 stars, 0 forks. The last commit date was not visible.

  — [GitHub WatForm/dashplus](https://github.com/WatForm/dashplus)
- **Current state of the old fork.** When fetched, `WatForm/org.alloytools.alloy` showed a "portus" branch README with no Dash mention. — [GitHub WatForm/org.alloytools.alloy](https://github.com/WatForm/org.alloytools.alloy)

### Inferences
- Dash is the closest existing "Alloy with operations declared under a component". Transitions sit inside named states. Because the translator generates the transition-system scaffolding, the global disjunction and the hand-written enabling and step bookkeeping should go away. That automatic frame generation and step recording happen is inferred from the "translation to Alloy" design; it is not confirmed from the full text.
- Its model is a Statecharts control hierarchy, which differs from "a component with a list of operations". A flat Dash model with one state and many self-transitions would be the nearest fit (inference).
- For a team relying on a stable CLI, the risks are: a research code base with no releases, a Java 25 requirement, a minimal user base, and a grammar that changes (contributors are told to test against the corpus whenever `Dash.g4` changes).

### Gaps
- No verbatim, complete minimal Dash or Dash+ model could be quoted; the PDFs were not text-extractable through the fetch tool.
- Not confirmed from a primary text: the exact checks supported (for example, the Dash papers' semantic checks such as determinism or "enough" transitions), how frame conditions are generated, whether Alloy 6 temporal operators or the older explicit-trace encoding are used, and whether the generated Alloy names the transition taken in each step.
- The last commit date and 2026 activity of `dashplus` were not visible.

## 4. Forge (Brown)

### Takeaway
Forge is a teaching-oriented, restricted dialect of Alloy (5 and 6) running on Racket. It adds first-class testing (`example`, `assert … is necessary/sufficient/sat/unsat/consistent`, `test expect { … is sat/unsat/checked/forge_error }`, `test suite`), partial instances (`inst`), a temporal mode (`#lang forge/temporal`), and a scriptable visualizer (Sterling with CnD/JS/D3). It has no action, event or frame-condition construct either. It is actively released: v5.0.0 through v5.2 in Jan–Mar, year inferred as 2026.

### Cited Findings
- **Relation to Alloy.** "All Forge languages (as of January 2024) are restricted versions of Alloy 6, with some added features". Relational Forge is "nearly identical to Alloy 5". Temporal Forge approximates Alloy 6.
  - Forge drops `fact` and sig-facts in favour of predicates.
  - Fields take exactly one multiplicity keyword.
  - It adds the `inst` keyword for partial instances.
  - `after` is renamed `next_state`.

  — [Forge docs: Addendum for Alloy users](https://forge-fm.github.io/forge-documentation/5.0/building-models/alloy-user-overview/)
- **Testing syntax.**
  - `example NAME is {PRED} for { … }` is not supported in Temporal Forge.
  - `assert P is necessary for Q`, `is sufficient for`, `is consistent with`, `is sat`, `is unsat`, with optional `all`-quantified variables.
  - `test suite for PRED { … }`.
  - `test expect { NAME: {PRED} is sat | unsat | checked | forge_error }`.
  - The page does not mention a `theorem` keyword (older Forge versions used `theorem`; that is not confirmed here).

  — [Forge docs: Testing](https://forge-fm.github.io/forge-documentation/5.0/testing-chapter/testing/)
- **Command line.** `racket model.frg`, with `-o` (option unless the file sets it) and `-O` (override). `-o run_sterling off` disables the visualizer. Results print as text ("UNSAT", "No counterexamples found. Assertion may be valid."). The page documents neither JSON/XML output nor exit codes. — [Forge docs: Running](https://forge-fm.github.io/forge-documentation/5.0/running-models/running/)
- **Status.** Current docs are for version 5.0 (the Spring 2026 textbook); the previous version, 4.2.1, matches Spring 2025.
  - Visualizer: Sterling, with custom visualisations (CnD lightweight, JavaScript, D3FX, SVG).
  - Editors: VS Code and DrRacket.

  — [forge-fm.org](https://forge-fm.org/); [Forge 5.0 docs](https://forge-fm.github.io/forge-documentation/5.0/)
- **Releases.** The page omits years; 2026 is inferred from version order and the docs.
  - v5.2 (06 Mar): temporal Forge support in Sterling.
  - v5.1 (27 Feb): unsat cores go to the visualizer.
  - v5.0.1 (05 Feb).
  - v5.0.0 (26 Jan): new CnD-powered Sterling; `open util/...` imports required.

  — [GitHub tnelson/Forge releases](https://github.com/tnelson/Forge/releases)

### Inferences
- For actions and frames, Forge offers nothing beyond Alloy 6: it is still predicates plus a global trace predicate, and its temporal subset is a restriction of Alloy 6. Its gains for this team would be the built-in test vocabulary and the programmable visualiser, which could replace parts of a custom rendering page. The costs are less machine-readable output and dependence on Racket.

### Gaps
- The Forge OOPSLA 2024 paper was not read. Not found in this session.
- Machine-readable results and CI exit codes are not documented on the pages read.

## 5. Other Alloy-based or Alloy-like tools

### Takeaway
None of the tools found gives Alloy first-class operations with automatic frames, except the Dash line above and a 2025 thesis DSL (Conceptual) that compiles "concepts" with actions to Alloy. ProB reads Alloy (experimentally) by translation to B, and Alloy4Fun is a teaching web front end.

### Cited Findings
- **Conceptual.** Nikolaj Kühne Jakobsen, "Establishing tool support for a concept DSL" (arXiv 2503.05849, March 2025). Conceptual models behaviour as reusable "concepts". It has a simple compiler to Alloy (the version is not stated) and preliminary VS Code support. No repository or release is given on the abstract page. — [arXiv 2503.05849](https://arxiv.org/abs/2503.05849)
- **Conceptual's generated actions.** According to a search snippet of the same thesis, translated action bodies are structured as firing condition, then intended effect, then "frame conditions preserving the previous state of the remaining fields". It also warns that omitting a frame line lets the field "take any value". — [arXiv PDF 2503.05849](https://arxiv.org/pdf/2503.05849) (snippet only; full text not read)
- **ProB.** ProB loads Alloy models from version 1.8 by translation to B machines, and describes the support as experimental. — [ProB docs: Alloy](https://prob.hhu.de/w/index.php/Alloy)
- **Alloy4Fun.** A web application for online editing and sharing of Alloy models, with secret checks for teaching. It does not support all Analyzer features. — [Macedo et al., SCP 2021 (PDF)](https://nmacedo.github.io/pubs/SCP21.pdf) (via search snippet)
- **Alloy and TLA+.** "Alloy meets TLA+: An exploratory study" (arXiv 1603.03599, 2016) compares the two. It is a study, not a bridge tool. — [arXiv 1603.03599](https://arxiv.org/abs/1603.03599)
- **Event-B to Alloy.** "Model Checking Event-B by Encoding into Alloy" (arXiv 0805.3256) notes that the encoding must add equalities for unchanged variables. — [arXiv 0805.3256](https://arxiv.org/pdf/0805.3256) (snippet)

### Inferences
- A thin in-house generator that emits frames, the disjunction fact and the event-depiction functions from a component/operation description is an established pattern (Dash, Conceptual, Event-B→Alloy). However, no maintained, general-purpose off-the-shelf generator was found.

### Gaps
- AlloyMax, HOLA/Alloy*, Kodkod-based successors, and any maintained Alloy↔TLA+ translator were not found in this session's searches. The Dash+ repo's Dash→TLA+ translator is the only TLA+ bridge found.

## 6. Criticisms and comparisons (TLA+, B/Event-B, P)

### Takeaway
The sources found agree that Alloy 6's main behavioural weakness is implicit change. A variable you forget to frame silently takes any value, whereas TLA+'s TLC reports an error. They also agree temporal checks are much slower than static ones, though nuXmv can be competitive. No peer-reviewed head-to-head on actions or refinement was found.

### Cited Findings
- **Alloy discourse thread "Alloy 6 vs. TLA+" (2023, forum, secondary).** Main points:
  - Hillel Wayne:
    - TLA+ is best when "most interested in the dynamics of a system".
    - In Alloy 6, forgetting to update a variable means "it'll just assign whatever value it wants to that variable", whereas TLA+ reports an error.
    - "temporal specs take a lot longer to check than static specs".
  - alcino (Alcino Cunha, assumed from the handle): nuXmv is "surprisingly good at checking invariants" and beat TLC on a spanning-tree protocol check. Alloy is "very very good for validation and at handling partial specifications".
  - Another poster said modelling actions was "pulling teeth".
  - On P: "verification in P was difficult to set up".

  — [Alloy discourse: Alloy 6 vs TLA+](https://alloytools.discourse.group/t/alloy-6-vs-tla/329); [page 2/post 21](https://alloytools.discourse.group/t/alloy-6-vs-tla/329/21)
- **Frame style in Alloy 6 vs TLC.** Many Alloy 6 users write only the local effects of an event and put frame conditions in a separate constraint, a style TLC would not accept. — [arXiv 2407.13633, "Designing Software with Complex Configurations"](https://arxiv.org/pdf/2407.13633) (snippet)
- **Official performance advice.**
  - Do bounded checking first. Run unbounded (`1.. steps`) checks "preferably … on small models" and only after bounded checking finds nothing.
  - The `parallel` decompose strategy "can be very effective when a problem is expected to be satisfiable", but may be slower than `batch` on unsatisfiable problems.

  — [alloytools.org/alloy6.html](https://alloytools.org/alloy6.html)
- **Practical Alloy on solvers and steps.** Solver speed varies, so "it is always worthwhile to try different options". The default horizon is 10 steps. — [Practical Alloy: Behavioral modeling](https://practicalalloy.github.io/chapters/behavioral-modeling/index.html)
- **Event-parameter style and performance.**
  - Derived `*_happens` relations need fewer variables than existentially quantified predicate calls.
  - Existentials in `run` and universals in `check` are Skolemised (default Skolem depth 2).
  - An unsatisfiable scenario is often caused by too few steps.

  — [haslab modelling tips](https://haslab.github.io/formal-software-design/modelling-tips/index.html); [Practical Alloy: event depiction](https://practicalalloy.github.io/chapters/behavioral-topics/topics/event-depiction/index.html)

### Inferences
- Alloy cannot warn about an unframed variable, and that is the root of the "write frames everywhere" burden. Neither 6.2 nor any official extension changes it. Only the generators (Dash, Conceptual, or an in-house one) remove it.

### Gaps
- No primary published comparison by Zave or Jackson on actions, frames or refinement was located in this session.
- No documented refinement-checking support in Alloy 6 was found. Not found.
- No quantitative benchmark of SAT vs nuXmv vs NuSMV on Alloy 6 was found beyond forum anecdotes.

## 7. Non-ASCII (e.g. Chinese) identifiers

### Takeaway
The official lexer defines identifiers as `[:jletter:][[:jletterdigit:]\"]*`. These are JFlex's Java-identifier classes, which are Unicode-aware, so CJK letters should lex as identifiers. No documentation states this officially.

### Cited Findings
- Lexer rule: `[:jletter:][[:jletterdigit:]\"]* { return alloy_id(yytext()); }`. `$` is also accepted. A separate rule rejects names that start with a digit. A file note says primes were "forbidden" in identifiers. — [Alloy.lex on GitHub](https://raw.githubusercontent.com/AlloyTools/org.alloytools.alloy/master/org.alloytools.alloy.core/parser/Alloy.lex)
- The language docs give no general rule on allowed identifier characters. — [alloy.readthedocs.io](https://alloy.readthedocs.io/en/latest/language/predicates-and-functions.html)

### Inferences
- In JFlex, `[:jletter:]` maps to Java's `Character.isJavaIdentifierStart`, which accepts CJK ideographs, so Chinese identifiers are accepted by the grammar. This is inferred from JFlex/Java semantics and not verified by running anything. Visualizer theme files and the CLI's output encoding are separate questions that were not checked.

### Gaps
- No official document explicitly allows or forbids non-ASCII identifiers. Not found.

## 8. Performance: writing styles and decomposing checks

### Takeaway
Documented advice is thin:
- Bounded first, unbounded only on small scopes.
- Try different solvers.
- Use the `parallel` or `batch` decompose option.
- Give scenarios enough steps.
- Prefer derived event relations over existentially quantified predicate calls.
- Rely on Skolemisation (outermost `some` in `run`, `all` in `check`).

### Cited Findings
- See section 6 for the official and book advice. In summary: bounded before unbounded; decompose `parallel` vs `batch`; finite scopes for complete model checking. — [alloytools.org/alloy6.html](https://alloytools.org/alloy6.html)
- The 6.2.0 release notes "strongly recommend" updating NuSMV/nuXmv, and the Electrod backend now handles all of Alloy, including integers. — [GitHub releases](https://github.com/AlloyTools/org.alloytools.alloy/releases)
- Forge v5.1 "speeds up some sig hierarchies with non-exact scopes". This concerns Forge only. — [Forge releases](https://github.com/tnelson/Forge/releases)

### Inferences
- Splitting one large `check` into one check per property, or per action (inductive-invariant style: Practical Alloy has an "Inductive invariants" topic), is the standard decomposition. However, no source read gives timings for it.

### Gaps
- No documented guidance was found on the cost of many quantified event parameters in the `always (… or …)` fact, beyond the derived-relation remark. No benchmark of step bounds vs solve time was found.
