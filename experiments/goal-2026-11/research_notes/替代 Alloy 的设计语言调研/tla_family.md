# TLA+ family (TLA+ with TLC/Apalache, PlusCal, Quint, FizzBee) as alternatives to Alloy 6

Research date: 2026-11-26. All release data were read from the GitHub releases API or the official repos on that day. Sources are primary unless marked. Where something could not be fetched or confirmed, it is listed under Gaps.

Housekeeping facts that affect the URLs below:
- Quint's repo is now **github.com/quint-co/quint**; the old `informalsystems/quint` API path redirects to it. The docs moved from quint-lang.org to **quint.sh** (301 redirect seen) — [Quint releases API](https://api.github.com/repos/informalsystems/quint/releases?per_page=5); [quint.sh language basics](https://quint.sh/docs/language-basics)
- Apalache's repo is **github.com/apalache-mc/apalache** — [Apalache releases](https://api.github.com/repos/apalache-mc/apalache/releases?per_page=5)

## 1. Shape: how is a component with state and operations written? Are operations declared under the component?

### Takeaway
FizzBee is the only one of the four where operations sit inside a named component: `role` works like a class, with `self.` state, `action`s and `func`s that can return values, and many instances of it. In TLA+, Quint and PlusCal the unit is a module. Operations are named actions (TLA+ `Op == ...`, Quint `action op = ...`) inside that module, joined by a `Next`/`step` disjunction that you write by hand. That is the same "global join" Alloy needs, but it lives inside the module and is one line (`any { start, stop, deliver(e) }`). PlusCal groups code under `process`, but its steps are labels, not named operations.

### Cited Findings
- **FizzBee:** "Roles are like classes in object oriented programming. They have states and actions… Roles can have state, actions, functions and even assertions like a top level spec." Minimal official example — [FizzBee: Actors/Roles](https://fizzbee.io/design/tutorials/roles/):
  ```
  Status = enum('INIT', 'DONE')
  role Node:
    action Init:
      self.status = Status.INIT
    action Done:
      self.status = Status.DONE
  action Init:
    n = Node()
  ```
- FizzBee language reference: "Roles are class-like structures representing actors, processes, or components"; the role `Init` action "acts like a constructor"; "Only `self.*` variables are part of role state"; roles call each other's functions like RPC (`response = server.process()` / `func process(): return "OK"`). Example with a value-returning function: `func get_data(key): return self.data.get(key, None)` — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)
- FizzBee roles take constructor parameters (`Node(NAME=1)`), get an auto id `self.__id__`, and can be created and deleted at run time — [FizzBee: Actors/Roles](https://fizzbee.io/design/tutorials/roles/)
- FizzBee is "a Python-like formal specification language… based on Starlark (a Python subset)". It has "No `import` statement", so one spec is one file — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)
- **Quint:** state is `var x: int` and operations are `action increment = x' = x + 1`. "Actions named init and step are special as they define the state machine." Nondeterministic choice between operations is written `action step = any { deposit, withdraw }` and parameters with `nondet amount = 1.to(100).oneOf()`. "All other definitions don't matter for the model, unless they are referred to by init or step." — [quint.sh: Language basics](https://quint.sh/docs/language-basics)
- Quint's modes are `pure def, pure val, def, val, nondet, action, temporal, run, invariant, observation`. Operations are module-level `action`s; there is no class or role construct — [quint.sh: Language basics](https://quint.sh/docs/language-basics)
- Quint grammar: `"module" <identifier> "{" ...`, with `const N: int`, `var <identifier> : <type>` — [Quint language manual](https://quint.sh/docs/lang)
- **PlusCal:** state and operations are written as an algorithm with `process (p \in Procs)`, process-local `variables`, labelled steps, `either … or`, `with (i \in S)` and `if`. Official example from the tlaplus/Examples repo, abridged — [Bakery.tla](https://raw.githubusercontent.com/tlaplus/Examples/master/specifications/Bakery-Boulangerie/Bakery.tla):
  ```
  --algorithm Bakery
  { variables num = [i \in Procs |-> 0], flag = [i \in Procs |-> FALSE];
    fair process (p \in Procs)
      variables unchecked = {}, max = 0, nxt = 1 ;
      { ncs:- while (TRUE)
              { e1: either { flag[self] := ~ flag[self] ; goto e1 }
                    or     { flag[self] := TRUE; ... } ;
  ```
  The translator turns this into plain TLA+ (`VARIABLES num, flag, pc, unchecked, …`, `Init == …`, per-process variables become functions `[self \in Procs |-> …]`). A program counter `pc` is added — same source.
- **TLA+:** a spec is a module with `VARIABLES`, `Init`, actions and `Next`. This is shown in the PlusCal translation above. Apalache's docs show the same `--init`/`--next`/`--inv` structure on the CLI — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)

### Inferences
- For "event store with start, stop, deliver(event) → written / unauthorized / rate-limited":
  - FizzBee could be `role EventStore:` with `action Start`, `action Stop` and `func deliver(event)` that returns one of the outcomes. This is the closest match to "operations declared under the component".
  - In Quint/TLA+, the outcome has to be stored in a state variable (e.g. `var lastResult`), or the action must be identified via Quint's `--mbt` `mbt::actionTaken` variable (see Q12). TLA+/Quint actions are relations, not functions with return values. So the Alloy "step record" pattern does not go away. It gets smaller: one `lastResult` variable plus a built-in action-name tracker in Quint MBT.
- A TLA+/Quint module is "the component". You can get several instances by parameterising state with a map from id to record. There is no per-instance encapsulation.

### Gaps
- I did not find an official example of an event store or similar request/response component in any of the four languages.
- The PlusCal manual PDF ([p-manual.pdf](https://lamport.azurewebsites.net/tla/p-manual.pdf)) could not be decoded in this environment. Procedure return-value semantics in PlusCal are therefore not confirmed from a source. (Background knowledge, unverified here: PlusCal procedures do not return values; results go through variables.)

## 2. "Never" checks: invariants and safety, checked automatically

### Takeaway
All four check invariants automatically, with no proofs needed. TLC is exhaustive explicit-state and also has random simulation. Apalache is bounded and symbolic (SMT/Z3). It can also check inductive invariants, which gives an unbounded result. Quint can drive Apalache (default) or TLC for `verify`, and has its own random simulator for `run`. FizzBee is exhaustive explicit-state with a simulation mode.

### Cited Findings
- TLC has a `-simulate`/`-generate` mode, a `-depth` option and multi-worker checking (`-workers`) — [TLC.java (tlaplus master)](https://raw.githubusercontent.com/tlaplus/tlaplus/master/tlatools/org.lamport.tlatools/src/tlc2/TLC.java)
- Quint docs on TLC: it "enumerates all possible states and individually checks each one of them"; "the time spent to check a model depends directly on the size of the state-space"; it "checks executions of any length". On Apalache: "This makes Apalache a **bounded** model-checker" (`--max-steps` default 10); "When something is verified using Apalache, it is always verified for a certain bound." Apalache can handle large value ranges that would be infeasible for TLC — [quint.sh: Model Checkers](https://quint.sh/docs/model-checkers)
- Apalache "is able to check state invariants, action invariants, temporal properties, trace invariants, as well as inductive invariants" — [Apalache features.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/features.md). Inductive check: `apalache-mc check --init=IndInv --inv=IndInv --length=1` — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- Apalache also has `simulate` (random symbolic runs, `--max-run`, default 100) — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- Quint: `quint run` (random simulator) and `quint verify` (Apalache default, `--backend=tlc` alternative). Since v0.34.0 (2026-11-22) there are first-class `invariant` definitions. "When no flag selects invariants, every invariant definition of the main module is checked." Both verify backends need OpenJDK — [Quint CLI manual](https://quint.sh/docs/quint); [Quint v0.34.0 release](https://github.com/quint-co/quint/releases/tag/v0.34.0)
- FizzBee: `always assertion Invariant: return counter >= 0` ("Must hold in all reachable states"). It also has `transition assertion Name(before, after)` (action properties, must be stutter-invariant), `eventually always` (liveness), and `next_states()` for ENABLED-style properties. Simulation: `./fizz -x --max_runs 1000 spec.fizz` — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md); [FizzBee VERIFICATION_GUIDE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/VERIFICATION_GUIDE.md)
- FizzBee bounds depth by config: YAML front matter `options: max_actions: 100`, per-action `max_actions`, `deadlock_detection: true` — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)

### Inferences
- "Never" checks are a strength of the whole family. They match Alloy `check … for N steps`, and with TLC they go further: they are exhaustive over all trace lengths for finite state spaces.

### Gaps
- None material.

## 3. "Must be able to happen": native witness / reachability

### Takeaway
- **FizzBee** has it natively: `exists assertion`, plus `possibly`/`exists eventually`. Since v0.5.4 these fail when no witness exists in every mode.
- **Quint** has it natively since v0.34.0 (2026-11-22): `observation` definitions, and `quint run --observation O`, which exits 1 if O is never reached. `quint verify --search-observations` uses the model checker. Before that there was `--witnesses`, now deprecated.
- **TLA+ (TLC/Apalache) and PlusCal** have no native construct. The idiom is to check the negated goal as an invariant (`~Goal`): the "counterexample" is the witness, and "no violation" means unreachable. Inverting the pass/fail sense has to be scripted.

### Cited Findings
- FizzBee: `exists assertion Reachability: return counter == 10` — "Must hold in at least one reachable state… Use cases: Reachability, possibility". The keyword list also has "`possibly` - Some path reaches a state (`exists eventually` is another spelling)" — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)
- FizzBee v0.5.4 (2026-10-01): "`exists` assertions are now verified in `--experimental_no_graph` and simulation modes. Previously they were silently reported as passed. Exhaustive no-graph runs now fail on unwitnessed `exists` assertions, and simulation prints a named warning." — [FizzBee releases](https://api.github.com/repos/fizzbee-io/fizzbee/releases?per_page=5). Note the earlier silent-pass bug.
- Quint v0.34.0: adds `invariant` and `observation` definitions, `--observation`, `--no-invariant`, `--search-observations`, and deprecates `--witnesses` — [Quint v0.34.0](https://github.com/quint-co/quint/releases/tag/v0.34.0)
- Quint CLI semantics:
  - "The run stops at the first trace that reaches an --observation, and that trace is reported with the status observed. When no --observation is reached, the run fails with exit code 1."
  - "When an observation definition is never reached, a warning is printed, and the exit code stays 0" (when not named by flag).
  - "A violated invariant takes precedence over a reached --observation."
  - `--search-observations`: "once the invariants hold, search for each observation definition of the main module, with up to one more model checker run per observation"

  Source: [Quint CLI manual](https://quint.sh/docs/quint)
- Apalache features list invariants, action invariants, trace invariants, temporal properties and inductive invariants. It has no reachability or witness command — [Apalache features.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/features.md)

### Inferences
- For TLC/Apalache the negated-invariant idiom works, but each "must happen" needs its own run with inverted exit-code handling. Quint's `--observation` and FizzBee's `exists` remove that wrapper.
- Quint `quint run --observation` is random simulation. Failing to find a witness there is not proof that none exists. `quint verify --search-observations` is bounded by `--max-steps` under Apalache.

### Gaps
- I did not find a TLC-specific reachability or witness feature in the v1.8.0 release notes. The notes do add `POSTCONDITION` support, whose exact use for witnesses is not documented in what I read.

## 4. Machine-readable traces, headless CLI, runtime

### Takeaway
- **TLC** writes counterexamples as JSON with `-dumpTrace json file`.
- **Apalache** writes `counterexample.json` (ITF format) next to a `.tla` counterexample.
- **Quint** writes ITF JSON (`--out-itf`) from both the simulator and verify, one command per check.
- **FizzBee** writes Graphviz `graph.dot` and HTML. I found no documented JSON trace export.
- Runtimes: TLC needs Java 11+. Apalache needs a JVM, and Java 21+ as of v0.62.1. Quint is a Node CLI with a Rust evaluator for the simulator, and verify needs OpenJDK. FizzBee ships prebuilt binaries for macOS/Linux and a Docker image. Its model checker is Go with a Python/ANTLR parser.

### Cited Findings
- TLC `-dumpTrace format file`: "in case of a property violation, formats the TLA+ error trace… The formats are "json", "tlc", "tla"… All but "json" and "tlc" require the CommunityModules". It can be given several times. TLC's `-dump` state dump also supports "tlc" and "json" — [TLC.java](https://raw.githubusercontent.com/tlaplus/tlaplus/master/tlatools/org.lamport.tlatools/src/tlc2/TLC.java)
- "The TLA⁺ tools require Java 11+ to run." — [tlaplus README](https://raw.githubusercontent.com/tlaplus/tlaplus/master/README.md)
- Apalache violation message: "Check the counterexample in: counterexample.tla, MC.out, counterexample.json" — [Apalache invariants.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/principles/invariants.md). `--output-traces` saves an example trace per symbolic run. JVM options go through `JVM_ARGS`, and a Docker image exists — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- Quint v0.33.0: "Upgrades the default Apalache version to 0.62.1, which requires Java 21 or newer." — [Quint releases](https://api.github.com/repos/informalsystems/quint/releases?per_page=5)
- Quint `run`: "When the parameter --out-itf is supplied, the traces are written in the Informal Trace Format… can be conveniently displayed with the ITF Trace Viewer, or just with jq". On parse failure the output file holds `{"stage":"running","errors":[...]}`. `quint verify --out-itf` is Apalache-only. Both verify backends "require a compatible installation of OpenJDK". There is a `--backend` option with a `rust` choice for the simulator — [Quint CLI manual](https://quint.sh/docs/quint)
- Quint v0.33.1 notes that it "uses Rust evaluator v0.7.1 so it runs on older Linux systems with GLIBC before 2.39". Install issues are reported for pnpm, so it is distributed as an npm package — [Quint releases](https://api.github.com/repos/informalsystems/quint/releases?per_page=5)
- FizzBee simulation: "Output goes to: path/to/out/run_<timestamp>/graph.dot". The guide extracts the trace with `grep -o 'label="[^"]*"'` on the .dot file. Guided replay: `./fizz --trace "Role#0.Action\n…"` or `--trace-file` — [FizzBee VERIFICATION_GUIDE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/VERIFICATION_GUIDE.md)
- FizzBee v0.5.4: failing traces "print the trace, error graph, and HTML". There is an official Docker image `ghcr.io/fizzbee-io/fizzbee` — [FizzBee releases](https://api.github.com/repos/fizzbee-io/fizzbee/releases?per_page=5)
- FizzBee install: brew or prebuilt binaries (`./fizz path_to_spec.fizz`). Building from source needs Bazel and g++ (protobuf). A macOS quarantine note mentions a bundled `python3` — [FizzBee README](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/README.md)
- A web search found no FizzBee JSON trace documentation (search result summary, not a primary source) — [fizzbee.io/testing](https://fizzbee.io/testing/)

### Inferences
- For a pipeline where an agent runs one command per check and renders the trace, Quint (ITF JSON, exit codes for invariants and observations) is the best fit in this family. TLC with `-dumpTrace json` comes second. FizzBee would need parsing of `.dot` output or its internal formats.

### Gaps
- FizzBee's on-disk machine-readable trace format, beyond `.dot`/HTML, is not documented in the sources I read. The repo uses protobuf internally (README), but no public trace schema was found.
- I did not verify the exact JSON schema of TLC's `-dumpTrace json` output.

## 5. Open vs closed worlds

### Takeaway
None of the four has Alloy's "checker invents unnamed extra atoms up to a scope". Every value set must be finite and given: TLC via a `.cfg` or model values, Apalache via `ConstInit`/`.cfg`, Quint via `const` plus instance or `pure val`, FizzBee via constants or `--preinit-hook`. The closest substitutes:
- Apalache's `ConstInit`, which lets constants range over a set (e.g. `BIRTH_YEAR \in 0..99`), so the solver picks them.
- Uninterpreted types (Quint `type MY_TYPE` with no constructors; Apalache maps strings to unique uninterpreted constants).
- FizzBee's symmetry domains (`symmetry.nominal(name="id", limit=5)`, `symmetric_values`), which give interchangeable anonymous values up to a limit.

### Cited Findings
- Apalache: "`CONSTANTS C1, C2` … Either define a `ConstInit` operator to initialize the constants, use a `.cfg` file, or declare operators instead of constants". "A string is always mapped to a unique uninterpreted constant" — [Apalache features.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/features.md)
- Apalache `--cinit=ConstInit` with `ConstInit == BIRTH_YEAR \in 0..99 /\ LICENSE_AGE \in 10..99`: "Apalache finds a safety violation, e.g., for BIRTH_YEAR=89 and LICENSE_AGE=10" — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- Apalache config is now strict JSON (`.apalache.json`); "legacy `.cfg` filenames are rejected" for the Apalache config file — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- Quint: "A type identifier can also introduce an uninterpreted type by defining a type without any constructors for values of that type: `type MY_TYPE`". Constants are `const Proc: Set[str]` and get bound through `import M(Proc = …)` — [Quint language manual](https://quint.sh/docs/lang)
- Quint/TLC: "it is not possible to pick a number from the set of all integers, as that is infinite" — [quint.sh: Model Checkers](https://quint.sh/docs/model-checkers)
- FizzBee symmetry: `symmetric_values()`, and the Symmetry Module API with nominal, ordinal, interval and rotational domains. `segments()` allows allocating a *new* ordinal value between existing ones. Override from the CLI: `--preinit-hook 'IDS = symmetry.nominal(name="id", limit=5)'` — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md); [FizzBee VERIFICATION_GUIDE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/VERIFICATION_GUIDE.md)
- Macedo and Cunha (2016), comparing Alloy and TLA+: TLA+ focuses on temporal properties, while Alloy handles structural properties better. "both have limitations in the specification and analysis of systems rich in both static and dynamic properties." — [arXiv:1603.03599, "Alloy meets TLA+: An exploratory study"](https://arxiv.org/abs/1603.03599)

### Inferences
- FizzBee's nominal symmetry domain with a `limit` is the closest operational match to "N anonymous atoms of a non-abstract sig". Values are still bounded by an explicit limit, as in an Alloy scope.
- In TLC, model values (declared in the `.cfg`) play the role of named atoms. Using them requires a separate config, which is a "less direct than Alloy" point.

### Gaps
- I did not fetch TLC's documentation on model values and `.cfg` syntax in this session. The claim that TLC needs a `.cfg` is from background knowledge plus Apalache's note about `.cfg` files.
- How Quint's simulator treats values of an uninterpreted type was not confirmed.

## 6. Refinement

### Takeaway
- **TLA+:** forward refinement (every concrete step is an abstract step, or a stutter) is native. You `INSTANCE` the abstract module `WITH` a refinement mapping and check `Abstract!Spec` as a TLC `PROPERTY`. The reverse direction (every abstract behaviour is reachable through the concrete one) is not native in any of the four. It has to be done by idiom, e.g. per-scenario witnesses or observations, or by checking refinement both ways with an inverse mapping.
- **Quint:** "We do not allow for parameterized instances. They are only needed for reasoning about variable hiding and refinement proofs. In this case, you would be better off with TLA+".
- **FizzBee:** no refinement construct found.

### Cited Findings
- Original TLC paper: TLC "can also be used to check step-simulation under a refinement mapping", which requires checking every implementation step is an allowed specification step after substitution — [Yu, Manolios, Lamport, TLC paper (CHARME 1999)](https://rd.springer.com/content/pdf/10.1007/3-540-48153-2_6.pdf) (from search-result summary; PDF not opened)
- Practitioner description (secondary, blog): `INSTANCE … WITH` is the refinement mapping, and you "add AbstractQueue!Spec as a temporal property" in the TLC model — [sunhick blog, TLA+ intermediate](https://sunhick.github.io/posts/tla-plus-intermediate/) (blog); a mailing-list example of a refinement check passing and failing — [tlaplus Google Group thread](https://groups.google.com/g/tlaplus/c/UiHcxsP2n1g/m/4PRaOhx0BQAJ) (forum)
- TLC v1.7.2 fixed "a name clash between a refined spec's variable and an instantiated operator", which shows refinement via INSTANCE is a maintained use case — [tlaplus releases](https://api.github.com/repos/tlaplus/tlaplus/releases?per_page=5)
- Quint: "We do not allow for parameterized instances. They are only needed for reasoning about variable hiding and refinement proofs. In this case, you would be better off with TLA+ and TLAPS." — [Quint language manual](https://quint.sh/docs/lang)
- Apalache checks temporal properties (`--temporal`) and trace invariants — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- The FizzBee reference mentions "composition specs" (`next_states()` is "Not available in composition specs"). I found no refinement keyword in the language reference — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)

### Inferences
- Quint can probably express non-parameterised refinement by importing the abstract module and writing a step-simulation action invariant by hand. That is an idiom, not a documented feature.
- For "every abstract behaviour reachable via concrete" none has a native check. With Quint you could write one `observation` per abstract scenario; with FizzBee, one `exists` assertion per scenario.

### Gaps
- Whether Apalache can check `Abstract!Spec` refinement properties: Apalache supports `INSTANCE`, but I did not confirm refinement with stuttering from Apalache docs.
- The semantics of FizzBee's "composition specs" were not found. The term appears only in passing.

## 7. Composition: units with promises and requirements, checked alone

### Takeaway
None of the four tools has native assume-guarantee checking. TLA+ and Quint offer module instantiation and parameterisation (constants, `INSTANCE`/`import … as`). FizzBee has roles in one file and no `import`. Splitting a design into units each checked alone has to be done by convention: check each module with an environment action that encodes the other side's promises.

### Cited Findings
- Quint module instances: `import Voting(Value = Set(0, 1)) as V` "copies all definitions of Voting into a new namespace V"; names are accessed via `V::Value`. Parameterised instances are not allowed (see Q6) — [Quint language manual](https://quint.sh/docs/lang)
- Quint imports: definitions imported unqualified (`import P.*`) are collected for invariants and observations; qualified imports (`import P as p`) are not — [Quint CLI manual](https://quint.sh/docs/quint)
- FizzBee: "No `import` statement and no arbitrary Python imports". Roles "just provide a way to organize the code" — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md); [FizzBee: Actors/Roles](https://fizzbee.io/design/tutorials/roles/)
- FizzBee has `@assume` for assumptions scoped to a single assertion ("Assumptions for One Assertion"), which is a fairness/assumption device and not inter-unit contracts — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)
- TLC v1.8.0 (prerelease, 2026-11-19) adds "Support for multiple TLA+ modules in one .tla file (prototype)" — [tlaplus releases](https://api.github.com/repos/tlaplus/tlaplus/releases?per_page=5)

### Gaps
- I did not find tool documentation for assume-guarantee (Abadi–Lamport style `-+->`) checking in TLC or Apalache.

## 8. Ordered refusals and nondeterminism

### Takeaway
All four have direct `if / else` plus explicit nondeterminism, so "check A, then B, then C, else accept" can be written directly in each.

### Cited Findings
- FizzBee: "If-Elif-Else" control flow; `require` (disables the action if false) versus `if … return` (the action executes but does nothing); `oneof` for nondeterministic branch or value choice ("`any` is deprecated alias"); if no element matches, the action is disabled — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)
- Quint: `any { … }` for a choice of actions and `nondet x = S.oneOf()` for values — [quint.sh: Language basics](https://quint.sh/docs/language-basics). Since v0.33.0 "`if`-`else` works with temporal formulas" (if-else in expressions and actions predates this) — [Quint releases](https://api.github.com/repos/informalsystems/quint/releases?per_page=5)
- Quint warns that assignments are unordered: `all { x' = 1, y' = x }` sets y to the *old* x. Each variable must be assigned exactly once per transition, and the tool reports missing or duplicate assignments — [quint.sh: Language basics](https://quint.sh/docs/language-basics)
- PlusCal: `if (…) { … }`, `either { … } or { … }`, `with (i \in S) { … }` (see the Bakery example) — [Bakery.tla](https://raw.githubusercontent.com/tlaplus/Examples/master/specifications/Bakery-Boulangerie/Bakery.tla)
- TLA+: `IF … THEN … ELSE`, `CASE`, `\E x \in S :` (not fetched; standard language). See gaps.

### Inferences
- In Quint and TLA+, "refusal" outcomes must be written to a state variable (e.g. `result' = "unauthorized"`), and every other variable must be explicitly unchanged (`x' = x` / `UNCHANGED`). That is boilerplate Alloy 6 also has (frame conditions).

### Gaps
- I did not fetch the TLA+ language reference for `IF/CASE` in this session (background knowledge).

## 9. Non-ASCII (Chinese) identifiers

### Takeaway
TLA+ (SANY grammar) and Quint identifiers are ASCII-only. Chinese can only go inside strings. FizzBee's lexer accepts CJK letters in identifiers.

### Cited Findings
- SANY (TLA+ parser, also used by Apalache): `< #LETTER: ["a"-"z", "A"-"Z"] >`, `< #DIGIT: ["0"-"9"] >`. The only non-ASCII tokens near this rule are the number sets `ℕ ℤ ℝ` — [tla+.jj grammar, tlaplus master](https://raw.githubusercontent.com/tlaplus/tlaplus/master/tlatools/org.lamport.tlatools/javacc/tla%2B.jj). Apalache uses SANY — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md)
- Quint: "Identifiers are defined exactly as in TLA+: identifier ::= <string matching regex [a-zA-Z_]([a-zA-Z0-9_])*>" — [Quint language manual](https://quint.sh/docs/lang)
- FizzBee lexer: `NAME: ID_START ID_CONTINUE*`. `ID_START` (Python-style Unicode letter ranges) includes `[㐀-䶵]` and `[一-龻]` (CJK) — [FizzLexer.g4](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/parser/FizzLexer.g4)

### Inferences
- PlusCal is translated to TLA+ and parsed by SANY, so it is ASCII-only too.
- FizzBee: the grammar accepts Chinese names, but I found no test showing the Go model checker, the trace or HTML output, or MBT adapters handling them end to end.

### Gaps
- No FizzBee test or issue confirming CJK identifiers end-to-end.

## 10. Speed and scale

### Takeaway
I found no primary benchmark figures for small-to-medium designs in any of the four tools. Qualitative statements from the sources:
- TLC time grows with the size of the state space.
- Apalache handles large value ranges but is bounded, and "some complex expressions might cause big slowdowns".
- Quint's Rust simulator backend got 2026 speedups: iterating without building sets, short-circuit `exists`/`forall`.
- FizzBee docs advise simulation first, as it is "cheap, often finds violations in seconds".

### Cited Findings
- On TLC, "the time spent to check a model depends directly on the size of the state-space". On Apalache, "some complex expressions might cause big slowdowns", "Temporal properties have partial support", and it can handle large value ranges infeasible for TLC — [quint.sh: Model Checkers](https://quint.sh/docs/model-checkers)
- Quint v0.34.0: "Rust backend iterates intervals and sets without building them, so `exists` and `forall` stop at the first match"; the Rust backend supports integers beyond 64 bits — [Quint v0.34.0](https://github.com/quint-co/quint/releases/tag/v0.34.0)
- Apalache v0.62.2 fixed "exponential backtracking when parsing nested type annotations, which could exhaust the JVM heap". v0.62.4 raised JSON limits from 20MB to 1GB "to fix Quint errors" — [Apalache releases](https://api.github.com/repos/apalache-mc/apalache/releases?per_page=5)
- TLC v1.8.0 simulation reports the number of traces and trace-length statistics, and adds `TLCGet("generated")`. v1.7.4 fixed a liveness unsoundness with multiple workers — [tlaplus releases](https://api.github.com/repos/tlaplus/tlaplus/releases?per_page=5)
- FizzBee: run "simulation first (cheap, often finds violations in seconds)". It has symmetry reduction and a dedicated Performance Guide on reducing state space — [FizzBee VERIFICATION_GUIDE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/VERIFICATION_GUIDE.md); [FizzBee PERFORMANCE_GUIDE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/PERFORMANCE_GUIDE.md)

### Gaps
- No sourced states/second or timing numbers were found for TLC, Apalache, Quint or FizzBee. A web search for TLC throughput returned none. Two papers that might hold numbers (arXiv:2211.07216 "TLA+ Trifecta"; arXiv:1603.03599) could not be text-extracted here.

## 11. Status as of late 2026

### Takeaway
All four are active. TLA+ tools are under the TLA+ Foundation (Linux Foundation), MIT licence, with v1.8.0 prereleased 2026-11-19. The last stable release, v1.7.4, dates from 2024. Apalache is Apache-2.0, at v0.63.0 (2026-11-10), releasing monthly. Quint is Apache-2.0, now under the `quint-co` GitHub org, at v0.34.0 (2026-11-22), releasing monthly. FizzBee is Apache-2.0, at v0.5.4 (2026-10-01), and the repo was pushed 2026-11-25.

### Cited Findings
- **TLA+ tools (tla2tools, TLC, SANY, PlusCal translator):**
  - Releases: v1.8.0 "The Clarke release", prerelease 2026-11-19; a "rolling" build 2026-10-23; latest stable v1.7.4, 2024-08-05.
  - v1.8.0 adds a REPL (prototype), multiple modules per file (prototype), `ALIAS` and `POSTCONDITION` support, and simulation improvements.
  - "The TLA+ Toolbox is no longer actively maintained" (use VS Code or the CLI).

  Source: [tlaplus releases](https://api.github.com/repos/tlaplus/tlaplus/releases?per_page=5)
- "Its development is managed by the TLA⁺ Foundation"; "Copyright © 2023 Linux Foundation, Licensed under the MIT License"; "The TLA⁺ tools require Java 11+" — [tlaplus README](https://raw.githubusercontent.com/tlaplus/tlaplus/master/README.md)
- **Apalache:** v0.63.0 (2026-11-10), v0.62.4 (2026-10-12), v0.62.3 (2026-10-01), v0.62.2 (2026-08-26), v0.62.1 (2026-08-19). v0.62.1 added a JSON-RPC `loadSpec` that accepts Quint JSON IR — [Apalache releases](https://api.github.com/repos/apalache-mc/apalache/releases?per_page=5). Licence Apache 2.0; README credits Igor Konnov — [Apalache README/LICENSE](https://raw.githubusercontent.com/apalache-mc/apalache/main/README.md)
- **Quint:** v0.34.0 (2026-11-22), v0.33.1 (2026-10-28), v0.33.0 (2026-09-28) — [Quint releases](https://api.github.com/repos/informalsystems/quint/releases?per_page=5). Repo owner `quint-co`, about 2,200 stars, last push 2026-11-23, 260 open issues (GitHub API, 2026-11-26). Licence Apache 2.0 — [Quint LICENSE](https://raw.githubusercontent.com/quint-co/quint/main/LICENSE). The quint.sh footer lists "Informal Systems" under COMPANY, and there is a commercial "Quint Studio" — [quint.sh](https://quint.sh/docs/language-basics)
- **FizzBee:** v0.5.4 (2026-10-01), v0.5.3 (2026-08-24), v0.5.2/0.5.1/0.5.0 (May 2026) — [FizzBee releases](https://api.github.com/repos/fizzbee-io/fizzbee/releases?per_page=5). Apache-2.0, about 384 stars, last push 2026-11-25, 49 open issues (GitHub API, 2026-11-26) — [FizzBee repo](https://github.com/fizzbee-io/fizzbee). The README ships "AI Coding Assistant Skills" for Claude Code, Cursor and Gemini CLI — [FizzBee README](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/README.md)

### Inferences
- FizzBee is pre-1.0 and visibly smaller. Its release notes record a silent-pass bug for `exists` assertions in some modes, fixed in v0.5.4, which is a maturity signal. Quint's language is still changing: observations were added and `--witnesses` deprecated within the last week.

### Gaps
- Who funds or maintains FizzBee was not confirmed from a primary source beyond the GitHub org. Apalache's current maintainer list was not confirmed beyond the README credit.

## 12. Deriving tests for real code

### Takeaway
- **TLA+:** published trace validation (instrument the code, log, check the log against the spec with TLC) from Inria/Microsoft Research (SEFM 2024).
- **Quint:** documents MBT (generate ITF traces, replay them in a test driver) and trace validation. The `--mbt` flag records which action was taken each step, and Quint Connect (Dec 2025) is a Rust MBT library.
- **FizzBee:** a separately released MBT tool. You implement an Adapter that maps model actions to code, with a Go quick start, white-box state assertions, and a Rust plugin server. It also has guided trace replay (`--trace`).

### Cited Findings
- Cirstea, Kuppe, Loillier, Merz, "Validating Traces of Distributed Programs Against TLA+ Specifications". Per the search-result summary: an API for instrumenting Java programs to record traces, TLA+ operators relating traces to specs, and checking via TLC as constrained model checking. Discrepancies were found in every case studied. Published in LNCS SEFM 2024 — [arXiv:2404.16075](https://arxiv.org/abs/2404.16075v2)
- Follow-up (secondary summary): an OOPSLA 2025 paper on TraceLink automates the setup code for TLA+ trace validation for PGo — [TraceLink OOPSLA'25](https://www.cs.ubc.ca/~bestchai/papers/oopsla25-trace-link.pdf)
- A 2026 arXiv paper applies TLA+ trace checking to monitoring multitenant Kubernetes clusters (title only, from search) — [arXiv:2609.34881](https://arxiv.org/pdf/2609.34881)
- Quint MBT: "Produce a bunch of traces… A trace is just a JSON file with all the data you need. You then write a test driver to call the respective functions…" Trace validation: "you use the data from your production… ask Quint: is this sequence of transitions/states possible in my model?" Also: "In December 2025, we launched Quint Connect, a library for Model-Based Testing in Rust." Note: "We plan on writing a full page on trace validation in the near future." — [quint.sh: Model-based Testing](https://quint.sh/docs/model-based-testing)
- Quint `--mbt`: "the Quint simulator will keep track of two additional variables… `mbt::actionTaken`: The first action executed by the simulator on each step" (the second is the nondet picks) — [Quint CLI manual](https://quint.sh/docs/quint)
- FizzBee MBT (from search-result summary of fizzbee.io/testing pages): the MBT tool is released separately from the model checker, action mapping is done by implementing an Adapter interface, and Go is the first covered language. There are "White box testing - State assertion" tutorials and an npm package `@fizzbee/mbt` — [fizzbee.io/testing](https://fizzbee.io/testing/); [White box testing](https://fizzbee.io/testing/tutorials/white-box-testing-state-assertion/). v0.5.4: "The Rust plugin server now uses a per-process socket path" — [FizzBee releases](https://api.github.com/repos/fizzbee-io/fizzbee/releases?per_page=5). Show HN (forum): "FizzBee – Formal Model based autonomous testing" — [HN](https://hn.svelte.dev/item/45503780)
- FizzBee guided traces: `./fizz --trace "Employee#0.ToggleScheduleSlot …"`, `--trace-file`, `--trace-extend N`. An incomplete trace warns "Trace execution incomplete. Expected 8 links, executed 7 links." This is a building block for replaying logged action sequences against the model — [FizzBee VERIFICATION_GUIDE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/VERIFICATION_GUIDE.md)
- Older Informal Systems tool `modelator` (Rust, JSON traces from TLA+/Apalache) existed (docs.rs 0.4.x) — [modelator](https://docs.rs/crate/modelator/0.4.2/source/src/artifact/json_trace.rs)

### Inferences
- Quint's MBT story (ITF JSON plus action names via `--mbt`) maps best onto the team's "step record". The model's action name and nondet picks come out per step without hand-made bookkeeping, though the outcome (written / unauthorized / …) still has to be a state variable.

### Gaps
- FizzBee MBT details (Java/Rust status, conformance checking of production logs) were only seen through search snippets. The fizzbee.io testing pages were truncated when fetched.

## Things notably LESS direct than Alloy (across the family)

### Takeaway
Losses relative to Alloy:
- No relational join or transitive closure as first-class operators; you use functions, maps and sets.
- No open-world atom generation; every universe is enumerated or bounded explicitly.
- Separate config files (TLC `.cfg`, Apalache `.apalache.json`) for TLA+.
- ASCII-only identifiers (TLA+, Quint, PlusCal).
- No native witness check for TLA+ (negated-invariant idiom).
- Frame conditions (`UNCHANGED`, or Quint's assign-every-variable rule) are still needed.
- Weaker structural reasoning, as Macedo and Cunha note.

Gains:
- Explicit-state exhaustive checking of unbounded-length traces (TLC).
- Named actions in one place (`step = any {…}`).
- Native witnesses (Quint observations, FizzBee `exists`).
- JSON or ITF traces.
- Mature MBT and trace-validation stories.
- Component-as-class in FizzBee.

### Cited Findings
- Alloy handles structural properties better; TLA+ focuses on temporal; both have limits for systems rich in static and dynamic properties — [Macedo & Cunha 2016, arXiv:1603.03599](https://arxiv.org/abs/1603.03599)
- Quint: no recursion (use folds); assignments only as `<var>' = <expr>`, each variable exactly once per transition — [quint.sh: Language basics](https://quint.sh/docs/language-basics)
- Apalache config must be strict JSON, and constants need `ConstInit` or `.cfg` — [Apalache running.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/running.md); [Apalache features.md](https://raw.githubusercontent.com/apalache-mc/apalache/main/docs/src/apalache/features.md)
- FizzBee: single file with no `import`; function-call syntax limits (calls cannot appear inside conditionals or arithmetic, so they must be extracted to a variable first) — [FizzBee LANGUAGE_REFERENCE.md](https://raw.githubusercontent.com/fizzbee-io/fizzbee/main/examples/references/LANGUAGE_REFERENCE.md)

### Inferences
- Against the team's complaint (operations not declarable under the component):
  - FizzBee solves it directly (roles with actions and returning functions), at the cost of maturity, trace format and modularity (no imports).
  - Quint improves it partly: the action list is one `any {}` line, the "step record" comes out free in `--mbt` traces, and `observation` gives native "must happen". The module, not a class, remains the component.
  - Raw TLA+ and PlusCal are no better than Alloy on this point.

### Gaps
- No head-to-head study comparing these four on agent-written models was found.
