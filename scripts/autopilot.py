#!/usr/bin/env python3
"""Autopilot decision log: every choice the manager makes, against a rule id, with override stats.

The autopilot skill runs the main session as a manager that delegates and decides on its
own. Each decision it takes is appended here against a rule id from
scripts/data/autopilot_rules.json, and each time the user changes one it is recorded as
an override, so `stats` can show which rules fire, which ones the user keeps overriding,
and which missing agent roles recur. Rules are then changed from that data.

    100x autopilot start "<goal>" [--allow push,pr]
    100x autopilot finish --run ID [--note TEXT]
    100x autopilot active [--cwd DIR] [--json]
    100x autopilot log --run ID --rule RULE_ID --choice TEXT --basis TEXT
                       [--over TEXT] [--undo TEXT]
                       [--kind decide|ask|stop|dispatch|missing-role] [--role NAME]
    100x autopilot override --run ID D<n> --to TEXT [--why TEXT]
    100x autopilot show [--run ID | --last] [--transcript PATH]... [--json]
    100x autopilot audit --run ID [--transcript PATH]... [--json]
    100x autopilot skip --run ID --step STEP --why TEXT
    100x autopilot flag --run ID NAME
    100x autopilot stats [--since YYYY-MM-DD] [--json]
    100x autopilot rules

`log` and `override` need the run id that `start` printed: two worktrees of one repo, or
a thread reviewing another's PR, would otherwise write into each other's run. `show --last`
reads the newest run started from the current project (the normalised `origin` remote of
the working directory, else its folder name), or the newest run overall when this project
has none. The run's size is its newest AP-TIER-* decision, not a field set at start.

`audit` checks the run against the steps scripts/data/autopilot_steps.json requires at its
size: a step is ok when its evidence is in the log, or in a Bash, Agent, Skill or Read call
or a typed slash command of a session transcript that names the run id (under ~/.claude and
~/.cc-1, or each --transcript given), excused when `skip` recorded why, unknown when it
depends on a flag `flag` never set, and skipped otherwise. Only the part of a session from
the first line naming the run id counts, up to a `start` of another run; a --transcript
file that never names the run id counts whole. It prints step ids, statuses and the
matched tool only, never transcript text.

Storage: ${HUNDREDX_AUTOPILOT_DIR:-~/.config/100x/autopilot}/log.jsonl, one JSON object per
line, append-only, written under an exclusive flock; directory 0700, file 0600. Free text
over 300 characters, or text that looks like a secret or an email address, is refused
and nothing is written. A line that is not a log record is skipped with a warning.

Exit codes: 0 ok, 1 `audit` found a skipped step, 2 refused or usage error (nothing
written). No network. Python stdlib only.
"""
import argparse
import collections
import datetime
import fcntl
import json
import os
import pathlib
import re
import secrets
import shlex
import subprocess
import sys
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _paths import user_path  # noqa: E402
from session_find import extract_text, iter_sessions, resolve_roots  # noqa: E402
from work import SECRET, WorkError, git_out, normalise_repo, utc_now  # noqa: E402

DIR_ENV = "HUNDREDX_AUTOPILOT_DIR"
LOG_NAME = "log.jsonl"
DIR_MODE = 0o700
FILE_MODE = 0o600
RULES_PATH = pathlib.Path(__file__).resolve().parent / "data" / "autopilot_rules.json"
STEPS_PATH = pathlib.Path(__file__).resolve().parent / "data" / "autopilot_steps.json"
MAX_TEXT = 300
PRE_APPROVABLE = ("push", "pr")
POLICY_NAME = ".100x-autopilot.json"
POLICY_SCHEMA = 1
POLICY_MAX_ALLOW = ("push", "pr", "merge", "deploy")
POLICY_REVIEW_MODES = ("default", "full_pr_review_auto_fix", "diff_review")
GIT_TIMEOUT_S = 3
POLICY_KEYS = frozenset((
    "schema",
    "allow",
    "review_mode",
    "auto_fix_minor",
    "max_review_rounds",
    "delta_rereview_after_round",
    "deploy_cmd",
    "health_url",
))
ACTIVE_WINDOW_HOURS = 24
KINDS = ("decide", "ask", "stop", "dispatch", "missing-role")
RECORD_TYPES = ("run", "decision", "override", "skip", "flag", "finish")
SIZES = ("S", "M", "L")
SIZE_RULE_PREFIX = "AP-TIER-"
# Conditions the audit works out from the log and transcripts; any other `when` is a flag.
DERIVED_CONDITIONS = ("always", "agents-dispatched", "decisions-logged")
# decide-new is owed for a one-way decision or an answered question (logged against an
# AP-ASK-* rule, whatever its kind); a two-way choice is cheap to undo by definition, so it
# is not recorded as a decision.
ONE_WAY_RULE = "AP-DEC-1W"
ASK_RULE_PREFIX = "AP-ASK-"
ASK_KIND = "ask"
EVIDENCE_KINDS = ("bash", "agent", "skill", "read", "log_rule")
# An evidence entry with "unless": <flag> does not count once that flag is set.
UNLESS_KEY = "unless"
# tool name -> (evidence kind, input field). Claude Code names the subagent tool Agent;
# older transcripts call it Task.
CALL_FIELDS = {"Bash": ("bash", "command"), "Agent": ("agent", "subagent_type"),
               "Task": ("agent", "subagent_type"), "Skill": ("skill", "skill"),
               "Read": ("read", "file_path")}
AUDIT_STATUSES = ("ok", "skipped", "excused", "unknown")
# A skill the user ran by typing its slash command is recorded as a user message holding
# this tag, not as a Skill call.
SLASH_COMMAND_RX = re.compile(r"<command-name>/([^<\s/][^<\s]*)</command-name>")
# `start` prints `run: <id>` alone on its first line; in a transcript line that output is
# JSON-escaped, so the id is followed by a literal \n or the closing quote. `show` and
# `audit` print more on the same line, so they never match.
RUN_NOT_YET, RUN_CURRENT, RUN_OVER = "not yet", "current", "over"
# A Bash step counts only where a 100x tool runs: at the start of a simple command, after a
# separator, a shell keyword, `command`, an interpreter or an environment assignment. A
# grep, echo or commit message that mentions the tool runs something else.
SHELL_SEPARATOR_CHARS = frozenset("();<>|&")
COMMAND_PREFIXES = frozenset(("command", "exec", "time", "nohup", "env", "do", "then", "else",
                              "!", "{", "python3", "python"))
ENV_ASSIGNMENT_RX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC_RX = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?")
HELP_FLAGS = frozenset(("--help", "-h"))
PLUGIN_COMMAND = "100x"
RUN_START_RX = re.compile(r'run: (AP-\d{8}-\d{6}-[0-9a-f]+)(?:\\n|")')
# A rule is flagged for review once it has fired often enough for its override rate to
# mean something, and the user changed at least this share of its decisions.
REVIEW_MIN_FIRES = 5
REVIEW_OVERRIDE_PCT = 30
# The rule file's own threshold (AP-ROLE-MISSING): a role missing in this many runs
# becomes a proposal for a new agent file.
PROPOSE_MIN_RUNS = 3
RUN_ID_ATTEMPTS = 5
DECISION_RX = re.compile(r"^D([1-9]\d*)$")
SINCE_RX = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SECRET_REFUSAL = "not logged: looks like a secret or personal data"
# Log text is printed to a terminal; escape sequences in it must not reach it.
CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


class AutopilotError(Exception):
    """A refusal the user can act on: printed, exit 2, nothing written."""


# ---------------------------------------------------------------- paths and records

def log_path():
    return user_path("autopilot", env=DIR_ENV) / LOG_NAME


def iso(moment):
    return moment.isoformat(timespec="seconds").replace("+00:00", "Z")


def warn(text):
    print(f"autopilot: {text}", file=sys.stderr)


def parse_records(text, path):
    """Every well-formed record; any other non-blank line is skipped with a warning."""
    records = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            warn(f"skipped line {number} of {path}: not JSON")
            continue
        if (not isinstance(row, dict) or row.get("type") not in RECORD_TYPES
                or not isinstance(row.get("run"), str)):
            warn(f"skipped line {number} of {path}: not an autopilot record")
            continue
        records.append(row)
    return records


def read_records():
    path = log_path()
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return []
    except OSError as err:
        raise AutopilotError(f"cannot read {path}: {err.strerror}")
    return parse_records(text, path)


def append_record(build):
    """Append build(records) under an exclusive lock, so a decision number or run id is
    computed from the log as it is at the moment of writing. If build raises, nothing
    is written."""
    path = log_path()
    if not path.exists():
        build([])  # a refusal raises here, before the directory or the file exists
    try:
        path.parent.mkdir(mode=DIR_MODE, parents=True, exist_ok=True)
        fd = os.open(str(path), os.O_RDWR | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0),
                     FILE_MODE)
    except OSError as err:
        raise AutopilotError(f"cannot open {path}: {err.strerror}")
    with os.fdopen(fd, "a+", encoding="utf-8", errors="replace") as fh:
        os.fchmod(fh.fileno(), FILE_MODE)
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        fh.seek(0)
        existing = fh.read()
        record = build(parse_records(existing, path))
        # A torn last line from a crashed writer must not swallow this record.
        separator = "\n" if existing and not existing.endswith("\n") else ""
        fh.write(separator + json.dumps(record, ensure_ascii=False) + "\n")
        fh.flush()
    return record


def load_rules():
    try:
        rules = json.loads(RULES_PATH.read_text(encoding="utf-8"))["rules"]
    except (OSError, ValueError, KeyError, TypeError) as err:
        raise AutopilotError(f"cannot read the rule file {RULES_PATH}: {err}")
    return [rule for rule in rules if isinstance(rule, dict) and isinstance(rule.get("id"), str)]


def load_steps(path=STEPS_PATH):
    """(steps, flags) from the steps file; a malformed row is refused, not skipped, so the
    audit never reports a step as ok because its row could not be read."""
    try:
        doc = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        flags, steps = doc["flags"], doc["steps"]
        for step in steps:
            check_step(step, flags)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as err:
        raise AutopilotError(f"cannot read the steps file {path}: {err}")
    return steps, flags


def check_step(step, flags):
    if not isinstance(step.get("id"), str) or not isinstance(step.get("skill_step"), str):
        raise ValueError(f"a step needs a string id and skill_step: {step}")
    if not step.get("tiers") or not set(step["tiers"]) <= set(SIZES):
        raise ValueError(f"{step['id']}: tiers must be a non-empty subset of {SIZES}")
    if step.get("when") not in DERIVED_CONDITIONS and step.get("when") not in flags:
        raise ValueError(f"{step['id']}: when {step.get('when')!r} is no condition or flag")
    if not step.get("evidence"):
        raise ValueError(f"{step['id']}: no evidence")
    for entry in step["evidence"]:
        kinds = set(entry) - {UNLESS_KEY}
        if len(kinds) != 1 or not kinds <= set(EVIDENCE_KINDS):
            raise ValueError(f"{step['id']}: evidence {entry} is not one of {EVIDENCE_KINDS}")
        if UNLESS_KEY in entry and entry[UNLESS_KEY] not in flags:
            raise ValueError(f"{step['id']}: unless {entry[UNLESS_KEY]!r} is no flag")
        if "bash" in entry:
            re.compile(entry["bash"])


# ---------------------------------------------------------------- transcripts

def mentions(path, needle):
    try:
        with open(path, "rb") as fh:
            return any(needle in line for line in fh)
    except OSError:
        return False


def run_transcripts(run):
    """Session files under the Claude Code homes that name the run id. A file last written
    before the run started cannot name it, so it is not opened."""
    try:
        started = datetime.datetime.fromisoformat(run["ts"].replace("Z", "+00:00")).timestamp()
    except (KeyError, AttributeError, ValueError):
        started = 0
    needle = run["run"].encode("utf-8")
    found = []
    for root in resolve_roots(None):
        try:
            sessions = list(iter_sessions(root))
        except OSError:
            continue
        for path in sessions:
            try:
                if path.stat().st_mtime < started:
                    continue
            except OSError:
                continue
            if mentions(path, needle):
                found.append(path)
    return found


def read_tool_calls(paths, run_id, *, given):
    """{"bash": tool invocations, "agent": subagent types, "skill": skill names, "read":
    file paths} from the assistant
    tool calls in the run's part of each transcript. Lines that are not a well-formed
    record are skipped. A found session can vanish between the scan and the read, so it is
    skipped with a warning; a given one that cannot be read fails the audit."""
    calls = {"bash": [], "agent": [], "skill": [], "read": []}
    for path in paths:
        whole = given and not mentions(path, run_id.encode("utf-8"))
        try:
            collect_file_calls(path, calls, run_id, whole)
        except OSError as err:
            if given:
                raise AutopilotError(f"cannot read transcript {path}: {err.strerror}")
            warn(f"skipped transcript {path}: {err.strerror}")
    return calls


def collect_file_calls(path, calls, run_id, whole):
    """Streamed line by line: a long session transcript is never held in memory whole."""
    state = RUN_CURRENT if whole else RUN_NOT_YET
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            state = state if whole else run_state_after(line, run_id, state)
            if state == RUN_CURRENT and ('"tool_use"' in line or "<command-name>" in line):
                collect_calls(line, calls)


def run_state_after(line, run_id, state):
    """The run is current from the first line that names its id until a line where `start`
    opened another run; a later mention (a `show` of it) does not reopen it."""
    if state == RUN_NOT_YET:
        return RUN_CURRENT if run_id in line else RUN_NOT_YET
    started = RUN_START_RX.search(line)
    if state == RUN_CURRENT and started and started.group(1) != run_id:
        return RUN_OVER
    return state


def collect_calls(line, calls):
    try:
        record = json.loads(line)
    except ValueError:
        return
    if not isinstance(record, dict) or record.get("type") not in ("assistant", "user"):
        return
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if record["type"] == "user":
        # Only what the user typed: tool results are command output, not something they ran.
        calls["skill"].extend(SLASH_COMMAND_RX.findall(extract_text(message)))
        return
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        key, field = CALL_FIELDS.get(block.get("name"), (None, None))
        tool_input = block.get("input")
        if not (key and isinstance(tool_input, dict) and isinstance(tool_input.get(field), str)):
            continue
        if key == "bash":
            calls["bash"].extend(tool_invocations(tool_input[field]))
        else:
            calls[key].append(tool_input[field])


def tool_invocations(command):
    """`<tool> <args>` for each 100x tool the shell command runs, as `100x <tool>` or as
    `<tool>.py` by path; a call asking only for help runs nothing."""
    found = []
    for line in command_lines(command):
        found.extend(line_invocations(line))
    return found


def command_lines(command):
    """The command's lines with continuations joined and heredoc bodies dropped: a
    heredoc is input to a command, not a command."""
    lines, heredoc_end = [], None
    for line in command.replace("\\\n", " ").splitlines():
        if heredoc_end is not None:
            heredoc_end = None if line.strip() == heredoc_end else heredoc_end
            continue
        lines.append(line)
        heredoc = HEREDOC_RX.search(line)
        heredoc_end = heredoc.group(1) if heredoc else None
    return lines


def line_invocations(line):
    try:
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = line.split()
    found, words = [], []
    for token in tokens + [";"]:
        if token and set(token) <= SHELL_SEPARATOR_CHARS:
            invocation = tool_invocation(words)
            found += [invocation] if invocation else []
            words = []
        else:
            words.append(token)
    for inner in quoted_substitutions(line):
        found.extend(line_invocations(inner))
    # Quotes nested inside a substitution can expose its command to the word split too.
    return list(dict.fromkeys(found))


def quoted_substitutions(line):
    """The commands inside a `$(...)` within double quotes: `"$(100x verified -- x)"` runs
    its command, though the shell words hide it. An unquoted one is split into words
    already; in single quotes or escaped it is only text."""
    found, quote, i = [], None, 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and quote != "'":
            i += 2
            continue
        if quote is None and ch in "'\"":
            quote = ch
        elif ch == quote:
            quote = None
        elif quote == '"' and line.startswith("$(", i):
            depth, end = 1, i + 2
            while end < len(line) and depth:
                depth += {"(": 1, ")": -1}.get(line[end], 0)
                end += 1
            found.append(line[i + 2:end - 1 if depth == 0 else end])
            i = end
            continue
        i += 1
    return found


def tool_invocation(words):
    start = 0
    while start < len(words) and (words[start] in COMMAND_PREFIXES or words[start].startswith("-")
                                  or ENV_ASSIGNMENT_RX.match(words[start])):
        start += 1
    if start == len(words):
        return None
    name = words[start].rsplit("/", 1)[-1]
    if name == PLUGIN_COMMAND:
        tool_words = words[start + 1:]
    elif name.endswith(".py"):
        tool_words = [name[:-len(".py")]] + words[start + 1:]
    else:
        return None
    if not tool_words or HELP_FLAGS & set(tool_words):
        return None
    return " ".join(tool_words)


# ---------------------------------------------------------------- audit

def size_rule(decisions):
    sizes = [d["rule"] for d in decisions if str(d.get("rule", "")).startswith(SIZE_RULE_PREFIX)]
    return sizes[-1] if sizes else None


def required_at(step, size):
    """With no size logged, only the steps every size needs are checked."""
    return size in step["tiers"] if size else set(SIZES) <= set(step["tiers"])


def names_match(name, wanted):
    """A subagent or skill name matches with or without its plugin prefix (`100x:x`)."""
    return name == wanted or name.endswith(":" + wanted)


def path_match(path, wanted):
    """A file read matches by its trailing path, wherever the plugin is installed."""
    return path == wanted or path.endswith("/" + wanted)


def find_evidence(step, calls, logged_rules, flags):
    """A label for the first evidence entry that is present, or None. The label holds only
    the steps file's own words, never transcript text."""
    for entry in step["evidence"]:
        if entry.get(UNLESS_KEY) in flags:
            continue
        if "bash" in entry and any(re.search(entry["bash"], cmd) for cmd in calls["bash"]):
            return "Bash"
        if "agent" in entry and any(names_match(t, entry["agent"]) for t in calls["agent"]):
            return f"Agent {entry['agent']}"
        if "skill" in entry and any(names_match(s, entry["skill"]) for s in calls["skill"]):
            return f"Skill {entry['skill']}"
        if "read" in entry and any(path_match(f, entry["read"]) for f in calls["read"]):
            return f"Read {entry['read']}"
        if "log_rule" in entry and entry["log_rule"] in logged_rules:
            return f"log {entry['log_rule']}"
    return None


def owes_decision_record(decision):
    rule = str(decision.get("rule", ""))
    return rule == ONE_WAY_RULE or rule.startswith(ASK_RULE_PREFIX) or decision.get("kind") == ASK_KIND


def audit_run(records, run, steps, calls):
    run_id = run["run"]
    decisions = decisions_of(records, run_id)
    rule = size_rule(decisions)
    size = rule[len(SIZE_RULE_PREFIX):] if rule else None
    logged_rules = {d.get("rule") for d in decisions}
    skips = {r.get("step"): r.get("why") for r in records if r["type"] == "skip" and r["run"] == run_id}
    flags = {r.get("flag") for r in records if r["type"] == "flag" and r["run"] == run_id}
    derived = {"always": True,
               "agents-dispatched": bool(calls["agent"]) or any(d.get("kind") == "dispatch" for d in decisions),
               "decisions-logged": any(owes_decision_record(d) for d in decisions)}
    rows = []
    for step in steps:
        when = step["when"]
        applies = derived[when] if when in derived else (True if when in flags else None)
        if not required_at(step, size) or applies is False:
            continue
        row = {"id": step["id"], "skill_step": step["skill_step"], "when": when}
        via = find_evidence(step, calls, logged_rules, flags)
        if via:
            row.update(status="ok", via=via)
        elif step["id"] in skips:
            row.update(status="excused", why=skips[step["id"]])
        else:
            row["status"] = "unknown" if applies is None else "skipped"
        rows.append(row)
    counts = collections.Counter(row["status"] for row in rows)
    return {"run": run_id, "size": rule, "steps": rows,
            "counts": {status: counts[status] for status in AUDIT_STATUSES}}


def format_audit_row(row):
    text = f"{row['status']:<8} {row['id']:<21} (step {row['skill_step']})"
    if row["status"] == "ok":
        text += f" via {row['via']}"
    elif row["status"] == "excused":
        text += f" why: {row['why']}"
    elif row["status"] == "unknown":
        text += f" flag {row['when']} not set"
    return printable(text)


def needs_you(audit):
    return [row for row in audit["steps"] if row["status"] in ("skipped", "unknown")]


def given_paths(given):
    paths = [pathlib.Path(p) for p in given]
    for path in paths:
        if not path.is_file():
            raise AutopilotError(f"cannot read transcript {path}: no such file")
    return paths


def audit_for(records, run, given_transcripts):
    steps, _flags = load_steps()
    if given_transcripts:
        calls = read_tool_calls(given_paths(given_transcripts), run["run"], given=True)
    else:
        calls = read_tool_calls(run_transcripts(run), run["run"], given=False)
    return audit_run(records, run, steps, calls)


# ---------------------------------------------------------------- input checks

def optional_text(label, text):
    """The text with whitespace collapsed, None when blank; refused when too long or
    when it looks like a secret or an email address."""
    text = " ".join((text or "").split())
    if not text:
        return None
    if len(text) > MAX_TEXT:
        raise AutopilotError(f"{label} is {len(text)} characters; the limit is {MAX_TEXT}")
    if SECRET.search(text):
        raise AutopilotError(f"{SECRET_REFUSAL} ({label}); nothing written")
    return text


def required_text(label, text):
    checked = optional_text(label, text)
    if checked is None:
        raise AutopilotError(f"{label} is empty")
    return checked


def _git_show(root, spec):
    """Exact UTF-8 file text from git (trailing newlines kept), or None when absent."""
    try:
        done = subprocess.run(["git", "-C", str(root), "show", spec],
                              capture_output=True, timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if done.returncode != 0:
        return None
    try:
        return done.stdout.decode("utf-8")
    except UnicodeDecodeError as err:
        raise AutopilotError(f"committed {POLICY_NAME} is not valid UTF-8: {err}")


def _check_policy_str(name, value):
    if not isinstance(value, str) or not value.strip():
        raise AutopilotError(f"{POLICY_NAME}: {name} must be a non-empty string")
    return required_text(f"{POLICY_NAME} {name}", value)


def _check_health_url(value):
    url = _check_policy_str("health_url", value)
    if any(ch.isspace() for ch in url):
        raise AutopilotError(f"{POLICY_NAME}: health_url must not contain whitespace")
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise AutopilotError(
            f"{POLICY_NAME}: health_url must be an http(s) URL with a host")
    return url


def validate_policy(doc):
    if not isinstance(doc, dict):
        raise AutopilotError(f"{POLICY_NAME}: top level must be a JSON object")
    unknown = sorted(set(doc) - POLICY_KEYS)
    if unknown:
        raise AutopilotError(f"{POLICY_NAME}: unknown field(s): {', '.join(unknown)}")
    schema = doc.get("schema")
    if type(schema) is not int or schema != POLICY_SCHEMA:
        raise AutopilotError(f"{POLICY_NAME}: schema must be {POLICY_SCHEMA}")
    raw_allow = doc.get("allow", list(PRE_APPROVABLE))
    if not isinstance(raw_allow, list) or not all(isinstance(x, str) for x in raw_allow):
        raise AutopilotError(f"{POLICY_NAME}: allow must be a list of action names")
    allow = []
    for item in raw_allow:
        name = item.strip().lower()
        if name and name not in allow:
            allow.append(name)
    forbidden = [name for name in allow if name not in POLICY_MAX_ALLOW]
    if forbidden:
        raise AutopilotError(
            f"{POLICY_NAME}: allow {', '.join(forbidden)} refused: send, delete and "
            f"agent-config are never pre-approved (allowed: {', '.join(POLICY_MAX_ALLOW)})")
    policy = {"schema": POLICY_SCHEMA, "allow": allow}
    if "review_mode" in doc:
        mode = _check_policy_str("review_mode", doc["review_mode"])
        if mode not in POLICY_REVIEW_MODES:
            raise AutopilotError(
                f"{POLICY_NAME}: review_mode {mode!r} refused "
                f"(allowed: {', '.join(POLICY_REVIEW_MODES)})")
        policy["review_mode"] = mode
    if "auto_fix_minor" in doc:
        if not isinstance(doc["auto_fix_minor"], bool):
            raise AutopilotError(f"{POLICY_NAME}: auto_fix_minor must be true or false")
        policy["auto_fix_minor"] = doc["auto_fix_minor"]
    if "max_review_rounds" in doc:
        val = doc["max_review_rounds"]
        if type(val) is not int or val < 1:
            raise AutopilotError(f"{POLICY_NAME}: max_review_rounds must be a positive integer")
        policy["max_review_rounds"] = val
    if "delta_rereview_after_round" in doc:
        val = doc["delta_rereview_after_round"]
        if type(val) is not int or val < 0:
            raise AutopilotError(f"{POLICY_NAME}: delta_rereview_after_round must be an integer >= 0")
        policy["delta_rereview_after_round"] = val
    if "deploy_cmd" in doc:
        policy["deploy_cmd"] = _check_policy_str("deploy_cmd", doc["deploy_cmd"])
    if "health_url" in doc:
        policy["health_url"] = _check_health_url(doc["health_url"])
    return policy


def load_policy(cwd, *, repo_root=None):
    """Read committed HEAD:.100x-autopilot.json for cwd's git repo, or return None.

    Refuses untracked, modified or deleted working-tree policy files so an agent cannot
    escalate its own permissions to merge or deploy without a committed repo policy.
    """
    top = repo_root if repo_root is not None else git_out(cwd, "rev-parse", "--show-toplevel")
    if not top:
        if os.path.lexists(pathlib.Path(cwd) / POLICY_NAME):
            raise AutopilotError(
                f"{POLICY_NAME} requires a committed git repository; commit it to HEAD first")
        return None
    root = pathlib.Path(top)
    wt_path = root / POLICY_NAME
    if os.path.lexists(wt_path):
        if wt_path.is_symlink() or not wt_path.is_file():
            raise AutopilotError(f"{POLICY_NAME} must be a regular committed file")
        try:
            wt_text = wt_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as err:
            raise AutopilotError(f"{POLICY_NAME} is not valid UTF-8: {err}")
        except OSError as err:
            raise AutopilotError(f"cannot read {wt_path}: {err.strerror}")
    else:
        wt_text = None
    head_text = _git_show(root, f"HEAD:{POLICY_NAME}")
    if head_text is None and wt_text is None:
        return None
    if head_text is None:
        raise AutopilotError(
            f"{POLICY_NAME} is not committed in HEAD; commit it before starting autopilot "
            "(uncommitted policies are refused)")
    if wt_text != head_text:
        raise AutopilotError(
            f"{POLICY_NAME} differs from committed HEAD:{POLICY_NAME}; commit or revert "
            "the change before starting autopilot")
    try:
        doc = json.loads(head_text)
    except ValueError as err:
        raise AutopilotError(f"committed {POLICY_NAME} is not valid JSON: {err}")
    return validate_policy(doc)


def format_policy_line(policy):
    parts = [f"schema={policy.get('schema', POLICY_SCHEMA)}"]
    if policy.get("review_mode"):
        parts.append(f"review_mode={policy['review_mode']}")
    if "auto_fix_minor" in policy:
        parts.append(f"auto_fix_minor={'true' if policy['auto_fix_minor'] else 'false'}")
    if "max_review_rounds" in policy:
        parts.append(f"max_review_rounds={policy['max_review_rounds']}")
    if "delta_rereview_after_round" in policy:
        parts.append(f"delta_rereview_after_round={policy['delta_rereview_after_round']}")
    if policy.get("deploy_cmd"):
        parts.append(f"deploy_cmd={policy['deploy_cmd']}")
    if policy.get("health_url"):
        parts.append(f"health_url={policy['health_url']}")
    return printable("  ".join(parts))


def parse_allow(raw, policy=None):
    if raw is None:
        return list(policy["allow"]) if policy else []
    names = []
    for name in raw.split(","):
        name = name.strip().lower()
        if name and name not in names:
            names.append(name)
    forbidden = [name for name in names if name not in POLICY_MAX_ALLOW]
    if forbidden:
        raise AutopilotError(
            f"--allow {', '.join(forbidden)} refused: send, delete and agent-config are "
            f"never pre-approved (even with {POLICY_NAME})")
    allowed = tuple(policy["allow"]) if policy else PRE_APPROVABLE
    refused = [name for name in names if name not in allowed]
    if refused:
        if policy:
            raise AutopilotError(
                f"--allow {', '.join(refused)} refused: committed {POLICY_NAME} allows "
                f"only {', '.join(allowed) or 'none'}")
        raise AutopilotError(
            f"--allow {', '.join(refused)} refused: {' and '.join(PRE_APPROVABLE)} are the only "
            f"actions that can be pre-approved without a committed {POLICY_NAME}; merge, deploy, "
            "sending, deletes and agent config are never pre-approved by default and go in the "
            "closing report's approval list")
    return names


def check_since(since):
    if since is None:
        return None
    try:
        if not SINCE_RX.match(since):
            raise ValueError(since)
        datetime.date.fromisoformat(since)
    except ValueError:
        raise AutopilotError(f"--since must be a date as YYYY-MM-DD, got {since!r}")
    return since


# ---------------------------------------------------------------- runs and decisions

def current_project(cwd, *, repo_root=None):
    top = repo_root if repo_root is not None else git_out(cwd, "rev-parse", "--show-toplevel")
    folder = pathlib.Path(top or cwd).resolve().name or "/"
    url = git_out(cwd, "remote", "get-url", "origin")
    if not url:
        return folder
    try:
        return normalise_repo(url)
    except WorkError:
        return folder


def runs_in(records):
    return [r for r in records if r["type"] == "run"]


def pick_run(records, run_id, last):
    runs = runs_in(records)
    if last:
        if not runs:
            raise AutopilotError("no run in the log yet; start one with `100x autopilot start`")
        project = current_project(os.getcwd())
        return ([r for r in runs if r.get("project") == project] or runs)[-1]
    if not run_id:
        raise AutopilotError("missing run id: pass --run ID or --last")
    for run in reversed(runs):
        if run["run"] == run_id:
            return run
    raise AutopilotError(f"unknown run {run_id!r}; `100x autopilot show --last` names the newest")


def decisions_of(records, run_id):
    return [r for r in records if r["type"] == "decision" and r["run"] == run_id]


def decision_number(decision):
    match = DECISION_RX.match(str(decision.get("id", "")))
    return int(match.group(1)) if match else 0


def latest_overrides(records):
    """(run, decision id) -> the newest override record for it."""
    return {(r["run"], r.get("decision")): r for r in records if r["type"] == "override"}


def parse_ts(ts):
    if not isinstance(ts, str):
        return None
    try:
        dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=datetime.timezone.utc)


def active_run(cwd=None, *, now=None, repo_root=None):
    """Newest unclosed run for cwd's project active within ACTIVE_WINDOW_HOURS, or None."""
    if not log_path().exists():
        return None
    records = read_records()
    finished = {r["run"] for r in records if r["type"] == "finish"}
    latest_ts = {}
    for rec in records:
        rid = rec.get("run")
        ts = parse_ts(rec.get("ts"))
        if rid and ts is not None and (rid not in latest_ts or ts > latest_ts[rid]):
            latest_ts[rid] = ts
    cutoff = (now or utc_now()) - datetime.timedelta(hours=ACTIVE_WINDOW_HOURS)
    recent_open = []
    for run in reversed(runs_in(records)):
        if run["run"] in finished:
            continue
        activity = latest_ts.get(run["run"]) or parse_ts(run.get("ts"))
        if activity is None or activity < cutoff:
            continue
        recent_open.append(run)
    if not recent_open:
        return None
    project = current_project(cwd or os.getcwd(), repo_root=repo_root)
    for run in recent_open:
        if run.get("project") == project:
            return run
    return None


def session_start_line(cwd, *, source=None, repo_root=None):
    """One compact SessionStart line: active run on compact, else committed repo policy, or None."""
    if source == "compact":
        try:
            run = active_run(cwd, repo_root=repo_root)
        except Exception:
            run = None
        if run is not None:
            allow = ",".join(run.get("allow") or []) or "none"
            policy = run.get("policy") if isinstance(run.get("policy"), dict) else {}
            mode = policy.get("review_mode")
            review_mode = mode if mode in POLICY_REVIEW_MODES else "default"
            goal = printable(run.get("goal") or "").replace('"', "'")
            run_id = printable(run["run"])
            return (
                f'100x autopilot ACTIVE: {run_id} | allow={allow} | review_mode={review_mode} '
                f'| goal="{goal}" — stay in autopilot; do not ask on allowed actions; '
                f'run 100x autopilot finish --run {run_id} when complete.'
            )
    try:
        top = repo_root if repo_root is not None else git_out(cwd, "rev-parse", "--show-toplevel")
        if not top or not os.path.lexists(pathlib.Path(top) / POLICY_NAME):
            return None
        policy = load_policy(cwd, repo_root=top)
    except Exception:
        return None
    if policy is None:
        return None
    allow = ",".join(policy.get("allow") or []) or "none"
    mode = policy.get("review_mode")
    review_mode = mode if mode in POLICY_REVIEW_MODES else "default"
    return (
        f"100x autopilot policy ({POLICY_NAME}): allow={allow} | review_mode={review_mode} "
        f'— start with `100x autopilot start "<goal>"` when asked.'
    )


# ---------------------------------------------------------------- commands

def cmd_start(args):
    goal = required_text("goal", args.goal)
    cwd = os.getcwd()
    policy = load_policy(cwd)
    allow = parse_allow(args.allow, policy)
    project = current_project(cwd)

    def build(records):
        taken = {r["run"] for r in runs_in(records)}
        now = utc_now()
        for _ in range(RUN_ID_ATTEMPTS):
            run_id = now.strftime("AP-%Y%m%d-%H%M%S-") + secrets.token_hex(2)
            if run_id not in taken:
                record = {"ts": iso(now), "type": "run", "run": run_id, "goal": goal,
                          "allow": allow, "project": project}
                if policy is not None:
                    record["policy"] = policy
                return record
        raise AutopilotError("could not pick an unused run id; run start again")

    run = append_record(build)
    print(f"run: {run['run']}")
    print(f"project: {printable(project)}  allow: {', '.join(allow) or 'none'}")
    if policy is not None:
        print(f"policy: {format_policy_line(policy)}")
    return 0


def cmd_finish(args):
    note = optional_text("--note", args.note)

    def build(records):
        run = pick_run(records, args.run, False)
        return {"ts": iso(utc_now()), "type": "finish", "run": run["run"], "note": note}

    record = append_record(build)
    suffix = f" ({printable(note)})" if note else ""
    print(f"finished: {record['run']}{suffix}")
    return 0


def cmd_active(args):
    cwd = args.cwd or os.getcwd()
    if not os.path.isdir(cwd):
        raise AutopilotError(f"--cwd {cwd!r} is not a directory")
    run = active_run(cwd)
    if args.json:
        print(json.dumps(run if run is not None else {}, indent=2))
        return 0
    if run is None:
        return 0
    print(f"run: {run['run']}")
    print(f"project: {printable(run.get('project') or '-')}  allow: {', '.join(run.get('allow') or []) or 'none'}")
    if isinstance(run.get("policy"), dict):
        print(f"policy: {format_policy_line(run['policy'])}")
    print(f"goal: {printable(run.get('goal') or '')}")
    return 0


def cmd_log(args):
    rule_ids = [rule["id"] for rule in load_rules()]
    if args.rule not in rule_ids:
        raise AutopilotError(f"unknown rule {args.rule!r}; valid ids: {', '.join(rule_ids)}")
    fields = {"rule": args.rule, "kind": args.kind,
              "choice": required_text("--choice", args.choice),
              "over": optional_text("--over", args.over),
              "basis": required_text("--basis", args.basis),
              "undo": optional_text("--undo", args.undo),
              "role": optional_text("--role", args.role)}
    if args.kind == "missing-role" and not fields["role"]:
        raise AutopilotError("--kind missing-role needs --role NAME (the role no agent covers)")

    def build(records):
        run = pick_run(records, args.run, False)
        number = 1 + max((decision_number(d) for d in decisions_of(records, run["run"])), default=0)
        return {"ts": iso(utc_now()), "type": "decision", "run": run["run"], "id": f"D{number}", **fields}

    print(format_decision(append_record(build), None))
    return 0


def cmd_override(args):
    if not DECISION_RX.match(args.decision):
        raise AutopilotError(f"decision must look like D3, got {args.decision!r}")
    to = required_text("--to", args.to)
    why = optional_text("--why", args.why)

    def build(records):
        run = pick_run(records, args.run, False)
        known = [d["id"] for d in decisions_of(records, run["run"])]
        if args.decision not in known:
            raise AutopilotError(f"unknown decision {args.decision} in {run['run']}; "
                                 f"it has: {', '.join(known) or 'no decisions'}")
        return {"ts": iso(utc_now()), "type": "override", "run": run["run"],
                "decision": args.decision, "to": to, "why": why}

    record = append_record(build)
    print(f"{record['decision']} in {record['run']} OVERRIDDEN → {printable(to)}")
    return 0


def summarise_run(records, run):
    overrides = latest_overrides(records)
    decisions = []
    for decision in decisions_of(records, run["run"]):
        override = overrides.get((run["run"], decision.get("id")))
        decisions.append({**decision, "override": override and {
            "to": override.get("to"), "why": override.get("why"), "ts": override.get("ts")}})
    kinds = collections.Counter(d.get("kind") for d in decisions)
    counts = {"decisions": len(decisions), "asks": kinds["ask"], "stops": kinds["stop"],
              "overrides": sum(1 for d in decisions if d["override"])}
    return {"run": run, "decisions": decisions, "counts": counts}


def cmd_show(args):
    records = read_records()
    run = pick_run(records, args.run, args.last or not args.run)
    summary = summarise_run(records, run)
    summary["audit"] = audit_or_warn(records, run, args.transcript)
    if args.json:
        print(json.dumps(summary, indent=2))
        return 0
    print(f"run: {run['run']}  project: {printable(run.get('project') or '-')}  started: {run.get('ts')}")
    print(f"goal: {printable(run.get('goal') or '')}")
    print(f"size: {size_rule(summary['decisions']) or '-'}  allow: {', '.join(run.get('allow') or []) or 'none'}")
    if isinstance(run.get("policy"), dict):
        print(f"policy: {format_policy_line(run['policy'])}")
    for decision in summary["decisions"]:
        print(format_decision(decision, decision["override"]))
    counts = summary["counts"]
    print(f"decisions: {counts['decisions']}  asks: {counts['asks']}  stops: {counts['stops']}  "
          f"overrides: {counts['overrides']}")
    open_steps = needs_you(summary["audit"]) if summary["audit"] else []
    if open_steps:
        print("Needs you (steps from `100x autopilot audit`):")
        for row in open_steps:
            print("  " + format_audit_row(row))
    return 0


def audit_or_warn(records, run, given_transcripts):
    """The audit for `show`, or None with a warning: the decisions are still worth showing
    when the steps file or a transcript cannot be read."""
    try:
        return audit_for(records, run, given_transcripts)
    except AutopilotError as err:
        warn(f"steps not audited: {err}")
        return None


def cmd_audit(args):
    records = read_records()
    run = pick_run(records, args.run, False)
    audit = audit_for(records, run, args.transcript)
    if args.json:
        print(json.dumps(audit, indent=2))
    else:
        print(f"run: {run['run']}  size: "
              + (audit["size"] or "none logged, so only the steps every size needs are checked"))
        for row in audit["steps"]:
            print(format_audit_row(row))
        print("audit: " + ", ".join(f"{audit['counts'][s]} {s}" for s in AUDIT_STATUSES))
    return 1 if audit["counts"]["skipped"] else 0


def cmd_skip(args):
    steps, _flags = load_steps()
    known = [step["id"] for step in steps]
    if args.step not in known:
        raise AutopilotError(f"unknown step {args.step!r}; valid ids: {', '.join(known)}")
    why = required_text("--why", args.why)

    def build(records):
        run = pick_run(records, args.run, False)
        return {"ts": iso(utc_now()), "type": "skip", "run": run["run"], "step": args.step, "why": why}

    record = append_record(build)
    print(printable(f"{record['step']} in {record['run']} excused: {why}"))
    return 0


def cmd_flag(args):
    _steps, flags = load_steps()
    if args.name not in flags:
        raise AutopilotError(f"unknown flag {args.name!r}; valid names: {', '.join(flags)}")

    def build(records):
        run = pick_run(records, args.run, False)
        return {"ts": iso(utc_now()), "type": "flag", "run": run["run"], "flag": args.name}

    record = append_record(build)
    print(f"{record['run']} flagged {record['flag']}: {flags[record['flag']]}")
    return 0


def format_decision(decision, override):
    parts = [f"{decision.get('id')} {decision.get('rule')} {decision.get('kind')}: {decision.get('choice')}"]
    for label in ("role", "over"):
        if decision.get(label):
            parts.append(f"({label}: {decision[label]})")
    parts.append(f"basis: {decision.get('basis')}")
    if decision.get("undo"):
        parts.append(f"undo: {decision['undo']}")
    if override:
        parts.append(f"OVERRIDDEN → {override.get('to')}")
        if override.get("why"):
            parts.append(f"(why: {override['why']})")
    return printable(" ".join(parts))


def compute_stats(records, since, rule_ids):
    runs = [r for r in runs_in(records) if not since or str(r.get("ts", ""))[:10] >= since]
    kept = {r["run"] for r in runs}
    decisions = [r for r in records if r["type"] == "decision" and r["run"] in kept]
    overridden = set(latest_overrides(records))
    per_rule = collections.OrderedDict((rid, {"fired": 0, "overridden": 0}) for rid in rule_ids)
    missing_roles = collections.defaultdict(set)
    for decision in decisions:
        row = per_rule.setdefault(str(decision.get("rule")), {"fired": 0, "overridden": 0})
        row["fired"] += 1
        row["overridden"] += (decision["run"], decision.get("id")) in overridden
        if decision.get("kind") == "missing-role" and decision.get("role"):
            missing_roles[decision["role"].lower()].add(decision["run"])
    for row in per_rule.values():
        row["override_rate"] = round(row["overridden"] / row["fired"], 3) if row["fired"] else None
    review = [f"review: {rid} overridden {row['overridden']} of {row['fired']} times"
              for rid, row in per_rule.items()
              if row["fired"] >= REVIEW_MIN_FIRES and row["overridden"] * 100 >= REVIEW_OVERRIDE_PCT * row["fired"]]
    roles = {role: len(run_ids) for role, run_ids in sorted(missing_roles.items())}
    propose = [f"propose agent: {role} (missing in {count} runs)"
               for role, count in roles.items() if count >= PROPOSE_MIN_RUNS]
    return {"since": since, "runs": len(runs),
            "mean_decisions_per_run": round(len(decisions) / len(runs), 2) if runs else 0,
            "rules": per_rule, "missing_roles": roles, "review": review, "propose_agent": propose}


def cmd_stats(args):
    since = check_since(args.since)
    stats = compute_stats(read_records(), since, [rule["id"] for rule in load_rules()])
    if args.json:
        print(json.dumps(stats, indent=2))
        return 0
    print(f"runs: {stats['runs']}  mean decisions per run: {stats['mean_decisions_per_run']:g}"
          + (f"  (runs started on or after {since})" if since else ""))
    print(f"{'rule':<16} {'fired':>6} {'overridden':>11} {'override rate':>14}")
    for rid, row in stats["rules"].items():
        rate = "-" if row["override_rate"] is None else f"{row['override_rate']:.0%}"
        print(f"{printable(rid):<16} {row['fired']:>6} {row['overridden']:>11} {rate:>14}")
    if stats["missing_roles"]:
        print("missing roles: " + ", ".join(f"{printable(role)} ({count} runs)"
                                             for role, count in stats["missing_roles"].items()))
    for line in stats["review"] + stats["propose_agent"]:
        print(printable(line))
    return 0


def cmd_rules(_args):
    for rule in load_rules():
        print(f"{rule['id']}  {rule.get('when', '')} → {rule.get('do', '')}")
    return 0


def printable(text):
    return CONTROL_CHARS.sub("?", str(text))


# ---------------------------------------------------------------- cli

def add_run_choice(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--run", help="run id, as printed by start (AP-YYYYMMDD-HHMMSS-xxxx)")
    group.add_argument("--last", action="store_true",
                       help="the newest run of this project, else the newest overall")


def add_transcript(parser):
    parser.add_argument("--transcript", action="append", metavar="PATH",
                        help="a session transcript to read instead of finding them (repeatable)")


def build_parser():
    parser = argparse.ArgumentParser(prog="autopilot", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start", help="open a run and print its id")
    start.add_argument("goal")
    start.add_argument("--allow", help=f"comma-separated pre-approved actions (default: {','.join(PRE_APPROVABLE)}; committed {POLICY_NAME} may add merge,deploy)")
    start.set_defaults(handler=cmd_start)

    finish = sub.add_parser("finish", help="close an active run so SessionStart stops injecting it")
    finish.add_argument("--run", required=True, help="the run id that start printed")
    finish.add_argument("--note", help="short closing note (optional)")
    finish.set_defaults(handler=cmd_finish)

    active = sub.add_parser("active", help="newest unclosed run for this project (within 24h)")
    active.add_argument("--cwd", help="directory to resolve the project from (default: current)")
    active.add_argument("--json", action="store_true")
    active.set_defaults(handler=cmd_active)

    log = sub.add_parser("log", help="append a decision as D<n> of the run")
    log.add_argument("--run", required=True, help="the run id that start printed")
    log.add_argument("--rule", required=True, help="rule id from `100x autopilot rules`")
    log.add_argument("--choice", required=True)
    log.add_argument("--over", help="the alternative not taken")
    log.add_argument("--basis", required=True)
    log.add_argument("--undo", help="how to reverse it")
    log.add_argument("--kind", choices=KINDS, default="decide")
    log.add_argument("--role", help="the role no agent covers (required with --kind missing-role)")
    log.set_defaults(handler=cmd_log)

    override = sub.add_parser("override", help="record that the user changed a decision")
    override.add_argument("--run", required=True, help="the run id that start printed")
    override.add_argument("decision", help="decision id, e.g. D3")
    override.add_argument("--to", required=True, help="what the user chose instead")
    override.add_argument("--why")
    override.set_defaults(handler=cmd_override)

    show = sub.add_parser("show", help="a run's goal, decisions and the steps that need you (default: --last)")
    add_run_choice(show)
    add_transcript(show)
    show.add_argument("--json", action="store_true")
    show.set_defaults(handler=cmd_show)

    audit = sub.add_parser("audit", help="each step the run's size requires: ok, skipped, excused or unknown")
    audit.add_argument("--run", required=True, help="the run id that start printed")
    add_transcript(audit)
    audit.add_argument("--json", action="store_true")
    audit.set_defaults(handler=cmd_audit)

    skip = sub.add_parser("skip", help="record why a required step was skipped on purpose")
    skip.add_argument("--run", required=True, help="the run id that start printed")
    skip.add_argument("--step", required=True, help="step id from scripts/data/autopilot_steps.json")
    skip.add_argument("--why", required=True)
    skip.set_defaults(handler=cmd_skip)

    flag = sub.add_parser("flag", help="record a condition that makes a step required")
    flag.add_argument("--run", required=True, help="the run id that start printed")
    flag.add_argument("name", help="a flag from scripts/data/autopilot_steps.json")
    flag.set_defaults(handler=cmd_flag)

    stats = sub.add_parser("stats", help="per-rule fires and overrides across runs")
    stats.add_argument("--since", help="only runs started on or after this UTC date (YYYY-MM-DD)")
    stats.add_argument("--json", action="store_true")
    stats.set_defaults(handler=cmd_stats)

    rules = sub.add_parser("rules", help="list the decision rules")
    rules.set_defaults(handler=cmd_rules)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except AutopilotError as err:
        print(f"autopilot: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
