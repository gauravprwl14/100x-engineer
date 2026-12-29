#!/usr/bin/env python3
"""Render, store, and index thread/session settle digests (3-part summary + SVG mind map).

Every settled T3 Code thread or closed CLI session writes one record into the 100x
sessions store (~/.config/100x/sessions, or HUNDREDX_SESSIONS_DIR / --store):

    <store>/<YYYY-MM-DD>/<slug>.json       validated digest + session metadata
    <store>/<YYYY-MM-DD>/<slug>.md         QMD-searchable summary + Mermaid mind map
    <store>/<YYYY-MM-DD>/<slug>.card.html  T3 html_render card (no outer background/border)
    <store>/<YYYY-MM-DD>/<slug>.html       standalone dark/light browser page
    <store>/seen.json                      dedupe ledger for threadId/settledAt/sessionId
    <store>/INDEX.md                       Markdown catalogue of all settled sessions
    <store>/index.html                     browsable HTML dashboard of settled sessions

Subcommands:
    100x session_digest schema
    100x session_digest render [--input FILE|-] [--thread-id ID] [--settled-at ISO] ...
    100x session_digest seen --key KEY [--mark]
    100x session_digest list [--limit N] [--json]

Exit codes: 0 ok; 1 unseen key (for `seen --key`); 2 invalid input or usage error.
Python 3.9+ stdlib only.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from _paths import user_path

STORE_ENV = "HUNDREDX_SESSIONS_DIR"
THREAD_ENV = "T3CODE_THREAD_ID"
CLAUDE_SESSION_ENV = "CLAUDE_CODE_SESSION_ID"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")
MAX_TITLE_CHARS = 120
MAX_ISSUE_CHARS = 500
MAX_BULLET_CHARS = 320
MAX_DONE_ITEMS = 6
MAX_EXPECT_ITEMS = 4
MIN_BRANCHES = 2
MAX_BRANCHES = 4
MAX_BRANCH_ITEMS = 4
MAX_NODE_LABEL_CHARS = 34
SVG_WIDTH = 696
SVG_HEIGHT = 276
CENTER_X = 348
CENTER_Y = 138
ROOT_BOX_W = 132
ROOT_BOX_H = 48
BRANCH_BOX_W = 104
BRANCH_BOX_H = 32
LEAF_BOX_W = 106
LEAF_BOX_H = 26
BRANCH_COLORS = (
    "var(--chart-1, #818cf8)",
    "var(--chart-2, #10b981)",
    "var(--chart-4, #f59e0b)",
    "var(--chart-3, #38bdf8)",
)

DIGEST_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "issue", "done", "expect", "mindmap"],
    "properties": {
        "title": {"type": "string", "minLength": 3, "maxLength": MAX_TITLE_CHARS},
        "issue": {"type": "string", "minLength": 5, "maxLength": MAX_ISSUE_CHARS},
        "done": {
            "type": "array",
            "minItems": 1,
            "maxItems": MAX_DONE_ITEMS,
            "items": {"type": "string", "minLength": 3, "maxLength": MAX_BULLET_CHARS},
        },
        "expect": {
            "type": "array",
            "minItems": 1,
            "maxItems": MAX_EXPECT_ITEMS,
            "items": {"type": "string", "minLength": 3, "maxLength": MAX_BULLET_CHARS},
        },
        "mindmap": {
            "type": "object",
            "additionalProperties": False,
            "required": ["root", "branches"],
            "properties": {
                "root": {"type": "string", "minLength": 2, "maxLength": MAX_NODE_LABEL_CHARS},
                "branches": {
                    "type": "array",
                    "minItems": MIN_BRANCHES,
                    "maxItems": MAX_BRANCHES,
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["label", "items"],
                        "properties": {
                            "label": {
                                "type": "string",
                                "minLength": 2,
                                "maxLength": MAX_NODE_LABEL_CHARS,
                            },
                            "items": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": MAX_BRANCH_ITEMS,
                                "items": {
                                    "type": "string",
                                    "minLength": 2,
                                    "maxLength": MAX_NODE_LABEL_CHARS,
                                },
                            },
                        },
                    },
                },
            },
        },
    },
}

CARD_CSS = """  *, *::before, *::after { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif);
    color: var(--foreground, #e5e7eb);
  }
  .wrap { display: flex; flex-direction: column; gap: 12px; width: 100%; }
  .meta-bar {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 8px; padding: 10px 14px;
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px); font-size: 12px;
  }
  .badge-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .pill {
    display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px;
    border-radius: 999px; font-size: 11px; font-weight: 600;
    border: 1px solid var(--border, rgba(255,255,255,0.12));
    background: var(--secondary, rgba(255,255,255,0.06));
    color: var(--foreground, #e5e7eb);
  }
  .pill-settled {
    background: var(--accent-surface, rgba(99,102,241,0.16));
    color: var(--accent, #818cf8); border-color: var(--accent, #818cf8);
  }
  h1.pill-title { margin: 0; line-height: inherit; }
  .card-title { margin: 0; font-size: inherit; line-height: inherit; }
  .meta-sub { color: var(--muted-foreground, #9ca3af); font-family: var(--font-mono, monospace); font-size: 11px; }
  .grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
  @media (max-width: 580px) { .grid { grid-template-columns: 1fr; } }
  .card {
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px); padding: 16px;
    display: flex; flex-direction: column; gap: 8px;
  }
  .card-kicker {
    margin: 0; display: flex; align-items: center; gap: 6px; font-size: 11px;
    font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em;
  }
  .dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
  .k-issue { color: var(--warning, #f59e0b); } .d-issue { background: var(--warning, #f59e0b); }
  .k-done { color: var(--success, #10b981); } .d-done { background: var(--success, #10b981); }
  .k-expect { color: var(--info, #38bdf8); } .d-expect { background: var(--info, #38bdf8); }
  .card p, .card li { margin: 0; font-size: 12.5px; line-height: 1.48; color: var(--foreground, #e5e7eb); }
  .card ul { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 5px; }
  .map-box {
    background: var(--card, rgba(255,255,255,0.04));
    border: 1px solid var(--border, rgba(255,255,255,0.1));
    border-radius: var(--radius, 10px); padding: 16px;
    display: flex; flex-direction: column; gap: 10px;
  }
  .map-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .map-title { margin: 0; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted-foreground, #9ca3af); }
  .map-svg-wrap { width: 100%; overflow-x: auto; }
  svg.mindmap { width: 100%; min-width: 540px; height: 276px; display: block; }
  .edge { fill: none; stroke-width: 1.75; opacity: 0.75; }
  .node-rect { rx: 8; ry: 8; stroke-width: 1.25; }
  .node-root { fill: var(--accent-surface, rgba(99,102,241,0.18)); stroke: var(--accent, #818cf8); stroke-width: 1.75; }
  .node-branch { fill: var(--secondary, rgba(255,255,255,0.06)); }
  .node-leaf { fill: var(--background, rgba(0,0,0,0.2)); stroke: var(--border, rgba(255,255,255,0.14)); }
  .txt-root { font-size: 12px; font-weight: 700; fill: var(--foreground, #f9fafb); text-anchor: middle; dominant-baseline: middle; }
  .txt-branch { font-size: 11px; font-weight: 700; fill: var(--foreground, #f3f4f6); text-anchor: middle; dominant-baseline: middle; }
  .txt-leaf { font-size: 10.5px; fill: var(--foreground, #d1d5db); text-anchor: middle; dominant-baseline: middle; }"""

STANDALONE_THEME = """  :root {
    --background: #0b0d12; --foreground: #e5e7eb; --muted-foreground: #9ca3af;
    --card: #131722; --secondary: #1b2030; --border: rgba(255,255,255,0.11);
    --accent: #818cf8; --accent-surface: rgba(129,140,248,0.16);
    --warning: #f59e0b; --success: #10b981; --info: #38bdf8;
    --chart-1: #818cf8; --chart-2: #10b981; --chart-3: #38bdf8; --chart-4: #f59e0b;
    --radius: 10px;
  }
  @media (prefers-color-scheme: light) {
    :root {
      --background: #f8fafc; --foreground: #0f172a; --muted-foreground: #64748b;
      --card: #ffffff; --secondary: #f1f5f9; --border: rgba(15,23,42,0.12);
      --accent: #4f46e5; --accent-surface: rgba(79,70,229,0.1);
      --warning: #d97706; --success: #059669; --info: #0284c7;
      --chart-1: #4f46e5; --chart-2: #059669; --chart-3: #0284c7; --chart-4: #d97706;
    }
  }
  body { background: var(--background); padding: 24px 16px; }
  .page-shell { max-width: 780px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }
  .back-link { color: var(--accent); text-decoration: none; font-size: 12.5px; font-weight: 600; border-radius: 4px; }
  .back-link:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }"""


def fail_usage(message: str) -> None:
    print(f"session_digest: {message}", file=sys.stderr)
    sys.exit(2)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def today_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def resolve_store(override: str | None) -> Path:
    if override:
        return Path(os.path.abspath(os.path.expanduser(override)))
    return user_path("sessions", env=STORE_ENV)


def atomic_write(target: Path, content: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temp_file = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    temp_file.write_text(content, encoding="utf-8")
    os.replace(temp_file, target)


def require_string(value: object, field: str, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        fail_usage(f"'{field}' must be a non-empty string")
    cleaned = " ".join(value.strip().split())
    if len(cleaned) > limit:
        return cleaned[: limit - 1].rstrip() + "…"
    return cleaned


def require_string_list(value: object, field: str, max_items: int, max_chars: int) -> list[str]:
    if not isinstance(value, list) or not (1 <= len(value) <= max_items):
        fail_usage(f"'{field}' must be a list of 1..{max_items} strings")
    return [require_string(item, f"{field}[]", max_chars) for item in value]


def validate_mindmap(raw: object) -> dict:
    if not isinstance(raw, dict):
        fail_usage("'mindmap' must be an object")
    root_label = require_string(raw.get("root"), "mindmap.root", MAX_NODE_LABEL_CHARS)
    branches_raw = raw.get("branches")
    if not isinstance(branches_raw, list) or not (MIN_BRANCHES <= len(branches_raw) <= MAX_BRANCHES):
        fail_usage(f"'mindmap.branches' must have {MIN_BRANCHES}..{MAX_BRANCHES} branches")
    branches = []
    for idx, entry in enumerate(branches_raw):
        if not isinstance(entry, dict):
            fail_usage(f"'mindmap.branches[{idx}]' must be an object")
        label = require_string(entry.get("label"), f"mindmap.branches[{idx}].label", MAX_NODE_LABEL_CHARS)
        items = require_string_list(
            entry.get("items"), f"mindmap.branches[{idx}].items", MAX_BRANCH_ITEMS, MAX_NODE_LABEL_CHARS
        )
        branches.append({"label": label, "items": items})
    return {"root": root_label, "branches": branches}


def validate_payload(payload: object) -> dict:
    if not isinstance(payload, dict):
        fail_usage("input payload must be a JSON object")
    return {
        "title": require_string(payload.get("title"), "title", MAX_TITLE_CHARS),
        "issue": require_string(payload.get("issue"), "issue", MAX_ISSUE_CHARS),
        "done": require_string_list(payload.get("done"), "done", MAX_DONE_ITEMS, MAX_BULLET_CHARS),
        "expect": require_string_list(payload.get("expect"), "expect", MAX_EXPECT_ITEMS, MAX_BULLET_CHARS),
        "mindmap": validate_mindmap(payload.get("mindmap")),
    }


def make_slug(title: str, identifier: str) -> str:
    stem = SLUG_CLEAN_RE.sub("-", title.lower()).strip("-")[:48].strip("-") or "session"
    suffix = SLUG_CLEAN_RE.sub("", identifier.lower())[-8:] if identifier else ""
    return f"{stem}-{suffix}" if suffix else stem


def clip_svg_label(label: str, limit: int = 18) -> str:
    return label if len(label) <= limit else label[: limit - 1].rstrip() + "…"


def quadrant_positions(
    branch_index: int, item_count: int, branch_count: int = 4
) -> tuple[bool, int, list[int]]:
    is_left = branch_index in (0, 2)
    if branch_count == 2:
        band_center = CENTER_Y
    else:
        is_top = branch_index in (0, 1)
        band_center = 68 if is_top else 208
    step = 30
    start_y = band_center - int((item_count - 1) * step / 2)
    leaf_ys = [max(22, min(SVG_HEIGHT - 22, start_y + idx * step)) for idx in range(item_count)]
    return is_left, band_center, leaf_ys


def render_branch_svg(branch: dict, index: int, branch_count: int = 4) -> tuple[list[str], list[str]]:
    color = BRANCH_COLORS[index % len(BRANCH_COLORS)]
    items = branch["items"]
    is_left, branch_y, leaf_ys = quadrant_positions(index, len(items), branch_count)
    root_edge_x = CENTER_X - (ROOT_BOX_W // 2) if is_left else CENTER_X + (ROOT_BOX_W // 2)
    if branch_count == 2:
        root_edge_y = CENTER_Y
    else:
        root_edge_y = CENTER_Y - 12 if index in (0, 1) else CENTER_Y + 12
    branch_x = 128 if is_left else SVG_WIDTH - 128 - BRANCH_BOX_W
    branch_in_x = branch_x + BRANCH_BOX_W if is_left else branch_x
    branch_out_x = branch_x if is_left else branch_x + BRANCH_BOX_W
    ctrl_x = (root_edge_x + branch_in_x) // 2
    edges = [
        f'<path class="edge" stroke="{color}" d="M {root_edge_x} {root_edge_y} '
        f'C {ctrl_x} {root_edge_y}, {ctrl_x} {branch_y}, {branch_in_x} {branch_y}" />'
    ]
    branch_full = html.escape(branch["label"])
    branch_short = html.escape(clip_svg_label(branch["label"], 16))
    nodes = [
        f'<g class="node-group"><title>{branch_full}</title>'
        f'<rect class="node-rect node-branch" stroke="{color}" x="{branch_x}" '
        f'y="{branch_y - BRANCH_BOX_H // 2}" width="{BRANCH_BOX_W}" height="{BRANCH_BOX_H}" />'
        f'<text class="txt-branch" x="{branch_x + BRANCH_BOX_W // 2}" y="{branch_y}">'
        f'{branch_short}</text></g>',
    ]
    leaf_x = 4 if is_left else SVG_WIDTH - 4 - LEAF_BOX_W
    leaf_in_x = leaf_x + LEAF_BOX_W if is_left else leaf_x
    leaf_ctrl = (branch_out_x + leaf_in_x) // 2
    for leaf_text, leaf_y in zip(items, leaf_ys):
        edges.append(
            f'<path class="edge" stroke="{color}" d="M {branch_out_x} {branch_y} '
            f'C {leaf_ctrl} {branch_y}, {leaf_ctrl} {leaf_y}, {leaf_in_x} {leaf_y}" />'
        )
        leaf_full = html.escape(leaf_text)
        leaf_short = html.escape(clip_svg_label(leaf_text, 17))
        nodes.append(
            f'<g class="node-group"><title>{leaf_full}</title>'
            f'<rect class="node-rect node-leaf" x="{leaf_x}" y="{leaf_y - LEAF_BOX_H // 2}" '
            f'width="{LEAF_BOX_W}" height="{LEAF_BOX_H}" />'
            f'<text class="txt-leaf" x="{leaf_x + LEAF_BOX_W // 2}" y="{leaf_y}">'
            f"{leaf_short}</text></g>"
        )
    return edges, nodes


def render_mindmap_svg(mindmap: dict) -> str:
    all_edges: list[str] = []
    all_nodes: list[str] = []
    branches = mindmap["branches"]
    branch_count = len(branches)
    for idx, branch in enumerate(branches):
        edges, nodes = render_branch_svg(branch, idx, branch_count)
        all_edges.extend(edges)
        all_nodes.extend(nodes)
    root_x = CENTER_X - (ROOT_BOX_W // 2)
    root_y = CENTER_Y - (ROOT_BOX_H // 2)
    root_full = html.escape(mindmap["root"])
    root_label = html.escape(clip_svg_label(mindmap["root"], 18))
    root_svg = [
        f'<g class="node-group"><title>{root_full}</title>'
        f'<rect class="node-rect node-root" x="{root_x}" y="{root_y}" width="{ROOT_BOX_W}" height="{ROOT_BOX_H}" />'
        f'<text class="txt-root" x="{CENTER_X}" y="{CENTER_Y}">{root_label}</text></g>',
    ]
    body = "\n        ".join(all_edges + root_svg + all_nodes)
    return (
        f'<svg class="mindmap" viewBox="0 0 {SVG_WIDTH} {SVG_HEIGHT}" role="img" '
        f'aria-label="Session mind map: {root_full}">\n        {body}\n      </svg>'
    )


def render_card_body(record: dict) -> str:
    digest = record["digest"]
    meta = record["meta"]
    done_items = "\n        ".join(f"<li>{html.escape(item)}</li>" for item in digest["done"])
    expect_items = "\n        ".join(f"<li>{html.escape(item)}</li>" for item in digest["expect"])
    branches = digest["mindmap"]["branches"]
    leaf_total = sum(len(b["items"]) for b in branches)
    project_badge = (
        f'<span class="pill">{html.escape(meta["project"])}</span>' if meta.get("project") else ""
    )
    sub_label = html.escape(f'{meta["date"]} · {meta["trigger"]}')
    svg = render_mindmap_svg(digest["mindmap"])
    return f"""<div class="wrap">
  <div class="meta-bar">
    <div class="badge-row">
      <span class="pill pill-settled">Settled Digest</span>
      {project_badge}
      <h1 class="pill pill-title">{html.escape(digest["title"])}</h1>
    </div>
    <span class="meta-sub">{sub_label}</span>
  </div>
  <div class="grid">
    <div class="card">
      <h2 class="card-kicker k-issue"><span class="dot d-issue"></span>1. Issue / Goal</h2>
      <p>{html.escape(digest["issue"])}</p>
    </div>
    <div class="card">
      <h2 class="card-kicker k-done"><span class="dot d-done"></span>2. What Was Done</h2>
      <ul>
        {done_items}
      </ul>
    </div>
    <div class="card">
      <h2 class="card-kicker k-expect"><span class="dot d-expect"></span>3. What to Expect</h2>
      <ul>
        {expect_items}
      </ul>
    </div>
  </div>
  <div class="map-box">
    <div class="map-head">
      <h2 class="map-title">Thread Mind Map</h2>
      <span class="meta-sub">{len(branches)} branches · {leaf_total} items</span>
    </div>
    <div class="map-svg-wrap">
      {svg}
    </div>
  </div>
</div>"""


def render_card_html(record: dict) -> str:
    title = html.escape(record["digest"]["title"])
    body = render_card_body(record)
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\" />\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
        f"<title>{title}</title>\n<style>\n{CARD_CSS}\n</style>\n</head>\n"
        f"<body>\n{body}\n</body>\n</html>\n"
    )


def render_standalone_html(record: dict) -> str:
    title = html.escape(record["digest"]["title"])
    body = render_card_body(record)
    return (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\" />\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
        f"<title>{title} · Settled Digest</title>\n"
        f"<style>\n{CARD_CSS}\n{STANDALONE_THEME}\n</style>\n</head>\n"
        "<body>\n<div class=\"page-shell\">\n"
        "  <a class=\"back-link\" href=\"../index.html\">← All settled sessions</a>\n"
        f"  {body}\n</div>\n</body>\n</html>\n"
    )


def sanitize_mermaid_text(text: str) -> str:
    return re.sub(r"[()\[\]{}\"`]", "", text).strip()


def render_markdown(record: dict) -> str:
    digest = record["digest"]
    meta = record["meta"]
    lines = [
        f'# {digest["title"]}',
        "",
        "| Field | Value |",
        "|---|---|",
        f'| Date | `{meta["date"]}` |',
        f'| Trigger | `{meta["trigger"]}` |',
    ]
    if meta.get("project"):
        lines.append(f'| Project | `{meta["project"]}` |')
    if meta.get("thread_id"):
        lines.append(f'| Thread ID | `{meta["thread_id"]}` |')
    if meta.get("link"):
        lines.append(f'| Thread Link | {meta["link"]} |')
    if meta.get("model"):
        lines.append(f'| Summarizer | `{meta["model"]}` |')
    lines.extend(["", "## 1. Issue / Goal", "", digest["issue"], "", "## 2. What Was Done", ""])
    lines.extend(f"- {item}" for item in digest["done"])
    lines.extend(["", "## 3. What to Expect", ""])
    lines.extend(f"- {item}" for item in digest["expect"])
    lines.extend(["", "## 4. Mind Map", "", "```mermaid", "mindmap"])
    lines.append(f'  root(("{sanitize_mermaid_text(digest["mindmap"]["root"])}"))')
    for branch in digest["mindmap"]["branches"]:
        lines.append(f'    {sanitize_mermaid_text(branch["label"])}')
        for item in branch["items"]:
            lines.append(f"      {sanitize_mermaid_text(item)}")
    lines.extend(["```", ""])
    return "\n".join(lines)


def load_seen(store: Path) -> dict:
    seen_file = store / "seen.json"
    if not seen_file.is_file():
        return {"schema": 1, "entries": {}}
    try:
        parsed = json.loads(seen_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"schema": 1, "entries": {}}
    if not isinstance(parsed, dict) or not isinstance(parsed.get("entries"), dict):
        return {"schema": 1, "entries": {}}
    return parsed


def compute_seen_keys(meta: dict) -> list[str]:
    keys: list[str] = []
    thread_id = meta.get("thread_id")
    settled_at = meta.get("settled_at")
    session_id = meta.get("session_id")
    if thread_id:
        keys.append(f"thread:{thread_id}")
        if settled_at:
            keys.append(f"thread:{thread_id}:{settled_at}")
    if session_id:
        keys.append(f"session:{session_id}")
    return keys


def collect_records(store: Path) -> list[dict]:
    records: list[dict] = []
    if not store.is_dir():
        return records
    for path in sorted(store.glob("*/*.json"), reverse=True):
        if not DATE_RE.match(path.parent.name):
            continue
        try:
            parsed = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(parsed, dict) and "digest" in parsed and "meta" in parsed:
            parsed["_rel_stem"] = f"{path.parent.name}/{path.stem}"
            records.append(parsed)
    records.sort(key=lambda r: (r["meta"].get("date", ""), r["meta"].get("created_at", "")), reverse=True)
    return records


def rebuild_indexes(store: Path) -> None:
    records = collect_records(store)
    md_lines = [
        "# Settled Session Digests",
        "",
        f"{len(records)} settled session(s). Generated by `100x session_digest`.",
        "",
        "| Date | Project | Session | Issue | View |",
        "|---|---|---|---|---|",
    ]
    cards_html: list[str] = []
    for rec in records:
        rel = rec["_rel_stem"]
        title = rec["digest"]["title"].replace("|", "/")
        proj = (rec["meta"].get("project") or "—").replace("|", "/")
        issue = rec["digest"]["issue"].replace("|", "/")[:110]
        md_lines.append(
            f'| {rec["meta"]["date"]} | {proj} | [{title}]({rel}.md) | {issue} | [HTML]({rel}.html) |'
        )
        cards_html.append(
            f'<div class="card"><div class="meta-bar" style="padding:8px 12px">'
            f'<div class="badge-row"><span class="pill pill-settled">{html.escape(rec["meta"]["date"])}</span>'
            f'<span class="pill">{html.escape(proj)}</span>'
            f'<h2 class="card-title"><a class="back-link" href="{html.escape(rel)}.html">{html.escape(rec["digest"]["title"])}</a></h2></div>'
            f'<span class="meta-sub">{html.escape(rec["meta"].get("trigger", "settle"))}</span></div>'
            f'<p>{html.escape(rec["digest"]["issue"])}</p></div>'
        )
    md_lines.append("")
    atomic_write(store / "INDEX.md", "\n".join(md_lines))
    empty_html = "<p class=\"meta-sub\">No settled sessions recorded yet.</p>"
    dash_body = "\n    ".join(cards_html) if cards_html else empty_html
    dash_html = (
        "<!DOCTYPE html>\n<html lang=\"en\">\n<head>\n<meta charset=\"UTF-8\" />\n"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\" />\n"
        "<title>Settled Session Digests</title>\n"
        f"<style>\n{CARD_CSS}\n{STANDALONE_THEME}\n</style>\n</head>\n"
        "<body>\n<div class=\"page-shell\">\n"
        "  <div class=\"meta-bar\"><h1 class=\"pill pill-settled pill-title\">Session Vault</h1>"
        f"<span class=\"meta-sub\">{len(records)} settled session(s)</span></div>\n"
        f"  <div class=\"wrap\">\n    {dash_body}\n  </div>\n</div>\n</body>\n</html>\n"
    )
    atomic_write(store / "index.html", dash_html)


def read_input_json(source: str) -> object:
    try:
        raw = sys.stdin.read() if source == "-" else Path(source).read_text(encoding="utf-8")
    except OSError as err:
        fail_usage(f"cannot read input {source!r}: {err}")
    try:
        return json.loads(raw)
    except ValueError as err:
        fail_usage(f"input is not valid JSON: {err}")


def run_render(args: argparse.Namespace) -> int:
    date_str = args.date or today_iso()
    if not DATE_RE.match(date_str):
        fail_usage(f"--date must be YYYY-MM-DD, got {date_str!r}")
    digest = validate_payload(read_input_json(args.input))
    thread_id = (args.thread_id if args.thread_id is not None else os.environ.get(THREAD_ENV, "")).strip()
    session_id = (args.session_id if args.session_id is not None else os.environ.get(CLAUDE_SESSION_ENV, "")).strip()
    slug = make_slug(args.slug or digest["title"], thread_id or session_id)
    store = resolve_store(args.store)
    day_dir = store / date_str
    meta = {
        "date": date_str,
        "slug": slug,
        "trigger": args.trigger,
        "thread_id": thread_id or None,
        "settled_at": (args.settled_at or "").strip() or None,
        "session_id": session_id or None,
        "project": (args.project or "").strip() or None,
        "link": (args.link or "").strip() or None,
        "model": (args.model or "").strip() or None,
        "created_at": utc_now_iso(),
    }
    record = {"schema": 1, "meta": meta, "digest": digest}
    md_path = day_dir / f"{slug}.md"
    html_path = day_dir / f"{slug}.html"
    card_path = Path(os.path.abspath(os.path.expanduser(args.html_out))) if args.html_out else day_dir / f"{slug}.card.html"
    json_path = day_dir / f"{slug}.json"
    seen_keys = compute_seen_keys(meta)
    if not args.dry_run:
        atomic_write(json_path, json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        atomic_write(md_path, render_markdown(record))
        atomic_write(card_path, render_card_html(record))
        atomic_write(html_path, render_standalone_html(record))
        if seen_keys:
            seen = load_seen(store)
            for key in seen_keys:
                seen["entries"][key] = {"slug": f"{date_str}/{slug}", "recorded_at": meta["created_at"]}
            atomic_write(store / "seen.json", json.dumps(seen, indent=2) + "\n")
        rebuild_indexes(store)
    result = {
        "ok": True,
        "dry_run": bool(args.dry_run),
        "slug": f"{date_str}/{slug}",
        "md_path": str(md_path),
        "html_path": str(html_path),
        "card_html_path": str(card_path),
        "json_path": str(json_path),
        "index_html_path": str(store / "index.html"),
        "seen_keys": seen_keys,
    }
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        prefix = "would write" if args.dry_run else "wrote"
        print(f"{prefix} {md_path} and {card_path}")
    return 0


def run_seen(args: argparse.Namespace) -> int:
    if not args.key:
        fail_usage("seen requires at least one --key")
    store = resolve_store(args.store)
    seen = load_seen(store)
    if args.mark:
        stamp = utc_now_iso()
        for key in args.key:
            seen["entries"][key] = {"slug": args.slug or "marked", "recorded_at": stamp}
        if not args.dry_run:
            atomic_write(store / "seen.json", json.dumps(seen, indent=2) + "\n")
        return 0
    return 0 if any(key in seen["entries"] for key in args.key) else 1


def run_list(args: argparse.Namespace) -> int:
    store = resolve_store(args.store)
    records = collect_records(store)[: max(1, args.limit)]
    if args.json:
        print(json.dumps(records, indent=2, ensure_ascii=False))
        return 0
    for rec in records:
        proj = rec["meta"].get("project") or "-"
        print(f'{rec["meta"]["date"]}  {proj:18s}  {rec["digest"]["title"]}  ({store / (rec["_rel_stem"] + ".html")})')
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="cmd")

    sub.add_parser("schema", help="print the JSON Schema for structured digest generation")

    ren = sub.add_parser("render", help="validate and render a session digest to Markdown + SVG HTML")
    ren.add_argument("--input", default="-", help="JSON file path, or '-' for stdin")
    ren.add_argument("--slug", default="", help="explicit file slug (default: derived from title)")
    ren.add_argument("--date", default="", help="YYYY-MM-DD (default: today)")
    ren.add_argument("--trigger", default="settle-skill", choices=("settle-skill", "auto-settle", "session-end"))
    ren.add_argument("--thread-id", default=None, help="T3 thread id (default: $T3CODE_THREAD_ID)")
    ren.add_argument("--settled-at", default="", help="settlement timestamp ISO string")
    ren.add_argument("--session-id", default=None, help="CLI session id (default: $CLAUDE_CODE_SESSION_ID)")
    ren.add_argument("--project", default="", help="project name")
    ren.add_argument("--link", default="", help="thread or PR link")
    ren.add_argument("--model", default="", help="model or backend that produced the summary")
    ren.add_argument("--store", default="", help="override sessions directory")
    ren.add_argument("--html-out", default="", help="explicit output path for the T3 html_render card")
    ren.add_argument("--dry-run", action="store_true", help="validate without writing files")
    ren.add_argument("--json", action="store_true", help="print machine-readable paths")

    sn = sub.add_parser("seen", help="check or mark thread/session keys in seen.json")
    sn.add_argument("--key", action="append", default=[], help="key such as thread:<id> or session:<id>")
    sn.add_argument("--mark", action="store_true", help="record key(s) as seen")
    sn.add_argument("--slug", default="", help="optional slug label when marking")
    sn.add_argument("--store", default="", help="override sessions directory")
    sn.add_argument("--dry-run", action="store_true", help="do not write seen.json")

    ls = sub.add_parser("list", help="list recorded session digests, newest first")
    ls.add_argument("--limit", type=int, default=20)
    ls.add_argument("--store", default="", help="override sessions directory")
    ls.add_argument("--json", action="store_true")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if not args.cmd:
        parser.print_help(sys.stderr)
        return 2
    if args.cmd == "schema":
        print(json.dumps(DIGEST_SCHEMA, indent=2))
        return 0
    if args.cmd == "render":
        return run_render(args)
    if args.cmd == "seen":
        return run_seen(args)
    return run_list(args)


if __name__ == "__main__":
    sys.exit(main())
