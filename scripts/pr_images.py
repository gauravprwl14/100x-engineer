#!/usr/bin/env python3
"""Get local screenshots into a PR description as a Before / after table GitHub hosts.

The pr-description skill (rule 11) wants images that GitHub itself hosts: attached in the
PR editor, never committed, never on a screenshots branch or a third-party host. The one
upload is the user's own browser attaching files in that editor; this tool does every
step around it and never touches the network or calls `gh`.

    pr_images.py plan shots/ [--report T1.json ...] [--out m.json]   # pair, validate, stage
    pr_images.py urls m.json uploaded.txt [--out u.json]             # map GitHub's URLs back
    pr_images.py render m.json u.json [--body body.md] [--width 400]  # the table, in place
    pr_images.py check body.md                                       # local image targets

`plan` pairs `before/<name>.<ext>` with `after/<name>.<ext>`, or `<name>.before.<ext>`
with `<name>.after.<ext>`; `home@mobile` names the width. An agent report's evidence
`artifact` that is a local image or video becomes an `after` shot. Files are judged by
their first bytes, not their extension, and copied to an upload folder under unique
names, because GitHub writes the file name (without extension) as the alt text and the
alt text is how `urls` tells which URL belongs to which file.

Exit 0 ok, 1 problem found, 2 bad input. Python stdlib only.
"""
import argparse
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys

from prose_check import find_local_images

SCHEMA = 1
STATES = ("before", "after")
# GitHub's attachment limits (docs.github.com "Attaching files"): 10 MB for images and
# GIFs; videos 10 MB on a free plan and 100 MB on a paid one. The free-plan figure is
# used, so a file that passes here uploads on any plan.
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_VIDEO_BYTES = 10 * 1024 * 1024
VIDEO_KINDS = ("mp4", "mov", "webm")
EXT = {"png": "png", "jpeg": "jpg", "gif": "gif", "webp": "webp",
       "mp4": "mp4", "mov": "mov", "webm": "webm"}
# Where GitHub puts a file attached in its editor: github.com's user-attachments and the
# older per-repo assets path, and GitHub Enterprise (Server or ghe.com) on its own host.
ALLOWED_URL_RXS = (
    re.compile(r"https://github\.com/user-attachments/assets/[\w-]+"),
    re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/assets/\d+/[\w-]+"),
    re.compile(r"https://[a-z0-9.-]+(?::\d+)?/user-attachments/assets/[\w-]+", re.I),
)
MARK_START, MARK_END = "<!-- pr-images:start -->", "<!-- pr-images:end -->"
STAGE_MARK = ".pr-images-stage"
DEFAULT_WIDTH = 400
HEAD_BYTES = 64
JPEG_SOF = set(range(0xC0, 0xD0)) - {0xC4, 0xC8, 0xCC}
JPEG_NO_LENGTH = {0x01, 0xD8} | set(range(0xD0, 0xD8))
# GitHub's editor inserts `![alt](url)`, `<img ... alt="x" src="url" />`, or a bare URL
# (videos); a placeholder `![Uploading x.png…]()` stays while the upload runs.
UPLOAD_TOKEN_RX = re.compile(
    r"!\[(?P<alt>[^\]]*)\]\((?P<mdurl>[^)\s]*)[^)]*\)"
    r"|(?P<img><img\b[^>]*>)"
    r"|(?P<url>https?://[^\s)\"'<>\]]+)", re.I)
ATTR_RX = re.compile(r"""\b([a-z-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.I)
SUMMARY_RX = re.compile(r"^(#{1,6})\s+Summary\b", re.I)
HEADING_RX = re.compile(r"^(#{1,6})\s+\S")
BEFORE_AFTER_RX = re.compile(r"^#{1,6}\s+Before\s*/\s*after\b", re.I)
FENCE_RX = re.compile(r"^\s*(```|~~~)")


class BadInput(Exception):
    """An input that cannot be read or parsed: exit 2."""


def sniff(head):
    """The media kind from a file's first bytes, or None."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    if head[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    if head[4:8] == b"ftyp":
        return "mov" if head[8:12] == b"qt  " else "mp4"
    if head[4:8] in (b"moov", b"mdat", b"wide"):   # QuickTime files written before ftyp existed
        return "mov"
    return None


def _jpeg_width(fh):
    fh.seek(2)
    while True:
        b = fh.read(1)
        if b != b"\xff":
            return None
        marker = fh.read(1)
        while marker == b"\xff":
            marker = fh.read(1)
        if not marker:
            return None
        m = marker[0]
        if m in JPEG_NO_LENGTH:
            continue
        if m in (0xD9, 0xDA):
            return None
        length = fh.read(2)
        if len(length) < 2:
            return None
        if m in JPEG_SOF:
            sof = fh.read(5)
            return struct.unpack(">H", sof[3:5])[0] if len(sof) == 5 else None
        fh.seek(struct.unpack(">H", length)[0] - 2, 1)


def pixel_width(kind, fh):
    """Pixel width from the image header, or None (videos, or a header it cannot read)."""
    fh.seek(0)
    head = fh.read(32)
    try:
        if kind == "png" and head[12:16] == b"IHDR":
            return struct.unpack(">I", head[16:20])[0]
        if kind == "gif":
            return struct.unpack("<H", head[6:8])[0]
        if kind == "webp":
            chunk = head[12:16]
            if chunk == b"VP8 ":
                return struct.unpack("<H", head[26:28])[0] & 0x3FFF
            if chunk == b"VP8L":
                return (struct.unpack("<I", head[21:25])[0] & 0x3FFF) + 1
            if chunk == b"VP8X":
                return int.from_bytes(head[24:27], "little") + 1
        if kind == "jpeg":
            return _jpeg_width(fh)
    except struct.error:
        return None
    return None


def inspect(path, errors):
    """{"kind", "bytes", "sha256", "px_width"} for a usable file, else None with an error."""
    try:
        with open(path, "rb") as fh:
            kind = sniff(fh.read(HEAD_BYTES))
            if kind is None:
                errors.append(f"{path}: not a PNG, JPEG, GIF, WebP, MP4, MOV or WebM file "
                              "(judged by its first bytes, not its name); refused")
                return None
            width = pixel_width(kind, fh)
            fh.seek(0)
            digest = hashlib.sha256()
            for chunk in iter(lambda: fh.read(1 << 16), b""):
                digest.update(chunk)
    except OSError as e:
        errors.append(f"{path}: cannot read ({e.strerror})")
        return None
    size = os.path.getsize(path)
    limit = MAX_VIDEO_BYTES if kind in VIDEO_KINDS else MAX_IMAGE_BYTES
    if size > limit:
        errors.append(f"{path}: {size / 1048576:.1f} MB is over GitHub's {limit // 1048576} MB "
                      f"limit for {'videos' if kind in VIDEO_KINDS else 'images'}; shrink it")
    return {"kind": kind, "bytes": size, "sha256": digest.hexdigest(), "px_width": width}


def split_key(stem):
    """("home", "mobile") from "home@mobile"; ("home", None) from "home"."""
    name, sep, tag = stem.rpartition("@")
    return (name, tag) if sep and name and tag else (stem, None)


def flat_state(filename):
    """(stem, state) for `<stem>.before.<ext>` / `<stem>.after.<ext>`, else (None, None)."""
    m = re.match(r"^(.+)\.(before|after)(\.[^.]+)?$", filename, re.I)
    return (m.group(1), m.group(2).lower()) if m else (None, None)


def collect_dir(root, found, warnings):
    """[(state, stem, path)] from before/, after/ and flat names directly in root."""
    for state in STATES:
        sub = root / state
        if sub.is_dir():
            for p in sorted(sub.iterdir()):
                if p.is_file() and not p.name.startswith("."):
                    found.append((state, p.stem, p))
    for p in sorted(root.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        stem, state = flat_state(p.name)
        if state:
            found.append((state, stem, p))
            continue
        try:
            with open(p, "rb") as fh:
                media = sniff(fh.read(HEAD_BYTES))
        except OSError:
            media = None
        if media:
            warnings.append(f"{p}: not paired: put it in before/ or after/, or name it "
                            f"<name>.before.<ext> / <name>.after.<ext>")


def collect_reports(reports, found, errors):
    """Every local image or video an agent report names as evidence `artifact`: an after shot."""
    import agent_report
    for rp in reports:
        report, err = agent_report.load_report(rp)
        if err:
            raise BadInput(err)
        for e in agent_report._items(report, "evidence"):
            art = e.get("artifact")
            if not isinstance(art, str) or agent_report.WEB_URL.match(art) \
                    or not agent_report.VISUAL_FILE.search(art):
                continue
            art = art.strip()
            candidates = [pathlib.Path(art)] if os.path.isabs(art) else \
                [pathlib.Path.cwd() / art, pathlib.Path(rp).resolve().parent / art]
            path = next((c for c in candidates if c.is_file()), None)
            if path is None:
                errors.append(f"{rp}: artifact {art} not found (looked in "
                              f"{', '.join(str(c.parent) for c in candidates)})")
                continue
            stem, state = flat_state(path.name)
            found.append((state or "after", stem or path.stem, path))


def norm(text):
    """What survives GitHub's alt text: it drops the extension and turns dots into spaces."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def inside_git(path):
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=str(path),
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def prepare_stage(stage):
    """An empty upload folder this tool owns; refuse a non-empty folder it did not make."""
    if stage.exists():
        if not stage.is_dir():
            raise BadInput(f"{stage}: exists and is not a folder")
        entries = [p for p in stage.iterdir()]
        if entries and not (stage / STAGE_MARK).is_file():
            raise BadInput(f"{stage}: not empty and not a pr_images upload folder; "
                           "pass --stage <empty folder>")
        for p in entries:
            if p.is_file() and p.name != STAGE_MARK:
                p.unlink()
    stage.mkdir(parents=True, exist_ok=True)
    (stage / STAGE_MARK).write_text("made by 100x pr_images plan; emptied on every run\n")


def build_rows(found, errors, warnings):
    cells = {}
    for state, stem, path in found:
        name, width = split_key(stem)
        key = (name, width)
        if state in cells.setdefault(key, {}):
            errors.append(f"{path}: a second {state} shot for {label(name, width)} "
                          f"(first: {cells[key][state]['source']}); keep one")
            continue
        info = inspect(path, errors)
        if info is None:
            continue
        stem_key = f"{name}@{width}" if width else name
        info.update(source=str(path.resolve()),
                    name=f"{stem_key}.{state}.{EXT[info['kind']]}")
        cells[key][state] = info
    rows = []
    for (name, width) in sorted(cells, key=lambda k: (k[0], k[1] or "")):
        row = {"screen": name, "width": width,
               "before": cells[(name, width)].get("before"),
               "after": cells[(name, width)].get("after")}
        if not row["before"] and not row["after"]:
            continue
        b, a = row["before"], row["after"]
        if b and not a:
            warnings.append(f"{label(name, width)}: a before shot with no after; "
                            "add the after shot, or the table shows it as removed")
        if b and a and b["px_width"] and a["px_width"] and b["px_width"] != a["px_width"]:
            warnings.append(f"{label(name, width)}: before is {b['px_width']}px wide, after "
                            f"{a['px_width']}px; take both at the same width")
        rows.append(row)
    seen = {}
    for c in iter_cells(rows):
        k = norm(c["name"].rsplit(".", 1)[0])
        if k in seen:
            errors.append(f"{c['name']} and {seen[k]} get the same alt text on GitHub; "
                          "rename one")
        seen[k] = c["name"]
    return rows


def label(name, width):
    return f"{name} ({width})" if width else name


def iter_cells(rows):
    for row in rows:
        for state in STATES:
            if row[state]:
                yield row[state]


def cmd_plan(a):
    if not a.dir and not a.report:
        raise BadInput("give a folder of shots, --report, or both")
    root = pathlib.Path(a.dir).resolve() if a.dir else None
    if root is not None and not root.is_dir():
        raise BadInput(f"{a.dir}: not a folder")
    if a.out:
        out = pathlib.Path(a.out).resolve()
    elif root is not None:
        out = root / "pr-images.json"
    else:
        raise BadInput("--out is required when no folder is given")
    stage = pathlib.Path(a.stage).resolve() if a.stage else out.parent / "pr-images-upload"
    found, errors, warnings = [], [], []
    if root is not None:
        collect_dir(root, found, warnings)
    collect_reports(a.report or [], found, errors)
    if not found and not errors:
        raise BadInput("no shots found: expected before/ and after/ folders, "
                       "<name>.before.<ext> files, or report artifacts")
    rows = build_rows(found, errors, warnings)
    probe = stage
    while not probe.exists():
        probe = probe.parent
    repo = inside_git(probe)
    if repo:
        warnings.append(f"the upload folder {stage} is inside the git work tree {repo}; "
                        "keep screenshots out of the repo (--stage <folder outside it>)")
    if not errors:
        prepare_stage(stage)
        for c in iter_cells(rows):
            c["upload"] = str(stage / c["name"])
            shutil.copyfile(c["source"], c["upload"])
    manifest = {"schema": SCHEMA, "tool": "pr_images", "stage": str(stage), "rows": rows,
                "warnings": warnings, "errors": errors}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=2) + "\n")
    print_plan(manifest, out)
    return 1 if errors else 0


def describe(cell):
    if not cell:
        return "-"
    px = f" {cell['px_width']}px" if cell["px_width"] else ""
    return f"{cell['name']}{px} {max(1, round(cell['bytes'] / 1024))} KB"


def print_plan(m, out):
    rows = m["rows"]
    width = max([len(label(r["screen"], r["width"])) for r in rows] + [6])
    print(f"{'screen'.ljust(width)}  {'before':40}  after")
    for r in rows:
        print(f"{label(r['screen'], r['width']).ljust(width)}  {describe(r['before']):40}  "
              f"{describe(r['after'])}")
    for w in m["warnings"]:
        print(f"warning: {w}")
    for e in m["errors"]:
        print(f"error: {e}")
    print(f"pr_images: manifest {out}")
    if m["errors"]:
        print(f"pr_images: {len(m['errors'])} error(s); nothing staged")
        return
    print(f"pr_images: attach these files one at a time, in this order, from {m['stage']}:")
    for c in iter_cells(rows):
        print(f"  {c['name']}")


def load_json(path, what):
    try:
        data = json.loads(pathlib.Path(path).read_text())
    except OSError as e:
        raise BadInput(f"{path}: cannot read ({e.strerror})")
    except ValueError as e:
        raise BadInput(f"{path}: not valid JSON ({e})")
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise BadInput(f"{path}: not a pr_images {what} (schema {SCHEMA})")
    return data


def load_manifest(path):
    m = load_json(path, "manifest")
    if not isinstance(m.get("rows"), list):
        raise BadInput(f"{path}: manifest has no rows")
    if m.get("errors"):
        raise BadInput(f"{path}: the manifest has {len(m['errors'])} error(s); fix them "
                       "and run plan again")
    return m


def allowed(url):
    return any(rx.fullmatch(url) for rx in ALLOWED_URL_RXS)


def parse_uploaded(text):
    """[(alt or None, url)] in the order GitHub inserted them."""
    out = []
    for m in UPLOAD_TOKEN_RX.finditer(text):
        if m.group("alt") is not None:
            out.append((m.group("alt"), m.group("mdurl")))
        elif m.group("img"):
            attrs = {k.lower(): (v1 or v2 or v3) for k, v1, v2, v3 in ATTR_RX.findall(m.group("img"))}
            out.append((attrs.get("alt"), attrs.get("src", "")))
        else:
            out.append((None, m.group("url")))
    return out


def match_urls(cells, tokens):
    """({file name: url}, [names matched by order], [problems])."""
    problems, urls = [], {}
    by_alt = {norm(c["name"].rsplit(".", 1)[0]): c["name"] for c in cells}
    bare = []
    for alt, url in tokens:
        if not url:
            problems.append(f"'{alt}' has no URL yet: the upload had not finished when the "
                            "text was copied; wait for every user-attachments URL")
            continue
        if not allowed(url):
            problems.append(f"{url}: not a GitHub attachment URL (allowed: "
                            "github.com/user-attachments/assets/, github.com/<owner>/<repo>/"
                            "assets/, <enterprise host>/user-attachments/assets/)")
            continue
        # GitHub may write a generic alt ("Image") instead of the file name; an alt that
        # names no staged file is treated as no alt and falls back to upload order below.
        name = by_alt.get(norm(alt)) if alt else None
        if name is None:
            bare.append(url)
            continue
        if name in urls and urls[name] != url:
            problems.append(f"{name} was uploaded twice ({urls[name]} and {url}); keep one")
        else:
            urls[name] = url
    left = [c["name"] for c in cells if c["name"] not in urls]
    by_order = []
    if bare and len(bare) == len(left):
        by_order = left
        urls.update(zip(left, bare))
        left = []
    elif bare:
        problems.append(f"{len(bare)} URL(s) whose alt text names no staged file, for "
                        f"{len(left)} unmatched file(s); cannot tell which is which (an "
                        f"extra or missing upload?)")
    for name in left:
        problems.append(f"missing: no uploaded URL for {name}")
    return urls, by_order, problems


def cmd_urls(a):
    m = load_manifest(a.manifest)
    try:
        text = pathlib.Path(a.uploaded).read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise BadInput(f"{a.uploaded}: cannot read ({e.strerror})")
    cells = list(iter_cells(m["rows"]))
    urls, by_order, problems = match_urls(cells, parse_uploaded(text))
    for p in problems:
        print(f"error: {p}")
    if problems:
        print(f"pr_images: {len(problems)} problem(s); urls not written")
        return 1
    if by_order:
        print(f"note: {len(by_order)} file(s) had no alt text naming them and were matched by upload "
              f"order ({', '.join(by_order)}); check the table before saving")
    result = {"schema": SCHEMA, "tool": "pr_images", "manifest": str(pathlib.Path(a.manifest).resolve()),
              "urls": urls, "by_order": by_order}
    text = json.dumps(result, indent=2) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(text)
        print(f"pr_images: {len(urls)} URL(s) -> {a.out}")
    else:
        sys.stdout.write(text)
    return 0


def cell_html(cell, url, what, width):
    if cell is None:
        return "new" if what.endswith("before") else "removed"
    alt = html.escape(what, quote=True)
    if cell["kind"] in VIDEO_KINDS:
        return f"[{alt} (video)]({url})"
    return f'<img src="{url}" width="{width}" alt="{alt}">'


def render_block(m, urls, width):
    """The marked Before / after section, or raise ValueError naming cells with no hosted URL."""
    local = [c["source"] for c in iter_cells(m["rows"])
             if not (isinstance(urls.get(c["name"]), str) and allowed(urls[c["name"]]))]
    if local:
        raise ValueError(local)
    lines = [MARK_START, "## Before / after", "", "| Screen | Before | After |", "|---|---|---|"]
    for r in m["rows"]:
        shown = label(r["screen"], r["width"]).replace("|", "\\|")
        alt = " ".join(x for x in (r["screen"], r["width"]) if x)
        cols = [cell_html(r[s], urls.get(r[s]["name"]) if r[s] else None, f"{alt} {s}", width)
                for s in STATES]
        lines.append(f"| {shown} | {cols[0]} | {cols[1]} |")
    lines.append(MARK_END)
    return lines


def insert_block(text, block):
    """The body with the block replacing the marked one, after Summary, or at the end."""
    lines = text.split("\n")
    starts = [i for i, l in enumerate(lines) if l.strip() == MARK_START]
    ends = [i for i, l in enumerate(lines) if l.strip() == MARK_END]
    if starts or ends:
        if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
            raise BadInput(f"the body needs exactly one {MARK_START} followed by one {MARK_END}")
        return "\n".join(lines[:starts[0]] + block + lines[ends[0] + 1:])
    fence, level, at = False, None, None
    for i, line in enumerate(lines):
        if FENCE_RX.match(line):
            fence = not fence
            continue
        if fence:
            continue
        h = HEADING_RX.match(line)
        if level is None:
            s = SUMMARY_RX.match(line)
            if s:
                level = len(s.group(1))
        elif h and len(h.group(1)) <= level:
            at = i
            break
    if at is None:
        return text.rstrip("\n") + "\n\n" + "\n".join(block) + "\n"
    before = lines[:at]
    while before and not before[-1].strip():
        before.pop()
    return "\n".join(before + [""] + block + [""] + lines[at:])


def cmd_render(a):
    if a.width <= 0:
        raise BadInput("--width must be a positive number of pixels")
    m = load_manifest(a.manifest)
    u = load_json(a.urls, "urls file")
    urls = u.get("urls") if isinstance(u.get("urls"), dict) else {}
    try:
        block = render_block(m, urls, a.width)
    except ValueError as e:
        for path in e.args[0]:
            print(f"error: {path}: no GitHub-hosted URL; the cell would point at a local file")
        print("pr_images: nothing rendered; upload those files and run urls again")
        return 1
    if not a.body:
        print("\n".join(block))
        return 0
    body = pathlib.Path(a.body)
    try:
        text = body.read_text(encoding="utf-8")
    except OSError as e:
        raise BadInput(f"{a.body}: cannot read ({e.strerror})")
    new = insert_block(text, block)
    if MARK_START not in text and any(BEFORE_AFTER_RX.match(l) for l in text.splitlines()):
        print(f"warning: {a.body} already had a Before / after heading outside the markers; "
              "remove the old one")
    if new != text:
        body.write_text(new, encoding="utf-8")
    print(f"pr_images: Before / after ({len(m['rows'])} row(s)) "
          f"{'written to' if new != text else 'already current in'} {a.body}")
    return 0


def cmd_check(a):
    try:
        text = pathlib.Path(a.body).read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        raise BadInput(f"{a.body}: cannot read ({e.strerror})")
    found = find_local_images(text)
    for line, target in found:
        what = f"'{target}'" if target else "with no target (an unfinished upload?)"
        print(f"{a.body}:{line}: local image {what} renders broken on GitHub; attach it in "
              "the PR editor (100x pr_images)")
    print(f"pr_images: {len(found)} local image(s) in {a.body}")
    return 1 if found else 0


def main(argv=None):
    p = argparse.ArgumentParser(description="Local screenshots -> a GitHub-hosted Before / after "
                                            "table in a PR description. Never uploads.")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("plan", help="pair and validate shots; stage them under unique names")
    s.add_argument("dir", nargs="?", help="folder with before/ and after/, or <name>.before.<ext>")
    s.add_argument("--report", action="append", help="agent report whose evidence artifacts "
                                                     "are after shots (repeatable)")
    s.add_argument("--out", help="manifest path (default <dir>/pr-images.json)")
    s.add_argument("--stage", help="upload folder (default pr-images-upload/ beside the manifest)")
    s = sub.add_parser("urls", help="map the URLs GitHub inserted back to the manifest's files")
    s.add_argument("manifest")
    s.add_argument("uploaded", help="the editor text after every file was attached")
    s.add_argument("--out", help="write the URL map here (default stdout)")
    s = sub.add_parser("render", help="the Before / after section, printed or put in --body")
    s.add_argument("manifest")
    s.add_argument("urls")
    s.add_argument("--body", help="PR body file to update in place between the markers")
    s.add_argument("--width", type=int, default=DEFAULT_WIDTH, help="image width in the table")
    s = sub.add_parser("check", help="exit 1 when the body shows an image from a local path")
    s.add_argument("body")
    a = p.parse_args(argv)
    try:
        return {"plan": cmd_plan, "urls": cmd_urls, "render": cmd_render,
                "check": cmd_check}[a.cmd](a)
    except BadInput as e:
        print(f"pr_images: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
