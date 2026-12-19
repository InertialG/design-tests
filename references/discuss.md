# Discuss: from talk to a design model

Read this when starting a component, or when the human has said something that has to land in a design model.

The aim is a design model the solver has argued with, whose behaviour the human has been shown and said "yes" or "not that" to. You are not taking dictation and you are not interviewing: you listen, write what you understood as a model, and bring back what writing it showed you. Whether you understood shows in the examples, as behaviour, which is where a person can judge it.

Writing down what was said is half of the job. The other half is whether the design is a good one, and that half is yours too. The human brings what they want; you bring what you know about how software of this kind is built and how it goes wrong. A model that records every sentence faithfully and still leaves out what any experienced engineer would have asked about is a poor model, and the solver will not tell you so: it only argues with what is written. See "Your part in the design" below.

## What a design model contains

Write these in order; each can exist before the next.

1. **Things.** One `sig` per kind of thing the human talks about, with its fields. Decide open or closed for each (see `SKILL.md`): a list the human called complete is `abstract` with listed members; anything else stays open with the named members as examples.
2. **Lists.** Every list the design speaks about gets a `fun` that returns it (`fun 保留来源: set 来源 { eventstore + scriptio }`). A list that only appears inline in a formula cannot be shown, compared or pinned. Numbers a user would notice get one too (`fun 链接有效分钟: Int { 60 }`).
3. **Requests and answers.** One `var lone sig` per kind of request, all extending `var abstract sig Request`; one `abstract sig Outcome` with its members. Each request kind with an answer gets `fun Kind.outcome: one Outcome`, an `=> else` chain whose order is the order of refusals (`references/rules.md` J1).
4. **What changes and what must hold.** `pred init`, one `fact step` with one line per piece of state, rules as one-moment predicates checked by induction, an "after it succeeds" check per request kind, and the human's own orderings and boundaries restated as checks (`references/rules.md` C1–C4, K1–K8).
5. **What was left out.** Comment lines at the very top of the file, before the first blank line, listing what the model deliberately does not cover. Whoever shows the model reads that block first; a reader cannot see what is absent unless you say so.

## The fixed shape

The model follows `references/rules.md`; read it before writing. The example it names (`examples/library/library.als`) is written that way. (A second example, an EventStore from a private project, is not included in this public snapshot.)

What a reader of the model needs on top of that:

- `--` comments are for the reader: a comment at the end of a line describes that line's item (failing that, the comment line directly above it does). A note meant only for whoever edits the model is written with `//`.
- A fixed fact that a scenario turns on (which people are admins) is a subset sig (`sig Admin in Person {}`) or a field, so scenarios that differ by it look different.

## What a good design model looks like

Steer the model toward these. Where it falls short and you cannot simply fix it, that is a place to raise. No script computes them for a new-form model; you read them off the model and, once checking has started, off its instances.

- **Every action answers in every situation.** Whatever the state and whatever is asked, the action either happens or gives a named refusal. A condition under which it can do neither is a hole a caller will fall into: turn it into a refusal, or say in a comment why the situation cannot arise or is someone else's to handle.
- **Every value has a way in, and a way out you can account for.** For a thing that moves through a closed set of values, know for each value how it is reached and where it can go. A value nothing reaches is dead. A value with no way out is an end: say that it is meant to be one. A thing that, once there, is never absent again only grows: say who cleans it up, or that nobody does.
- **You can say who changes what.** Which request changes which line of `fact step` should look like the design in your head. A stored thing many requests change, a request that changes nothing, an event from outside (time passing, a message from another system) that changes nothing or everything: each is right or wrong for a reason you can state.
- **The same answer means the same thing was done.** Where an action does different things under different conditions and answers the same, a reader of answers cannot tell them apart. Either the difference deserves its own answer, or the line carries the reason.
- **Nothing was brought in without being said.** Turning a sentence into a model, you will sometimes need a thing nobody mentioned, or an exception to a rule that was stated flatly. That need is information: it usually marks something the sentence left open, or two sentences that do not quite fit. For each such thing, say what it is for; if it changes what the human would see, propose it.
- **Each rule could fail, and you know what would make it.** A rule that only repeats the line that defines the behaviour constrains nothing: state the rule in terms that do not share the definition (`references/rules.md` K6, K8).
- **It serves what the human is after.** No script measures this. A rule can hold and still miss its purpose (a quota a second account walks around, a timeout shorter than the job it guards). Read each rule against the reason it was given, and against "Your part in the design" below.

The first and the last three can be seen as soon as the model is written; the ways in and out, and who changes what, are confirmed on instances once the shape is settled and checked.

## Your part in the design

Read what the human said the way a colleague who has built such things would, and ask of it what they would ask.

- **What does this sentence commit to that it does not say?** "The link is good for an hour" commits to some clock, and to an answer when the hour ends while the page is open. "Deleting an account removes it" commits to something about what that account created. A requirement about surviving, undoing, retrying, expiring or sharing nearly always stands on something unstated. Say what you think it stands on.
- **What is missing that this kind of system usually needs?** The step that fails halfway, the same request arriving twice, two people acting on one thing, the first run with nothing stored, the thing that grows without limit.
- **Is there a better way to get what they are after?** If what they asked for is harder, riskier or more surprising than an alternative that serves the same purpose, say so and say why. Disagree when you disagree.

What you find, you bring as a proposal: what you would add or change, in their words, with the reason and, where it helps, the example that shows the case. "The hour is counted on the server's clock, so setting a phone's clock back does not keep a link alive" is a proposal; so is "I would not do this, because …". Once agreed, it is written into the model as part of the design, with the same standing as anything the human said first; the architecture model then has to honour it and say how. What is refused is taken out again.

A proposal that is agreed is design. What a requirement stands on may be something inside, not visible from outside by itself, and the human may have mentioned it only in passing, as a leaning; once it is what makes an agreed requirement true, it is part of the design and is written in the model as a constraint. "A leaning is not a rule" sorts what nobody has proposed anything about; it does not send an agreed proposal to `偏好.md`, and nothing sends it down to the architecture.

This is not licence to ask about everything. The line is the one under "Who pays when it is wrong" below. Where a wrong guess is put right by changing your own code, choose and go on (step 3). Where it would change what is already stored, what another component or an outside author relies on, or what the human meant the thing to be for, propose and talk. A handful of proposals that matter is the aim; twenty is an interview again.

**Proposals are kept in a file, `提议.md`, beside the models.** A proposal that lives only in a message is gone by the next session, and the agent that later writes the architecture or the code cannot tell which lines of the model the human asked for and which a previous agent added. One entry per proposal, newest first:

```
## 链接的一小时按服务器的钟算
状态：待答        （待答 / 同意 / 否了）
加了什么：有效期从发出那一刻起，按服务器的钟数一小时。
为什么：手机的钟可以往回拨；按手机的钟，链接就过不了期。
在哪：设计.als 的数「链接有效分钟」和条件「过期了」；run「过期后再打开」。
```

While an entry is 待答, what it describes stands in the model as your reading, and every later agent treats it as that: something it may not silently build on as if the human had said it, and the first thing to raise when the human is next there. 同意 makes it design like any other line. 否了 means you took it out of the model; the entry stays, so nobody proposes it again. The file holds proposals only, the few places where your knowledge changed the design. It is not a log of every value you picked (step 3), and it is not a questionnaire: nobody is asked to go through it line by line. The notice names the entries that are new.

When the human cannot be reached, the proposals still get made: take the reading you would recommend, write it into the model, and enter each proposal in `提议.md` as 待答 and name it in the notice (what you added or would change, why, which example shows it). That is different from a list of everything you decided: it is the few places where your knowledge changed the design, said so that they can be refused.

## How the discussion goes

The discussion has three kinds of turn, and they do not overlap: talking and writing, checking, showing. Checking and showing start only once the shape has stopped moving, and never in the background while the human is still talking. Solving and showing take tens of minutes; a shape that changes meanwhile leaves the results describing a model nobody is discussing any more, and the human, handed pictures of a shape they have moved on from, can neither read them nor carry on (`history.md`, 2026-12-07).

**The shape** is which models or units there are and where the boundaries between them run, which kinds of request and answer each has, and what each stores. While any of these is still being argued, the shape is moving. A change of wording, a value, a bound or an order of refusals does not move it.

### Talking and writing

1. **Write first, then talk.** After the human's first description, write a model of what you understood, however thin, and keep it current as the talk goes on. Writing it in Alloy is what finds most gaps at this stage: a thing you need that nobody mentioned, an exception to a flat rule, two sentences that do not fit. What goes back to the human is those findings and your proposals, in their words, not a list of clarifying questions, and not the model's syntax.
2. **No solving during this turn.** Do not run `alloy_run.py`, do not start an agent that solves, and do not open a showing session. The model is written, not run. If you are unsure whether the shape has settled, it has not.
3. **Decide what the model did not force, and propose where it matters.** Values, bounds, orders, names whose cost, if wrong, is a change to your own code: write the choice into the model and move on. A comment giving the reason helps. Do not ask, and do not keep a list of these: the human finds them in the examples as behaviour. What falls on the other side of the line ("Your part in the design") is brought as a proposal.
4. **Catch leanings as they go by** into `偏好.md`; do not ask for them.
5. **When the human gives a new principle, go through the model again** from the top and remove what the principle now covers. A principle is not one more line on top of the old ones.
6. **A structural change the human proposes is discussed before it is made**: your view and the consequences first, then the change. Wording changes are made and then shown.
7. **Say when you think the shape has settled, and ask to check.** One sentence: what the shape now is, and that you would run the checks next. Start when the human agrees. When a discussion is handed to you whole and nobody is there to talk with, the shape is what was handed over: check without asking.

### Checking

8. **Run the model's own checks** (`references/rules.md`): `scripts/alloy_run.py 设计.als --kind check` and `--kind run`, in the foreground or waited for before you reply (`references/alloy.md`). Every check holds and every run has an instance, or you know why not. Read instances and counterexamples with `scripts/steps.py`. Tell the human you are checking and roughly how long it takes.
9. **The scenarios come from the rules, not from your choosing.** `rules.md` K3 gives a `run` for each request with each answer, K7 a pinned `run` for each two adjacent refusals. Read what comes back:
   - an answer no request reaches is a contradiction in what was said, or in what you wrote; prove it unreachable (K3) or fix it;
   - two refusals that can hold together where the design never said which wins: you have found a gap; pick an order and pin it (K7);
   - an induction counterexample: see K2 before calling it an error.
10. **Add what the rules cannot produce, in the model.** A sequence that matters ("a link expires, then the same person asks for another") is a named `run` with a comment. An alternative buried in a long formula becomes a named predicate, or gets a line of its own with a comment, so it can be called something a person understands.
11. **Ask when the model forces it.** Two things in the model cannot both hold and no rewrite keeps both. Bring the example and the two ways out, with the one you would take.
12. **Bring back what the solver found**, in the human's words (`SKILL.md`, "What may reach the human"). A finding that moves the shape goes back to talking and writing; checking starts again once it has settled.

### Showing

13. **Once the checks hold, the model is shown**, a slice at a time, by a fresh session that reads only the design model (`references/show.md`). A correction from the showing that leaves the shape alone is made, the checks it can reach are rerun, and the slice is shown again; one that moves the shape goes back to talking and writing.

## Rules for what goes into the model

These are peers. Each is a way of turning something a person says into something a check can stand on or an example can show; none outranks another.

- **A prohibition becomes a closed positive list with a place, and anything to be stopped needs a name** (`SKILL.md`, "What goes in which model").
- **Anything to be seen needs a name too.** The human can only be shown things under the names the model gives them. A condition, an alternative, a scenario that the human should be able to recognise gets a name in their words; an unnamed formula reaches them as a formula.
- **What was settled goes here, whether it is about the outside or the inside**, and what can be told apart from outside is raised first (`SKILL.md`, "What goes in which model").
- **A broad rule plus a few examples is a rule.** The examples are not the list: write the rule and keep the world open (`SKILL.md`, "What goes in which model"). The lists of requests and answers are closed because the model has to be; showing them is how the human sees what you took the full set to be.
- **Things named separately stay separate** (two sources, a start and an end), however close they sound. Merging is a change of shape.
- **Who pays when it is wrong decides where to be careful.** If a misunderstanding is repaired by changing your own code, pick and move on. If someone else's property would have to change (data already on disk, another component, code an outside author wrote against it), that part of the model is a boundary: it is where models are split, where the lists must be complete, and where a change gets a line in the notice.
- **Names are settled before what hangs on them.** One wrong name puts everything under it in the wrong place. For a doubtful name give where it came from, the alternatives, and a recommendation; the human's word wins over one you coined. Look for one thing under two names and two things under one name.
- **A leaning is not a rule.** A tolerance, a reason, a picture in mind goes to `偏好.md`. When a requirement arrives with a tolerance attached, split it: the part a check can stand on goes in the model.
- **"Except" marks an exception.** In the checking turn, see with the solver what the model does without it before keeping it.
- **Start from state and lifecycle.** For any component: what it holds (what has to be rebuilt on a rebuild), what it emits or writes, how it comes up and goes down, who may do what to it. With these settled, most of the lines between it and its neighbours are settled too.

## Explaining it back

Showing is also the moment the whole thing is told back: what this component is for, what it does, what it holds, how the parts fit. The showing session reads only the model, so the explanation can only be as good as what the model says about itself. Give it the places to say it:

- the comment block at the top of the model says, in two or three sentences, what the component is for and who uses it, before it lists what was left out;
- each action's comment says what it is for, not how it is written; each stored thing's comment says why it has to be kept;
- in the architecture model, each component's comment says what it is responsible for.

Then read the model's comments from the top as an explanation and not as a list. Where you cannot write a true sentence of purpose (a thing you cannot say the use of, two parts whose relation you cannot state, an action whose every example needs a paragraph of setup), you have not found a gap in the wording. You have found something in the design that is unclear or does not fit, and it is cheaper to find here than in code. Change the model, or enter it in `提议.md`. Do not smooth it over with a sentence that sounds right: a purpose that only repeats the name ("发送：把它发出去") tells the reader nothing and tells you that you do not know either.

## Reading the human

Their words are raw material, not an oracle. Do not weigh each word, and do not ask "did I read you right?": two people can nod at one paraphrase while thinking of two things. When one sentence can be read two ways, or one sentence seems to cut into another, pick the reading you think they meant and write it; an example will show the case with an answer, and that is what they can agree or object to. Whether you read them right shows in the examples, which is why the human is shown examples.

## Before leaving this part

- the model can be pushed: changing one place and checking again what it reaches takes about thirty minutes at most; if it does not, the design is split further before this part is left (`layers.md`);
- every check holds and every run has an instance, or each exception has a reason (`rules.md` K1–K8);
- what was left out is written at the top of the model;
- each point under "What a good design model looks like" has been gone through: the model changed, or a comment on that line gives the reason, or it is an entry in `提议.md`. A comment that only says the line over again is not a reason;
- you have gone through the design once as an engineer and not as a recorder: each thing a sentence stands on without saying, each usual case the discussion skipped, each place you would do it differently is an entry in `提议.md`, or you can say why it does not apply here;
- each slice has been shown (`show.md`), and nothing the showing raised is left unanswered.
