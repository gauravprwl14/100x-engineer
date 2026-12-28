---
name: thread-settle
description: >
  Settle thread, close session or wrap up thread with a summary and visual mind map: renders
  Issue, What Was Done, What to Expect and an inline SVG mind map, archives to the vault,
  then settles.
---

# Thread settle

Closing or settling a thread leaves 100+ messages that take minutes to re-read later. This
skill summarizes the session into three plain blocks (**Issue / Goal**, **What Was Done**,
**What to Expect**) plus a visual **Mind Map**, saves it to `~/.config/100x/sessions/`,
renders the card inline when running in T3 Code, and settles the thread at turn end.

## Trigger

**Fire when:** the user asks to "settle this thread", "settle and summarize", "close session",
"wrap up this thread", "end session with a summary", or invokes `/thread-settle` (or `/settle`).

**Do not fire when:** finishing an ordinary turn where the session stays open (`closing_report.py`
covers delegated turn endings), drafting an end-of-day team standup (`closing-update`), or naming
a session to resume later (`session-alias`).

## Steps

| # | step |
|---|---|
| 1 | Synthesize a JSON object matching `100x session_digest schema` from the real conversation: `title` (plain topic), `issue` (1–2 sentences on what opened the thread), `done` (1–6 concrete outcomes with PR/file/command proof), `expect` (1–4 bullets on next state or watch-outs), and `mindmap` (`root` + 2–4 `branches`, each with 1–4 short `items` ≤ 34 chars) |
| 2 | Pipe the JSON to `100x session_digest render --trigger settle-skill --project "<project>" --json`. It reads `$T3CODE_THREAD_ID` / `$CLAUDE_CODE_SESSION_ID` automatically, writes Markdown + HTML to `~/.config/100x/sessions/<YYYY-MM-DD>/`, records the thread/session in `seen.json` (so the background settle watcher will not re-summarize it), and returns `card_html_path` |
| 3 | **Inside T3 Code** (when `html_preview` / `html_render` and `t3_thread_organize` exist, via `tool_search` + `tool_call` if deferred): call `html_preview` on `card_html_path`, call `html_render` with the returned `contentHeight`, and call `t3_thread_organize` with `{"action": "settle"}` (`settlesWhenTurnEnds: true`) |
| 4 | **Outside T3 Code** (standalone CLI): print the 3-part summary in chat along with the saved `html_path` and `md_path` |

## Rules

1. Every digest must validate against `100x session_digest schema`: non-empty `issue`, 1–6
   `done` bullets, 1–4 `expect` bullets, and 2–4 mind-map branches with 1–4 items each.
   *Enforced by:* `100x session_digest render --dry-run` (exits 2 on any schema violation)

2. Every user-derived string in the SVG mind map and HTML summary is HTML-escaped, and the T3
   card HTML sets no outer background, border or side padding on `html` or `body`.
   *Enforced by:* `bash "$(100x root)/tests/test_session_digest.sh"` ("xss escaping" and
   "t3 card styling" cases)

3. Recording a digest marks its `thread:<id>` and `session:<id>` in `seen.json` so background
   auto-settle and `SessionEnd` hooks never duplicate an already-settled summary.
   *Enforced by:* `bash "$(100x root)/tests/test_session_digest.sh"` ("seen dedupe" case)

4. Never run this skill automatically at the end of a normal turn; fire only on an explicit
   settle or session-close request.
   *Enforced by:* review

5. Inside T3 Code, settle via `t3_thread_organize({"action": "settle"})` in the same turn
   after `html_render` (do not restate the rendered card in prose).
   *Enforced by:* convention

## Verify

```bash
100x session_digest schema >/dev/null                # <0.2s, tool and schema resolve
bash "$(100x root)/tests/test_session_digest.sh"     # ~2s, validation, XSS, seen dedupe, indexes
100x session_digest list --limit 5                   # inspect recent settled digests
```

## Failure modes

This skill rejects:

- **Summarizing on every turn** instead of only on settle / session close → rule 4.
- **Unescaped `<script>` or `&` breaking SVG/HTML** when a thread title mentions JSX tags or
  shell operators → rule 2; `session_digest` escapes every text node.
- **A 9-branch mind map with 60-char sentences per node** that overflows mobile and desktop
  viewports → rule 1 caps branches at 2–4 and labels at 34 characters.
- **Double-summarizing** when T3 detaches the session right after `/thread-settle` → rule 3
  marks `seen.json` before `t3_thread_organize` settles the thread.
- **Waking a settled thread** by sending a follow-up message after settlement → step 3 calls
  `t3_thread_organize({"action": "settle"})` in-turn (`settlesWhenTurnEnds: true`).

## Scale

`solo` and `small-team (2-10)`. Turns ephemeral threads into a searchable visual ledger under
`~/.config/100x/sessions/` without touching project repositories.

## Sources

- In-turn settlement (`byOwnAgent: true` → `settleAfterRun`) and post-settle message wake
  behaviour (`thread.unsettled`): `pingdotgg/t3code@357fb754fa:apps/server/src/orchestration-v2/ThreadManagementService.ts`,
  `apps/server/src/orchestration-v2/Orchestrator.ts`.
- Working-memory chunking (~4 branches × ≤4 items) and T3 `html_render` theme-variable contract:
  `skills/explain/SKILL.md`, `SOURCE: original`.
