---
tags: [design-tests]
max_turns: 90
timeout_seconds: 3600
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

用 design-tests 技能。设计.als 是"图书角"的设计模型，已经定了，不要改它。还没有任何代码。请先写架构模型（用 Python 实现，存一个 sqlite 文件，对外是几个函数还是 HTTP 你定），让求解器查它符合设计；再照架构模型把它实现出来；然后从架构模型生成场景打到你的实现上，并做结构比对。都放在当前目录下（design/图书角/ 放模型，src/ 放代码），检查结果留在 design/图书角/ 里。最后给我一段话：做成了什么样、模型和程序之间发现了哪些对不上的、你替我定了哪些事。
Input files: 设计.als
