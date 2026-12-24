#!/usr/bin/env python3
"""Warn about the defects in an HTML page that a program can decide reliably.

    artifact_check.py page.html [more.html ...]

Checks: a title and an h1 exist; a short lead paragraph comes before the first
section (the first h2); no paragraph or list item over MAX_PARAGRAPH words; a page
over NAV_WORDS words has in-page navigation; no unedited template text; and, when a
.100x.json lists `artifact_glossary` terms, none is used before it is defined.

Text in script, style, template and svg is ignored. Every finding is a warning (exit
0): the checks look at structure and leftovers and cannot judge whether the page is
clear, true or useful. Exit 2 means a file could not be read. Python stdlib only.
"""
import argparse, json, pathlib, re, sys
from html.parser import HTMLParser

MAX_PARAGRAPH = 90
MAX_LEAD = 60
MIN_LEAD = 5
NAV_WORDS = 1500
NAV_LINKS = 2
MAX_BYTES = 2 * 1024 * 1024
CJK_CHARS_PER_WORD = 2
MAX_TERM = 40
CONFIG_NAME = ".100x.json"
GLOSSARY_KEY = "artifact_glossary"
NOTE = ("It checks structure and leftover template text only; it cannot judge whether "
        "the page is clear or right.")

SKIP = {"script", "style", "template", "svg", "noscript"}
MAX_DEPTH = 200
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "source", "track", "wbr"}
BLOCKS = {"address", "article", "aside", "blockquote", "body", "caption", "dd", "details",
          "dialog", "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
          "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "html", "li", "main", "nav",
          "ol", "p", "pre", "section", "summary", "table", "tbody", "td", "th", "thead",
          "title", "tr", "ul"}
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
PROSE = {"p", "li", "blockquote", "dd", "div"}
LEAD_TAGS = {"p", "div", "blockquote", "header"}
# Leftovers a generator never writes on purpose.
ALWAYS_TEMPLATE = {"a line of text", "your title here", "your text here"}
CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")


def count_words(text):
    cjk = len(CJK.findall(text))
    latin = sum(1 for w in CJK.sub(" ", text).split() if any(c.isalnum() for c in w))
    return latin + cjk // CJK_CHARS_PER_WORD


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.buf = []
        self.plain = []          # the same text without code, for template and term checks
        self.segments = []       # (tag, text, plain text, inside nav)
        self.defined = {}        # term (lower) -> index of the segment defining it
        self.links = set()
        self.tablist = self.has_nav = False
        self.nav_content = 0

    def flush(self):
        text = " ".join("".join(self.buf).split())
        if text:
            tag = next((t for t in reversed(self.stack) if t in BLOCKS), "body")
            self.segments.append((tag, text, " ".join("".join(self.plain).split()),
                                  "nav" in self.stack))
        self.buf, self.plain = [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in BLOCKS:
            self.flush()
        if tag == "nav":
            self.has_nav = True
        if "nav" in self.stack:
            self.nav_content += 1
        href = a.get("href") or ""
        if tag == "a" and len(href) > 1 and href.startswith("#"):
            self.links.add(href)
        if a.get("role") == "tablist":
            self.tablist = True
        if tag == "abbr" and a.get("title"):
            self.stack.append("abbr[title]")
            return
        if tag not in VOID and len(self.stack) < MAX_DEPTH:  # unclosed tags must not go quadratic
            self.stack.append(tag)
        elif tag == "br":
            self.handle_data(" ")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        names = [t.split("[")[0] for t in self.stack]
        if tag not in names:
            return
        if tag in BLOCKS:
            self.flush()
        del self.stack[len(names) - 1 - names[::-1].index(tag):]

    def handle_data(self, data):
        if SKIP.intersection(self.stack):
            return
        if {"dfn", "dt", "abbr[title]"}.intersection(self.stack):
            term = " ".join(data.split()).lower().rstrip(":")
            if term:
                self.defined.setdefault(term, len(self.segments))
        self.buf.append(data)
        if not {"code", "pre", "kbd", "samp"}.intersection(self.stack):
            self.plain.append(data)

    def close(self):
        super().close()
        self.flush()


def glossary(starts, notes):
    """Terms from every .100x.json above each start directory, parents first: a nearer
    file adds to the list and never replaces it."""
    terms, seen = [], set()
    for start in starts:
        start = pathlib.Path(start).resolve()
        for folder in reversed([start] + list(start.parents)):
            cfg = folder / CONFIG_NAME
            if cfg in seen or not cfg.is_file():
                continue
            seen.add(cfg)
            try:
                data = json.loads(cfg.read_text(encoding="utf-8"))
                listed = data.get(GLOSSARY_KEY, [])
            except (OSError, ValueError, AttributeError):
                notes.append(f"{cfg}: not a readable JSON object; glossary skipped")
                continue
            if not isinstance(listed, list) or not all(isinstance(t, str) for t in listed):
                notes.append(f"{cfg}: \"{GLOSSARY_KEY}\" must be a list of strings; skipped")
                continue
            terms += [t.strip() for t in listed if 0 < len(t.strip()) <= MAX_TERM]
    return list(dict.fromkeys(terms))


def excerpt(text):
    words = text.split()
    return " ".join(words[:6])[:60] + ("..." if len(words) > 6 else "")


def template_text(page):
    found = []
    for tag, _, plain, _ in page.segments:
        low = plain.lower().rstrip(".")
        if "lorem ipsum" in low:
            found.append("lorem ipsum")
        elif low in ALWAYS_TEMPLATE or (low == "heading" and tag in HEADINGS):
            found.append(plain)
    return list(dict.fromkeys(found))


def undefined_terms(page, terms):
    out = []
    for term in terms:
        esc = re.escape(term)
        use = re.compile(r"(?<![A-Za-z0-9_])" + esc + r"(?:e?s)?(?![A-Za-z0-9_])", re.I)
        gloss = re.compile(r"[(（]\s*" + esc + r"s?\s*[)）]|" + esc + r"s?\s*[(（]", re.I)
        for i, (tag, _, plain, in_nav) in enumerate(page.segments):
            if in_nav or tag == "title" or tag in HEADINGS or not use.search(plain):
                continue
            at = page.defined.get(term.lower())
            if (at is None or at > i) and not gloss.search(plain):
                out.append(term)
            break
    return out


def parse(html):
    page = Page()
    page.feed(html)
    page.close()
    return page


def check(html, terms=(), has_title=False):
    """[(check id, message)] for one page. `has_title`: the publisher sets the title."""
    page = parse(html)
    segs = page.segments
    out = []
    if not has_title and not any(s[0] == "title" for s in segs):
        out.append(("title", "no <title>"))
    if not any(s[0] == "h1" for s in segs):
        out.append(("h1", "no <h1> with text"))
    first = next((i for i, s in enumerate(segs) if s[0] == "h2"), None)
    if first is not None and not any(
            s[0] in LEAD_TAGS and not s[3] and MIN_LEAD <= count_words(s[1]) <= MAX_LEAD
            for s in segs[:first]):
        out.append(("lead", f"no short paragraph ({MIN_LEAD}-{MAX_LEAD} words) before the "
                            "first section: put the answer there"))
    for tag, text, plain, _ in segs:
        n = count_words(plain)
        if tag in PROSE and n > MAX_PARAGRAPH:
            out.append(("long-paragraph", f"{n} words (limit {MAX_PARAGRAPH}): "
                                          f"\"{excerpt(text)}\""))
    total = sum(count_words(s[1]) for s in segs if s[0] != "title")
    navigable = (len(page.links) >= NAV_LINKS or page.tablist
                 or (page.has_nav and not page.nav_content))
    if total > NAV_WORDS and not navigable:
        out.append(("nav", f"about {total} words and no in-page navigation (links to #sections)"))
    for t in template_text(page):
        out.append(("template-text", f"unedited template text: \"{excerpt(t)}\""))
    for t in undefined_terms(page, terms):
        out.append(("undefined-term", f"'{t}' is used before it is defined (<dfn>, <dt>, "
                                      "<abbr title>, or a gloss in brackets)"))
    return out


def read_page(path):
    path = pathlib.Path(path)
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"larger than {MAX_BYTES} bytes")
    return path.read_text(encoding="utf-8", errors="replace")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="+", help="HTML pages to check")
    args = ap.parse_args()
    rc, total, notes = 0, 0, []
    for name in args.files:
        try:
            html = read_page(name)
        except (OSError, ValueError) as e:
            print(f"artifact_check: {name}: {e}", file=sys.stderr)
            rc = 2
            continue
        terms = glossary([pathlib.Path.cwd(), pathlib.Path(name).resolve().parent], notes)
        for cid, msg in check(html, terms):
            print(f"  WARN  {name}: [{cid}] {msg}")
            total += 1
    for n in dict.fromkeys(notes):
        print(f"  NOTE  {n}")
    if rc == 0:
        print(f"artifact_check: {total} warnings. {NOTE}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
