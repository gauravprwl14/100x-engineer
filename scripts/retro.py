#!/usr/bin/env python3
"""Scorecard over past Claude Code sessions: did a plugin change help?

Reads local session transcripts and computes the eleven metrics docs/SCORECARD.md defines
(O1-O4 outcome, R1-R3 reliability, E1-E4 effort), a one-page management view with the change
since the previous equal-length window, a per-subagent / per-skill / per-workflow breakdown,
and, for each change event added with `mark`, the target metric for the two ISO weeks before
and after it.

    retro.py report --since 2026-12-15 --until 2026-12-22
    retro.py report --json --roots /tmp/fixture/projects
    retro.py report --md --out ~/notes/retro.md
    retro.py mark "decision brief contract" --target O1 --date 2026-12-10

What it reads: the user's typed prompts (to classify, never to print), tool names, counts,
token usage, error flags, and the assistant's `Re-check:` line (a yes/no for R2;
since 2026-12-25 only a typed /100x:recheck writes one, so R2 has few samples). It never
reads a tool result's content and prints no prompt. A Bash command is matched in memory for
"is this a commit / a test run" and dropped. Names it does print (skill, command, subagent
type, a mark's text) are redacted and cut to 160 characters.

Every keyword class is a trend indicator under one fixed word list (see pushback.py), not a
verdict on one reply. Marks and the optional saved baseline live in HUNDREDX_RETRO_DIR, else
~/.config/100x/retro, and nothing is ever written inside a git repository. Windows are UTC
dates. Python stdlib only.
"""
import argparse
import json
import os
import re
import statistics
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import _paths
from facts_mine import agent_sent, modified_since, shown
from pushback import KEY_CHARS, classify, extract_typed_text, iter_replies, printable
from session_find import iter_sessions, resolve_roots

ENV_DIR = "HUNDREDX_RETRO_DIR"
MARKS_FILE = "marks.jsonl"
BASELINE_FILE = "baseline.json"
LABEL_CHARS = 160
DEFAULT_WINDOW_DAYS = 7
COHORT_MIN_SESSIONS = 10   # a smaller cohort is printed as indicative only
COHORT_MIN_DEN = 3
LONG_SESSION = timedelta(hours=24)
VERDICT_IMPROVE = 0.20     # target must improve by this much, relative, in both weeks
VERDICT_GUARD = 0.10       # a guard may worsen by at most this much, relative
GUARDS = ("R1", "E3", "E1")
HEADLINE = ("O1", "O2", "R1", "E1", "E2", "E3")
COHORT_METRICS = ("O1", "O2", "R1", "E1")
AGENT_TOOLS = ("Agent", "Task")
EDIT_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})

# id, name, better, unit, minimum denominator, numerator key, denominator key, scale
METRICS = (
    ("O1", "First-time acceptance", "higher", "%", 10, "accept", "decided", 100),
    ("O2", "Correction rate", "lower", "per 100 follow-ups", 30, "corrections", "followups", 100),
    ("O3", "Explanation failures", "lower", "per 100 follow-ups", 30, "explains", "followups", 100),
    ("O4", "Re-asks", "lower", "per 100 follow-ups", 30, "reasks", "followups", 100),
    ("R1", "Fresh-check commits", "higher", "%", 5, "fresh_commits", "commits", 100),
    ("R2", "Second-pass change rate", "lower", "%", 5, "rechecks_changed", "rechecks", 100),
    ("R3", "Tool error rate", "lower", "%", 50, "tool_errors", "tool_calls", 100),
    ("E1", "Prompts per shipped session", "lower", "prompts", 3, "shipped_prompts", "shipped", 1),
    ("E2", "Long-session share", "lower", "%", 30, "long_prompts", "prompts", 100),
    ("E3", "Context carry", "lower", "cache-read per output token", 1000, "cache_read", "out_tokens", 1),
    ("E4", "Compactions per 100 prompts", "lower", "per 100 prompts", 30, "compactions", "prompts", 100),
)
SPEC = {m[0]: m for m in METRICS}

TIMESTAMP_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
ROW_TYPE = re.compile(r'"type"\s*:\s*"(?:user|assistant|system)"')
COMMAND_NAME = re.compile(r"<command-name>\s*/?([^<\s]{1,80})\s*</command-name>")
RECHECK_LINE = re.compile(r"^[\s>*_`]*Re-check:(.*)$", re.M)
RECHECK_UNCHANGED = re.compile(r"\bno\s+changes?\b", re.I)
COMMIT = re.compile(r"\bgit\s+(?:-[Cc]\s+\S+\s+)*commit\b")
# Anything that runs the project's own checks: tests, linters, type checkers, builds, and
# this plugin's verification receipt.
CHECK = re.compile(
    r"\b(?:pytest|unittest|jest|vitest|mocha|phpunit|rspec|rubocop|golangci-lint|go\s+(?:test|vet)|"
    r"cargo\s+(?:test|check|clippy)|tsc|eslint|ruff|mypy|flake8|pylint|actionlint|"
    r"(?:npm|pnpm|yarn)\s+(?:run\s+)?(?:test|lint|build|typecheck|check)|make\s+(?:test|check|lint|build)|"
    r"gradlew?\s+(?:test|check|build)|mvn\s+(?:test|verify)|run_all|lint_skills|"
    r"100x\s+verified|verified\.py)\b|\btests?/test_\w+\.sh\b")
# A path handed to git ("git add tests/test_x.sh") names a file, it does not run it.
GIT_ARGS = re.compile(r"\bgit\s+(?:-[Cc]\s+\S+\s+)*(?:add|rm|mv|diff|show|log|restore|checkout)\b[^;&|\n]*")
BASH_EDIT = re.compile(r"\b(?:sed|perl)\s+-[A-Za-z]*i")
# Follow-ups asking for an explanation, an example or a picture of what was just said.
EXPLAIN = re.compile(
    r"\b(explain|example|diagram|walk me through|what do you mean|what does (?:that|this|it) mean|"
    r"in (?:simple|plain) (?:words|terms|english)|eli5|i (?:don['’]?t|do not) understand|"
    r"not clear|show me how|illustrate)\b", re.I)
# Follow-ups asking again for something already requested.
REASK = re.compile(
    r"\b(did you|have you|is it done|is that done|are you done|i asked|i already asked|"
    r"as i asked|i said|i told you|also i asked|still (?:not|no)|again)\b", re.I)


class Session:
    """What one transcript contributes, as dated counts; no text is kept."""

    def __init__(self, sid, project):
        self.sid, self.project = sid, project
        self.first = self.last = None
        self.prompts = []      # (day, is_followup, correction, explain, reask)
        self.replies = []      # (day, accept|pushback|unclear)
        self.commits = []      # (day, fresh)
        self.calls = []        # day
        self.errors = []       # day
        self.rechecks = []     # (day, changed)
        self.compactions = []  # day
        self.tokens = {}       # message id -> [day, output, cache_read]
        self.skills = []       # (day, name)
        self.commands = []     # (day, name)
        self.runs = {}         # tool_use id -> run dict

    @property
    def long(self):
        return bool(self.first and self.last and self.last - self.first > LONG_SESSION)


def parse_time(stamp):
    if not isinstance(stamp, str) or not TIMESTAMP_DAY.match(stamp):
        return None
    try:
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def iter_rows(path):
    """Parsed user, assistant and system rows; a malformed line or unreadable file is skipped."""
    try:
        fh = path.open(encoding="utf-8", errors="replace")
    except OSError:
        return
    with fh:
        for line in fh:
            if not ROW_TYPE.search(line):
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict):
                yield row


def content_blocks(row):
    message = row.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def usage_of(row):
    message = row.get("message")
    usage = message.get("usage") if isinstance(message, dict) else None
    if not isinstance(usage, dict):
        return 0, 0
    pick = lambda key: usage.get(key) if isinstance(usage.get(key), int) else 0  # noqa: E731
    return pick("output_tokens"), pick("cache_read_input_tokens")


def name_label(text):
    return shown(str(text), LABEL_CHARS)


def command_text(block):
    value = block.get("input", {}).get("command") if isinstance(block.get("input"), dict) else None
    return value if isinstance(value, str) else ""


class Seen:
    """Records a resumed or forked session repeats from an earlier file, counted once."""

    def __init__(self):
        self.prompts, self.replies, self.messages = set(), set(), {}
        self.tool_uses, self.compactions, self.commands = set(), set(), set()


def parse_session(path, seen):
    session = Session(path.stem, path.parent.name)
    check_fresh = False
    pending = []        # subagent runs whose result arrived since the user's last prompt
    first_prompt = True
    call_day = {}
    for row in iter_rows(path):
        moment = parse_time(row.get("timestamp"))
        if moment is None:
            continue
        session.first = moment if session.first is None else min(session.first, moment)
        session.last = moment if session.last is None else max(session.last, moment)
        day = row["timestamp"][:10]
        kind = row.get("type")
        if row.get("isSidechain"):
            continue
        if kind == "system":
            uuid = row.get("uuid") or (str(path), len(session.compactions))
            if row.get("subtype") == "compact_boundary" and uuid not in seen.compactions:
                seen.compactions.add(uuid)
                session.compactions.append(day)
        elif kind == "assistant":
            message = row.get("message") if isinstance(row.get("message"), dict) else {}
            mid = message.get("id")
            if mid is not None and seen.messages.setdefault(mid, path) != path:
                continue
            output, cache_read = usage_of(row)
            slot = session.tokens.setdefault(mid or row.get("uuid") or len(session.tokens),
                                             [day, 0, 0])
            slot[1], slot[2] = max(slot[1], output), max(slot[2], cache_read)
            for block in content_blocks(row):
                if block.get("type") == "text" and isinstance(block.get("text"), str):
                    for found in RECHECK_LINE.finditer(block["text"]):
                        session.rechecks.append((day, not RECHECK_UNCHANGED.search(found.group(1))))
                elif block.get("type") == "tool_use":
                    tid = block.get("id")
                    if tid in seen.tool_uses:
                        continue
                    seen.tool_uses.add(tid)
                    check_fresh = record_tool_use(session, block, day, check_fresh, call_day)
        elif kind == "user":
            if row.get("isMeta"):
                continue
            for block in content_blocks(row):
                if block.get("type") != "tool_result":
                    continue
                # Only the error flag is read; the result's content never is.
                tid = block.get("tool_use_id")
                if tid in call_day and block.get("is_error") is True:
                    session.errors.append(call_day[tid])
                if tid in session.runs:
                    pending.append(session.runs[tid])
                    session.runs[tid]["returned"] = True
            record_commands(session, row, day, seen)
            text = extract_typed_text(row.get("message"), ())
            if not text or agent_sent(row, (), text):
                continue
            is_first, first_prompt = first_prompt, False
            key = (row["timestamp"], text[:KEY_CHARS])
            if key in seen.prompts:
                continue
            seen.prompts.add(key)
            follow = not is_first
            verdict = classify(text)
            session.prompts.append((day, follow, follow and verdict == "pushback",
                                    follow and bool(EXPLAIN.search(text)),
                                    follow and bool(REASK.search(text))))
            for run in pending:
                run["next"] = verdict
            pending = []
    if session.first is None:
        return None
    for position, reply in enumerate(iter_replies(path, ())):
        stamp = reply["timestamp"]
        if not stamp:
            continue
        key = (stamp, reply["reply"][:KEY_CHARS])
        if key in seen.replies:
            continue
        seen.replies.add(key)
        session.replies.append((stamp[:10], reply["class"]))
    attach_subagents(session, path)
    return session


def record_tool_use(session, block, day, check_fresh, call_day):
    name = block.get("name") if isinstance(block.get("name"), str) else ""
    session.calls.append(day)
    call_day[block.get("id")] = day
    data = block.get("input") if isinstance(block.get("input"), dict) else {}
    if name in AGENT_TOOLS:
        kind = data.get("subagent_type")
        session.runs[block.get("id")] = {
            "type": name_label(kind) if isinstance(kind, str) and kind else "(unspecified)",
            "day": day, "returned": False, "next": None, "transcript": None}
    elif name == "Skill" and isinstance(data.get("skill"), str):
        session.skills.append((day, name_label(data["skill"])))
    elif name in EDIT_TOOLS:
        return False
    elif name == "Bash":
        command = command_text(block)
        commit, check = COMMIT.search(command), CHECK.search(GIT_ARGS.sub(" ", command))
        if commit:
            fresh = check_fresh or bool(check and check.start() < commit.start())
            session.commits.append((day, fresh))
        if check:
            return True
        if BASH_EDIT.search(command):
            return False
    return check_fresh


def record_commands(session, row, day, seen):
    message = row.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    texts = [content] if isinstance(content, str) else \
        [b.get("text") for b in content if isinstance(b, dict) and b.get("type") == "text"] \
        if isinstance(content, list) else []
    for text in texts:
        if not isinstance(text, str):
            continue
        found = COMMAND_NAME.search(text)
        if found and (row["timestamp"], found.group(1)) not in seen.commands:
            seen.commands.add((row["timestamp"], found.group(1)))
            session.commands.append((day, name_label(found.group(1))))


def attach_subagents(session, path):
    """Pair each subagent transcript under <session>/subagents/ with the Agent call that
    started it (meta.json names the call); a transcript with no matching call is its own run."""
    folder = path.parent / path.stem / "subagents"
    try:
        metas = sorted(folder.glob("*.meta.json"))
    except OSError:
        return
    for meta_path in metas:
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(meta, dict):
            continue
        info = parse_subagent(meta_path.with_name(meta_path.name[:-len(".meta.json")] + ".jsonl"))
        if info is None:
            continue
        run = session.runs.get(meta.get("toolUseId"))
        if run is None:
            kind = meta.get("agentType")
            run = session.runs.setdefault(("file", meta_path.name), {
                "type": name_label(kind) if isinstance(kind, str) and kind else "(unspecified)",
                "day": info["day"], "returned": False, "next": None, "transcript": None})
        run["transcript"] = info


def parse_subagent(path):
    first = last = None
    messages, calls, errors = {}, 0, 0
    day = None
    for row in iter_rows(path):
        moment = parse_time(row.get("timestamp"))
        if moment is None:
            continue
        first = moment if first is None else min(first, moment)
        last = moment if last is None else max(last, moment)
        day = day or row["timestamp"][:10]
        if row.get("type") == "assistant":
            message = row.get("message") if isinstance(row.get("message"), dict) else {}
            output, cache_read = usage_of(row)
            slot = messages.setdefault(message.get("id") or row.get("uuid") or len(messages),
                                       [0, 0])
            slot[0], slot[1] = max(slot[0], output), max(slot[1], cache_read)
            calls += sum(1 for b in content_blocks(row) if b.get("type") == "tool_use")
        elif row.get("type") == "user":
            errors += sum(1 for b in content_blocks(row)
                          if b.get("type") == "tool_result" and b.get("is_error") is True)
    if first is None:
        return None
    return {"day": day, "seconds": (last - first).total_seconds(), "calls": calls,
            "errors": errors, "output": sum(m[0] for m in messages.values()),
            "cache_read": sum(m[1] for m in messages.values())}


def load_sessions(roots, earliest):
    seen, sessions = Seen(), []
    for root in roots:
        for path in iter_sessions(root):
            if earliest and not modified_since(path, earliest):
                continue
            session = parse_session(path, seen)
            if session is not None:
                sessions.append(session)
    return sessions


# ------------------------------------------------------------------ windows and metrics

def in_window(day, window):
    return window[0] <= day <= window[1]


def session_counts(session, window):
    """This session's contribution to every metric inside the window."""
    inside = lambda days: sum(1 for d in days if in_window(d, window))  # noqa: E731
    prompts = [p for p in session.prompts if in_window(p[0], window)]
    accept = sum(1 for d, c in session.replies if in_window(d, window) and c == "accept")
    pushback = sum(1 for d, c in session.replies if in_window(d, window) and c == "pushback")
    commits = [c for c in session.commits if in_window(c[0], window)]
    rechecks = [r for r in session.rechecks if in_window(r[0], window)]
    tokens = [t for t in session.tokens.values() if in_window(t[0], window)]
    counts = Counter(
        sessions=1 if prompts else 0, prompts=len(prompts),
        followups=sum(1 for p in prompts if p[1]), corrections=sum(1 for p in prompts if p[2]),
        explains=sum(1 for p in prompts if p[3]), reasks=sum(1 for p in prompts if p[4]),
        accept=accept, pushback=pushback, decided=accept + pushback,
        commits=len(commits), fresh_commits=sum(1 for c in commits if c[1]),
        rechecks=len(rechecks), rechecks_changed=sum(1 for r in rechecks if r[1]),
        tool_calls=inside(session.calls), tool_errors=inside(session.errors),
        compactions=inside(session.compactions),
        out_tokens=sum(t[1] for t in tokens), cache_read=sum(t[2] for t in tokens))
    if commits and prompts:
        counts["shipped"] = 1
        counts["shipped_prompts"] = len(prompts)
    if session.long:
        counts["long_prompts"] = len(prompts)
    return counts


def pool(counts_list):
    total = Counter()
    for counts in counts_list:
        total.update(counts)
    return total


def metric(spec_id, counts, floor=None):
    _, name, better, unit, minimum, num_key, den_key, scale = SPEC[spec_id]
    num, den = counts[num_key], counts[den_key]
    out = {"id": spec_id, "name": name, "better": better, "unit": unit,
           "num": num, "den": den, "value": None}
    if not counts["sessions"]:
        out["status"] = "too early"
    elif den < (floor or minimum):
        out["status"] = "n too small"
    else:
        out["status"] = "ok"
        out["value"] = round(num / den * scale, 1)
    return out


def all_metrics(counts):
    return {m[0]: metric(m[0], counts) for m in METRICS}


def window_metrics(sessions, window):
    return all_metrics(pool(session_counts(s, window) for s in sessions))


def change(now, before):
    """Movement between two windows in the metric's own unit, and whether it is better."""
    if now["value"] is None or before["value"] is None:
        return None, "n/a"
    delta = round(now["value"] - before["value"], 1)
    if delta == 0:
        return delta, "flat"
    good = delta > 0 if now["better"] == "higher" else delta < 0
    return delta, "better" if good else "worse"


def previous_window(window):
    start, end = date.fromisoformat(window[0]), date.fromisoformat(window[1])
    span = (end - start).days + 1
    return ((start - timedelta(days=span)).isoformat(), (start - timedelta(days=1)).isoformat())


def relative_gain(spec_id, before, after):
    """Improvement as a fraction of the before value; None when either value is missing.

    From a zero start any movement counts as a full 100% step, since a ratio is undefined."""
    if before is None or after is None:
        return None
    gain = (after - before) / before if before else float(after > before) - float(after < before)
    return gain if SPEC[spec_id][2] == "higher" else -gain


# ------------------------------------------------------------------ cohorts

def cohort_row(sessions, window, members, label):
    used = [s for s in sessions if members(s)]
    rest = [s for s in sessions if not members(s)]
    counts = {"used": pool(session_counts(s, window) for s in used),
              "not used": pool(session_counts(s, window) for s in rest)}
    row = {"unit": label, "sessions": {k: v["sessions"] for k, v in counts.items()}}
    for key, group in counts.items():
        row[key] = {mid: metric(mid, group, COHORT_MIN_DEN)["value"] for mid in COHORT_METRICS}
    small = min(counts["used"]["sessions"], counts["not used"]["sessions"]) < COHORT_MIN_SESSIONS
    row["note"] = "indicative only (cohort under 10 sessions)" if small else ""
    return row


def names_in(sessions, window, attr):
    return sorted({n for s in sessions for d, n in getattr(s, attr) if in_window(d, window)})


def breakdown(sessions, window):
    active = [s for s in sessions if session_counts(s, window)["sessions"]]
    total_prompts = sum(session_counts(s, window)["prompts"] for s in active) or 1
    skills, commands = [], []
    for name in names_in(active, window, "skills"):
        row = cohort_row(active, window,
                         lambda s, n=name: any(d for d, k in s.skills if k == n and in_window(d, window)),
                         name)
        calls = sum(1 for s in active for d, k in s.skills if k == name and in_window(d, window))
        row["calls_per_100_prompts"] = round(calls / total_prompts * 100, 1)
        skills.append(row)
    for name in names_in(active, window, "commands"):
        commands.append(cohort_row(
            active, window,
            lambda s, n=name: any(k == n and in_window(d, window) for d, k in s.commands), name))
    agents = []
    runs = [(s, r) for s in active for r in s.runs.values() if in_window(r["day"], window)]
    for kind in sorted({r["type"] for _, r in runs}):
        mine = [r for _, r in runs if r["type"] == kind]
        traced = [r["transcript"] for r in mine if r["transcript"]]
        returned = [r for r in mine if r["returned"]]
        row = cohort_row(active, window,
                         lambda s, k=kind: any(r["type"] == k and in_window(r["day"], window)
                                               for r in s.runs.values()), kind)
        row.update({
            "runs": len(mine), "runs_with_transcript": len(traced),
            "tool_errors_per_run": round(sum(t["errors"] for t in traced) / len(traced), 2) if traced else None,
            "output_tokens_per_run": round(sum(t["output"] for t in traced) / len(traced)) if traced else None,
            "median_seconds": round(statistics.median(t["seconds"] for t in traced)) if traced else None,
            "next_reply": {c: sum(1 for r in returned if r["next"] == c)
                           for c in ("accept", "pushback", "unclear")}})
        agents.append(row)
    return {"skills": skills, "commands": commands, "subagents": agents}


# ------------------------------------------------------------------ config home, marks

def config_dir():
    return Path(_paths.user_path("retro", env=ENV_DIR))


def inside_repository(path):
    """True when path is, or would be created, inside a git working tree."""
    probe = Path(os.path.abspath(path))
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    return _paths.git_root(probe if probe.is_dir() else probe.parent)[1]


def write_private(path, text, append=False):
    if inside_repository(path):
        print(f"retro: refusing to write {path}: it is inside a git repository", file=sys.stderr)
        raise SystemExit(2)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if append else os.O_TRUNC)
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "a" if append else "w", encoding="utf-8") as fh:
        fh.write(text)


def real_day(text):
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def read_marks():
    path = config_dir() / MARKS_FILE
    marks = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return marks
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("target") in SPEC \
                and TIMESTAMP_DAY.fullmatch(str(entry.get("date"))) and real_day(entry["date"]):
            marks.append(entry)
    return marks


def iso_week(day):
    monday = day - timedelta(days=day.weekday())
    return monday, monday + timedelta(days=6)


def mark_outcome(sessions, mark, today):
    target = mark["target"]
    week_start, _ = iso_week(date.fromisoformat(mark["date"]))
    weeks = {"before": [week_start - timedelta(days=7 * n) for n in (2, 1)],
             "after": [week_start + timedelta(days=7 * n) for n in (1, 2)]}
    windows = {side: [(w.isoformat(), (w + timedelta(days=6)).isoformat()) for w in starts]
               for side, starts in weeks.items()}
    values = {side: [window_metrics(sessions, w) for w in wins] for side, wins in windows.items()}
    out = {"change": mark["change"], "target": target, "date": mark["date"],
           "weeks": windows, "bench": "not evaluated here; run bench/ for the A/B arm",
           "target_values": {side: [m[target]["value"] for m in ms] for side, ms in values.items()}}
    if date.fromisoformat(windows["after"][1][1]) >= today:
        out["verdict"], out["reason"] = "too early", "fewer than two full ISO weeks after the mark"
        return out
    # The two before weeks together are the reference the after weeks are judged against.
    before_all = pool(session_counts(s, w) for s in sessions for w in windows["before"])
    reference = {mid: metric(mid, before_all)["value"] for mid in SPEC}
    gains = [relative_gain(target, reference[target], m[target]["value"]) for m in values["after"]]
    if any(g is None for g in gains):
        out["verdict"], out["reason"] = "too early", "n too small in a before or after week"
        return out
    worsened, unmeasured = [], []
    for guard in (g for g in GUARDS if g != target):
        for ms in values["after"]:
            gain = relative_gain(guard, reference[guard], ms[guard]["value"])
            if gain is None:
                unmeasured.append(guard)
            elif gain < -VERDICT_GUARD:
                worsened.append(guard)
    improved = all(g >= VERDICT_IMPROVE for g in gains)
    out["gains"] = [round(g, 3) for g in gains]
    out["guards_worsened"] = sorted(set(worsened))
    out["guards_unmeasured"] = sorted(set(unmeasured))
    if improved and not worsened and unmeasured:
        out["verdict"] = "inconclusive"
        out["reason"] = ("target improved 20% or more in both weeks, but a guard metric has too "
                         "little data to compare: " + ", ".join(out["guards_unmeasured"]))
    else:
        out["verdict"] = "worked" if improved and not worsened else "not yet"
        out["reason"] = ("target improved 20% or more in both weeks, no guard worsened over 10%"
                         if out["verdict"] == "worked"
                         else "target under 20% better in one week" if not improved
                         else "a guard metric worsened over 10%")
    out["causation"] = "associated with, not caused by"
    return out


# ------------------------------------------------------------------ report

def build_report(sessions, window, today):
    now = window_metrics(sessions, window)
    before_window = previous_window(window)
    before = window_metrics(sessions, before_window)
    counts = pool(session_counts(s, window) for s in sessions)
    report = {
        "window": list(window), "previous_window": list(before_window),
        "sessions": counts["sessions"], "prompts": counts["prompts"],
        "followups": counts["followups"],
        "metrics": {}, "breakdown": breakdown(sessions, window),
        "marks": [mark_outcome(sessions, m, today) for m in read_marks()],
        "note": "keyword classifiers are trend indicators under one fixed word list, "
                "not a verdict on any one reply"}
    baseline = read_baseline()
    for mid, current in now.items():
        delta, word = change(current, before[mid])
        entry = dict(current, previous=before[mid]["value"], change=delta, direction=word)
        if baseline and mid in baseline.get("metrics", {}):
            entry["baseline"] = baseline["metrics"][mid]
        report["metrics"][mid] = entry
    report["baseline_window"] = baseline.get("window") if baseline else None
    return report


def read_baseline():
    try:
        data = json.loads((config_dir() / BASELINE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def fmt(entry):
    if entry["value"] is None:
        return entry["status"]
    suffix = "%" if entry["unit"] == "%" else ""
    return f"{entry['value']:g}{suffix}"


def fmt_value(value, unit):
    return "-" if value is None else f"{value:g}{'%' if unit == '%' else ''}"


def table(headers, rows, md):
    rows = [[str(c) for c in r] for r in rows]
    if md:
        lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
        return lines + ["| " + " | ".join(c.replace("|", "/") for c in r) + " |" for r in rows]
    widths = [max(len(h), *(len(r[i]) for r in rows)) if rows else len(h)
              for i, h in enumerate(headers)]
    line = lambda cells: "  ".join(c.ljust(w) for c, w in zip(cells, widths)).rstrip()  # noqa: E731
    return [line(headers), line("-" * w for w in widths), *map(line, rows)]


def render(report, md):
    heading = (lambda t: [f"## {t}", ""]) if md else (lambda t: [t, "-" * len(t)])
    out = [f"{'# ' if md else ''}100x retro  {report['window'][0]} .. {report['window'][1]} (UTC)",
           f"previous window {report['previous_window'][0]} .. {report['previous_window'][1]}  "
           f"|  sessions {report['sessions']}, typed prompts {report['prompts']}, "
           f"follow-ups {report['followups']}", ""]
    out += heading("Management view")
    rows = []
    for mid in HEADLINE:
        m = report["metrics"][mid]
        move = "n/a" if m["change"] is None else f"{m['change']:+g} ({m['direction']})"
        rows.append([f"{m['name']} ({mid})", f"{m['better']} is better", fmt(m),
                     fmt_value(m["previous"], m["unit"]), move])
    out += table(["metric", "direction", "now", "previous", "change"], rows, md) + [""]
    out += heading("All metrics")
    rows = [[mid, m["name"], m["unit"], fmt(m), f"{m['num']}/{m['den']}",
             fmt_value(m["previous"], m["unit"]),
             fmt_value(m["baseline"]["value"], m["unit"]) if "baseline" in m else "-"]
            for mid, m in report["metrics"].items()]
    out += table(["id", "metric", "unit", "value", "num/den", "previous", "saved baseline"],
                 rows, md) + [""]
    parts = report["breakdown"]
    for title, key in (("Subagent types", "subagents"), ("Skills", "skills"),
                       ("Slash-command workflows", "commands")):
        out += heading(f"{title}: sessions that used it vs not")
        if not parts[key]:
            out += ["none in this window", ""]
            continue
        rows = []
        for r in parts[key]:
            row = [r["unit"], f"{r['sessions']['used']}/{r['sessions']['not used']}"]
            for mid in COHORT_METRICS:
                row.append(f"{fmt_value(r['used'][mid], '')} vs {fmt_value(r['not used'][mid], '')}")
            if key == "subagents":
                row += [r["runs"], fmt_value(r["tool_errors_per_run"], ""),
                        fmt_value(r["output_tokens_per_run"], ""),
                        fmt_value(r["median_seconds"], ""),
                        "/".join(str(r["next_reply"][c]) for c in ("accept", "pushback", "unclear"))]
            elif key == "skills":
                row.append(r["calls_per_100_prompts"])
            row.append(r["note"])
            rows.append(row)
        head = ["unit", "sessions used/not", *(f"{m} used vs not" for m in COHORT_METRICS)]
        if key == "subagents":
            head += ["runs", "tool errors/run", "output tok/run", "median s",
                     "next reply accept/pushback/unclear"]
        elif key == "skills":
            head.append("calls per 100 prompts")
        out += table(head + ["note"], rows, md) + [""]
        if key == "subagents":
            out += ["next reply is attributed by adjacency: the user's next typed prompt after a "
                    "run returned, which may be about something else; tool errors, tokens and "
                    "time come only from runs whose transcript was on disk.", ""]
    out += heading("Change events")
    if not report["marks"]:
        out += ["none; add one with: 100x retro mark \"<change>\" --target O1", ""]
    for m in report["marks"]:
        before = ", ".join(fmt_value(v, "") for v in m["target_values"]["before"])
        after = ", ".join(fmt_value(v, "") for v in m["target_values"]["after"])
        out += [f"{m['date']}  {name_label(m['change'])}  target {m['target']}",
                f"    two weeks before: {before}   two weeks after: {after}",
                f"    verdict: {m['verdict']} ({m['reason']}); {m.get('causation', 'field evidence only')}; "
                f"bench: {m['bench']}", ""]
    out.append(report["note"])
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ commands

def valid_day(parser, value, flag):
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        parser.error(f"{flag} must be a real date, YYYY-MM-DD")


def command_report(args, parser):
    today = datetime.now(timezone.utc).date()
    until = valid_day(parser, args.until, "--until") if args.until else today.isoformat()
    since = valid_day(parser, args.since, "--since") if args.since else \
        (date.fromisoformat(until) - timedelta(days=DEFAULT_WINDOW_DAYS - 1)).isoformat()
    if since > until:
        parser.error("--since must not be after --until")
    window = (since, until)
    roots = resolve_roots(args.roots)
    if not roots:
        print("retro: no session directory found", file=sys.stderr)
        return 2
    marks = read_marks()
    needed = [previous_window(window)[0]]
    needed += [(date.fromisoformat(m["date"]) - timedelta(days=21)).isoformat() for m in marks]
    sessions = load_sessions(roots, min(needed))
    report = build_report(sessions, window, today)
    text = json.dumps(report, indent=2) + "\n" if args.json else render(report, args.md)
    if args.save_baseline:
        write_private(config_dir() / BASELINE_FILE, json.dumps(
            {"window": list(window), "metrics": {
                mid: {k: m[k] for k in ("value", "num", "den")}
                for mid, m in report["metrics"].items()}}, indent=2) + "\n")
    if args.out:
        out = Path(args.out).expanduser()
        if inside_repository(out):
            print(f"retro: refusing to write {out}: it is inside a git repository", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    else:
        sys.stdout.write(text)
    return 0


def command_mark(args, parser):
    change_text = shown(args.change, LABEL_CHARS)
    if not change_text.strip():
        parser.error("the change description must not be empty")
    day = valid_day(parser, args.date, "--date") if args.date \
        else datetime.now(timezone.utc).date().isoformat()
    entry = {"date": day, "change": change_text, "target": args.target}
    write_private(config_dir() / MARKS_FILE, json.dumps(entry) + "\n", append=True)
    print(f"marked {day}: {printable(change_text)} (target {args.target})")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="retro", description="Scorecard over past Claude Code sessions: did a plugin "
        "change help? Reads typed prompts, tool names, counts and token usage; never tool results.")
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report", help="print the scorecard for a window")
    report.add_argument("--since", help="first UTC day, YYYY-MM-DD (default: 7 days ending --until)")
    report.add_argument("--until", help="last UTC day, YYYY-MM-DD (default: today)")
    report.add_argument("--roots", help="comma-separated 'projects' directories "
                        "(default: ~/.claude/projects, ~/.cc-1/projects, whichever exist)")
    shape = report.add_mutually_exclusive_group()
    shape.add_argument("--json", action="store_true", help="emit JSON")
    shape.add_argument("--md", action="store_true", help="emit Markdown")
    report.add_argument("--out", help="write the report here instead of stdout "
                        "(refused inside a git repository)")
    report.add_argument("--save-baseline", action="store_true",
                        help="keep this window's values in the config home as the baseline")
    mark = commands.add_parser("mark", help="record a dated change to judge later")
    mark.add_argument("change", help="what changed, in a few words")
    mark.add_argument("--target", required=True, choices=sorted(SPEC), help="the metric it should move")
    mark.add_argument("--date", help="YYYY-MM-DD (default: today, UTC)")
    args = parser.parse_args(argv)
    return command_report(args, report) if args.command == "report" else command_mark(args, mark)


if __name__ == "__main__":
    sys.exit(main())
