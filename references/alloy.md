# Alloy: running it, and writing so that it answers

Read this before writing your first model here, and when a solve is slow or a check passes that should not.

## What the tool is

Alloy 6 (the Alloy Analyzer, MIT licence) translates a model plus a bound into a propositional formula and hands it to a SAT solver. It does not prove anything: it searches every case inside the bound. "No counterexample" means none within these many atoms, these integers, these many steps. It generates no code and no tests; everything downstream of an instance is ours.

The scripts call it as

```
java -XX:ActiveProcessorCount=1 -jar alloy.jar exec -f -q -s glucose -t xml -c <command> -o <outdir> <model.als>
```

- `-t xml`, always. The JSON output omits atoms that are only referred to.
- `-s glucose`. The default solver was far slower on these models.
- One command per process, several processes in parallel (`alloy_run.py`). Eighteen checks in one run did not finish in ten minutes; one each, six at a time, finished in under five.

Set `ALLOY_JAR` and `ALLOY_JAVA` if the scripts cannot find them.

## Bounds

A command's scope is part of the model: `check X for 3 but 2 授权, 6 事件, 4 Int, 1..7 steps`.

- `4 Int` means integers from -8 to 7. Each extra bit roughly tripled the time in one trial. Keep numeric values tiny (a limit of 1 or 2, a cap of 3) and say in a comment that the value is only for the solver.
- Numbers chosen only for the solver can hide a case between them, and no change by one reaches it: with a total cap of 3 and a failure cap of 2, "two failed and one still waiting" never arises, and an order of refusals with those two rows the wrong way round passed every check. Where two limits can both apply, pick values that let each be reached first, and keep a `run` that shows it.
- Counting wraps too. `#rows = N` is integer arithmetic: with `4 Int` and room for twenty rows, nineteen rows count as 3, and "this step writes exactly three rows" gets an instance that writes nineteen. When a model says "exactly N of these", say it without integers: one `one` per kind of row (`one r: 写下的 | r.类 = 甲`, and so for each kind, plus "nothing else"), or `one`/`lone`/`some` on the set. Keep `#` for sets that cannot outgrow the width, or give the command a width that holds the largest count.
- *(old form; architecture model)* Steps count states, not actions. A scenario of *n* actions needs *n* + 2 steps: the initial state, one state after each action, and one more in which the step record is blank again and the trace can loop. `1..10 steps` reaches at most eight actions. In one trial a pair of conditions that needs nine actions to set up came back "unreachable" for this reason alone.
- An assertion about something that takes ten steps to reach, checked for seven, is an empty check. Check by induction (`rules.md` K1), or keep a `run` that reaches the state within the same bound.
- Finding an instance or a counterexample takes seconds. Exhausting a scope takes minutes. So a slow check is usually a passing one.

## Ways of writing that matter

For the design model, `references/rules.md` is the authority and supersedes the old-form items below (marked *old form*); they still apply to the architecture model, which keeps the step-record style.


- *(old form; architecture model)* **Actions take no quantified parameters.** `pred 做投递 { … 这一步.凭' … }` reading the step record's next-state fields solved forty-two goals in forty-one seconds; the same actions written as `some a: 授权, t: 类型 | 投递[a, t]` did not finish one in five minutes.
- **No higher-order quantification.** `some s: set X | …` is rejected. Put the set in a `var` field of the step record and constrain that.
- **Parenthesise temporal operators:** `once (a and b)`, not `once a and b`.
- **Predicate names cannot contain a prime.** `'` means "next state".
- **Reserved words** include `seq`, `after`, `before`, `until`, `since`, `once`, `always`, `eventually`, `var`, `steps`. A code name that collides gets a trailing underscore.
- *(old form; in the new form see rules.md K4: steps = requests + 1)* **Let traces end.** Without a step where nothing happens and a goal that ends in it (`always 停` from some point), an instance carries unrelated trailing steps, and a lasso can make an earlier step stand in for a later one. Use `once`/`before` for "earlier", not position in the loop.
- **Exactly these conditions.** When asking for a case where two conditions hold together, also require that the others do not, or the instance will lean on a third.
- **A premise hides cases.** Something written as a `fact` cannot be violated, so no scenario will ever test it. If the program is supposed to refuse a bad configuration, the bad configuration must be possible in the model and refused by an action. Use facts for what the world is, not for what the program must enforce.
- **The empty set is inside everything.** `库.态[t] in 已关闭 + 已作废` is true when `t` has no state at all. If "has one of these states" is meant, write `some 库.态[t] and …`.
- **Do not end your turn on a solve that is still running.** Run long solves in the foreground with a long enough timeout, or wait for them before you stop. A solve left in the background when your turn ends finishes with nobody to collect it; one run lost thirty-nine minutes that way.
- **A solve that hits the time limit is reported as unfinished, never as holding.** The scripts stop a solve after 900 seconds unless told otherwise (`--timeout`; `refine.py` allows 1800). When a check you know to hold shows as 没查完, raise the limit for that run.
- **A refinement check over whole traces that is slow is rewritten as one step from any state** (`architecture.md`, "One step from any state") before anything else is tried. In the worked pair that took twelve assertions from 776 seconds to 49.
- **A check too big to finish is split by answer before it is shrunk.** One refinement assertion per entry that does not finish can be written as one per entry and result (`架.入' = POST_events and 架.ret' = c429 implies …`), each with the bound it needs. Write down any bound you had to lower and what it no longer reaches.

## Reading an instance

`scripts/instance.py` gives a list of states; each state maps a field name to its tuples, and every tuple starts with the atom the field belongs to. The step record's fields at state *i* describe the step that led into state *i* (old form and architecture model). In the new form a request is present at state *i* and takes effect between *i* and *i*+1; per-state membership of `var sig`s (requests, used slots, switches) is under `成员`, and `scripts/steps.py` prints an instance state by state. When two sigs have a field of the same name, both are keyed `sig.字段`. Atom names have their `$n` suffix handled by one rule stated at the top of the script; the full format is there too. Use the script's output, not the XML, so every reader agrees.
