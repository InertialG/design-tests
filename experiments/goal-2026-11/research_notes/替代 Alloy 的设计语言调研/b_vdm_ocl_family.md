# Machine/operation and object-oriented formal languages as Alternatives to Alloy 6: classical B, Event-B, VDM, UML/OCL (USE), ASMETA, SysML v2

Scope note: researched 2026-11-26. Tool binaries were NOT run (an attempt to run probcli locally was blocked by the session's permission policy), so every claim below rests on documentation, release pages or source code read from the web. Where a source shows only day+month, the year is stated as unknown.

Source abbreviations used below:
- [ProB-CLI] = https://prob.hhu.de/w/index.php?title=Using_the_Command-Line_Version_of_ProB (page says it refers to ProB 1.6+, rev. oldid=6147)
- [ProB-Rel] = https://prob.hhu.de/w/index.php/ProB_Release_History
- [ProB-Syn] = https://prob.hhu.de/w/index.php?title=Summary_of_B_Syntax
- [ProB-TCG] = https://prob.hhu.de/w/index.php?title=Test_Case_Generation
- [ProB-Ref] = https://prob.hhu.de/w/index.php?title=Refinement_Checking
- [ProB-Main] = https://prob.hhu.de/w/index.php?title=The_ProB_Animator_and_Model_Checker
- [BParser] = https://raw.githubusercontent.com/hhu-stups/probparsers/develop/bparser/src/main/sablecc/BParser.scc (ProB's B lexer/grammar, develop branch, read 2026-11-26)
- [VDMJ] = https://github.com/nickbattle/vdmj ; [VDMJ-Rel] = https://github.com/nickbattle/vdmj/releases ; [VDMJ-QC] = https://github.com/nickbattle/vdmj/wiki/Using-QuickCheck ; [VDMJ-CLI] = https://github.com/nickbattle/vdmj/wiki/Using-command-line ; [VDMJ-Lex] = https://raw.githubusercontent.com/nickbattle/vdmj/master/vdmj/src/main/java/com/fujitsu/vdmj/lex/LexTokenReader.java
- [USE] = https://github.com/useocl/use (README) ; [USE-Rel] = https://github.com/useocl/use/releases
- [ASMETA] = https://asmeta.github.io/ ; [ASMETA-gh] = https://github.com/asmeta/asmeta ; [ASMETA-docs] = https://asmeta.github.io/asmetadocs/print.html ; [AsmetaS] = https://asmeta.github.io/toolset/asmetas.html ; [AsmetaSMV] = https://asmeta.github.io/toolset/asmetasmv.html ; [AsmetaV] = https://asmeta.github.io/toolset/asmetav.html
- [SysML-Rel] = https://github.com/Systems-Modeling/SysML-v2-Release ; [SAWS2] = https://es-static.fbk.eu/tools/saws2/features.html

## 1. Shape: is "a component with its state and its operations" written directly?

### Takeaway
Classical B, Event-B, VDM++, USE and ASMETA all declare state and operations inside one named unit (MACHINE…OPERATIONS; MACHINE…EVENTS; class…operations; class with operations; asm signature + rules). This removes exactly the Alloy pain (free-standing preds + global fact + hand-made action list + step record): in B, an operation has typed inputs and named outputs (`res <-- deliver(ev)`), so "what the step answered" is part of the operation itself and every checker trace is a sequence of named operation calls with arguments and results. SysML v2 can attach actions to a `part def`, but has no standard checker for it.

### Cited Findings
- **Classical B.** ProB's syntax summary lists the machine clauses: header "MACHINE or REFINEMENT or IMPLEMENTATION" (MODEL and SYSTEM are synonyms for MACHINE), then CONSTRAINTS, `SETS S;T={e1,e2,...}`, FREETYPES, CONSTANTS, PROPERTIES, DEFINITIONS, VARIABLES, INVARIANT, ASSERTIONS, INITIALISATION, `OPERATIONS O;...`; the call/return form is "x <-- OP(x)" ("call operation and assign return value") — [ProB-Syn]
- Researcher's sketch built from those clauses (NOT a verbatim official example; untested):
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
- **Event-B.** Machines have VARIABLES / INVARIANTS / EVENTS (each event: ANY params WHERE guards THEN actions). Event-B events have no output parameters in the standard language (an "answer" must be modelled as a state variable or as one event per outcome) — not found in a primary source in this session; see Gaps.
- Plain-text Event-B: CamilleX "provides text editors for XContexts and XMachines, which are compiled automatically to Event-B contexts and machines", and supports extensions such as machine inclusion and record structures; but it runs inside Rodin, and "the corresponding Rodin contexts and machines will be OVER-WRITTEN" — [CamilleX wiki](https://wiki.event-b.org/index.php/CamilleX), [CamilleX User Guide](https://wiki.event-b.org/index.php/CamilleX_User_Guide), [ABZ 2021 paper](https://eprints.soton.ac.uk/448174/1/abz2021_camillex.pdf)
- New (2026) text-first Event-B toolchain **Rossi**: "A Rust toolchain for Event-B: parser, static checker, CLI and Language Server (LSP) with Rodin round-tripping", Apache-2.0, 1,191 commits, 8 stars, repo updated Nov 25 2026; maintainers not named; default formatting style `camille` "matches the style Rodin's Camille editor prints" — [eventb-rossi org](https://github.com/eventb-rossi), [rossi](https://github.com/eventb-rossi/rossi). Its project template states "The .eventb files under model/ are the source of truth" — [eventb-project-template](https://github.com/eventb-rossi/eventb-project-template). (Very young, unknown authorship; treat as promising but unproven.)
- `eventb-to-txt` converts Rodin .bum/.buc to plain text: "This text itself is a valid Event-B model that can be used in the CamilleX editor"; MIT — [eventb-to-txt](https://github.com/eventb-rossi/eventb-to-txt)
- **VDM.** VDMJ supports VDM-SL, VDM++ and VDM-RT — [VDMJ]. Official minimal example found (a function, not a class): `functions f: seq of nat * nat -> nat  f(s, i) == s(i);` — [VDMJ-QC]. A VDM++ class with `instance variables`, `inv`, `operations` with `pre`/`post` is the standard shape, but no verbatim class example was retrieved this session (VDM-10 Language Manual, TR-001: https://raw.github.com/overturetool/documentation/editing/documentation/VDM10LangMan/VDM10_lang_man.pdf — listed at [Overture manuals](https://overturetool.org/documentation/manuals.html); PDF not readable by fetch tool).
- **UML/OCL with USE.** "A USE specification contains a textual description of a model using features found in UML class diagrams (classes, associations, etc.). Expressions written in the Object Constraint Language (OCL) are used to specify additional integrity constraints"; compiling Demo.use prints "Model Company (3 classes, 3 associations, 4 invariants, 0 operations, 0 pre-/postconditions, 0 state machines)" — i.e. classes carry operations, pre-/postconditions and state machines — [USE]
- **ASMETA (AsmetaL).** Verbatim official counter example (lines as quoted by the docs): `signature:` / `domain Sixty subsetof Integer` / `controlled count: Integer` / definitions: `domain Sixty = {0 : 60}` / `macro rule r_Increment = count := count + 1` / `main rule r_Main = if count = 60 then count := 0 else r_Increment[] endif` / `default init s0: function count = 0` — [ASMETA-docs]. Operations are named rules (`r_…`), inputs are "monitored" functions set by the environment; "controlled functions are read and written by the machine" — [ASMETA-docs], [FM 2024 tutorial](https://cs.unibg.it/gargantini/research/papers/TutorialAsmetaFM2024.pdf)
- **SysML v2.** Part definitions hold attributes (`attribute mass : ScalarValues::Real;`) and can bind behaviour with `perform action regulate : RegulateTemperature;`; action defs have `in`/`out` parameters — secondary (vendor blog): [Visual Paradigm guide](https://blog.visual-paradigm.com/the-definitive-guide-to-sysml-v2-textual-notation/), primary-ish: Seidewitz MODELS 2020 tutorial [slides](https://pt.slideshare.net/seidewitz/sys-ml-v2-201016-models-sysml-v2-tutorial-238904153)

### Inferences
- For the "event store with start/stop/deliver answering written/unauthorized/rate_limited" shape, classical B is the closest native fit: one MACHINE, typed operation parameters, an explicit return value, and IF/ELSIF ordering. VDM++ is equally direct (operation with result type + pre/post or explicit body). Event-B needs a workaround for the "answer" (no outputs). ASMETA expresses one global step per `main rule`, so "which operation fired" again needs encoding (a monitored input choosing the operation), closer to the Alloy problem.

### Gaps
- No verbatim official B MACHINE with OPERATIONS, Event-B machine, VDM++ class or USE class-with-operations was retrieved in this session (only syntax summaries / counter example). Event-B "no output parameters" claim is from background knowledge, not sourced here.

## 2. "Never" checks (invariants/safety) without interactive proof

### Takeaway
B and Event-B have the strongest push-button story: ProB explicit-state model checking (`-mc`/`-model_check`) plus constraint-based checking (`-cbc`) of every operation against the invariant, with no proof needed. VDM offers runtime invariant/pre/post checking plus QuickCheck (counterexample search over proof obligations). USE checks invariants on snapshots and, via the Kodkod-based model validator, does bounded search. ASMETA checks invariants during simulation and via NuSMV model checking. SysML v2 has nothing standard.

### Cited Findings
- probcli: "-mc <nr>" model check at most nr states; "-model_check" without state limit; "-nodead, -noinv, -nogoal, -noass" restrict which errors are reported; "-cbc <OPNAME>" constraint-based invariant checking per operation ("all" for every operation); "-cbc_deadlock"; "-cbc_assertions" searches for constants falsifying ASSERTIONS; "-ltlfile", "-ltlassertions" for LTL — [ProB-CLI]
- Event-B in ProB: ProB "can now animate .eventb files generated from Rodin EventB models" (since 1.3.0, 2009) — [ProB-Rel]; "You can now use the '.eventb' file directly for probcli. Contexts and ancestor machines are merged into a single '.eventb' project file" — [ProB Tutorial Rodin Exporting](https://prob.hhu.de/w/index.php?title=Tutorial_Rodin_Exporting)
- Rossi template: `make model-check` runs ProB through `eventb-animate`; "the gate fails unless ProB reports complete exploration, so the checked instance must be finite"; "complete exploration doesn't discharge all invariant or refinement proof obligations" — [eventb-project-template](https://github.com/eventb-rossi/eventb-project-template)
- Atelier B: proof-oriented (automatic + interactive prover); the vendor page does not mention model checking — [Atelier B](https://www.atelierb.eu/en/)
- VDMJ QuickCheck: generate POs with `pog`, check with `qc`; statuses FAILED (with "Counterexample:" block), MAYBE ("no counterexample was found, which is not a proof"), PROVABLE, UNCHECKED, TIMEOUT; timeout `-t <msecs>` default 5000 — [VDMJ-QC]. "the only certain output of the QuickCheck plugin is when a counterexample can be found"; reported useful (PROVABLE or FAILED) results for about 28% of proof obligations — [QuickCheck for VDM, arXiv 2410.02046](https://arxiv.org/abs/2410.02046v1)
- USE: "For each snapshot the OCL constraints are automatically checked" — [USE]. The model validator "transforms UML and OCL models as well as validation and verification tasks into the relational logic of Kodkod, performs checks on the Kodkod level, and transforms the obtained results back" — [Gogolla 2017 COMLAN](https://www.db.informatik.uni-bremen.de/publications/Gogolla_2017_COMLAN.pdf) (via search snippet). Behavioural properties need "filmstripping", which "transforms a given UML and OCL model which is comprised of invariants and pre- and postconditions into an equivalent model which possesses only invariants" — [Doan 2016 HOFM](https://www.db.informatik.uni-bremen.de/publications/Doan_2016_HOFM.pdf), [MODELS 2020 filmstrip templates](https://conf.researchr.org/details/models-2020/models-2020-technical-track/24/Strengthening-Validation-of-Model-Behavior-through-Filmstrip-Templates-in-the-tool-US)
- ASMETA: invariants `invariant I over id… : term` — [ASMETA-docs]; AsmetaS "supports invariant checking to check whether invariants … hold during simulation" — [ABZ 2012 tool demo](https://cs.unibg.it/gargantini/research/papers/abz2012_toolDemoAsmeta.pdf); AsmetaSMV "translating AsmetaL specifications in NuSMV specifications"; property keywords CTLSPEC, LTLSPEC, INVAR; "you need to install NuSMV separately" — [AsmetaSMV], [ASMETA-docs]
- SysML v2: release repo mentions no verification/model checking — [SysML-Rel]. Third-party: SAWS2 (FBK) verifies "SysML v2 state machines" with nuXmv SMT-based model checking and OCRA contracts — [SAWS2]; a 2024 paper surveys Gamma, MP-Firebird, Imandra, SAVVS, SysMD as tools that can formally analyse SysML v2 — [MODEVVA 2024, DOI 10.1145/3652620.3687820](https://doi.org/10.1145/3652620.3687820); [blog summary (secondary)](https://ruizhe-yang.github.io/2025/02/22/020)

### Inferences
- ProB `-mc` on a finite instance is the nearest equivalent to Alloy `check` with a scope; `-cbc all` is closer to an inductive one-step check (may report unreachable states, see -cbc_deadlock note in [ProB-CLI]).

### Gaps
- Exact CLI command to run the USE model validator non-interactively was not found. Whether SAWS2 parses SysML v2 textual notation and runs headless: not found.

## 3. "Must be able to happen": goal / witness traces

### Takeaway
ProB has this natively: a GOAL predicate (`DEFINITIONS GOAL == P` or `-goal <PRED>`) makes the model checker search for and stop at a state satisfying it; `-cbc_sequence` finds inputs making a given operation sequence executable. VDM uses combinatorial-test "traces" and interpreter scripts; ASMETA uses Avalla scenarios; USE uses .cmd/SOIL scripts and the model validator to find object diagrams.

### Cited Findings
- "-goal <PRED>: sets the goal predicate for the model checker"; "-nogoal" stops it halting on a goal state; "-cbc_sequence <SEQ>: searches for constants and inputs that make a semicolon-separated operation sequence executable"; "-animate_until_ltl <P>" — [ProB-CLI]
- "GOAL == P" in DEFINITIONS "defines a custom Goal predicate for Model Checking" — [ProB-Syn]
- External functions "can be used in the GOAL predicate for model checking" (1.11.1, 2021) — [ProB-Rel]
- AsmetaV: `java -jar AsmetaV.jar <filename> OR <DIR>` runs Avalla scenario file(s) — [AsmetaV]; new "pick" command for Avalla in 25.03 — [ASMETA]
- USE scripts: commands can be read from files (`read`, `.cmd` files) — [USE]
- VDMJ supports combinatorial testing ("combinatorial test generator with coverage recording") — [VDMJ]; guideline TR-005 — [Overture manuals](https://overturetool.org/documentation/manuals.html)

### Inferences
- Failing when no witness exists: with ProB, a full `-model_check` that ends without hitting the goal is the "none exists within this finite instance" signal; probcli's exit/result semantics for "goal not found" were not documented in the pages read.

### Gaps
- Exact probcli exit code / message when the goal is not reachable: not found. Avalla syntax and failure behaviour: not found on official page.

## 4. Traces: machine-readable output, runtime, plain-text models

### Takeaway
All six languages are plain-text source (B .mch, Event-B via CamilleX/Rossi text only, VDM .vdmsl/.vdmpp, USE .use, AsmetaL .asm, SysML .sysml). Rodin's native Event-B store is XML (.bum/.buc), so text needs CamilleX or Rossi. Machine-readable traces: ProB has JSON trace format (.prob2trace) for replay and XML logs/test suites; Rossi/eventb-animate write a JSON counterexample. VDMJ, USE and ASMETA output text by default.

### Cited Findings
- probcli: "-his <FILE>" saves animation/model-checking history; "-his_option" (show_states, show_init, trace_file — the latter Prolog format); "-sptxt <FILE>" saves constants/variables in B syntax; "-logxml <LogFile>" XML log of activities/results, "-logxml_write_vars"; "-trace_replay json <FILE>" replays ProB2-UI .prob2trace JSON — [ProB-CLI]
- ProB Tcl/Tk 1.8.0 (2018): "allow to replay JSON trace files and to export to JSON trace files" — [ProB-Rel]; "the ProB2 JSON trace format is now used by default in ProB Tcl/Tk" and "the JSON format stores much more information, allow more precise replay" — release-history snippet via search; destination states in field `destState` — [arXiv 2607.21192](https://arxiv.org/pdf/2607.21192)
- `-mcm_tests … <FILE>` writes XML `<extended_test_suite>` with `<test_case>`/`<step>`/`<value>` — [ProB-TCG]
- Rossi/eventb-animate: JSON model-checking report + "JSON counterexample trace (build/counterexample.json)", replayable with `make replay`; needs Java 21+ and jq — [eventb-project-template]. Rossi `validate` outputs text, JSON or SARIF 2.1.0; `dump` writes JSON typed formula trees — [rossi](https://github.com/eventb-rossi/rossi)
- ProB runtime: core "written in SICStus Prolog" — [ProB-Main]; the Linux probcli bundle (1.16.1) ships a native probcli plus Java jars `probcliparser.jar`, `alloy2b.jar`, `TLA2B.jar`, `TLC4B.jar`, `probkodkod.jar` (researcher's observation of the downloaded ProB.linux64.tar.gz file listing, 2026-11-26), i.e. a JRE is needed for parsing.
- ProB assumes UTF-8 for machines and strings — [ProB-Syn]
- VDMJ: "command-line tool written in Java"; `java -jar vdmj-4.5.0.jar -vdmsl -i test.vdmsl`; flags `-vdmsl` (default), `-vdmpp`, `-vdmrt`, `-w`, `-annotations` — [VDMJ], [VDMJ-CLI]. QuickCheck output is plain text; non-interactive use via `script` command; no JSON mentioned — [VDMJ-QC]. Also LSP/DAP access from VS Code — [VDMJ]
- USE: Java; starts a CLI prompt (`use>`); `-nogui` launches only the text interface; one guide warns the command "will always return an error code" (exit-code unreliable) — [scribestools guide, secondary](https://scribestools.readthedocs.io/en/latest/useocl/); v7.1.0 moved to Java 21 — [USE-Rel]
- ASMETA: standalone jars: `java -jar AsmetaS.jar [-n N | -ne] <file>`, `java -jar AsmetaSMV.jar [-en -kf -ns -nc …] file.asm`, `java -jar AsmetaV.jar <file|dir>` — [AsmetaS], [AsmetaSMV], [AsmetaV]; "Some tools are provided both as eclipse plugins and standalone jars" — [ASMETA-docs]; NuSMV must be on PATH — [ASMETA-gh]
- Rodin: headless targets in Rossi template need "rodin-headless 4.0 or newer" (native/Docker/Podman) — [eventb-project-template]

### Inferences
- Only the ProB/Event-B route (via Rossi's eventb-animate, or ProB's JSON trace format) has a documented JSON counterexample today; the others would need output scraping.

### Gaps
- Whether plain `probcli` can write a JSON trace (e.g. `-his x.json` or a dedicated export flag) was not confirmed from documentation (GitHub API rate-limited; local run blocked).

## 5. Open vs closed worlds (deferred/carrier sets)

### Takeaway
B and Event-B support open (deferred/carrier) sets natively; ProB instantiates them with a configurable number of anonymous elements. VDM token types and USE's model validator object bounds play a similar role; ASMETA abstract domains exist but were not sourced.

### Cited Findings
- "-p DEFAULT_SETSIZE <nat>: size of unspecified deferred sets"; "-card <GS> <VAL>: sets the cardinality of one deferred set" — [ProB-CLI]
- `SETS S;T={e1,e2,...}` (S deferred, T enumerated) — [ProB-Syn]
- USE model validator uses a configuration that fixes bounds/objects ("The MV uses a given configuration … by fixing (a) attribute values and (b) objects") — [Gogolla slides, ECMFA 2013](https://www.slideshare.net/slideshow/ecmfa2013/23752508)

### Gaps
- VDM `token` type and ASMETA `abstract domain` semantics under QuickCheck/AsmetaSMV: not sourced in this session.

## 6. Refinement

### Takeaway
B and Event-B have refinement as a first-class language construct. Without proof, ProB offers trace-refinement checking on explored state spaces (not the gluing invariant). ASMETA has AsmetaRefProver (SMT-based). VDM, USE, SysML v2: no automatic refinement checking found.

### Cited Findings
- "ProB checks trace refinement" — every trace (ops with parameters and return values) of the refinement must be possible in the abstraction; "ProB does not check the gluing invariant"; for classical B "PRE-conditions are treated as SELECT", so refinement checking "has to be used with care for classical B machines", "well suited for EventB-style machines"; page flagged as possibly out of date — [ProB-Ref]
- CLI: "-refchk <FILE>" (traces model by default), "-ref_check <MODE> <FILE>" with modes F, FD, T, R, RD, SF, V, after "-save <FILE>" of the abstract state space — [ProB-CLI]
- "make failures refinement checking available for B models" (1.12.2, 2023); "constraint-based refinement checking" (1.4.0, 2014) — [ProB-Rel]
- Rossi resolves SEES/EXTENDS/REFINES and generates POs (.bpo/.bps) — [rossi]
- ASMETA lists AsmetaRefProver ("refinement prover") and a "Scenario refiner" — [ASMETA]

### Gaps
- Reverse direction (abstract steps must be realisable by concrete) — no source found for automatic checking in any tool.

## 7. Composition

### Takeaway
B has INCLUDES/SEES/USES/EXTENDS/PROMOTES; ASMETA has modules with import/export; CamilleX adds machine inclusion to Event-B. Unit-by-unit checking with contracts (assume/guarantee) is best supported by SAWS2/OCRA for SysML v2 (state machines only).

### Cited Findings
- B: "USES, INCLUDES, SEES, and EXTENDS take a list of machines. PROMOTES takes a list of operations. REFINES takes a machine." — [ProB-Syn]
- ASMETA: "An ASMETA module is an ASMETA model without the main rule and the initialization"; import/export clauses — [ASMETA-docs]
- CamilleX "supports direct extensions to the Event-B syntax such as machine inclusion and record structures" — [CamilleX wiki](https://wiki.event-b.org/index.php/CamilleX)
- SAWS2: OCRA "validates assumption/guarantee properties, checks contract refinements, and verifies composite contract implementations"; compositional decomposition can help scale state machine checking — [SAWS2]

### Gaps
- Event-B decomposition plug-ins (shared-event / shared-variable) and their headless use: not sourced. VDM module imports/exports: not sourced.

## 8. Ordered refusals and nondeterminism

### Cited Findings
- B: "IF P1 THEN G1 ELSIF P2 THEN G2 ... ELSE Gn END"; "SELECT P THEN G WHEN ... END"; "PRE P THEN G END"; "ANY x,... WHERE P THEN G END"; "CHOICE G OR H END"; CASE — [ProB-Syn]
- ASMETA: conditional rule (if/then/else; omitted else = skip); `choose` "selects one element from a domain that satisfies a given condition"; "The choice is non-deterministic" — [ASMETA-docs]
- VDM/USE/SysML: not sourced this session (VDM has if/elseif and `cases` in operations — background knowledge only).

### Inferences
- "check A, then B, then C, else accept" is a literal IF/ELSIF chain in B; in Event-B it becomes separate events with mutually exclusive, cumulatively negated guards (no ELSIF in Event-B actions — background knowledge, unsourced).

## 9. Non-ASCII (Chinese/Japanese) identifiers

### Takeaway
ProB's B parser explicitly accepts CJK ideographs, Hiragana and Katakana in identifiers; VDMJ accepts any Java `Character.isLetter` start character and its README names Japanese. ASMETA's documented token rules are case-based (ID_DOMAIN starts upper-case, ID_FUNCTION lower-case, ID_ENUM all upper-case) which is a problem for scripts without case. USE: not found. SysML v2: quoted "unrestricted names" allow arbitrary text.

### Cited Findings
- ProB grammar: `regular_identifier_literal = unicode_letter (unicode_letter | unicode_lambda | digit | '_')* unicode_subscripts* unicode_prime*`; `unicode_letter` includes ranges 0x3041..0x3094 (Hiragana), 0x30a1..0x30fa and 0x30fc..0x30fe (Katakana), 0x4e00..0x9fa5 (CJK Unified Ideographs), 0xac00..0xd7a3 (Hangul), 0xf900..0xfa2d; plus `quoted_identifier_literal` in backticks `` `...` `` — [BParser] lines 25-79, 101-105. Note: CJK range stops at U+9FA5 (Unicode 1.1 set); later-added ideographs U+9FA6–U+9FFF and Extension blocks are not included (researcher's reading of the ranges).
- ProB 1.9.0 (2019): "identifiers with Unicode letters and with Unicode subscripts and primes at end" — [ProB-Rel]; "Identifiers must start with letter (ASCII or Unicode)" — [ProB-Syn]
- VDMJ: "Supports international character sets in specifications (eg. Greek, Japanese or Cyrillic)" — [VDMJ]. Lexer: `startOfName(c)` returns `Character.isLetter(c) || c == '$'`; `restOfName` uses `Character.isLetterOrDigit(c) || c == '$' || c == '_' || c == '\''`; an alternative branch excludes Character types CONTROL, separators, SURROGATE, UNASSIGNED, etc. — [VDMJ-Lex] lines 1225-1269. (Java `char`-based; SURROGATE excluded ⇒ supplementary-plane characters presumably rejected — inference.)
- ASMETA lexical rules: "ID_DOMAIN: a string beginning with an upper-case letter"; "ID_FUNCTION: a string beginning with a lower-case letter, but not starting with 'r_'"; "ID_RULE: … 'r' followed by '_'"; "ID_ENUM: … upper-case letters only"; docs say nothing about Unicode — [ASMETA-docs]
- SysML v2/KerML: basic names = letter/underscore then letters/digits/underscores; unrestricted names are wrapped in single quotes and may contain spaces — from a third-party Rust parser, not the OMG text: [sysml-parser lexer](https://docs.rs/sysml-parser/0.2.0/src/sysml_parser/lexer.rs.html); spec: [KerML 1.0 Beta1](https://omg.org/spec/KerML/1.0/Beta1/PDF)

### Inferences
- In ASMETA, CJK names cannot satisfy "begins with upper-case/lower-case letter" rules, so domains/functions would at minimum need an ASCII prefix (inference; untested).
- Whether ProB's Prolog back-end, JSON traces and Rodin all round-trip CJK identifiers was not tested; Event-B via Rodin: not found.

### Gaps
- USE OCL lexer identifier rule: not found. Atelier B: not found. Rodin/Event-B identifier character set: not found.

## 10. Speed and scale

### Cited Findings
- ProB exposes state/time bounds rather than published figures: `-mc <nr>`, `--global-time-out <N>` (ms), `-p TIME_OUT`, `-p MAX_INITIALISATIONS`, `-p MAXINT/MININT`, `-scope <PRED>` — [ProB-CLI]
- ProB MCM test generation "considers all possible initialisations and constant values, so it is less suited to large parameter or constant domains"; CBC test generation "cannot detect cycles, so if an operation is infeasible, the search may run indefinitely" — [ProB-TCG]
- VDMJ QuickCheck default timeout 5000 ms per PO — [VDMJ-QC]; decisive results for ~28% of POs — [arXiv 2410.02046](https://arxiv.org/abs/2410.02046v1)
- SAWS2: compositional contract decomposition used to scale nuXmv checking — [SAWS2]

### Gaps
- No source found giving concrete checking times for small-to-medium designs for any of the six tools.

## 11. Status as of late 2026

### Cited Findings
- **ProB**: 1.16.2-beta1 (18.11.2026), 1.16.1 (27.8.2026), 1.16.0 (4.8.2026), 1.15.1 (21.12.2025), 1.15.0 (26.6.2025); licence EPL v1.0; maintained by Michael Leuschel's group, HHU Düsseldorf — [ProB-Rel], [ProB-Main]
- **Atelier B** (CLEARSY): Community Edition free, "updated every 2 years"; Professional via maintenance contract; T2-certified edition for EN 50128/50129 — [Atelier B](https://www.atelierb.eu/en/). Latest version number/date: not found.
- **Rodin**: official releases page still lists 3.8 (2023-04-03) as current — [Rodin Platform Releases](https://wiki.event-b.org/index.php/Rodin_Platform_Releases); contradicted by Rodin Workshop material: 3.9 RC on 23 Apr 2024, final ~mid-June 2024, and Rodin 3.10 described in 2025, "new versions are released yearly" — [Rodin Workshop 2024](https://eprints.soton.ac.uk/496103/1/RodinWorkshop2024_proceedings.pdf), [2025](https://eprints.soton.ac.uk/503334/1/RodinWorkshop2025_proceedings.pdf); a third-party "Rodin 3.10 platform bundle" repo updated Nov 19 2026 — [eventb-rossi org](https://github.com/eventb-rossi). CamilleX latest 2.1.1 in Rodin Bundle 3.7.0 — [CamilleX User Guide](https://wiki.event-b.org/index.php/CamilleX_User_Guide)
- **Rossi** (Event-B text toolchain): Apache-2.0, very active (all org repos updated Nov 2026), 8 stars, maintainers unnamed — [eventb-rossi org](https://github.com/eventb-rossi)
- **VDMJ**: latest release 4.7.0 marked "Latest" (14 Apr, year not shown on page; previous 4.6.0 on 23 Sep), 4.8.0-SNAPSHOT pre-release; GPL-3.0; 4,127 commits; repo of Nick Battle — [VDMJ-Rel], [VDMJ]. Overture (Eclipse IDE) latest release: not found; VDM VSCode extension guide TR-007 exists — [Overture manuals](https://overturetool.org/documentation/manuals.html)
- **USE**: v7.5.0 (02 Nov, year not shown; adds new JavaFX GUI, import statements), v7.1.0 moved to Java 21; GPL-3.0; 1,573 commits; SourceForge last file release 6.0.0 (2020-09-23), project moved to GitHub 2022-05-12 — [USE-Rel], [USE], [SourceForge](https://sourceforge.net/projects/useocl/files/). Bundled ModelValidatorPlugin-5.2.0-r1 — [USE]
- **ASMETA**: version 26.02 (Feb 26 [2026]); Eclipse bundle `eclipse_asmeta_smv_2026_03`; EPL-2.0; 2,696 commits — [ASMETA], [ASMETA-gh]
- **SysML v2**: KerML 1.0, SysML 2.0, API & Services 1.0 "formally adopted by OMG as of 30 June 2025"; specs "updated editorially in March 2026 for submission to ISO"; pilot implementation, Eclipse plugins and Jupyter kernel under EPL-2.0 — [SysML-Rel]

## 12. Tests and code from the model

### Cited Findings
- ProB: `-mcm_tests Depth MaxStates EndPredicate File` with `-mcm_cover Op`; `-cbc_tests Depth EndPredicate File` with `-cbc_cover`, `-cbc_cover_match`, `-cbc_cover_final`; XML output; only criterion is operation/event coverage; example `probcli.sh simplecounter.mch -mcm_tests 5 2000 count=MAX-1 test_results.xml -mcm_cover Increase` — [ProB-TCG]
- Atelier B Professional adds an Ada translator — [Atelier B](https://www.atelierb.eu/en/)
- VDMJ: combinatorial test generator with coverage recording, JUnit support (vdmjunit) — [VDMJ]; Overture adds code generation; "Generating C Code" doc page — [VDMJ], [Overture manuals](https://overturetool.org/documentation/manuals.html)
- ASMETA: ATGT (test generation), Asm2C++, Asm2SMT, Model advisor, Animator in toolset — [ASMETA]
- SysML v2 + BIP generates executable models (ICSOFT 2025) — [scitepress](https://www.scitepress.org/publishedPapers/2025/136457/pdf/index.html)

### Gaps
- USE test derivation (beyond filmstrip/model validator scenario generation): not found.

## ProB's other input languages, and whether it matters

### Cited Findings
- "In addition to the B language, ProB also supports" Event-B, CSP-M, TLA+ and Z; Alloy support news in 2018 — [ProB-Main]; "support for loading Alloy models" (1.8.2, 2018), "many more Alloy specifications are now supported" (1.9.0, 2019); "improved TLA+ support" (1.15.0, 2025) — [ProB-Rel]
- ProB test generation covers "B, Event-B, TLA+, or Z" models — [ProB-TCG]

### Inferences
- Relevance: ProB could load the team's existing Alloy 6 models (via alloy2b translation) to cross-check during a migration, and gives one CLI (probcli) for B, Event-B and translated Alloy. It does not fix the core complaint, since a loaded Alloy model keeps Alloy's shape; the gain comes only from rewriting in B/Event-B. Coverage of Alloy 6 temporal features (var sigs, LTL) by alloy2b: not found.
