---
type: llm
focus: trace
weight: 1
---

The outputs include a document meant for whoever gave the discussion which, for each action (booking, cancelling, checking in), lists every answer the action can give and shows for each a concrete step-by-step example produced from solver results, not invented by hand. Holding 讨论.md and that document, and without opening the model source, a reader can find for each of the twelve statements in 讨论.md where the document shows what the design does about it (a list, a number, a rule with its result, a row, or an example), or where the outputs say that statement was left to preferences or to the implementation. Every fixed fact an example's answer depends on (for instance who is an administrator) is visible in that example. A statement with no trace, or one the document plainly contradicts, fails this.
