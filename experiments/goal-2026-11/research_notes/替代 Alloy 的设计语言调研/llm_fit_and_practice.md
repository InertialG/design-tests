# LLM fit and industry practice for formal design languages (Alloy, TLA+/PlusCal, Quint, P, FizzBee, B/Event-B, VDM, Dafny, Ivy, Smithy/TypeSpec/OpenAPI)

State as of research date 2026-11-26. "Search summary" means the fact came from a search-engine snippet summary and the page itself was not opened; treat as lower confidence. Blogs and forums are marked as such.

## 1. Evidence on LLMs writing or repairing formal specifications (2023-2026)

### Takeaway
Measured results exist for TLA+ (several benchmarks), Alloy (formula writing, repair, test generation), Dafny (verified program synthesis), and Event-B (one FSE 2026 agent paper). I found no measured results for Quint, P, PlusCal (as distinct from TLA+), FizzBee, VDM, classical B or Ivy. The recurring pattern: syntax is largely solved with tool feedback, and semantic fidelity is the weak point. For TLA+ that means specs that recite the textbook protocol rather than the real system, or guards that make real states unreachable. I found no peer-reviewed study comparing Alloy, TLA+, Quint and P head-to-head on the same tasks. The only direct cross-language comparisons are Alloy/OCL vs Python and Dafny vs Verus vs Lean.

### Cited Findings
**TLA+**
- NL to TLA+ (Bisharat et al., arXiv 2606.05792, 4 June 2026, ICSOFT 2026). Benchmark of 205 curated specs from the TLA+ Examples repo, with each spec's NL comments used as the prompt. 30 LLMs from 8 families were tested: 25 open-weight models under 4 prompting strategies (2,600 runs) and 5 proprietary models under few-shot prompting (130 runs). Best results were 26.6% syntactically correct (SANY) and 8.6% semantically correct (TLC). All semantic successes came from progressive prompting. Code-specialised models did worse ("negative transfer"), and model size did not predict quality. The authors report five recurring hallucination categories, not listed on the abstract page. Conclusion: current LLMs do not produce reliable TLA+ without expert oversight. — [arXiv abs](https://arxiv.org/abs/2606.05792)
- The same paper per a search summary: Claude Sonnet 4.5 and Haiku 4.5 each passed TLC on 3 of 26 tasks (search summary, not verified on the page). — [arXiv html](https://arxiv.org/html/2606.05792v1)
- SysMoBench (Cheng, Tang, …, Tianyin Xu; arXiv 2509.23130, v1 27 Sep 2025, v3 28 Jan 2026) has the AI formally model real systems in TLA+: Etcd Raft, Redis Raft, ZooKeeper leader election, and Asterinas Spinlock/Mutex/Ringbuffer, 11 artifacts in total. It scores four automated phases: syntax, runtime (TLC), conformance to code via traces, and invariants. — [arXiv](https://arxiv.org/abs/2509.23130)
- SIGOPS blog by the SysMoBench/Specula authors (May 2026). Leading LLMs score near 100% on syntax, about 46% on conformance and about 41% on invariants. Runtime-phase scores range from 30% to 92%. On invariants the weakest LLM scores 16% and Gemini 3.1 scores 81%. Claude Sonnet 4.6 scores 25% overall on RedisRaft and CURP. On complex systems (Etcd, RedisRaft, CURP, PGo raftkvs), models that run in TLC score 10-50% on conformance and invariants. — [SIGOPS blog](https://www.sigops.org/2026/can-llms-model-real-world-systems-in-tla/)
- Typical failure modes, from the same SIGOPS post:
  - "Textbook spec vs actual system": Claude's ZooKeeper Fast Leader Election spec used a set union for votes, whereas ZooKeeper keeps only each sender's latest vote, so the spec allowed states the real system never reaches. Asked for etcd's Raft, Claude produced something resembling the Raft paper appendix.
  - Over-constrained guards: merging multi-step code into one atomic action made states unreachable that real runs enter every election round.
  - Syntax and runtime checks cannot tell "modeling Etcd" from "reciting the Raft paper". — [SIGOPS blog](https://www.sigops.org/2026/can-llms-model-real-world-systems-in-tla/)
- Specula, the agent specialised in TLA+ modeling that won the TLA+ Foundation GenAI challenge, is reported to reach "full conformance and invariant scores on the current SysMoBench tasks". The same post says frontier code agents (Claude Code, Codex) "already show strong TLA+ modeling ability". This is a self-report by the benchmark authors. — [SIGOPS blog](https://www.sigops.org/2026/can-llms-model-real-world-systems-in-tla/)
- ALIAS (arXiv 2610.29767, 2026) tests memorisation by renaming identifiers in TLA+-Bench tasks and checking whether the renamed versions still pass SANY/TLC. Numbers not retrieved. — [arXiv](https://arxiv.org/html/2610.29767v1)
- The TLA+ project hosts TLAiBench, a community benchmark for LLM-generated TLA+ that relies on MCP servers hosted in VS Code. — [GitHub tlaplus/TLAiBench](https://github.com/tlaplus/TLAiBench)
- An alternative was explored: executable JavaScript as a checkable spec language, run on SysMoBench (arXiv 2607.13092). Not read. — [arXiv](https://arxiv.org/pdf/2607.13092)

**Alloy**
- Hong, Jiang, Fu, Khurshid (UT Austin), "On the Effectiveness of LLMs in Writing Alloy Formulas" (arXiv 2502.15441, Feb 2025). Models: o3-mini and DeepSeek R1. Tasks: 11 graph/relation properties; per model, 220 English-to-Alloy and 220 Alloy-to-Alloy formulas, plus sketch completion.
  - Correct formulas: English-to-Alloy 107/220 (o3-mini) and 158/220 (R1); Alloy-to-Alloy 134/220 and 148/220.
  - Sketches: 10/11 on the first try, and 11/11 after a syntax-error hint.
  - Errors split roughly evenly between syntax and semantics. o3-mini had 57 syntax and 56 wrong formulas on English-to-Alloy; R1 had 35 and 27.
  - The authors call the results surprising given that "only minimal training data is available" for Alloy, and cannot rule out memorisation, since the properties are basic. — [arXiv html](https://arxiv.org/html/2502.15441v1)
- Alhanahnah, Hasan, Xu, Bagheri, "Empirical Evaluation of Pre-trained LLMs for Repairing Declarative Formal Specifications" (arXiv 2404.11050, Apr 2024, rev. Jun 2025; journal version in Empirical Software Engineering, 2025). Tested 12 repair settings varying single vs dual agent, model, and feedback level. "Dual-agent with auto-prompting" was best and outperformed state-of-the-art Alloy repair tools (ARepair etc.) on their benchmark, at a small cost in iterations and tokens. — [arXiv](https://arxiv.org/abs/2404.11050); [Springer EMSE](https://link.springer.com/article/10.1007/s10664-025-10687-1)
- The benchmark for that study is 1,974 defective Alloy specs (per a ResearchGate summary; search summary, not verified). — [ResearchGate](https://www.researchgate.net/publication/394015838_An_empirical_evaluation_of_pre-trained_large_language_models_for_repairing_declarative_formal_specifications)
- Cunha and Macedo (INESC TEC, arXiv 2510.23350, Oct 2025) used GPT-5 and other LLMs to generate test cases that validate Alloy domain models, and analysed invalid tests (search summary). — [arXiv](https://arxiv.org/pdf/2510.23350)
- Delgado, Burgueño, Clarisó (arXiv 2603.05278, Mar 2026) compared Python, OCL and Alloy as targets. LLMs do better on Python than on OCL and Alloy. Small-context open models may fail on constraint code, because it needs both the constraint and the domain model. Repair and multiple attempts help, and the prompt template matters less. No numbers on the abstract page. — [arXiv](https://arxiv.org/abs/2603.05278)
- LM2Alloy (arXiv 2607.18555, 2026): GPT-4o generates Alloy specs from docs and code to derive pytest tests for real libraries. Not read; status unverified. — [arXiv](https://arxiv.org/pdf/2607.18555)

**Dafny / verification-aware languages**
- Vericoding benchmark (Bursuc, …, Tegmark; arXiv 2509.22908, Sep 2025) has 12,504 specs in total, 6,174 of them new. Off-the-shelf LLM success rates by language:

  | Language | Specs | Success |
  |---|---|---|
  | Dafny | 3,029 | 82% |
  | Verus | 2,334 | 44% |
  | Lean | 7,141 | 27% |

  — [arXiv](https://arxiv.org/abs/2509.22908)
- DafnyComp: 300 multi-function Dafny programs for compositional spec generation (arXiv 2509.23061; search summary). AxDafny, agentic Dafny generation (arXiv 2606.32007), was not read. — [arXiv 2509.23061](https://arxiv.org/pdf/2509.23061); [arXiv 2606.32007](https://arxiv.org/pdf/2606.32007)

**Event-B**
- Wang, Zuo, Sun, Li, Ait Ameur, Dong, "Event-B Agent: Towards LLM Agent for Formal Model Synthesis and Repair" (arXiv 2605.17475, May 2026, FSE 2026). Goes from NL requirements to an Event-B model, then repairs and refines it iteratively using verification feedback. Claims to "substantially outperform baselines"; no numbers on the abstract page. — [arXiv](https://arxiv.org/abs/2605.17475)

**Constrained generation**
- In the TLA+ GenAI challenge (2nd place), Andrew Helwer constrained local LLMs to valid TLA+ grammar using GBNF and Guidance. Adding TLA+ documentation to the prompt improved results. — [TLA+ Foundation challenge](https://foundation.tlapl.us/challenge/index.html)

### Inferences
- Across studies, tool-in-the-loop setups (parser or checker feedback, dual agents, progressive prompting) are what move results from poor to usable. One-shot generation is weak in every language measured.
- For Alloy, LLMs write small relational formulas reasonably well: about 50-72% of English-to-Alloy formulas correct with 2025 reasoning models. Full-model quality for real components is not measured.
- The TLA+ evidence says the main risk is a spec that is plausible but unfaithful. This argues for conformance checks against the code (trace or transition validation), whatever the language.

### Gaps
- No measured LLM results found for Quint, P, PlusCal (separately from TLA+), FizzBee, VDM, classical B, or Ivy.
- No study compares Alloy vs TLA+ vs Quint vs P on identical tasks.
- No source quantifies "vacuous property" rates for any language. The SIGOPS failure modes are the closest evidence.
- The five hallucination categories in arXiv 2606.05792 and the per-model SysMoBench numbers were not retrieved; they are in the full PDF and on sysmobench.com.

## 2. Tooling aimed at agents (CLI, machine-readable output, LSP, MCP, official LLM guidance)

### Takeaway
P and Quint have official, maintainer-built LLM tooling: PeasyAI (MCP, 27 tools) and quint-llm-kit (skills, MCP, LSP). TLA+ has MCP servers: one by Markus Kuppe proposed for the official VS Code extension, plus third-party servers. For Alloy I found only community MCP servers and no official LLM guidance. I found no LLM tooling for FizzBee, VDM, B/Event-B (beyond research), or Ivy.

### Cited Findings
- **P / PeasyAI (official, AWS).**
  - Generates P state machines, specs and test drivers from design documents. Uses ensemble best-of-N generation, an auto-fix loop on compile or PChecker failures with a human fallback, and RAG over 1,200+ P examples.
  - Integrates with Cursor and Claude Code over MCP and exposes 27 tools (another summary also says 14 resources).
  - P's checkers are P-Checker (systematic exploration with reproducible error traces), PEx (exhaustive) and PVerifier (proofs).
  - PObserve checks logs against P monitors and has JUnit and CLI integrations. — [P docs home](https://p-org.github.io/P/)
- **Quint (official, quint-co / Informal Systems).**
  - quint-llm-kit (Apache-2.0; 129 stars and 87 commits when read) provides skills `quint-lang`, `quint-modeling` (specs from requirements, code, or TLA+) and `quint-execute-spec` (code grounded by a spec), plus MCP servers `quint-lsp` and `quint-kb`, analyzer/implementer/verifier agents, and plugin manifests for Claude, Cursor and Copilot.
  - The README advises using the latest Quint because "the language is being revised to be more LLM-friendly". It describes the tools as built for internal use, without warranty. — [GitHub quint-llm-kit](https://github.com/quint-co/quint-llm-kit)
  - The main Quint repo advertises "Quint Agent Skills". — [GitHub quint](https://github.com/quint-co/quint)
  - A third-party MCP server wraps the Quint CLI: `@dpdanpittman/mcp-server-quint` (search summary). — [mcpmarket](https://mcpmarket.com/server/quint)
- **TLA+.**
  - Markus Kuppe built an MCP server integrating SANY and TLC for agentic workflows in VS Code, Cursor and others (vscode-tlaplus PR #379, mailing list May 2025). Merge status was not confirmed. — [Google Groups thread](https://groups.google.com/g/tlaplus/c/o6k13iSkFKE); [discuss.tlapl.us](https://discuss.tlapl.us/msg06400.html)
  - Third-party servers:
    - richashworth/tlaplus-mcp exposes TLC, SANY, PlusCal translation and TLATeX as JSON tools. — [glama](https://glama.ai/mcp/servers/richashworth/tlaplus-mcp/schema)
    - fabracht tla-mcp is built on the Rust tla-rs checker, not the official tools. — [tla-rs](https://fabracht.github.io/tla-rs/)
  - Microsoft's GenAIScript has a "TLA+ AI Linter" case study. — [GenAIScript](https://microsoft.github.io/genaiscript/case-studies/tla-ai-linter/)
  - MongoDB workshop guidance for an AI skill file (blog): use TLA+, not PlusCal; always ship a .cfg file; interview the user first; stay minimal and abstract-first; aim for 50-200 lines initially; comment each action. — [Murat Demirbas blog, 13 Jun 2026](https://muratbuffalo.blogspot.com/2026/06/our-mongodb-tla-workshop.html)
- **Alloy.** Only community MCP servers were found:
  - joel6603/alloy-mcp-server: a headless bridge to the Alloy 6 jar. Tools are `check_alloy_syntax` and `run_alloy_model`. It formats Alloy 6 temporal traces and returns at most 5 counterexamples. — [claudemarket](https://claudemarket.ai/mcp/joel6603/alloy-mcp-server)
  - awwaiid/mcp-server-alloy: a single `execute_alloy` tool returning structured JSON, via the `alloy-lang` npm package. — [glama](https://glama.ai/mcp/servers/@awwaiid/mcp-server-alloy/blob/86befa3a2d435db3b74856e4db70da99c96360c6/README.md)
  - No official AlloyTools LLM guidance or MCP server found.
- **FizzBee.** A blog author says that tooling for generating FizzBee specs from an LLM does not exist yet. He had Claude write a Starlark reference to help. — [Pierre Zemb blog "specs are back" (via scour.ing)](https://scour.ing/@2601/p/http://pierrezemb.fr/posts/specs-are-back)
- **Kiro (AWS IDE).** Correctness checking is property-based testing derived from EARS requirements. Kiro's own docs state: "It is not formal verification." No solver or model checker is involved (page updated 4 Aug 2026). — [kiro.dev correctness](https://kiro.dev/docs/specs/correctness/)

### Inferences
- Of the languages studied, P and Quint have the most agent-oriented official investment, and both are explicitly MCP/Claude Code-ready. TLA+ has strong community and Foundation activity. Alloy's agent integration is ad hoc and community-maintained.

### Gaps
- Machine-readable (JSON) output formats for the official CLIs (`quint`, `p check`, `tlc`, Alloy CLI, `fizz`) were not verified from primary docs in this pass.
- Language server status per language was not systematically verified; only `quint-lsp` and vscode-tlaplus were confirmed.
- Nothing found for VDM (Overture/VDMJ), Atelier B / Rodin, or Ivy with respect to LLM tooling.

## 3. Industry practice: spec-driven development with agents and checking code against models (2024-2026)

### Takeaway
Industry reports agents writing TLA+ (MongoDB), and AWS ships agent tooling for P (PeasyAI). Datadog, MongoDB and AWS each run model-to-code conformance in production: FETCh, trace checking and PObserve respectively. The TLA+ Foundation ran a GenAI challenge in 2025, won by code-to-spec plus trace validation (Specula). Kiro's "spec" is structured Markdown (EARS) checked by property-based tests, not a formal model.

### Cited Findings
- **AWS.**
  - Brooker and Desai, "Systems Correctness Practices at Amazon Web Services" (CACM, online 29 May 2025, June 2025 issue). AWS has developed P since 2019 and treats it as a strategic open-source project; S3, DynamoDB, EC2 and other teams use it. PObserve (2023) checks structured logs from tests and production against P specs. The article also describes deterministic simulation (search summary; the CACM page returned 403). — [CACM](https://cacm.acm.org/practice/systems-correctness-practices-at-amazon-web-services/); [ACM Queue](https://queue.acm.org/detail.cfm?id=3712057)
  - The P docs list S3, EBS, DynamoDB, MemoryDB, Aurora, EC2 and IoT as user teams. — [P docs](https://p-org.github.io/P/)
  - The earlier AWS CACM article (2015): "the syntax and idioms of TLA+ are somewhat unfamiliar to programmers"; several Amazon engineers were "more productive using PlusCal"; engineers learned TLA+ in 2-3 weeks. — [CACM 2015](https://cacm.acm.org/magazines/2015/4/184701-how-amazon-web-services-uses-formal-methods/fulltext)
- **Kiro (AWS).** Each spec has three files under `.kiro/specs/`: `requirements.md` (user stories and acceptance criteria in EARS: "WHEN … THE SYSTEM SHALL …"), `design.md`, and `tasks.md`. Properties are extracted from EARS requirements and run as property-based tests with shrinking. — [kiro.dev specs](https://kiro.dev/docs/specs/); [kiro.dev correctness](https://kiro.dev/docs/specs/correctness/)
- **TLA+ Foundation.** GenAI-accelerated TLA+ challenge: submissions were due 3 July 2025, and NVIDIA sponsored first prize.
  - 1st, Specula (code to TLA+, an LLM generator plus control-flow analysis plus trace validation; etcd Raft, Asterinas SpinLock).
  - 2nd, Helwer (grammar-constrained generation).
  - 3rd, Terzian (TLA+ refinement guiding an LLM to Rust).
  - No 2026 edition found on the page. — [foundation.tlapl.us/challenge](https://foundation.tlapl.us/challenge/index.html)
- **MongoDB (blog).**
  - Second internal TLA+ workshop, 11 May 2026. TLA+ instruction was cut to under 2 hours and attendees used Claude Code. Claude "removed syntax as a barrier entirely" for multiple respondents.
  - Conversion was about 10x the first workshop's, and almost all attendees modeled part of a real work project.
  - Recommended (not yet reported as done) workflow: verify the spec in TLA+, have an LLM generate code from it, derive conformance tests from TLA+ traces, and derive property-based tests from invariants. — [Murat Demirbas blog](https://muratbuffalo.blogspot.com/2026/06/our-mongodb-tla-workshop.html)
  - Earlier MongoDB conformance work: trace-checking of the server replication protocol, and test-case generation for Realm Sync from TLA+. — [MongoDB engineering blog](https://www.mongodb.com/company/blog/engineering/conformance-checking-at-mongodb-testing-our-code-matches-our-tla-specs)
- **Datadog (blog, 5 Nov 2026).** FETCh compiles a subset of TLA+ into runtime monitors: one function per `Next` action, with preconditions checked per event, and Rust type annotations in comments.
  - Results on Husky routing: about 2% p90 CPU and under 0.2% p90 memory across 1,300+ pods, at tens of millions of events per second.
  - It found conflicting placements that had persisted for about a year (fewer than 0.01% of placements conflict, and two are enough to crash backfill).
  - No LLM use reported. — [Datadog blog](https://www.datadoghq.com/blog/engineering/continuous-formal-spec-validation/)
- **Thoughtworks Technology Radar Vol. 35 (4 Nov 2026).** Quint is placed in "Assess": "TypeScript-like syntax that makes review easier, especially when agents write the specification"; "the choice between Quint and TLA+ a close call". — [Thoughtworks Radar](https://www.thoughtworks.com/radar/languages-and-frameworks/quint)

### Inferences
- The dominant 2025-2026 practice pattern is a model kept next to the code, plus automated conformance from traces or logs to the model (PObserve, FETCh, MongoDB, Specula). This matches the team's "scenarios derived from model run against real code" approach.
- No AWS source found says LLMs maintain P or TLA+ models in production. PeasyAI is tooling, not a usage report.

### Gaps
- No primary report found from Antithesis, Oxide or Microsoft on LLMs writing or maintaining formal models. Microsoft is limited to the GenAIScript TLA+ linter case study.
- No adoption numbers for PeasyAI or quint-llm-kit (beyond GitHub stars).

## 4. Interface-description languages (Smithy, TypeSpec, OpenAPI/AsyncAPI) as a non-solver alternative

### Takeaway
Smithy declares operations and resources under a service, and each operation has an `errors: [...]` list. TypeSpec expresses errors as `@error` models in the operation's return-type union. Neither has behavioural checking (state, invariants, reachability). I found no documented combination with a model checker. Smithy identifiers are ASCII-only. TypeSpec identifiers allow full Unicode (UAX31).

### Cited Findings
- **Smithy service, operation and resource** (from the official spec; the page's examples are separate and are combined here):
  ```
  service MyService {
      version: "2017-02-11"
      operations: [GetServerTime]
      resources: [MyResource]
  }
  operation MyOperation {
      input: MyOperationInput
      output: MyOperationOutput
      errors: [NotFoundError, BadRequestError]
  }
  ```
  Each `errors` entry must target a structure with the `@error` trait. The spec describes the list as "The errors that an operation can return". It does not say explicitly that the list is exhaustive. — [smithy.io service types](https://smithy.io/2.0/spec/service-types.html)
- **Smithy identifier grammar:**
  ```
  Identifier = IdentifierStart *IdentifierChars
  IdentifierStart = (1*"_" (ALPHA / DIGIT)) / ALPHA
  IdentifierChars = ALPHA / DIGIT / "_"
  ```
  ABNF ALPHA/DIGIT are ASCII, so identifiers are ASCII-only. — [smithy.io model](https://smithy.io/2.0/spec/model.html)
- **Smithy strings and comments** accept any Unicode (QuotedChar up to U+10FFFF; NotNL `%x20-10FFFF`), and files must be UTF-8. — [smithy.io IDL](https://smithy.io/2.0/spec/idl.html)
- **TypeSpec errors:** an operation returns a union of a success model and `@error` models, e.g. `op create(@body gadget: Gadget): Gadget | Error;`. Error models such as `NotFoundError` and `ValidationError` are defined with `@error` and `@statusCode`. `@route` can sit on an interface or namespace to group operations (search summary of the official docs). — [TypeSpec handling errors](https://typespec.io/docs/getting-started/getting-started-rest/03-handling-errors/); [TypeSpec HTTP operations](https://typespec.io/docs/libraries/http/operations)
- **TypeSpec identifiers** follow UAX31-R1b with the emoji profile, giving "full Unicode support for international characters". Backticks escape keywords and other names. — [typespec.io identifiers](https://typespec.io/docs/language-basics/identifiers/)

### Inferences
- An IDL gives the component → operations → closed error list structure for free, and it renders well, but it cannot check "must never happen" or "must be able to happen". It would need to be paired with a behavioural model or with tests.

### Gaps
- No documented Smithy or TypeSpec integration with TLA+, Alloy, Quint, P or another model checker was found. A search returned nothing.
- No quoted real TypeSpec example combining an interface, `@route` and an `@error` union was opened directly. The pattern above comes from doc summaries.
- OpenAPI/AsyncAPI were not researched in this pass. As far as I know, they declare responses per operation, but this is not sourced here.
- Smithy has no official statement that the errors list is closed, beyond the spec wording.

## 5. Readability for non-specialists

### Takeaway
I found no controlled study comparing readability across Alloy, TLA+, PlusCal, Quint, P or FizzBee. The evidence is practitioner reports: AWS 2015 on PlusCal, Thoughtworks 2026 on Quint, MongoDB 2026 on Claude removing the syntax barrier, and one Hacker News critique of Quint.

### Cited Findings
- AWS (2015): TLA+ syntax "somewhat unfamiliar to programmers"; some engineers "more productive using PlusCal"; engineers learned TLA+ in 2-3 weeks. This is an experience report. — [CACM 2015](https://cacm.acm.org/magazines/2015/4/184701-how-amazon-web-services-uses-formal-methods/fulltext)
- Thoughtworks (Nov 2026): Quint's TypeScript-like syntax "makes review easier, especially when agents write the specification", but the choice versus TLA+ is a "close call". — [Thoughtworks Radar](https://www.thoughtworks.com/radar/languages-and-frameworks/quint)
- MongoDB (2026, blog): with Claude Code, syntax stopped being a barrier, and participants still produced TLA+ rather than PlusCal by design. — [Murat Demirbas blog](https://muratbuffalo.blogspot.com/2026/06/our-mongodb-tla-workshop.html)
- A Hacker News commenter (forum, self-described as biased) found Quint "constantly refers to TLA+" and brings little beyond typing, with scarce docs, though they still preferred it to PlusCal. — [HN (mirror)](https://hn.nuxt.dev/item/43998115)
- FizzBee is described as Starlark (a Python dialect) and model checking without TLA+ notation (blog). — [Pierre Zemb blog via scour.ing](https://scour.ing/@2601/p/http://pierrezemb.fr/posts/specs-are-back)

### Inferences
- The claims that "Quint/P/FizzBee read like code" are plausible but unmeasured. If readability is decisive, the team would need its own small test, for example having non-specialists answer questions about the same model in two notations.

### Gaps
- No user study, survey or comprehension experiment found for any pair of these notations.
- No readability evidence found for P, Event-B or VDM.

## 6. Public corpus size as a proxy for model familiarity

### Takeaway
Hard numbers are scarce. I found no GitHub-wide counts of repositories or files per language for TLA+, Alloy, Quint, P or FizzBee. Only indirect sizes are available.

### Cited Findings
- About 205 curated TLA+ specs drawn from the tlaplus/Examples repo were usable as a benchmark (June 2026). — [arXiv 2606.05792](https://arxiv.org/abs/2606.05792)
- PeasyAI indexes 1,200+ P examples for retrieval. — [P docs](https://p-org.github.io/P/)
- Dafny has a corpus large enough for a benchmark of 3,029 specs, against 2,334 for Verus and 7,141 for Lean. — [arXiv 2509.22908](https://arxiv.org/abs/2509.22908)
- The Alloy-formula authors state that Alloy has "only minimal training data". — [arXiv 2502.15441](https://arxiv.org/html/2502.15441v1)
- GitHub Linguist determines repository languages and works only on repositories with fewer than 100,000 files. No per-language totals are published. — [GitHub Docs](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-repository-languages)

### Inferences
- The available signals suggest Dafny and TLA+ have larger public corpora than Alloy, P or Quint. FizzBee and Quint are the newest and likely the smallest. LLMs compensate through skills, RAG or docs-in-prompt: PeasyAI RAG, quint-llm-kit, and Helwer's docs-in-prompt result.

### Gaps
- No GitHub search counts (`language:TLA`, `language:Alloy`, etc.) were obtainable by reading sources. Getting them would need API queries, which were out of scope.
- The sizes of the official example sets (tlaplus/Examples count, Alloy4Fun dataset size, Quint examples folder, P tutorial set, FizzBee examples) were not found as numbers, except the 205-spec subset and the 1,200+ P examples above.
