# How the workspace skill and tool work

> **What:** Gives multiple cooperating repositories, R&D spikes and worktrees one shared set of cross-repo rules, routing and mechanical health checks.
>
> **How:** Scaffolds a git-backed docs root that gitignores child clones, checks repo inventory, push guards, ports and worktrees, and bridges external worktrees at session start.
>
> **Watch out:** Child repositories own their internal lint and code rules; duplicating them in the parent workspace causes drift.

Part of the 100x plugin overview (explain/100x-plugin). When work spans multiple sibling repositories, a private local-only dataset, R&D spikes, code reviews and linked worktrees, no single child repository can own the whole picture. A workspace is the parent directory above them: one canonical AGENTS.md governs between-repo routing, ports and boundaries while each child repo still wins on its own code conventions, and a git-common-dir bridge keeps even external T3 Code worktrees connected.

| | |
|---|---|
| subject | concept · repo `gauravprwl14/100x-engineer` |
| tier | heavy |
| generated | `100x flow build` from `scenario.json`; regenerate it, do not edit |

## Contents

| section | answers |
|---|---|
| [Before you watch](#before-you-watch) | what the change does for a user, what it covers and where it starts |
| [Terms](#terms) | the words a reader outside the module needs |
| [System map](#system-map) | how the parts group and connect, and the journey through them in order |
| [The parts](#the-parts) | what each part does, what goes in and out, why it exists and where to read more |
| [Diagrams](#diagrams) | the flow at a glance, as diagrams |
| [Workflow outline](#workflow-outline) | the code path as pseudocode, each line linked to its step |
| [Map](#map) | which boxes the scenarios use, their role and where they live in the code |
| [Initialize and verify a multi-repo workspace](#initialize-and-verify-a-multi-repo-workspace) | happy scenario `happy`: each step, what it changes and its evidence |
| [Open a T3 Code thread in an external worktree](#open-a-t3-code-thread-in-an-external-worktree) | edge scenario `external-t3`: each step, what it changes and its evidence |
| [What if prose alone guarded local-only repos and child clones?](#what-if-prose-alone-guarded-local-only-repos-and-child-clones) | issue scenario `issue-hazards`: each step, what it changes and its evidence |
| [Fix: workspace check blocks unignored clones and live local-only remotes](#fix-workspace-check-blocks-unignored-clones-and-live-local-only-remotes) | fix scenario `fix-hazards`: each step, what it changes and its evidence |
| [Decision](#decision) | which option was chosen, against what, and when to revisit it |
| [Numbers](#numbers) | every number on the page and what backs it |
| [Code reference](#code-reference) | every function and class in the files behind the page: lines, purpose, who uses it |

## Before you watch

**Set up or consolidate a parent folder for sibling services, private local-only repositories, R&D experiments and PR reviews once, so every session and worktree knows where work goes, which ports belong to whom, and what may never be pushed.**

Why now: Modern agent workflows spawn isolated worktrees outside the parent folder (such as in T3 Code), silently dropping ancestor instruction files unless the workspace link is resolved through git metadata.

Covered here:

- When to use a workspace versus a single repository or monorepo
- Scaffolding root instructions, pointer files and gitignore boundaries safely
- The mechanical checks that catch drift, unlisted clones, live push remotes on local-only repos, broken worktrees and port clashes
- How external T3 Code and temporary worktrees find the parent workspace through git metadata
- Why git-backed workspaces still keep PR review folders beside sibling clones
- Every function in scripts/workspace.py and hooks/session_start.py in the Code reference

Left out:

- Writing a single repository's internal rules (the agent-instructions skill)
- Splitting one approved feature spec across parallel subagents (the orchestrate skill)
- Inspecting live Docker Compose or OS process tables for undeclared ports

| entry point | kind | animated in | note | evidence |
|---|---|---|---|---|
| 100x workspace init [dir] [--no-git] [--dry-run] | command | `happy` (Initialize and verify a multi-repo workspace) |  | `scripts/workspace.py:397` |
| 100x workspace check [dir] [--strict] [--json] | command | `happy` (Initialize and verify a multi-repo workspace) |  | `scripts/workspace.py:662` |
| 100x workspace status [dir] [--json] | command | not animated | prints branch, dirty count, local sync and receipt state across checkouts | `scripts/workspace.py:745` |
| 100x workspace locate [--cwd DIR] [--json] | command | `external-t3` (Open a T3 Code thread in an external worktree) |  | `scripts/workspace.py:786` |
| SessionStart hook: session_start.py | event | `external-t3` (Open a T3 Code thread in an external worktree) |  | `hooks/session_start.py:28` |

## Terms

| term | means | example |
|---|---|---|
| `workspace` | A parent directory holding cooperating repositories, R&D spikes, playbooks, reviews and worktrees. |  |
| `AGENTS.md` | The canonical instruction file at the workspace root read across agent harnesses. |  |
| `CLAUDE.md` | A one-line pointer to AGENTS.md so Claude Code and other tools never drift. |  |
| `local-only` | A child git repository holding private or licensed material that must never push to any remote. |  |
| `worktree` | An extra git checkout of a repository on its own branch, sharing git history with the main clone. |  |
| `external worktree` | A linked worktree placed outside the workspace folder, such as inside T3 Code's cache or a temp folder. |  |
| `git-common-dir` | Git's pointer from any linked worktree back to the main clone's git directory. |  |
| `SessionStart` | The hook run when a new or resumed Claude session starts in a directory. |  |
| `gitignore` | The workspace root file that excludes child clones, worktrees, reviews and local harnesses from workspace git. |  |
| `ARCHIVE` | A prefix marking a frozen historical worktree folder that must never hold uncommitted edits. |  |

## System map

**How a workspace connects sibling repos and worktrees**

Boxes inside the workspace share ancestor instructions; external worktrees reconnect through git metadata.

```mermaid
flowchart LR
  n_you["Engineer"]
  subgraph n_ws_group["Parent workspace"]
    n_ws_docs["Workspace root"]
    n_cli["Workspace CLI"]
    n_repos["Child repositories"]
    n_pr_rev["Review resolver"]
  end
  subgraph n_ext_group["Outside workspace tree"]
    n_wt_ext["External worktree"]
    n_hook["Session hook"]
  end
  n_you -->|"1. init or check"| n_cli
  n_cli ==>|"2. scaffold & audit"| n_ws_docs
  n_cli -->|"3. gitignore & push check"| n_repos
  n_wt_ext -->|"4. session starts"| n_hook
  n_hook ==>|"5. git-common-dir"| n_repos
  n_hook ==>|"5. read AGENTS.md"| n_ws_docs
  n_pr_rev -->|"6. check-ignore"| n_ws_docs
  n_repos ==>|"unignored clone risk"| n_ws_docs
```

| # | step | what happens and why | connections | animated in |
|---|---|---|---|---|
| 1 | Scaffold or check the workspace | You run workspace init or workspace check on a parent folder holding sibling clones, R&D spikes and worktrees. | Engineer → Workspace CLI (init or check) | `happy` |
| 2 | Verify one source of truth and work routing | The CLI checks that AGENTS.md is canonical, CLAUDE.md is a pointer, child repos win inside their code, and a routing table says where work goes. | Workspace CLI → Workspace root (scaffold & audit) |  |
| 3 | Audit child clones, gitignore and local-only guards | Every child clone must be listed, excluded from workspace git, free of port clashes, and blocked from pushing when marked local-only. | Workspace CLI → Child repositories (gitignore & push check) |  |
| 4 | Start a session inside an external T3 worktree | Opening a thread in T3 Code places the worktree outside the workspace folder, where normal parent-folder lookup cannot see AGENTS.md. | External worktree → Session hook (session starts) | `external-t3` |
| 5 | Bridge back through git-common-dir | The SessionStart hook and locate command follow git-common-dir back to the main clone inside the workspace and surface AGENTS.md. | Session hook → Child repositories (git-common-dir); Session hook → Workspace root (read AGENTS.md) |  |
| 6 | Keep PR reviews inside the workspace | Because the git-backed workspace ignores child clones, the review resolver recognizes it as a workspace and writes reviews under code-review/. | Review resolver → Workspace root (check-ignore) |  |

| from | to | what | style | evidence |
|---|---|---|---|---|
| Engineer | Workspace CLI | init or check | call | `scripts/workspace.py:397` |
| Workspace CLI | Workspace root | scaffold & audit | data | `scripts/workspace.py:451` |
| Workspace CLI | Child repositories | gitignore & push check | call | `scripts/workspace.py:512` |
| External worktree | Session hook | session starts | call | `hooks/session_start.py:44` |
| Session hook | Child repositories | git-common-dir | data | `scripts/workspace.py:186` |
| Session hook | Workspace root | read AGENTS.md | data | `hooks/session_start.py:28` |
| Review resolver | Workspace root | check-ignore | call | `scripts/pr_review.py:792` |
| Child repositories | Workspace root | unignored clone risk | risk | `scripts/workspace.py:512` |

## The parts

### Workspace root

*AGENTS.md, CLAUDE.md, .gitignore*

- **What it does:** Holds cross-repo routing, port tables, shared boundaries and cross-project ADRs.
- **Takes in:** Projects table, routing rules and service ports
- **Hands on:** One canonical AGENTS.md loaded across sessions
- **Why it exists:** Team repos cannot store personal playbooks, and scattered notes drift without git.
- **Evidence:** `scripts/workspace.py:32`, `skills/workspace/SKILL.md:19`

### Workspace CLI

*init, check, status, locate*

- **What it does:** Scaffolds new workspaces without overwriting files and runs mechanical checks.
- **Takes in:** Workspace directory or current checkout path
- **Hands on:** Scaffolded docs, check findings or a checkout status table
- **Why it exists:** Turns prose rules like never-push and gitignore isolation into fast checks.
- **Evidence:** `scripts/workspace.py:397`, `scripts/workspace.py:662`, `scripts/workspace.py:745`

### Child repositories

*remote services and local-only corpora*

- **What it does:** Independent git clones that each own their internal build, test and style rules.
- **Takes in:** Scoped code changes on feature branches
- **Hands on:** Service builds, tests and local-only data pipelines
- **Why it exists:** Each repository keeps its own git history and authority over internal conventions.
- **Evidence:** `scripts/workspace.py:105`, `scripts/workspace.py:547`

### Review resolver

*keeps code-review/ inside workspace*

- **What it does:** Resolves where PR review artifacts live when a child repo sits under a git-backed workspace.
- **Takes in:** Child repository path and parent gitignore state
- **Hands on:** Review folder under code-review/repo/
- **Why it exists:** When the workspace gitignores child clones, reviews still belong in the workspace.
- **Evidence:** `scripts/pr_review.py:792`, `scripts/pr_review.py:797`

### Session hook

*bridges workspace at SessionStart*

- **What it does:** Detects when a session starts in an external worktree and points it to parent workspace rules.
- **Takes in:** Session working directory
- **Hands on:** One context line naming the workspace AGENTS.md path
- **Why it exists:** Directory ancestry stops at ~/.t3/worktrees, so without a bridge the session forgets workspace rules.
- **Evidence:** `hooks/session_start.py:28`, `scripts/workspace.py:186`

## Diagrams

### Three workspace use cases

```mermaid
mindmap
  root((workspace))
    Multi-service platform
      sibling team clones
      startup order and ports
      DTO to client codegen
      local test harnesses
    Product plus R and D hub
      live product repo
      local-only corpus
      dated research spikes
      cross-repo decisions
    T3 Code and worktrees
      root in local mode
      repos in worktree mode
      git-common-dir bridge
```

Use a workspace whenever work crosses repo boundaries, mixes push policies, or combines product code with R&D and review artifacts.

Evidence: `skills/workspace/SKILL.md:19`, `skills/workspace/SKILL.md:54`

### How an external T3 worktree finds workspace rules

```mermaid
sequenceDiagram
  participant T as External worktree (~/.t3/worktrees)
  participant H as SessionStart / workspace locate
  participant G as Main clone .git
  participant W as Workspace AGENTS.md
  T->>H: cwd outside workspace
  H->>G: git rev-parse --git-common-dir
  G-->>H: acme/api/.git
  H->>W: walk parents above api
  W-->>T: inject acme/AGENTS.md path
```

Ancestor walking from ~/.t3/worktrees misses the workspace; git-common-dir reconnects it in one hop.

Evidence: `hooks/session_start.py:28`, `scripts/workspace.py:186`, `scripts/workspace.py:213`

## Workflow outline

`run_check(args): workspace verification, as pseudocode`, animated in `happy`:

| in plain words | the code | where it plays out |
|---|---|---|
| Confirm root AGENTS.md and CLAUDE.md do not drift, and check that projects, precedence and work routing are present. | `primary, unmasked = check_pointer_and_sections(ws_root, findings)` | Check verifies links, secrets, repo inventory and gitignore |
| Verify every relative link and import exists on disk, and reject tokens or pipe-to-shell commands. | `check_links_and_secrets(ws_root, findings)` | Check enforces local-only push protection |
| Ensure every child git clone is listed in Projects and excluded by the workspace gitignore. | `check_repos_and_gitignore(ws_root, unmasked, repos, findings)` | Check enforces local-only push protection |
| Verify every local-only repository has no active push remote or blocks pushes with a hook. | `check_local_only_repos(unmasked, repos, findings)` | Check inspects worktrees and port tables |
| Inspect linked worktrees for broken paths, edits inside ARCHIVE folders, or external checkouts. | `for repo in repos: check_repo_worktrees(ws_root, repo, findings)` | PR reviews resolve inside the git-backed workspace |
| Flag any local port claimed by more than one distinct service. | `check_port_collisions(ws_root, findings)` | PR reviews resolve inside the git-backed workspace |

`find_workspace(start_dir): ancestor and external worktree lookup`, animated in `external-t3`:

| in plain words | the code | where it plays out |
|---|---|---|
| Walk parent folders upward toward home looking for an enclosing workspace root. | `direct = walk_for_workspace(cur)` | Session hook runs at startup with the worktree cwd |
| When the session sits inside the workspace tree, return it directly. | `if direct: return {workspace: direct, via: 'ancestor'}` | Session hook runs at startup with the worktree cwd |
| Otherwise ask git where this linked worktree's main clone lives on disk. | `main_repo = find_main_checkout(cur)  # git rev-parse --git-common-dir` | Workspace lookup follows git-common-dir to the main clone |
| Walk above that main clone to find the parent workspace and bridge its rules. | `bridged = walk_for_workspace(main_repo)` | Lookup walks above the main clone to the workspace root |

## Map

| node | role | code |
|---|---|---|
| Engineer | client |  |
| Workspace CLI | service | `scripts/workspace.py` |
| Workspace root | store | `skills/workspace/SKILL.md` |
| Child repositories | service | `scripts/workspace.py:105` |
| External worktree | external | `skills/workspace/SKILL.md:54` |
| Session hook | edge | `hooks/session_start.py:28` |
| Review resolver | worker | `scripts/pr_review.py:792` |

## Initialize and verify a multi-repo workspace

`happy` · happy


| # | what happens | state after | evidence |
|---|---|---|---|
| 1 | **You initialize a workspace above sibling clones** The folder already holds a service clone, a private local-only dataset repo, and an early prototype. | no change | `scripts/workspace.py:397`, `skills/workspace/SKILL.md:19` |
| 2 | **The CLI discovers child clones and writes non-destructively** It writes AGENTS.md, a CLAUDE.md pointer within 12 lines, README.md, indexes and gitignore, keeping any existing file untouched. | ws_docs[state] = `"scaffolded"` | `scripts/workspace.py:105`, `scripts/workspace.py:397`, absent: any file or directory deletion call in workspace.py (`git grep` finds 0 in `scripts/workspace.py`) |
| 3 | **Check verifies single source of truth, precedence and routing** Root rules govern between-repo choices, child repos win inside their own code, and a routing table maps tasks to repos and lanes. | holds cur = `"scaffolded"` | `scripts/workspace.py:451`, `scripts/workspace.py:41`, `scripts/workspace.py:51` |
| 4 | **Check verifies links, secrets, repo inventory and gitignore** Every child clone, worktree folder and local harness must be gitignored by the workspace git repo so git add never records submodules. | no change | `scripts/workspace.py:486`, `scripts/workspace.py:512` |
| 5 | **Check enforces local-only push protection** Any child repo marked local-only must have no remote, a disabled push URL, or an executable pre-push hook. | no change | `scripts/workspace.py:535`, `scripts/workspace.py:547`, `skills/workspace/SKILL.md:93` |
| 6 | **Check inspects worktrees and port tables** Broken prunable worktrees, dirty ARCHIVE checkouts and duplicate service ports fail the check; external worktrees emit a concise warning. | no change | `scripts/workspace.py:583`, `scripts/workspace.py:648` |
| 7 | **PR reviews resolve inside the git-backed workspace** Because the parent workspace gitignores child clones, Review resolver keeps code-review/<repo>/ inside the workspace. | no change | `scripts/pr_review.py:792`, `scripts/pr_review.py:797` |
| 8 | **Check exits clean and status prints all active checkouts** Every git call finishes within 5 s with zero network calls, skipping frozen ARCHIVE worktrees. | no change | `scripts/workspace.py:662`, `scripts/workspace.py:745`, `scripts/workspace.py:33` |

## Open a T3 Code thread in an external worktree

`external-t3` · edge


| # | what happens | state after | evidence |
|---|---|---|---|
| 1 | **T3 Code opens a thread in an external worktree** The checkout lives under ~/.t3/worktrees, outside the workspace folder, so ancestor walking misses workspace AGENTS.md. | no change | `skills/workspace/SKILL.md:54` |
| 2 | **Session hook runs at startup with the worktree cwd** Direct ancestor lookup finds no workspace above ~/.t3/worktrees. | no change | `hooks/session_start.py:44`, `scripts/workspace.py:213` |
| 3 | **Workspace lookup follows git-common-dir to the main clone** Git points back to the main repository's .git folder inside the workspace. | no change | `scripts/workspace.py:186` |
| 4 | **Lookup walks above the main clone to the workspace root** It finds the parent workspace's AGENTS.md without needing fragile relative ../ paths. | holds found = `"empty"` | `scripts/workspace.py:213`, `scripts/workspace.py:156` |
| 5 | **Session hook injects the workspace rules pointer** Non-Claude harnesses and T3 setup scripts get the exact same path by calling workspace locate. | no change | `hooks/session_start.py:28`, `scripts/workspace.py:786` |

## What if prose alone guarded local-only repos and child clones?

`issue-hazards` · issue · origin: what-if · severity high

> What-if: this is not in the code. It shows why the real design is the way it is.

Fixed by: `fix-hazards`.

| # | what happens | state after | evidence |
|---|---|---|---|
| 1 | **A workspace tracks docs in git without ignoring a new clone** Someone clones a new service beside the others and forgets to update .gitignore. | ws_docs[state] = `"broken-gitlink"` | *inferred* |
| 2 | **A local-only dataset repo gains an origin remote** Markdown still says never push, while origin accepts pushes. | hazards = 1 | *inferred* |
| 3 | **Broken gitlinks land in workspace git and private data can push** | **repos failed** (unguarded push remote) | *inferred* |

## Fix: workspace check blocks unignored clones and live local-only remotes

`fix-hazards` · fix


Steps 1–1 are the same as `issue-hazards`; this table starts where it diverges.

| # | what happens | state after | evidence |
|---|---|---|---|
| 2 | **Workspace check flags both the unlisted clone and missing gitignore** W-unlisted-repo and W-gitignore fail immediately before you commit workspace docs. | ws_docs[state] = `"checked"` | `scripts/workspace.py:512` |
| 3 | **Workspace check flags the active push remote on the local-only repo** W-local-only fails until the remote is removed, pushurl is set to DISABLED, or a pre-push hook is installed. | no change | `scripts/workspace.py:535`, `scripts/workspace.py:547` |
| 4 | **After updating gitignore and disabling push, check exits clean** | no change | `scripts/workspace.py:662` |

## Decision

| option | solves it | pros | cons |
|---|---|---|---|
| Git-backed docs root ignoring child clones + git-common-dir bridge **(chosen)** | pass | Versions cross-repo rules and ADRs without coupling child git histories<br>Bridges external T3 and temp worktrees automatically | Needs .gitignore updated when a new child clone is added (enforced by check) |
| Git submodules at the parent root | fail | Built into git | Dirty gitlink commits on every branch switch<br>Cannot mix org-owned remotes with never-pushed local repos cleanly |
| Unversioned parent folder with prose rules and ../ paths | fail | Zero setup | No history on root rules or playbooks<br>Breaks inside external worktrees like ~/.t3/worktrees |

**Deciding factor:** Child repositories keep complete independence while cross-repo instructions gain version history, mechanical checks, and external-worktree continuity.
**Revisit when:** Agent harnesses standardize cross-worktree workspace discovery natively.
**Source:** decisions/ADR-0011-workspace-uses-git-backed-docs-root-with-gitignored-repos-and-git-common-dir-worktree-bridge.md

## Numbers

| name | value | tag | backed by |
|---|---|---|---|
| `pointer_cap` | 12 lines | verified | `scripts/workspace.py:34` |
| `git_timeout` | 5 s | verified | `scripts/workspace.py:33` |

## Code reference

Read from the code by `100x code_ref`: names, lines and docstrings are the code's own; a note is the page author's one-line summary.

### `scripts/workspace.py`

Scaffold, audit and inspect multi-project workspaces.

| symbol | lines | what it does | used by | branches |
|---|---|---|---|---|
| `is_git_ignored` | 80–93 | True when `ws_root`'s git repository ignores `target`. | `check_repos_and_gitignore`, `is_workspace_root` | 4 |
| `list_child_repos` | 105–123 | Sorted child directories under `ws_root` that carry their own `.git` directory. | `is_workspace_root`, `run_check`, `run_init`, `run_status` | 10 |
| `is_workspace_root` | 156–183 | True when `candidate` is a multi-project workspace root, never a plain repo. | `walk_for_workspace` | 17 |
| `find_main_checkout` | 186–199 | Main working tree for `cwd` (resolves linked worktrees via --git-common-dir). | `find_workspace` | 5 |
| `find_workspace` | 213–236 | Locate workspace for `start_dir`: direct ancestor first, then worktree bridge. | `run_locate`, `run_status` | 6 |
| `run_init` | 397–439 | Scaffolds workspace docs, gitignore and .100x.json non-destructively, with --dry-run and --no-git. | `main` | 16 |
| `check_pointer_and_sections` | 451–483 | Checks AGENTS.md and CLAUDE.md pointer alignment plus precedence, Projects and routing sections. | `run_check` | 14 |
| `check_links_and_secrets` | 486–509 | Verifies local markdown links and imports exist, and rejects secret tokens or pipe-to-shell commands. | `run_check` | 10 |
| `check_repos_and_gitignore` | 512–532 | Flags unlisted child git clones and any clone, worktree or local harness not ignored by workspace git. | `run_check` | 11 |
| `has_push_guard` | 535–544 | True when a local-only repo has an executable pre-push hook, no remotes, or disabled push URLs. | `check_local_only_repos` | 8 |
| `check_local_only_repos` | 547–558 | Ensures every child repo marked local-only or never-push cannot push to a live remote. | `run_check` | 7 |
| `check_repo_worktrees` | 583–616 | Flags prunable worktrees and dirty ARCHIVE checkouts as errors, and external worktrees as a grouped warning. | `run_check` | 11 |
| `check_port_collisions` | 648–659 | Flags any local port assigned to multiple distinct services across workspace tables. | `run_check` | 4 |
| `run_check` | 662–701 | Runs all workspace checks and exits non-zero on errors (or warnings under --strict). | `main` | 15 |
| `run_status` | 745–783 | Prints an offline table of branch, dirty files, upstream counts and verification receipts across checkouts. | `main` | 17 |
| `run_locate` | 786–800 | Prints the resolved workspace root from any child directory or external worktree. | `main` | 4 |

### `hooks/session_start.py`

SessionStart: a few lines of standing context.

| symbol | lines | what it does | used by | branches |
|---|---|---|---|---|
| `_build_workspace_bridge_line` | 28–41 | When `cwd` is an external worktree of a repo inside a workspace, point at the | `main` | 5 |
| `main` | 44–69 | Builds SessionStart context lines, adding the external-worktree workspace pointer when bridged. | — | 7 |
