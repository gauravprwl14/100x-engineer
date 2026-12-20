#!/usr/bin/env python3
"""Autopilot decision log: every choice the manager makes, against a rule id, with override stats.

The autopilot skill runs the main session as a manager that delegates and decides on its
own. Each decision it takes is appended here against a rule id from
scripts/data/autopilot_rules.json, and each time the user changes one it is recorded as
an override, so `stats` can show which rules fire, which ones the user keeps overriding,
and which missing agent roles recur. Rules are then changed from that data.

    100x autopilot start "<goal>" [--allow push,pr]
    100x autopilot log --run ID --rule RULE_ID --choice TEXT --basis TEXT
                       [--over TEXT] [--undo TEXT]
                       [--kind decide|ask|stop|dispatch|missing-role] [--role NAME]
    100x autopilot override --run ID D<n> --to TEXT [--why TEXT]
    100x autopilot show [--run ID | --last] [--json]
    100x autopilot stats [--since YYYY-MM-DD] [--json]
    100x autopilot rules

`log` and `override` need the run id that `start` printed: two worktrees of one repo, or
a thread reviewing another's PR, would otherwise write into each other's run. `show --last`
reads the newest run started from the current project (the normalised `origin` remote of
the working directory, else its folder name), or the newest run overall when this project
has none. The run's size is its newest AP-TIER-* decision, not a field set at start.

Storage: ${HUNDREDX_AUTOPILOT_DIR:-~/.config/100x/autopilot}/log.jsonl, one JSON object per
line, append-only, written under an exclusive flock; directory 0700, file 0600. Free text
over 300 characters, or text that looks like a secret or an email address, is refused
and nothing is written. A line that is not a log record is skipped with a warning.

Exit codes: 0 ok, 2 refused or usage error (nothing written). No network. Python stdlib only.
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
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from work import SECRET, WorkError, git_out, normalise_repo, utc_now  # noqa: E402

DIR_ENV = "HUNDREDX_AUTOPILOT_DIR"
DEFAULT_DIR_REL = (".config", "100x", "autopilot")
LOG_NAME = "log.jsonl"
DIR_MODE = 0o700
FILE_MODE = 0o600
RULES_PATH = pathlib.Path(__file__).resolve().parent / "data" / "autopilot_rules.json"
MAX_TEXT = 300
PRE_APPROVABLE = ("push", "pr")
KINDS = ("decide", "ask", "stop", "dispatch", "missing-role")
RECORD_TYPES = ("run", "decision", "override")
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
    env = os.environ.get(DIR_ENV)
    root = pathlib.Path(os.path.expanduser(env)) if env else pathlib.Path.home().joinpath(*DEFAULT_DIR_REL)
    return root / LOG_NAME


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


def parse_allow(raw):
    names = []
    for name in (raw or "").split(","):
        name = name.strip().lower()
        if name and name not in names:
            names.append(name)
    refused = [name for name in names if name not in PRE_APPROVABLE]
    if refused:
        raise AutopilotError(
            f"--allow {', '.join(refused)} refused: {' and '.join(PRE_APPROVABLE)} are the only "
            "actions that can be pre-approved; merge, deploy, sending, deletes and agent config "
            "are never pre-approved and go in the closing report's approval list")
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

def current_project(cwd):
    folder = pathlib.Path(cwd).resolve().name or "/"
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


# ---------------------------------------------------------------- commands

def cmd_start(args):
    goal = required_text("goal", args.goal)
    allow = parse_allow(args.allow)
    project = current_project(os.getcwd())

    def build(records):
        taken = {r["run"] for r in runs_in(records)}
        now = utc_now()
        for _ in range(RUN_ID_ATTEMPTS):
            run_id = now.strftime("AP-%Y%m%d-%H%M%S-") + secrets.token_hex(2)
            if run_id not in taken:
                return {"ts": iso(now), "type": "run", "run": run_id, "goal": goal,
                        "allow": allow, "project": project}
        raise AutopilotError("could not pick an unused run id; run start again")

    run = append_record(build)
    print(f"run: {run['run']}")
    print(f"project: {printable(project)}  allow: {', '.join(allow) or 'none'}")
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
    if args.json:
        print(json.dumps(summary, indent=2))
        return 0
    print(f"run: {run['run']}  project: {printable(run.get('project') or '-')}  started: {run.get('ts')}")
    print(f"goal: {printable(run.get('goal') or '')}")
    sizes = [d["rule"] for d in summary["decisions"] if str(d.get("rule", "")).startswith("AP-TIER-")]
    print(f"size: {sizes[-1] if sizes else '-'}  allow: {', '.join(run.get('allow') or []) or 'none'}")
    for decision in summary["decisions"]:
        print(format_decision(decision, decision["override"]))
    counts = summary["counts"]
    print(f"decisions: {counts['decisions']}  asks: {counts['asks']}  stops: {counts['stops']}  "
          f"overrides: {counts['overrides']}")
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


def build_parser():
    parser = argparse.ArgumentParser(prog="autopilot", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    start = sub.add_parser("start", help="open a run and print its id")
    start.add_argument("goal")
    start.add_argument("--allow", help=f"comma-separated pre-approved actions: {','.join(PRE_APPROVABLE)} only")
    start.set_defaults(handler=cmd_start)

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

    show = sub.add_parser("show", help="a run's goal and decisions (default: --last)")
    add_run_choice(show)
    show.add_argument("--json", action="store_true")
    show.set_defaults(handler=cmd_show)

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
