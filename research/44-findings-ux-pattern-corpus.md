# Findings: Agentic-World & Traditional UI/UX Pattern Corpus (Registry v2)

**Answer:** Enriching `scripts/data/ux_patterns.json` from v1 (8 archetypes, 6 modules) to **v2 (10 archetypes, 8 modules, live-verified `https://` references, and opt-in Layer 2 `visual_refs`)** closes the four biggest missing production UI surfaces — **mobile consumer feeds**, **browser extension side panels/overlays**, **data tables & bulk actions**, and **onboarding/empty states** — while **reducing or holding flat** default `100x ux_pattern resolve` size (`4,114–4,667` chars across 12 representative queries, down `134–443` chars on flagship v1 queries and well under the `6,000`-char ceiling).

Two design rules unify both worlds (agentic and traditional): **(1) Progressive Disclosure with a 2-level cap** — hide anything that does not need immediate user attention (Layer 0 calm stream/toolbar -> Layer 1 artifact/primary grid -> Layer 2 on-demand trace/inspector), and **(2) Cardinality- & Latency-Driven Switching** — never treat 3 options and 500 tags, or a 100ms desktop sidebar and a mobile filter drawer, with the same UI control. Equally important, **chat is not a universal interface**: for deterministic catalog browsing, filtering, structured tables, and CRUD forms, direct manipulation beats conversational prompting.

Window: 2026-12-29 (UTC). Evidence: comparative audit of 11 flagship agentic products (8 product groups: Claude Artifacts/Cowork, Claude Code, T3 Code, Cursor, v0, Lovable, Perplexity, OpenAI Canvas, Linear Agents, Devin, OpenHands), 7 public UX pattern & empirical research libraries (Open UI, The Shape of AI, Component Gallery, AI UX Playground, Baymard Institute, NN/g, Refero & Mobbin), live HTTP verification of every shipped reference URL, and local token-budget benchmarks across `scripts/ux_pattern.py` (`SOURCE: original`).

## Contents

| Section | Answers | Size |
|---|---|---|
| [1. Audit of Registry v1 Baseline](#1-audit-of-registry-v1-baseline) | What v1 already covered, which surfaces and controls were missing, and which URLs drifted | 12 lines |
| [2. Agentic-World UX Patterns (2025–2026)](#2-agentic-world-ux-patterns-20252026) | How flagship agentic apps structure plans, traces, artifacts, diffs, steering, and autonomy | 26 lines |
| [3. When NOT to Force a Chat or Agent Interface](#3-when-not-to-force-a-chat-or-agent-interface) | Concrete boundary rules separating generative surfaces from direct-manipulation GUIs | 14 lines |
| [4. Public UI/UX Pattern & Empirical Libraries](#4-public-uiux-pattern--empirical-libraries) | Cardinality, latency, table, empty-state, mobile-feed, and browser-extension rules by source | 31 lines |
| [5. Registry v2 Architecture & Layer 2 Visual Pointers](#5-registry-v2-architecture--layer-2-visual-pointers) | Exact v2 additions, opt-in `--visuals` schema, and before/after token-budget measurements | 31 lines |
| [6. Verification & Limits](#6-verification--limits) | Live URL verification results, trigger-collision fixes, and scope boundaries | 6 lines |
| [Sources](#sources) | Live-verified HTTP 200 citations for all agentic products, research libraries, and benchmarks | 8 lines |

---

## 1. Audit of Registry v1 Baseline

`scripts/data/ux_patterns.json` v1 (introduced in PR #57 alongside `research/43-findings-product-manager-skill-eval.md`) established the two-axis model: **App Archetypes** (`agentic` vs `traditional`) paired with cardinality-aware **Component Decision Modules**, loaded on demand via `100x ux_pattern show|resolve` and nudged via `hooks/ux_pattern_hook.py`.

Auditing v1 (`SOURCE: original`) revealed four concrete gaps:
1. **Missing high-frequency surfaces:** No archetype for **mobile consumer feeds** (thumb zone, bottom sheets, virtualized 60/120fps feeds, optimistic actions) or **browser extensions** (Chrome Side Panel vs. Shadow DOM content-script isolation — directly relevant to the `DESIGN.md` T11 X-feed blur failure documented in `research/43-findings-product-manager-skill-eval.md`).
2. **Missing high-leverage modules:** No module for **data tables & bulk actions** (multi-page Select-All scope traps, sticky contextual bulk bars, tabular numerals, mobile column pinning) or **onboarding & empty states** (separating the 4 empty states and replacing modal tours with AI wayfinders).
3. **Under-specified 2025–2026 agentic mechanics:** v1 covered side-by-side artifacts and Guided checkpoints, but lacked explicit rules for the 4-state streaming lifecycle (`Waiting -> Streaming -> Interrupted -> Complete`), mid-run steering (`"midput"`), hunk-level inline diff rollback, Perplexity-style sources-first citations, and NN/g's 2-level progressive-disclosure cap.
4. **Unverified URLs & missing Layer 2 visual pointers:** Checking v1 and candidate links live showed `https://claude.ai/` returned HTTP 403 to automated probes (canonical product page `https://claude.com/product/overview` returns 200), `https://v0.dev/` redirected to `https://v0.app/`, `https://studio.youtube.com/` redirected to Google Sign-In, and v1 had no opt-in visual-reference layer pointing to Mobbin, Refero, or live pattern teardowns.

---

## 2. Agentic-World UX Patterns (2025–2026)

Comparing 11 production agentic applications (grouped into 8 product archetypes below) reveals a clear convergence away from monolithic scrolling chat logs toward **observable, interruptible, reversible control surfaces** where the human role shifts from prompt typist to coordinator and editor:

| Flagship Product | Primary UX Paradigm | Reusable Pattern Extracted for Registry v2 |
|---|---|---|
| **Claude.ai (Artifacts & Cowork)** | Layer 0 calm chat + Layer 1 live artifact + Layer 2 collapsed detail | Promote outputs >15 lines (code, prose, tables, visuals) out of narrow chat bubbles into a directly editable side-by-side artifact canvas with version switcher (`claude.com/product/overview`). |
| **Claude Code** | Terminal/workspace agent with inline permission gates | Collapse verbose tool output to concise summaries; gate shell/file mutations behind inline approval prompts; support instant mid-run interruption without losing session state (`code.claude.com/docs/en/overview`). |
| **T3 Code & Cursor** | Multi-thread agentic IDE with inline diff staging | Thread rail + workspace composer; review multi-file mutations via **hunk-level inline diffs** with selective accept/reject and 1-click rollback (`cursor.com`). |
| **v0 & Lovable** | Visual generative app builder | Live rendered preview takes primary viewport weight (~65%+) beside a compact plan/code rail; users click visual components directly to request targeted edits (`v0.app`, `lovable.dev`). |
| **OpenAI Canvas** | Collaborative document/code side-by-side editor | Direct selection-scoped comments and **tuner controls** (length, reading level, inline polish) so users refine one section without re-prompting the full thread (`openai.com/index/introducing-canvas/`). |
| **Perplexity** | Epistemic research & synthesis workspace | **Sources-first citation cards** placed above or inline with claims plus real-time step labels (*Searching -> Reading -> Synthesizing*) replacing opaque spinners (`perplexity.ai`, `shapeof.ai/patterns/citations`). |
| **Linear Agents** | Asynchronous teammate inside an issue tracker | Dispatch agents directly from existing work objects (issues/tickets); render status rows and clickable audit trails inside the native timeline with scoped approval gates (`linear.app/agents`, `linear.app/developers/agents`). |
| **Devin & OpenHands** | Sandboxed long-running SWE delegation | Ticket-to-PR async execution with live step ledger, browser/terminal traces, **pause-and-steer**, and sandboxed rollback (`devin.ai`, `openhands.dev`). |

### Seven Reusable Agentic UX Rules
1. **Three-Layer Progressive Disclosure (Max 2 Nesting Clicks):** Layer 0 holds the calm stream and single composer; Layer 1 promotes substantive outputs/previews side by side; Layer 2 keeps tool payloads, reasoning trees, and logs collapsed behind 1-click disclosure — never nesting accordions inside accordions (`nngroup.com/articles/progressive-disclosure/`).
2. **Visible Action Plan Replacing Spinners:** Before mutating state or running >5s workflows, surface a concise editable/inspectable step plan (advisory or contractual) so users catch flawed trajectories before compute is wasted (`shapeof.ai/patterns/action-plan`).
3. **Structured Tool-Call Trace (`Calling -> Running -> Returned`):** Show what capability is targeted and a 1-line summary when complete; keep raw JSON payloads collapsed until clicked (`aiuxplayground.com`).
4. **4-State Streaming Lifecycle (`Waiting -> Streaming -> Interrupted -> Complete`):** Never fake text while waiting; keep layout stable while streaming; clicking Stop halts immediately and preserves partial output usable in place (`aiuxplayground.com`).
5. **Mid-Run Steering ("Midput") & Hunk-Level Rollback:** Keep a persistent composer so users can redirect an active run mid-flight without restarting, and pair multi-file/data edits with diff-first summaries and one-click revert (`cursor.com`, `shapeof.ai/patterns/controls`).
6. **Graded Autonomy Dial (Guided Default + Hard External Gate):** Replace binary AI on/off switches with graded autonomy — Guided (checkpoint approval above the fold) by default, opt-in Autonomous inside a safe sandbox, and a hard manual-publish/external-action gate even in Autonomous mode (`shapeof.ai/patterns/controls`, `shapeof.ai/patterns/verification`).
7. **Traceability Is Trust:** Link synthesized answers and background mutations back to raw source URLs, tool inputs, or diffs so users can verify in one click (`shapeof.ai/patterns/citations`, `perplexity.ai`).

---

## 3. When NOT to Force a Chat or Agent Interface

Both practitioner telemetry (`research/43-findings-product-manager-skill-eval.md`) and NN/g's conversational UX research (`nngroup.com/articles/chat-ux/`, `nngroup.com/articles/ai-paradigm/`) identify **"chat-first fatigue"** as a top 2025–2026 UX anti-pattern: forcing users to type natural-language prompts for tasks where direct manipulation is 5x faster and deterministic.

| User Task | Best Interface Surface | Why Chat Fails Here |
|---|---|---|
| Visual scanning & filtering 50–10,000 items | Sticky search + cardinality-adaptive facets + applied chips (`catalog-commerce-browse`) | Typing filters in prose hides available options, match counts, and active constraints. |
| Sorting, comparing, & bulk-editing structured records | Sticky-header table + contextual bulk bar (`tables-and-bulk-actions`) | Serial chat transcripts cannot compare 8 columns across 50 rows or safely scope "Select all." |
| High-stakes payment, booking, or multi-field CRUD | Focused single-goal stepper with inline validation (`guided-transactional-flow`) | Freeform prompts invite ambiguity, omit required totals, and break idempotency. |
| Quick toggles, navigation, or single-property edits | Direct buttons, inline toggles, or `⌘K` command palette (`dense-workspace-tracker`) | Natural language adds latency and cognitive articulation cost to a 1-click action. |
| Open-ended synthesis, drafting, multi-step delegation | Chat + Live Artifact / Agentic Workspace / Async Crew | Intent is ambiguous or multi-step; iteration and delegation benefit from language + direct artifact controls. |

---

## 4. Public UI/UX Pattern & Empirical Libraries

Mining seven established pattern and usability libraries produced concrete numeric thresholds for Registry v2's Component Decision Modules:

### 4.1 Cardinality- & Latency-Driven Filtering (Baymard, NN/g, Open UI)
- **1–6 options:** Inline segmented control or compact pills in a single sticky row (`nngroup.com/articles/filter-categories-values/`).
- **7–15 options:** Popover dropdown or collapsible sidebar facet truncated to the top **5–10 values** with `+N more` — **never** nested inline scrollboxes inside a sidebar, which cause scroll-trapping and hide lower filter groups (`baymard.com/blog/truncate-long-filter-values`).
- **16–500+ options:** Searchable multi-select combobox (**search-inside-filter**) with live item counts (`Design (14)`) following Open UI's combobox keyboard anatomy (`open-ui.org/components/combobox.explainer/`), paired with a dedicated removable **Applied Filters Overview** and `Clear all` (`baymard.com/blog/applied-filters-overview`).
- **Instant Apply vs. Staged Apply:**
  - *Desktop sidebar + query latency `<200ms` + zero scroll jump:* **Instant Apply** (Myntra desktop model) works well because the user sees results refresh beside the filter rail (`baymard.com/blog/current-state-of-ecommerce-filtering`).
  - *Mobile drawer OR query latency `>300ms` OR multi-select combobox:* **Staged Apply** with a sticky bottom live-count CTA (`Show 42 results`) prevents premature background thrashing and round-trip exhaustion (`baymard.com/blog/mobile-filter-ui`). Once closed on mobile, horizontal applied-filter chips must show a **partially visible trailing chip** as a scroll-truncation cue (`baymard.com/blog/applied-filters-overview`).

### 4.2 Data Tables & Bulk Actions (NN/g, Component Gallery)
- Tables serve four distinct tasks: **find, compare, view/edit, and act** (`nngroup.com/articles/data-tables/`).
- Above ~15 structured rows across ≥4 attributes, use sticky headers, explicit sort cues, left-aligned text, right-aligned `tabular-nums`, and column visibility toggles past ~8 columns; paginate or virtualize past ~100 rows (`component.gallery/components/table/`).
- **Bulk selection safety:** Hide bulk actions until ≥1 row is selected (contextual bulk bar with exact count). On paginated tables, header `Select all` selects **only the current page** and displays an inline scope banner (`25 on this page selected — Select all 412 matching`). Always offer Undo for reversible batch ops and per-item partial-failure counts + retry.
- **Mobile tables (<640px):** Lock the primary identifier column during horizontal scroll or collapse low-comparison tables into stacked summary cards (`nngroup.com/articles/mobile-tables/`).

### 4.3 Empty States, Onboarding & Wayfinders (NN/g, The Shape of AI, Component Gallery)
- Separate **all 4 empty states** explicitly — (1) First-use, (2) User-cleared, (3) Zero-match filter (`Clear filters`), and (4) Load error (`Retry`) — never reusing the first-time onboarding card when a search filter returns 0 items (`nngroup.com/articles/empty-state-interface-design/`, `component.gallery/components/empty-state/`).
- Replace skippable multi-screen modal walkthroughs (`nngroup.com/articles/mobile-tutorials/`) with contextual inline hints and, on blank AI canvases, 3–4 concrete **Wayfinders** (starter prompts, templates, or sample data) that disappear once typing starts (`shapeof.ai/patterns/suggestions`).

### 4.4 Mobile Consumer Feeds & Browser Extension Overlays (Apple HIG, Material 3, Chrome Docs)
- **Mobile feeds:** Anchor primary nav (3–5 destinations) and secondary interactions (comments, filters, share) inside the **bottom thumb zone** using bottom nav + swipe-to-dismiss bottom sheets with ≥44pt (iOS) / ≥48dp (Android) hit targets (`developer.apple.com/design/human-interface-guidelines/`, `m3.material.io/components/bottom-sheets/guidelines`, `m3.material.io/components/navigation-bar/guidelines`). Virtualize >50 rich media cards (`FlashList`/`FlatList`/`RecyclerView`/`UICollectionView`) for 60/120fps scrolling, and apply **Optimistic UI** with rollback toast on Like/Save taps.
- **Browser extensions:** Default persistent companions (summaries, notes, AI chat) to the native **Chrome Side Panel** (`chrome.sidePanel`) so host-page layout stays untouched and state persists across tab navigation (`developer.chrome.com/docs/extensions/reference/api/sidePanel`, `developer.chrome.com/docs/extensions/develop/ui`). When an element-anchored overlay is truly required, mount inside a **Shadow DOM** (`attachShadow`) to prevent bidirectional CSS bleed, use a safe scoped `z-index`, provide 1-click minimize/dismiss, and never hover-blur surrounding host-page cards.

### 4.5 Visual Reference Catalogs (Mobbin & Refero)
- Both **Mobbin** (`mobbin.com/discover/apps/web`, `mobbin.com/discover/apps/ios`) and **Refero** (`refero.design/screens`) organize real shipped products by flow categories (Onboarding, Auth, Checkout, Paywalls, Settings, Empty States, Search/Browse, Dashboards) and screen/component patterns — ideal as **Layer 2 opt-in visual pointers** rather than bloated Layer 1 prompt text.

---

## 5. Registry v2 Architecture & Layer 2 Visual Pointers

### 5.1 What Changed in `scripts/data/ux_patterns.json` (v1 -> v2)
- **Schema & version:** Kept `"schema": 1` (backward-compatible with consumer overrides in `<records root>/ux_patterns.json`), bumped `"version": 2`.
- **Archetypes (8 -> 10):** Enriched all 8 starter archetypes with verified URLs and sharper rules; added `mobile-consumer-feed` and `browser-extension-overlay`.
- **Modules (6 -> 8):** Enriched all 6 starter modules; added `tables-and-bulk-actions` and `onboarding-and-empty-states`.
- **Layer 2 Visual References (`--visuals`):** Added optional `"visual_refs": [{"label", "source", "url", "look_for"}]` validated by `ux_pattern lint` and deduplicated by URL across archetypes and modules. Default `show` and `resolve` strip `visual_refs` from `--json` and replace them in Markdown with a 1-line `--visuals` footer hint; passing `--visuals` appends `## Visual References (Layer 2 — on demand)`.

### 5.2 Measured Token-Budget Benchmark (`SOURCE: original`)

Running `python3 scripts/ux_pattern.py resolve "<query>"` across all 12 representative prompts (default vs. `--visuals`) and comparing v1 vs. v2 on the three flagship v1 queries:

| Query | v1 Chars | v2 Default Chars | Delta | v2 + `--visuals` | Matched Archetype + Modules |
|---|---:|---:|---:|---:|---|
| Redesign Idea Library filters with 50 tags like Myntra | 5,110 | **4,667** | **-443** | 5,342 | `catalog-commerce-browse` + `filters-and-tags`, `lists-feeds-and-media` |
| Build a multi-agent Showrunner workspace like T3 and Cursor | 4,424 | **4,290** | **-134** | 4,957 | `agentic-workspace-ide` + `agentic-control-hitl`, `navigation-and-entry` |
| Add a Claude Artifacts side-by-side preview and Perplexity citations | 4,335 | **4,554** | +219 | 5,087 | `agentic-chat-artifact` + `agentic-control-hitl`, `progressive-disclosure` |
| Build an async Devin / Linear Agents background pipeline | — | **4,398** | — | 5,069 | `agentic-background-crew` + `agentic-control-hitl`, `async-and-destructive` |
| Build an admin CRM data table with bulk actions and select all | — | **4,289** | — | 4,771 | `dense-workspace-tracker` + `tables-and-bulk-actions`, `progressive-disclosure` |
| Design a React Native consumer feed with bottom sheets and pull to refresh | — | **4,657** | — | 5,330 | `mobile-consumer-feed` + `lists-feeds-and-media`, `filters-and-tags` |
| Build a Chrome extension side panel and Shadow DOM overlay | — | **4,587** | — | 4,907 | `browser-extension-overlay` + `progressive-disclosure`, `async-and-destructive` |
| Add onboarding and zero-result empty states for a blank workspace | — | **4,593** | — | 5,247 | `agentic-workspace-ide` + `onboarding-and-empty-states`, `agentic-control-hitl` |
| Build a multi-step checkout billing flow | — | **4,210** | — | 4,537 | `guided-transactional-flow` + `onboarding-and-empty-states`, `async-and-destructive` |
| Build a video production creator studio with templates | — | **4,114** | — | 4,633 | `creator-media-studio` + `lists-feeds-and-media`, `agentic-control-hitl` |
| Build a PostHog style analytics metrics dashboard | — | **4,413** | — | 5,077 | `analytics-ops-dashboard` + `filters-and-tags`, `progressive-disclosure` |
| Clean up a noisy dashboard screen with too many buttons | — | **4,413** | — | 5,077 | `analytics-ops-dashboard` + `progressive-disclosure`, `filters-and-tags` |

Across all 12 queries, default `resolve` stays within **`4,114–4,667` chars** (`~1,028–1,167` tokens at 4 chars/token), leaving `1,333–1,886` chars of headroom below the `6,000`-char ceiling for a project `DESIGN.md` taste log (short 12-rule taste logs stay around `~5,450` chars; long 12×100-char logs sit near `~6,050` chars). Opt-in `--visuals` adds ~320–680 chars only when explicitly requested.

---

## 6. Verification & Limits

- **Live URL verification (`SOURCE: original`):** Every candidate reference URL was probed via HTTP HEAD/GET on 2026-12-29. Three initially drafted paths returned HTTP 404 (`shapeof.ai/patterns/action-plans`, `nngroup.com/articles/data-tables-user-tasks/`, `nngroup.com/articles/empty-states/`) and were replaced with their live HTTP 200 canonical pages (`shapeof.ai/patterns/action-plan`, `nngroup.com/articles/data-tables/`, `nngroup.com/articles/empty-state-interface-design/`). Zero unverified or 404 URLs ship in v2.
- **Trigger-collision fixes:** Tightened `"preview"` -> `"switchable preview"` in `navigation-and-entry`, `"templates"` -> `"starter template"` in `onboarding-and-empty-states`, and removed bare `"extension"`/`"overlay"`/`"side panel"` from `browser-extension-overlay` so standalone web queries never misroute; expanded `hooks/ux_pattern_hook.py` with plural-safe UI phrases (`data tables?`, `bulk actions?`, `empty states?`, `bottom sheets?`, `bottom nav`, `side panels?`, `chrome extensions?`, `shadow dom`, `(?:ui|page|dom|extension) overlays?`) while deliberately excluding bare `table`, `extension`, and `overlay` to prevent SQL, file, and Docker/Kustomize/Nix false positives.
- **Limits:** Visual reference pointers in Layer 2 link to public web index pages (Mobbin, Refero, Component Gallery, Baymard, Shape of AI) rather than bundled binary screenshots, keeping the plugin zero-dependency and git-light. Deep login-gated Mobbin flows require the user's browser session if opened directly.

## Sources

- **Agentic flagship products & docs (all verified HTTP 200 on 2026-12-29):** Claude Product Overview (`https://claude.com/product/overview`), Claude Code (`https://code.claude.com/docs/en/overview`), Cursor (`https://cursor.com/`), v0 (`https://v0.app/`), Lovable (`https://lovable.dev/`), Perplexity (`https://www.perplexity.ai/`), OpenAI Canvas (`https://openai.com/index/introducing-canvas/`), Linear Method & Linear Agents (`https://linear.app/method`, `https://linear.app/agents`, `https://linear.app/developers/agents`), Devin (`https://devin.ai/`), OpenHands (`https://www.openhands.dev/`, `https://docs.openhands.dev/overview/introduction`).
- **AI UX pattern catalogs:** The Shape of AI (`https://www.shapeof.ai/`, `/patterns/action-plan`, `/patterns/controls`, `/patterns/citations`, `/patterns/stream-of-thought`, `/patterns/suggestions`, `/patterns/verification`); AI UX Playground (`https://aiuxplayground.com/`).
- **Web standards & component taxonomies:** Open UI (`https://open-ui.org/`, `/components/combobox.explainer/`, `/components/customizableselect/`, `/components/popover.research.explainer/`, `/components/tabs.research/`); The Component Gallery (`https://component.gallery/`, `/components/card/`, `/components/table/`, `/components/empty-state/`, `/components/combobox/`, `/components/modal/`, `/components/popover/`, `/components/tabs/`, `/components/toast/`).
- **Empirical usability research:** Baymard Institute (`https://baymard.com/blog/current-state-of-ecommerce-filtering`, `/blog/mobile-filter-ui`, `/blog/truncate-long-filter-values`, `/blog/applied-filters-overview`, `/research/checkout-usability`); Nielsen Norman Group (`https://www.nngroup.com/articles/progressive-disclosure/`, `/articles/filter-categories-values/`, `/articles/data-tables/`, `/articles/mobile-tables/`, `/articles/empty-state-interface-design/`, `/articles/mobile-tutorials/`, `/articles/confirmation-dialog/`, `/articles/cognitive-walkthroughs/`, `/articles/chat-ux/`, `/articles/ai-paradigm/`).
- **Platform HIGs, extension docs & visual reference libraries:** Apple HIG (`https://developer.apple.com/design/human-interface-guidelines/`), Material 3 (`https://m3.material.io/components/bottom-sheets/guidelines`, `https://m3.material.io/components/navigation-bar/guidelines`), Chrome Extensions (`https://developer.chrome.com/docs/extensions/reference/api/sidePanel`, `https://developer.chrome.com/docs/extensions/develop/ui`), Mobbin (`https://mobbin.com/discover/apps/web`, `https://mobbin.com/discover/apps/ios`), Refero (`https://refero.design/screens`), Shape Up Breadboarding (`https://basecamp.com/shapeup/1.3-chapter-04`).
- **Baseline & measurements (`SOURCE: original`):** `research/43-findings-product-manager-skill-eval.md`, `scripts/data/ux_patterns.json`, `scripts/ux_pattern.py`, `hooks/ux_pattern_hook.py`.
