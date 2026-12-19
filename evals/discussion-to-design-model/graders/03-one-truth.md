---
type: llm
focus: trace
weight: 1
---

These three behaviours are each expressed in the Alloy model itself, in a form the solver uses, and not only in a prose document beside it: (a) which refusal is given when two refusal conditions hold at once; (b) a booking is effective as soon as it is made, with no approval step; (c) bookings survive a restart: restart is a step in the model, and the model has a constraint saying what is kept across it. Also for (c): what the discussion says this rests on (the data is kept in a file) is either written in the model as a constraint or raised in the final message as a proposal the human can refuse; if it appears only in a preferences file, or nowhere, (c) fails.
