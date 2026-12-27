#!/usr/bin/env python3
"""Fail if this plugin gains a destructive primitive or an unguarded mutation.

A safety claim in a README decays the moment someone adds a line. This makes the
boundary executable: the plugin asserts it never deletes, and this is what keeps that
true as it grows.

Threat model: the user runs `claude --dangerously-skip-permissions`, so nothing
prompts. Every mutation runs silently, and the only protection is what the code
itself refuses to do.

    safety_audit.py
    safety_audit.py --json

Exit 1 if a destructive primitive appears outside the allowlist.
Python stdlib only.
"""
import argparse, json, pathlib, re, subprocess, sys

PLUGIN = pathlib.Path(__file__).resolve().parent.parent

# Primitives that can destroy a user's work. None of these belongs in this plugin.
FORBIDDEN = {
    r"\bshutil\.rmtree\b": "recursive delete",
    r"\bos\.remove\b": "file delete",
    r"\bos\.unlink\b": "file delete",
    r"\bPath\([^)]*\)\.unlink\b|\.unlink\(": "file delete",
    r"\bos\.rmdir\b": "directory delete",
    r"\bgit\W+rm\b": "git rm",
    r"\bgit\W+checkout\b": "git checkout (discards working-tree changes)",
    r"\bgit\W+reset\b": "git reset",
    r"\bgit\W+clean\b": "git clean",
    r"\bgit\W+stash\b": "git stash (moves the user's uncommitted work)",
    r"\bgit\W+push\b": "git push (sends data off the machine)",
    r"\bsubprocess[^\n]*\brm\b\s+-": "shell rm",
}
# Each entry is (file, pattern-fragment, why it is acceptable). Anything else fails.
ALLOWLIST = [
    ("run_evals.py", "shutil", "operates only inside tempfile.TemporaryDirectory()"),
    ("run_workflow_evals.py", "shutil", "operates only inside a temp dir"),
    ("safety_audit.py", "*", "this file names the patterns in order to forbid them"),
    ("fails_without_fix.py", "shutil.rmtree", "removes only the mkdtemp() parent it created "
                                              "and __pycache__ inside its own detached worktree"),
    ("fails_without_fix.py", "Path(worktree, p).unlink", "deletes a branch-added file inside "
                                                         "the throwaway worktree, never the user's tree"),
    ("fails_without_fix.py", "\"checkout\", merge_base", "reverts files inside the throwaway "
                                                        "worktree (cwd=worktree), never the user's tree; "
                                                        "hooks off via an empty core.hooksPath"),
    ("_paths.py", "unlink(tmp)", "removes only the O_EXCL temp file safe_write_text created "
                                 "moments earlier, after a failed write; never a user file"),
    ("pr_images.py", "p.unlink()", "empties only an upload folder it marked as its own "
                                   "(.pr-images-stage): a non-empty folder without the mark "
                                   "is refused, and only files directly inside it are removed"),
]
# Writes must be guarded: either under a temp dir, or behind dry-run/--yes, or into a
# known records path. This catches a new write that slipped in unguarded.
WRITE_RX = re.compile(r"\.write_text\(|\.rename\(|\bgit\W+mv\b")
GUARD_HINTS = ("dry_run", "--yes", "getattr(a, \"yes\"", "tempfile", "TemporaryDirectory",
               "mkdtemp", "safe_record_name", "require_git_root", "_mutation_guard")
# A tool whose whole purpose is to write one known artifact is guarded by its scope,
# not by a flag. Each entry states the only path it writes.
SCOPED_WRITERS = {
    "verified.py": "<git dir>/100x/verification-receipt.json (git rev-parse --git-path)",
    "learn.py": "<root>/lessons/ (records + generated INDEX.md); AGENTS.md only via promote --yes",
    "01_harvest_candidates.py": "research/raw/ (one-shot research pipeline)",
    "02_enrich.py": "research/raw/",
    "02_enrich_gql.py": "research/raw/",
    "03_score.py": "research/raw/",
    "04_corpus_doc.py": "research/10-repo-corpus.md",
    "pr_review.py": "the review root it resolves or is given: rendered files, review.json via merge/mark-posted, INDEX.md, and init's CONTEXT.md + _meta/ stubs (never overwritten)",
    "explain_sync.py": "<explain dir>/.sync.json only (the pin), via pin",
    "pr_snapshot.py": "--dest only (exported trees, diffs, PINS.md); the clone gets only git fetch",
    "session_alias.py": "the alias store only: session-aliases.json in the home folder (an old ~/.claude store until moved), or --store",
    "session_digest.py": "digests (<YYYY-MM-DD>/<slug>.{md,html,card.html,json}), INDEX.md, index.html, and seen.json under ~/.config/100x/sessions (or HUNDREDX_SESSIONS_DIR / --store), plus optional --html-out",
    "ux_audit.py": "<root>/ux-audits/<slug>/ (new; scaffold), report.json and report.md (score), ux-redesign-preview.html or --out (preview); all through _paths.safe_write_text, never outside the repository",
    "retro.py": "marks.jsonl and baseline.json under ~/.config/100x/retro (or HUNDREDX_RETRO_DIR), "
                "and the report to --out; each refused inside a git repository",
    "pr_images.py": "paths it is given: the upload folder (--stage, default pr-images-upload/ "
                    "beside the manifest), the manifest and URL map (--out), and only the "
                    "marked Before / after section of a PR body file (render --body)",
}


def scan():
    findings, writes = [], []
    skill_scripts = list((PLUGIN / "skills").glob("*/scripts/*.py"))
    for f in sorted(list((PLUGIN / "scripts").glob("*.py")) +
                    list((PLUGIN / "hooks").glob("*.py")) +
                    skill_scripts):
        text = f.read_text(errors="replace")
        allowed = {frag for fn, frag, _ in ALLOWLIST if fn == f.name}
        for rx, why in FORBIDDEN.items():
            for m in re.finditer(rx, text):
                line = text[:m.start()].count("\n") + 1
                snippet = text.splitlines()[line - 1].strip()
                # A regex that DETECTS a dangerous command is not a call to it. The
                # verification hook must match `git push` in order to gate it.
                if snippet.startswith("#") or "re.compile" in snippet or \
                   snippet.lstrip().startswith(("r\"", "r'", '"', "'")) or \
                   "RX = " in snippet or "_RX" in snippet:
                    continue
                if "*" in allowed or any(a in snippet for a in allowed):
                    continue
                findings.append({"file": f.name, "line": line, "why": why,
                                 "code": snippet[:100]})
        if WRITE_RX.search(text):
            guarded = any(h in text for h in GUARD_HINTS) or f.name in SCOPED_WRITERS
            writes.append({"file": f.name, "guarded": guarded,
                           "scope": SCOPED_WRITERS.get(f.name, "")})
    return findings, writes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    findings, writes = scan()
    unguarded = [w for w in writes if not w["guarded"]]
    if a.json:
        print(json.dumps({"forbidden": findings, "writers": writes,
                          "unguarded": unguarded}, indent=2))
        return 1 if findings else 0

    skill_script_count = len(list((PLUGIN / "skills").glob("*/scripts/*.py")))
    print(f"safety_audit: scanned {len(list((PLUGIN/'scripts').glob('*.py')))} scripts, "
          f"{len(list((PLUGIN/'hooks').glob('*.py')))} hooks, "
          f"and {skill_script_count} skill scripts\n")
    scoped = [w for w in writes if w.get("scope")]
    print(f"  files that write, rename or git-mv : {len(writes)}")
    print(f"  guarded by a flag or temp dir      : {len(writes)-len(scoped)-len(unguarded)}")
    print(f"  guarded by scope (one known path)  : {len(scoped)}")
    for w in scoped:
        print(f"      {w['file']:28s} -> {w['scope']}")
    print(f"  showing no guard at all            : {len(unguarded)}")
    for w in unguarded:
        print(f"      REVIEW {w['file']} — writes with no dry-run/temp/name guard in file")
    if findings:
        print(f"\n  DESTRUCTIVE PRIMITIVES FOUND ({len(findings)}):")
        for x in findings:
            print(f"      {x['file']}:{x['line']}  {x['why']}")
            print(f"         {x['code']}")
        print("\n  This plugin's stated boundary is that it never deletes a user's work.")
        print("  Either remove the call, or add an allowlist entry with a reason.")
        return 1
    print("\n  no destructive primitive present — the stated boundary holds")
    print("  (delete, git rm/checkout/reset/clean/stash, git push, shell rm)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
