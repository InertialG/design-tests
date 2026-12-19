# Implement and check: from the architecture model to code

Read this when sending an agent to implement against an architecture model, or when an implementation has come back.

## Sending an agent to implement

Give it the architecture model, `偏好.md`, `提议.md`, and the design model for context. It may not edit the design model. It may propose changes to the architecture model where the architecture is its to decide (a name, the order of two checks, where a list lives); a proposal is a diff to the model, and the refinement checks are rerun on it before any code depends on it.

Beside the code it delivers two project-specific pieces, both small, both conventions and not documents:

- **The driver.** Reads a scenario (the JSON from `instance.py`, one state per step) and, for each step, makes the call and compares the answer. It works from the architecture side only: the entry atom names the route, `c401` the status, `d_<words>` the words in the message, `body_<key>` the keys of the answer, the column atoms the columns of a written row, `fun NAME: Int` a module constant of that name. The driver leaves the program's constants alone, so that a wrong constant in the code shows up as a failing scenario and not only in the structure comparison; the one exception is a constant the model marks as shrunk for the solver, which the driver sets to the model's value before running, and whose real value is then checked by the structure comparison alone. Names and numbers come from the architecture model and the scenario at run time; a value copied by hand into the driver is a third copy that will drift. What it has to hand-write is small and should stay small: how the non-route entries are done (start, stop, advance an injected clock), how a fault the model names is produced from outside the program (for a sqlite file, a second connection holding the write lock makes every write fail while reads go on working; the program itself is never edited to fail), how the request's values are placed (which goes in a header, which in the query, which in the body), and how the model's atoms are spelled as real values. Have it compare the keys of an answer and the columns of a row as exact sets, so a field the model does not name is seen. (The worked example does not do this yet: it compares only the keys the model lists, and in the trial that is why an answer carrying extra data went unnoticed.)
- **The structure comparison.** Reads from the code what the architecture model lists (routes or public functions and their handlers, tables with their columns and keys, status codes or returned constants, the values of the listed constants, the public methods of the listed classes, who calls whom, and, where the model says all writes pass through one place, that no statement that changes stored data sits outside it) and compares set against set. The worked example predates the last three and does not check them. Callers are found by name, which is its limit: a call through another name, through `getattr`, or from outside the package is not seen.

The worked pair (`driver.py`, `structure.py` for an EventStore component) belonged to a private project and is not included in this public snapshot.

## Checking what came back

0. **What changed under the checks.** If the component has a lock, run `scripts/lock.py check` first ("A lock on what the checks were run with", below). When all four steps below are clean, write the lock.
1. **Structure.** Run the structure comparison. Each difference is "the code has X the model does not" or the reverse. An extra route, column, code or public method is a finding even if nothing calls it.
2. **Goals.** `scripts/gen_goals.py 设计.als 架构.als` derives goals from the architecture model by four rules and solves them:
   - one per branch of each chain;
   - for a guard with several conditions, one per condition where exactly that one fails;
   - for each integer comparison, one where it just holds and one where it just fails; when the comparison counts a filtered set, the filter's conditions get the same treatment;
   - for each two branches of a chain, one where both conditions hold and no other does. Only such a scenario shows two checks written in the wrong order. **These are not run by default.** Run the pairs of a chain when the order of its refusals has changed, in the model or in the code: `--pairs 链_X` for that chain, `--pairs 目标名…` for single pairs, `--pairs` alone for all of them; `--list` shows them all.
   A goal the solver cannot reach is a branch the model rules out, a pair that cannot hold together, or a scope too small to set the situation up. Look at each and say which; for the third, raise the step bound of `出场景` and generate again.

   Why the pairs are not run as a batch: their number grows with the square of the branches, every pair without an instance exhausts the scope, and each of those then has to be sorted by a person into "cannot hold together" and "scope too small". What guards an order in the meantime: on the design side the pinned runs of adjacent refusals (`rules.md`, K7), which stop having an instance when an order changes; on the code side, planting two swapped checks (step 4) and running that chain's pairs.
3. **Scenarios on the real program.** Run the driver over the generated scenarios against the unmodified program. Every difference is a difference between the architecture model and the code; say which side you believe and why, and do not change either silently. For each failing goal, `scripts/context.py` shows what the models and the notes already say about that row ("When a scenario fails", below).
4. **Is the net any good?** Before trusting a green run, plant a few errors in a copy of the code (drop a check, shift a comparison, widen a window, add a route) and see what the two checks catch. Plant at least one of each kind that has bitten before: two checks swapped, a comparison off by one, a constant changed, an extra column or public function, a write that bypasses the one place writes go. What is missed falls into four kinds, and each has a different remedy:
   - the model has no name for it → write it into the architecture model;
   - the condition is not on a guard line → move it into a `判_`;
   - the driver cannot see it → compare more of the answer;
   - it has no behaviour (code nothing calls) → only the structure comparison can see it.
   A miss of the first kind that comes up again and again: a field that, in every generated scenario, changes only together with others, so a code that mixes them up still passes. The goals come from the chains' branches, so give the chain a branch that returns the same answer and exists only to produce that scenario (`else 判_有撤的 => STARTED`, ahead of the plain `else STARTED`), with a comment saying the answer does not change and which scenario it is for. The refinement is unaffected, since the answer is the same either way.

## When a scenario fails: what stands behind the line

A failing scenario names a goal, and a goal is one row of one chain. Before deciding which side is wrong, and before changing anything, run

```
scripts/context.py 设计.als 架构.als <goal name or any name defined in a model>
```

It puts in one place what is already written about that spot and decides nothing: the rows of the chain up to the one the goal reaches, with their comments; the refinement assertions for that entry and return code, and through them the lines of the design model that give the corresponding answer, with the rows before them and the comment above (this is where a design model says "the human settled only this order, the rest are mine"); the entries of `提议.md` and `偏好.md` that mention any of those names, each with its status line; and what the role allows next. A 否了 entry is an alternative already refused: do not propose it again. A 待答 entry is a previous agent's reading the human has not agreed to: build as the model has it and keep it in the notice.

Have the driver print that command for each goal that fails, so the agent reading the failure is one step from the context. The implementing agent runs it too, before it proposes a change to the architecture model: an order of checks it wants to swap may be one the design pins.

It finds things by name. An entry written only in the human's words, naming nothing from a model, is not found, and the output says how many entries it did not match; those are still to be read. When no assertion carries the entry and return code, or several return codes map to one answer, it says it cannot find the design side and does not guess. It adds no mark for who decided what (`SKILL.md`, "No mark for who decided"): it only brings out what `提议.md`, `偏好.md` and the models' own comments already say.

## A lock on what the checks were run with

Two things version control does not show. The scenarios live in a directory it ignores, and nothing records which version of the models they came from. And the driver, the structure comparison and the hand-written tests are written by the implementing agent: nothing records whether they are still the ones the scenarios last passed under.

```
scripts/lock.py write design/<component>/锁.json --design 设计.als --arch 架构.als --scenarios _goals/scenarios.json --verifier <driver> <structure comparison> <tests…> [--note …]
scripts/lock.py check design/<component>/锁.json
```

- **Who writes it.** Whoever receives the work, after every scenario has passed on the unmodified program and the structure comparison is clean. Not the implementing agent. The lock is committed beside the models.
- **What it records.** A hash of each model (the design model by its bytes, both models also with comments and whitespace removed), of each scenario, and of each verifier file. `gen_goals.py` leaves a `出处.json` beside `scenarios.json` saying which two models the scenarios came from; `write` refuses scenarios that did not come from the models being locked.
- **When to check.** When work comes back from an implementing agent, before reading its report, and before trusting an old green run. `check` lists what differs and exits 1 if anything does: the design model touched (this is the byte-for-byte comparison of `SKILL.md`, now a command); the architecture model changed, so the locked scenarios came from the old one; scenarios missing, added or altered; a verifier changed, gone, or a new file in a verifier directory.
- **A difference is a finding, not a verdict.** A driver changed to compare more of the answer is a good change. Each difference gets one line in the notice: who changed it and why. Then rerun what the change reaches, and write the lock again once everything passes.

It runs nothing: it does not tell you the scenarios pass, only that what they were run with is or is not what it was. And it is not item-by-item confirmation: it records no agreement to any line, only which files differ from the last run that passed.

## Seams: where two components meet

Everything above checks one component against its own models. What passes between two components is checked by none of it. Each component's architecture model plays its neighbours itself (the driver entries), each driver feeds the program what that model thinks the neighbour sends, and both refinements hold while the two disagree about a field name, about who fills a field in, or about what an empty value looks like. In one project, with four components each passing its own checks, comparing the two sides found thirteen disagreements at the level of the design and, later, ten at the level of the code: four where the two sides said different things, six where one side had something the other did not.

So when a component has a neighbour that is also built this way, compare the seam as soon as both sides have their conventions page, before the code of the later one is written: a disagreement found then costs a line in a page and a small change next door. Compare once more when the code exists, and again when either side changes what crosses it:

- **What is compared.** For every thing that crosses (an event or row one writes and the other reads, a request and its answers, a file one produces and the other loads): its name; its fields, and for each field which side fills it and from what; the shape of each value in the program (how an identifier is spelled, what "none" is: absent, null, `{}`); which side owns each constant the other depends on (a time limit, a retry count); what each side assumes the other never does.
- **From what.** Both architecture models, both components' pages of implementation conventions (the page that says what the model's atoms look like in the program), and whatever code exists on either side. The driver entries are the place to start: each is this component's statement of what a neighbour does, and the neighbour's own model has an entry or an output that should say the same.
- **By whom.** An agent that reads and does not write, given both sides and nothing else, going through the crossing things one by one. It returns a list in two kinds: the two sides say different things; one side has it and the other does not. It decides nothing.
- **What happens to the list.** Each item is a difference between two descriptions, as everywhere here: say which two places differ, then change a model (and rerun what the change reaches), change a conventions page or the code, put it to the human as a question, or write down that it is left and why.

This is the one check in the method that rests on an agent's reading, and it is here because nothing mechanical exists yet. It is not a gate: a clean list means one reader found nothing. What would make it mechanical is to compare, model against model, each driver entry of one component with the entry of the neighbour it stands for (what it writes, in which order of refusals); that has not been built.

## What to tell the human

A notice, by the rules in `SKILL.md`: differences found between model and program, each as "the design says … , the program does …", in their words; what the planted errors showed the checks cannot see; departures from a preference. Counts of scenarios and checks belong in the project's notes, not in the notice.

## Keep the old tests

Scenarios generated from a model reach what the model says. Hand-written tests in the project reach what their authors thought of, including things no model names. In the one trial so far each caught errors the other missed. Run both.
