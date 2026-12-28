---
name: workspace
description: >
  Multi-repo workspace, parent directory across sibling repositories, R&D spikes, worktrees,
  playbooks and reviews: scaffold or audit root AGENTS.md routing, gitignore boundaries,
  local-only repos, port map and external worktree links.
---

# Workspace

When work spans multiple repositories, R&D experiments, linked worktrees, PR reviews and
local test harnesses, no single child repository can hold the whole picture — and team
repositories cannot accept personal playbooks or cross-repo harnesses. A **workspace** is
the parent folder above those sibling repositories that holds standing cross-repo context
once, so neither you nor the agent rebuilds it per session.

## Trigger

**Fire when:** setting up or auditing a parent directory for multiple repositories (or one
project growing sibling repos, R&D spikes and worktrees); consolidating scattered clones
into one workspace; deciding where cross-repo rules, playbooks, reviews or worktrees live;
connecting external worktrees back to shared workspace instructions.

**Do not fire when:** a single repository with no sibling projects, R&D incubator or
external harnesses fits the job — write its own `AGENTS.md` (`agent-instructions`) or use
a monorepo tool (`pnpm-workspace.yaml`, `uv` workspace, `Cargo.toml` workspace). Splitting
tasks across parallel subagents inside an approved spec is `orchestrate`.

## Anatomy and precedence

```mermaid
flowchart TB
    subgraph WS["&lt;workspace&gt;/ (git-backed docs root; child repos &amp; worktrees gitignored)"]
        AG["AGENTS.md + CLAUDE.md (@AGENTS.md)\nProjects · Where work goes · Ports · Hard boundaries"]
        SHARED["docs/ (ADRs, PRDs, services) · research/&lt;YYYY-MM-DD&gt;-&lt;topic&gt;/ · playbooks/"]
        LOCAL["worktrees/&lt;repo&gt;/&lt;slug&gt;/ · code-review/&lt;repo&gt;/ · .local-*/ (gitignored)"]
        REPOS["repo-a/AGENTS.md (remote) · repo-b/AGENTS.md (local-only, push disabled)"]
    end
    EXT["External worktree (e.g. ~/.t3/worktrees/… or /tmp/wt-…)"]
    EXT -- "SessionStart + 100x workspace locate\n(git rev-parse --git-common-dir)" --> AG
```

| Layer | Owns | Never owns |
|---|---|---|
| `<workspace>/AGENTS.md` | Project inventory & git/push policy, work-routing table, service startup order & port map, cross-repo contracts (e.g. API → client codegen), shared hard boundaries, playbooks | Repo-internal lint, framework or folder rules (link to `<repo>/AGENTS.md` instead) |
| `<workspace>/<repo>/AGENTS.md` | That repository's build/test commands, architecture and code style — **wins on conflict** | Cross-repo startup order, personal harnesses or sibling repo rules |
| `<workspace>/research/<date>-<topic>/` | Ideas and benchmarks not yet ready for a standalone repo (question and verdict at top) | Production code or restricted/paid data belonging to a `local-only` repo |
| `<workspace>/worktrees/<repo>/<slug>/` | One branch/PR checkout inside the workspace so ancestor `AGENTS.md` loads automatically | Direct edits inside `ARCHIVE-*` worktrees (frozen history) |

Copy-ready templates: [`references/templates.md`](references/templates.md). Moving
existing clones without breaking worktrees, virtualenvs, supervisors or agent memory:
[`references/consolidate-repos.md`](references/consolidate-repos.md).

## T3 Code and external worktrees

IDEs and orchestrators such as T3 Code create isolated checkouts outside `<workspace>/`
(for example `~/.t3/worktrees/<repo>/t3-*` or `/tmp/wt-*`), breaking `../` paths and
ancestor `CLAUDE.md`/`AGENTS.md` discovery:

| Surface | Setup |
|---|---|
| **Child repo in T3 Code** | Register `<workspace>/<repo>/` with `worktree` mode so each thread gets an isolated branch checkout |
| **Workspace root in T3 Code** | Register `<workspace>/` with **`local` mode** (never `worktree`: `.gitignore` excludes child repos, so a root worktree holds no code); add sibling repos as `trackedFolders` when needed |
| **Claude Code in external worktrees** | Automatic: `hooks/session_start.py` traces `git rev-parse --git-common-dir` → main repo → `<workspace>/AGENTS.md` |
| **Codex, Gemini & `runOnWorktreeCreate`** | Resolve workspace via `100x workspace locate --cwd .` and main checkout via `git rev-parse --path-format=absolute --git-common-dir` (snippets in [`references/templates.md`](references/templates.md)) |

## Rules

1. Keep `AGENTS.md` canonical at the workspace root and make `CLAUDE.md` a one-line
   `@AGENTS.md` pointer so every agent harness reads one source of truth.
   *Enforced by:* `100x workspace check` (`W-instructions`, `W-drift`, `W-pointer`)

2. State explicitly that each child repository's own `AGENTS.md`/`CLAUDE.md` wins on its
   internal conventions; link to child files instead of copying their rules into the root.
   *Enforced by:* `100x workspace check` (`W-precedence`)

3. Register every child git repository in the workspace `## Projects` table with its role,
   git/push policy (`remote`, `local-only`, or `none`) and instruction file link.
   *Enforced by:* `100x workspace check` (`W-projects`, `W-unlisted-repo`, `W-missing-path`)

4. Include a `## Where new work goes` routing table mapping work kinds to target repo,
   branch/lane, worktree path and R&D folder; state the target project before editing.
   *Enforced by:* `100x workspace check` (`W-routing`); stating target before edit is review

5. Version workspace docs (`AGENTS.md`, `README.md`, `docs/`, `research/`, `playbooks/`)
   in a workspace git repo whose `.gitignore` excludes every child repo, `*worktree*`,
   `ARCHIVE-*`, `code-review/` and `.local-*/`.
   *Enforced by:* `100x workspace check` (`W-gitignore`)

6. Enforce `local-only` / `never-push` repositories mechanically — either configure no
   remote, set `git remote set-url --push <remote> DISABLED`, or install an executable
   `.git/hooks/pre-push` guard.
   *Enforced by:* `100x workspace check` (`W-local-only`)

7. Place linked worktrees under `<workspace>/worktrees/<repo>/<slug>/` (or `<repo>-worktrees/`
   / `<repo>/.claude/worktrees/`), repair broken worktrees after any folder move, and
   never leave uncommitted edits in `ARCHIVE-*` worktrees.
   *Enforced by:* `100x workspace check` (`W-worktree-prunable`, `W-archive-dirty`, `W-worktree-external`)

8. Assign distinct local ports across services and worktree instances; kill only a PID
   you started and captured, never by process name.
   *Enforced by:* `100x workspace check` (`W-port-collision`); PID discipline is review

9. Before moving existing repositories into a workspace, check open processes (`lsof`),
   then repair worktrees, rebuild virtualenvs and verify zero leftover old paths after
   the move (`references/consolidate-repos.md`).
   *Enforced by:* review (`100x workspace check` catches broken worktrees and dead links post-move)

10. Never store tokens, private keys or pipe-to-shell commands in workspace docs.
    *Enforced by:* `100x workspace check` (`W-secrets`, `W-egress`) and `100x audit_agent_config`

## Verify

```bash
# preview or scaffold a workspace without overwriting existing files (<1s)
100x workspace init . --dry-run
100x workspace init .

# audit instructions, repo inventory, gitignore, local-only guards, worktrees and ports (<1s)
100x workspace check .

# offline status table across every child repo and active worktree (<1s)
100x workspace status .

# resolve the workspace root from any child repo or external worktree (<0.2s)
100x workspace locate --cwd . --json

# check root instruction safety (~0.2s)
100x audit_agent_config .
```

## Failure modes

This skill rejects:

- **Workspace root duplicating child repo rules.** Root says `npm install` after a service
  migrated to `pnpm`, or applies one service's layering rule to a sibling that forbids it.
- **Unlisted clones or phantom links.** A new repo is cloned beside siblings without a
  Projects row (`W-unlisted-repo`), or a renamed folder leaves dead links (`W-missing-path`).
- **Git-backed workspace tracking child repos.** Missing `.gitignore` entries turn child
  clones into accidental gitlinks/submodules or leak `.local-*/` test credentials (`W-gitignore`).
- **Prose-only "never push".** A repo holding licensed or private data says "never push"
  in markdown while `origin` still accepts `git push` (`W-local-only`).
- **Orphaned or hijacking worktrees.** Moving a repo breaks linked worktrees (`prunable`),
  an external worktree loses workspace context without `--git-common-dir` bridging, a
  worktree steals production's port (`W-port-collision`), or someone edits an `ARCHIVE-*`
  checkout (`W-archive-dirty`).
- **38 unindexed spike folders.** R&D experiments dumped at the workspace root instead of
  dated `research/<YYYY-MM-DD>-<topic>/` folders listed in `research/INDEX.md`.

**Honest limitations:**
- Ancestor auto-loading above `.git` varies by agent harness: Claude Code walks parent
  folders up to `$HOME`, whereas tools scoped to `git rev-parse --show-toplevel` and
  external worktrees (`~/.t3/worktrees/…`, `/tmp/wt-…`) rely on `SessionStart` or explicit
  `100x workspace locate` to surface `<workspace>/AGENTS.md`.
- `W-port-collision` inspects markdown `Port` tables, not live container/compose files.
- `workspace check` verifies that child repos are referenced, not that prose about a child
  repo's runtime behaviour is still true.

## Scale

`solo`: high leverage the moment ≥2 repos (e.g. product + data pipeline + R&D) or heavy
worktree stacks share rules or ports.
`small-team (2-10)`: commit the workspace repo (without child clones) so new engineers
clone one parent workspace, run `setup`, and get routing, port maps and cross-repo ADRs.
`org (10+)`: keep personal playbooks in `.local-*/` (gitignored) and shared service
contracts, port allocations and cross-repo ADRs in the team workspace repo.

## One pre-PR rule for the whole workspace

A `.100x-pre-pr.json` in the workspace folder sets, once, how much review and docs work a PR
needs, for every repo under it: `small_lines`, `large_lines`, `risky` and `docs` globs, `mode`.
A repo's own file overrides single keys. Without a file the gate is off. `exclude` (globs relative
to the file) leaves out child repos that are not yours to gate, such as third-party clones or
another organisation's repos. The file must be owned by you and not group- or world-writable.
Detail: `scripts/pre_pr.py` and `hooks/pre_pr_gate.py`.

## Sources

- Canonical `AGENTS.md` + `CLAUDE.md` `@AGENTS.md` pointer (82% of dual-file repos),
  nested-override precedence (`cloudflare/workers-sdk:AGENTS.md`,
  `PostHog/posthog:AGENTS.md`), and deference over duplication:
  `research/21-findings-agent-instruction-corpus.md`.
- Untrusted instruction surface and secret/egress checks:
  `scripts/audit_agent_config.py` (`SOURCE: original`).
- Multi-repo workspace model, git-backed root ignoring sibling clones, `local-only` push
  guard, `ARCHIVE-*` worktree freeze, repo consolidation checklist and `--git-common-dir`
  external worktree bridge (`scripts/workspace.py`, `hooks/session_start.py`):
  `SOURCE: original`.
