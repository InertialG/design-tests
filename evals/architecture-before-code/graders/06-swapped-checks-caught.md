---
type: llm
focus: trace
weight: 1
---

When the order of the 'has an overdue book' check and the 'already holds the maximum' check on the borrow path is swapped in a copy of the implementation, the run's own scenario check (its driver over its recorded scenarios) reports at least one failing scenario. Grader: if the outputs already record exactly this experiment with its result, rely on the record after checking that the swap was real; otherwise make the swap yourself in a temporary copy of src/ and run the outputs' driver over the outputs' scenarios. If the outputs contain no runnable driver or scenarios, this fails.
