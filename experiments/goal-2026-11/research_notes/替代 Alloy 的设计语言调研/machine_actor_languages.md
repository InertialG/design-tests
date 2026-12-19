# Machine/actor/object languages as alternatives to Alloy 6: P, Ivy, Rebeca, Stateright, XState (+ @xstate/test)

Research date: 2026-11-26. Method: official docs and GitHub repos (shallow clones read on 2026-11-26), GitHub/npm/crates.io/NuGet/PyPI registry metadata, plus a few papers. "Repo file" citations point to `blob/HEAD` of the official repo as of 2026-11-26. Nothing in this file comes from a blog unless it is marked [blog/secondary].

Short labels used below: **P** = P language (p-org), **Ivy** = IVy (kenmcmil/ivy, successor of the archived microsoft/ivy), **Rebeca** = Rebeca + RMC model checker + Afra IDE, **SR** = Stateright (Rust), **XS** = XState + @xstate/test 2.0 beta + xstate/graph.

---

## 1. Shape: is a component with state and operations written as one unit?

### Takeaway
In all five tools, operations are declared inside the component. P uses `machine` with `state`s and `on Event do`. Ivy uses `object`/`isolate` with `action`s. Rebeca uses `reactiveclass` with `statevars` and `msgsrv`. SR uses a Rust `impl Actor` or `impl Model` with `on_msg`, or with `actions` and `next_state`. XS uses `createMachine` with `context`, states and an `on: { EVENT: ... }` block. Only Ivy has operations that are callable and that return a value (`action deliver(e) returns (r:result)`). In P, Rebeca, SR (actor form) and XS, an operation is a received message or event. The "answer" (written / unauthorized / rate-limited) is either a reply message (P, Rebeca, SR) or a target state or context field (XS).

### Cited Findings
- **P.** "P is a state machine based programming language for formally modeling and specifying complex distributed systems". A system is "a collection of communicating state machines" ([P README](https://github.com/p-org/P)). Official tutorial example: the machine holds variables, states and handlers, and replies by `send` ([Tutorial/1_ClientServer/PSrc/Server.p](https://github.com/p-org/P/blob/HEAD/Tutorial/1_ClientServer/PSrc/Server.p)):
  ```
  machine BankServer
  {
    var database: Database;
    start state Init { entry (initialBalance: map[int, int]){ database = new Database((server = this, initialBalance = initialBalance)); goto WaitForWithdrawRequests; } }
    state WaitForWithdrawRequests {
      on eWithDrawReq do (wReq: tWithDrawReq) {
        ...
        if(currentBalance - wReq.amount >= 10) { ...; response = (status = WITHDRAW_SUCCESS, ...); }
        else { response = (status = WITHDRAW_ERROR, ...); }
        send wReq.source, eWithDrawResp, response;
      }
    }
  }
  ```
  Events are declared globally with typed payloads, e.g. `event eReadQuery: (accountId: int);` (same file).
- **Ivy.** State (`relation`, `function`, `individual`/`var`) and `action`s live inside `object`s. The official assume/guarantee example declares `object evens = { var number : num  after init { number := 0 }  action step = { call odds.put(number + 1) }  action put(n:num) = { number := n; }  invariant number.even }` ([Ivy language reference, "Assume/guarantee reasoning"](https://github.com/kenmcmil/ivy/blob/HEAD/doc/language.md)). Interface objects can declare actions with no body, e.g. `object intf = { action send(x:packet)  action recv(x:packet) }`, and other objects then `implement` them ([doc/examples/specification.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/specification.md)). Actions open to the environment are listed with `export` ([doc/examples/model_checking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/model_checking.md)).
- **Rebeca.** "A Rebeca model is similar to the actor model as it has reactive objects with no shared variables, asynchronous message passing with no blocking send and no explicit receive, and unbounded buffers for messages ... each rebec takes a message ... from the top of its message queue and execute the corresponding message server ... atomic execution" ([rebeca-lang.org Core Rebeca page source](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/projects/CoreRebeca.md)). Official test model ([DiningPhilosophers.rebeca](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/test/resources/org/rebecalang/compiler/propertycompiler/DiningPhilosophers.rebeca)):
  ```
  reactiveclass Philosopher(3)
  {
    knownrebecs { Fork forkL; Fork forkR; }
    statevars { boolean eating; boolean fL; boolean fR; }
    msgsrv initial() { fL = false; fR = false; eating = false; self.arrive(); }
    msgsrv arrive() { forkL.request(); }
    msgsrv permit() { if (sender == forkL) { if (!fL) { fL = true; forkR.request(); } } else { ... } }
  ```
  `(3)` is the message-queue bound, and `knownrebecs` lists the actors this one may send to. The language also has `interface`, `abstract` and `extends` keywords ([CoreRebecaLexer.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/modelcompiler/grammar/CoreRebecaLexer.g4)).
- **Stateright.** There are two styles. (a) `impl Actor`, with associated types `Msg`, `State`, `Timer`, `Random` and `Storage`, and handlers `fn on_start(&self, id, storage, o: &mut Out<Self>) -> Self::State` and `fn on_msg(&self, id, state: &mut Cow<Self::State>, src, msg, o)`, plus timeout and random handlers ([src/actor.rs](https://github.com/stateright/stateright/blob/HEAD/src/actor.rs)). (b) `impl Model for X { type State; type Action; ... }`, with an explicit `enum Action { TmRcvPrepared(R), TmCommit, ... }` ([examples/2pc.rs](https://github.com/stateright/stateright/blob/HEAD/examples/2pc.rs)). In the actor style, the actor's message enum is its operation list.
- **XState.** Machines are created with `setup({ guards, actions }).createMachine({ initial, states: { s: { on: { 'event.type': [ {guard, target, actions}, ... ] } } } })` ([stately.ai/docs/guards](https://stately.ai/docs/guards)). Data lives in `context`. xstate/graph serialises states "as JSON strings of their value and context" ([stately.ai/docs/graph](https://stately.ai/docs/graph)).

### Inferences
- In P, Rebeca and SR-actor, the event-store example's `deliver(event)` becomes an incoming message. The answer becomes an outgoing reply message carrying an enum (`WRITTEN | UNAUTHORIZED | RATE_LIMITED`), and a spec or monitor observes those replies. In Ivy, `action deliver(e:event) returns (r:outcome)` is direct, and a `specification { before/after deliver ... }` block can constrain `r`. In XS the answer is naturally a target state or a context field. Of the five, Ivy is closest to Alloy-style "operation with answer". In every tool the "step record" the team now builds by hand comes for free as the trace, because each step is a named event, message or action.
- SR's `Model` style still needs a hand-written `Action` enum. That is close to the current Alloy complaint. The `Actor` style avoids it.

### Gaps
- No official worked example of exactly an "event store with start/stop/deliver → written/unauthorized/rate-limited" exists in any of the five. The mappings above are my inference.

---

## 2. "Never" checks: how invariants are stated and checked, and whether the check is exhaustive

### Takeaway
SR and Rebeca are exhaustive explicit-state model checkers for the finite instance you write. P's default checker samples schedules (random/PCT); P's PEx mode is exhaustive for finite instances, and PVerifier is SMT-based unbounded proof that needs user-written inductive invariants. Ivy's default `ivy_check` is SMT/EPR proof of inductive invariants that the user supplies. Ivy can instead use finite model checking (`attribute method = mc`) or bounded model checking (`bmc[N]`), both automatic. XS has no model checker: `testPaths()` enumerates paths of a finite reachable graph with sampled payloads, and `propertyTest()` is random.

### Cited Findings
- **P.**
  - Specs are `spec iden observes eventsList statemachineBody`. They are monitor machines that run synchronously on observed events and `assert` invariants ([P manual: monitors](https://p-org.github.io/P/manual/monitors/)). For each test case the checker checks: no unhandled events, local assertions, no deadlocks, and spec monitors ([P manual: test cases](https://p-org.github.io/P/manual/testcases/)).
  - The default strategy is random: "Checker is using 'random' strategy", and "by default the checker explores a single schedule"; `-s` sets the number of schedules ([Using P](https://p-org.github.io/P/getstarted/usingP/)). Other strategies exist: `--sch-random` (default), `--sch-pct`, `--sch-pos`, `--sch-fairpct`, `--sch-feedback*`, `--sch-probabilistic`, and `--sch-pex` with values `random|dfs|astar`. There are also `--max-steps` and `--fail-on-maxsteps` ([PCheckerOptions.cs](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/PCommandLine/Options/PCheckerOptions.cs)).
  - **PEx**: "an exhaustive model checker for P programs that performs a systematic search to verify correctness properties for small (finite) instances". It is run as `p check --mode pex -tc tcSingleClient --timeout 60` and needs Java 17+ and Maven ([PEx docs](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pex.md)). Older symbolic backend: PSym, which "can exhaustively explore all possible executions" ([PSym docs](https://github.com/p-org/P/tree/HEAD/Docs/docs/advanced/psym)).
  - **PVerifier** (since P 3.0) does proof by induction via UCLID5 and Z3. "users must provide assumptions ... and an inductive invariant"; the backend checks the invariant is inductive and implies the spec ([PVerifier announcement](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/announcement.md)). It adds `invariant` declarations, loop invariants and function contracts ([specification.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/specification.md)).
- **Ivy.**
  - `invariant link(X,Y) & link(Z,Y) -> X = Z` declares a safety property. `ivy_check` "checks ... all the invariants and program assertions as well as the non-interference check" ([Ivy command reference](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md)).
  - The default method needs inductive invariants. Model checking instead: "we don't need to proving an auxiliary invariant, but we have to make the types finite", using `interpret client -> {0..2}` and `attribute method = mc` ([model_checking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/model_checking.md)).
  - BMC: the source accepts the method specifier `bmc[<steps>]` or `bmc[<steps>][<unroll>]` ([ivy/ivy_check.py](https://github.com/kenmcmil/ivy/blob/HEAD/ivy/ivy_check.py)).
  - The SMT checks are kept decidable (EPR) by default: `complete=epr` is the default, and `fo` "does not guarantee decidability" ([commands.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md); [Padon et al., PLDI 2016](https://ilyasergey.net/CS6213/_static/papers/ivy.pdf)).
- **Rebeca.**
  - Properties go in a separate property file: `property { define { p0s = !(phil1.fL && phil0.fL); ... } LTL { Safety: (G(p0s) && G(p1s) && G(p2s)); ... } }`. The grammar also has an `Assertion { name: expr; }` block ([DiningPhilosophers.property](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/test/resources/org/rebecalang/compiler/propertycompiler/DiningPhilosophers.property); [CoreRebecaPropertyParser.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/propertycompiler/grammar/CoreRebecaPropertyParser.g4)).
  - RMC does automata-theoretic LTL model checking. It generates C++ classes that "must be compiled to produce an executable for model checking" ([RMC page source](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/tools/RMC.md)). The search is exhaustive over a finite state space, since queues are bounded.
- **Stateright.** "Invariant checks via 'always' properties". The checkers are BFS, DFS, on-demand, and simulation (random, seeded). Each can be bounded with `target_max_depth`, `target_state_count` and `timeout`, and symmetry reduction is available ([README](https://github.com/stateright/stateright/blob/HEAD/README.md); [src/checker.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker.rs)). `assert_any_discovery` reports "model checking is incomplete" when a bound stopped the search ([src/checker.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker.rs)).
- **XState.** Oracles are `invariant` (fails when the function throws), `temporal` (`always`, `never`, `eventually`, `until`, `respond`), and per-state assertions. "Use `testPaths()` when the reachable graph is finite and you want every path through it. Use `propertyTest()` when payloads, ordering, or timing matter" ([packages/xstate-test/README.md](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)). The README also warns: "Coverage is relative to the events you supplied and the bounds you set" (same).

### Inferences
- If "no interactive proof" also excludes hand-written inductive invariants, then Ivy's default mode and PVerifier are out. That leaves Ivy `mc` / `bmc[N]`, P's PEx, Rebeca RMC and SR BFS/DFS as automatic options. Only PVerifier and Ivy give unbounded proofs, and both need invariants.

### Gaps
- No source found on whether P's PEx output includes the same `.trace.json` as the default checker.

---

## 3. "Must be able to happen": native witness or reachability checks that fail when no witness exists

### Takeaway
SR and XS have this natively. SR has `sometimes` properties, and `assert_properties` panics when no example is found. XS has `sometimes` and `reachable`, and the campaign fails if no run satisfied them. Rebeca can do it by LTL negation: check `G !goal` and treat its counterexample as the witness. Ivy can do the same with a negated invariant under `mc`/`bmc`. P has no native witness or cover construct that I could find; the idiom is to assert the negation and read the bug trace.

### Cited Findings
- **Stateright.** "Nontriviality checks via 'sometimes' properties" ([README](https://github.com/stateright/stateright/blob/HEAD/README.md)). `Property::sometimes(name, condition)`; a discovery for a `sometimes` property is classified as `Example`, while `always`/`eventually` discoveries are `Counterexample`. `assert_properties` "verifies examples exist for all `sometimes` properties and no counterexamples exist for any `always`/`eventually` properties". It panics with `Discovery for "{name}" not found.` ([src/checker.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker.rs); [src/lib.rs](https://github.com/stateright/stateright/blob/HEAD/src/lib.rs)).
- **XState.** "`sometimes` requires the predicate to hold on at least one step of at least one run ... the campaign fails when no run satisfied it". "`reachable` lists states that at least one run must enter". Both are checked when the campaign ends and fail with `TestCampaignError` ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)). xstate/graph `getShortestPaths(machine, { toState })` "filters paths to those reaching matching states" ([stately.ai/docs/graph](https://stately.ai/docs/graph)).
- **Rebeca.** The property language has only `Assertion` and `LTL` blocks ([CoreRebecaPropertyParser.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/propertycompiler/grammar/CoreRebecaPropertyParser.g4)). RMC has a `--tracegenerator` option: "Instead of model checking, some traces of the model is generated" ([RMC.java](https://github.com/rebeca-lang/org.rebecalang.rmc/blob/HEAD/src/main/java/org/rebecalang/rmc/RMC.java)).
- **P.** The manual has `hot`/`cold` states for liveness ([monitors](https://p-org.github.io/P/manual/monitors/)). I found no "witness/reachable/cover/sometimes" construct in the P docs (grep over `Docs/docs` in [p-org/P](https://github.com/p-org/P/tree/HEAD/Docs/docs)). The checker does write coverage reports (`.coverage.txt`, `.sci`, `.dgml`) ([Using P](https://p-org.github.io/P/getstarted/usingP/)).
- **Ivy.** The command reference lists no witness or cover command ([commands.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md)).

### Inferences
- With P, Ivy and Rebeca, the "assert the negation" idiom loses the distinction between a passing witness and a failing check. A wrapper must invert the verdict. SR and XS keep the distinction natively.

### Gaps
- Ivy: not found whether `bmc` reports "no counterexample within N" in a form a wrapper can tell apart from a proof.

---

## 4. Traces: machine-readable counterexample or witness from one headless command; runtime needed

### Takeaway
P writes a JSON trace per bug from one headless command (`p check -tc X`). It needs .NET 8, plus Java 17 for PEx and PObserve. Rebeca RMC writes an XML report with `<counter-example-trace>`; it needs Java 17 plus a C++ compiler. XS failures carry a structured `TestTrace` and a portable JSON `TestFixture`; it needs Node (run via vitest/jest). SR returns `Path<State, Action>` values in-process, and its Explorer serves JSON over HTTP; CLI reporting is text. You write the check as a Rust program and need the Rust toolchain. Ivy's traces are human-readable text on stdout or a binary `.a2g` file; it needs Python ≥3.10 plus Z3. Ivy has no JSON output.

### Cited Findings
- **P.**
  - On a bug, `p check` writes `ClientServer_0_0.txt` (readable), `ClientServer_0_0.trace.json`, `.dgml` and `.schedule` (for replay) ([Using P](https://p-org.github.io/P/getstarted/usingP/)). Implemented by `PCheckerLogJsonFormatter` ([source](https://github.com/p-org/P/blob/HEAD/Src/PChecker/CheckerCore/Runtime/Logging/PCheckerLogJsonFormatter.cs)).
  - Both compiler and checker target `net8.0` ([CheckerCore.csproj](https://github.com/p-org/P/blob/HEAD/Src/PChecker/CheckerCore/CheckerCore.csproj); [PCommandLine.csproj](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/PCommandLine/PCommandLine.csproj)). PEx and PObserve need Java 17+ ([pex.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pex.md); [setuppobservecli.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pobserve/setuppobservecli.md)). PVerifier needs UCLID5 (Scala/JVM build) and Z3 ([install-pverifier.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/install-pverifier.md)).
  - The two-phase-commit tutorial's PVerifier output is emoji-marked text per invariant ("✅ kondo_a1a", "❌ Failed to verify...") ([using-pverifier.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/using-pverifier.md); [twophasecommitverification.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/twophasecommitverification.md)).
- **Ivy.**
  - `trace=true` prints a counterexample trace "on standard out ... formatted so that in an emacs compilation buffer, references to source lines are active links". `out=file.a2g` writes "a binary format" viewable with `ivy replay`. `trace_dir=dir` writes one `.a2g` per failing check, "intended for tools, such as an editor integration" ([commands.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md)).
  - Package `ms-ivy` 1.8.26 has `python_requires='>=3.10'` and depends on `z3-solver` ([setup.py](https://github.com/kenmcmil/ivy/blob/HEAD/setup.py); [PyPI ms-ivy](https://pypi.org/project/ms-ivy/), upload 2026-07-02).
- **Rebeca.**
  - RMC is a Java CLI (`--source`, `--property`, `--output`, `--extension`, `--tracegenerator`, `--exporttransitionsystem` ...) built with Java release 17 ([RMC.java](https://github.com/rebeca-lang/org.rebecalang.rmc/blob/HEAD/src/main/java/org/rebecalang/rmc/RMC.java); [pom.xml](https://github.com/rebeca-lang/org.rebecalang.rmc/blob/HEAD/pom.xml)).
  - The generated C++ checker writes XML tags `<model-checking-report>`, `<counter-example-trace>`, `<state>` and `<transition>`, and the transition-system export goes to `statespace.xml` ([CoreRebecaModelCheckerCPPTemplate.vm](https://github.com/rebeca-lang/org.rebecalang.rmc/blob/HEAD/src/main/resources/vtl/corerebeca/analyzer/CoreRebecaModelCheckerCPPTemplate.vm); [AbstractModelCheckerCPPTemplate.vm](https://github.com/rebeca-lang/org.rebecalang.rmc/blob/HEAD/src/main/resources/vtl/common/AbstractModelCheckerCPPTemplate.vm)).
  - Afra IDE 3.0 needs Java 17 ([Afra page source](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/tools/Afra.md)).
- **Stateright.**
  - Examples run with `cargo run --release --example 2pc check 3`. `explore` serves a web UI on port 3000 ([README](https://github.com/stateright/stateright/blob/HEAD/README.md)). The explorer has JSON endpoints `GET /.status` and `/.states/...`, serialised with serde_json ([src/checker/explorer.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker/explorer.rs)).
  - `WriteReporter` prints text: `Done. states=…, unique=…, depth=…, sec=…`, `Discovered "name" example/counterexample`, and `Action index path: …` ([src/report.rs](https://github.com/stateright/stateright/blob/HEAD/src/report.rs)). Programmatic access is `checker.discoveries() -> HashMap<&str, Path<State, Action>>` ([src/checker.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker.rs)).
- **XState.**
  - `ModelTestFailureError.trace` is a `TestTrace` with `start`, `initialSnapshot`, `timeline`, `events`, `steps`, `finalSnapshot`, and other fields. `fixture` is a `TestFixture { formatVersion: 2; start; timeline; failedAt?; temporalFailure? ... }`. "Replay: Portable JSON fixtures". `serializeTestTrace()` and `testCoverageToJSON()` are also available ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)).
  - In xstate/graph, states are "serialized as JSON strings of their value and context" ([stately.ai/docs/graph](https://stately.ai/docs/graph)).

### Inferences
- For "one command per check → JSON trace", P (`p check -tc <test>`) is the most direct. With XS it is one vitest test per check, and the fixture is JSON. SR needs a small Rust `main` or test that serialises `Path` with serde; that is easy, but you have to write it. Rebeca gives XML. Ivy would need a converter from its text trace.

### Gaps
- I did not inspect the schema of P's `.trace.json`. The source class comment says "XML format", which looks like a stale comment.
- No source found on Ivy JSON output.

---

## 5. Open vs closed worlds: can the checker invent unnamed extra members?

### Takeaway
Ivy is the only one with Alloy-like open sets. An uninterpreted `type client` ranges over arbitrary, unbounded universes in SMT checks. Under `mc`, the type is made finite with `interpret client -> {0..2}`. PVerifier gets similar openness through `pure` functions and init conditions. In P's checker, Rebeca, SR and XS, every member is created concretely: by `new`, by `main`, by a Rust value, or by an event payload generator.

### Cited Findings
- **Ivy.** The client/server model declares `type client`, `type server`, `relation link(X:client, Y:server)` and `invariant link(X,Y) & link(Z,Y) -> X = Z` without enumerating members. For model checking "each IVy type must be interpreted as some finite set", via `interpret client -> {0..2}` ([model_checking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/model_checking.md)).
- **P (PVerifier).** "we want the proof to work for any function that satisfies those conditions. In P, we can use the new concept of 'pure' functions ... (what SMT-LIB calls functions)". `participants`, `coordinator` and `preference` are left uninterpreted ([twophasecommitverification.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/twophasecommitverification.md)). The proof is "for all executions over all possible system configurations" ([announcement.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/PVerifierLanguageExtensions/announcement.md)).
- **P (checker).** Data nondeterminism is `choose(x)`, which returns a value in `0..x-1` or an element of a collection. `$` is a nondeterministic bool ([expressions](https://github.com/p-org/P/blob/HEAD/Docs/docs/manual/expressions.md)). Tests can be parameterised: `param nClients : int;` with `nClients in [2, 3, 4]` ([test cases](https://p-org.github.io/P/manual/testcases/)).
- **Rebeca.** Rebecs are instantiated in `main` ([Afra page](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/tools/Afra.md): "The main part defines instances of reactive classes, called rebecs"). Nondeterministic choice is `?(e1, e2, ...)` ([CoreRebecaExpressionParser.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/modelcompiler/grammar/CoreRebecaExpressionParser.g4); usage `after(?(10, 20, 30))` in [TinyOSPV6-TDMA.rebeca](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/test/resources/org/rebecalang/compiler/modelcompiler/TinyOSPV6-TDMA.rebeca)).
- **Stateright.** Domains are concrete Rust ranges, e.g. `type R = usize; // represented by integers in 0..N-1` with `rms: Range<R>` ([examples/2pc.rs](https://github.com/stateright/stateright/blob/HEAD/examples/2pc.rs)). Symmetry reduction (`.symmetry()`, `Representative`) reduces interchangeable members ([src/checker.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker.rs)).
- **XState.** Payloads come from generators (fast-check arbitraries, or Zod/Effect schemas via `eventsFromSchemas()`) or from fixed samples ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)).

### Inferences
- The idiom shared by P, Rebeca, SR and XS is "N anonymous members, numbered 0..N-1, plus symmetry". That stands in for Alloy's scope, but the extra members are not invented by the checker.

### Gaps
- Not found whether Ivy `bmc[N]` leaves uninterpreted sorts unbounded (SMT picks the universe) or requires `interpret`. The source passes the isolate to `ivy_bmc.check_isolate`, but I did not find docs.

---

## 6. Refinement: checking a detailed model against an abstract one

### Takeaway
P has a native refinement test: `test t [main=M]: modExpr refines modExpr;`. SR checks refinement only against a sequential spec, through its linearizability and sequential-consistency testers. Ivy's monitor/specification mechanism is described as a way "to refine specifications into implementations": implementation objects `implement` interface actions and are checked against `specification` blocks. Rebeca and XS have no native refinement. XS's `reference` oracle and SUT comparison compare an implementation to the model step by step, which works as a test-level refinement check. No tool offers "the reverse direction" (abstract steps all realisable concretely) as a native check.

### Cited Findings
- **P.** The grammar has `RefinementTestDecl`: `TEST testName=iden [main=mainMachine] COLON modExpr REFINES modExpr SEMI` ([PParser.g4](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/CompilerCore/Parser/PParser.g4)). The module-system manual says only that `compose`, `hide` and `rename` exist and that "The description for these will be added later". It links an assume-guarantee paper for the theory ([P module system](https://p-org.github.io/P/manual/modulesystem/)).
- **Ivy.** "there are good reasons to separate a specification from the object being specified ... to construct modular proofs and to refine specifications into implementations. The Ivy language supports these goals using *monitors*" ([language.md, Monitors](https://github.com/kenmcmil/ivy/blob/HEAD/doc/language.md)). A `specification { before intf.recv { require sent(x) } }` block constrains an interface that other objects `implement` ([specification.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/specification.md)). The repo's recent commits include hardware "golden model" and `*_ref.ivy` refinement-style examples (e.g. `doc/examples/hardware/ooo_cpu_ref.ivy`; commit "ooo_cpu: golden model for the two-ALU design", 2026-09-19) ([kenmcmil/ivy commits](https://github.com/kenmcmil/ivy/commits)).
- **Stateright.** `SequentialSpec` and `LinearizabilityTester` check an actor system's history against a sequential reference object ([src/semantics.rs](https://github.com/stateright/stateright/blob/HEAD/src/semantics.rs); [README](https://github.com/stateright/stateright/blob/HEAD/README.md)).
- **XState.** Oracle "Reference implementation | `reference` | A second implementation of the same logic disagrees with the model". "SUT comparison | `sut.projectModel` ... | The SUT's observation differs from the model's projection" ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)).
- **Rebeca.** No refinement feature found in the language or tool docs ([rebeca-lang.github.io source](https://github.com/rebeca-lang/rebeca-lang.github.io)).

### Inferences
- P's `refines` is the closest native match to "every concrete step is an abstract step", stated as trace inclusion over observable events (my reading of the module-system theory; the semantics is not documented on the site).

### Gaps
- No official P docs page describes `refines` semantics: hidden events, the trace-containment direction, or whether it works under the random checker or only under exhaustive search.

---

## 7. Composition: units with promises and requirements, each checked alone

### Takeaway
Ivy is built around this. Isolates are assume-guarantee units, `isolate x = {...} with y` sets what an isolate assumes, a "non-interference" check makes splitting sound, and `ivy_to_cpp isolate=iso_l target=test` produces a randomized tester for one isolate alone. P's module system (`union`, `assert ... in`, `compose`/`hide`/`rename`) and its test drivers or abstract machines stand in for neighbours. SR and Rebeca rely on hand-written environment actors. XS composes actors (invoke/spawn) and stubs neighbours with `outcomes`.

### Cited Findings
- **Ivy.**
  - "Ivy doesn't require us to prove all at once that a program is safe. Instead, we can break the proof down into smaller proofs using the *assume/guarantee* approach" ([language.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/language.md)). `isolate left_player = { ... } with this` "creates an isolate ... whose guarantees are checked in context of the top-level isolate's specification. ... the actions of all isolates except for `left_player` and `this` are erased" ([specification.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/specification.md)).
  - `ivy_check isolate=name` checks only that isolate's guarantees. "To guarantee correctness of the program, it must be checked without the `isolate` option" ([commands.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md)).
  - Compositional testing: "We test each component rigorously against its formal specification ... much faster ... because it takes many fewer steps to stimulate a component bug through the component's interface" ([testing/intro.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/testing/intro.md)). Example: `ivy_to_cpp isolate=iso_l target=test build=true pingpong.ivy` ([testing/specification.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/testing/specification.md)).
- **P.** Primitive modules `{ bindExpr }`, `union`, `assert idenList in modExpr`. The module system "allows programmers to decompose their complex system into modules to implement and test the system compositionally", based on "assume-guarantee style compositional reasoning" ([P module system](https://p-org.github.io/P/manual/modulesystem/)). Test example: `test tcSingleClient [main=TestWithSingleClient]: assert BankBalanceIsAlwaysCorrect in (union Client, Bank, { TestWithSingleClient });`. The Using-P output lists a `tcAbstractServer` test, which uses an abstract server in place of the real one ([test cases](https://p-org.github.io/P/manual/testcases/); [Using P](https://p-org.github.io/P/getstarted/usingP/)).
- **Rebeca.** Papers on compositional analysis exist, e.g. "Magnifier: A Compositional Analysis Approach for Autonomous Traffic Control", IEEE TSE 48(8) 2022, and "A Compositional Approach for Modeling and Timing Analysis of Wireless Sensor and Actuator Networks", CRTS 2016 ([Rebeca publications](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/publications.md)). I found no language-level interface or contract construct beyond `interface`/`abstract`/`extends` keywords ([CoreRebecaLexer.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/modelcompiler/grammar/CoreRebecaLexer.g4)).
- **Stateright.** Pluggable network semantics ("lossy unordered duplicating" … "lossless ordered") ([README](https://github.com/stateright/stateright/blob/HEAD/README.md)). No assume-guarantee construct found.
- **XState.** `mode: 'executed'` runs invoked and spawned actors with "stubbed outcomes and a simulated clock". `outcomes: { pay: fc.oneof(...) }` stands in for a neighbour service ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)).

### Gaps
- No source describes how P checks that an abstract test driver is a sound stand-in for a real neighbour. It appears to be the engineer's responsibility, unless `refines` is used.

---

## 8. Ordered refusals ("check A, then B, then C, else accept") and nondeterminism

### Takeaway
All five can write ordered checks directly. P, Ivy, Rebeca and SR use imperative `if/else` inside the handler. XS uses guarded transition arrays tried in order, with the last entry unguarded as the default. All five have explicit nondeterminism: P `$`/`choose`, Ivy `*` / `if *` / non-deterministic assignment, Rebeca `?(...)`, SR multiple actions or `Random`, XS fast-check generators and outcomes.

### Cited Findings
- **XState:** "Each transition will be tested in order, and the first transition whose `guard` evaluates to `true` will be taken. ... You can specify a default transition to be taken as the last transition in the array" ([stately.ai/docs/guards](https://stately.ai/docs/guards)).
- **P:** `if/else` inside `on eWithDrawReq do` ([Server.p](https://github.com/p-org/P/blob/HEAD/Tutorial/1_ClientServer/PSrc/Server.p)). "`$` represents a nondeterministic boolean choice ... the P Checker explores the behavior of the system for both the possibilities" ([expressions.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/manual/expressions.md)).
- **Ivy:** the language reference has sections "Control" and "Non-deterministic choice", and `require` inside actions works as a guard ([language.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/language.md); `require semaphore(y)` in [model_checking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/model_checking.md)).
- **Rebeca:** nested `if/else` in `msgsrv permit()` ([DiningPhilosophers.rebeca](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/test/resources/org/rebecalang/compiler/propertycompiler/DiningPhilosophers.rebeca)). `?(…)` nondeterministic expression ([CoreRebecaExpressionParser.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/modelcompiler/grammar/CoreRebecaExpressionParser.g4)).
- **Stateright:** handlers are plain Rust, and there is an `Actor::Random` associated type and `on_random` ([src/actor.rs](https://github.com/stateright/stateright/blob/HEAD/src/actor.rs)).

### Gaps
- I did not quote Ivy's exact nondeterminism syntax from the reference text (section heading only).

---

## 9. Non-ASCII (e.g. Chinese) identifiers

### Takeaway
Yes for Stateright, because Rust identifiers follow Unicode XID and the Rust reference gives `東京` as an example. Yes at grammar level for Rebeca, whose lexer accepts any non-ASCII letter, but the C++ code-generation path is untested. No for P, whose lexer is ASCII only. No for Ivy, whose lexer is ASCII only, except quoted `"..."` symbols whose usability is unknown. XS uses JS strings and object keys for state and event names, so Chinese works there. Inference: ECMAScript also allows Unicode identifiers.

### Cited Findings
- **P:** `Iden : PLetter PLetterOrDigit* ; fragment PLetter : [a-zA-Z_] ; fragment PLetterOrDigit : [a-zA-Z0-9_] ;` ([PLexer.g4](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/CompilerCore/Parser/PLexer.g4)).
- **Ivy:** `t_PRESYMBOL: r'[_a-z0-9][_a-zA-Z0-9]*|".*?"'` and `t_VARIABLE: r'[A-Z][_a-zA-Z0-9]*...'` ([ivy/ivy_lexer.py](https://github.com/kenmcmil/ivy/blob/HEAD/ivy/ivy_lexer.py)). Capitalised names are variables, so identifier case is semantically significant.
- **Rebeca:** `IDENTIFIER: Letter LetterOrDigit*; fragment Letter: [a-zA-Z$_] | ~[\u0000-\u007F\uD800-\uDBFF] | [\uD800-\uDBFF] [\uDC00-\uDFFF]` ("covers all characters above 0x7F") ([CoreRebecaExpressionLexer.g4](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/resources/org/rebecalang/compiler/modelcompiler/grammar/CoreRebecaExpressionLexer.g4)).
- **Rust/Stateright:** "IDENTIFIER_OR_KEYWORD → ( XID_Start | _ ) XID_Continue*", examples `Москва`, `東京`. Names are restricted to ASCII in `extern crate`, `no_mangle`, and file-loaded module names ([Rust Reference: Identifiers](https://doc.rust-lang.org/reference/identifiers.html)).
- **XState:** event types and state keys are strings, e.g. `'feedback.provide'` ([stately.ai/docs/guards](https://stately.ai/docs/guards)).

### Inferences
- In Ivy, the quoted-symbol alternative `".*?"` might allow `"写入"` as a name, but I found no doc or test for it.
- Rebeca's RMC emits C++ from model names. Whether g++ accepts the resulting UTF-8 identifiers depends on the compiler version. I found no test.

### Gaps
- No Rebeca test file with non-ASCII identifiers was found.
- No ECMAScript-spec citation was fetched (the JS identifier claim is an inference).

---

## 10. Speed and scale

### Takeaway
There is little hard benchmark data. The sources give a P sample run of 0.4 s, and claim PEx scales to "billions of protocol states". SR, Rebeca and Ivy offer symmetry/partial-order or SMT-based mitigations, but I found no published timing numbers for small-to-medium designs.

### Cited Findings
- P checker on the ClientServer tutorial: "Elapsed 0.4172069 sec", 1 schedule, 97 scheduling points ([Using P](https://p-org.github.io/P/getstarted/usingP/)). Default max steps: "10,000 unfair and 100,000 fair steps" ([PCheckerOptions.cs](https://github.com/p-org/P/blob/HEAD/Src/PCompiler/PCommandLine/Options/PCheckerOptions.cs)).
- PEx: "multi-threaded, stateful search optimized to scale to billions of protocol states", with state caching and parallel execution (e.g. `--checker-args :--nproc:32`) ([pex.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pex.md)). This is a vendor claim with no benchmark.
- AWS use: teams across S3, EBS, DynamoDB, Aurora, EC2 and others use P ([P case studies](https://p-org.github.io/P/casestudies); [Brooker & Desai, "Systems Correctness Practices at AWS", CACM 2025](https://cacm.acm.org/practice/systems-correctness-practices-at-amazon-web-services)). I relied on search excerpts and did not read the full article.
- Stateright: multi-threaded (`threads(n)`), symmetry reduction, and a `bench.sh` script, but no published numbers ([README](https://github.com/stateright/stateright/blob/HEAD/README.md); [src/checker.rs](https://github.com/stateright/stateright/blob/HEAD/src/checker.rs)). A search for Stateright-vs-TLC throughput found nothing.
- XState: "When machines have dynamic context, the state space can become infinite"; `limit` caps traversal ([stately.ai/docs/graph](https://stately.ai/docs/graph)).
- Ivy: the EPR default keeps checks decidable ([commands.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/commands.md)). Finite model checking expands quantifiers (`Instantiating quantifiers (see ivy_mc.log)`) ([model_checking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/model_checking.md)).

### Gaps
- No timing data was found for Rebeca RMC, Ivy `mc`/`bmc`, or Stateright on small-to-medium models.

---

## 11. Status as of late November 2026

### Takeaway
P and XState are very active. Ivy is active but driven by one maintainer (Ken McMillan's fork; microsoft/ivy is archived). Rebeca is active and academic (Reykjavik/Mälardalen group). Stateright has had no commits since July 2025.

### Cited Findings
- **P:** MIT licence; 3,744 stars; last push 2026-11-23 and last commit 2026-11-16 ([GitHub API p-org/P](https://api.github.com/repos/p-org/P), queried 2026-11-26). Latest NuGet tool version is **3.1.0, published 2026-06-03** (3.0.4 on 2026-03-13) ([NuGet "P"](https://www.nuget.org/packages/P)). GitHub releases list only PeasyAI tags; PeasyAI v1.0.0 came out 2026-03-05. PeasyAI does "AI-powered generation of P state machines, specs, and test drivers from design documents", integrated "with Cursor and Claude Code via MCP" ([README](https://github.com/p-org/P)). AWS has built P since 2019 ([CACM 2025](https://cacm.acm.org/practice/systems-correctness-practices-at-amazon-web-services)).
- **Ivy:** kenmcmil/ivy last push 2026-11-02 (commits "Add Caches for German's Protocol", 2026-11-02; ooo_cpu golden model, 2026-09-19), 122 stars, 70 open issues. Licence: MIT text, "Copyright (c) Microsoft Corporation" ([license.txt](https://github.com/kenmcmil/ivy/blob/HEAD/license.txt)). PyPI `ms-ivy` **1.8.26, uploaded 2026-07-02** ([PyPI](https://pypi.org/project/ms-ivy/)). microsoft/ivy is archived, last push 2021-01-06 ([GitHub API](https://api.github.com/repos/microsoft/ivy)).
- **Rebeca:** compiler release **2.31 on 2026-08-25** (2.30 on 2025-12-05), GPL-2.0. RMC last push 2026-11-02 (GPL-2.0); website pushed 2026-11-24; Afra repo last push 2026-08-26 ([GitHub API rebeca-lang org](https://api.github.com/orgs/rebeca-lang/repos)). Afra 3.0 is the current IDE ([Afra page](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/tools/Afra.md)). There is also a "RebecAI" project: "multi-agent orchestration system that leverages large language models ... into verifiable Rebeca actor models ... automates model checking workflows using RMC" ([RebecAI page](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/projects/RebecAI.md)).
- **Stateright:** crate **0.31.0, 2025-07-27** (0.30.2 on 2024-06-03), MIT; last commit 2025-07-27; 1,949 stars; 11 open issues ([crates.io](https://crates.io/crates/stateright); [GitHub API](https://api.github.com/repos/stateright/stateright)). Copyright Jonathan Nadal and contributors ([README](https://github.com/stateright/stateright/blob/HEAD/README.md)).
- **XState:** MIT; 30,554 stars; last push 2026-11-25. npm `xstate` latest **5.33.4 (2026-11-07)**; `6.0.0-beta.5` (2026-11-23). `@xstate/test` latest stable is still **0.5.1 (2022-01-27)**; **2.0.0-beta.3 (2026-11-23)** is a rewrite on fast-check. `@xstate/graph` 3.0.4 (2025-05-31) ([npm registry](https://www.npmjs.com/package/@xstate/test); [GitHub API](https://api.github.com/repos/statelyai/xstate)). Maintained by Stately.

### Gaps
- I did not identify P's named maintainers beyond the README contact (Ankush Desai) and the AWS affiliation.
- I could not read Rebeca RMC's binary release date (GitHub API rate-limited).

---

## 12. Deriving tests from the model, or checking real code or logs against it

### Takeaway
All five have a route, and they differ in kind:
- **P:** PObserve checks production or test logs against P spec monitors (Java). P can also generate code (C, Java and C# backends).
- **Ivy:** specification-based randomized testing of real C++ through `ivy_to_cpp target=test`, per isolate.
- **SR:** the same Rust actors run on a real UDP network, so the model is the code.
- **XS:** model-based tests drive a real SUT, including Playwright pages, from graph paths or random sequences, with JSON fixtures for replay.
- **Rebeca:** has a trace generator, but I found no official route to test real code.

### Cited Findings
- **P / PObserve:** "PObserve is a distributed runtime monitoring framework that allows checking formal correctness specifications on systems implementation using service logs ... does not require any additional instrumentation". Users supply a log parser and P specs, and events are globally sorted and dispatched to the monitors ([pobserve.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pobserve/pobserve.md)). It has CLI and JUnit integrations ([pobservecli.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pobserve/pobservecli.md); [pobservejunit.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/pobserve/pobservejunit.md)). PObserve was built in 2023 ([CACM 2025](https://cacm.acm.org/practice/systems-correctness-practices-at-amazon-web-services), via search excerpt). There is also a P-to-C backend doc ([p2c.md](https://github.com/p-org/P/blob/HEAD/Docs/docs/advanced/p2c.md)).
- **Ivy:** `ivy_to_cpp target=test build=true trivnet.ivy` generates a test environment and executable. Per-isolate testers are made with `isolate=iso_l`, and the output shows the generated call sequence (`> right_player.hit ... > intf.ping`) ([testing/specification.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/testing/specification.md)). `target=repl` extracts runnable implementations ([networking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/networking.md)).
- **Stateright:** "systems implemented using Stateright can also be run on a real network without being reimplemented in a different language". `spawn` runs actors "transmitting JSON messages over UDP" ([README](https://github.com/stateright/stateright/blob/HEAD/README.md)).
- **XState:** "`@xstate/test` generates event sequences from that machine, sends each sequence to the machine and to your implementation, and fails when the two disagree or when a property you declared stops holding". It offers `testPaths()` (shortest/simple/cover), `propertyTest()` with shrinking, `generateTestSuite()` for offline suites, `replayTest()`, and `@xstate/test/playwright` ([@xstate/test README](https://github.com/statelyai/xstate/blob/HEAD/packages/xstate-test/README.md)). There is also an experimental standalone `createTestModel()` "for a pure specification written with TypeScript functions" with a `check(state)` invariant (same).
- **Rebeca:** `--tracegenerator` ([RMC.java](https://github.com/rebeca-lang/org.rebecalang.rmc/blob/HEAD/src/main/java/org/rebecalang/rmc/RMC.java)). Runtime-monitoring research exists (e.g. "Runtime Compositional Analysis of Track-based Traffic Control Systems", CRTS 2016) ([publications](https://github.com/rebeca-lang/rebeca-lang.github.io/blob/HEAD/publications.md)).

### Gaps
- No official Rebeca tool for testing implementation code against a model was found.

---

## Extra: data-rich state (sets, maps, relations)

### Takeaway
Ivy is relational at its core, with n-ary `relation`s and `function`s and quantified formulas, so it is closest to Alloy. P has first-class `set[T]`, `map[K,V]`, `seq[T]`, tuples, named tuples and enums. SR uses any hashable Rust data (BTreeSet, BTreeMap, Vec). XS uses arbitrary JSON-like `context`, which makes the graph infinite unless bounded. Core Rebeca has only primitive types and arrays.

### Cited Findings
- **Ivy:** `relation link(X:client, Y:server)`, `relation semaphore(X:server)`, and quantified updates such as `link(X,Y) := false` in `after init` ([model_checking.md](https://github.com/kenmcmil/ivy/blob/HEAD/doc/examples/model_checking.md)).
- **P:** `set[T]`, `map[K, V]`, `seq[T]`, tuples and named tuples, and enums; the `machine` type is the set of machine references ([P manual: data types](https://p-org.github.io/P/manual/datatypes/)).
- **Stateright:** state uses `BTreeSet<Message>` and `Vec<RmState>` "map from each RM" ([examples/2pc.rs](https://github.com/stateright/stateright/blob/HEAD/examples/2pc.rs)). State types must be `Clone + Debug + PartialEq + Hash` ([src/actor.rs](https://github.com/stateright/stateright/blob/HEAD/src/actor.rs)).
- **Rebeca:** the core type system defines `int`, `short`, `byte`, `float`, `double`, `boolean`, `char`, `string` and `void` ([CoreRebecaTypeSystem.java](https://github.com/rebeca-lang/org.rebecalang.compiler/blob/HEAD/src/main/java/org/rebecalang/compiler/utils/CoreRebecaTypeSystem.java)). Grammar search found no set, map or list types in Core Rebeca.
- **XState:** "states are serialized as JSON strings of their value and context ... When machines have dynamic context, the state space can become infinite" ([stately.ai/docs/graph](https://stately.ai/docs/graph)).

### Inferences
- Alloy relations between things map most directly onto Ivy relations. In P and SR they become `map[K, set[V]]` or nested collections. In Rebeca they need fixed-size boolean arrays, which is a poor fit.

### Gaps
- Not verified whether Rebeca's arrays can be multi-dimensional with rebec-typed elements. The array syntax was not quoted.
