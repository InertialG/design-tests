# Showing the design model to the human

Showing is a turn in the discussion, not a gate at the end of it. The human looks at what the model does, says what is off or asks what happens in some case, the model changes, and the part that changed is shown again. It starts once the model's shape has settled and its checks hold (`discuss.md`, "How the discussion goes"), and then happens as often as the discussion needs, one slice of behaviour at a time ("how an event becomes a task"), never the whole model at once.

Tried once, on one slice of one component (2026-12-05, `history.md`); treat what follows as a first version.

## Who shows

**A fresh session with a clean context.** Not the session that wrote the model, and not a subagent of it: a subagent cannot talk with the human, and this is a discussion. It is given the design model and the solver, and nothing else: no discussion notes, no proposals file, no account of what the author meant, no warning about where the model is awkward.

Why clean: it then says what the model says, not what its author believes it says. Where it misreads, the model reads badly, and that is a finding. Where it has to work around something to make an example sensible, the model has a gap, and that is a finding too (rule 6).

**What the discussion is about is the design model**: its behaviour, case by case. A correction the human gives is made in the model (`rules.md`, checks rerun), and the affected slice is shown again; a correction that moves the shape stops the showing until the talk has settled it again. Nothing is settled in the showing itself; it is not a second description that can be agreed to in place of the model.

## What is fixed

These hold every time, whatever form the showing takes.

1. **Every fact shown comes from the solver.** Each example is first written as a `run` that states the situation only; the answer is not pinned in it. The answer and what changed are read from the instance and written down as found. Note what you expected above each `run` before running it; where the solver disagrees, the solver stands and the miss is reported.
2. **The drawing recomputes the answer.** Whatever script lays out an example walks the request's order of checks on the instance itself and stops if it does not arrive at the answer the solver gave. The "because" beside an example is the outcome of those checks on that instance, not a sentence you wrote.
3. **Look at your own output before sending it.** Render to PNG and read it. `ffmpeg -i x.svg x.png` works where ffmpeg is built with librsvg, and ffmpeg's concat demuxer turns numbered PNGs into a GIF; neither needs a browser. What you cannot see yourself is not the main thing you hand over.
4. **Say what you added.** Names given to the things in an example, the story around them, captions, what is drawn where: list them. They are yours, not the model's.
5. **Two attachments, every time.**
   - *Where it may not be what you expect.* Go looking for behaviour the human would not predict from the main line: a sequence that ends somewhere odd, a comment and a formula that say different things, something the model does not promise. Each with its example, run, and a question. This list is where problems are found. A main-line picture that matches what the human expected only shows that both mean the same thing by the words; it does not show the model is right.
   - *What was not shown.* Requests, answers and rules inside the slice that no example touched.
6. **Report what you worked around.** Every constraint you added beyond `inv` to get a sensible example (each one is a state `inv` allows that cannot happen), and everything present in the instances that you left out of the showing (each one may be content the slice does not need). Whoever briefs the showing session does not tell it where these are; it reports what it ran into.
7. **Structure is checked separately, by the agent.** A showing made to be understood smooths over how the model is written. What each request reads and writes, instances drawn whole with nothing left out, declarations with no comment: these are read by the agent that maintains the model and come to the human as a few findings, not as pages.

## What is left to judgment

Which slice. The form: prose with tables, a diagram with state on one side and what happens on the other, a sequence of frames, a GIF. How deep. What the things in an example are called. Labels in a picture may be the model's own English identifiers, with the explanation beside them in the human's language. When the human says a spot is unclear, redraw or enlarge that spot.

What has worked best so far: state drawn as a few boxes that stay in place (configuration, events, the component, what it has produced), one colour per configured thing carried through everything that refers to it, and one step split into frames: what arrived, the checks ticked off in order until one fails, the answer and what appeared. The drawing code is written for the slice; it does not carry over to another component.

What did not work: laying out the model or an instance mechanically (tables, cards, a sequence diagram, declarations with their comments). The things in an instance have no names and no story, and opening them up yields formulas.

## How to know it works

Take a model with a planted error and show it the same way; see whether a reader who does not know about the error finds it. A showing that only ever agrees with the model is decoration.
