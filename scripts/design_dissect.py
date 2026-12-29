#!/usr/bin/env python3
"""Deterministic CLI for the `design-dissect` skill.

Scaffolds structured reference-site dissection dossiers, prints a zero-dependency browser
telemetry probe, mechanically validates every claim against installed skills and
`skills/design-craft/scripts/slop_check.py` rules, renders deterministic Markdown reports,
and maintains the collection index.

    design_dissect.py new <slug> [--url URL] [--screenshots PATH ...] [--out DIR]
    design_dissect.py probe
    design_dissect.py check <dir-or-file>
    design_dissect.py report <dir-or-file> [--out FILE]
    design_dissect.py index [--dir DIR]

Exit codes:
    0  clean / valid
    1  validation error in dissection.json
    2  usage error, missing input, existing slug, bad path/symlink, or not in a git repo

Python 3.9+ standard library and git only.
"""
import argparse
import ast
import json
import os
import pathlib
import re
import sys

import _paths
from _mutation_guard import require_git_root, safe_record_name

PLUGIN_ROOT = pathlib.Path(__file__).resolve().parent.parent
SLOP_CHECK_PATH = PLUGIN_ROOT / "skills" / "design-craft" / "scripts" / "slop_check.py"
COLLECTION_NAME = "design-dissections"

REQUIRED_TOP_LEVEL = (
    "slug",
    "target",
    "slop_verdict",
    "craft_signals",
    "motion_map",
    "engineering_floor",
    "capability_matrix",
    "skill_gaps",
    "template_candidates",
)

VERDICTS = ("not-slop", "mixed", "ai-slop")
FLOOR_STATUSES = ("pass", "fail", "inferred")
CAN_BUILD_VALUES = ("yes", "partial", "no")
GRADES = ("verified", "inferred")
GAP_SEVERITIES = ("critical", "high", "medium", "low")
SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
GAP_KINDS = ("blocked-rule", "missing-pattern", "template-gap", "check-gap")
ALLOWED_TARGET_PREFIXES = ("skills/", "scripts/", "tests/")
RUNTIME_ONLY_CHECKS = frozenset({
    "prefers-reduced-motion",
    "focus-visible",
    "landmarks",
    "unnamed-buttons",
    "transfer-size",
    "lcp",
    "dom-contrast-aa",
    "dom-empty-zero-visuals",
})

SLUG_RX = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
SKILL_RULE_RX = re.compile(r"^([a-z0-9]+(?:-[a-z0-9]+)*)[:#]rule-\d+[a-z]?$")
VAGUE_LEAD_RX = re.compile(
    r"^\s*(consider|improve|enhance|better|maybe|try to|look into|explore|review|"
    r"think about|work on|make (?:it|this|the|skills?)\s+(?:better|stronger|nicer))\b",
    re.I,
)
VAGUE_PHRASE_RX = re.compile(
    r"\b(consider improving|improve\s+(?:the\s+)?skills?|enhance\s+(?:the\s+)?skills?|"
    r"general\s+improvements?)\b",
    re.I,
)

PROBE_JS = r"""(() => {
  const num = (v) => {
    const n = parseFloat(v);
    return Number.isFinite(n) ? Math.round(n * 100) / 100 : null;
  };
  const cssVars = new Set();
  const keyframes = new Set();
  const cubicBeziers = new Set();
  let colorMixCount = 0;
  let oklchCount = 0;
  let reducedMotionRules = 0;
  let focusVisibleRules = 0;
  let outlineNoneRules = 0;
  let transitionAllCount = 0;
  let crossOriginSkipped = 0;

  const scanRule = (rule) => {
    const text = rule.cssText || "";
    if (rule.type === CSSRule.KEYFRAMES_RULE && rule.name) {
      keyframes.add(rule.name);
    }
    if (rule.type === CSSRule.MEDIA_RULE && /prefers-reduced-motion/i.test(rule.conditionText || text)) {
      reducedMotionRules += 1;
    }
    if (rule.selectorText && /:focus-visible\b/.test(rule.selectorText)) {
      focusVisibleRules += 1;
    }
    if (rule.style) {
      for (let i = 0; i < rule.style.length; i += 1) {
        const prop = rule.style[i];
        if (prop.startsWith("--")) cssVars.add(prop);
      }
      const tr = rule.style.transition || "";
      if (/\ball\b/i.test(tr)) transitionAllCount += 1;
      const ol = rule.style.outline || "";
      if (/^(?:none|0(?:px)?)$/i.test(ol.trim()) && !(rule.selectorText || "").includes(":focus-visible")) {
        outlineNoneRules += 1;
      }
    }
    const cm = text.match(/color-mix\(/gi);
    if (cm) colorMixCount += cm.length;
    const ok = text.match(/oklch\(/gi);
    if (ok) oklchCount += ok.length;
    const cb = text.match(/cubic-bezier\([^)]+\)/gi);
    if (cb) cb.forEach((c) => cubicBeziers.add(c.replace(/\s+/g, " ").trim()));
    if (rule.cssRules) {
      for (const child of Array.from(rule.cssRules)) scanRule(child);
    }
  };

  for (const sheet of Array.from(document.styleSheets || [])) {
    try {
      for (const rule of Array.from(sheet.cssRules || [])) scanRule(rule);
    } catch (_) {
      crossOriginSkipped += 1;
    }
  }

  for (const el of Array.from(document.querySelectorAll("*")).slice(0, 600)) {
    const cs = getComputedStyle(el);
    [cs.transitionTimingFunction, cs.animationTimingFunction].forEach((fn) => {
      const m = (fn || "").match(/cubic-bezier\([^)]+\)/gi);
      if (m) m.forEach((c) => cubicBeziers.add(c.replace(/\s+/g, " ").trim()));
    });
  }

  const h1 = document.querySelector("h1");
  const h1Style = h1 ? getComputedStyle(h1) : null;
  const bodyStyle = getComputedStyle(document.body);
  const h1Size = h1Style ? num(h1Style.fontSize) : null;
  const bodySize = num(bodyStyle.fontSize);

  const loadedFonts = [];
  if (document.fonts) {
    const seen = new Set();
    for (const f of document.fonts) {
      if (f.status === "loaded") {
        const key = `${f.family}|${f.weight}|${f.style}`;
        if (!seen.has(key)) {
          seen.add(key);
          loadedFonts.push({ family: f.family.replace(/["']/g, ""), weight: f.weight, style: f.style });
        }
      }
    }
  }

  const landmarks = {
    header: document.querySelectorAll("header, [role='banner']").length,
    nav: document.querySelectorAll("nav, [role='navigation']").length,
    main: document.querySelectorAll("main, [role='main']").length,
    footer: document.querySelectorAll("footer, [role='contentinfo']").length,
    aside: document.querySelectorAll("aside, [role='complementary']").length,
  };

  const buttons = Array.from(document.querySelectorAll("button, [role='button']"));
  const unnamedButtons = buttons.filter((b) => {
    const label = (b.innerText || b.textContent || "").trim()
      || (b.getAttribute("aria-label") || "").trim()
      || (b.getAttribute("title") || "").trim();
    return !label;
  }).length;

  const imgs = Array.from(document.querySelectorAll("img"));
  const brokenImgs = imgs.filter((i) => !i.complete || i.naturalWidth === 0).length;
  const missingAltImgs = imgs.filter((i) => !i.hasAttribute("alt")).length;
  const svgs = Array.from(document.querySelectorAll("svg"));
  const canvases = Array.from(document.querySelectorAll("canvas"));

  const overflowPx = Math.max(0, Math.round(document.documentElement.scrollWidth - window.innerWidth));
  const overflowing = [];
  if (overflowPx > 0) {
    for (const el of Array.from(document.querySelectorAll("*"))) {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.right > window.innerWidth + 1) {
        overflowing.push({ tag: el.tagName.toLowerCase(), cls: (el.className || "").toString().slice(0, 60), right: Math.round(r.right) });
        if (overflowing.length >= 10) break;
      }
    }
  }

  const smallTargets = Array.from(document.querySelectorAll("a, button, input, select, textarea, [role='button']"))
    .filter((el) => {
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && (r.width < 24 || r.height < 24);
    }).length;

  const resources = (performance.getEntriesByType && performance.getEntriesByType("resource")) || [];
  const transferBytes = resources.reduce((sum, r) => sum + (r.transferSize || 0), 0);
  const lcpEntries = (performance.getEntriesByType && performance.getEntriesByType("largest-contentful-paint")) || [];
  const lcpMs = lcpEntries.length ? Math.round(lcpEntries[lcpEntries.length - 1].startTime) : null;

  return {
    url: location.href,
    title: document.title,
    viewport: { width: window.innerWidth, height: window.innerHeight, dpr: window.devicePixelRatio },
    layout: {
      sections: document.querySelectorAll("section, main > div, article").length,
      scroll_height: document.documentElement.scrollHeight,
      mobile_overflow_px: overflowPx,
      overflowing_sample: overflowing,
      small_targets_under_24px: smallTargets,
    },
    color_engine: {
      css_custom_properties: cssVars.size,
      css_var_sample: Array.from(cssVars).slice(0, 20),
      color_mix_calls: colorMixCount,
      oklch_calls: oklchCount,
      body_bg: bodyStyle.backgroundColor,
      body_color: bodyStyle.color,
    },
    typography: {
      loaded_fonts: loadedFonts,
      h1_count: document.querySelectorAll("h1").length,
      h1_family: h1Style ? h1Style.fontFamily : null,
      h1_size_px: h1Size,
      h1_letter_spacing: h1Style ? h1Style.letterSpacing : null,
      body_family: bodyStyle.fontFamily,
      body_size_px: bodySize,
      h1_to_body_ratio: h1Size && bodySize ? Math.round((h1Size / bodySize) * 100) / 100 : null,
    },
    motion: {
      keyframes_count: keyframes.size,
      keyframes: Array.from(keyframes).slice(0, 30),
      cubic_beziers: Array.from(cubicBeziers).slice(0, 20),
      transition_all_rules: transitionAllCount,
      prefers_reduced_motion_rules: reducedMotionRules,
    },
    accessibility: {
      landmarks,
      landmark_total: Object.values(landmarks).reduce((a, b) => a + b, 0),
      focus_visible_rules: focusVisibleRules,
      outline_none_without_focus_visible: outlineNoneRules,
      button_count: buttons.length,
      unnamed_buttons: unnamedButtons,
      missing_alt_imgs: missingAltImgs,
    },
    media_inventory: {
      canvas_count: canvases.length,
      svg_count: svgs.length,
      max_svg_primitives: svgs.reduce((m, s) => Math.max(m, s.querySelectorAll("path,circle,rect,line,polygon,polyline").length), 0),
      img_count: imgs.length,
      broken_imgs: brokenImgs,
      video_count: document.querySelectorAll("video").length,
    },
    performance: {
      resource_count: resources.length,
      transfer_kb: Math.round((transferBytes / 1024) * 10) / 10,
      lcp_ms: lcpMs,
      cross_origin_stylesheets_skipped: crossOriginSkipped,
    },
  };
})();
"""


class Problems:
    def __init__(self):
        self.errors = []
        self.warns = []

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warns.append(f"{where}: {msg}")


def is_str(val, min_len=1):
    return isinstance(val, str) and len(val.strip()) >= min_len


def load_installed_skills(plugin_root=PLUGIN_ROOT):
    skills_dir = plugin_root / "skills"
    if not skills_dir.is_dir():
        return set()
    return {p.parent.name for p in skills_dir.glob("*/SKILL.md")}


def load_slop_rules(slop_path=SLOP_CHECK_PATH):
    """Extract the RULES dict from skills/design-craft/scripts/slop_check.py via AST."""
    if not slop_path.is_file():
        return {}
    tree = ast.parse(slop_path.read_text(encoding="utf-8"), str(slop_path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "RULES":
                    val = ast.literal_eval(node.value)
                    if isinstance(val, dict):
                        return val
    return {}


def resolve_input_file(raw_path):
    """Accept either a dissection directory or a dissection.json file path."""
    p = pathlib.Path(os.path.abspath(raw_path))
    if p.is_dir():
        f = p / "dissection.json"
        if not f.is_file():
            print(f"design_dissect: {f} not found", file=sys.stderr)
            sys.exit(2)
        return p, f
    if p.is_file():
        return p.parent, p
    print(f"design_dissect: {p} does not exist", file=sys.stderr)
    sys.exit(2)


def validate_rule_ref(rule_id, slop_rules, skills, p, where, allow_skill_rule=False):
    if not is_str(rule_id):
        p.err(where, "rule reference must be a non-empty string")
        return
    if rule_id in slop_rules:
        return
    if allow_skill_rule:
        m = SKILL_RULE_RX.match(rule_id)
        if m:
            if m.group(1) in skills:
                return
            p.err(where, f"unknown skill {m.group(1)!r} in rule reference {rule_id!r}")
            return
    p.err(where, f"unknown slop_check rule ID {rule_id!r} (not in slop_check.py RULES)")


def check_evidence_items(items, p, where):
    if not isinstance(items, list) or not items:
        p.err(where, "must be a non-empty list")
        return
    for i, item in enumerate(items):
        if isinstance(item, str):
            if len(item.strip()) < 4:
                p.err(f"{where}[{i}]", "evidence string is too short")
        elif isinstance(item, dict):
            if not any(is_str(item.get(k), 4) for k in ("detail", "quote", "ref", "evidence")):
                p.err(f"{where}[{i}]", "evidence object needs a non-empty detail, quote, or ref")
        else:
            p.err(f"{where}[{i}]", "evidence entry must be a string or object")


def validate_dissection(data, skills, slop_rules, p):
    if not isinstance(data, dict):
        p.err("dissection.json", "top-level JSON must be an object")
        return

    if "schema" in data and data["schema"] != 1:
        p.err("schema", f"unsupported schema {data['schema']!r} (expected 1)")

    missing = [k for k in REQUIRED_TOP_LEVEL if k not in data]
    if missing:
        p.err("dissection.json", f"missing required top-level fields: {', '.join(missing)}")
        return

    if not isinstance(data["slug"], str) or not SLUG_RX.match(data["slug"]):
        p.err("slug", f"invalid slug {data['slug']!r}; use lowercase letters, digits, and dashes")

    # Target validation
    target = data["target"]
    screenshot_only = False
    if not isinstance(target, dict):
        p.err("target", "must be an object")
    else:
        if not is_str(target.get("name")):
            p.err("target.name", "must be a non-empty string")
        has_url = is_str(target.get("url"))
        shots = target.get("screenshots") or []
        has_shots = isinstance(shots, list) and any(is_str(s) for s in shots)
        if not has_url and not has_shots:
            p.err("target", "must provide either target.url or at least one entry in target.screenshots")
        mode = target.get("mode", "live" if has_url else "screenshot")
        if mode not in ("live", "screenshot", "hybrid"):
            p.err("target.mode", f"must be 'live', 'screenshot', or 'hybrid', got {mode!r}")
        screenshot_only = (mode == "screenshot") or (not has_url)

    # Slop verdict
    sv = data["slop_verdict"]
    if not isinstance(sv, dict):
        p.err("slop_verdict", "must be an object")
    else:
        verdict = sv.get("verdict")
        if verdict not in VERDICTS:
            p.err("slop_verdict.verdict", f"must be one of {', '.join(VERDICTS)}, got {verdict!r}")
        if not is_str(sv.get("summary"), 8):
            p.err("slop_verdict.summary", "must be a non-empty summary (>= 8 chars)")
        check_evidence_items(sv.get("evidence"), p, "slop_verdict.evidence")
        for key in ("slop_rules_triggered", "slop_rules_clean"):
            rules_list = sv.get(key, [])
            if not isinstance(rules_list, list):
                p.err(f"slop_verdict.{key}", "must be a list")
            else:
                for i, rid in enumerate(rules_list):
                    validate_rule_ref(rid, slop_rules, skills, p, f"slop_verdict.{key}[{i}]")

    # Craft signals
    cs = data["craft_signals"]
    if not isinstance(cs, list) or not cs:
        p.err("craft_signals", "must be a non-empty list")
    else:
        for i, item in enumerate(cs):
            w = f"craft_signals[{i}]"
            if not isinstance(item, dict):
                p.err(w, "must be an object")
                continue
            if not is_str(item.get("signal"), 4):
                p.err(f"{w}.signal", "must be a non-empty string")
            if not is_str(item.get("why_not_slop") or item.get("assessment"), 4):
                p.err(f"{w}.why_not_slop", "must explain why this signal is craft or slop")
            if not is_str(item.get("evidence"), 4):
                p.err(f"{w}.evidence", "must cite concrete evidence")
            if "grade" in item and item["grade"] not in GRADES:
                p.err(f"{w}.grade", f"must be one of {', '.join(GRADES)}")

    # Motion map
    mm = data["motion_map"]
    if not isinstance(mm, list):
        p.err("motion_map", "must be a list")
    else:
        for i, item in enumerate(mm):
            w = f"motion_map[{i}]"
            if not isinstance(item, dict):
                p.err(w, "must be an object")
                continue
            if not is_str(item.get("name"), 2):
                p.err(f"{w}.name", "must be a non-empty string")
            if not is_str(item.get("evidence"), 4):
                p.err(f"{w}.evidence", "must cite concrete evidence")
            grade = item.get("grade")
            if grade is not None and grade not in GRADES:
                p.err(f"{w}.grade", f"must be one of {', '.join(GRADES)}")
            if screenshot_only and grade == "verified":
                p.err(f"{w}.grade", "screenshot-only dissection cannot grade motion telemetry as 'verified'; use 'inferred'")

    # Engineering floor
    ef = data["engineering_floor"]
    if not isinstance(ef, list) or not ef:
        p.err("engineering_floor", "must be a non-empty list")
    else:
        for i, item in enumerate(ef):
            w = f"engineering_floor[{i}]"
            if not isinstance(item, dict):
                p.err(w, "must be an object")
                continue
            chk = item.get("check")
            if not is_str(chk, 2):
                p.err(f"{w}.check", "must be a non-empty check name")
            st = item.get("status")
            if st not in FLOOR_STATUSES:
                p.err(f"{w}.status", f"must be one of {', '.join(FLOOR_STATUSES)}, got {st!r}")
            if not is_str(item.get("evidence"), 4):
                p.err(f"{w}.evidence", "must include concrete evidence")
            sk = item.get("skill")
            if sk is not None:
                if not is_str(sk) or sk not in skills:
                    p.err(f"{w}.skill", f"unknown skill {sk!r}")
            if screenshot_only and is_str(chk) and chk.strip().lower() in RUNTIME_ONLY_CHECKS and st != "inferred":
                p.err(f"{w}.status", f"runtime-only check {chk!r} must be graded 'inferred' in screenshot-only mode")

    # Capability matrix
    cm = data["capability_matrix"]
    cap_ids = {}
    if not isinstance(cm, list) or not cm:
        p.err("capability_matrix", "must be a non-empty list")
    else:
        for i, item in enumerate(cm):
            w = f"capability_matrix[{i}]"
            if not isinstance(item, dict):
                p.err(w, "must be an object")
                continue
            cid = item.get("id")
            if not is_str(cid):
                p.err(f"{w}.id", "must be a non-empty string")
            elif cid in cap_ids:
                p.err(f"{w}.id", f"duplicate capability id {cid!r}")
            else:
                cap_ids[cid] = item
            if not is_str(item.get("pattern"), 3):
                p.err(f"{w}.pattern", "must name the concrete pattern/mechanic")
            cb = item.get("can_build")
            if cb not in CAN_BUILD_VALUES:
                p.err(f"{w}.can_build", f"must be one of {', '.join(CAN_BUILD_VALUES)}, got {cb!r}")
            srefs = item.get("skill_refs")
            if not isinstance(srefs, list) or not srefs:
                p.err(f"{w}.skill_refs", "must be a non-empty list of installed skill names")
            else:
                for j, sname in enumerate(srefs):
                    if not is_str(sname) or sname not in skills:
                        p.err(f"{w}.skill_refs[{j}]", f"unknown skill name {sname!r} (not found in skills/*/SKILL.md)")
            for rfield, allow_sr in (("slop_rule_refs", False), ("blocked_by_rules", True)):
                rlist = item.get(rfield, [])
                if not isinstance(rlist, list):
                    p.err(f"{w}.{rfield}", "must be a list")
                else:
                    for j, rid in enumerate(rlist):
                        validate_rule_ref(rid, slop_rules, skills, p, f"{w}.{rfield}[{j}]", allow_skill_rule=allow_sr)

    # Skill gaps
    sg = data["skill_gaps"]
    covered_caps = set()
    if not isinstance(sg, list):
        p.err("skill_gaps", "must be a list")
    else:
        for i, item in enumerate(sg):
            w = f"skill_gaps[{i}]"
            if not isinstance(item, dict):
                p.err(w, "must be an object")
                continue
            if not is_str(item.get("id")):
                p.err(f"{w}.id", "must be a non-empty string")
            cid = item.get("capability_id")
            if not is_str(cid):
                p.err(f"{w}.capability_id", "must reference a capability_matrix id")
            else:
                if cap_ids and cid not in cap_ids:
                    p.err(f"{w}.capability_id", f"capability_id {cid!r} not found in capability_matrix")
                covered_caps.add(cid)
            sev = item.get("severity", "medium")
            if sev not in GAP_SEVERITIES:
                p.err(f"{w}.severity", f"must be one of {', '.join(GAP_SEVERITIES)}, got {sev!r}")
            kind = item.get("kind", "missing-pattern")
            if kind not in GAP_KINDS:
                p.err(f"{w}.kind", f"must be one of {', '.join(GAP_KINDS)}, got {kind!r}")
            tf = item.get("target_file")
            if not is_str(tf):
                p.err(f"{w}.target_file", "must name a concrete target_file under skills/, scripts/, or tests/")
            else:
                norm = tf.strip()
                if norm.startswith("/") or ".." in pathlib.PurePosixPath(norm).parts or "\x00" in norm:
                    p.err(f"{w}.target_file", f"invalid path {tf!r} (no leading '/' or '..')")
                elif not norm.startswith(ALLOWED_TARGET_PREFIXES):
                    p.err(f"{w}.target_file", f"target_file {tf!r} must start with one of {', '.join(ALLOWED_TARGET_PREFIXES)}")
                elif norm.startswith("skills/"):
                    parts = pathlib.PurePosixPath(norm).parts
                    if len(parts) < 3:
                        p.err(f"{w}.target_file", f"target_file {tf!r} must name a file inside skills/<skill>/")
                    elif parts[1] not in skills:
                        p.err(f"{w}.target_file", f"target_file {tf!r} cites unknown skill {parts[1]!r}")
            change = item.get("change") if "change" in item else item.get("upgrade_action")
            if not is_str(change, 15):
                p.err(f"{w}.change", "must name a concrete change (>= 15 chars)")
            elif VAGUE_LEAD_RX.search(change) or VAGUE_PHRASE_RX.search(change):
                p.err(f"{w}.change", f"vague advice rejected ({change!r}); specify the exact rule, reference section, or template addition")
            blocked = item.get("blocked_by", [])
            if not isinstance(blocked, list):
                p.err(f"{w}.blocked_by", "must be a list")
            else:
                for j, rid in enumerate(blocked):
                    validate_rule_ref(rid, slop_rules, skills, p, f"{w}.blocked_by[{j}]", allow_skill_rule=True)

    # Every partial/no capability must have a matching skill_gaps entry
    for cid, cap in cap_ids.items():
        if cap.get("can_build") in ("partial", "no") and cid not in covered_caps:
            p.err(
                "skill_gaps",
                f"capability {cid!r} ({cap.get('pattern')!r}) has can_build={cap.get('can_build')!r} "
                f"but no matching skill_gaps entry",
            )

    # Template candidates + Mode C originality guard
    tc = data["template_candidates"]
    if not isinstance(tc, list):
        p.err("template_candidates", "must be a list")
    else:
        for i, item in enumerate(tc):
            w = f"template_candidates[{i}]"
            if not isinstance(item, dict):
                p.err(w, "must be an object")
                continue
            if not is_str(item.get("name"), 3):
                p.err(f"{w}.name", "must name the template candidate")
            if not is_str(item.get("mechanic"), 8):
                p.err(f"{w}.mechanic", "must describe the transferable mechanic/architecture")
            guard = item.get("originality_guard")
            if not isinstance(guard, dict):
                p.err(f"{w}.originality_guard", "Mode C originality_guard object is required (borrowed_system, rejected_clone_elements, signature_move)")
            else:
                if not is_str(guard.get("borrowed_system"), 4):
                    p.err(f"{w}.originality_guard.borrowed_system", "must name the single borrowed system (max 1 per source)")
                rej = guard.get("rejected_clone_elements")
                if not isinstance(rej, list) or not rej or not all(is_str(x, 2) for x in rej):
                    p.err(f"{w}.originality_guard.rejected_clone_elements", "must list brand/look/copy elements explicitly not cloned")
                if not is_str(guard.get("signature_move"), 6):
                    p.err(f"{w}.originality_guard.signature_move", "must define the ownable signature move")


def md_cell(val):
    return str(val).replace("|", "\\|").replace("\n", " ").strip()


def slug_anchor(heading):
    return re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")


def render_report(data, slop_rules):
    target = data["target"]
    sv = data["slop_verdict"]
    tel = target.get("telemetry") or {}
    cm = data["capability_matrix"]
    ef = data["engineering_floor"]
    sg = data["skill_gaps"]
    tc = data["template_candidates"]

    yes_n = sum(1 for c in cm if c.get("can_build") == "yes")
    part_n = sum(1 for c in cm if c.get("can_build") == "partial")
    no_n = sum(1 for c in cm if c.get("can_build") == "no")
    ef_pass = sum(1 for e in ef if e.get("status") == "pass")
    ef_fail = sum(1 for e in ef if e.get("status") == "fail")
    ef_inf = sum(1 for e in ef if e.get("status") == "inferred")

    sections = [
        ("Summary verdict and telemetry snapshot", "target metadata, slop verdict, and browser probe telemetry"),
        ("Why it is or isn't AI slop", "craft signals vs. slop_check.py rule outcomes"),
        ("Motion and interaction map", "keyframes, easing curves, animated properties, and reduced-motion"),
        ("Engineering floor audit", "pass, fail, and inferred checks across a11y, baseline, and web vitals"),
        ("Skill capability matrix", "what installed UI/UX skills can build today vs. where rules block"),
        ("Ranked skill and rule upgrade backlog", "exact target files and concrete changes ordered by severity"),
        ("Reusable template candidates", "transferable mechanics guarded by Mode C originality"),
    ]

    lines = [
        f"# Design Dissection: {target.get('name', data['slug'])}",
        "",
        f"Dissection slug `{data['slug']}` — verdict **`{sv['verdict']}`**, "
        f"capability readiness **{yes_n} yes / {part_n} partial / {no_n} no**, "
        f"engineering floor **{ef_pass} pass / {ef_fail} fail / {ef_inf} inferred**.",
        "",
        "## Contents",
        "",
        "| # | section | what it answers |",
        "|---|---|---|",
    ]
    for idx, (heading, answers) in enumerate(sections, 1):
        lines.append(f"| {idx} | [{heading}](#{slug_anchor(heading)}) | {answers} |")

    # 1. Summary & telemetry
    lines += [
        "",
        "## Summary verdict and telemetry snapshot",
        "",
        "| field | value |",
        "|---|---|",
        f"| Target | {md_cell(target.get('name', ''))} |",
        f"| URL | {md_cell(target.get('url') or 'screenshot-only')} |",
        f"| Mode / Surface | {md_cell(target.get('mode', 'live'))} / {md_cell(target.get('surface', 'unspecified'))} |",
        f"| Viewports | {md_cell(', '.join(target.get('viewports') or []))} |",
        f"| Slop Verdict | `{sv['verdict']}` — {md_cell(sv['summary'])} |",
        "",
        "### Verdict evidence",
        "",
    ]
    for ev in sv.get("evidence", []):
        if isinstance(ev, dict):
            ev_txt = ev.get("detail") or ev.get("quote") or ev.get("ref") or json.dumps(ev, sort_keys=True)
        else:
            ev_txt = str(ev)
        lines.append(f"- {ev_txt}")

    lines += ["", "### Telemetry snapshot", ""]
    if tel:
        lines += ["| metric | value |", "|---|---|"]
        for k in sorted(tel):
            v = tel[k]
            disp = ", ".join(str(x) for x in v) if isinstance(v, list) else str(v)
            lines.append(f"| `{md_cell(k)}` | {md_cell(disp)} |")
    else:
        lines.append("No runtime telemetry captured (screenshot-only dissection).")

    # 2. Slop vs Craft
    lines += [
        "",
        "## Why it is or isn't AI slop",
        "",
        "### Craft signals",
        "",
        "| id | category | signal | why not slop / assessment | grade | evidence |",
        "|---|---|---|---|---|---|",
    ]
    for i, item in enumerate(data["craft_signals"], 1):
        lines.append(
            f"| {md_cell(item.get('id', f'CS-{i}'))} "
            f"| {md_cell(item.get('category', 'visual'))} "
            f"| {md_cell(item.get('signal', ''))} "
            f"| {md_cell(item.get('why_not_slop') or item.get('assessment', ''))} "
            f"| `{md_cell(item.get('grade', 'verified'))}` "
            f"| {md_cell(item.get('evidence', ''))} |"
        )

    lines += ["", "### Slop rules check (`slop_check.py`)", ""]
    triggered = sv.get("slop_rules_triggered") or []
    clean = sv.get("slop_rules_clean") or []
    lines.append(
        "**Triggered:** "
        + (", ".join(f"`{r}` ({slop_rules[r][2]})" if r in slop_rules else f"`{r}`" for r in triggered) or "none")
    )
    lines.append("")
    lines.append(
        "**Verified clean:** "
        + (", ".join(f"`{r}`" for r in clean) or "none listed")
    )

    # 3. Motion map
    lines += ["", "## Motion and interaction map", ""]
    if data["motion_map"]:
        lines += [
            "| id | mechanic | trigger | easing | duration (ms) | properties | reduced motion | grade | evidence |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for i, m in enumerate(data["motion_map"], 1):
            props = m.get("properties") or []
            props_s = ", ".join(str(x) for x in props) if isinstance(props, list) else str(props)
            rm = m.get("reduced_motion_handled")
            rm_s = "yes" if rm is True else ("no" if rm is False else "inferred")
            lines.append(
                f"| {md_cell(m.get('id', f'MM-{i}'))} "
                f"| {md_cell(m.get('name', ''))} "
                f"| {md_cell(m.get('trigger', ''))} "
                f"| `{md_cell(m.get('easing', 'n/a'))}` "
                f"| {md_cell(m.get('duration_ms', 'n/a'))} "
                f"| {md_cell(props_s)} "
                f"| {rm_s} "
                f"| `{md_cell(m.get('grade', 'verified'))}` "
                f"| {md_cell(m.get('evidence', ''))} |"
            )
    else:
        lines.append("No motion mechanics recorded.")

    # 4. Engineering floor
    lines += [
        "",
        "## Engineering floor audit",
        "",
        f"Summary: **{ef_pass} pass**, **{ef_fail} fail**, **{ef_inf} inferred**.",
        "",
        "| check | skill | status | evidence |",
        "|---|---|---|---|",
    ]
    for e in ef:
        lines.append(
            f"| `{md_cell(e.get('check', ''))}` "
            f"| `{md_cell(e.get('skill', 'ui-baseline'))}` "
            f"| `{md_cell(e.get('status', ''))}` "
            f"| {md_cell(e.get('evidence', ''))} |"
        )

    # 5. Skill capability matrix
    lines += [
        "",
        "## Skill capability matrix",
        "",
        f"Counts: **{yes_n} yes** · **{part_n} partial** · **{no_n} no**.",
        "",
        "| id | pattern | can_build | skill_refs | blocked_by_rules | notes |",
        "|---|---|---|---|---|---|",
    ]
    for c in cm:
        srefs = ", ".join(f"`{s}`" for s in c.get("skill_refs", []))
        blocked = ", ".join(f"`{r}`" for r in c.get("blocked_by_rules", [])) or "none"
        lines.append(
            f"| {md_cell(c.get('id', ''))} "
            f"| {md_cell(c.get('pattern', ''))} "
            f"| `{md_cell(c.get('can_build', ''))}` "
            f"| {srefs} "
            f"| {blocked} "
            f"| {md_cell(c.get('notes', ''))} |"
        )

    # 6. Ranked skill & rule upgrade backlog
    lines += ["", "## Ranked skill and rule upgrade backlog", ""]
    if sg:
        ordered = sorted(sg, key=lambda g: (SEVERITY_RANK.get(g.get("severity", "medium"), 9), g.get("id", "")))
        lines += [
            "| id | severity | kind | capability | target_file | blocked_by | concrete change |",
            "|---|---|---|---|---|---|---|",
        ]
        for g in ordered:
            chg = g.get("change") if "change" in g else g.get("upgrade_action", "")
            blk = ", ".join(f"`{r}`" for r in g.get("blocked_by", [])) or "none"
            lines.append(
                f"| {md_cell(g.get('id', ''))} "
                f"| `{md_cell(g.get('severity', 'medium'))}` "
                f"| `{md_cell(g.get('kind', 'missing-pattern'))}` "
                f"| `{md_cell(g.get('capability_id', ''))}` "
                f"| `{md_cell(g.get('target_file', ''))}` "
                f"| {blk} "
                f"| {md_cell(chg)} |"
            )
    else:
        lines.append("No skill gaps identified.")

    # 7. Reusable template candidates
    lines += ["", "## Reusable template candidates", ""]
    if tc:
        for i, t in enumerate(tc, 1):
            guard = t["originality_guard"]
            rejected = ", ".join(guard["rejected_clone_elements"])
            lines += [
                f"### {t.get('id', f'TPL-{i}')}: {t['name']}",
                "",
                f"- **Target surface:** `{t.get('target_surface', 'unspecified')}`",
                f"- **Transferable mechanic:** {t['mechanic']}",
                f"- **Mode C — Borrowed system (max 1):** {guard['borrowed_system']}",
                f"- **Mode C — Explicitly NOT cloned:** {rejected}",
                f"- **Mode C — Ownable signature move:** {guard['signature_move']}",
                "",
            ]
    else:
        lines.append("No template candidates extracted.")

    return "\n".join(lines).rstrip() + "\n"


def scaffold_skeleton(slug, url="", screenshots=None):
    shots = list(screenshots or [])
    mode = "live" if url else ("screenshot" if shots else "live")
    return {
        "schema": 1,
        "slug": slug,
        "target": {
            "name": slug.replace("-", " ").title(),
            "url": url,
            "mode": mode,
            "surface": "landing",
            "screenshots": shots,
            "viewports": ["1440x900", "390x844"],
            "telemetry": {
                "sections": 0,
                "css_custom_properties": 0,
                "oklch_calls": 0,
                "color_mix_calls": 0,
                "loaded_fonts": [],
                "keyframes_count": 0,
                "cubic_beziers": [],
                "prefers_reduced_motion_rules": 0,
                "focus_visible_rules": 0,
                "landmark_total": 0,
                "unnamed_buttons": 0,
                "canvas_count": 0,
                "svg_count": 0,
                "img_count": 0,
                "mobile_overflow_px": 0,
                "transfer_kb": 0,
            },
        },
        "slop_verdict": {
            "verdict": "not-slop",
            "summary": "",
            "slop_rules_triggered": [],
            "slop_rules_clean": [],
            "evidence": [],
        },
        "craft_signals": [],
        "motion_map": [],
        "engineering_floor": [],
        "capability_matrix": [],
        "skill_gaps": [],
        "template_candidates": [],
    }


def finish(p):
    for w in p.warns:
        print(f"warn  {w}")
    for e in p.errors:
        print(f"error {e}")
    return 1 if p.errors else 0


def cmd_new(args):
    if not safe_record_name(args.slug, "design_dissect") or not SLUG_RX.match(args.slug):
        print("design_dissect: slug must be lowercase letters, digits, and dashes", file=sys.stderr)
        return 2
    repo, in_git = _paths.git_root()
    if require_git_root(in_git, "design_dissect", repo):
        return 2
    if args.out:
        out_raw = pathlib.Path(args.out)
        if not out_raw.is_absolute():
            out_raw = pathlib.Path.cwd() / out_raw
        if out_raw.is_symlink():
            print(f"design_dissect: refusing symlink --out {args.out}", file=sys.stderr)
            return 2
        base = _paths.contained(out_raw, repo, "design_dissect new")
    else:
        root, _src = _paths.resolve(repo)
        base = root / COLLECTION_NAME
    d = base / args.slug
    if d.is_symlink() or d.exists():
        print(f"design_dissect: {_paths.show(d, repo)} already exists; pick another slug or delete it first",
              file=sys.stderr)
        return 2
    _paths.contained(d, repo, "design_dissect new")
    skeleton = scaffold_skeleton(args.slug, url=args.url or "", screenshots=args.screenshots or [])
    _paths.safe_write_text(
        d / "dissection.json",
        json.dumps(skeleton, indent=2) + "\n",
        repo,
        "design_dissect new",
    )
    print(_paths.show(d, repo))
    return 0


def cmd_probe(_args):
    sys.stdout.write(PROBE_JS)
    return 0


def load_and_check(raw_path):
    d, f = resolve_input_file(raw_path)
    p = Problems()
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        p.err(f.name, f"not valid JSON ({e})")
        return d, None, {}, p
    skills = load_installed_skills()
    slop_rules = load_slop_rules()
    validate_dissection(data, skills, slop_rules, p)
    return d, data, slop_rules, p


def cmd_check(args):
    _d, _data, _rules, p = load_and_check(args.target)
    if not p.errors:
        print(f"ok  {args.target}")
    return finish(p)


def cmd_report(args):
    d, data, slop_rules, p = load_and_check(args.target)
    if p.errors or data is None:
        return finish(p) or 1
    repo, in_git = _paths.git_root(d)
    if not in_git:
        repo, in_git = _paths.git_root()
    if require_git_root(in_git, "design_dissect", repo):
        return 2
    if args.out:
        out_raw = pathlib.Path(args.out)
        if not out_raw.is_absolute():
            out_raw = pathlib.Path.cwd() / out_raw
        if out_raw.is_symlink():
            print(f"design_dissect: refusing symlink --out {args.out}", file=sys.stderr)
            return 2
        out = _paths.contained(out_raw, repo, "design_dissect report")
    else:
        out = d / "report.md"
    rendered = render_report(data, slop_rules)
    _paths.safe_write_text(out, rendered, repo, "design_dissect report")
    print(f"wrote {_paths.show(out, repo)}")
    return finish(p)


def cmd_index(args):
    repo, in_git = _paths.git_root(args.dir if args.dir else None)
    if not in_git:
        repo, in_git = _paths.git_root()
    if require_git_root(in_git, "design_dissect", repo):
        return 2
    if args.dir:
        raw_dir = pathlib.Path(args.dir)
        if not raw_dir.is_absolute():
            raw_dir = pathlib.Path.cwd() / raw_dir
        if raw_dir.is_symlink():
            print(f"design_dissect: refusing symlink --dir {args.dir}", file=sys.stderr)
            return 2
        col_dir = _paths.contained(raw_dir, repo, "design_dissect index")
    else:
        root, _src = _paths.resolve(repo)
        col_dir = root / COLLECTION_NAME

    rows = []
    if col_dir.is_dir():
        for f in sorted(col_dir.glob("*/dissection.json")):
            slug = f.parent.name
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            target = data.get("target") or {}
            sv = data.get("slop_verdict") or {}
            cm = data.get("capability_matrix") or []
            sg = data.get("skill_gaps") or []
            yes_n = sum(1 for c in cm if isinstance(c, dict) and c.get("can_build") == "yes")
            part_n = sum(1 for c in cm if isinstance(c, dict) and c.get("can_build") == "partial")
            no_n = sum(1 for c in cm if isinstance(c, dict) and c.get("can_build") == "no")
            link = f"{slug}/report.md" if (f.parent / "report.md").is_file() else f"{slug}/dissection.json"
            url = target.get("url") or "screenshot-only"
            verdict = sv.get("verdict", "unknown")
            cap_summary = f"{yes_n} yes / {part_n} partial / {no_n} no ({len(sg)} gaps)"
            rows.append((slug, link, url, verdict, cap_summary))

    out_lines = [
        "<!-- Generated by `100x design_dissect index`. Do not edit by hand. -->",
        "# Design Dissections",
        "",
        "| slug | target | slop verdict | capability summary |",
        "|---|---|---|---|",
    ]
    for slug, link, url, verdict, cap_summary in rows:
        out_lines.append(
            f"| [{md_cell(slug)}]({link}) | {md_cell(url)} | `{md_cell(verdict)}` | {md_cell(cap_summary)} |"
        )
    if not rows:
        out_lines.append("| *(none)* | — | — | — |")

    index_path = col_dir / "INDEX.md"
    _paths.safe_write_text(index_path, "\n".join(out_lines) + "\n", repo, "design_dissect index")
    print(f"wrote {_paths.show(index_path, repo)} ({len(rows)} dissections)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_new = sub.add_parser("new", help="scaffold <records_root>/design-dissections/<slug>/dissection.json")
    p_new.add_argument("slug")
    p_new.add_argument("--url", default="")
    p_new.add_argument("--screenshots", nargs="+", default=[])
    p_new.add_argument("--out", default="")

    sub.add_parser("probe", help="print ready-to-run browser JS telemetry extractor")

    p_check = sub.add_parser("check", help="mechanically validate dissection.json")
    p_check.add_argument("target", help="dissection directory or dissection.json file")

    p_rep = sub.add_parser("report", help="validate and render deterministic report.md")
    p_rep.add_argument("target", help="dissection directory or dissection.json file")
    p_rep.add_argument("--out", default="")

    p_idx = sub.add_parser("index", help="generate <records_root>/design-dissections/INDEX.md")
    p_idx.add_argument("--dir", default="")

    args = ap.parse_args()
    handlers = {
        "new": cmd_new,
        "probe": cmd_probe,
        "check": cmd_check,
        "report": cmd_report,
        "index": cmd_index,
    }
    sys.exit(handlers[args.cmd](args))


if __name__ == "__main__":
    main()
