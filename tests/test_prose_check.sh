#!/usr/bin/env bash
# Regression suite for prose_check.py. Every rule has a planted violation, and every clean
# fixture must produce 0 findings: a prose linter that flags good writing gets ignored.
# Fixtures are synthetic (evals/fixtures/prose/). Run: bash tests/test_prose_check.sh
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PC="$ROOT/scripts/prose_check.py"
FX="$ROOT/evals/fixtures/prose"
OUT="$(mktemp -d)"; trap 'rm -rf "$OUT"' EXIT

PASS=0; FAIL=0
ok()  { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad() { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; sed 's/^/       /' "$OUT/pc.out"; }
run() { python3 "$PC" "$@" >"$OUT/pc.out" 2>&1; echo $? >"$OUT/pc.exit"; }

detects() { # detects <rule> <fixture> [prose_check args...]
  local rule="$1" fx="$2"; shift 2
  run "$@" "$FX/bad/$fx"
  grep -q "\[$rule\]" "$OUT/pc.out" && ok "$rule: detected in bad/$fx" || bad "$rule: NOT detected in bad/$fx"
}
clean() { # clean <fixture> [prose_check args...]
  local fx="$1"; shift
  run "$@" "$FX/good/$fx"
  grep -q "prose_check: 0 finding" "$OUT/pc.out" && ok "clean: good/$fx has 0 findings" || bad "false positive in good/$fx"
}

echo "--- detection: one planted violation per rule"
detects body-budget                pr-over-budget.md      --kind pr --diff-lines 40
detects long-paragraph             long-paragraph.md      --kind doc
detects claim-without-evidence     claim-no-evidence.md   --kind pr --diff-lines 40
detects claim-without-evidence     claim-phrasing.md      --kind pr --diff-lines 40
detects filler-phrase              filler.md              --kind pr --diff-lines 40
detects self-ticked-box            ticked-box.md          --kind pr --diff-lines 40
detects history-section            history.md             --kind pr --diff-lines 40
detects heading-overload           heading-overload.md    --kind pr --diff-lines 40
detects long-bullet                long-bullet.md         --kind pr --diff-lines 40
detects missing-issue-link         missing-issue-link.md  --kind pr --diff-lines 40
detects review-comment-no-severity review-no-severity.md  --kind review-comment
detects review-comment-multi-ask   review-multi-ask.md    --kind review-comment
detects review-comment-no-scenario review-no-scenario.md  --kind review-comment
detects reply-fixed-no-sha         reply-no-sha.md        --kind reply
detects summary-first              doc-heading-wall.md    --kind doc
detects summary-first              doc-long-opening.md    --kind doc
detects code-comment-narration     code-comment-narration.txt --kind code-comment

run --kind code-comment "$FX/bad/code-comment-narration.txt"
[ "$(grep -c "\[code-comment-narration\]" "$OUT/pc.out")" = 4 ] && ok "code-comment-narration: all 4 mechanics lines flagged" \
  || bad "code-comment-narration: expected 4 findings"

echo "--- claim phrasing: each form is a claim, the ordinary verb is not"
python3 - "$ROOT/scripts" <<'PY' >"$OUT/pc.out" 2>&1 && ok "CLAIM_RX: claim forms flagged, ordinary verbs not" || bad "CLAIM_RX table"
import sys
sys.path.insert(0, sys.argv[1])
from prose_check import check_text
claims = ["The tests passed.", "CI passed.", "The build passes.", "Verified the retry.",
          "I verified that it retries.", "I tested the export.", "We've tested it.",
          "Tested locally.", "Tested against the sandbox.", "Confirmed that it retries.",
          "Confirmed it works.", "Confirmed locally.", "100% coverage on the parser.",
          "All tests pass."]
plain = ["Values are passed by reference.", "The token is confirmed by email.",
         "The signature is verified by the gateway.", "A tested pattern is the opt-in.",
         "The flag is passed to the worker.", "Each check is tested by the CI job."]
rule = "claim-without-evidence"
missed = [c for c in claims if not any(f["rule"] == rule for f in check_text(c + "\n", "doc"))]
wrong = [c for c in plain if any(f["rule"] == rule for f in check_text(c + "\n", "doc"))]
assert not missed and not wrong, (missed, wrong)
PY

echo "--- the combined slop body trips most rules at once"
run --kind pr --diff-lines 40 "$FX/bad/pr-slop.md"
for r in body-budget missing-issue-link claim-without-evidence filler-phrase history-section \
         long-paragraph long-bullet self-ticked-box heading-overload; do
  grep -q "\[$r\]" "$OUT/pc.out" && ok "pr-slop: $r" || bad "pr-slop: $r missing"
done
grep -q "pr-slop.md:15: \[self-ticked-box\]" "$OUT/pc.out" && ok "findings carry the right line number" \
  || bad "line number for the first ticked box"

echo "--- no false positives on clean input"
clean pr-small.md             --kind pr --diff-lines 40
clean pr-template.md          --kind pr --diff-lines 40
clean pr-verified.md          --kind pr --diff-lines 40
clean review-must.md          --kind review-comment
clean review-nit.md           --kind review-comment
clean review-ask.md           --kind review-comment
clean review-conventional.md  --kind review-comment
clean reply-done.md           --kind reply
clean reply-kept.md           --kind reply
clean doc.md                  --kind doc
clean commit.txt              --kind commit
clean chat.md                 --kind chat
clean code-comment.txt        --kind code-comment
clean code-comment-why.txt    --kind code-comment
clean ordinary-verbs.md       --kind doc
clean code-blocks-verified.md --kind doc
run --kind doc "$ROOT/docs/WRITING.md"
grep -q "prose_check: 0 finding" "$OUT/pc.out" && ok "clean: docs/WRITING.md passes its own check" \
  || bad "docs/WRITING.md has findings"

echo "--- thresholds scale with the diff"
run --kind pr --diff-lines 400 "$FX/bad/pr-over-budget.md"
grep -q "\[body-budget\]" "$OUT/pc.out" && bad "body-budget fired for a 400-line diff" \
  || ok "body-budget: 2,500+ chars is within budget for a 400-line diff"
run --kind pr --diff-lines 40 "$FX/bad/pr-images-budget.md"
grep -q "\[body-budget\]" "$OUT/pc.out" && bad "body-budget counted image lines" \
  || ok "body-budget: image lines are not counted (3,000+ chars, mostly images, 40-line diff)"
run --kind pr --diff-lines 250 "$FX/bad/history.md"
grep -q "\[history-section\]" "$OUT/pc.out" && bad "history-section fired for a 250-line diff" \
  || ok "history-section: allowed when the diff is 200+ lines"
run --kind pr "$FX/bad/pr-over-budget.md"
grep -q "body-budget skipped" "$OUT/pc.out" && ok "pr without --diff-lines says body-budget was skipped" \
  || bad "missing skip notice without --diff-lines"

echo "--- exit codes"
run --kind pr --diff-lines 40 "$FX/bad/pr-slop.md"
[ "$(cat "$OUT/pc.exit")" = 0 ] && ok "default: exit 0 even with findings" || bad "default exit was $(cat "$OUT/pc.exit")"
run --kind pr --diff-lines 40 --strict "$FX/bad/pr-slop.md"
[ "$(cat "$OUT/pc.exit")" = 1 ] && ok "--strict: exit 1 with findings" || bad "--strict exit was $(cat "$OUT/pc.exit")"
run --kind reply --strict "$FX/good/reply-done.md"
[ "$(cat "$OUT/pc.exit")" = 0 ] && ok "--strict: exit 0 on clean input" || bad "--strict clean exit was $(cat "$OUT/pc.exit")"
run --kind doc "$FX/good/no-such-file.md"
[ "$(cat "$OUT/pc.exit")" = 2 ] && ok "unreadable input: exit 2" || bad "unreadable exit was $(cat "$OUT/pc.exit")"
python3 "$PC" --kind reply - <"$FX/bad/reply-no-sha.md" >"$OUT/pc.out" 2>&1
grep -q "^-:1: \[reply-fixed-no-sha\]" "$OUT/pc.out" && ok "stdin '-' is read and named '-'" || bad "stdin input"

echo "--- check_text() contract"
python3 - "$ROOT/scripts" <<'PY' >"$OUT/pc.out" 2>&1 && ok "check_text returns {rule, line, message} dicts" || bad "check_text contract"
import sys
sys.path.insert(0, sys.argv[1])
from prose_check import check_text
found = check_text("Fixed, thanks.\n", "reply")
assert found == [{"rule": "reply-fixed-no-sha", "line": 1, "message": found[0]["message"]}], found
assert check_text("Done in 3f9c2ab: dropped the retry.\n", kind="reply") == []
assert check_text("closes #1\n\n- Small fix.\n", "pr", diff_lines=5) == []
try:
    check_text("x", "tweet")
    raise SystemExit("unknown kind accepted")
except ValueError:
    pass
PY

echo "--- ui-without-images: a UI diff shows Before / after, or says there is none"
python3 - "$ROOT/scripts" <<'PY' >"$OUT/pc.out" 2>&1 && ok "flags a UI diff with no image; passes image, 'No UI change', tests-only and non-UI" || bad "ui-without-images: $(cat "$OUT/pc.out")"
import sys
sys.path.insert(0, sys.argv[1])
from prose_check import check_text
rule = lambda text, files: [f for f in check_text(text, "pr", changed_files=files) if f["rule"] == "ui-without-images"]
body = "closes #1\n\n- Adds the filter.\n"
assert rule(body, ["src/Filter.tsx", "api/filter.py"]), "UI diff without image not flagged"
assert rule(body, ["styles/app.scss"]), "stylesheet-only diff not flagged"
for view in ("app/views/users/index.html.erb", "app/views/users/show.haml", "app/views/a/_row.html.slim",
             "src/app/filter/filter.component.ts", "src/app/filter/filter.component.html"):
    assert rule(body, [view]), f"{view} not treated as a UI file"
assert not rule(body, ["config/database.yml.erb", "src/app/filter/filter.service.ts",
                       "src/app/filter/filter.component.spec.ts"]), "non-view .erb/.ts flagged as UI"
assert not rule(body + '\n<img src="a.png" width="400">\n', ["src/Filter.tsx"]), "<img> tag not seen as an image"
assert not rule(body + "\n<IMG src=a.png>\n", ["src/Filter.tsx"]), "upper-case <IMG> not seen as an image"
assert not rule(body + "\n| Before | After |\n|---|---|\n| ![a](a.png) | ![b](b.png) |\n", ["src/Filter.tsx"])
assert not rule(body + "\nhttps://github.com/user-attachments/assets/0f1e2d3c\n", ["src/Filter.tsx"])
assert not rule(body + "\nNo UI change.\n", ["src/Filter.tsx"])
assert not rule(body, ["src/Filter.test.tsx", "src/__tests__/a.tsx", "e2e/f.spec.ts"])
assert not rule(body, ["api/filter.py", "README.md"])
assert not rule(body, None), "no file list must mean no check"
PY

echo "--- ui-without-try-it: a UI diff has a Try it as a user section, or says there is no user-facing change"
python3 - "$ROOT/scripts" <<'PY' >"$OUT/pc.out" 2>&1 && ok "flags a UI diff with no Try it section; passes the heading, 'No user-facing change', tests-only and non-UI" || bad "ui-without-try-it: $(cat "$OUT/pc.out")"
import sys
sys.path.insert(0, sys.argv[1])
from prose_check import check_text
rule = lambda text, files: [f for f in check_text(text, "pr", changed_files=files) if f["rule"] == "ui-without-try-it"]
body = "closes #1\n\n- Adds the filter.\n"
assert rule(body, ["src/Filter.tsx", "api/filter.py"]), "UI diff without Try it not flagged"
assert rule(body, ["app/views/users/index.html.erb"]), "Rails view not treated as UI"
assert not rule(body + "\n## Try it as a user\nYou are Maya.\n", ["src/Filter.tsx"]), "heading not accepted"
assert not rule(body + "\n### try it\n", ["src/Filter.tsx"]), "lower-case, deeper heading not accepted"
assert not rule(body + "\nNo user-facing change.\n", ["src/Filter.tsx"])
assert not rule(body + "\nNo UI change.\n", ["src/Filter.tsx"])
assert rule(body + "\nI will try it later.\n", ["src/Filter.tsx"]), "prose mention must not count as the section"
assert rule(body + "\n```\n## Try it as a user\n```\n", ["src/Filter.tsx"]), "heading inside a code fence counted"
assert rule(body + "\n<!--\n## Try it as a user\n-->\n", ["src/Filter.tsx"]), "heading inside an HTML comment counted"
images = lambda text, files: [f for f in check_text(text, "pr", changed_files=files) if f["rule"] == "ui-without-images"]
assert not images(body + "\nNo user-facing change.\n", ["src/Filter.tsx"]), "rule 13's phrase must also satisfy the image check"
assert not rule(body, ["src/Filter.test.tsx", "src/__tests__/a.tsx", "e2e/f.spec.ts"])
assert not rule(body, ["api/filter.py", "README.md"])
assert not rule(body, None), "no file list must mean no check"
PY

echo "--- local-image: a PR body image must be hosted, not a path on disk"
python3 - "$ROOT/scripts" <<'PY' >"$OUT/pc.out" 2>&1 && ok "flags local and empty image targets; passes http(s), fenced, code-span and commented ones" || bad "local-image: $(cat "$OUT/pc.out")"
import sys
sys.path.insert(0, sys.argv[1])
from prose_check import check_text
rule = lambda text, kind="pr": [f["line"] for f in check_text(text, kind) if f["rule"] == "local-image"]
assert rule("closes #1\n\n| ![a](shots/a.png) | <img src=\"b.png\" width=\"400\"> |\n") == [3, 3]
assert rule("closes #1\n\n<IMG SRC=/tmp/x.png>\n") == [3], "unquoted upper-case src not seen"
assert rule("closes #1\n\n![Uploading a.png…]()\n") == [3], "unfinished upload placeholder not seen"
assert rule("closes #1\n\n![a](https://github.com/user-attachments/assets/x)\n<img src='http://e.com/a.png'>\n") == []
assert rule("closes #1\n\n```\n![a](a.png)\n```\n`![b](b.png)`\n<!-- ![c](c.png) -->\n") == []
assert rule("![a](a.png)\n", "doc") == [], "local-image is a pr-only rule"
PY

echo "--- answer-not-first / unexplained-id: detection and realistic clean answers"
python3 - "$ROOT/scripts" <<'PY' >"$OUT/pc.out" 2>&1 && ok "clarity rules: preambles and bare ids flagged, clean answers pass" || bad "clarity rules: $(cat "$OUT/pc.out")"
import sys
sys.path.insert(0, sys.argv[1])
from prose_check import check_text
def rules(text, kind="chat"):
    return [f["rule"] for f in check_text(text, kind) if f["rule"] in ("answer-not-first", "unexplained-id")]
for opener in ("Great question! The cache is stale.", "**Good question.** It is stale.",
               "Let me explain how the cache works.", "Let me first check the logs.",
               "Here's what I found.", "Here is what I changed:", "I'll start by reading the hook.",
               "## Summary\n\nThe cache is stale."):
    assert rules(opener + "\n") == ["answer-not-first"], (opener, rules(opener + "\n"))
assert rules("Great question, it is stale.\n", "reply") == ["answer-not-first"]
assert rules("Great question, it is stale.\n", "doc") == [], "doc is not a short-text kind"
assert rules("## Root cause\n\nStale cache.\n", "reply") == [], "a heading opener is chat-only"
for text in ("This breaks R3.\n", "Fixed F7 and moved on.\n", "B11 is still open.\n",
             "The upload fails (see R3).\n", "The key risk is B11.\n"):
    assert rules(text) == ["unexplained-id"], (text, rules(text))
for kind in ("reply", "review-comment"):
    assert "unexplained-id" in rules("[NIT] same as R3.\n", kind), kind
found = check_text("All good.\n\nR3 again, then R3.\n", "chat")
assert [(f["rule"], f["line"]) for f in found] == [("unexplained-id", 3)], "once per id: %r" % found
clean = [
    "Yes, the retry is safe: the handler is idempotent.",
    "No. The upload goes to S3, and the EC2 role already allows it.",
    "Done in 3f9c2ab: the p95 latency is back under the P95 budget.",
    "Sure, the flag is off by default.",
    "Let me know if you want the longer version.",
    "Here's the fix: close the handle before renaming.",
    "The H1 title is missing on the Q3 report, and the M2 build is unaffected.",
    "Use an R2 bucket or a B2 bucket; both speak the S3 API.",
    "The F1 score rose; press F5 to reload, or F12 for the console.",
    "Press Ctrl+F7 to run the spell check.",
    "Hit F9 to set a breakpoint.",
    "Use F2 to rename the symbol.",
    "Vitamin B6 is fine.",
    "The B1 plan on Azure costs more.",
    "Press F5, then F9.",
    "The F7 key runs the spell check.",
    "R3) never commit secrets. R3 covers fixtures.",
    "DeepSeek R1 and an A4 page are unrelated to the C4 diagram.",
    "Put the total in cell B4 and sum the range B2:B9.",
    "The `R3` variable in the snippet is a register.",
    "See https://example.com/docs/R3 for the table.",
    "R3 (never commit secrets) is the rule this breaks. R3 applies to fixtures too.",
    "This breaks the no-secrets rule (R3). Fix R3 first.",
    "Two findings:\n\n- F7: the handle leaks on error.\n- B11: the total is off by one.\n\nF7 first, then B11.",
    "| id | what |\n|---|---|\n| F7 | handle leak |\n\nFix F7 today.",
    "**R3**: no secrets in fixtures. The diff breaks R3.",
    "B11, the double-charge bug, is fixed. B11 had no test.",
    "The model is EC2 r5.large in us-east-1, built with B2B traffic in mind.",
]
wrong = [(t, rules(t + "\n")) for t in clean if rules(t + "\n")]
assert not wrong, wrong
PY

echo
echo "prose_check: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
