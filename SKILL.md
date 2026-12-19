---
name: "design-tests"
description: "把一段设计讨论写成 Alloy 模型（设计模型说做什么，架构模型用代码里的名字说怎么搭），讨论定形后让求解器找漏洞、检验架构是否符合设计，再从架构模型机械生成场景和结构检查去对实现。凡是要把设计讨论变成有约束力的规格、要派 agent 实现又担心它悄悄改掉要求、要检查一片实现是否符合设计、要说清一个组件对外做什么不做什么，都用这个技能，哪怕用户没有说\"设计测试\"\"规格\"或\"Alloy\"。"
---

# Design tests

A design is held as **Alloy models**, and the models are the only truth. What people said in discussion is where the models came from, never a second authority beside them. Two models per component:

- the **design model** says what the component is: what things exist, which lists are closed, what can be done to it, what each action answers, what always holds;
- the **architecture model** says how it is built, in the names the code will use: entries, tables and columns, status codes, methods and who calls whom, and how each entry proceeds.

The solver checks that the architecture is a way of doing what the design says. Scenarios and structure checks, both derived mechanically from the architecture model, check the code against the architecture. A human is shown what the design model does and steers by talking; an agent discusses, proposes and rewrites, and brings to the discussion what it knows about building such things: what a requirement stands on without saying, what is missing, what it would do differently (`references/discuss.md`, "Your part in the design").

**The main line.** Two things carry the method: the design model, and the human confirming it by being shown what it does. Everything else here (the rules for writing a model, the solver runs, loosening, the architecture model, the scenarios) exists so that those two steps work: so that the model says what was meant, and so that a person can see what the model does without having to know how it is written. When you are unsure whether something is worth doing, ask which of the two it serves.

The method protects two things: what was settled in the model is not quietly replaced by an agent, and the human's attention, which is finite. No step uses an agent's judgment as a gate. The gates are mechanical: the solver, the scenarios, the structure comparison, and a byte-for-byte comparison showing the design model was not touched by whoever implemented it (`scripts/lock.py check`, which also says whether the scenarios and the driver are still the ones the lock recorded).

**Language.** This file is in English because it is addressed to you. Identifiers in the design model are English (`references/rules.md`); each sig, field, request and answer carries its name in the human's language as a comment at the end of its declaration line, and comments and every message to the human are in the human's language. The architecture model uses the code's own names.

**Current version: the fast path (2026-12).** The design model is written by `references/rules.md`; that file is the authority on how a model is written, and its checks (induction, one `run` per request and answer, "after it succeeds", the human's orderings and boundaries restated, refusals pinned in pairs) are the design model's checks. Until the page scripts are rewritten for that form, the route is:

1. **Discuss** (`references/discuss.md`, "How the discussion goes"): write the design model by `references/rules.md` while talking, solving nothing while its shape is moving; once the human agrees the shape has settled, check it with `scripts/alloy_run.py` and read instances with `scripts/steps.py`; once the checks hold, show it (`references/show.md`).
2. **Plan**: write the architecture model and check it with `refine.py` and `reach.py` (`references/architecture.md`, "With a design model in the new form"). Refinement is written as one step from any state, and `refine.py` checks it both ways; whole traces are for components a few steps deep and for the scenarios the driver replays.
3. **Implement and check** (`references/code.md`): `gen_goals.py` and the driver as before.

Loosening by rule is replaced, for now, by the model's own K6/K7 checks and pinned pairs; say so in the notice. Paused: `render.py`, `look.py`, `explain.py`, `figures.py`, `behave.py` and `loosen.py` read the old form and are not used on a new-form model; what they did is in `archive/2026-12-07-old-form/`.

**Where this stands.** The method was carried through on one component, with an architecture model written from existing code. What has and has not been tried is in `history.md`; read its first entry before promising anyone what this catches.

## The models are the truth

- **One truth.** When the model and someone's memory of the discussion disagree, the model stands until it is changed. A remark can be kept as a comment (`-- 来历：holo 11-20 "……"`) so a reader can see where a line came from; nothing checks it and nothing depends on it.
- **No item-by-item confirmation.** There is no "confirmed" mark, hash or sign-off per line. That was tried and it turned every doubt into a question for the human. Changes are seen through version control and the showing (a rendered diff is wanted and not built yet), and the human looks as deep as they care to.
- **No mark for who decided, either.** Every line of the model is your wording, including the lines that came straight from something the human said. A list of "what the agent decided" is item-by-item confirmation again, drawn up by the party it is meant to check, and it makes the unlisted lines look agreed. What a person can judge is behaviour, so behaviour is what they are shown. A proposal is a different thing: the few places where what you know changed the design, each kept in `提议.md` with its reason so it can be refused, and so a later agent can tell it from what the human asked for (`references/discuss.md`). When the human asks outright what you settled for them, answer; point each item at the row or scenario that shows it.
- **The agent decides by default and writes the decision into the model.** A value, a bound, an order of checks, a name: pick one, write it, move on. The decision becomes visible as behaviour in an example, and the human says so if it is wrong.
- **Ask only when the model forces it.** The one occasion that needs the human is when two things already in the model cannot both hold, shown by the solver, and no rewrite keeps both. That question comes from the model, not from the agent's uncertainty, so it stays rare. Bring the counterexample in the human's words and the two ways out.
- **Who may change which model is fixed by role, and checked afterwards.** While discussing, the agent rewrites the design model. An agent sent to implement may not touch the design model, and changes the architecture model only where the architecture is its to decide; when the code cannot meet a model it reports the mismatch. Nothing prevents an edit; compare the design model with its committed version when the work comes back (`scripts/lock.py check` does it where the component has a lock).

## What goes in which model

The two models have the same form. What separates them is the stage at which each is written, and by whom: the design model during the discussion with the human, the architecture model afterwards, by the agent that plans the implementation.

The design model holds everything that was settled in the discussion. People mostly talk about what a thing should do, so it is mostly function and behaviour. But when the human says how something is to be built inside (what is stored, where a boundary runs, which part checks what), that is design as well and is written there with the same standing. So is the way the design is split into units and what the units promise each other (`references/layers.md`). A design model that already settles the whole structure leaves the architecture model little to add but the code's names, and an architecture model that takes it over as it stands is correct. The architecture model never changes what the design model settled; it goes on from where the design model stops.

When nobody has said anything about a point and you are deciding whether it is worth the human's attention, what can be told apart from outside comes first: by a caller, an operator, another component, someone reading what was stored. That two answers are different, a number a user would notice, which of two refusals is reported when both apply: these are worth settling in discussion even if nobody spoke about them. A buffer size or the spelling of a status code rarely is. This is a guide to where attention goes, not a line between the models.

| | Design model | Architecture model |
|---|---|---|
| Written | during the discussion, by the agent talking with the human | when the implementation is planned, by the agent planning it |
| Says | what was settled: what exists, what a list contains, what each action does and answers and in which order it refuses, the numbers a user would notice, what never happens; and whatever of the inside was settled, including the split into units | the rest of how it is built: routes, table columns, status codes and messages, internal constants, methods and calls, how each entry proceeds |
| Names | the human's words | the code's names, exactly |
| Checked against | the human, being shown it (`references/show.md`); and its own checks (`references/rules.md`) | the design model (refinement, both ways), then the code |

Three rules decide how fine to write:

- **Anything you want stopped must have a name in a model.** A check can only compare what the model names. An envelope whose fields are not listed cannot be caught growing a field; a reserved source that is only a comment cannot be caught missing.
- **A prohibition is written as a closed positive list plus a place.** "Does not restart" becomes "the ways it comes up are exactly these", and the architecture model names where that list lives in code. A prohibition with no place is reported as unguarded, not left as a sentence. (No script checks this yet; it is on you to look.) Where the place is, the implementing agent chooses; what the list ranges over (what is seen from outside, or what is stored) is part of the design and must be written.
- **A design is split until a turn is cheap.** A turn is: change one place, check again what the change can reach. It should take about thirty minutes at most; a model that takes longer has a boundary missing. How to cut, and what the pieces then promise and require of each other, is in `references/layers.md`. How a thing is written matters as well: the same content written differently can take fifty times as long (`references/alloy.md`). Writing that untangles is as good as a cut; giving the solver less room is not.

Open and closed worlds are chosen on purpose. An `abstract sig` whose members are all listed is a closed list: nothing else exists. A plain `sig` with some named members is open: the solver may add others, and it will, which is how it finds "someone configured a thing nobody listed". Close a list only when the human said that is all of them; a list closed for convenience hides exactly the cases worth finding.

## Preferences

A preference is a leaning the human gives the agents: a criterion for choosing, a tolerance, the purpose behind a limit, a picture they keep in mind. No check can be built on it, so it is not in a model. It is kept as prose in `偏好.md` beside the models, in words close to the human's, and every agent that writes a model or code for that component reads it. A choice that goes against one says so where it is made, with the reason, and gets one line in the next notice.

Write one down when the human calls something a feeling, says a thing for the second time, attaches a tolerance to a requirement, or gives the reason for a limit.

## The work, in four parts

| Part | What happens | Read |
|---|---|---|
| Discuss | Talk with the human and write the design model; once its shape has settled, run the solver and bring back what it finds; then show it | `references/discuss.md`, `references/show.md` |
| Plan | Write the architecture model in the code's names; have the solver check it against the design, both ways | `references/architecture.md` |
| Implement | An agent writes code against the architecture model, plus the driver that turns a scenario into calls | `references/code.md` |
| Check | Generate goals from the architecture model, run the scenarios on the real program, compare structure | `references/code.md` |

Read only the one the current part needs. `references/layers.md` belongs to Discuss and is read as soon as a design needs more than one model: how to split it, and what the parts promise each other. `references/alloy.md` belongs to no part: it is how to run the solver and the ways of writing that make it fast, slow or silently wrong. Read it before writing your first model here.

Layout in a project, one directory per component:

```
design/<component>/设计.als     the design model
design/<component>/架构.als     the architecture model (run appended to the design model)
design/<component>/偏好.md      preferences, if any
design/<component>/提议.md      what an agent added to the design from its own knowledge, and whether the human has agreed
design/<component>/锁.json      what the last passing run was run with: models, scenarios, driver, tests (`scripts/lock.py`)
```

## What a check is worth

These came out of practice, each from a check that looked fine and was empty.

- **Loosening picked by hand proves little on its own**, because the author picks the change the assertion was written against.
- **"Not reachable in this scope" is not "cannot happen".** The solver searched a bounded space. A case that needs one step more than the bound allows is reported exactly like a case that is impossible. For each unreachable thing you rely on, be able to say why it is impossible; if you cannot, raise the bound and look again.
- **Refinement is checked in both directions, each as one step from any legal state.** "Every architecture step is a design step" passes trivially if the architecture cannot take the step, or the abstraction quietly rules it out. So `refine.py` turns each of those assertions round: the step the design takes, mapped down, must be a step of the architecture. And `reach.py` replays the design's own runs through the architecture, so that an answer nobody wrote an assertion for is seen to be missing.
- **Something shared by both sides hides its own errors.** If one function is used by the architecture's steps and by the abstraction function, a mistake in it moves both together and shows up, if at all, at a different step. When a loosening is not caught where expected, look at the other entries before concluding the check is weak.
- **Structure checks and scenarios catch different things, and neither replaces the other.** Structure comparison sees an added thing even if nothing calls it, and misses a wrong comparison. Scenarios see wrong behaviour, and miss dead code and anything the model has no name for.
- **Goals are generated, not written.** Goals written by hand reach what their author thought of; goals derived from the model by rule reach what the model says (`references/code.md`). Rules have holes too, so the project's hand-written tests are kept beside them.
- **Each component's checks stop at its own edge.** Two components can each refine their designs and match their code, and still disagree about what passes between them, because each model plays the neighbour itself. What one model assumes of a neighbour is checked by taking the sentence to the neighbour's model (`scripts/seam.py`, `references/layers.md`); what passes between them in the program is compared by an agent reading both sides (`references/code.md`, "Seams"), not yet a mechanical check.
- **A finding is a difference between two descriptions, not a verdict.** When model and program disagree, either can be wrong. Say which two things differ and where each came from; do not call the program wrong because the model is the truth, and do not bend the model to match the program without saying so.

## What may reach the human

- **A solver finding is brought in the human's words:** what was done, step by step, what came out, and which two things it sets against each other. No Alloy, no identifiers.
- **After a piece of work, a notice, not a questionnaire.** The notice says what is worth looking at first: behaviour that is new or changed, a departure from a preference, a difference found between model and program, a proposal of yours that changed the design or that you want decided. Each line names the example, `run` or check that shows it. Silence means it stands.
- **No more than a hand can count at one time.** More than that means too much was routed to the human; decide more of it yourself.
- **Before asking, check whether it was already said**, in the model's comments, in `偏好.md`, in earlier notes. Having to say a thing twice costs more than not being asked.

## Scripts

`scripts/` holds the general ones. They run, extract, generate and render; none of them judges. They find Alloy through `ALLOY_JAR` and `ALLOY_JAVA` and say so when they cannot.

For the design model:

- The page scripts (`render.py`, `look.py`, `explain.py`, `figures.py`, `behave.py`, `loosen.py`) read only the old `这一步` form and are paused (`archive/2026-12-07-old-form/`).
- `seam.py 接缝.json [--solve [名字…] [--again] | --status | --list [名字…]]` takes each sentence one model assumes of a neighbour, unchanged, to the neighbour's model with a hand-written vocabulary, checks it there, and says whether each command has been solved in its current shape and which named assumptions no seam takes (`references/rules.md` C6, `references/layers.md`). `--solve` solves only commands without a result for their current shape. A seam with `uses` names the giver's checks it rests on and proves the sentence from their conclusions, without the giver's rules; `--status` then also requires those checks to hold on the giver as it stands. A seam may take some sentences of a predicate (`sentences`, `except`), so each sentence goes to the component whose checks say it. `--list` prints what each seam is (who rests on whom, the sentences taken, the giver's checks used, scope, `hyp`, runs) from the JSON alone, without building or solving.
- `alloy_run.py MODEL.als` runs every `check` and `run` in a model, one process each, in parallel, with a timeout. A command with no receipt from the solver is reported as an error, never as passing. `--stale` skips commands whose current shape already has a result.

`summary.py 文件或目录… [--bad] [--slow N] [--show 名字]` reads the result files the scripts write (`results.json`, the seam results, `refine.json`, `goals.json`, `reach.json`), recognised by content, not file name, and prints counts per verdict, the entries that did not come out right, the slowest commands, or one entry with its counterexample. It writes nothing. Read results through it, or through its `load()`, rather than probing the file's shape by hand.

**What counts as changed.** Results are kept per command and keyed by the command's *shape* (`alloy_lib.command_keys`): comments and whitespace removed, every name replaced by the number of its first occurrence, the model without its commands plus that one command. Renaming (consistently, everywhere it is used) or editing comments changes no shape, so no result goes stale; the old and new name tables, paired by position, are the rename table, printed instead. Editing one command stales only that command; editing anything else in the model stales all of them. Keywords and the names defined in Alloy's `util` modules are fixed, never treated as names; a model with an `open` is compared as whole text. Names matter outside the solver, so these stay name-sensitive: the architecture model (its names are the code's), `gen_goals.py`'s `出处.json`, and `lock.py`, which compares the design model byte for byte and only adds that a change was names only. Stored instances keep their old atom names; read them through the rename table.

For the architecture model:

- `refine.py 设计.als 架构.als [--only 断言名…]` rewrites the design model so another model can be checked against it, appends the architecture model, and runs its checks. It first requires the design's `inv` with its induction checks, all holding. For each check it also runs the premise as a probe and lists the assertions that hold with a premise nothing satisfies, and it writes and checks the reverse of each refinement assertion (the design's step is one the architecture can take).
- `reach.py 设计.als 架构.als [--only 名字…] [--trace] [--guide]` replays the design's own runs through the architecture: every answer the design can give must have a counterpart there. One-moment runs are replayed as one step from any legal state, stories over several moments as traces from the start (`--trace`: all of them). `--guide` is a hint to the solver that never decides a result.
- `gen_goals.py 设计.als 架构.als [--pairs …]` generates scenario goals from the architecture model by four rules and solves them; the fourth rule's pairs only when asked.
- `instance.py 实例.xml` turns a solver instance into plain JSON, the form every driver reads.

For the code:

- `context.py 设计.als 架构.als 名字…` takes a goal that failed (or any name in a model) and shows what is already written about that spot: the chain's rows, the design lines that answer to them, the entries of `提议.md` and `偏好.md` that mention them with their status, and what the role allows next. It reads, finds by name, and decides nothing (`references/code.md`, "When a scenario fails").
- `lock.py write|check 锁.json` records the hashes of both models, each scenario and each verifier file (driver, structure comparison, tests) after a run that passed, and later lists what differs. It runs nothing (`references/code.md`, "A lock on what the checks were run with").

The scripts read the models by a few fixed conventions (`references/rules.md` for the design model, `references/architecture.md` for the architecture model). `refine.py`, `reach.py`, `gen_goals.py`, `seam.py`, `alloy_run.py`, `instance.py`, `steps.py`, `alloy_cmp.py` and `context.py` read the new form. A model that does not follow them is reported as such, not guessed at.

Results go by default into directories whose names start with an underscore, which the project should ignore in version control; pass `--out` to keep one.

Two things are written per project, because they touch the project's code: the **driver**, which turns a scenario into calls on the real program and compares the answers, and the **structure comparison**, which reads the code's routes, columns, constants and call graph. The worked pair (a real component with both models) was on a private project and is not included in this snapshot; `references/code.md` says what each has to do.

The skill is not changed during practice: a rule discovered in practice is recorded in the project's notes, and cleared before the next piece of work starts.
