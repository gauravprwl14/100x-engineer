[← References](INDEX.md)

# Workspace templates

**The answer:** copy-ready minimal skeletons for a workspace root (`AGENTS.md`, `CLAUDE.md`, `README.md`, `.gitignore` and an optional delegating `Makefile`). `100x workspace init .` generates the first four automatically from the folders already present.

## 1. `AGENTS.md` (~55 lines) + `CLAUDE.md`

`CLAUDE.md` is one line:

```text
@AGENTS.md
```

`AGENTS.md`:

```markdown
<!-- 100x:workspace -->
# <name> workspace

**The answer:** cross-repo orchestration, routing, ports and shared boundaries for `<name>`.
Each child repository's own `AGENTS.md`/`CLAUDE.md` wins on its internal conventions — link
to it, never copy its rules here.

## Projects

| Folder | Role | Git policy | Own instructions |
|---|---|---|---|
| [api/](api/) | Core backend API | `github.com/org/api` | `api/AGENTS.md` |
| [web/](web/) | Web client (consumes `api` OpenAPI) | `github.com/org/web` | `web/AGENTS.md` |
| [corpus/](corpus/) | Private dataset & extraction scripts | **local-only**, never pushed | `corpus/AGENTS.md` |
| [docs/](docs/INDEX.md) | Cross-repo architecture, services, `docs/engineering/` records | workspace git | — |
| [research/](research/INDEX.md) | R&D spikes (`<YYYY-MM-DD>-<topic>/`) | workspace git | — |

## Where new work goes

| Work | Goes to |
|---|---|
| Backend or frontend feature / fix | `worktrees/<repo>/<issue>-<slug>/` on `<type>/<issue>-<slug>` |
| Cross-repo contract change | `api` DTO + OpenAPI first → regenerate `web` client (`playbooks/INDEX.md`) |
| Unproven idea or benchmark | `research/<YYYY-MM-DD>-<topic>/` (question + verdict at top) |
| Cross-repo ADR, PRD, RCA or lesson | `docs/engineering/` (`100x decide`, `prd`, `rca`, `learn`) |
| PR review notes | `code-review/<repo>/` (`100x pr_review`) |

State which project and branch/lane a request belongs to before editing; ask only if two fit.

## Services and ports

| Service | Port | Runs from | Start / health check |
|---|---|---|---|
| `api` (main) | 3100 | `api/` | `make up-api` · `curl -sf http://127.0.0.1:3100/health` |
| `web` (main) | 5173 | `web/` | `make dev-web` |
| Worktree copies | 3110+ / 5180+ | `worktrees/<repo>/<slug>/` | offset ports; never hijack 3100/5173 |

## Hard boundaries

- **Precedence & scope:** edit one repo/worktree per task unless executing a documented cross-repo sync. `[review]`
- **Worktrees:** author in the owning PR's worktree; `ARCHIVE-*` folders are frozen history. `[lint: workspace check]`
- **Local-only protection:** `corpus/` sets `git remote set-url --push origin DISABLED` (or has no remote). `[lint: workspace check]`
- **Secrets & PIDs:** never read `.env*` or `.local-*/`; kill only a PID you started and captured. `[review]`

## Verify

```bash
100x workspace check .
100x workspace status .
```
```

## 2. `.gitignore` (for git-backed workspace roots)

```gitignore
# Child repositories have their own git history (never track as gitlinks).
/api/
/web/
/corpus/

# Ephemeral checkouts, reviews and local harnesses.
/worktrees/
/*-worktrees/
/ARCHIVE-*/
/code-review/
/.local-*/
.DS_Store
```

## 3. Optional root `Makefile` (delegates, never duplicates)

Only add a root `Makefile` when ≥2 services run together locally. Delegate every target to the child repo's own `Makefile` or package script so flags never drift:

```makefile
SHELL := /bin/bash
.DEFAULT_GOAL := help

.PHONY: help urls up down status
help: ## Show targets
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "%-18s %s\n", $$1, $$2}'

urls: ## Print local service URLs
	@echo "api   http://127.0.0.1:3100"
	@echo "web   http://127.0.0.1:5173"

up: ## Start backend containers in startup order
	@$(MAKE) -C api up

down: ## Stop backend containers
	@$(MAKE) -C api down

status: ## Show branch, dirty state and receipts across workspace checkouts
	@100x workspace status .
```

## 4. T3 Code & external-worktree wiring (`~/.t3/worktrees/…`)

External worktrees sit outside `<workspace>/`, so `../AGENTS.md` and `../sibling-repo` fail.

**Child repo `AGENTS.md` line (works across Claude, Codex and Gemini):**

```markdown
- **Parent workspace:** for cross-repo rules, ports and work routing, resolve `100x workspace locate --cwd .` and read its `AGENTS.md` (never use `../AGENTS.md`, which breaks in external worktrees).
```

**T3 Code `runOnWorktreeCreate` setup script (per child repo project):**

```bash
#!/usr/bin/env bash
set -euo pipefail
MAIN_REPO="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
[ -f "$MAIN_REPO/.env" ] && [ ! -e .env ] && cp "$MAIN_REPO/.env" .env
command -v 100x >/dev/null 2>&1 && WS="$(100x workspace locate --cwd . 2>/dev/null || true)" \
  && [ -n "$WS" ] && echo "Workspace rules: $WS/AGENTS.md"
```

Register `<workspace>/` itself in T3 Code with `defaultThreadEnvMode: "local"` (for cross-repo planning, `research/` and `docs/`), and register each runnable `<workspace>/<repo>/` with `defaultThreadEnvMode: "worktree"`.

