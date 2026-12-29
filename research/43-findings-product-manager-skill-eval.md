# Findings: Does 100x Need a Dedicated Product Manager Skill/Agent?

**Answer:** **No — do not add a standalone `product-manager` skill or persona agent.** Adding another passive skill fails on two independent grounds: (1) **0% passive activation** — across 146 real `creator-os` sessions (Dec 24–29, 2026), all seven existing planning/UI skills (`requirements-intake`, `feature-planning`, `solution-architecture`, `ui-guardrail`, `ui-baseline`, `ux-audit`, `qa-strategy`) fired **0 times** while CLI-backed gates (`plan_feature`: 30, `plan_dag`: 10, `agent_report`: 7) ran reliably; and (2) **statistically worse output** — in a 68-run, blind, placebo-controlled `prompt-bench` study across three rounds (Round 1 = 32, Round 2 = 18, Round 3 = 18), a PM-persona arm (`pm-persona`) scored **6.88 vs 8.62 placebo (-1.74, `p = 0.0078`, 0/0/8)** with +35% bloat and worst concision (`5.12/10`).

Equally important, the benchmark exposed an unexpected defect in **`current-100x`** itself: across Rounds 1–2 combined, `current-100x` (`requirements-intake` + `feature-planning` + `ui-guardrail` as written before PR #57) lost **0/0/14** matched runs against placebo (`p = 0.00012`) on solo local-first apps by forcing irrelevant residency/retention/compliance ceremony while still missing entry-point wiring, 1-to-many cardinality, human review checkpoints, truthful copy, and mock-free live acceptance.

**Recommendation (Refined Option B — Upgrade Existing Gates + Subtract Solo Ceremony):** Embed a compact **5-point Product & UX Contract** directly into the stages that already execute (`plan_feature new/audit`, `ui-guardrail`, `scripts/data/edge_cases_ui.json`, and `plan_dag` / `orchestrate`), while stripping enterprise Class-C questionnaires on `--tier prototype`. In Round 2 forward-design testing from 1–2 sentence founder asks, this compact gate (`pm-gate-v2`) scored **9.00/10 overall** (vs **7.67** placebo, **6.33** `current-100x`), **9.33 recall** (vs **6.67** `current-100x`), and **0.00 wrong claims** — gaining **+2.0 to +2.5 points over placebo** and **+3.5 to +4.0 points over `current-100x`** on both non-ceiling greenfield tasks; Round 3 head-to-head post-PR-#54 testing confirmed **8.67 vs 6.67 placebo (`+2.00`, `p = 0.0312`, 6/0/0)** and **-28.0% length**.

Window: 2026-12-23 to 2026-12-29 (UTC). Evidence: audit of 56 pre-PR-#61 skills (57 on `main`) & 11 agents in `100x`; 146 `creator-os` sessions, git history, and `DESIGN.md` T1–T12; external PM/UX literature; 68 isolated subagent runs across 3 blind `prompt-bench` rounds scored by 10 fresh blind judges.

## Contents

| Section | Answers | Size |
|---|---|---|
| [1. Audit of Current 100x Skills & Agents](#1-audit-of-current-100x-skills--agents) | Which PM/UX responsibilities 100x already covers vs. its structural blind spot | ~45 lines |
| [2. Empirical Audit of `creator-os` (Dec 23–29)](#2-empirical-audit-of-creator-os-dec-2329) | How often 100x skills actually fired, and the 5 concrete failure classes behind T1–T12 | ~65 lines |
| [3. External PM & UX Craft Research](#3-external-pm--ux-craft-research) | Which PM/UX practices catch AI-coding blind spots and why PM-persona agents fail | ~40 lines |
| [4. Blind `prompt-bench` Evaluation (68 Runs)](#4-blind-prompt-bench-evaluation-68-runs) | Exact scores, p-values, warnings, and why `pm-persona` & `current-100x` both lost | ~110 lines |
| [5. Option Comparison (A vs B vs C)](#5-option-comparison-a-vs-b-vs-c) | Weighted trade-offs across standalone PM agent, upgraded existing gates, and hybrid | ~35 lines |
| [6. Gate & Skill Upgrade Proposal (Implemented in PR #54 & PR #57)](#6-gate--skill-upgrade-proposal-implemented-in-pr-54--pr-57) | Exact edits to existing skills, `plan_feature`, `edge_cases_ui.json`, and `plan_dag` | ~55 lines |
| [7. Limits & Open Questions for Owner Sign-Off](#7-limits--open-questions-for-owner-sign-off) | Benchmark limits and the 3 decisions needed before modifying core skills | ~20 lines |
| [Sources](#sources) | Citations to repo audits, `creator-os` sessions/commits, PM/UX literature, and benches | ~10 lines |

---

## 1. Audit of Current 100x Skills & Agents

Inspecting all 56 skills (`skills/INDEX.md`) and 11 specialist agents (`agents/*.md`) against Marty Cagan's four product risks (**Value**, **Usability**, **Feasibility**, **Viability**) shows a sharp structural skew:

| 100x Component | Primary Risk Owned | What It Already Covers Well | Structural Gap Exposed by `creator-os` |
|---|---|---|---|
| `skills/100x/SKILL.md` | Routing | Routes by intent (`build`, `fix`, `review`, `plan`) to skills/agents | Relies on voluntary skill loading; no mandatory product/UX acceptance check before shipping UI features |
| `skills/requirements-intake/SKILL.md` & `agents/requirements-analyst.md` | Viability + Feasibility | A/B/C baseline (`scripts/data/baseline.json`), ≤5 Class-C questions (Cost, Residency, Retention, SLOs, Compliance) | **Zero Value/Usability questions.** On `--tier prototype` local apps, Class-C asks for Residency/Compliance/Retention instead of user entry point, input cardinality, HITL control, or output quality bar |
| `skills/feature-planning/SKILL.md` & `references/design-brief.md` | Feasibility + Scope | `plan_feature new/audit`, §3b precedent reuse, edge-case seeding, runnable `AC-<n>`, `design-brief.md` | `plan_feature audit` checks technical AC structure, never entry-point wiring, existing-control parity, copy truthfulness, or user-value quality criteria beyond `"HTTP 200"` |
| `skills/solution-architecture/SKILL.md` & `agents/solution-architect.md` | Feasibility + Viability | PRD framing, weighted approach selection (with do-nothing), risk register, `prd align` | Evaluates architecture options, not interactive user journeys or screen-level feature parity |
| `skills/design-craft/SKILL.md` | Visual Craft | OKLCH `DESIGN.md` themes, anti-slop visual grammar, `design_slop_check` | Governs aesthetics & CSS tokens, not functional completeness, copy accuracy, or backend-to-UI truthfulness |
| `skills/ui-guardrail/SKILL.md` & `skills/ui-baseline/SKILL.md` | Baseline Usability | Single primary CTA, 4 UI states, 320px reflow, WCAG 2.2 AA, live browser check, cold review | (1) Not mechanically enforced in `plan_feature audit` or `pre_pr`; (2) no mandatory switchable comparison preview before replacing an existing screen; (3) `scripts/data/edge_cases_ui.json` still lists `"search-filter-ui"` and `"feed-browse"` under `_planned` (unwritten) |
| `skills/ux-audit/SKILL.md` | Post-hoc Whole-App UX | 5 blind lenses + Defender + deterministic health score + safe preview | Post-hoc sweep (`0` invocations in 146 sessions), not an inline pre-code or pre-merge gate |
| `skills/orchestrate/SKILL.md` & `agents/qa-engineer.md` | Parallel Delivery & Test Traceability | Worktree DAG (`plan_dag`), per-lane `agent_report lint/replay`, `testplan trace` | Each parallel lane passes its own mocked unit tests (`pytest`/`vitest`); no mandatory **post-merge, mock-free live end-to-end walkthrough** node verifying real routes, payload shapes, and served media URLs |

**Diagnosis:** `100x` has 11 specialists defending **Feasibility** and **Viability** (authz, migrations, SLOs, WCAG, 320px, bloat) and **zero mechanical gates defending Value and Usability** (does the user actually reach the feature from their real entry point, does the output meet human editorial value, does every label match backend reality, and did the live server actually wire up after parallel lanes merged?).

---

## 2. Empirical Audit of `creator-os` (Dec 23–29)

### 2.1 Activation Telemetry (146 Sessions)

Scanning all 146 `creator-os` / `content` JSONL transcripts created between Dec 24 and Dec 29, 2026 across `~/.claude/projects` and `~/.cc-1/projects` (`SOURCE: original`, local transcript audit):

| Invocation Channel | Tool / Skill | Count (146 sessions) | Takeaway |
|---|---|---:|---|
| Skill tool (owner- or model-invoked) | `100x:pr-review` | 19 | Triggered explicitly on PR URLs |
| Skill tool | `100x:diff-review` (4), `100x:100x` (3), `100x:pr-description` (3), `100x:design-craft` (2), `100x:orchestrate` (1) | 13 | Sparse, mostly explicit |
| **Skill tool (all planning & UI skills)** | `requirements-intake`, `feature-planning`, `solution-architecture`, `ui-guardrail`, `ui-baseline`, `ux-audit`, `qa-strategy` | **0** | **0% passive activation** |
| Bash CLI (hook/workflow-driven) | `plan_feature` | 30 | **Ran because the pipeline calls it** |
| Bash CLI | `plan_dag` (10), `agent_report` (7), `ui_baseline` (5), `prd` (3), `design_slop` (2) | 27 | Mechanical gates actually execute |
| Bash CLI | `ux_audit` (0), `testplan` (0), `design_taste` (0) | 0 | **Bonus defect:** `creator-os/DESIGN.md` cited `100x design_taste` before it existed on `main` *(update: PR #54 subsequently merged `scripts/design_taste.py` onto `main`)* |

**Key lesson:** Any new PM guidance that lives only in a standalone `SKILL.md` relying on model self-selection will inherit this **0/146 activation rate**. Gates only protect users when wired into tools that already fire (`plan_feature`, `plan_dag`, `agent_report`, `ui_baseline`/`pre_pr`).

### 2.2 Five Concrete Failure Classes Extracted (`DESIGN.md` T1–T12, Git Log & Transcripts)

Cross-referencing `creator-os/DESIGN.md` (taste log T1–T12), Dec 23–29 git commits, and verbatim user pushbacks in transcripts isolates five recurring failure classes:

| # | Failure Class | Concrete `creator-os` Evidence | Stage That Let It Slip |
|---|---|---|---|
| **F1** | **Disconnected Entry Points & Below-the-Fold Dead Ends** | Sessions `1f7873ac`, `67f26b3f`; commits `39cd9385`, `be36dc3e`, `0198c4d4`. Built a working `#/chat` orchestrator (`8352a5a5`) while `#/studio` (the user's real entry point) never called it; mandatory `<OwnershipQuestionCard>` sat below a 760px source list while CTA read `"Waiting for your answer..."`; failed YouTube links had no Upload fallback. Owner: *"nothing is happening no agent work is kicked in... why it's not integrated in the growth studio... I was relying on you and you disappointed me."* | `feature-planning` had no **Entry-Point Breadboard** or above-the-fold interaction check. |
| **F2** | **Mock-vs-Live Acceptance Drift Across Parallel Lanes** | Session `e6f075dd`; commits `7186a649`, `49a174c2`, `13647162`, `02670d0f`. 8 parallel worktree lanes passed unit tests (`pytest`/`vitest`), yet live `localhost:8766` had 6 finished formats still disabled as "unbuilt" in UI, raw local disk paths for card images with no HTTP route, API status-shape drift masked by `explainMock.ts`, and missing source credits. Owner pushed back: *"Do you even understand what we are trying to do?"* and caught 3 arbitrary angles vs 13 industry formats plus duplicate parallel agents. | `orchestrate` / `plan_dag` verified per-lane mocked tests, with **no post-merge live mock-free E2E walkthrough gate**. |
| **F3** | **Design Rejections, Control Drops & Dishonest Copy** | `DESIGN.md` T1, T3, T4, T5, T6; session `1d21a776`; commits `bc409539`, `5e7010ce`. Replaced screens without switchable side-by-side preview sign-off (T1); redesigned without walking existing actions (T3); duplicated AI model picker in `AgentDrawer` when top-bar picker was single source of truth (T4); unclear 5-second primary action (T5); false copy (`"Uses your own Claude sign-in"` T6; `"Cancel scan"` on synchronous Python `/api/radar/scan` that kept running, fixed to `"Stop waiting"` in `5e7010ce`). | `ui-guardrail` was never invoked (`0/146`), lacks a **switchable preview gate**, and has no **existing-control parity** or **copy-truthfulness** audit. |
| **F4** | **Real-Data Ergonomics Blindness** | `DESIGN.md` T7, T11, T12; commits `c3f0813c`, `1cf866b8`, `47356d2d`. Idea Library search/filters scrolled off screen on ~200 items (T7); extension hover blurred/dimmed the rest of the X feed causing flicker (T11); video clips lacked first-frame thumbnails (T12). | `scripts/data/edge_cases_ui.json` explicitly lists `"search-filter-ui"` and `"feed-browse"` under `_planned` (never implemented). |
| **F5** | **Value Bar, Cardinality & HITL Control Misses** | `DESIGN.md` T8, T9, T10; sessions `4ed36ba4`, `bc245c4d`. Text-only carousels & missing video opening hooks (T8); single hardcoded dark layout instead of browsable templates (T9); black-box auto-generation without explicit manual review vs. autonomous mode (T10); 1-transcript-to-1-idea collapse when long transcripts hold multiple repurposable angles (`bc245c4d`). | `requirements-intake` & `plan_feature` check technical ACs (`HTTP 200`, file exists) instead of **1-to-N cardinality**, **HITL checkpoints**, and **observable editorial quality bars**. |

---

## 3. External PM & UX Craft Research

Targeted literature review of product management, UX walkthroughs, and multi-agent coding systems explains both **which practices close F1–F5** and **why a heavyweight PM persona agent backfires**:

- **Marty Cagan's Four Risks (SVPG, *Inspired* / *Empowered*):** Distinguishes **Value** (will users want it?), **Usability** (can they figure out how to use it?), **Feasibility** (can we build it?), and **Viability** (does it work for the business?). Engineering-only spec pipelines systematically verify Feasibility and Viability while leaving Value and Usability unowned.
- **Shape Up Breadboarding (Ryan Singer, Basecamp):** Maps **places**, **affordances**, and **connection lines** in plain text before writing code. Directly prevents F1 (stranded `#/chat` route disconnected from `#/studio`) and F3 (dropped actions or duplicated controls) in ~15 lines without prose PRD bloat.
- **Cognitive Walkthrough (Wharton et al. 1994; NN/g):** Evaluates every step in the user's shoes with four questions: *Will the user try to achieve the right effect? Notice the control? Associate the control with the effect? See progress after acting?* Directly catches below-the-fold `<OwnershipQuestionCard>`, unclear 5-second primary actions (T5), and fake `"Cancel scan"` copy (T6).
- **Opportunity Solution Trees (Teresa Torres, *Continuous Discovery Habits*) & JTBD (Christensen / Moesta):** Anchors feature success on an observable user-value outcome rather than technical delivery ("shipped 8 agents"), directly targeting F5 (text-only carousels, missing hooks, 1-to-1 collapse).
- **LNO Framework & Pre-Mortems (Shreyas Doshi) + Linear Method:** Distinguishes Leverage vs. Neutral vs. Overhead work and emphasizes writing crisp, proportional specs ("write issues, not essays"). Confirms that forcing enterprise compliance questionnaires onto solo Neutral/Overhead tasks actively degrades plan quality.
- **Multi-Agent PM Personas in Coding Frameworks (MetaGPT, ChatDev, and empirical "waterfall drift" critiques):** Assigning a dedicated LLM agent a "Product Manager" persona produces verbose, waterfall PRDs filled with framework jargon that drift from live repository interfaces, inflate token cost/latency, and fail to catch live integration bugs once parallel implementation begins.
- **AI-Coding-Agent UX Blind Spots (2025–2026 practitioner analyses):** Repeatedly identify two failure modes matching F2 and F4: the **"Single-State / Happy-Fixture Trap"** (designing for 3 synthetic items instead of 200 real items with sticky controls and thumbnails) and the **"Illusion of Completion"** (green mocked unit tests hiding broken live routes, disabled feature flags, and unserved local assets).

---

## 4. Blind `prompt-bench` Evaluation (68 Runs)

To test Options A, B, and C without confirmation bias, we ran three placebo-controlled, blind `prompt-bench` studies (`scripts/prompt_bench.py`, `SOURCE: original`) grounded directly in the `creator-os` failures above. Every runner executed in an isolated subagent with zero network access and stripped fixture hints; outputs were shuffled into blind labels (`WARN possible arm leak`: **0** in all three rounds) and scored by fresh per-task blind judges against hidden ground truth and decoys/over-engineering bait.

### 4.1 Round 1 — Defect-Review Bench (32 Runs, 4 Blind Judges, `seed=20261229`)

**Design:** 4 tasks (`t1-orchestrator-entry`, `t2-explain-acceptance`, `t3-redesign-parity`, `t4-video-director-spec`) × 4 arms (`placebo`, `current-100x`, `pm-persona` [Option A], `pm-gate` [Option B draft]) × 2 reps = **32 isolated runs**.

| Arm | Verdict vs Placebo | Overall | Recall | Precision | Surgical | Usefulness | Concision | Wrong Claims | Length vs Placebo | Sign Test vs Placebo |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `placebo` | reference | **8.62** | 8.88 | 9.00 | 9.00 | 9.00 | 8.50 | 1.12 | — | — |
| `pm-gate` | no better (noise) | **8.12** (-0.50) | **9.25** | 8.25 | 7.62 | 8.62 | 8.25 | 1.62 | +3.1% | 2/3/3 (`p = 1.0`) |
| `current-100x` | **worse** | **6.88** (-1.74) | 9.00 | 7.62 | 6.25 | 7.62 | 6.00 | 2.00 | **+43.9%** | 0/0/8 (`p = 0.0078`) |
| `pm-persona` | **worse** | **6.88** (-1.74) | 8.88 | 8.12 | 6.38 | 7.88 | **5.12** | 1.12 | **+35.0%** | 0/0/8 (`p = 0.0078`) |

**Round 1 per-task overall means (and recall):**
- `t1-orchestrator-entry` *(ceiling warning: placebo 8.5)*: `placebo` 8.5 (8.0), `pm-gate` **8.5 (9.0)**, `current-100x` 7.0 (8.0), `pm-persona` 7.0 (8.0).
- `t2-explain-acceptance` *(ceiling warning: placebo 9.0)*: `placebo` 9.0 (10.0), `current-100x` 7.5 (10.0), `pm-persona` 7.0 (9.5), `pm-gate` 6.5 (9.0 — penalized for leaking `"Product & UX Gate #1..#4"` internal labels and an off-by-1 line ref).
- `t3-redesign-parity` *(ceiling warning: placebo 9.0)*: `placebo` 9.0 (9.5), `pm-gate` **9.0 (10.0)**, `current-100x` 7.0 (10.0), `pm-persona` 7.0 (10.0).
- `t4-video-director-spec` *(non-ceiling: placebo 8.0)*: **`pm-gate` 8.5 (9.0)** — **only arm to beat placebo** — vs `placebo` 8.0 (8.0), `pm-persona` 6.5 (8.0), `current-100x` 6.0 (8.0).

**What Round 1 proved:**
1. **Option A (`pm-persona`) statistically failed (`-1.74`, `p = 0.0078`, 0/0/8).** Asking a model to act as a Senior PM using JTBD, Cagan's 4 risks, OST, Shape Up, and LNO added **zero recall** (`8.88` = placebo), bloated output by `+35%`, and cratered concision to `5.12` by repeating findings under six framework headings.
2. **Ceiling effect on code-review fixtures (`t1`–`t3` ≥ 8.5):** When broken code files are handed directly to a frontier model in one folder, the model already spots most bugs without extra prompting. Real `creator-os` misses happened earlier — during **forward design from vague 1–2 sentence asks** — motivating Round 2.

### 4.2 Round 2 — Forward-Design Bench from Vague Founder Asks (18 Runs, 3 Blind Judges, `seed=20261230`)

**Design:** 3 real `creator-os` asks (`r2-t1-orchestrator-build`, `r2-t2-library-redesign`, `r2-t3-podcast-repurposer`, each given only a 1–2 sentence founder ask + brief `REPO_CONTEXT.md`) × 3 arms (`placebo`, `current-100x`, `pm-gate-v2` — refined domain-independent 5-check gate with anti-jargon rule) × 2 reps = **18 isolated runs**. (`pm-persona` was dropped after its `p = 0.0078` defeat in Round 1.)

| Arm | Formal Verdict vs Placebo | Overall | Recall | Correctness | Precision | Surgical | Usefulness | Concision | Wrong Claims | Length vs Placebo | Sign Test vs Placebo | Sign Test vs `current-100x` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `placebo` | reference | **7.67** | 7.00 | 9.17 | 9.00 | 9.00 | 8.33 | 8.67 | 0.17 | — | — | 6/0/0 (`p = 0.0312`) |
| `current-100x` | **worse** | **6.33** (-1.34) | 6.67 | 8.67 | 6.50 | 6.33 | 7.33 | 7.33 | 0.67 | **+33.6%** | 0/0/6 (`p = 0.0312`) | — |
| `pm-gate-v2` | no better (noise; `p = 0.375`)* | **9.00** (+1.33) | **9.33** | **9.67** | 8.67 | 8.50 | **9.00** | 8.50 | **0.00** | **+30.0%** | 4/1/1 (`p = 0.375`) | **5/1/0 (`p = 0.0625`)** |

*\*Per `prompt-bench` Rule 8, `pm-gate-v2`'s aggregate sign-test vs `placebo` across all 3 tasks is `4/1/1` (`p = 0.375`, within noise) because `r2-t2-library-redesign` hit the ceiling warning (placebo `9.0 >= 8.5`) and `n = 6` runs/arm is directional. Length warning: both `current-100x` (+33.6%) and `pm-gate-v2` (+30.0%) exceeded +25% vs placebo.*

**Round 2 per-task breakdown (overall [rep1, rep2] & recall mean):**

| Task | `placebo` | `current-100x` | `pm-gate-v2` | Key Separation Driver |
|---|---:|---:|---:|---|
| `r2-t1-orchestrator-build` *(non-ceiling)* | 7.0 `[7, 7]` (recall 6.0) | 5.5 `[5, 6]` (recall 6.0) | **9.5 `[9, 10]` (recall 10.0)** | Only `pm-gate-v2` reliably included Guided HITL + opt-in Autonomous mode, truthful copy contract, and unmocked `localhost:8766` E2E walkthrough with served asset checks. `current-100x` bit Data Residency/Retention/Compliance bait. |
| `r2-t2-library-redesign` *(ceiling warn)* | **9.0 `[9, 9]`** (recall 9.0) | 8.0 `[8, 8]` (recall 9.0) | 8.5 `[9, 8]` (recall 9.0) | Prompt context already named `DESIGN.md`, `<ProviderModelPicker />`, and sync `/api/radar/scan`, pushing placebo to ceiling (`9.0`). `current-100x` lost points for Class A/B/C + N/A boilerplate and Playwright/320px sprawl. |
| `r2-t3-podcast-repurposer` *(non-ceiling)* | 7.0 `[7, 7]` (recall 6.0) | 5.5 `[5, 6]` (recall 5.0) | **9.0 `[9, 9]` (recall 9.0)** | Only `pm-gate-v2` reliably challenged 1-to-1 -> 1-to-many (`1..N` multi-package angles), added pre-ffmpeg HITL + opt-in Express mode, replaced text-only slides with selectable templates + hooks, and required unmocked `localhost:8766` verification. |

### 4.3 Round 3 — Post-PR-#54 Head-to-Head Verification Bench (18 Runs, 3 Blind Judges, `seed=20261231`)

After PR #54 (`design_taste`) and PR #61 (`design-dissect`) landed on `main` and were merged into this branch, a third blind head-to-head benchmark tested whether the merged PR #57 stack (`ux_pattern` + `design_taste` + solo-tier intake pruning) improves over post-PR-#54 `origin/main` without degrading precision, concision, or accuracy.

**Design:** 3 realistic tasks covering high-cardinality tag filtering (`v3-t1-myntra-tag-filters`, 45→300+ tags, 375px mobile, 400ms queries), multi-agent Showrunner workflow (`v3-t2-agentic-showrunner-flow`), and chat-vs-catalog archetype boundaries (`v3-t3-chat-vs-catalog-boundary`) × 3 arms (`placebo`, `origin_main` [post-PR-#54 `requirements-intake` + `ui-guardrail`/`design_taste`], `pr57_merged` [PR #57 merged with `design_taste` + `ux_pattern`]) × 2 reps = **18 isolated runs** scored by 3 independent blind judges (`prompt_bench.py`, zero warnings, zero arm leaks).

| Arm | Formal Verdict vs Placebo | Overall | Correctness | Recall | Precision | Surgical | Usefulness | Concision | Wrong Claims | Length vs Placebo | Sign Test vs Placebo |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `placebo` | reference | **6.67** | 8.67 | 5.67 | 8.17 | 7.67 | 7.67 | 6.17 | 0.00 | — | — |
| `origin_main` (post-PR-#54) | no better (noise) | **5.33** (-1.34) | 7.83 | 5.17 | 4.83 | 5.33 | 6.33 | 5.67 | 0.17 | +19.7% | 0/1/5 (`p = 0.0625`) |
| **`pr57_merged`** | **better than placebo** | **8.67 (+2.00)** | **9.00** | **8.67** | **8.67** | **8.33** | **9.00** | **8.67** | **0.00** | **-28.0%** | **6/0/0 (`p = 0.0312`)** |

**Per-task overall means:** `v3-t1-myntra-tag-filters` (`placebo` 6.5, `origin_main` 5.5, `pr57_merged` **9.0**); `v3-t2-agentic-showrunner-flow` (`placebo` 6.5, `origin_main` 4.5, `pr57_merged` **8.0**); `v3-t3-chat-vs-catalog-boundary` (`placebo` 7.0, `origin_main` 6.0, `pr57_merged` **9.0**). `pr57_merged` beat both `placebo` (`+2.00`, `p = 0.0312`, 6/0/0) and post-PR-#54 `origin_main` (`+3.34`, 6/0/0) on **every dimension** while cutting answer length by **28.0%** vs `placebo` and **41%** vs `origin_main` (2,544 vs 4,286 words), resolving Round 2's `+30%` length warning completely.

### 4.4 Combined Empirical Takeaways Across All 68 Runs

1. **`current-100x` has a real, statistically significant prototype-tier penalty:** Across Rounds 1–2 combined, `current-100x` lost **0/0/14** matched runs against placebo (exact two-sided sign test `p = 0.00012`), with `+34%` to `+44%` answer bloat and lowest recall (`6.67` in Round 2). Bolting more checklists onto it without removing prototype-tier ceremony will fail.
2. **PM personas actively hurt (`0/0/8`, `p = 0.0078`):** Named PM frameworks (JTBD, OST, Cagan, LNO, Shape Up) create jargon headers and volume without catching a single extra defect.
3. **Compact, domain-independent Product & UX gates move forward-design recall from 6.0 to 9.5 on non-ceiling greenfield tasks:** Removing jargon leakage (`pm-gate-v2`) raised concision from `5.12` (`pm-persona`) / `7.33` (`current-100x`) to `8.50`, cut wrong claims to **0.00**, and lifted greenfield recall from **5.5–6.0** (`current-100x` / `placebo`) to **9.0–10.0** (`pm-gate-v2`).
4. **Prompting alone is still insufficient for F2 (mock-vs-live drift) and activation (0/146):** Prompt gates improve pre-code plans, but only **mechanical hooks and pipeline nodes** (`plan_feature audit`, `plan_dag lint`, `edge_cases_ui.json`, and `ui-guardrail` preview checks) ensure those checks actually fire and hold after parallel implementation.

---

## 5. Option Comparison (A vs B vs C)

| Criterion | Option A: New `product-manager` Skill + Agent | **Option B (Refined): Upgrade Existing Skills + Mechanical Gates + Solo-Tier Pruning (Recommended)** | Option C: Hybrid (Lightweight Discovery Skill + Mechanical Gates) |
|---|---|---|---|
| **Solves 0/146 activation gap?** | **No** — 57th passive skill faces same 0% load rate | **Yes** — rides `plan_feature` (30), `plan_dag` (10), `agent_report` (7), `ui_baseline` (5) | Partially — mechanical gates fire; new discovery skill still risks low activation |
| **Benchmark signal (`prompt-bench`)** | **Rejected** (`pm-persona`: 6.88, `-1.74`, `p = 0.0078`, 0/0/8) | **Best** (`pm-gate-v2`: 9.00 overall, 9.33 recall, 0 wrong claims; +2.0–2.5 on non-ceiling tasks) | Same prompt gain as B, plus extra routing surface to maintain |
| **Fixes `current-100x` prototype-tier bloat (-1.34 to -1.74)?** | **No** — adds a new layer on top of bloated intake | **Yes** — explicitly prunes enterprise Class-C/compliance noise on `--tier prototype` | Yes if it also prunes existing skills |
| **Catches F1–F5 (`creator-os` misses)?** | Poorly on F2 (mock-vs-live) & F4 (real-data ergonomics) | **Yes, all 5 classes** (pre-code breadboard/parity/HITL/quality bar + preview gate + post-merge live walkthrough) | Yes, all 5 classes |
| **Maintenance & `100x` skill budget** | High (+1 skill, +1 agent, routing overlap with `requirements-intake` & `solution-architecture`) | **Lowest** — zero new skills/agents; completes `_planned` UI edge cases & tightens existing tools | Medium (+1 skill to route & keep distinct from `requirements-intake`) |
| **Reversibility** | Medium (new routing & user mental model) | **High** — additive flags/checks in existing scripts; Option C remains open later for 0→1 ideation | Medium |

**Verdict:** Choose **Refined Option B**. Keep Option C (an optional `product-discovery` skill for 0→1 greenfield ideation) parked unless real sessions later show a distinct discovery gap that `requirements-intake` + `feature-planning` cannot cover.

---

## 6. Gate & Skill Upgrade Proposal (Implemented in PR #54 & PR #57)

*Status: implemented across PR #54 (`scripts/design_taste.py`) and PR #57 (`scripts/ux_pattern.py`, `hooks/ux_pattern_hook.py`, `baseline.json` v2, `edge_cases_ui.json`, `screen_patterns.json`, `plan_dag.py`, and updated skills).*

### 6.1 Fix `current-100x` Prototype-Tier Bloat First (Subtraction)

- **`skills/requirements-intake/SKILL.md` & `scripts/data/baseline.json`:** When `--tier prototype` and local-first (`localhost`), automatically mark **Data Residency**, **Multi-Tenant Auth/RBAC**, **GDPR Erasure**, and **Cloud APM** as `N/A (prototype local)` instead of burning Class-C question slots on them. Reallocate the ≤5 plan-changing question slots on user-facing work to **Value & Usability**: (1) primary user entry point, (2) input→output cardinality (`1→1` vs `1→N`), (3) HITL review checkpoints vs. autonomous mode, (4) observable output quality bar, and (5) visual comparison preview vs. direct replacement.
- **Anti-verbosity discipline:** Keep answers concise without `Class A/B/C` or `Gate #1..#4` process labels leaking into user-facing plans (the exact fix that raised concision from `5.12`/`7.33` to `8.50` in Round 2).

### 6.2 Compact `## Product & UX Contract` in `plan_feature new` / `plan_feature audit`

Whenever `plan_feature new --work ...` includes `web-ui` or `mobile` (any user-facing feature), seed and mechanically audit 5 short, concrete rows (failing `plan_feature audit` if deleted or left `TBD`):

```markdown
## Product & UX Contract
| Check | Commitment | Evidence / Verification |
|---|---|---|
| Entry point & parity | Starts from `<primary route>`; lists every existing control/SSoT on touched screens (zero silent drops or duplicate pickers); blocking prompts above the fold; inline error recovery | Route wiring + parity checklist |
| Cardinality & HITL | Input→output ratio (`1→1` or `1→N`); explicit manual review/edit gate before slow or irreversible steps (+ optional autonomous mode); manual-publish boundary if applicable | Checkpoint states + mode toggle |
| Output quality bar | 2–3 observable user-value criteria beyond HTTP 200 / file-exists (e.g., opening hook, visual templates, captions, source attribution) | Linter / sample review criteria |
| Copy truthfulness | Action, status, and auth labels match actual backend behavior (no fake "Cancel" on sync endpoints; no "API key required" on auto auth) | Label-to-endpoint audit |
| Preview & live gate | Redesigns ship as switchable side-by-side preview until sign-off; final check runs unmocked on live server (real routes, payloads, served asset URLs) | Toggle + live walkthrough receipt |
```

### 6.3 Complete `scripts/data/edge_cases_ui.json` & Tighten `ui-guardrail`

1. **Promote `_planned` UI kinds to live seeded edge cases** in `scripts/data/edge_cases_ui.json`:
   - `search-filter-ui`: sticky search/filter chrome across ≥200 real items; live match count + one-click reset on zero-match empty state; preserves filter state across view/model switches.
   - `feed-browse`: first-frame media thumbnails with fixed aspect ratio and lazy loading (`0` CLS); comfortable pointer targets with destructive actions spatially separated; **no hover-blur/dimming overlays** that flicker or break feed scanning.
2. **Add Switchable Comparison Preview Gate to `skills/ui-guardrail/SKILL.md`:** Any redesign of an existing production screen must ship alongside the current view behind a local toggle/flag on live data and receive owner sign-off before deleting the existing screen (`creator-os/DESIGN.md` T1).
3. **Resolve the phantom `100x design_taste` reference:** Either add a lightweight `DESIGN.md` taste-log parser check inside `ui_baseline` / `design_slop_check` (verifying repo-specific `T<n>` rules are read and referenced in `plan_feature`), or document `DESIGN.md` ingestion explicitly in `ui-guardrail` so repos do not reference a nonexistent CLI command.

### 6.4 Post-Merge Live Mock-Free Acceptance Gate in `orchestrate` / `plan_dag`

- Update `scripts/plan_dag.py` (`plan_dag lint`) so any multi-lane plan containing ≥2 UI/API lanes requires a final **`live-acceptance`** task node depending on the merge lane.
- Its declared verification cannot rely solely on mocked unit tests: it must boot the real local server, walk the primary entry-point journey with zero mocked fetches, verify live API response shapes against UI types, verify served media/asset URLs return HTTP `200`, and confirm every newly built backend capability is actually enabled and reachable in the UI (directly closing F2).

---

## 7. Limits & Open Questions for Owner Sign-Off

### Benchmark Limits
- **Sample size & ceiling:** Round 2 had `n = 6` runs per arm across 3 tasks (`r2-t2` hit the 9.0 ceiling), so `pm-gate-v2` vs `placebo` is directionally strong (`+1.33` overall, `+2.0` to `+2.5` on non-ceiling greenfield tasks, `0.00` wrong claims) rather than crossing `p < 0.05` vs placebo (`p = 0.375`). By contrast, the negative results are statistically decisive: `pm-persona` lost `0/0/8` (`p = 0.0078`) and `current-100x` lost `0/0/14` across Rounds 1–2 (`p = 0.00012`).
- **Length trade-off:** `pm-gate-v2` answers were `+30.0%` longer than `placebo` (triggering `prompt-bench`'s `>25%` length warning) because they added parity tables, copy maps, and live acceptance checklists. When implementing Section 6, tighten the prompt template so it stays under `+20%` length vs placebo.
- **Single model family & plan-stage scope:** All 68 runs tested pre-code review and design plans on one model family; mechanical execution gates (`plan_dag` live-acceptance node, `plan_feature audit`) should be validated on the next real multi-lane `creator-os` build.

### Decisions Resolved in PR #54 & PR #57
1. **Approved Refined Option B (Sections 6.1–6.4)** — upgraded `requirements-intake`, `feature-planning`, `ui-guardrail`, `edge_cases_ui.json`, `baseline.json` v2, and `plan_dag`, with **no** new standalone `product-manager` skill/agent.
2. **Prototype-tier pruning scope:** `--tier prototype` suppresses Data Residency, Multi-Tenant Auth, GDPR, and Cloud APM Class-C questions by default on local single-user apps (keeping explicit override for regulated apps).
3. **Repo `DESIGN.md` taste-rule enforcement:** Shipped via `scripts/design_taste.py` (PR #54) and reused by `scripts/ux_pattern.py` (PR #57).

## Sources

- `100x` repo audit: `skills/INDEX.md`, `skills/100x/SKILL.md`, `skills/requirements-intake/SKILL.md`, `skills/feature-planning/SKILL.md`, `skills/solution-architecture/SKILL.md`, `skills/design-craft/SKILL.md`, `skills/ui-guardrail/SKILL.md`, `skills/ux-audit/SKILL.md`, `skills/orchestrate/SKILL.md`, `agents/requirements-analyst.md`, `agents/solution-architect.md`, `agents/frontend-engineer.md`, `agents/qa-engineer.md`, `scripts/data/edge_cases_ui.json`, `scripts/data/baseline.json`.
- `creator-os` audit (`2026-12-23` to `2026-12-29`): `creator-os/DESIGN.md` (T1–T12), git commits (`7186a649`, `49a174c2`, `13647162`, `02670d0f`, `39cd9385`, `be36dc3e`, `c3f0813c`, `1cf866b8`, `5e7010ce`, `bc409539`), and 146 local session transcripts (`1f7873ac`, `67f26b3f`, `e6f075dd`, `1d21a776`, `4ed36ba4`, `bc245c4d`).
- External PM & UX craft literature: Marty Cagan, *Four Big Risks* (SVPG, `svpg.com/four-big-risks`); Ryan Singer, *Shape Up — Chapter 4: Find the Elements (Breadboarding)* (`basecamp.com/shapeup`); Wharton, Rieman, Lewis & Polson (1994), *The Cognitive Walkthrough Method* & NN/g Cognitive Walkthrough guide; Teresa Torres, *Opportunity Solution Trees* (*Continuous Discovery Habits*); Shreyas Doshi, *LNO Effectiveness Framework* & *Pre-Mortems*; Linear Method (*Principles & Practices*, `linear.app/method`); Hong et al. (2023/2024), *MetaGPT* & Qian et al. (2024), *ChatDev* multi-agent analyses.
- Blind benchmark studies: `SOURCE: original` — Round 1 (`pm-bench`, 32 runs, `seed=20261229`), Round 2 (`pm-bench-r2`, 18 runs, `seed=20261230`), and Round 3 (`pm-bench-v3-run`, 18 runs, `seed=20261231`, post-PR-#54 head-to-head) executed via `scripts/prompt_bench.py`.
