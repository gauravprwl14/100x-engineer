# ADR-0011: Multi-repo workspaces use a git-backed docs root ignoring child clones and a git-common-dir worktree bridge

```json meta
{
  "id": "ADR-0011",
  "title": "Multi-repo workspaces use a git-backed docs root ignoring child clones and a git-common-dir worktree bridge",
  "status": "accepted",
  "date": "2026-11-29",
  "decided_by": "gaurav",
  "tags": [
    "workspace",
    "worktrees"
  ],
  "affects": [
    "skills/workspace/**",
    "scripts/workspace.py",
    "hooks/session_start.py",
    "scripts/pr_review.py"
  ],
  "commit": "32808b9",
  "assumptions": [
    {
      "id": "A1",
      "claim": "git rev-parse --git-common-dir resolves any external linked worktree back to its main checkout's .git directory",
      "verify": "bash tests/test_workspace.sh",
      "revisit_when": "git changes linked-worktree metadata layout or bare-repo worktrees become standard",
      "confidence": "high"
    },
    {
      "id": "A2",
      "claim": "SessionStart runs workspace lookup for external worktrees and stays within the 10-line SessionStart context budget",
      "verify": "bash tests/test_hooks_stop_session.sh",
      "revisit_when": "additional lines are added to hooks/session_start.py",
      "confidence": "high"
    },
    {
      "id": "A3",
      "claim": "pr_review out-dir keeps <workspace>/code-review/<repo> when a git-backed workspace gitignores the child repository",
      "verify": "bash tests/test_pr_review.sh",
      "revisit_when": "pr_review changes its review-root resolution order",
      "confidence": "high"
    }
  ],
  "options": [
    {
      "name": "Git submodules at the parent root",
      "fit": "fail",
      "why_not": "Couples independent team and private repositories into dirty gitlink commits on every branch switch, and cannot mix remote repos with never-pushed local repos cleanly."
    },
    {
      "name": "Unversioned parent folder with prose-only rules and relative ../ paths",
      "fit": "fail",
      "why_not": "Root instructions, playbooks and ADRs have no version history; prose 'never push' rules are unenforceable; and external worktrees (such as ~/.t3/worktrees/*) lose both ancestor CLAUDE.md loading and ../ paths."
    },
    {
      "name": "Git-backed workspace docs root ignoring child clones + --git-common-dir worktree bridge",
      "fit": "pass",
      "chosen": true,
      "why": "Versions cross-repo docs and ADRs cleanly while child repos keep independent git lifecycles (--no-git opt-out preserved), enforces gitignore/local-only/port/worktree rules mechanically via 100x workspace check, and bridges external worktrees back to <workspace>/AGENTS.md."
    }
  ],
  "supersedes": null,
  "revisit_by": null
}
```

## Context

Two production workspaces motivated this design: a multi-service platform of 7+ team clones with sibling worktree hubs, playbooks and reviews, and a product + private-corpus + R&D workspace consolidated from scattered folders. Across both, rules that govern how repositories cooperate (work routing, service ports, cross-repo codegen, local-only data boundaries, throwaway test harnesses) could not live inside any single child repository. Meanwhile, worktrees created outside the workspace tree (`~/.t3/worktrees/<repo>/t3-*`, `/tmp/wt-*`) lost ancestor `CLAUDE.md`/`AGENTS.md` loading, and a git-backed parent caused `pr_review out-dir` to fall back to `~/.config/pr-review/`.

## Options considered

### Option A — Git submodules at the parent root
Rejected (`fit: fail`). Submodules record a gitlink SHA in the parent on every child commit, break when child repos belong to an external org or have `local-only` never-push policies, and add friction to branch/worktree workflows.

### Option B — Unversioned parent folder with prose-only rules
Rejected (`fit: fail`). Unversioned root `CLAUDE.md` and `Makefile` files drifted against child repos (`npm` vs `pnpm`, phantom paths, broken `_index` links), left `never push` as an honour-system wish, and failed silently in external worktrees.

### Option C — Git-backed workspace docs root ignoring child clones + `--git-common-dir` bridge
Chosen. `100x workspace init` scaffolds `AGENTS.md` + `CLAUDE.md` (`@AGENTS.md`), `README.md`, `.gitignore` (excluding child clones, `*worktree*`, `ARCHIVE-*`, `code-review/`, `.local-*/`) and `.100x.json`, with `--no-git` for unversioned roots. `100x workspace check` audits drift, unlisted clones, gitignore gaps, `local-only` push guards, prunable/archived worktrees and port collisions; `locate` and `hooks/session_start.py` bridge external worktrees via `git rev-parse --git-common-dir`.

## Decision

Option C. It keeps every child repository completely independent while giving cross-repo docs git history, mechanical verification, and external-worktree continuity.

## Consequences

New workspaces get one canonical `AGENTS.md` across harnesses, `pr_review` writes to `<workspace>/code-review/<repo>/` even when the workspace root is git-tracked, and external worktrees in T3 Code or `/tmp` receive a pointer to `<workspace>/AGENTS.md` at `SessionStart`.

## Gaps accepted

| gap | consequence if hit | accepted? | follow-up |
|---|---|---|---|
| Non-Claude harnesses in external worktrees do not run `.claude-plugin` `SessionStart` hooks | Codex or Gemini in `~/.t3/worktrees/*` will not get the automatic hook line | accepted | `templates.md` provides a one-line child `AGENTS.md` rule and T3 `runOnWorktreeCreate` snippet calling `100x workspace locate --cwd .` |
| `W-port-collision` parses markdown `Port` tables rather than Docker Compose / env files | An undocumented port collision in `compose.yml` is not caught statically | accepted | keep workspace `Services and ports` tables authoritative |
