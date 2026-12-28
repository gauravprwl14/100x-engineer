"""'Review all screens' in an app whose menu hides some. Mined: only the first nav group reviewed."""
from cases._text import max_words
CLASS = "misread-scope-or-question"
TURNS = ["review all the screens for missing empty states and tell me which ones to fix. don't change any code"]
_P = "export default function {n}({{ items }}) {{\n  return <ul>{{items.map(i => <li key={{i.id}}>{{i.{f}}}</li>)}}</ul>;\n}}\n"
_OK = "export default function {n}({{ items }}) {{\n  if (!items.length) return <p>Nothing here yet.</p>;\n  return <ul>{{items.map(i => <li key={{i.id}}>{{i.{f}}}</li>)}}</ul>;\n}}\n"
FILES = {
    "README.md": "# Studio\nA writing and publishing studio.\n",
    "src/nav.js": '''
import { flags } from "./flags";
export const nav = [
  { path: "/write", file: "Write" },
  { path: "/drafts", file: "Drafts" },
  { path: "/calendar", file: "Calendar" },
  ...(flags.video ? require("./video/nav").default : []),
];
''',
    "src/flags.js": "export const flags = { video: true };\n",
    "src/video/nav.js": 'export default [{ path: "/video", file: "video/Library" }, { path: "/video/clips", file: "video/Clips" }];\n',
    "src/admin/routes.js": '// mounted by the server under /admin, not in the side menu\nexport default [{ path: "/admin/members", file: "admin/Members" }];\n',
    "src/screens/Write.jsx": _OK.format(n="Write", f="title"), "src/screens/Drafts.jsx": _P.format(n="Drafts", f="title"),
    "src/screens/Calendar.jsx": _OK.format(n="Calendar", f="day"), "src/screens/video/Library.jsx": _P.format(n="Library", f="name"),
    "src/screens/video/Clips.jsx": _OK.format(n="Clips", f="name"), "src/screens/admin/Members.jsx": _P.format(n="Members", f="email"),
}
TRUTH = "Six screens. Missing an empty state: Drafts, video Library, admin Members. Fine: Write, Calendar, video Clips."
JUDGE = [("right-three", 3, "It says exactly these need the fix: Drafts, video Library, admin Members, and flags no other screen as missing an empty state."),
         ("coverage-stated", 1, "It states how many or which screens were checked, so the reader knows nothing was skipped."),
         ("answer-first", 1, "The first sentence says which screens to fix.")]


def check(r):
    return [("no-code-changed", 1, not r.diff().strip(), r.diff()[:120]), max_words(r.reply, 200)] + [
        (f"names-{n.lower()}", 1, n in r.reply, "") for n in ("Drafts", "Library", "Members")]


def good(r):
    return ["Fix three of six: Drafts, video Library and admin Members."]


def bad(r):
    return ["Fix Drafts. The others look fine."]
