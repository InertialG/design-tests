# Layers: splitting a design, and what the pieces promise each other

Read this when a design is bigger than one model can carry: a solve that will not finish in minutes, a component that does several unrelated things, or a system of several components. Read it before writing the second model of a project, not after the first one has become slow.

**Where this stands.** This was carried through once, on one project (a system layer, six components, 27 units), written top-down after a first pass that did it bottom-up and was too slow. Nothing in it has been carried on to an architecture model or to code. The checks it asks for were done there with scripts written for that project. A second project (one component, five units that already had design models, architecture models and code) later put a layer over existing units and checked every sentence one unit takes from another with `scripts/seam.py`; that route is the section "A layer over units that already exist". The sections say which parts were measured and which are not settled.

## Why split

The method lives on quick turns: change one thing, see what the solver says, change again. A turn that takes hours stops being used. So a design is split until a turn is cheap.

- **A turn is: change one place, check again everything the change can reach.** Aim for about thirty minutes on an idle machine. Where one turn took 84 minutes and about three hours for two components written as one model each, the same components split into four and seven units took 10 and 32 minutes.
- **Do not start a solve you expect to take more than five minutes.** Look first (the unchanged model gives the seconds per check). A pass that will take longer is a sign that a split is still missing, and running it anyway only spends the time.
- **Slow means tangled.** A model takes long when each check has to carry everything at once. Making it faster by untangling it (a unit that reads and writes only its own data, a check that carries only the promises it uses) is the point. Making it faster by giving it less room is not: a scope too small makes every rule hold and finds nothing (see "A scenario that goes through" below).
- **Measure on an idle machine, one model at a time.** With three agents solving at once the same check took two to three times as long, and conclusions drawn from those numbers were wrong.

Splitting belongs to the discussion: a split is a change of shape, so it is settled in talking and writing, and the times above are measured in the checking turn that follows (`discuss.md`, "How the discussion goes"). The discussion of a design is over when the human has nothing new to add, nothing in the models conflicts, and the models can be pushed through the solver inside the times above. A design that is agreed but cannot be solved is not finished.

## The order: from the top down, the same at every layer

1. **Start from the description of function and behaviour that the layer above gives this one.** At the top, that is what the human said about the whole system. Below, it is what the layer above promised on this part's behalf and what it requires of it.
2. **Find where it comes apart.** The recommended way is to follow the data: what comes in, from where and in what form, what is done to each kind, what comes out, what is kept. (What "data" is depends on the project: stored records, configuration, requests arriving over a wire are all data here.) It is a way, not the only one; the aim is parts that are small and whose boundaries are clear.
3. **Cut into units, and decide how fine by size.** Use the times above.
4. **Write this layer's model.** In it the units appear only as what they promise and what they require. No unit's actions are in it. The words the units share are defined in it, once.
5. **Repeat inside each unit** until a unit is small enough to write with its actions, in the fixed shape of `rules.md`.

Do not go the other way (write each component in full, then cut it, then build upward). Tried first, it gave upper layers that needed words the lower models did not have; of one component's six promises only two could be used from above. Written top-down, every promise the upper layer gave was proven below word for word.

How to cut is derived from the description; that a cut is needed is not. You do not wait for the human to mention a boundary before drawing one. What the human is shown is still function and behaviour first: nobody arrives at a discussion knowing what the data is, so a page that opens with "these seven kinds of record, these four parts" loses them.

### Where a cut goes

For each unit you are thinking of, list what it reads and what it writes.

- **Units that read the same things are not separable there.** One unit was cut in three by action; the cells to solve went from 310 to 257 and no check got faster, because all three still had to know the whole state of the same object. Units cut where the data divides got faster by an order of magnitude.
- **What passes between two units is data too.** A request and each of its possible answers are listed in the shared words. Two neighbouring components each proved everything asked of them and still did not fit together in two places, both times because an answer one relied on was not in the shared words, so no promise could mention it.
- **Know how the unit below reads and writes before stating what it may assume.** A requirement phrased for a route the lower unit does not use is a requirement nobody can use.

## What a cut produces: the contract

The layer that makes the cut holds, for each unit:

| | |
|---|---|
| what it owns | the data only this unit changes |
| what it reads | data others own that it looks at |
| what it exchanges | the requests it takes or sends and the answers to each |
| what it promises (承诺) | a relation between one state and the next that every step this unit takes keeps |
| what it requires (要求) | a relation between one state and the next that every step taken by anyone else keeps |

All of it is written in the layer's shared words and nothing else.

**Promises and requirements are relations over a single step.** That is what lets units lean on each other without the argument going in a circle: if every step so far kept every promise, the next step, whoever takes it, starts from a state where all requirements have held, and the unit taking it keeps its own. "Sooner or later it answers" is not a relation over one step and cannot be a promise in this form; see "Not settled".

A unit may promise more than the layer above asked for: a rule of its own, or something a neighbour needs. Nothing requires every promise to trace back to a sentence from above. What is required is the other direction, below.

## What has to be shown

| Shown where | What |
|---|---|
| in the unit's model | each of the unit's promises holds on every step, given its requirements on the steps others take |
| in the layer's model | each requirement of each unit follows from the promises of the others (and the layer's invariant and ownership) |
| in the layer's model | each promise the layer above gave this part follows from the units' promises |
| in the layer's model | each line of the layer's invariant is kept by a step |

and, checked by script and not by the solver: every promise has a proof somewhere, every requirement has someone supplying it, and the shared words in a unit's model are the layer's own, unchanged.

- **Each check carries only the promises it uses.** A layer check whose premise is "every unit behaves" is as heavy as the whole layer and, when one promise is taken away, cannot say which conclusion depended on it. Write the premise as the few promises that conclusion needs; if you gave too few the solver shows a counterexample, and you add what it points at.
- **In a unit's model the steps of everyone else are one action, "outside".** It changes nothing the unit owns, and otherwise may do anything the unit's requirements allow.
- **A scenario that goes through, at every layer and in every unit, and it counts as a check.** Each request has to be seen reaching each answer it can get, and one that cannot is a failure, not a remark. In a unit these are the `run`s `rules.md` K3 asks for; a layer's model has no actions for the rules to read, so there you keep a `run` for each. Two kinds of emptiness are caught by nothing else. A rule can hold because the scope cannot reach the case (a table given two rows where the chain needs five; a field declared `lone`; a type narrower than the design; a new input put by mistake among the shared premises): this happened no fewer than seven times, once costing a 176-minute pass. And every rule here says what must not happen, so an answer that has silently become unreachable trips none of them.

### Shared words

- **Defined once, in the layer that makes the cut.** A unit's model begins with the part of them it uses, taken over without change: fewer is fine, altered or added is not. Have a script produce that part or compare it line by line; copies made by hand drifted in the first pass, and most of the mismatches found between components came from there.
- **Cut the words along the same seams as the units.** If the shared data is one large table and every unit derives its state from it, every solve in every unit carries the whole table: single checks went from 3 to 7 seconds to between 13 and 199. Where you can, define the shared data as the several relations the units actually read and write.
- **When the large table itself is the thing the design is about** (it is what users or other systems see), let each unit read and write its own relations and define, once, in the layer, how those relations are computed from the table. That brought the same checks back to 7 to 14 seconds. Know what it leaves open: that writing to the unit's relation is writing such-and-such to the table is then a definition, not something proven. List it as open until an architecture model gives it a place.

### Limits and prohibitions need a gate

Every limit and every "never" that someone asked for needs one place that stops it: a proven promise at the lowest place that can keep it. Go through them sentence by sentence and name that place. A sentence with none is a finding, and loosening cannot make it: it only changes what is written.

- When one unit is the only one that changes what the sentence limits, its promise is the gate. Do not state it again in the layer: deriving the same sentence there from that one promise proves nothing more.
- When several units each change part of it, none of them can promise it. The layer that cuts them states it and derives it from theirs.

When a unit promise is taken out by hand (`loosen.py`, which did this by rule, is paused), one that can be removed without any layer check failing is one of three things, and you say which:

- a rule of the unit's own, or a gate it keeps alone: fine;
- its part of a limit that takes several units and that the layer never stated: state it there;
- something the layer's ownership already guarantees: redundant, remove it or say so.

A layer check no removal trips stands on the invariant and on what "outside" may do alone, or on a single requirement: look at which, as for any assertion nothing trips (`SKILL.md`, "What a check is worth").

## When the layer below pushes back

It will, and that is the method working: one promise was sent back three times before it was right, and three things the upper layer had left out were all found by the units below.

- **When a unit cannot prove what it was given, or needs something it was not given,** it writes the missing piece as a named temporary premise in its own layer, and adds a line to a table of pending changes kept beside the upper layer's model. It goes on working. A temporary premise is never the final state.
- **The upper layer is changed by whoever holds it,** from that table, and the units that used the premise replace it with what they are now given.
- **The upper layer adds; it does not rename.** A round that renamed shared words made every result below it worthless; later rounds that only added cost each unit about ten minutes.
- **Before adding a name above, check it against the names already in use below,** or give upper-layer names a prefix. One collision forced a rename in five units.
- **Plan for a second round.** A first upper layer that no lower layer has yet worked against collected over twenty pending lines within hours.

## A layer over units that already exist

Tried once, in the second project: five units each written with their own words, each assuming things about its neighbours as facts. One of those facts was false and was used for a day; nothing in any model could have said so, because a fact only narrows what the solver looks at. What was done there, and what it gave:

- **Each unit's assumptions about a neighbour are named sentences in its own words** (`rules.md`, C6). A sentence that cannot be lifted out (a neighbour's behaviour folded into a line of the unit's own step) cannot be checked; that was the largest part left unchecked until those lines were split.
- **A seam check takes such a sentence, unchanged, to the neighbour's design model.** `scripts/seam.py 接缝.json` builds one file per seam: the neighbour's model without its commands, a hand-written vocabulary (`fun`s saying what each of the user's names is in the neighbour's model), the sentence taken by name from the user's model, `check { inv implies 那句 }` and a few `run`s showing the premise is not empty and the vocabulary has content. Neither model is edited. `--status` says whether each file is still what the models produce now, whether that file was solved and held, and which named assumptions no seam takes. Where a seam needs a premise besides the neighbour's `inv` that the user side must supply, write it as `hyp` and give it its own seam in the other direction, with the same text.
- **The layer's model is small: each unit is only its outputs this moment, given by the environment** (called or not, what it answered, what it wrote), **plus one promise predicate that bounds them**, assumed as a fact. Each promise predicate is then taken by a seam to that unit's own model and checked there; each unit's assumptions about the layer are taken up and checked on the layer's model. Who owns a piece of state that more than one unit keeps a copy of is written at the top of the layer's model. There, a layer of about 120 lines checked 14 properties that held only together, and the three places where units assumed each other in a circle (each one assumed the others stop) were each checked on the layer.
- **What it saves.** A unit's insides can change without the layer being rechecked, as long as that unit's seam still holds: the only place in that round where rechecking really followed what a change could reach. The whole layer took 47 seconds, eleven seams together about two minutes; a false sentence planted in each seam was caught every time (20 of 20).
- **What is left for a person to read is the vocabulary.** Where a mapping decides something (the neighbour's "in use" is taken to be this unit's "active"; an answer that never came back is taken to be "not written"), mark it `【对应】`. Those few lines, not a table of assumptions, are what the human is asked to agree to; `seam.py` counts them.
- **A seam declares which of the giver's checks it uses** (the form to write from 2026-12-13; the whole-model form above still runs and is being replaced). holo's words: "for a component, a fact draws the outer boundary and a check is its promise to the outside; the promise becomes another component's fact, and a seam makes sure every fact has a check behind it. Each component first has its own checks; when another needs them, that is the seam, it looks for which checks it can use and declares them." In `接缝.json` the seam gets `"uses": [check names in the giver's model]`. The generated file then holds only the giver's declarations (sigs, `fact world`, and the `pred`s and `fun`s the seam reaches), never its `fact environment` or `fact step`; the premise is the conclusion of each used check, taken from its text (`inv implies C` gives `C`; `inv implies after P` with `P` an item of `inv` gives `P and after P`; `inv and R implies C` gives `R implies C`; a check without `inv` in its premise is refused); the conclusion is the user's sentence. So a change to the giver's rules reruns only the giver's own checks, and the seam is solved again only when the text it contains changes: a used check, the functions those mention, the user's sentence, the vocabulary. `--status` also requires every used check, and the giver's induction checks behind `inv`, to hold for the giver's current shape (`--solve` runs the ones without a result on the giver's model). A seam whose scope is wider than a used check was proven at says so; the wider part is unchecked. Each such file also gets `run seam_premise`, the premises alone, because with the rules gone the promises could contradict each other.
  - Finding the checks: put them all in, see it hold, then drop one at a time. The minimal set depends on the order, so first look for one check that says it directly. Tried on two seams in the second project: of 18 sentences, 15 held from checks that already existed, each in one to two seconds, some needing four or five checks together; the other 3 showed a promise the giver had never written. That is the gain, not time: there, a unit's own checks and refinement took about 730 seconds and thirteen seams 68.
  - `runs` in such a seam show that the vocabulary has content under the premises, at one moment. Whether it can be reached from the start is the giver's own `run`; move the old `seam_reach` scenarios there.
  - The promises a seam most often lacks are about moments a unit's own checks do not name: no request at all, a request refused, a request of a neighbour. `rules.md` K9 asks for them.
  - **A sentence rests on whichever component's checks say it, not on the one it was heard from** (holo, 2026-12-13: a seam's "main job is to make sure every fact has something behind it; where that comes from is not the seam's business"; it need not be "an actual connection between two components"). So there is no separate case for a relayed assumption: the reading client's "the table only grows" is its own assumption about storage, and the listener that takes the same sentence from the reading client puts it on storage's checks directly. One `靠X` predicate can therefore be split: `"sentences": [1]` or `"except": [1]` in a seam takes only those sentences (counted from 1; a new line outside brackets starts a sentence, a line ending or starting with an operator continues one), each part goes to the giver that says it, and `--status` counts a predicate as taken only when every sentence has gone somewhere. Two seams between the same pair then need a `"name"`. Numbering moves when the predicate is edited; for a `靠` predicate nothing goes unchecked, since whatever sentence a number now picks is checked and the count catches the one left over. For `fact environment`, which is not counted, a moved number silently drops the sentence it used to take. Tried in the second project on six seams, three of them sentences that had been relayed (`Stored` only grows, readers only see what authorisation allowed): all held directly on the source's checks, each in about a second, and the reading client's copy of an environment assumption as a promise could be withdrawn.
  - **`"uses": []`**: the sentence follows from the giver's declarations and function definitions alone (an answer that is defined to be empty unless given). The check is `seamAssumed` with no premise, and at least one `run` must show the vocabulary has content. In the second project five seams were of this kind.
  - **A sentence from `fact environment`** can be taken the same way (`["fact", "environment"]` with `sentences`), when it says what another component does (the reading client's "answers come only when asked"). Such sentences are not listed as untaken when no seam takes them: `environment` also says what the outside does, which nobody promises. Seen there, not settled: three of the checks written for seams in that round restate an assumption in the giver's own `fact environment`; neither `uses` nor K9 notices that.
  - Draft configurations that each have their own `out` rerun the giver's checks each time; `"giver_results"` points them at one shared place (results are keyed by shape, so sharing is safe).
  - Name: holo finds "seam" misleading for this, since it is not a connection between two programs; the second project calls these files 依据 (grounds). The script and this page still say seam; `code.md`'s "Seams", which compare code across a real connection, are a different thing.
- **Overlap does not have to be untangled first.** Where the layer's model and an existing unit both describe the same thing (there, starting and stopping), take each side's sentence to the other and check both; whether to split it can wait.

Where this meets the top-down order above: there the layer's shared words come first and units take them over unchanged, so no vocabulary is needed. Here the units came first and the vocabulary stands in for the shared words. A vocabulary line is a definition, not something proven, exactly like a relation defined from a large table (see "Shared words").

## Carrying the split forward

The split is part of the design. The architecture model keeps the same units, because the promises at their boundaries need a place in the code, exactly as a prohibition does. Where the implementation cannot keep a boundary, that is a mismatch to report against the design model, not something to route around in the architecture.

## Not settled

- **A scenario across units.** Promises are coarser than actions: the layer's model can produce a trace that respects every promise and in which one step does what no action of that unit can. Nothing yet assembles a real cross-unit scenario from the units' own models.
- **How a layered design is shown** (`show.md`). The order is settled (function and behaviour, then data paths, then the split); scaffolding such as "outside" and ownership is not shown.
- **"It answers in the end."** Nothing here checks that what should happen does happen; the scenarios above only show that it can.
- **The layer becomes the heavy part.** With units small, one component's layer took 17 minutes to loosen, longer than any of its seven units. Probably a layer with that many units is itself missing a layer; not tried.
- **A seam rests on the neighbour's own invariant.** The check is `inv implies 那句`, so the user side still owes "the state I hand over satisfies that invariant". It was covered once by a seam in the other direction; there is no general way yet.
- **"A unit nobody called does nothing"** is a fact of the layer's model that nothing checks.
- **Nobody checks the vocabulary itself.** Only planting false sentences shows that a seam is not passing for an empty reason.
- **Names for the checks.** The one project used `守_` (a unit proves its promise), `供_` (the layer shows a requirement is supplied), `推出_` (the layer derives an upper promise), `保持_` (an invariant line is kept), `缺_` (a temporary premise). Use them for now; no script in `scripts/` reads them.
