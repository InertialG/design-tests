# Plan: the architecture model

Read this when a design model exists and an implementation is to be planned, or when an existing implementation is to be checked against a design.

The architecture model is the plan of the implementation, written in the code's names, and it stays in force afterwards: it is what the code is checked against. It replaces the prose contract. Anything a later check should compare must be named here.

It is one Alloy file, run appended to the design model, so it can use the design's things directly.


Before writing it, read `提议.md` beside the design model if there is one. An entry marked 待答 is a previous agent's reading that the human has not agreed to: honour it as the model does, do not add to it, and keep it in the notice until it is answered.

## What it contains

0. **Components, before anything else.** An architecture is first a handful of parts and what may depend on what; methods come after. Write this layer first and take it apart from there:
   - `abstract sig 组件 { 可依赖: set 组件 }` with one `one sig` per component, each with a comment saying in one sentence what it is responsible for;
   - `fun 归属: 方法 -> 组件 { … }`: every method belongs to exactly one component (tables likewise, if more than one component could hold them);
   - `fact 组件之间 { 可依赖 = … }`: the dependencies you intend. This is a decision, not a summary of the calls: the call relation further down is checked against it;
   - `abstract sig 外部 {}` with one atom per kind of user or outside system, and `fun 用: 外部 -> 组件`;
   - three assertions, each with its `check`: every method has one component; no call crosses components except along a declared dependency (`all m: 方法, n: m.调 | 归属[m] = 归属[n] or 归属[n] in 归属[m].可依赖`); the dependencies have no cycle.
   Where the design model is split into units (`layers.md`), the components start from those units and keep their boundaries: what the units promise each other needs a place here.
   Component names share one namespace with the design model (the two files are run as one), so a component may not be called what a design thing or action is called.
   A dependency that is declared and never used, and a call the declaration does not allow, are both findings. So is a component whose picture needs more than about a dozen boxes (its methods, the entries that reach it, the components it touches): if it can only be explained with everything on one page, it is probably two components, and the place to fix that is the design of the architecture, not the size of the picture.
1. **Structure**, as closed lists in the code's exact names:
   - entries: one atom per way in. For an HTTP service, one per route, named `METHOD_path` with every non-alphanumeric run in the path replaced by `_` (`POST_events`, `GET_docs_oauth2_redirect`). For a library, one per public function or method, named as in the code (`open_account`, `deposit`). Plus the entries that are neither (start, stop, the clock);
   - the columns of each table, the keys of each answer;
   - answers: for HTTP, status codes as `c401` and messages as `d_<words>` where the words appear in the code's message; for a library, one atom per value or exception the function can give back, named as the code's constant or exception class;
   - constants as `fun NAME: Int { n }` with the code's name. If the value in the model is smaller than the code's so the solver can cope, say so on that line (`-- 只为求解器：代码里是 100`); the driver needs to know (`code.md`);
   - methods as `Class_method` (a function nested in another is `outer_inner`), and `fact 谁调谁` giving the call relation between them; which method handles which route.
   A name that collides with an Alloy keyword gets a trailing underscore (`seq_`).
2. **State**: only what the implementation really keeps. If the design has a counter and the code will count rows instead, the architecture has rows and no counter.
3. **How each entry proceeds**, in three kinds of predicate that `gen_goals.py` reads by prefix:
   - `走<X>`: one entry; states what the request carries and calls its chain. The entry taken at each step is recorded in a `var` field named `入`, which the generator looks for by that name;
   - `链_<X>`: the chain of decisions, one branch per line, `[else] condition => outcome`, first match wins, last line `else outcome`;
   - `判_<X>`: a guard, one condition per line (their conjunction), or `some v: S { … }` for "some v satisfies these lines". Integer comparisons appear only on guard lines.
   The generator reads the text line by line: `pred` and `fun` start at the beginning of a line, a chain has one branch per line, a guard one condition per line, and `some v: S {` opens on the guard's first line. A model laid out differently is read wrongly or not at all, so run `gen_goals.py --list` after writing and see that every branch and condition you wrote shows up as a goal.
   Write every condition that matters as a line of a `判_`. A condition buried in the body of a `走` is invisible to goal generation, and a mistake in it goes unchecked.
   Give each thing a condition says its own line. "This ticket is this caller's" says two things: the ticket is assigned, and the one it is assigned to is this caller. On one line (`工单 -> 来人 in 库.派给`), the generator makes it fail in one way only, most likely "assigned to nobody", and an error in the other half ("closes a ticket without looking at whose it is") is caught by nothing. On two lines it also produces "assigned, to someone else". Some of the goals this adds cannot be reached, because a later line implies an earlier one; those exhaust the scope and are the slow ones.
4. *(old form)* **The abstraction function**: facts that give each design variable as a function of architecture state (`库.窗[a] = 近一分钟[a.源, a.例]`), and the step labels (`动作of`, `结果of`: which entry and status code count as which action and result). Mark each line as identity or conversion in a comment; the conversions are where the two models really differ.
5. *(old form; for a new-form design see the next section and "One step from any state")* **Assertions and commands**: purely structural assertions about the call graph ("only these two methods reach the write", "every route that reaches a read passes authorization"), one refinement assertion per entry and answer (`always ((架.入' = X and 架.ret' = R) implies 设计每一步)`) together with one per entry saying it gives no other answer, a `check` for each, and one `run 出场景 {} for …` whose scope goal generation and `reach.py` reuse. `pred 架静` is the step where nothing happens. Write the refinement assertions split by answer from the start: a single assertion per entry (`always (架.入' = X implies 设计每一步)`) stops finishing once the traces it needs reach about ten steps, and you find that out half an hour in. With more than one table, name each column `<表>__<列>` and give the keys as lists (`fun 主键`, `fun 外键`), so the structure comparison has something to compare. Set the step bound of `出场景` from the longest situation any chain can be in, plus two (`alloy.md`): if the deepest branch needs nine calls to set up, eleven steps.

*(old form)* The abstraction must give `这一步.做` and `这一步.得` as functions of the architecture's own step (`这一步.做 = 动作of`). If they are left free, the design side can label any step as anything, and both directions of the check pass without saying anything; `reach.py` probes for this.

**With a design model in the new form** (`references/rules.md`; worked pair: `examples/library/library.als` and `examples/library/architecture.als`):

- There is no `这一步`. The abstraction gives the design's **state** as functions of the architecture's tables (`Catalog = 架.shelf`, `holding = ~(架.loanBy)`), and the design's **request at this moment** as the entry and arguments the architecture records at the next one: in the new form a request is present at moment *i* and takes effect between *i* and *i*+1, while the architecture records `入'`. So: `(some Borrow iff 架.入' = borrow_book)`, and each request field from the recorded arguments, guarded by its kind being present (`Shelve.book = (some Shelve => 架.book_' else none)`). An unguarded line there forces the other kinds' fields empty and rules them out; every refinement check then passes vacuously. That happened in the worked pair, and `reach.py`'s probe and its "设计走得到、经架构走不到" list are what show it.
- Environment-only sets the architecture does not model (a save that fails) are pinned empty in the abstraction (`no SaveFails`); `reach.py` then lists the design's runs that need them as unreachable, which is the honest answer.
- `refine.py` turns `fact step` into `pred 设计每一步`, `fact environment` into `pred 设计环境`, and adds `pred 设计开头 { init }`; `fact world` stays a fact.
- One refinement assertion per entry and return code, stating the design step and the design's answer, plus one for the start and one for the empty step, and a `check` each. Write them as one step from any state (next section); that is the default.
- `reach.py`, for a new-form design, takes the design model's own `run`s as the behaviours (each request with each answer, the pairs, the scenarios) and runs each through the architecture with the scope of `run 出场景`.

### One step from any state (the default for refinement)

The refinement assertions do not walk a trace from the start. Each says: from any state that satisfies the design's rules, one step through this entry with this answer is a step the design allows. It is the same induction the design model uses on itself (`rules.md`, K1), and it is what keeps a turn cheap: the solver looks at one step instead of every trace up to the bound. It leans on `inv` holding in every state the architecture can reach, and that is checked here, not assumed (`保持` below): the design's own induction was done under `fact environment`, which is only a predicate once the architecture is attached.

The design's `inv` is therefore the interface between the two models, and `refine.py` enforces it before it looks at the architecture: the design model must have `pred inv`, every rule in it must be a named predicate with its two induction checks (`rules.md`, K1), and those checks are run on the design model and must hold. A rule without its checks, or a check that fails, stops the run. The result is remembered until the design model changes.

How to write it (worked pair: `examples/library/architecture.als`):

- The architecture's start is a predicate, not a fact, and a marker says whether a trace begins there:

  ```
  pred 架开头 { no 架.shelf and … }
  lone sig 任意开头 {}
  fact 从开头 { no 任意开头 implies 架开头 }
  ```

  With no `任意开头` atom the trace starts at `架开头` as before; with one, state 0 is any state at all. `refine.py` refuses a model that declares `任意开头` and still has `fact 架开头`.
- Each assertion has no `always` and takes the design's `inv` as its premise:

  ```
  assert 借书_200 { (some 任意开头 and inv and 架.入' = borrow_book and 架.ret' = c200_borrowed)
                    implies (设计每一步 and Borrow.outcome = Borrowed) }
  assert 静   { (some 任意开头 and inv and no 架.入') implies 设计每一步 }
  assert 保持 { (some 任意开头 and inv) implies after inv }
  assert 环境 { (some 任意开头 and inv) implies 设计环境 }
  assert 开头 { no 任意开头 implies 设计开头 }
  ```

  `开头`, `保持` and `环境` are required: `refine.py` fails the run when the model has no checked assertion containing `设计开头`, `after inv` and `设计环境`, and when it recognises no refinement assertion at all (premise with `架.入' = X`, conclusion with `设计每一步`; `=>` is read as `implies`). `环境` says the architecture, driver entries included, sends only requests the design's environment allows. The design's own checks were all proved under that environment; an entry that accepts what it forbids (a count of zero, a date that wraps) passes every other assertion here.

  `保持` is what lets the others take `inv` as given: whatever step the architecture takes from a state satisfying the rules, they still hold. Where the design's own checks take `inv and ranges` as their premise (`rules.md`, E6), these do too, and the ranges count among what was not checked.

- Scope: the object counts of the design model's own induction checks, `1 Request`, and only as many steps as one action needs. That is the state you start from, the state the action leads to, and, where the model's idle step cannot follow in place, one more state for the trace to loop on. A model that records the entry of the last step (the `入` convention does) needs `3 steps`: `架静` requires that the next state records no entry, so the state that records the entry cannot loop on itself, and an idle step has to follow before the trace can close. At `2 steps` every step that changes state has no instance, and every such assertion passes with a premise nothing could satisfy while the run reads as all holding. This happened on the worked pair and on a 67-assertion component, and both times it was the probes and deliberately planted errors that showed it, not the checks.
- `check 开头` and `run 出场景` say `0 任意开头` in their scope, so the scenarios `gen_goals.py` generates and the runs `reach.py` replays still start from the real start. Both scripts refuse a scope that leaves it out: a scenario that begins in an arbitrary state cannot be set up on the real program.

**Probes. The one-step form is never used without them.** An assertion of the form "premise implies conclusion" holds emptily when the premise cannot be met in its scope: too few steps, too few atoms (the worked pair needs four books before "at the limit" can be refused, and with three that assertion passed empty), or an abstraction that rules the case out. `refine.py` therefore runs, for every check, a `run` of its premise with the same scope, and lists an assertion that holds while its premise has no instance as 空成立. Nothing has to be written for this. A premise that can be met does not make the assertion full (it may be met only in some of the cases you meant), so loosening the architecture is still done.

**The same step, the other way round.** The assertions above say every step the architecture takes is one the design allows. They say nothing where the architecture takes no step: an entry that turns away a request the environment allows, or cannot go at all in some situation, leaves them all holding, because the step they speak of does not exist. So for every assertion of the form "premise naming an entry implies conclusion containing `设计每一步`", `refine.py` writes the reverse and checks it:

```
(premise and 设计环境 and conclusion) implies 架一步
```

From any legal state: if the environment allows this request, and the design by its own rules takes this step and gives this answer, then the architecture, with the entry and return code it records and the next state the abstraction maps it to, is taking a step of its own. `架一步` is the formula inside `always ( … )` in `fact 架每一步`; the reverse assertions run in a second copy of the merged model in which that fact has become this predicate, so the trace is no longer bound to the architecture's steps and a step it cannot take shows up as a counterexample. Nothing has to be written for it, and the entries need no special shape.

The two directions together, each one step from any legal state, are the argument that the architecture is a way of doing what the design says: the design is deterministic (given the state and the request, its answer and next state are computed), so an architecture that takes only design steps and can take every design step does what the design does. Neither direction walks a trace. The argument holds as far as the things listed under "What both directions take on trust" hold, and no further; a notice says "valid within these", not "valid".

A reverse assertion fails for one of two reasons, and you say which:

- the architecture cannot take this step in this situation: it is narrower than the design. Fix the architecture, or report the disagreement;
- something in the architecture's next state is pinned neither by the abstraction nor by the premise, and the solver filled in a value the architecture would never write: a field that records an argument when the request has none, the return code of an entry with one code, state only the architecture has. Pin it: give every recorded argument in `抽象请求` both ways (empty when no request carries it), name the return code in the assertion's premise even when the entry has only one, and settle architecture-only state by a fact or by the premise. This is a looseness worth removing in any case, since a field nothing pins is one the other checks cannot see either.

In the worked pair the first run failed in the second way twice (a return code not named, a recorded book not pinned when no request carries one), and after those two lines all ten held in 32 seconds. Six narrowings were then planted, one at a time: an entry accepting fewer argument values, a quantifier ranging over fewer things, a precondition added in the entry's body, the same written into a line that assigns the next state, an entry refusing in one class of states. The reverse assertions caught all six, each in one to three seconds. The forward assertions caught none, the probes one, and replaying the design's runs through the architecture as whole traces caught one of the three it was run on, in about 320 seconds a time.

Write the architecture model so that the reverse holds from the start. On two real components it took 22 and 48 added lines and three and five rounds to get there afterwards, and nearly all of it was these few things:

- **Arguments follow the entry.** One fact saying, for each field that records an argument, that it is empty in the next state unless the entry taken carries it. Each `走X` usually says this already; as a fact it also holds where no step is assumed.
- **Records of what a step wrote are functions of the tables** (`架.inserted' = 架.events' - 架.events`), stated as a fact.
- **A table that only grows says so** as a fact. Otherwise a row the design does not look at can vanish and the design's "nothing changed" cannot tell.
- **State the design does not have** (a configuration file, what a neighbour answers) **changes only in the driver entries that change it**, stated as a fact.
- **Each output is pinned on its own.** Two outputs pinned as one pair (`given = a' -> b'`) leave one free whenever the other is empty; that alone failed 41 reverse assertions on one component.
- **What an entry answers goes into the conclusion of that entry's refinement assertion**, not into a separate assertion: the reverse is made from assertions whose conclusion contains `设计每一步`, and can use nothing else.

After adding a pinning line, `refine.py --reverse-only` (with `--only 断言名…` if wanted) reruns the reverse alone; on a large component the forward side is two thirds of a run. A change to what an entry does needs the whole run again. When a reverse assertion still fails, `refine.py --why 断言名` splits the entry's body into its statements and reports which of them the premise does not settle. Without it, finding the loose field means reading two states field by field.

**What the reverse cannot check.** Where the abstraction is not one-to-one, the design does not settle the architecture's next state: how many rows of each kind a step writes, fields of a row the design never reads, an output the design does not have. The only way to make the reverse hold there is to put the architecture's own formula into the forward assertion's conclusion, and in the reverse it then stands in the premise: that part is assumed, not checked, and an entry written too narrow in it goes unseen. On one component half of the added lines were of this kind. Keep them together in one named predicate per kind (`pred 写的行照设计`): the list is exactly what refinement does not check and only the driver, comparing rows on the real program, does. Probe them: a state the design's step allows and the predicate does not is a finding. Say so in the notice.

**Entries the driver takes for others.** An architecture model has entries that are not the component's: steps the driver takes for a neighbouring component, an operator, the clock, so that scenarios can be generated. List them (`fun 驱动入口: set Entry { … }`). Their reverse is reported in a group of its own and is the one kind of counterexample that does not make `refine.py` exit non-zero, because it says something different: the design allows the outside to do more than the driver does (a second end event for the same run, the same outside event arriving twice), so those situations never appear in a generated scenario and the program is never tried on them. That is a finding about the scenarios, to be reported and either closed by widening the driver entry or left with a reason. Whether a driver entry says what the neighbour really does is a different question, which no check of this component answers: `code.md`, "Seams". On one component it was the only real finding the reverse made, and neither the forward assertions nor the replayed runs had hinted at it.

A reverse assertion is cheaper than its forward one (`history.md`).

Each reverse assertion gets a probe of its own premise, in the same copy: if the design's step cannot be set up there at all, the abstraction has ruled it out, and the assertion is listed as holding emptily.

**What both directions take on trust.** These, and a notice that reports "the architecture is a valid way of doing the design" names them:

- *The architecture's other facts.* Every fact of the architecture model other than `fact 架每一步` and `fact 从开头` is assumed by the forward and the reverse assertions alike, whether or not it mentions the next state, whether it is named, and whether it says its piece itself or through a predicate. A narrowing written there (`always (架.入' = X implies 架.n_' > 1)`, or `always 架.today <= 15`) is seen by nothing: planted in the worked pair, every check held. `refine.py` lists all of them at every run, the unnamed ones by line. Keep them to structure, the abstraction and the pinning kinds listed above, and read the list. The same goes for a multiplicity in a field declaration (`lone`, `one`): a step that would break it does not exist, and nothing reports it.
- *That an assertion exists.* An entry, or one return code of an entry, for which no refinement assertion was written is checked by none. `refine.py` therefore checks one more thing by itself: a step with an entry always falls under the premise of some refinement assertion. It does so once for each scope the assertions use (a code that needs four books is not looked for among three), and its own premise is whatever all the assertions' premises share, so an extra premise carried by every assertion (`ranges`, an architecture invariant) is carried here too, while one carried by a single assertion leaves the states outside it reported as uncovered. A counterexample names the entry and code nobody covers.
- *The start.* `开头` says the architecture's start is a design start, not the other way round, and every other assertion begins from any state. An architecture start that is narrower than the design's (it also says there are no books; it fixes a configuration) passes `refine.py` whole, and passes the one-step replay of `reach.py` too, which never asks whether a situation can be reached from the start. What sees it is anything solved as a trace from the start: the scenarios `gen_goals.py` makes (a branch it cannot reach from the start is reported and fails the run) and `reach.py --trace`. A component with state of its own or a start that is more than "everything empty" gets a few of its runs replayed with `--trace`.
- *That the trace can close.* Alloy searches only traces that loop. A step into a state from which nothing loops within the bound (no idle step, no refusal that changes nothing, a process of several steps that needs more states than the command gives) is not in the search space, and the forward assertions and `保持` do not see it. The probes do not help if another branch gives them their instance.
- *The reverse is stronger than what is meant.* What is meant is "there is an architecture step"; what is checked is "every next state the premise allows is an architecture step". Where the two differ the check fails loudly (the unpinned fields above) and never passes wrongly, provided the premise can be met at all, which its probe shows for some state and not for every state: a legal state from which the design's step has no image in the architecture (a fact or a multiplicity rules the image out) is passed over in silence. Replaying the design's runs (`reach.py`) samples this; nothing closes it.

**What this costs, and what to do about it.** There are more arbitrary states than reachable ones, so an assertion can lean only on facts `inv` states. When a counterexample starts from a state the program can never be in, do what `rules.md` K2 says, on whichever side the missing fact belongs:

- if it is about the design's state (seen through the abstraction), it is a rule missing from the design's `inv`: add it there, where it is checked by the design's own induction;
- if it is about state only the architecture has (a cache, a file beside the table, a flag), write it as a fact of the architecture model with a comment saying why every reachable state satisfies it. Better than the comment is to make the solver say so: write it as a `pred`, add it to the assertions' premise, and check it like a design rule (`架开头 implies P` in one step, `(some 任意开头 and inv and P) implies after P` in the short bound). A fact nobody checked rules states out silently, and the refinement then holds for a narrower program than the real one.

Do not make a counterexample go away by narrowing the premise until you can say which reachable states you gave up.

**When the whole trace is still right.** `always ((架.入' = X and 架.ret' = R) implies (设计每一步 and …))` from `fact 架开头`, with a step bound that reaches the deepest situation an answer depends on, needs no invariant and so cannot be wrong about one. Keep it for a component so shallow that every answer is reachable in three or four steps.

Where the design model already settles structure, take it over as it stands. For the rest, write from the code's plan and the project's conventions, not by renaming the design model: there its value is in the places where the two say the same thing differently.

## Checking it against the design

Run `scripts/refine.py 设计.als 架构.als`. It turns the design's two global facts into predicates, appends the architecture, and runs each check in its own process, together with a probe of each check's premise ("One step from any state"). After a change, `--changed-since 旧架构.als` works out which assertions the change can reach and reruns those, forward, probes and reverse: a change inside one entry (its `走X`, chain or guards) reruns the assertions whose premise names that entry plus the few that name none (`保持`, `环境`, `静`); a change to a sig, a field, a fact or `架静` reruns everything, and the script says which it was and why. A change to the design model also reruns everything: the script keeps the rewritten design from the last run that checked every assertion, whatever the results (`设计快照.als` in `--out`), and compares against it, ignoring comments and whitespace; with no such run in that `--out` it reruns everything. It rests on one entry's assertions not depending on another entry's body, which holds while `架静` is unconditional, so run the whole file once before calling the work done. `--only 断言名…` picks by hand.

Read the result entry by entry:

- **Holds**: within the scope, every step through that entry is a step the design allows.
- **空成立** (holds, and the probe found no instance of its premise): the check said nothing. Raise the steps or the counts until the premise can be met, or find what in the abstraction excludes it.
- **Counterexample**: the script prints the architecture side of each step of the trace (the entry, the status, what was written). What the design would have answered is not printed; work it out from the design model, or read the full instance with `instance.py`. The difference is one of four things, and you say which:
  - the architecture does something the design forbids (fix the architecture, or it is a real disagreement to report);
  - the architecture has an entry or an outcome the design has no word for (the design is missing something, or the architecture has grown something nobody asked for);
  - the design is narrower than intended (you wrote an input restriction for convenience);
  - the abstraction function is wrong.
- To find the next difference behind the first one, add an assumption to the assertion (`and no 架.data不严格'`) and check again. Keep each assumed-away difference as its own named assertion so the list of differences is in the model.

A step that changes nothing and returns nothing is a legal stutter under refinement. An extra route that only serves a help page will pass. If the design means "these are the only entries", it has to say so as a closed list; otherwise the place that catches an extra route is the structure comparison with the code.

Then:

1. **The other direction** is first of all the reverse assertions `refine.py` writes ("The same step, the other way round"): they are what shows the architecture is not narrower than the design. `reach.py` is a second look at one thing the reverse cannot see: an answer of the design for which no refinement assertion was written has no reverse either. It replays each of the design's runs and asks whether there is a state in which the architecture takes the entry for that request while the design gives that answer **and the step is a design step**. It does not compare the architecture's return code with the design's answer; that link is the forward assertions' (code R goes with answer O), which is why the replay requires the design step: without it an architecture that has lost a refusal branch and simply succeeds is reported as reaching the refusal. In the worked pair the three "could not be saved" answers are unreachable because the abstraction rules them out.

   `scripts/reach.py 设计.als 架构.als` takes the behaviours the design can reach (for a new-form design, its own `run`s) and solves each again with the architecture driving. One the design reaches and the architecture does not is a finding: a branch is missing, the abstraction rules it out, the architecture's scope is too small for it, or the run pins its requests to fixed moments and the architecture needs a step of its own in between. Say which. `--only 名字…` reruns chosen runs after a change instead of the whole file.

   With a one-step architecture, a design `run` of the form `scene and eventually (something about one moment)` (each request with each answer, two refusals together) is replayed as one step from any legal state: can the architecture, in some state satisfying `inv`, give this answer to this request. What cannot be set up that way cannot be reached from the start either. Only runs that tell a story over several moments are solved as whole traces from the start, and `--trace` forces that for all of them. In the worked pair all eighteen runs are of the one-moment kind: 90 seconds replayed as one step (most of it the design's own runs), against 300 as traces, with the same three unreachable.

   The last cause looks exactly like an architecture narrower than the design, and is not. Where the design passes something as a parameter of a request and the architecture takes a step first (the design's "start with this configuration" is, in the architecture, "write the configuration file" and then "start"), the architecture's trace is one step longer and nothing positional fits. So a design `run` used here says order, not position: `eventually (some A and after eventually some B)`, not `after after some B`. The same holds for any hint given to speed the architecture side up: `--guide` takes the order of requests from the design's instance and leaves the gaps free, and whatever it does not find it runs again without the hint before anything is reported (on the worked pair it saved little: 236 seconds against 302, one run each). A "no instance" obtained under a hint is never a finding.
2. **Loosen the architecture** in a handful of places (drop a check, shift a comparison by one, compare one field instead of two) and see the refinement fail. Aim each change at the checks that finished: if an entry's assertion had to be split by result, run the loosened copy against the split ones (`refine.py --only`), since a change whose counterexample lies deep will run the unsplit assertion to its timeout. If it fails at a different entry than you expected, find out why before moving on.
3. **Time.** A check that does not finish: `alloy.md`, the last two items of "Ways of writing that matter". An architecture check may use a narrower integer width or fewer steps than the design's commands; put beside the command what that leaves unchecked (which dates, which counts), and say it in the notice.

## Showing it

Show the architecture as the component list with one sentence each, the entries with their answers, and the scenarios `gen_goals.py` made, in the human's words. Read it back as an explanation first (`discuss.md`, "Explaining it back"): a component whose responsibility you cannot put in one sentence is a finding. (The HTML document `explain.py` built for old-form models: `archive/2026-12-07-old-form/`.)

## How fine

Fine enough that what must be stopped has a name; no finer than the entry's decisions. Columns, keys, codes, constants, the fields of a token, the members of a reserved list: yes. The body of a loop: no. If writing a part of it feels like writing the program a second time, you have gone past the decisions into the algorithm.
