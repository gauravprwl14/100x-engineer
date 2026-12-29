#!/usr/bin/env python3
"""Find project facts the user already taught in past sessions, and what they keep repeating.

Two read-only reports over past Claude Code session transcripts:

    corrections  replies the user pushed back with (pushback.py's classifier), from sessions
                 whose working directory is inside this project or one of its git worktrees,
                 most recent first, so lasting facts in them can go into `100x facts add`.
    repeats      sentences the user typed in many different sessions, across all projects,
                 each with a suggested home: a rule (an always/never statement) or a skill (a
                 repeated procedure); plus facts active in two or more project stores, which
                 belong in a global rule instead.

    facts_mine.py corrections --since 2026-11-01 --limit 10
    facts_mine.py corrections --project ~/src/app --json
    facts_mine.py repeats --min-sessions 4
    facts_mine.py repeats --roots /tmp/fixture/projects --json

Printed text is redacted (keys, tokens, emails, phone numbers) and truncated, but it is still
what the user typed. Writes nothing and makes no network call. Python stdlib only.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from pushback import collect, extract_typed_text, printable
from session_find import iter_sessions, resolve_roots
from work import SECRET
import facts as facts_store  # the store's own matching, so both tools agree on "the same fact"

CORRECTION_CHARS = 300
EXAMPLE_CHARS = 200
MIN_WORDS, MAX_WORDS = 5, 40
# Transcript tags on user-role turns that another agent, not the person, wrote.
AGENT_ORIGINS = frozenset({"peer", "task_notification"})
# Hosts that relay another agent's message as a user turn say so in its first line.
AGENT_MARKER = re.compile(r"\A\[(?:subagent hand-back|orchestrator)\b|"
                          r"\A[^\n]{0,300}sent this message, not the user", re.I)
# Agent briefs are spawned in batches; a person's habit recurs on many different days.
MIN_DAYS = 3
SHINGLE_WORDS = 2
CLUSTER_JACCARD = 0.5
MIN_FACT_STORES = 2
PROJECTS_SHOWN = 5
GIT_TIMEOUT_SECONDS = 10
MIN_STEM = 3

WARNING = ("Replies may contain sensitive data: never copy customer data, secrets or personal "
           "data into a fact.")
NEXT_STEP = ("Distil each lasting project fact into `100x facts add ... --source user`; skip "
             "one-offs and anything already in `100x facts list`.")
REPEATS_NEXT_STEP = ("Suggestions only, nothing was written: a rule belongs in ~/.claude/rules or "
                     "a repo's AGENTS.md; a skill packages a procedure typed again and again.")

REDACTED = "[REDACTED]"
# On top of work.SECRET (known token prefixes, key assignments, email addresses): a whole
# private key block, short assigned secrets, long mixed letter-and-digit runs (keys, hashes),
# and phone numbers.
SENSITIVE = (
    SECRET,
    re.compile(r"-----BEGIN [A-Z ]+-----.*?(-----END [A-Z ]+-----|$)", re.S),
    re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd|pwd|pw)\b\s*(?:[:=]|is\b)\s*\S+"),
    re.compile(r"(?i)\b[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s@]+@"),
    re.compile(r"\b(?=[\w+/-]*\d)(?=[\w+/-]*[A-Za-z])[\w+/-]{32,}={0,2}"),
    re.compile(r"(?<![\w-])(\+\d{1,3}[\s.-]?)?\(?\d{2,4}\)?[\s.-]?\d{3,4}[\s.-]?\d{4}(?![\w-])"),
)
STOPWORDS = frozenset(
    "a an the and or but if so to of in on at for with by from as is are was were be been it "
    "its this that these those i you we me my your our us can could would should will just "
    "please also there here what which who how when where do does did have has had into about "
    "than too very".split())
SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
RULE_WORDS = re.compile(r"\b(never|always|don['’]?t|do not|must|only)\b", re.I)
PROCEDURE_VERB = re.compile(r"\b(review|check|run|test|verify|explain|create)\w*", re.I)
SEQUENCE_WORD = re.compile(r"\b(and|then)\b", re.I)


def facts_dir():
    return facts_store.store_dir()


def redact(text):
    for pattern in SENSITIVE:
        text = pattern.sub(REDACTED, text)
    return text


def shown(text, limit):
    """Text as printed: one line, redacted before it is cut, no terminal control characters."""
    return printable(redact(" ".join(text.split()))[:limit])


def stem(word):
    for suffix in ("ing", "ed", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= MIN_STEM:
            return word[:-len(suffix)]
    return word


def normalise(text):
    words = re.findall(r"[a-z0-9]+", re.sub(r"['’]", "", text.lower()))
    return tuple(stem(w) for w in words if w not in STOPWORDS)


def jaccard(left, right):
    return len(left & right) / len(left | right) if left or right else 0.0


def shingles(tokens):
    if len(tokens) < SHINGLE_WORDS:
        return {tuple(tokens)}
    return {tokens[i:i + SHINGLE_WORDS] for i in range(len(tokens) - SHINGLE_WORDS + 1)}


def git_lines(cwd, *args):
    try:
        result = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True,
                                timeout=GIT_TIMEOUT_SECONDS)
    except (OSError, subprocess.SubprocessError):
        return []
    return result.stdout.splitlines() if result.returncode == 0 else []


def project_paths(directory):
    """The main worktree first, then every other worktree; a directory outside git stands
    for itself."""
    top = git_lines(directory, "rev-parse", "--show-toplevel")
    if not top:
        return [os.path.realpath(directory)]
    listed = git_lines(top[0], "worktree", "list", "--porcelain")
    worktrees = [row[len("worktree "):] for row in listed if row.startswith("worktree ")]
    return list(dict.fromkeys(os.path.realpath(p) for p in [*worktrees, top[0]]))


def is_inside(cwd, paths):
    if not cwd:
        return False
    forms = {cwd.rstrip("/"), os.path.realpath(cwd)}
    return any(form == path or form.startswith(path.rstrip("/") + "/")
               for form in forms for path in paths)


def find_corrections(roots, paths, since, limit):
    replies = [r for r in collect(roots, since, ()) if r["class"] == "pushback"
               and is_inside(r["cwd"], paths)]
    return [{"timestamp": r["timestamp"], "cwd": printable(r["cwd"]),
             "reply": shown(r["reply"], CORRECTION_CHARS)} for r in reversed(replies)][:limit]


def modified_since(path, since):
    if not since:
        return True
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return False
    return datetime.fromtimestamp(mtime, timezone.utc).strftime("%Y-%m-%d") >= since


def agent_sent(row, skip_prefixes, text):
    """A user-role turn another agent wrote: a peer relay, a task notification, a system
    prompt, or text starting with a prefix the caller names (orchestrator briefs)."""
    return (row.get("turnOrigin") in AGENT_ORIGINS or row.get("promptSource") == "system"
            or bool(AGENT_MARKER.search(text)) or text.startswith(skip_prefixes))


def iter_typed_rows(path, skip_prefixes=()):
    """Yield (timestamp, cwd, text) for each user turn a person typed (not tools, not agents).

    Shared by this miner and `design_taste log mine`, so both skip the same rows.
    """
    try:
        handle = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    with handle:
        for line in handle:
            # Assistant turns and tool output are most of a transcript; skip them unparsed.
            if '"user"' not in line or '"tool_result"' in line:
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict) or row.get("type") != "user" \
                    or row.get("isSidechain") or row.get("isMeta"):
                continue
            stamp, cwd = row.get("timestamp"), row.get("cwd")
            text = extract_typed_text(row.get("message"), ())
            if not text or agent_sent(row, skip_prefixes, text):
                continue
            yield (stamp if isinstance(stamp, str) else "",
                   cwd if isinstance(cwd, str) else "", text)


def iter_typed_sentences(path, skip_prefixes=()):
    """Yield (timestamp, cwd, sentence) for each 5-40 word sentence a person typed."""
    for stamp, cwd, text in iter_typed_rows(path, skip_prefixes):
        for sentence in SENTENCE_BREAK.split(text):
            words = sentence.split()
            if MIN_WORDS <= len(words) <= MAX_WORDS:
                yield stamp, cwd, " ".join(words)


def gather_sentences(roots, since, skip_prefixes=()):
    """Identical normalised sentences, each with the sessions and directories it was typed in."""
    groups, seen = {}, set()
    for root in roots:
        for path in iter_sessions(root):
            if not modified_since(path, since):
                continue
            for stamp, cwd, sentence in iter_typed_sentences(path, skip_prefixes):
                key = normalise(sentence)
                if not key or (since and stamp[:10] < since):
                    continue
                # A resumed session copies earlier turns into a new file with their timestamps.
                if stamp and (stamp, key) in seen:
                    continue
                seen.add((stamp, key))
                group = groups.setdefault(key, {"sessions": set(), "mentions": 0, "cwds": set(),
                                                "days": set(), "example": sentence})
                group["days"].add(stamp[:10])
                group["sessions"].add(path.stem)
                group["mentions"] += 1
                group["cwds"].add(cwd)
    return groups


def cluster_sentences(groups):
    """Greedy clustering against each cluster's first sentence, through a shingle index."""
    clusters, index = [], defaultdict(list)
    for key, group in groups.items():
        own = shingles(key)
        candidates = sorted({cid for item in own for cid in index.get(item, ())})
        match = next((cid for cid in candidates
                      if jaccard(own, clusters[cid]["shingles"]) >= CLUSTER_JACCARD), None)
        if match is None:
            match = len(clusters)
            clusters.append({"shingles": own, "sessions": set(), "mentions": 0, "cwds": set(),
                             "days": set(), "example": group["example"]})
            for item in own:
                index[item].append(match)
        cluster = clusters[match]
        cluster["sessions"] |= group["sessions"]
        cluster["mentions"] += group["mentions"]
        cluster["cwds"] |= group["cwds"]
        cluster["days"] |= group["days"]
    return clusters


def project_name(cwd, cache):
    if cwd not in cache:
        common = git_lines(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir") \
            if cwd and os.path.isdir(cwd) else []
        cache[cwd] = Path(common[0]).parent.name if common else (Path(cwd).name or "unknown")
    return cache[cwd]


def suggest_form(text):
    if RULE_WORDS.search(text):
        return "rule"
    if PROCEDURE_VERB.search(text) and SEQUENCE_WORD.search(text):
        return "skill"
    return "rule"


def find_repeats(roots, since, min_sessions, limit, skip_prefixes=()):
    clusters = [c for c in cluster_sentences(gather_sentences(roots, since, skip_prefixes))
                if len(c["sessions"]) >= min_sessions and len(c["days"] - {""}) >= MIN_DAYS]
    clusters.sort(key=lambda c: (-len(c["sessions"]), -c["mentions"], c["example"]))
    names = {}
    return [{"sessions": len(c["sessions"]), "days": len(c["days"] - {""}), "mentions": c["mentions"],
             "projects": sorted({printable(project_name(cwd, names)) for cwd in c["cwds"]}),
             "example": shown(c["example"], EXAMPLE_CHARS), "form": suggest_form(c["example"])}
            for c in clusters[:limit]]


def active_facts(directory):
    """(store key, token set, text) for each active fact in every project store."""
    found = []
    for store in sorted(directory.glob("*.json")) if directory.is_dir() else ():
        try:
            data = json.loads(store.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        facts = data.get("facts") if isinstance(data, dict) else None
        for fact in facts if isinstance(facts, list) else ():
            if isinstance(fact, dict) and fact.get("status") == "active" \
                    and isinstance(fact.get("text"), str) and facts_store.tokens(fact["text"]):
                found.append((store.stem, set(facts_store.tokens(fact["text"])), fact["text"]))
    return found


def global_candidates(facts):
    groups = []
    for key, tokens, text in facts:
        polarity = facts_store.negated(text)
        group = next((g for g in groups if g["negated"] == polarity
                      and facts_store.jaccard(tokens, g["tokens"]) >= facts_store.SIMILAR), None)
        if group is None:
            groups.append({"tokens": tokens, "negated": polarity, "text": text, "stores": {key}})
        else:
            group["stores"].add(key)
    return [{"text": shown(g["text"], EXAMPLE_CHARS), "stores": sorted(map(printable, g["stores"]))}
            for g in groups if len(g["stores"]) >= MIN_FACT_STORES]


def print_corrections(items, paths):
    others = len(paths) - 1
    where = printable(paths[0]) + (f" and its {others} other worktrees" if others else "")
    if not items:
        print(f"Nothing found: no past corrections in sessions under {where}.")
        return
    print(f"Past corrections in sessions under {where} ({len(items)}, most recent first).")
    print(WARNING + "\n")
    for item in items:
        print(f"{printable(item['timestamp'][:10]) or 'undated'}  {item['cwd']}\n    {item['reply']}")
    print("\n" + NEXT_STEP)


def joined(names):
    extra = len(names) - PROJECTS_SHOWN
    return ", ".join(names[:PROJECTS_SHOWN]) + (f" +{extra} more" if extra > 0 else "")


def print_repeats(clusters, candidates, min_sessions):
    if not clusters and not candidates:
        print(f"Nothing found: no sentence typed in {min_sessions}+ sessions, "
              f"and no fact active in {MIN_FACT_STORES}+ project stores.")
        return
    print(f"Sentences typed in {min_sessions}+ sessions, all projects ({len(clusters)}):")
    print(WARNING.replace("Replies", "Examples") + "\n")
    for cluster in clusters:
        print(f"{cluster['sessions']:>4} sessions {cluster['mentions']:>4} mentions  "
              f"{cluster['form']:<5}  projects: {joined(cluster['projects'])}\n"
              f"      {cluster['example']}")
    if candidates:
        print(f"\nGlobal rule candidates, active in {MIN_FACT_STORES}+ project stores:")
        for candidate in candidates:
            print(f"  {len(candidate['stores'])} stores ({joined(candidate['stores'])}): "
                  f"{candidate['text']}")
    print("\n" + REPEATS_NEXT_STEP)


def parse_args(argv):
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--roots", help="comma-separated 'projects' directories "
                        "(default: ~/.claude/projects, ~/.cc-1/projects, whichever exist)")
    shared.add_argument("--since", help="only text typed on or after this UTC date (YYYY-MM-DD)")
    shared.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser = argparse.ArgumentParser(prog="facts_mine", description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    corrections = commands.add_parser("corrections", parents=[shared],
                                      help="past pushback replies typed in this project")
    corrections.add_argument("--project", default=".", help="directory inside the project")
    corrections.add_argument("--limit", type=int, default=20)
    repeats = commands.add_parser("repeats", parents=[shared],
                                  help="sentences typed again and again, across all projects")
    repeats.add_argument("--min-sessions", type=int, default=4)
    repeats.add_argument("--limit", type=int, default=15)
    repeats.add_argument("--skip-prefix", action="append", default=[], metavar="TEXT",
                         help="ignore turns starting with TEXT, for briefs an agent sent as the "
                              "user (repeatable)")
    args = parser.parse_args(argv)
    if args.since and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.since):
        parser.error("--since must be YYYY-MM-DD")
    if args.limit < 1 or getattr(args, "min_sessions", 1) < 1:
        parser.error("--limit and --min-sessions must be >= 1")
    return args


def main(argv=None):
    args = parse_args(argv)
    roots = resolve_roots(args.roots)
    if args.command == "corrections":
        paths = project_paths(Path(args.project).expanduser())
        items = find_corrections(roots, paths, args.since, args.limit)
        if args.json:
            print(json.dumps({"project_paths": paths, "warning": WARNING, "items": items,
                              "next_step": NEXT_STEP}, indent=2))
        else:
            print_corrections(items, paths)
        return 0
    clusters = find_repeats(roots, args.since, args.min_sessions, args.limit,
                            tuple(args.skip_prefix))
    candidates = global_candidates(active_facts(facts_dir()))
    if args.json:
        print(json.dumps({"min_sessions": args.min_sessions, "repeats": clusters,
                          "global_rule_candidates": candidates}, indent=2))
    else:
        print_repeats(clusters, candidates, args.min_sessions)
    return 0


if __name__ == "__main__":
    sys.exit(main())
