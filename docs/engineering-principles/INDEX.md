# Engineering principles

**Answer:** a language-agnostic core guideline: 24 principles (CP-01 to CP-24) that hold in
Python, Go, Ruby, Node and any other language. They add to the existing skills and reviewer
cards and replace none of them. Start with [01-core-principles.md](01-core-principles.md).

Back to [docs index](../INDEX.md).

| File | Answers |
|---|---|
| [01-core-principles.md](01-core-principles.md) | What are the principles, how do I follow each, what does a violation look like, how do I check it? **Start here.** |
| [02-error-model.md](02-error-model.md) | How do I build typed errors with stable codes, a catalogue and one edge handler, in any language? |
| [03-no-dig-test.md](03-no-dig-test.md) | Can a stranger read this code without opening other files, and how do I score it? |
| [04-evidence-and-adoption.md](04-evidence-and-adoption.md) | Where did each principle come from, where do our platforms fall short, what waits for per-language guides, what is still open? |

## Scope

| In | Out (later) |
|---|---|
| Rules that hold in every language: ownership of facts, errors, layers, load, readability, gates | Per-language style and tooling (TypeScript, Ruby, Kotlin, Swift, Go, Python, Terraform); the intake list is in file 04 |
| Principles, how to check them, how they relate to the existing plugin skills | New checking tools or changes to existing skills (listed as open items in file 04) |

## How this relates to the rest of the plugin

| Existing piece | Relationship |
|---|---|
| `skills/code-craft`, `minimal-diff`, `performance-budgets`, `api-contract`, `data-modeling`, `distributed-correctness`, `observability-design`, `test-design` | Cited per principle under "Already in 100x". This folder is the language-agnostic entry point that links them. |
| `reviewers/_engineer-standards.md` (read by the backend, frontend and mobile engineer agents and the code reviewer) | Rows 7 and 18 to 20 carry the duplication split, one owner per fact, stable error codes and N+1; the card links back here. |
| `scripts/craft_check.py` | Measures readability signals: length, parameters, nesting and swallowed errors for Python, JS/TS, Go and Ruby; names and literals for Python and JS/TS. |
