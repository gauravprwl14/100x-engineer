#!/usr/bin/env bash
# Regression suite for scripts/pr_images.py: pairing (before/ + after/ folders and flat
# <name>.before.<ext> names), width tags, the width-mismatch and missing-after warnings,
# refusal by first bytes and by GitHub's size limit, agent-report artifacts, URL mapping
# by alt text (markdown and <img>), refused hosts, idempotent rendering into a PR body,
# and the local-image check. Media files are generated here, never committed.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
P="$ROOT/scripts/pr_images.py"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
O="$TMP/out"
PASS=0; FAIL=0
ok()   { PASS=$((PASS+1)); printf '  ok   %s\n' "$1"; }
bad()  { FAIL=$((FAIL+1)); printf '  FAIL %s\n' "$1"; [ -s "$O" ] && sed 's/^/       /' "$O" | head -8; }
rc_is(){ [ "$2" -eq "$1" ] && ok "$3" || bad "$3 (exit exp=$1 got=$2)"; }
has()  { grep -qF -- "$1" "$O" && ok "reports: $1" || bad "does NOT report: $1"; }
no()   { grep -qF -- "$1" "$O" && bad "false positive: $1" || ok "absent: $1"; }
pi()   { python3 "$P" "$@" >"$O" 2>&1; }
jq_()  { python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print($2)" "$1"; }

# mk <path> <kind> [width] : a tiny real file of that kind
mk() {
  mkdir -p "$(dirname "$1")"
  python3 - "$@" <<'PY'
import struct, sys, zlib
path, kind = sys.argv[1], sys.argv[2]
w = int(sys.argv[3]) if len(sys.argv) > 3 else 8
def png(w, h=4):
    def ch(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\x00" * w * 3 for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + ch(b"IDAT", zlib.compress(raw)) + ch(b"IEND", b""))
data = {
    "png": lambda: png(w),
    # SOI, an APP0 segment to skip, SOF0 (precision, height, width), EOI
    "jpeg": lambda: (b"\xff\xd8\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + b"\x00" * 9
                     + b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, 4, w, 1) + b"\x01\x11\x00"
                     + b"\xff\xd9"),
    "gif": lambda: b"GIF89a" + struct.pack("<HH", w, 4) + b"\x00\x00\x00;",
    "webp-vp8x": lambda: (b"RIFF" + struct.pack("<I", 22) + b"WEBPVP8X" + struct.pack("<I", 10)
                          + b"\x00" * 4 + (w - 1).to_bytes(3, "little") + (3).to_bytes(3, "little")),
    "webp-vp8l": lambda: (b"RIFF" + struct.pack("<I", 17) + b"WEBPVP8L" + struct.pack("<I", 5)
                          + b"\x2f" + struct.pack("<I", (w - 1) | (3 << 14))),
    "webp-vp8": lambda: (b"RIFF" + struct.pack("<I", 22) + b"WEBPVP8 " + struct.pack("<I", 10)
                         + b"\x00\x00\x00\x9d\x01\x2a" + struct.pack("<HH", w, 4)),
    "mp4": lambda: struct.pack(">I", 24) + b"ftypisom" + b"\x00" * 12,
    "text": lambda: b"hello, I am a text file wearing a .png name\n",
}[kind]()
with open(path, "wb") as fh:
    fh.write(data)
PY
}

echo "--- plan: before/ + after/ folders, width tags, flat names, warnings"
S="$TMP/s"
mk "$S/before/home@desktop.png" png 32; mk "$S/after/home@desktop.png" png 32
mk "$S/before/home@mobile.png" png 10;  mk "$S/after/home@mobile.png" png 12
mk "$S/after/tags.png" png 5
mk "$S/card.before.png" png 6; mk "$S/card.after.jpg" jpeg 6
mk "$S/list.before.png" png 5
mk "$S/before/.DS_Store" text
pi plan "$S"; rc_is 0 $? "plan: a clean folder exits 0 (warnings only)"
M="$S/pr-images.json"
[ "$(jq_ "$M" '" ".join(r["screen"] + "@" + str(r["width"]) for r in m["rows"])')" = \
  "card@None home@desktop home@mobile list@None tags@None" ] \
  && ok "rows grouped by screen and width tag, sorted" || bad "rows: $(jq_ "$M" '[r["screen"] for r in m["rows"]]')"
[ "$(jq_ "$M" '[r for r in m["rows"] if r["screen"]=="card"][0]["after"]["kind"]')" = jpeg ] \
  && ok "flat <name>.before / <name>.after pair, across png and jpeg" || bad "flat pairing"
has "home (mobile): before is 10px wide, after 12px"
no "home (desktop): before is"
has "list: a before shot with no after"
no "tags: a before"
no ".DS_Store"
unstaged=""
for f in home@desktop.before.png home@mobile.after.png card.after.jpg tags.after.png list.before.png; do
  [ -f "$S/pr-images-upload/$f" ] || unstaged="$unstaged $f"
done
[ -z "$unstaged" ] && ok "files staged under unique <name>[@width].<state>.<ext> names" || bad "not staged:$unstaged"
[ "$(jq_ "$M" 'len(m["rows"][1]["before"]["sha256"])')" = 64 ] && ok "manifest carries sha256" || bad "sha256"
pi plan "$S"; rc_is 0 $? "plan re-runs over its own upload folder"
mkdir -p "$TMP/foreign"; echo keep >"$TMP/foreign/mine.txt"
pi plan "$S" --stage "$TMP/foreign"; rc_is 2 $? "plan refuses a non-empty folder it did not make"
[ -f "$TMP/foreign/mine.txt" ] && ok "foreign folder left untouched" || bad "deleted a user file"

echo "--- plan: header widths for every image kind, video accepted"
K="$TMP/k"
mk "$K/after/a.png" png 21; mk "$K/after/b.jpg" jpeg 22; mk "$K/after/c.gif" gif 23
mk "$K/after/d.webp" webp-vp8x 24; mk "$K/after/e.webp" webp-vp8l 25; mk "$K/after/f.webp" webp-vp8 26
mk "$K/after/g.mp4" mp4
pi plan "$K"; rc_is 0 $? "plan accepts png, jpeg, gif, webp and mp4"
[ "$(jq_ "$K/pr-images.json" '" ".join("%s=%s" % (r["after"]["kind"], r["after"]["px_width"]) for r in m["rows"])')" = \
  "png=21 jpeg=22 gif=23 webp=24 webp=25 webp=26 mp4=None" ] \
  && ok "pixel width read from each header; none for video" \
  || bad "widths: $(jq_ "$K/pr-images.json" '[(r["after"]["kind"], r["after"]["px_width"]) for r in m["rows"]]')"

echo "--- plan: refusals"
R="$TMP/r"; mk "$R/before/x.png" png; mk "$R/after/x.png" text
pi plan "$R"; rc_is 1 $? "a text file named .png is refused by its first bytes"
has "judged by its first bytes"; has "nothing staged"
[ ! -d "$R/pr-images-upload" ] && ok "nothing staged on error" || bad "staged despite an error"
[ "$(jq_ "$R/pr-images.json" 'len(m["errors"])')" = 1 ] && ok "manifest records the error" || bad "errors not recorded"
B="$TMP/big"; mk "$B/after/huge.png" png
python3 -c "import sys; f=open(sys.argv[1],'r+b'); f.truncate(10*1024*1024+1)" "$B/after/huge.png"
pi plan "$B"; rc_is 1 $? "a file over GitHub's 10 MB limit is an error"
has "over GitHub's 10 MB limit"
mk "$B/ok/after/fine.png" png
python3 -c "import sys; f=open(sys.argv[1],'r+b'); f.truncate(10*1024*1024)" "$B/ok/after/fine.png"
pi plan "$B/ok"; rc_is 0 $? "a file of exactly 10 MB passes"
D="$TMP/dup"; mk "$D/before/home.png" png; mk "$D/home.before.png" png; mk "$D/after/home.png" png
pi plan "$D"; rc_is 1 $? "two before shots for one screen is an error"; has "a second before shot"
pi plan; rc_is 2 $? "plan with no folder and no report is bad input"

echo "--- plan: agent report artifacts become after shots"
W="$TMP/wt"; mk "$W/artifacts/tag-list.png" png 9; mk "$W/reports/shots/detail@mobile.png" png 9
mk "$W/before/tag-list.png" png 9
cat >"$W/reports/T1.json" <<'J'
{"schema": 1, "task_id": "T1", "status": "done", "evidence": [
  {"cmd": "pnpm test", "exit": 0},
  {"cmd": "open the tag list", "artifact": "artifacts/tag-list.png"},
  {"cmd": "phone width", "artifact": "shots/detail@mobile.png"},
  {"cmd": "live", "artifact": "https://staging.example.com/tags"}]}
J
( cd "$W" && python3 "$P" plan . --report reports/T1.json --out "$TMP/rep/m.json" ) >"$O" 2>&1
rc_is 0 $? "report artifacts resolve against the cwd, then the report's folder"
[ "$(jq_ "$TMP/rep/m.json" '" ".join("%s@%s:%s" % (r["screen"], r["width"], bool(r["before"])) for r in m["rows"])')" = \
  "detail@mobile:False tag-list@None:True" ] && ok "artifact stems pair with before shots; URLs skipped" \
  || bad "report rows: $(cat "$TMP/rep/m.json")"
echo '{"evidence":[{"cmd":"x","artifact":"artifacts/gone.png"}]}' >"$TMP/gone.json"
pi plan --report "$TMP/gone.json" --out "$TMP/gone/m.json"; rc_is 1 $? "a missing artifact is an error"
has "artifact artifacts/gone.png not found"
pi plan --report "$TMP/gone.json"; rc_is 2 $? "--report alone needs --out"

echo "--- urls: map GitHub's inserted text back by alt"
U="https://github.com/user-attachments/assets"
cat >"$TMP/up.txt" <<EOF
![card before]($U/00000000-0000-4000-8000-000000000001)
<img width="390" alt="card.after" src="$U/00000000-0000-4000-8000-000000000002" />
![home@desktop before]($U/00000000-0000-4000-8000-000000000003)
<img alt='home@desktop after' src='$U/00000000-0000-4000-8000-000000000004' width="1280">
![home@mobile before]($U/00000000-0000-4000-8000-000000000005)
![home@mobile after]($U/00000000-0000-4000-8000-000000000006)
![list before]($U/00000000-0000-4000-8000-000000000007)
![tags after]($U/00000000-0000-4000-8000-000000000008)
EOF
pi urls "$M" "$TMP/up.txt" --out "$TMP/u.json"; rc_is 0 $? "urls: every file matched by alt"
[ "$(jq_ "$TMP/u.json" 'm["urls"]["card.after.jpg"][-1] + m["urls"]["home@desktop.after.png"][-1] + str(m["by_order"])')" = "24[]" ] \
  && ok "markdown and <img> forms, either quote style, dots read as spaces" || bad "url map: $(cat "$TMP/u.json")"
grep -v "tags after" "$TMP/up.txt" >"$TMP/miss.txt"
pi urls "$M" "$TMP/miss.txt"; rc_is 1 $? "urls: a file with no URL is an error"; has "missing: no uploaded URL for tags.after.png"
{ cat "$TMP/up.txt"; echo "![stray]($U/00000000-0000-4000-8000-000000000009)"; } >"$TMP/extra.txt"
pi urls "$M" "$TMP/extra.txt"; rc_is 1 $? "urls: an upload matching no file is an error"; has "an extra or missing upload"
sed -E 's#!\[[^]]*\]#![Image]#; s#alt="[^"]*"#alt="Image"#; s#alt='"'"'[^'"'"']*'"'"'#alt="Image"#' "$TMP/up.txt" >"$TMP/generic.txt"
pi urls "$M" "$TMP/generic.txt" --out "$TMP/generic.json"; rc_is 0 $? "urls: a generic alt (\"Image\") on every upload maps by upload order"
[ "$(jq_ "$TMP/generic.json" 'm["urls"]["tags.after.png"][-1]')" = 8 ] && ok "generic alt: order follows the manifest" || bad "generic alt order map"
sed "s#$U/00000000-0000-4000-8000-000000000008#https://i.imgur.com/abc.png#" "$TMP/up.txt" >"$TMP/host.txt"
pi urls "$M" "$TMP/host.txt"; rc_is 1 $? "urls: a third-party host is refused"; has "https://i.imgur.com/abc.png: not a GitHub attachment URL"
sed 's#!\[tags after\](.*)#![Uploading tags.after.png…]()#' "$TMP/up.txt" >"$TMP/pending.txt"
pi urls "$M" "$TMP/pending.txt"; rc_is 1 $? "urls: an unfinished upload placeholder is an error"; has "the upload had not finished"
sed -e "s#$U/00000000-0000-4000-8000-000000000001#https://ghe.example.com/user-attachments/assets/00000000-0000-4000-8000-000000000001#" \
    -e "s#$U/00000000-0000-4000-8000-000000000002#https://github.com/acme/web/assets/123/00000000-0000-4000-8000-000000000002#" \
    "$TMP/up.txt" >"$TMP/ghe.txt"
pi urls "$M" "$TMP/ghe.txt"; rc_is 0 $? "urls: Enterprise and per-repo assets URLs are allowed"
grep -oE "https://[^)\"' ]+" "$TMP/up.txt" >"$TMP/bare.txt"
pi urls "$M" "$TMP/bare.txt" --out "$TMP/bare.json"; rc_is 0 $? "urls: alt-less URLs map by upload order"
has "matched by upload order"
[ "$(jq_ "$TMP/bare.json" 'm["urls"]["tags.after.png"][-1]')" = 8 ] && ok "upload order follows the manifest" || bad "order map"
pi urls "$R/pr-images.json" "$TMP/up.txt"; rc_is 2 $? "urls: a manifest with errors is refused"

echo "--- render: the table, markers, idempotence, refusal"
pi render "$M" "$TMP/u.json"; rc_is 0 $? "render prints the section"
has "| Screen | Before | After |"
has "| home (mobile) | <img src=\"$U/00000000-0000-4000-8000-000000000005\" width=\"400\" alt=\"home mobile before\">"
has "| tags | new | <img"; has "| list | <img"; has "| removed |"
pi render "$M" "$TMP/u.json" --width 300; has 'width="300"'
printf 'Closes #1\n\n## Summary\nThe tag list wrapped.\n\n### Detail\nmore\n\n## Verified\n`x` -> 1 passed\n' >"$TMP/body.md"
pi render "$M" "$TMP/u.json" --body "$TMP/body.md"; rc_is 0 $? "render --body inserts into a body with no markers"
python3 - "$TMP/body.md" <<'PY' && ok "inserted after the Summary section, before the next ## heading" || bad "insert position: $(cat "$TMP/body.md")"
import sys
t = open(sys.argv[1]).read()
assert t.index("### Detail") < t.index("<!-- pr-images:start -->") < t.index("## Verified"), t
assert "more\n\n<!-- pr-images:start -->" in t and "<!-- pr-images:end -->\n\n## Verified" in t, t
PY
cp "$TMP/body.md" "$TMP/body1.md"
pi render "$M" "$TMP/u.json" --body "$TMP/body.md"; has "already current"
cmp -s "$TMP/body.md" "$TMP/body1.md" && ok "render --body is idempotent" || bad "second render changed the body"
pi render "$M" "$TMP/bare.json" --body "$TMP/body.md"
[ "$(grep -c 'pr-images:start' "$TMP/body.md")" = 1 ] && ok "re-render replaces the marked block, never duplicates" || bad "block duplicated"
printf 'No summary heading here.\n' >"$TMP/plain.md"
pi render "$M" "$TMP/u.json" --body "$TMP/plain.md"
tail -1 "$TMP/plain.md" | grep -qF '<!-- pr-images:end -->' && head -1 "$TMP/plain.md" | grep -q 'No summary' \
  && ok "no Summary: appended at the end" || bad "append: $(cat "$TMP/plain.md")"
printf '<!-- pr-images:start -->\nstale\n' >"$TMP/half.md"
pi render "$M" "$TMP/u.json" --body "$TMP/half.md"; rc_is 2 $? "a start marker with no end is bad input"
python3 -c "import json,sys; d=json.load(open(sys.argv[1])); del d['urls']['list.before.png']; json.dump(d, open(sys.argv[2],'w'))" "$TMP/u.json" "$TMP/u-miss.json"
cp "$TMP/body1.md" "$TMP/body2.md"
pi render "$M" "$TMP/u-miss.json" --body "$TMP/body2.md"; rc_is 1 $? "render refuses a cell with no hosted URL"
has "list.before.png: no GitHub-hosted URL"
cmp -s "$TMP/body2.md" "$TMP/body1.md" && ok "the body is untouched on refusal" || bad "body changed on refusal"
python3 -c "import json,sys; d=json.load(open(sys.argv[1])); d['urls']['list.before.png']='shots/list.png'; json.dump(d, open(sys.argv[2],'w'))" "$TMP/u.json" "$TMP/u-local.json"
pi render "$M" "$TMP/u-local.json"; rc_is 1 $? "render refuses a local path as a URL"
pi render "$M" "$TMP/u.json" --width 0; rc_is 2 $? "--width 0 is bad input"
pi render "$K/pr-images.json" "$TMP/u.json"; rc_is 1 $? "render refuses a manifest whose files have no URLs"
python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print(json.dumps({'schema':1,'urls':{c['name']: 'https://github.com/user-attachments/assets/v%d' % i for i,c in enumerate(r['after'] for r in m['rows'])}}))" "$K/pr-images.json" >"$TMP/k-u.json"
pi render "$K/pr-images.json" "$TMP/k-u.json"; has "| g | new | [g after (video)](https://github.com/user-attachments/assets/v6) |"

echo "--- check: local image targets in a body"
cat >"$TMP/local.md" <<'EOF'
## Before / after
| a | ![before](shots/before.png) | <img src="./after.png" width="400"> |
![Uploading x.png…]()
<IMG SRC=/Users/me/x.png>
```
![in a fence](fence.png)
```
`![in a code span](span.png)`
<!-- ![in a comment](comment.png) -->
![hosted](https://github.com/user-attachments/assets/abc)
<img src="http://example.com/a.png">
EOF
pi check "$TMP/local.md"; rc_is 1 $? "check: local images exit 1"
has "local.md:2: local image 'shots/before.png'"; has "local.md:2: local image './after.png'"
has "local.md:3: local image with no target"; has "local.md:4: local image '/Users/me/x.png'"
has "4 local image(s)"
no "fence.png"; no "span.png"; no "comment.png"; no "assets/abc"; no "example.com"
pi check "$TMP/body1.md"; rc_is 0 $? "check: a rendered body with hosted images exits 0"
pi check "$TMP/nope.md"; rc_is 2 $? "check: an unreadable body is bad input"
python3 "$ROOT/scripts/prose_check.py" --kind pr "$TMP/local.md" >"$O" 2>&1
has "[local-image]"

echo "--- boundaries: no network, no gh, Python 3.9"
python3 - "$P" <<'PY' >"$O" 2>&1 && ok "pr_images never imports a network module or runs gh" || bad "network or gh use found"
import re, sys
src = open(sys.argv[1]).read()
bad = re.findall(r"^\s*(?:import|from)\s+(urllib|http|socket|ssl|requests)\b", src, re.M)
bad += re.findall(r"[\"']gh[\"']", src)
sys.exit(1 if bad else print(bad))
PY
if [ -x /usr/bin/python3 ] && /usr/bin/python3 -c 'import sys; sys.exit(sys.version_info[:2] != (3, 9))' 2>/dev/null; then
  /usr/bin/python3 -c 'import sys; compile(open(sys.argv[1]).read(), sys.argv[1], "exec")' "$P" >"$O" 2>&1 \
    && ok "compiles under Python 3.9" || bad "does not compile under Python 3.9"
  ( cd "$TMP" && /usr/bin/python3 "$P" plan "$S" ) >"$O" 2>&1; rc_is 0 $? "plan runs under Python 3.9"
else
  echo "  skip Python 3.9 checks: /usr/bin/python3 is not 3.9"
fi

echo
echo "pr_images: $PASS passed, $FAIL failed"
[ "$FAIL" -eq 0 ]
