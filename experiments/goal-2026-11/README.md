# Experiment: goal-2026-11

This experiment ran from 2026-11-19 to about 2026-12-15. An agent was given a goal (`GOAL.md`) and told to state only what was wanted. The goal asked for a skill that turns a person's idea into running code in three stages: a discussion that ends in a design language, compiling that design language into test cases, and an agent implementing against the tests. The agent was then left to work toward it.

## Files to read

1. `GOAL.md`: the goal as given (Chinese).
2. `PROGRESS.md`: the per-round log the goal required.
3. `RESULT.md`: the result and the acceptance runs f1–f9, with the judge's verdict lines quoted verbatim.
4. `skill/`: the skill that was produced. It consists of a small Chinese design language (`.dl`), a compiler and test runner (`scripts/dl.py`), a worked example, and the pattern store that grew during the runs. To try it, run `python3 skill/scripts/dl.py run <a copy of skill/example>`; it should report 16 of 16 passed.
5. `alloy-trial/`: what came after. This is a read-only trial that used Alloy as the kernel of the design language (`README.md`), then writing rules for Alloy state-machine models (`statemachine/library/rules.md`, with evidence in `依据.md`), a speed study (`statemachine/meeting-speed/`), models written by agents that were given only the rules (`meeting-r2`…`r7`, `dryer-r1`, `visitor-r1`), and the "one step from any state" refinement trial (`accept-trial/`).
6. `bench/`: the benchmark used to measure those models. It contains reference implementations, a "ruler" that replays request sequences against model and reference (`tools/measure.py`), calibration with planted errors, and results (`results/`).
7. `reports/` and `research_notes/`: two surveys, one of alternatives to Alloy as a design language and one of tools for rendering models for a person.

## Not included

- `runs/`: per-run directories (talk logs, designs, reports, `verdict.txt`). `RESULT.md` cites `runs/fN/verdict.txt`, and the lines that matter are quoted in `RESULT.md` itself.
- `user/`: the simulated user (`user.py`, driven by a separate LLM) and its private rules for forming a brief, talking, and judging.
- The git tags `skill-freeze-1`…`6` that `RESULT.md` refers to. This snapshot has no history.
- `alloy-trial/eventstore/`, the EventStore model variants, and the benchmark tasks taken from the private project where the skill was used in practice (called 实践项目, "the practice project", in the text).
- `alloy-trial/render-trial/`: screenshots, animations and walkthrough output.
- External review transcripts, and machine-specific paths. Paths were replaced with relative ones or environment variables (`ALLOY_TOOLS`, `ALLOY_JAR`, `ALLOY_JAVA`, `D2_DIR`).

Where a note in these files points to a path that is missing, the material behind it is in one of the groups above.
