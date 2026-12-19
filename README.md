# design-tests — an archived research record

**Status: archived.** This is a one-time public snapshot of a research project that ran from October to December 2026. It is not maintained, does not accept issues or pull requests, and has been superseded: the work continued in a private project. Treat it as a lab notebook with working code, not as a tool to adopt.

The write-up of what came out is **[RESULTS.md](RESULTS.md)** (in Chinese). Most of the material in this repository is in Chinese. The agent-facing `SKILL.md` and parts of `references/` are in English.

## The question

Can an LLM agent turn a person's loosely stated idea into running code without quietly changing what the person asked for? The attempt here is to put a *design model* between the discussion and the code. An agent writes the model while it talks with the person, mechanical tools check the model, and tests derived from the model check the code. The person only has to look at behaviour, never at the model's text.

Three forms were tried in turn:

1. **Structured propositions and trees** (Oct 2026): requirement sentences organised into trees, with derivation rules. This was dropped because the agent generated more material than a person could review. See `history.md` (oldest entries at the bottom), `hypotheses.md` and `catches.md`.
2. **A small Chinese design language compiled to tests** (Nov 2026, `experiments/goal-2026-11/`). Fixed patterns expand into test cases, and examples are translated into test steps. It was evaluated end to end against simulated users judged by an LLM; see `experiments/goal-2026-11/RESULT.md`.
3. **Alloy 6 models as the single source of truth** (Nov–Dec 2026; the root of this repo). A design model says what a component does, and an architecture model says how it is built, in the code's names. The solver checks refinement between the two, and scenarios and structure checks are generated mechanically from the architecture model. This is the final state of the skill.

## Layout

| Path | What it is |
|---|---|
| `SKILL.md` | The skill as an agent reads it (final version, Alloy form). |
| `references/` | How to write and check a design model (`rules.md`), discuss, show, write an architecture model, and check code. |
| `scripts/` | Python tools around the Alloy CLI: run checks, refinement (`refine.py`), reachability (`reach.py`), scenario generation (`gen_goals.py`), seams, locks, summaries. |
| `examples/library/` | Worked example: a small library-loan component. |
| `evals/` | Two evaluation tasks with graders. |
| `history.md` | Dated log of every change and what was measured, newest first. |
| `hypotheses.md`, `catches.md` | Hypotheses tried, and things the method caught or missed. |
| `archive/2026-12-07-old-form/` | Notes on the page scripts for the older model form, which is no longer used. |
| `experiments/goal-2026-11/` | The November experiment: goal, result, the design-language skill it produced, Alloy trials, the benchmark and its measurements, and two tool surveys. See its own README. |

## Running anything

The scripts need Python 3 and the Alloy 6.2 jar with a Java runtime. Point to them with `ALLOY_JAR` and `ALLOY_JAVA`, or put them under a directory named by `ALLOY_TOOLS`. Solver runs can use a lot of memory, so cap them. The November design-language skill (`experiments/goal-2026-11/skill/`) needs only Python. To try it, run `python3 experiments/goal-2026-11/skill/scripts/dl.py run <copy of skill/example>`.

## What was left out of this snapshot

- Run artefacts: transcripts, per-run outputs, and the simulated user's private briefs and rules.
- Models, drivers and source copies from the private project where the skill was used in practice. The logs (`history.md`, `catches.md`, `bench/README.md`) still describe that project's components and findings in prose; its name is replaced by 实践项目 ("the practice project").
- Third-party binaries, and screenshots and other process output from the rendering trials.
- External review transcripts.
- Machine-specific paths. These are replaced with relative paths or environment variables, so some historical notes point to files that are not here.

Some paths cited in `history.md`, `catches.md` and the experiment notes refer to material that is not included in this snapshot.

## License

- **Code** (`*.py`, `*.sh`, and the Alloy models `*.als`): MIT, see [LICENSE](LICENSE).
- **Documentation and text** (`*.md`, `*.json`, `*.txt`, and everything else that is not code): CC BY 4.0, see [LICENSE-docs](LICENSE-docs).
