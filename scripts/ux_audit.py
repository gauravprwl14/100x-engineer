#!/usr/bin/env python3
"""Evidence, scoring and preview plumbing for the `ux-audit` skill.

The agents write only data. This checks it against the code and does the arithmetic, so a
finding cannot cite a line that is not there, a WCAG failure cannot be waved off as
"subjective", and the health score is the same number on every re-run of the same findings.
Schemas and the lens briefs are in skills/ux-audit/references/.

    ux_audit.py new <slug>                     scaffold <root>/ux-audits/<slug>/ and print it
    ux_audit.py map <dir> [--mermaid]          check map.json (Phase 0); --mermaid prints the flow map
    ux_audit.py check <dir> [--repo DIR]       map + findings/<lens>.json + verdicts.json (+ preview.json)
    ux_audit.py score <dir> [--repo DIR] [--fail-under N]
                                               merge, apply verdicts, write report.json + report.md
    ux_audit.py preview <dir> [--out FILE]     build the self-contained ux-redesign-preview.html

<dir> holds map.json, findings/{nav,stranger,minimalist,standards,friction}.json , verdicts.json (the Defender) and preview.json.

Exit codes: 0 clean; 1 findings (invalid or missing input, an evidence ref that escapes the
repository, a refused verdict, or --fail-under tripped); 2 a missing <dir>, an existing audit for
`new`, a bad slug, a write that would escape the repository, or not a git repository.
Python 3.9+ standard library and git only.
"""
import argparse
import base64
import hashlib
import html
from html.parser import HTMLParser
import json
import os
import pathlib
import re
import sys

import _paths
from _mutation_guard import require_git_root

LENSES = {"nav": ("NAV", "navigation"), "stranger": ("STR", "comprehension"),
          "minimalist": ("MIN", "hierarchy"), "standards": ("STD", "accessibility"),
          "friction": ("FRI", "flow")}
AREAS = ("navigation", "comprehension", "hierarchy", "accessibility", "flow")
EFFORT = {"low": 0, "medium": 1, "high": 2}
WEIGHT = {1: 0.25, 2: 1.0, 3: 3.0, 4: 8.0}   # Nielsen severity -> penalty points
HALF_DENSITY = 2.0       # penalty points per audited screen that halves a 10 to a 5
CATASTROPHE_CAP = 4.0    # an area holding a severity-4 finding cannot score above this
PROVISIONAL_BELOW = 0.8  # share of the map's screens that must be audited for a firm score
MAX_PREVIEW_SCREENS = 5
PREVIEW_NAME = "ux-redesign-preview.html"
QUOTE_WINDOW = 3         # lines either side of a cited range in which a code quote may appear
STATES = ("default", "empty", "loading", "error")

NIELSEN = re.compile(r"^Nielsen H(10|[1-9])\b")
WCAG = re.compile(r"^WCAG 2\.2 SC [1-4]\.\d{1,2}\.\d{1,2}\b")
NAMED = re.compile(r"^(comprehension|cognitive-load|slop|flow): \S.{6,}")
VAGUE_FIX = re.compile(r"^\s*(consider|improve|ensure|make (it|this|the)|try to|maybe|review)\b", re.I)
OBVIOUS_TIP = re.compile(r"\b(tooltips?|spacing|padding|margins?|whitespace|alignment|"
                         r"rounded corners|colou?r palette|font size)\b", re.I)
REJECT_KINDS = ("subjective", "false-positive", "defended-trust", "defended-legal",
                "defended-safety", "defended-a11y")
ALLOWED_TAGS = frozenset(
    "a abbr article aside b blockquote br button caption code dd details div dl dt em fieldset "
    "figcaption figure footer h1 h2 h3 h4 h5 h6 header hr i img input label legend li main mark nav ol "
    "optgroup option p pre progress s section select small span strong style sub summary sup table "
    "tbody td textarea tfoot th thead time tr u ul".split())
ALLOWED_ATTRS = frozenset(
    "alt checked class colspan cols dir disabled for height hidden href id lang max maxlength min "
    "name open placeholder readonly required role rows rowspan selected src step style tabindex "
    "title type value width".split())
CSS_BAD = re.compile(r"@import|\\|expression\s*\(|behavior\s*:|url\(\s*(?![\"']?\s*data:image/)", re.I)


class FragmentScan(HTMLParser):
    """Allowlist walk of a preview fragment. Whatever it accepts is also run under the
    page's CSP, so a miss here cannot become script."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.bad, self.text, self.attrs, self._style = [], [], {}, False

    def handle_starttag(self, tag, attrs):
        if tag not in ALLOWED_TAGS:
            self.bad.append(f"tag <{tag}> is not allowed (no script, iframe, svg, link, meta, form, object)")
            return
        self._style = tag == "style"
        for k, v in attrs:
            v = v or ""
            if k.startswith("data-") or k.startswith("aria-"):
                self.attrs.setdefault(k, set()).add(v)
                continue
            if k.startswith("on"):
                self.bad.append(f"attribute {k} is an event handler")
            elif k not in ALLOWED_ATTRS:
                self.bad.append(f"attribute {k} is not allowed")
            elif k == "href" and not (v == "" or v.startswith("#")):
                self.bad.append(f"href {v[:40]!r} must be an in-page #anchor (external URL refused)")
            elif k == "src" and not v.lower().startswith("data:image/"):
                self.bad.append(f"src {v[:40]!r} must be a data:image/ URI (external URL refused)")
            elif k == "style" and CSS_BAD.search(v):
                self.bad.append("style attribute has an @import, a backslash escape, url() or expression")

    def handle_comment(self, data):
        self.bad.append("comments, CDATA and declarations are not allowed")

    handle_decl = handle_pi = unknown_decl = handle_comment

    def handle_data(self, data):
        if "<" in data:
            self.bad.append("a stray < in text (an unterminated tag?)")
        if self._style:
            if CSS_BAD.search(data):
                self.bad.append("<style> has an @import, a backslash escape, external url() or expression")
        elif data.strip():
            self.text.append(data.strip())

    def handle_endtag(self, tag):
        if tag == "style":
            self._style = False



class Problems:
    def __init__(self):
        self.errors, self.warns = [], []

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warns.append(f"{where}: {msg}")


def load(path, p, where=None):
    where = where or path.name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        p.err(where, "missing")
    except (OSError, ValueError) as e:
        p.err(where, f"not valid JSON ({e})")
    return None


def std_of(f):
    s = f.get("standard")
    return s if isinstance(s, str) else ""


def is_str(v, n=1):
    return isinstance(v, str) and len(v.strip()) >= n


def slug_ok(v):
    return isinstance(v, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,47}", v) is not None


# ---------------------------------------------------------------- evidence

def inside(repo, rel):
    """The resolved file under repo, or None: no absolute path, no .., no symlink out, no NUL."""
    if not isinstance(rel, str) or "\x00" in rel:
        return None
    try:
        tgt = (repo / rel).resolve()
    except (OSError, ValueError):
        return None
    return tgt if repo.resolve() in tgt.parents and tgt.is_file() else None


def check_ref(ref, repo, p, where, quote=None):
    """A code ref `path:line` or `path:start-end` must name real lines of a real file."""
    m = re.fullmatch(r"(.+?):(\d+)(?:-(\d+))?", ref or "")
    if not m:
        p.err(where, f"code ref {ref!r} is not path:line or path:start-end")
        return False
    rel, a = m.group(1), int(m.group(2))
    b = int(m.group(3) or a)
    target = inside(repo, rel)
    if target is None:
        p.err(where, f"{rel} does not exist, or resolves outside the repository")
        return False
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    if a < 1 or b < a or b > len(lines):
        p.err(where, f"{rel} has {len(lines)} lines; {a}-{b} is not among them")
        return False
    if quote:
        window = "\n".join(lines[max(0, a - 1 - QUOTE_WINDOW):b + QUOTE_WINDOW])
        if re.sub(r"\s+", " ", quote).strip() not in re.sub(r"\s+", " ", window):
            p.err(where, f"quote not found within {QUOTE_WINDOW} lines of {rel}:{a}")
            return False
    return True


def check_evidence(items, repo, audit_dir, p, where):
    ok_grade = False
    if not isinstance(items, list) or not items:
        p.err(where, "evidence must be a non-empty list")
        return False
    for i, e in enumerate(items):
        w = f"{where}.evidence[{i}]"
        if not isinstance(e, dict):
            p.err(w, "must be an object")
            continue
        kind, ref, grade = e.get("kind"), e.get("ref"), e.get("grade")
        if kind not in ("code", "render", "tool"):
            p.err(w, "kind must be code, render or tool")
        if grade not in ("verified", "inferred"):
            p.err(w, "grade must be verified or inferred")
        if not is_str(ref):
            p.err(w, "ref is required")
            continue
        good = True
        if kind == "code":
            if not is_str(e.get("quote"), 2):
                p.err(w, "code evidence needs a quote copied from the cited lines")
                good = False
            else:
                good = check_ref(ref, repo, p, w, e.get("quote"))
        elif kind == "render":
            tgt = inside(audit_dir, ref)
            if tgt is None:
                p.err(w, f"render evidence {ref!r} is not a file inside the audit folder")
                good = False
            elif tgt.suffix == ".json":
                p.err(w, "render evidence cannot be one of the audit's own JSON files; "
                         "cite a screenshot or DOM dump")
                good = False
        elif kind == "tool":
            if not is_str(e.get("quote")):
                p.err(w, "tool evidence needs the tool's output in quote")
                good = False
            elif grade == "verified":
                tgt = inside(audit_dir, ref)
                text = tgt.read_text(encoding="utf-8", errors="replace") if tgt and tgt.suffix != ".json" else ""
                if re.sub(r"\s+", " ", e["quote"]).strip() not in re.sub(r"\s+", " ", text):
                    p.err(w, "verified tool evidence must cite the saved output file in the audit "
                             "folder (not a .json) and its quote must appear there; otherwise grade it inferred")
                    good = False
        if good and grade == "verified":
            ok_grade = True
    return ok_grade


# ---------------------------------------------------------------- map

def check_map(d, repo, p):
    m = load(d / "map.json", p)
    if m is None:
        return None
    if not isinstance(m, dict) or m.get("schema") != 1:
        p.err("map.json", "schema must be 1")
        return None
    if not is_str(m.get("app")):
        p.err("map.json", "app is required")
    if not (isinstance(m.get("surfaces"), list) and m["surfaces"]
            and all(is_str(s) for s in m["surfaces"])):
        p.err("map.json", "surfaces must list at least one of web, ios, android, cli, desktop, ...")
    ids = set()
    screens = m.get("screens")
    if not isinstance(screens, list) or not screens:
        p.err("map.json", "screens must be a non-empty list")
        screens = []
    for i, s in enumerate(screens):
        w = f"map.json screens[{i}]"
        if not isinstance(s, dict) or not slug_ok(s.get("id")):
            p.err(w, "id must be a lowercase slug")
            continue
        if s["id"] in ids:
            p.err(w, f"duplicate id {s['id']}")
        ids.add(s["id"])
        if not is_str(s.get("name")):
            p.err(w, "name is required")
        if "audited" in s and not isinstance(s["audited"], bool):
            p.err(w, "audited must be true or false")
        if not (is_str(s.get("route")) or is_str(s.get("file"))):
            p.err(w, "a screen needs a route or a file")
        if is_str(s.get("file")) and inside(repo, s["file"]) is None:
            p.err(w, f"file {s['file']} does not exist in the repository")
    shared = m.get("shared", [])
    for i, c in enumerate(shared if isinstance(shared, list) else []):
        w = f"map.json shared[{i}]"
        if not isinstance(c, dict) or not slug_ok(c.get("id")) or not is_str(c.get("file")):
            p.err(w, "needs id and file")
            continue
        if inside(repo, c["file"]) is None:
            p.err(w, f"file {c['file']} does not exist in the repository")
        for u in c.get("used_by", []):
            if u not in ids:
                p.err(w, f"used_by names unknown screen {u}")
    in_flow = set()
    flows = m.get("flows")
    if not isinstance(flows, list) or not flows:
        p.err("map.json", "flows must name at least one user journey")
        flows = []
    for i, f in enumerate(flows):
        w = f"map.json flows[{i}]"
        if not isinstance(f, dict) or not is_str(f.get("name")):
            p.err(w, "needs a name")
            continue
        steps = f.get("steps")
        if not isinstance(steps, list) or not steps:
            p.err(w, "steps must be a non-empty list of screen ids")
            continue
        for s in steps:
            if s not in ids:
                p.err(w, f"step {s!r} is not a screen id")
            in_flow.add(s)
    for orphan in sorted(ids - in_flow):
        p.warn("map.json", f"screen {orphan} is in no flow: unreachable, or a journey is missing")
    m["_ids"] = ids
    return m


def mermaid(m):
    out = ["flowchart LR"]
    for s in m["screens"]:
        out.append(f'    {s["id"].replace("-", "_")}["{" ".join(s["name"].replace(chr(34), "").split())}"]')
    seen = set()
    for f in m["flows"]:
        for a, b in zip(f["steps"], f["steps"][1:]):
            if (a, b) not in seen:
                seen.add((a, b))
                out.append(f'    {a.replace("-", "_")} --> {b.replace("-", "_")}')
    return "\n".join(out)


# ---------------------------------------------------------------- findings

def check_finding(f, lens, m, repo, d, p, where):
    prefix, default_area = LENSES[lens]
    if not isinstance(f, dict):
        p.err(where, "must be an object")
        return
    fid = f.get("id")
    if not (isinstance(fid, str) and re.fullmatch(prefix + r"-\d+", fid)):
        p.err(where, f"id must look like {prefix}-1")
    area = f.get("area", default_area)
    if area not in AREAS:
        p.err(where, f"area must be one of {', '.join(AREAS)}")
    if not (isinstance(f.get("screen"), str) and f["screen"] in m["_ids"]):
        p.err(where, f"screen {f.get('screen')!r} is not in map.json")
    for k in ("title", "component", "problem"):
        if not is_str(f.get(k), 4):
            p.err(where, f"{k} is required")
    sev = f.get("severity")
    if sev not in (1, 2, 3, 4) or isinstance(sev, bool):
        p.err(where, "severity must be 1-4 (Nielsen: 1 cosmetic, 2 minor, 3 major, 4 catastrophe)")
    if f.get("effort") not in EFFORT:
        p.err(where, "effort must be low, medium or high")
    std = f.get("standard")
    std = std if isinstance(std, str) else ""
    if not (NIELSEN.match(std) or WCAG.match(std) or NAMED.match(std)):
        p.err(where, "standard must be 'Nielsen H1'..'H10', 'WCAG 2.2 SC x.y.z', or "
                     "'comprehension|cognitive-load|slop|flow: <named blocker>'")
    sol = f.get("solution", "")
    if not is_str(sol, 20):
        p.err(where, "solution must be a concrete restructuring or a word-for-word copy rewrite")
    elif VAGUE_FIX.match(sol):
        p.err(where, "solution opens with a vague verb (consider/improve/ensure/make it...); "
                     "write the exact layout change or the exact replacement copy")
    verified = check_evidence(f.get("evidence"), repo, d, p, where)
    if sev == 4 and not verified:
        p.err(where, "severity 4 (catastrophe) needs at least one verified evidence item")
    if lens == "friction":
        b, a = f.get("steps_before"), f.get("steps_after")
        if not (isinstance(b, int) and isinstance(a, int) and 0 <= a < b):
            p.err(where, "a friction finding must count steps_before and steps_after "
                         "(integers, after < before) from the flow map")
        if OBVIOUS_TIP.search(f"{f.get('title', '')} {sol}"):
            p.err(where, "obvious tip (tooltips, spacing, padding...) is banned in the friction lens")


def load_findings(d, m, repo, p):
    out, ids = [], set()
    fdir = d / "findings"
    for lens in LENSES:
        path = fdir / f"{lens}.json"
        if not path.is_file():
            p.err(f"findings/{lens}.json", "missing (every lens reports, even with none found)")
            continue
        data = load(path, p, f"findings/{lens}.json")
        if not isinstance(data, dict) or data.get("lens") != lens \
                or not isinstance(data.get("findings"), list):
            if data is not None:
                p.err(f"findings/{lens}.json", f'must be {{"lens": "{lens}", "findings": [...]}}')
            continue
        if not data["findings"] and not is_str(data.get("none_found_reason"), 20):
            p.err(f"findings/{lens}.json", "no findings and no none_found_reason (20+ chars): "
                  "an empty file is indistinguishable from a lens that did not look")
        for i, f in enumerate(data["findings"]):
            w = f"findings/{lens}.json[{i}]"
            before = len(p.errors)
            check_finding(f, lens, m, repo, d, p, w)
            if isinstance(f, dict) and isinstance(f.get("id"), str):
                if f["id"] in ids:
                    p.err(w, f"duplicate id {f['id']}")
                ids.add(f["id"])
            if len(p.errors) == before:   # an invalid finding is reported, never scored or ruled on
                out.append(dict(f, lens=lens, area=f.get("area", LENSES[lens][1])))
    return out


def load_verdicts(d, findings, repo, p):
    data = load(d / "verdicts.json", p)
    if data is None:
        return {}
    items = data.get("verdicts") if isinstance(data, dict) else None
    if not isinstance(items, list):
        p.err("verdicts.json", 'must be {"verdicts": [...]}')
        return {}
    by_id = {f["id"]: f for f in findings}
    out = {}
    for i, v in enumerate(items):
        w = f"verdicts.json[{i}]"
        if not isinstance(v, dict) or not isinstance(v.get("id"), str) or v["id"] not in by_id:
            p.err(w, f"unknown finding id {v.get('id') if isinstance(v, dict) else v!r}")
            continue
        f = by_id[v["id"]]
        if v["id"] in out:
            p.err(w, f"two verdicts for {v['id']}")
            continue
        kind = v.get("verdict")
        if kind not in ("keep", "reject", "downgrade", "merge"):
            p.err(w, "verdict must be keep, reject, downgrade or merge")
            continue
        if not is_str(v.get("reason"), 20):
            p.err(w, "reason must say why, in 20+ characters")
        wcag = WCAG.match(std_of(f)) is not None
        if kind == "downgrade":
            if not (v.get("severity") in (1, 2, 3) and v["severity"] < f["severity"]):
                p.err(w, "downgrade needs a severity lower than the finding's")
            elif wcag:
                check_evidence(v.get("counter_evidence"), repo, d, p, w + ".counter_evidence")
        if kind == "merge":
            tgt = v.get("into")
            if not isinstance(tgt, str) or tgt not in by_id or tgt == v["id"]:
                p.err(w, "merge needs `into` naming a different finding")
        if kind == "reject":
            rk = v.get("kind")
            if rk not in REJECT_KINDS:
                p.err(w, f"reject needs kind, one of {', '.join(REJECT_KINDS)}")
            elif rk == "subjective" and WCAG.match(std_of(f)):
                p.err(w, f"{v['id']} cites {f['standard']}: a WCAG failure is not subjective. "
                         "Reject it only as false-positive, with counter_evidence")
            elif rk == "false-positive" or (wcag and rk != "defended-legal"):
                check_evidence(v.get("counter_evidence"), repo, d, p, w + ".counter_evidence")
        out[v["id"]] = v
    for f in findings:
        if f["id"] not in out:
            p.err("verdicts.json", f"no verdict for {f['id']} (the Defender must rule on every finding)")
    for v in out.values():
        if v.get("verdict") == "merge" and out.get(v.get("into"), {}).get("verdict") in ("reject", "merge"):
            p.err("verdicts.json", f"{v['id']} merges into {v['into']}, which does not survive")
    return out


# ---------------------------------------------------------------- scoring

def resolve(findings, verdicts):
    """-> (surviving primaries, defended, rejected). Merges fold evidence into the target."""
    byid = {f["id"]: dict(f, lenses=[f["lens"]], merged_from=[]) for f in findings}
    defended, rejected = [], []
    for fid, v in verdicts.items():
        f = byid[fid]
        if v["verdict"] == "downgrade":
            f["severity"] = v["severity"]
        elif v["verdict"] == "reject":
            (defended if v["kind"].startswith("defended") else rejected).append(
                dict(f, reason=v["reason"], reject_kind=v["kind"]))
    gone = {x["id"] for x in defended + rejected}
    for fid, v in verdicts.items():
        if v["verdict"] == "merge":
            t, f = byid[v["into"]], byid[fid]
            t["lenses"] = sorted(set(t["lenses"]) | set(f["lenses"]))
            t["evidence"] = t["evidence"] + f["evidence"]
            t["severity"] = max(t["severity"], f["severity"])
            t["merged_from"].append(fid)
            gone.add(fid)
    live = {}
    for fid, f in byid.items():
        if fid in gone:
            continue
        key = (f["screen"], f["evidence"][0]["ref"], f["area"])
        if key in live:   # same screen, same first evidence, same area: one problem found twice
            t = live[key]
            t["lenses"] = sorted(set(t["lenses"]) | set(f["lenses"]))
            t["severity"] = max(t["severity"], f["severity"])
            t["merged_from"].append(fid)
        else:
            live[key] = f
    ranked = sorted(live.values(), key=lambda f: (-f["severity"], EFFORT[f["effort"]], f["id"]))
    for n, f in enumerate(ranked, 1):
        f["fix"] = f"F{n}"
    return ranked, defended, rejected


def scorecard(ranked, screens_total, screens_audited):
    cov = screens_audited / screens_total if screens_total else 0.0
    areas = {}
    for a in AREAS:
        fs = [f for f in ranked if f["area"] == a]
        pts = sum(WEIGHT[f["severity"]] for f in fs)
        score = 10.0 / (1.0 + (pts / max(screens_audited, 1)) / HALF_DENSITY)
        if any(f["severity"] == 4 for f in fs):
            score = min(score, CATASTROPHE_CAP)
        ver = sum(1 for f in fs if any(e["grade"] == "verified" for e in f["evidence"]))
        areas[a] = {"score": round(score, 1), "findings": len(fs), "points": pts,
                    "by_severity": {str(s): sum(1 for f in fs if f["severity"] == s) for s in (4, 3, 2, 1)},
                    "verified_share": round(ver / len(fs), 2) if fs else None}
    vals = [v["score"] for v in areas.values()]
    return {"areas": areas, "overall": round(sum(vals) / len(vals), 1),
            "coverage": round(cov, 2), "provisional": cov < PROVISIONAL_BELOW}


def render_report(m, card, ranked, defended, rejected):
    a = card["areas"]
    worst = min(AREAS, key=lambda k: a[k]["score"])
    sev = {s: sum(1 for f in ranked if f["severity"] == s) for s in (4, 3, 2, 1)}
    L = [f"# UX audit: {m['app']}", "",
         f"**Health {card['overall']}/10** (weakest: {worst} at {a[worst]['score']}). "
         f"{len(ranked)} fixes survived the Defender: {sev[4]} catastrophe, {sev[3]} major, "
         f"{sev[2]} minor, {sev[1]} cosmetic. "
         f"Coverage {int(card['coverage'] * 100)}% of mapped screens"
         + (" (provisional: under 80%, widen the audit before trusting the numbers)" if card["provisional"] else "") + ".", ""]
    if ranked:
        L.append("Top fixes: " + "; ".join(f"**{f['fix']}** {f['title']}" for f in ranked[:3]) + ".")
        L.append("")
    L += ["## Scorecard", "", "| area | score | S4 | S3 | S2 | S1 | verified |", "|---|--:|--:|--:|--:|--:|--:|"]
    for k in AREAS:
        v = a[k]
        vs = "n/a" if v["verified_share"] is None else f"{int(v['verified_share'] * 100)}%"
        L.append(f"| {k} | {v['score']} | " + " | ".join(str(v["by_severity"][s]) for s in "4321") + f" | {vs} |")
    L += ["", f"Score = 10 / (1 + points per audited screen / {HALF_DENSITY}); points S1 {WEIGHT[1]}, S2 {WEIGHT[2]}, "
          f"S3 {WEIGHT[3]}, S4 {WEIGHT[4]}; an area with a severity-4 finding is capped at {CATASTROPHE_CAP}.", "",
          "## Ranked actions", "", "Severity is Nielsen's 0-4 scale (4 catastrophe, 3 major, 2 minor, 1 cosmetic); "
          "highest severity and lowest effort first.", ""]
    for f in ranked:
        refs = ", ".join(e["ref"] for e in f["evidence"][:3])
        L += [f"### {f['fix']} · Severity {f['severity']} · Effort {f['effort'].capitalize()}: {f['title']}", "",
              f"- **Issue and location:** {f['problem']} Screen `{f['screen']}`, component `{f['component']}`, `{refs}`.",
              f"- **Standard violated:** {f['standard']}.",
              f"- **Concrete solution:** {f['solution']}"]
        if f["lens"] == "friction" or "steps_before" in f:
            L.append(f"- **Steps:** {f.get('steps_before')} → {f.get('steps_after')}.")
        L.append(f"- Found by {', '.join(f['lenses'])}" + (f"; merged {', '.join(f['merged_from'])}" if f["merged_from"] else "")
                 + f"; source ids {f['id']}.")
        L.append("")
    L += ["## Defended elements (kept on purpose)", ""]
    L += [f"- **{f['title']}** (`{f['screen']}`): {f['reason']}" for f in defended] or ["None."]
    L += ["", "## Rejected findings", ""]
    L += [f"- {f['id']} {f['title']}: {f['reject_kind']}. {f['reason']}" for f in rejected] or ["None."]
    L += ["", "## Not exercised", "",
          "- Scores come from the findings that were reported; a lens that did not look, or screens outside the "
          "audited set, are not in them.",
          "- `verified` evidence means the cited file and lines exist and match the quote, or the saved output of a tool contains it; "
          "it does not mean the screen was rendered on a device."]
    body = "\n".join(L)
    if body.count("\n") > 150:
        heads = re.findall(r"^## (.+)$", body, re.M)
        toc = ["## Contents", "", "| section | answers |", "|---|---|"]
        ans = {"Scorecard": "how healthy is each area", "Ranked actions": "what to fix first and how",
               "Defended elements (kept on purpose)": "what looks removable but must stay",
               "Rejected findings": "what the Defender threw out and why", "Not exercised": "what this does not prove"}
        toc += [f"| [{h}](#{re.sub(r'[^a-z0-9 -]', '', h.lower()).replace(' ', '-')}) | {ans.get(h, '')} |" for h in heads]
        i = body.index("## Scorecard")
        body = body[:i] + "\n".join(toc) + "\n\n" + body[i:]
    return body + "\n"


# ---------------------------------------------------------------- preview

def check_fragment(h, where, screen_ids, p):
    """-> (data-attribute values by name, visible text strings)."""
    if not is_str(h, 10):
        p.err(where, "html fragment is empty")
        return {}, []
    scan = FragmentScan()
    if re.search(r"<[^>]*\Z", h):
        p.err(where, "fragment ends inside a tag (the page would close it differently)")
    try:
        scan.feed(h)
        scan.close()
    except Exception as e:   # fail-open here would let unparsed markup through; refuse instead
        p.err(where, f"fragment does not parse ({e})")
        return {}, []
    if re.search(r"<[!?]", h):
        scan.bad.append("comments, CDATA and declarations are not allowed")
    for b in dict.fromkeys(scan.bad):
        p.err(where, b)
    a = scan.attrs
    got = {"tab": a.get("data-tab", set()), "panel": a.get("data-tab-panel", set()),
           "open": a.get("data-drawer-open", set()), "drawer": a.get("data-drawer", set()),
           "goto": a.get("data-goto", set()), "pin": a.get("data-pin", set())}
    if got["tab"] != got["panel"]:
        p.err(where, "every data-tab needs a data-tab-panel and the reverse")
    if got["open"] - got["drawer"]:
        p.err(where, f"data-drawer-open without a drawer: {sorted(got['open'] - got['drawer'])}")
    for g in got["goto"] - screen_ids:
        p.err(where, f"data-goto={g!r} is not a screen id in preview.json")
    return got, scan.text


def check_preview(d, repo, p, report):
    data = load(d / "preview.json", p)
    if data is None:
        return None
    if not isinstance(data, dict) or data.get("schema") != 1 or not is_str(data.get("title")):
        p.err("preview.json", "needs schema 1 and a title")
        return None
    screens = data.get("screens")
    if not isinstance(screens, list) or not 1 <= len(screens) <= MAX_PREVIEW_SCREENS:
        p.err("preview.json", f"screens must hold 1 to {MAX_PREVIEW_SCREENS} entries: the top fixes only")
        return None
    if len(screens) < 3:
        p.warn("preview.json", "fewer than 3 screens: confirm nothing else deserves a redesign")
    ids = {s.get("id") for s in screens if isinstance(s, dict)}
    if len(ids) != sum(1 for s in screens if isinstance(s, dict)):
        p.err("preview.json", "two screens share an id; ids must be unique")
    fixes = set(report["fixes"]) if report else None
    if fixes is None:
        p.warn("preview.json", "no report.json yet: fix_ids are not cross-checked (run `score` first)")
    for i, s in enumerate(screens):
        w = f"preview.json screens[{i}]"
        if not isinstance(s, dict) or not slug_ok(s.get("id")) or not is_str(s.get("title")):
            p.err(w, "needs a slug id and a title")
            continue
        if inside(repo, s.get("before_source")) is None:
            p.err(w, "before_source must be the real file the Before was rebuilt from")
        fx = s.get("fix_ids")
        if not (isinstance(fx, list) and fx and all(isinstance(x, str) for x in fx)):
            p.err(w, "fix_ids must list the numbered fixes (F1, F2...) this screen demonstrates")
        elif fixes is not None:
            for x in fx:
                if x not in fixes:
                    p.err(w, f"{x} is not a fix in report.json")
        got_b, before_text = check_fragment(s.get("before_html"), w + ".before_html", ids, p)
        src = inside(repo, s.get("before_source"))
        if src and before_text and not any(
                x in src.read_text(encoding="utf-8", errors="replace") for x in before_text if len(x) >= 3):
            p.warn(w, "no visible text of before_html appears in before_source: rebuilt from the real screen? "
                      "(strings that live in a translation file are fine)")
        after = s.get("after") if isinstance(s.get("after"), dict) else {}
        got_a = {}
        for st in STATES:
            g, _ = check_fragment(after.get(st), f"{w}.after.{st}", ids, p)
            if st == "default":
                got_a = g
        if not (got_a.get("tab") or got_a.get("drawer")):
            p.warn(w, "After default has no tab or drawer: progressive disclosure is not demonstrated")
        for j, pin in enumerate(s.get("pins", [])):
            pw = f"{w}.pins[{j}]"
            if not (isinstance(pin, dict) and pin.get("side") in ("before", "after") and is_str(pin.get("note"), 10)
                    and is_str(pin.get("target"))):
                p.err(pw, "pin needs side before|after, target (a data-pin name) and a note")
            elif pin["target"] not in (got_b if pin["side"] == "before" else got_a).get("pin", set()):
                p.err(pw, f"no data-pin={pin['target']!r} in the {pin['side']} fragment")
    return data


def js_json(obj):
    return (json.dumps(obj, ensure_ascii=False).replace("&", "\\u0026").replace("<", "\\u003c")
            .replace(">", "\\u003e").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def build_preview(data, report):
    shell = (pathlib.Path(__file__).resolve().parent / "data" / "ux_preview_shell.html").read_text(encoding="utf-8")
    payload = {"title": data["title"], "screens": data["screens"],
               "allow": {"tags": sorted(ALLOWED_TAGS), "attrs": sorted(ALLOWED_ATTRS)},
               "fixes": {k: {"title": v} for k, v in (report or {}).get("fixes", {}).items()}}
    code = re.search(r"<script>(.*?)</script>", shell, re.S).group(1)
    csp = ("default-src 'none'; script-src 'sha256-%s'; style-src 'unsafe-inline'; img-src data:; "
           "base-uri 'none'; form-action 'none'" % base64.b64encode(hashlib.sha256(code.encode("utf-8")).digest()).decode())
    vals = {"CSP": csp, "DATA": js_json(payload), "TITLE": html.escape(data["title"], quote=True)}
    return re.sub(r"__(CSP|DATA|TITLE)__", lambda m: vals[m.group(1)], shell)


# ---------------------------------------------------------------- commands

def context(args):
    repo, in_git = _paths.git_root()
    if args.repo:
        repo = pathlib.Path(args.repo).resolve()
    elif not in_git:
        print("ux_audit: not inside a git repository; pass --repo", file=sys.stderr)
        sys.exit(2)
    return repo


def audit_dir(args):
    d = pathlib.Path(os.path.abspath(args.dir))
    if not d.is_dir():
        print(f"ux_audit: {d} is not a directory (run `ux_audit new <slug>`)", file=sys.stderr)
        sys.exit(2)
    return d


def finish(p):
    for w in p.warns:
        print(f"warn  {w}")
    for e in p.errors:
        print(f"error {e}")
    return 1 if p.errors else 0


def cmd_new(args):
    if not slug_ok(args.slug):
        print("ux_audit: slug must be lowercase letters, digits and dashes", file=sys.stderr)
        return 2
    repo, in_git = _paths.git_root()
    if require_git_root(in_git, "ux_audit", repo):
        return 2
    root, _src = _paths.resolve(repo)
    d = root / "ux-audits" / args.slug
    if d.exists():
        print(f"ux_audit: {_paths.show(d, repo)} already exists; pick another slug or delete it first", file=sys.stderr)
        return 2
    skeleton = {"schema": 1, "app": "", "surfaces": ["web"], "screens": [], "shared": [], "flows": []}
    _paths.safe_write_text(d / "map.json", json.dumps(skeleton, indent=2) + "\n", repo, "ux_audit new")
    for lens in LENSES:
        body = json.dumps({"lens": lens, "findings": []}, indent=2) + "\n"
        _paths.safe_write_text(d / "findings" / f"{lens}.json", body, repo, "ux_audit new")
    _paths.safe_write_text(d / "verdicts.json", '{"verdicts": []}\n', repo, "ux_audit new")
    print(_paths.show(d, repo))
    return 0


def cmd_map(args):
    p = Problems()
    m = check_map(audit_dir(args), context(args), p)
    if m and not p.errors and args.mermaid:
        print(mermaid(m))
    return finish(p)


def run_all(args):
    d, repo, p = audit_dir(args), context(args), Problems()
    m = check_map(d, repo, p)
    if not m:
        return d, repo, p, None, None, None
    findings = load_findings(d, m, repo, p)
    verdicts = load_verdicts(d, findings, repo, p) if (d / "verdicts.json").exists() or findings else {}
    return d, repo, p, m, findings, verdicts


def cmd_check(args):
    d, repo, p, m, findings, verdicts = run_all(args)
    if m and (d / "preview.json").exists():
        rep = None
        if (d / "report.json").exists():
            rep = load(d / "report.json", p)
        check_preview(d, repo, p, rep)
    return finish(p)


def cmd_score(args):
    d, repo, p, m, findings, verdicts = run_all(args)
    if p.errors or not m:
        return finish(p)
    ranked, defended, rejected = resolve(findings, verdicts)
    screens = m["screens"]
    audited = sum(1 for s in screens if s.get("audited", True) is True)
    card = scorecard(ranked, len(screens), audited)
    report = {"schema": 1, "app": m["app"], "scorecard": card,
              "fixes": {f["fix"]: f["title"] for f in ranked},
              "ranked": [{k: f[k] for k in ("fix", "id", "title", "screen", "component", "severity", "effort",
                                            "standard", "area", "lenses", "merged_from")} for f in ranked],
              "defended": [f["id"] for f in defended], "rejected": [f["id"] for f in rejected]}
    _paths.safe_write_text(d / "report.json", json.dumps(report, indent=2, sort_keys=True) + "\n", repo, "ux_audit score")
    _paths.safe_write_text(d / "report.md", render_report(m, card, ranked, defended, rejected), repo, "ux_audit score")
    print(f"health {card['overall']}/10  coverage {int(card['coverage'] * 100)}%"
          + ("  PROVISIONAL" if card["provisional"] else ""))
    for k in AREAS:
        print(f"  {k:<14}{card['areas'][k]['score']:>5}   {card['areas'][k]['findings']} findings")
    print(f"{len(ranked)} ranked fixes; {len(defended)} defended; {len(rejected)} rejected -> report.md")
    rc = finish(p)
    if args.fail_under is not None:
        low = [k for k in AREAS if card["areas"][k]["score"] < args.fail_under]
        if low:
            print(f"error areas under {args.fail_under}: {', '.join(low)}")
            return 1
    return rc


def cmd_preview(args):
    d, repo, p = audit_dir(args), context(args), Problems()
    rep = load(d / "report.json", p) if (d / "report.json").exists() else None
    data = check_preview(d, repo, p, rep)
    if p.errors or data is None:
        return finish(p) or 1
    default = d / PREVIEW_NAME
    out = pathlib.Path(os.path.abspath(args.out)) if args.out else default
    real = out.resolve()
    if out.is_symlink() or real.suffix != ".html" or (real.exists() and out != default):
        print(f"ux_audit: --out must be a new .html file; only the default {PREVIEW_NAME} in the audit "
              f"folder is overwritten when it exists. Refusing {out}", file=sys.stderr)
        return 2
    _paths.safe_write_text(out, build_preview(data, rep), repo, "ux_audit preview")
    rc = finish(p)
    print(f"wrote {_paths.show(out, repo)}  (open it in a browser; no server or network needed)")
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="scaffold a new UX audit workspace")
    n.add_argument("slug")
    sub_help = {
        "map": "validate map.json (and optionally render Mermaid flow)",
        "check": "validate map, findings, verdicts and preview inputs",
        "score": "resolve verdicts, compute scorecard and write report.md",
        "preview": "build standalone before/after HTML preview page",
    }
    for name in ("map", "check", "score", "preview"):
        s = sub.add_parser(name, help=sub_help[name])
        s.add_argument("dir")
        s.add_argument("--repo", help="repository the evidence paths are relative to (default: the git root)")
        if name == "map":
            s.add_argument("--mermaid", action="store_true")
        if name == "score":
            s.add_argument("--fail-under", type=float, dest="fail_under")
        if name == "preview":
            s.add_argument("--out")
    args = ap.parse_args()
    sys.exit({"new": cmd_new, "map": cmd_map, "check": cmd_check, "score": cmd_score,
              "preview": cmd_preview}[args.cmd](args))


if __name__ == "__main__":
    main()
