/* 100x flow player: the reducer and both renderers (light step cards, heavy animated player)
   for a page written by `100x flow build`. Vanilla JS, no dependencies, no network. The
   scenario arrives as JSON in #flow-data; rendering is a function of the reduced state, so
   Back, deep links (#<scenario>.<step>) and the before/after toggle replay nothing by hand. */
(function () {
"use strict";

/* ============ reducer: mirrors scripts/flow.py reduce_scenario (tests/flow/states.json) ============ */

const TIME_UNITS_MS = { ms: 1, s: 1000, min: 60000, h: 3600000 };
const DEFAULT_READ_VAR = "read";
const ONE_PLACEHOLDER = /^\{\{\s*([^}]*?)\s*\}\}$/;
// flow.py AT_RX: a path may hold '@' (packages/@scope/x.ts); only a trailing @<7-40 hex> is the revision.
const AT_RX = /^([^:]+):([1-9][0-9]*)(?:@([0-9a-f]{7,40}))?$/;
function parseAt(at) {
  const m = typeof at === "string" ? AT_RX.exec(at) : null;
  return m ? { path: m[1], line: m[2], rev: m[3] || null } : null;
}

class ReduceError extends Error {}

const own = (o, k) => o != null && Object.prototype.hasOwnProperty.call(o, k);
const get = (o, k) => (own(o, k) ? o[k] : null);
const clone = x => JSON.parse(JSON.stringify(x));
const same = (a, b) => JSON.stringify(a === undefined ? null : a) === JSON.stringify(b === undefined ? null : b);
// Keys come from the scenario; defineProperty keeps a key such as "__proto__" an ordinary key.
function put(o, k, v) { Object.defineProperty(o, k, { value: v, enumerable: true, writable: true, configurable: true }); }

function scenarioIndex(doc) { const m = Object.create(null); for (const s of doc.scenarios) put(m, s.id, s); return m; }

function effectiveSteps(sid, scenarios, seen) {
  seen = seen || [];
  if (seen.includes(sid)) throw new ReduceError("branch cycle: " + seen.concat([sid]).join(" -> "));
  const s = scenarios[sid];
  const mine = s.steps.map((step, index) => ({ step, origin: sid, index }));
  if (!s.branch) return mine;
  const parent = effectiveSteps(s.branch.from, scenarios, seen.concat([sid]));
  if (s.branch.at > parent.length) {
    throw new ReduceError(`scenario ${sid}: branch.at ${s.branch.at} is past the ${parent.length} step(s) of ${s.branch.from}`);
  }
  return parent.slice(0, s.branch.at).concat(mine);
}

function initialState(doc) {
  const init = doc.initial || {}, caches0 = init.caches || {}, stores0 = init.stores || {};
  const st = { clock_ms: 0, queues: {}, workers: {}, caches: {}, stores: {}, vars: {}, counters: {}, failed: [] };
  for (const n of doc.nodes) {
    if (n.role === "queue") put(st.queues, n.id, []);
    else if (n.role === "worker") put(st.workers, n.id, new Array(n.slots || 1).fill(null));
    else if (n.role === "cache") {
      const c = {}, kv = get(caches0, n.id) || {};
      for (const k of Object.keys(kv)) put(c, k, { v: kv[k], stale: false, src: null });
      put(st.caches, n.id, c);
    } else if (n.role === "store") {
      const c = {}, kv = get(stores0, n.id) || {};
      for (const k of Object.keys(kv)) put(c, k, kv[k]);
      put(st.stores, n.id, c);
    }
  }
  return st;
}

function msOf(placeholder, numbers) {
  const n = numbers[ONE_PLACEHOLDER.exec(placeholder)[1]];
  return Math.round(n.v * TIME_UNITS_MS[n.unit]);
}

function boundVar(state, ref, action) {
  const v = get(state.vars, ref.slice(1));
  if (v === null) throw new ReduceError(`${action}: variable '${ref}' is unbound`);
  return v;
}

const isRef = v => typeof v === "string" && v.startsWith("$");

function applyAction(state, out, action, numbers) {
  const name = action[0], args = action.slice(1);
  const touch = id => { if (!out.active.includes(id)) out.active.push(id); };
  if (name === "send" || name === "reply") {
    touch(args[0]); touch(args[1]);
    out.messages.push({ kind: name, from: args[0], to: args[1], label: args.length > 2 ? args[2] : null });
    return;
  }
  if (name !== "wait" && name !== "counter" && name !== "note") touch(args[0]);
  switch (name) {
    case "enqueue": state.queues[args[0]].push(args[1]); break;
    case "pickup": {
      touch(args[1]);
      const q = state.queues[args[0]], slots = state.workers[args[1]], free = slots.indexOf(null);
      if (!q.length) throw new ReduceError(`pickup: queue '${args[0]}' is empty`);
      if (free < 0) throw new ReduceError(`pickup: worker '${args[1]}' has no free slot`);
      slots[free] = q.shift();
      break;
    }
    case "free": {
      const slots = state.workers[args[0]];
      const target = args.length > 1 ? args[1] : (slots.find(j => j !== null) ?? null);
      const at = target === null ? -1 : slots.indexOf(target);
      if (at < 0) throw new ReduceError(`free: worker '${args[0]}' holds no job` + (args.length > 1 ? ` '${args[1]}'` : ""));
      slots[at] = null;
      break;
    }
    case "cache.get": out.hit = own(state.caches[args[0]], args[1]) ? "hit" : "miss"; break;
    case "cache.set": {
      const cache = args[0], key = args[1];
      let value = args[2], src = null, stale = false;
      if (isRef(value)) { const v = boundVar(state, value, "cache.set"); value = v.v; src = v.src; }
      if (src !== null) {
        const current = get(state.stores[src[0]], src[1]);
        if (!same(current, value)) {
          stale = true;
          out.hazards.push({ kind: "stale-writeback", cache, key, store: src[0], store_key: src[1] });
        }
      }
      put(state.caches[cache], key, { v: value, stale, src });
      break;
    }
    case "cache.set-if-fresh": {
      const cache = args[0], key = args[1], v = boundVar(state, args[2], "cache.set-if-fresh");
      const current = get(state.stores[v.src[0]], v.src[1]);
      if (same(current, v.v)) put(state.caches[cache], key, { v: v.v, stale: false, src: v.src });
      else out.skipped.push({ cache, key, store: v.src[0], store_key: v.src[1], read: v.v, current });
      break;
    }
    case "cache.del": case "cache.expire": delete state.caches[args[0]][args[1]]; break;
    case "mark-stale": {
      const e = get(state.caches[args[0]], args[1]);
      if (e === null) throw new ReduceError(`mark-stale: cache '${args[0]}' has no key '${args[1]}'`);
      e.stale = true;
      break;
    }
    case "db.read":
      put(state.vars, args.length > 2 ? args[2] : DEFAULT_READ_VAR,
          { v: get(state.stores[args[0]], args[1]), src: [args[0], args[1]] });
      break;
    case "db.write": {
      const store = args[0], skey = args[1];
      let value = args[2];
      if (isRef(value)) value = boundVar(state, value, "db.write").v;
      put(state.stores[store], skey, value);
      for (const entries of Object.values(state.caches)) {
        for (const e of Object.values(entries)) {
          if (e.src && e.src[0] === store && e.src[1] === skey && !same(e.v, value)) e.stale = true;
        }
      }
      break;
    }
    case "wait": state.clock_ms += msOf(args[0], numbers); break;
    case "counter": put(state.counters, args[0], (get(state.counters, args[0]) || 0) + args[1]); break;
    case "fail":
      if (!state.failed.includes(args[0])) state.failed.push(args[0]);
      out.failures.push({ node: args[0], label: args.length > 1 ? args[1] : null });
      break;
    case "note": out.notes.push(args[0]); break;
    default: throw new ReduceError(`unknown action '${name}'`);
  }
}

const newOut = () => ({ active: [], messages: [], hit: null, failures: [], notes: [], hazards: [], skipped: [] });

function snapshot(i, entry, sid, state, out) {
  const s = clone(state), o = clone(out);
  return {
    step: i, origin: entry.origin, origin_step: entry.index, inherited: entry.origin !== sid,
    clock_ms: s.clock_ms, active: o.active, messages: o.messages, hit: o.hit,
    queues: s.queues, workers: s.workers, caches: s.caches, stores: s.stores, vars: s.vars,
    counters: s.counters, failed: s.failed, failures: o.failures, notes: o.notes,
    hazards: o.hazards, skipped: o.skipped,
  };
}

function reduceScenario(doc, sid) {
  const scenarios = scenarioIndex(doc), numbers = doc.numbers || {};
  const state = initialState(doc);
  return effectiveSteps(sid, scenarios).map((entry, i) => {
    const out = newOut();
    for (const a of entry.step.do) {
      try { applyAction(state, out, a, numbers); } catch (err) {
        if (err instanceof ReduceError) throw new ReduceError(`scenario ${entry.origin} step ${entry.index}: ${err.message}`);
        throw err;
      }
    }
    return snapshot(i, entry, sid, state, out);
  });
}

/* ============ page data helpers: terms, outline links, real-code snippets (no DOM) ============ */

const escapeRx = s => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// Text split into plain strings and {term, i} hits, i indexing terms. A hit is a whole word in
// any case; the prefix group stands in for a lookbehind, which older Safari cannot parse.
function splitTerms(text, terms) {
  const names = (terms || []).map((t, i) => ({ s: String((t && t.term) || ""), i })).filter(t => t.s)
    .sort((a, b) => b.s.length - a.s.length);
  if (!names.length || !text) return [text];
  const termRx = new RegExp(`(^|[^\\w])(${names.map(t => escapeRx(t.s)).join("|")})(?![\\w])`, "gi");
  const out = [];
  let last = 0, m;
  while ((m = termRx.exec(text))) {
    const at = m.index + m[1].length, word = m[2].toLowerCase();
    if (at > last) out.push(text.slice(last, at));
    out.push({ term: m[2], i: names.find(t => t.s.toLowerCase() === word).i });
    last = at + m[2].length;
    termRx.lastIndex = last;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

// The outline lines {o, l} that point at effective step i of scenario sid. A line's step index is
// read in its own scenario, and steps match by identity, so a fix's inherited step lights the
// issue's line for that same step.
function outlineHits(outline, entries, sid, i) {
  const cur = (entries[sid] || [])[i], hits = [];
  if (!cur) return hits;
  (outline || []).forEach((o, oi) => (o.lines || []).forEach((ln, li) => {
    const theirs = entries[o.scenario] || [];
    if ((ln.steps || []).some(j => theirs[j] && theirs[j].step === cur.step)) hits.push({ o: oi, l: li });
  }));
  return hits;
}

// The real-code snippets `flow build` attached to a step's evidence; a malformed one is skipped.
function stepSnippets(step, snippets) {
  const out = [];
  for (const eid of step.ev || []) {
    const s = get(snippets, eid);
    const lines = s && Array.isArray(s.lines) && s.lines.length && s.lines.every(l => typeof l === "string");
    if (lines && typeof s.path === "string" && Number.isInteger(s.start) && s.start >= 1 && Number.isInteger(s.hl)) {
      out.push({ ev: eid, path: s.path, sha: typeof s.sha === "string" ? s.sha : "", start: s.start, lines: s.lines, hl: s.hl });
    }
  }
  return out;
}

function stepTag(step) { return step.tag === "inferred" || !(step.ev || []).length ? "inferred" : "verified"; }

/* ============ the summary at the top: purpose, TL;DR cards, confidence (no DOM) ============ */

const SEVERITY_RANK = ["critical", "high", "medium", "low"];
// A Text (string or {en, ja}) or an outline title {code} as one comparable string; "" when empty.
function textKey(v) {
  if (v == null) return "";
  if (typeof v === "string") return v.trim();
  if (own(v, "code")) { const k = textKey(v.code); return k && "code:" + k; }
  return typeof v.en === "string" ? v.en.trim() : "";
}
function worstIssue(doc) {
  let worst = null;
  for (const s of doc.scenarios || []) {
    const r = SEVERITY_RANK.indexOf(s.severity);
    if (r >= 0 && (!worst || r < SEVERITY_RANK.indexOf(worst.severity))) worst = s;
  }
  return worst;
}
// The hero's texts: `tldr` when given, else the fallbacks; a text already shown above is not repeated.
function heroSummary(doc) {
  const sub = doc.subject || {}, ctx = doc.context || {};
  const tldr = doc.tldr && typeof doc.tldr === "object" ? doc.tldr : {};
  const first = (...vs) => vs.find(v => textKey(v)) || null;
  const purpose = first(tldr.what, ctx.purpose, sub.lede); // the TL;DR's "what" is the headline, so no card repeats it
  const used = new Set([textKey(purpose)]);
  const fresh = v => { const k = textKey(v); if (!k || used.has(k)) return null; used.add(k); return v; };
  const ol = (doc.outline || []).find(o => o && textKey(o.title));
  const what = fresh(first(tldr.what, ctx.purpose, sub.lede));
  const how = fresh(first(tldr.how, ol ? { code: ol.title } : null, sub.lede));
  const worst = worstIssue(doc);
  const watch = textKey(tldr.watch_out) ? { text: tldr.watch_out } : worst ? { issue: worst.id, severity: worst.severity } : null;
  return { purpose, what, how, watch, lede: fresh(sub.lede) };
}
function confidenceOf(doc) {
  let verified = 0, total = 0;
  for (const s of doc.scenarios || []) for (const st of s.steps || []) { total++; if (stepTag(st) === "verified") verified++; }
  return { verified, total };
}

const API = { reduceScenario, effectiveSteps, initialState, applyAction, newOut, ReduceError, parseAt, splitTerms, outlineHits, stepSnippets,
              heroSummary, worstIssue, confidenceOf };
if (typeof module === "object" && module && module.exports) module.exports = API;
if (typeof document === "undefined") return;

/* ============ page context, text and numbers ============ */

const ROLES = ["client", "edge", "service", "queue", "worker", "cache", "store", "external"];
const ACTOR_ROLES = ["service", "edge", "worker"];
const NO_SPACE_UNITS = ["%", "×", "x"];
const NARROW_PX = 640;
const VIS = 3;
const HOLD_MS = 1400;
const TAG_FADE_FROM = 0.8; // a moving tag fades over the last fifth of its flight, as it lands
const WIDE_MAP_W = 1080;   // a map wider than this takes the full width; the step list moves below
const COMPARE_RUN_MS = 12000;
const PH = /\{\{\s*([^}]*?)\s*\}\}/g;
const STORE_KEYS = { lang: "flow-player-lang", theme: "flow-player-theme" };
const STEP_HASH = /^#([a-z][a-z0-9_-]*)(?:\.(\d+))?$/;

const UI = {
  en: {
    play: "Play", pause: "Pause", back: "Back", next: "Next", replay: "Replay", speed: "Speed",
    scenarios: "Scenarios", compareTab: "On one clock", steps: "Steps",
    fixGroup: "Before or after the fix", before: "Before: the issue", after: a => `After: ${a.title}`,
    howto: "How to read this page", map: "Where it lives", mapLegend: "Map legend",
    stepOf: a => `${a.i} / ${a.n}`, inherited: a => `Same as “${a.title}” up to here`,
    afterStep: "After this step", noChange: "no change", moves: "What moves, in order",
    predict: "Predict before you look", reveal: "Reveal", answer: "Answer",
    hazard: a => `Hazard: stale write-back. ${a.cache}[${a.key}] now holds a value read from ${a.store}[${a.skey}] before a later write replaced it. Every read hits it until the entry expires.`,
    skipped: a => `Fill skipped: ${a.store}[${a.skey}] changed from ${a.read} to ${a.current} since the read, so ${a.cache}[${a.key}] is not written.`,
    failed: a => `${a.node} failed` + (a.label ? `: ${a.label}` : ""),
    clock: "Clock", waiting: "Jobs waiting", busy: "Slots busy", holds: "Values the code holds",
    empty: "empty", busyOf: a => `${a.b} / ${a.n} busy`, running: "running", more: a => `+${a.n}`,
    hit: "HIT", miss: "MISS", stale: "stale", skippedTag: "skipped", failedBadge: "FAILED", context: "context",
    issues: "What can go wrong", fixedBy: "Fixed by", open: "Open: no fix shown yet", showFix: "Show the fix",
    showScenario: "Show this scenario", issueCol: "Issue", severityCol: "Severity", fixCol: "Fix",
    decision: "Decision", solves: "solves it", notSolves: "does not solve it", chosen: "Chosen",
    pros: "Pros", cons: "Cons", deciding: "Deciding factor", revisit: "Revisit when", source: "Source",
    numbers: "Numbers", nameCol: "Name", valueCol: "Value", tagCol: "Tag", backedCol: "Backed by",
    evidence: a => `Evidence (${a.n})`, idCol: "Id", whereCol: "Where", checkCol: "What was checked",
    anchorCheck: a => `“${a.anchor}” within two lines`, absenceCheck: a => `git grep /${a.pattern}/ finds ${a.hits}`,
    compareTitle: "The scenarios on one clock",
    compareLede: "Each bar is a step that takes time (a wait); its length is the time it adds. Dashed bars rest on estimated numbers or inferred steps. Counters below follow the playhead.",
    clockSteps: "Steps", timeAxisSteps: "No step waits, so the axis counts steps.",
    totalTime: "Total time", hazards: "Hazards", failures: "Failures", doneAt: a => `done at ${a.t}`,
    stepUnit: a => `step ${a.n}`,
    theme: a => `Theme: ${a.mode}`, themeAuto: "auto", themeLight: "light", themeDark: "dark",
    lang: "Language",
    beforeWatch: "Before you watch", whyNow: "Why now", inScope: "In this PR", outScope: "Not in this PR",
    inScopePage: "In scope", outScopePage: "Not in scope",
    reference: "Code reference", symbolCol: "Symbol", linesCol: "Lines", whatCol: "What it does", usedCol: "Used by",
    branchesCol: "Branches", noDoc: "no docstring",
    refLede: "Read from the code: names, lines and docstrings are the code's own; a note is the page author's one-line summary. Branches counts ifs, loops and boolean operators, a rough measure of how much logic a symbol holds.",
    entryPoints: "Entry points", entryCol: "Entry point", entryKindCol: "Kind", walkCol: "In the walkthrough",
    animated: "animated", walked: "Walked through below", sameGates: "same gates", terms: "Terms",
    epKind: { route: "route", job: "job", event: "event", command: "command", function: "function", screen: "screen" },
    origin: {
      "what-if": "What-if: this is not in the code. It shows why the real design is the way it is.",
      "found-in-review": "Found in review", "in-code": "In the code at this commit",
    },
    whatIf: "WHAT-IF", outline: "Workflow outline", stepRef: a => `# step ${a.n}`,
    code: "Code", pseudo: "Pseudocode", real: "Real code", noCode: "No code is attached to this step.",
    fromOutline: "From the workflow outline",
    kind: { happy: "happy path", edge: "edge case", failure: "failure", race: "race", load: "load", issue: "issue", fix: "fix" },
    severity: { low: "low", medium: "medium", high: "high", critical: "critical" },
    role: { client: "Clients", edge: "Edge", service: "Services", queue: "Queues", worker: "Workers", cache: "Caches", store: "Stores", external: "Outside services" },
    tag: { verified: "verified", "verified-absent": "verified absent", measured: "measured", estimated: "estimated", inferred: "inferred" },
    tagHelp: {
      verified: "Read in the code at the pinned commit; the checker found the cited token on that line.",
      "verified-absent": "Searched for and not there; the stated git grep hit count is the real one.",
      measured: "A number from a run, a log or a dashboard, named next to it.",
      estimated: "A number worked out from other numbers; its basis is stated.",
      inferred: "Deduced, not read. Drawn dashed.",
    },
    tagCount: {
      verified: a => `${a.n} cited line(s)`, "verified-absent": a => `${a.n} counted absence(s)`,
      measured: a => `${a.n} number(s)`, estimated: a => `${a.n} number(s)`, inferred: a => `${a.n} step(s)`,
    },
    legend: { req: "Request", res: "Response", job: "Job", slot: "Slot running a job", stale: "Stale cache entry", hazard: "Hazard", failed: "Failed", inferred: "Inferred step", context: "Outside the change", more: "More jobs, not drawn" },
    sameSteps: a => `Steps 1–${a.n} are the same as “${a.title}”.`, showSame: "Show those steps",
    footer: a => `Built by 100x flow build from scenario.json, tier ${a.tier}. explain.md beside this page has the same walkthrough as tables.`,
    fatal: "The walkthrough could not be drawn.", scenarioError: "This scenario cannot be replayed.",
    noScenario: "This page has no scenario to show.",
    arrow: { get: a => `get ${a.key} → ${a.r}`, set: a => `set ${a.key} = ${a.v}`, fresh: a => `set if fresh ${a.key}`, del: a => `del ${a.key}`, expire: a => `${a.key} expires`, read: a => `read ${a.key} → ${a.v}`, write: a => `write ${a.key} = ${a.v}` },
    change: {
      hit: a => `cache ${a.r}`, removed: a => `${a.c}[${a.key}] removed`, set: a => `${a.c}[${a.key}] = ${a.v}`, staleSuffix: " (stale)",
      queue: a => `${a.q}: ${a.n} waiting`, worker: a => `${a.w}: ${a.b}/${a.n} busy`, counter: a => `${a.name} = ${a.v}`,
      clock: a => `clock ${a.t}`, holds: a => `holds ${a.name} = ${a.v}`,
    },
    clockFmt: { ms: a => `${a.n} ms`, s: a => `${a.n} s`, ms2: a => `${a.m} min` + (a.s ? ` ${a.s} s` : ""), h: a => `${a.h} h` + (a.m ? ` ${a.m} min` : "") },
    contents: "Contents", expandAll: "Expand all", collapseAll: "Collapse all",
    walkthrough: "Walkthrough", stepCards: "Step cards", diagrams: "Diagrams", evidenceTitle: "Evidence",
    answers: {
      system: "How the parts group, which connects to which, and the journey through them in order",
      before: "What this change is for, what is in and out of scope, and the words you need",
      visuals: "Mental models, analogies and visual contrasts that make the mechanics click",
      outline: "What the code does, in order, as short pseudocode",
      diagrams: "The shape of the flow at a glance, drawn as a diagram",
      walk: "How each scenario plays out, step by step, animated",
      steps: "How each scenario plays out, one card per step",
      issues: "What can break, how badly, and which fix covers it",
      evolution: "How the design progresses from a first attempt to the robust solution",
      lenses: "Real-world stress-test perspectives: security, concurrency, UX, scale, failure and ops",
      decision: "Which option was chosen, and why",
      numbers: "Where every number on this page comes from",
      evidence: "Which line of code backs each claim",
      reference: "What each function and class in these files does, and who uses it",
    },
    count: {
      sysParts: a => plural(a.n, "part", "parts"), sysLinks: a => plural(a.n, "connection", "connections"),
      entryPoints: a => plural(a.n, "entry point", "entry points"), terms: a => plural(a.n, "term", "terms"),
      inScope: a => `${fmtInt(a.n)} in scope`, visuals: a => plural(a.n, "visual aid", "visual aids"),
      diagrams: a => plural(a.n, "diagram", "diagrams"),
      lines: a => plural(a.n, "line", "lines"), scenarios: a => plural(a.n, "scenario", "scenarios"),
      steps: a => plural(a.n, "step", "steps"), issues: a => plural(a.n, "issue", "issues"),
      stages: a => plural(a.n, "stage", "stages"), lenses: a => plural(a.n, "lens", "lenses"),
      options: a => plural(a.n, "option", "options"), numbers: a => plural(a.n, "number", "numbers"),
      symbols: a => plural(a.n, "symbol", "symbols"), files: a => plural(a.n, "file", "files"),
      cited: a => plural(a.n, "cited line", "cited lines"), absences: a => plural(a.n, "counted absence", "counted absences"),
    },
    dgKind: { sequence: "sequence diagram", flowchart: "flowchart", state: "state diagram", er: "ER diagram", class: "class diagram", mindmap: "Mind map" },
    dgLoading: "Drawing the diagram…", dgOffline: "Diagram needs the network to draw; its source is shown.",
    dgFailed: "This diagram could not be drawn; its source is shown.", dgWatch: "Watch it animated", dgWalk: "See it step by step", dgWide: "Full width", dgEv: "cited lines",
    systemMap: "How it fits together", sysLegend: "Connection styles", sysJourney: "The journey, in order",
    sysSummary: a => `System map: ${a.parts} parts in ${a.groups} groups, ${a.links} connections.`,
    sysStyle: { call: "call or request", data: "data read or write", async: "async or queued", watch: "watches or polls", risk: "risk path" },
    sysKind: { actor: "person or client", data: "data at rest", external: "outside the boundary" },
    sysInferred: "Faded: inferred, not read in code",
    sysConnections: a => `All connections (${a.n})`, sysFrom: "From", sysTo: "To", sysWhat: "What", sysStyleCol: "Style", sysEv: "Evidence",
    rd: { outlineTitle: "What the code does, in plain words", outlineAnswer: "Each step of the code as a sentence; the code itself is one click away",
          showCode: "Show the code", hideCode: "Hide the code", readTab: "Read it", watchTab: "Watch it animate",
          readHint: "Every step in words, with its evidence. Switch to Watch to see it animate.", playsIn: "Plays out in", watchStep: "Watch this step",
          termsTitle: "Words used on this page", partsTitle: "The parts, one by one", takes: "Takes in", gives: "Hands on", why: "Why it exists",
          deeper: "Go deeper", backTo: "Back to", clickHint: "Click a part on the map to read about it." },
    subjectKind: { pr: a => (a.n ? `PR #${a.n}` : "PR"), concept: "Concept", plan: "Plan" },
    tldr: "In short", tldrWhat: "What it does", tldrHow: "How it works", tldrWatch: "Watch out",
    glance: "At a glance", tileChanges: "Changes", tileRisks: "Risks", tileDecision: "Decision", tileConfidence: "Confidence",
    worst: a => `Worst: ${a.title}`, ofOptions: a => `Chosen from ${plural(a.n, "option", "options")}`,
    confValue: a => `${a.p}% read in code`, confSteps: a => `${fmtInt(a.v)} of ${plural(a.n, "step", "steps")} verified`,
    howSure: "How sure is each claim?", details: "Details",
    showAll: a => `Show all ${fmtInt(a.n)}`, showFewer: "Show fewer",
    showAllRoutes: a => `Show all ${plural(a.n, "route", "routes")}`, showAllEntries: a => `Show all ${plural(a.n, "entry point", "entry points")}`,
    listTerms: "List all terms", hideTerms: "Hide the list", tocHide: "Hide", tocShow: "Show",
    entryMode: "Reading depth", entryFull: "New here (Full map)", entryDelta: "Have context (Delta)",
    deltaSummary: "Delta summary", deltaIssue: "Top risk", deltaDecision: "Chosen path",
    sysStepper: "Journey step focus", sysAllSteps: "All steps", sysAllCount: a => plural(a.n, "step", "steps"), sysPrev: "Prev", sysNext: "Next",
    sysStepOf: a => `Step ${a.i} / ${a.n}`, sysFocusStep: a => `Focus step ${a.n}`,
    callouts: "Callouts", hideAnswer: "Hide answer",
    visualsTitle: "Visual mental models",
    vaKind: { analogy: "Analogy", contrast: "Before vs After", cards: "Concept cards" },
    vaAnchor: "Mental model:", vaFamiliar: "Familiar idea", vaConcept: "In this design", vaBreaksWhen: "Breaks down when:", vaOutcome: "Outcome:",
    evolutionTitle: "How the solution evolves", evoRail: "Evolution stages", evoAllStages: "All stages",
    evoFixesPrev: "Fixes from previous:", evoBreaks: "Where it breaks:", evoBreaksBadge: "Breaks", evoHolds: "Holds up",
    lensesTitle: "Stress-test lenses", lensFilter: "Filter lenses by category", lensAll: "All",
    lensKind: { security: "Security", concurrency: "Concurrency", ux: "UX", scale: "Scale", failure: "Failure", ops: "Ops" },
    lensQuestion: "Question:", lensImpact: "Impact:", lensMitigation: "Mitigation:",
  },
  ja: {
    play: "再生", pause: "一時停止", back: "戻る", next: "次へ", replay: "最初から", speed: "速度",
    scenarios: "シナリオ", compareTab: "同じ時計で比較", steps: "ステップ",
    fixGroup: "修正前と修正後", before: "修正前: 問題", after: a => `修正後: ${a.title}`,
    howto: "このページの読み方", map: "どこにあるか", mapLegend: "図の凡例",
    stepOf: a => `${a.i} / ${a.n}`, inherited: a => `ここまでは「${a.title}」と同じ`,
    afterStep: "このステップの後", noChange: "変化なし", moves: "動くもの（順番どおり）",
    predict: "見る前に予想する", reveal: "答えを見る", answer: "答え",
    hazard: a => `ハザード: 古い値の書き戻し。${a.cache}[${a.key}] には、後の書き込みで置き換えられる前に ${a.store}[${a.skey}] から読んだ値が入っている。期限切れまで全ての読み取りがこれに当たる。`,
    skipped: a => `書き込みを省略: 読み取り後に ${a.store}[${a.skey}] が ${a.read} から ${a.current} に変わったので、${a.cache}[${a.key}] には書かない。`,
    failed: a => `${a.node} が失敗` + (a.label ? `: ${a.label}` : ""),
    clock: "時計", waiting: "待機中のジョブ", busy: "稼働中のスロット", holds: "コードが保持している値",
    empty: "空", busyOf: a => `${a.b} / ${a.n} 稼働`, running: "実行中", more: a => `+${a.n}`,
    hit: "ヒット", miss: "ミス", stale: "古い", skippedTag: "省略", failedBadge: "失敗", context: "周辺",
    issues: "何が起こりうるか", fixedBy: "修正", open: "未解決: 修正はまだない", showFix: "修正を見る",
    showScenario: "このシナリオを見る", issueCol: "問題", severityCol: "深刻度", fixCol: "修正",
    decision: "判断", solves: "解決する", notSolves: "解決しない", chosen: "採用",
    pros: "利点", cons: "欠点", deciding: "決め手", revisit: "見直す条件", source: "出典",
    numbers: "数値", nameCol: "名前", valueCol: "値", tagCol: "根拠の種類", backedCol: "根拠",
    evidence: a => `根拠 (${a.n})`, idCol: "ID", whereCol: "場所", checkCol: "確認した内容",
    anchorCheck: a => `「${a.anchor}」が前後2行以内にある`, absenceCheck: a => `git grep /${a.pattern}/ の件数 ${a.hits}`,
    compareTitle: "シナリオを同じ時計で比較",
    compareLede: "各バーは時間のかかるステップ（待ち）で、長さはそのステップが足す時間。破線のバーは推定値か推測のステップに基づく。下のカウンターは再生位置に合わせて動く。",
    clockSteps: "ステップ", timeAxisSteps: "待ちのあるステップがないので、横軸はステップ数。",
    totalTime: "合計時間", hazards: "ハザード", failures: "失敗", doneAt: a => `${a.t} に完了`,
    stepUnit: a => `ステップ ${a.n}`,
    theme: a => `テーマ: ${a.mode}`, themeAuto: "自動", themeLight: "ライト", themeDark: "ダーク",
    lang: "言語",
    beforeWatch: "見る前に", whyNow: "なぜ今か", inScope: "この PR に含まれる", outScope: "この PR に含まれない",
    inScopePage: "範囲内", outScopePage: "範囲外",
    reference: "コード一覧", symbolCol: "シンボル", linesCol: "行", whatCol: "役割", usedCol: "使用元",
    branchesCol: "分岐数", noDoc: "docstring なし",
    refLede: "コードから読み取った一覧です。名前・行・docstring はコードそのもの、ノートはページ作者の一行要約です。分岐数は if・ループ・論理演算の数で、ロジック量の目安です。",
    entryPoints: "入口", entryCol: "入口", entryKindCol: "種類", walkCol: "ウォークスルー",
    animated: "アニメーション", walked: "下でステップごとに説明", sameGates: "同じ関門を通る", terms: "用語",
    epKind: { route: "ルート", job: "ジョブ", event: "イベント", command: "コマンド", function: "関数", screen: "画面" },
    origin: {
      "what-if": "もしも: これはコードにはない。実際の設計がなぜこうなっているかを示す。",
      "found-in-review": "レビューで発見", "in-code": "このコミットのコードにある",
    },
    whatIf: "もしも", outline: "処理の流れ", stepRef: a => `# ステップ ${a.n}`,
    code: "コード", pseudo: "疑似コード", real: "実際のコード", noCode: "このステップにはコードがない。",
    fromOutline: "処理の流れから",
    kind: { happy: "正常系", edge: "境界ケース", failure: "障害", race: "競合", load: "負荷", issue: "問題", fix: "修正" },
    severity: { low: "低", medium: "中", high: "高", critical: "致命的" },
    role: { client: "クライアント", edge: "エッジ", service: "サービス", queue: "キュー", worker: "ワーカー", cache: "キャッシュ", store: "ストア", external: "外部サービス" },
    tag: { verified: "コードで確認", "verified-absent": "不在を確認", measured: "実測", estimated: "推定", inferred: "推測" },
    tagHelp: {
      verified: "固定したコミットのコードで読んだ。チェッカーが該当行にトークンを確認した。",
      "verified-absent": "探して見つからなかった。記載の git grep 件数は実際の件数。",
      measured: "実行・ログ・ダッシュボードから得た数値。出所を併記。",
      estimated: "他の数値から算出した数値。根拠を併記。",
      inferred: "読んだのではなく推測した。破線で表示。",
    },
    tagCount: {
      verified: a => `引用行 ${a.n} 件`, "verified-absent": a => `不在の確認 ${a.n} 件`,
      measured: a => `数値 ${a.n} 件`, estimated: a => `数値 ${a.n} 件`, inferred: a => `ステップ ${a.n} 件`,
    },
    legend: { req: "リクエスト", res: "レスポンス", job: "ジョブ", slot: "ジョブ実行中のスロット", stale: "古いキャッシュ", hazard: "ハザード", failed: "失敗", inferred: "推測のステップ", context: "変更の外", more: "描画していないジョブ" },
    sameSteps: a => `ステップ 1–${a.n} は「${a.title}」と同じ。`, showSame: "そのステップを表示",
    footer: a => `100x flow build が scenario.json から生成（ティア ${a.tier}）。同じ内容の表は隣の explain.md にある。`,
    fatal: "ウォークスルーを描画できなかった。", scenarioError: "このシナリオは再生できない。",
    noScenario: "表示するシナリオがない。",
    arrow: { get: a => `get ${a.key} → ${a.r}`, set: a => `set ${a.key} = ${a.v}`, fresh: a => `変化なしなら set ${a.key}`, del: a => `del ${a.key}`, expire: a => `${a.key} 期限切れ`, read: a => `read ${a.key} → ${a.v}`, write: a => `write ${a.key} = ${a.v}` },
    change: {
      hit: a => `キャッシュ${a.r}`, removed: a => `${a.c}[${a.key}] 削除`, set: a => `${a.c}[${a.key}] = ${a.v}`, staleSuffix: "（古い）",
      queue: a => `${a.q}: ${a.n} 件待機`, worker: a => `${a.w}: ${a.b}/${a.n} 稼働`, counter: a => `${a.name} = ${a.v}`,
      clock: a => `時計 ${a.t}`, holds: a => `${a.name} = ${a.v} を保持`,
    },
    clockFmt: { ms: a => `${a.n} ミリ秒`, s: a => `${a.n} 秒`, ms2: a => `${a.m} 分` + (a.s ? ` ${a.s} 秒` : ""), h: a => `${a.h} 時間` + (a.m ? ` ${a.m} 分` : "") },
    contents: "目次", expandAll: "すべて開く", collapseAll: "すべて閉じる",
    walkthrough: "ウォークスルー", stepCards: "ステップカード", diagrams: "図", evidenceTitle: "根拠",
    answers: {
      system: "部品がどうまとまり、何が何につながるか、その順番",
      before: "この変更の目的、範囲に入るものと入らないもの、必要な用語",
      visuals: "仕組みを直感的に掴むためのたとえ・比較・図解カード",
      outline: "コードが何をどの順でするかを短い疑似コードで",
      diagrams: "流れの全体像を図でひと目で",
      walk: "各シナリオがどう進むかをステップごとにアニメーションで",
      steps: "各シナリオがどう進むかを1ステップ1枚のカードで",
      issues: "何が壊れうるか、どれほど深刻か、どの修正が対処するか",
      evolution: "最初の案から堅牢な設計へどう進化したか",
      lenses: "セキュリティ・並行性・UX・規模・障害・運用の観点からの検証",
      decision: "どの案を選んだか、その理由",
      numbers: "このページの各数値の出所",
      evidence: "各主張を裏づけるコードの行",
    },
    count: {
      sysParts: a => `部品 ${fmtInt(a.n)} 個`, sysLinks: a => `接続 ${fmtInt(a.n)} 本`,
      entryPoints: a => `入口 ${fmtInt(a.n)} 件`, terms: a => `用語 ${fmtInt(a.n)} 件`, inScope: a => `範囲内 ${fmtInt(a.n)} 件`,
      visuals: a => `図解 ${fmtInt(a.n)} 件`,
      diagrams: a => `図 ${fmtInt(a.n)} 件`, lines: a => `${fmtInt(a.n)} 行`, scenarios: a => `シナリオ ${fmtInt(a.n)} 件`,
      steps: a => `ステップ ${fmtInt(a.n)} 件`, issues: a => `問題 ${fmtInt(a.n)} 件`,
      stages: a => `段階 ${fmtInt(a.n)} 件`, lenses: a => `観点 ${fmtInt(a.n)} 件`,
      options: a => `案 ${fmtInt(a.n)} 件`,
      numbers: a => `数値 ${fmtInt(a.n)} 件`, cited: a => `引用行 ${fmtInt(a.n)} 件`, absences: a => `不在の確認 ${fmtInt(a.n)} 件`,
    },
    dgKind: { sequence: "シーケンス図", flowchart: "フローチャート", state: "状態遷移図", er: "ER 図", class: "クラス図", mindmap: "マインドマップ" },
    dgLoading: "図を描画中…", dgOffline: "図の描画にはネットワークが必要。図のソースを表示している。",
    dgFailed: "この図は描画できなかった。図のソースを表示している。", dgWatch: "アニメーションで見る", dgWalk: "ステップごとに見る", dgWide: "全幅で表示", dgEv: "件の引用行",
    systemMap: "全体のつながり", sysLegend: "接続の種類", sysJourney: "流れ(順番)",
    sysSummary: a => `システムマップ: ${a.groups} グループ、部品 ${a.parts} 個、接続 ${a.links} 本。`,
    sysStyle: { call: "呼び出し・リクエスト", data: "データの読み書き", async: "非同期・キュー経由", watch: "監視・ポーリング", risk: "リスクのある経路" },
    sysKind: { actor: "人・クライアント", data: "保存されたデータ", external: "境界の外" },
    sysInferred: "薄い線: 推測(コードで未確認)",
    sysConnections: a => `すべての接続 (${a.n})`, sysFrom: "送信元", sysTo: "送信先", sysWhat: "内容", sysStyleCol: "種類", sysEv: "根拠",
    rd: { outlineTitle: "コードがすることを、ふつうの言葉で", outlineAnswer: "コードの各ステップを一文で。コード本体はワンクリックで表示",
          showCode: "コードを表示", hideCode: "コードを隠す", readTab: "読む", watchTab: "アニメーションで見る",
          readHint: "各ステップを文章と根拠で。「アニメーションで見る」に切り替えると動きます。", playsIn: "このステップで動く場面", watchStep: "このステップを見る",
          termsTitle: "このページで使う言葉", partsTitle: "部品ごとの説明", takes: "受け取るもの", gives: "渡すもの", why: "なぜ必要か",
          deeper: "さらに詳しく", backTo: "戻る", clickHint: "図の部品をクリックすると説明が開きます。" },
    subjectKind: { pr: a => (a.n ? `PR #${a.n}` : "PR"), concept: "概念", plan: "計画" },
    tldr: "要約", tldrWhat: "何をするか", tldrHow: "どう動くか", tldrWatch: "注意点",
    glance: "ひと目で", tileChanges: "変更", tileRisks: "リスク", tileDecision: "判断", tileConfidence: "確からしさ",
    worst: a => `最も深刻: ${a.title}`, ofOptions: a => `${fmtInt(a.n)} 案から採用`,
    confValue: a => `${a.p}% をコードで確認`, confSteps: a => `ステップ ${fmtInt(a.n)} 件中 ${fmtInt(a.v)} 件を確認`,
    howSure: "各主張はどれほど確かか", details: "詳細",
    showAll: a => `すべて表示 (${fmtInt(a.n)})`, showFewer: "折りたたむ",
    showAllRoutes: a => `ルートをすべて表示 (${fmtInt(a.n)})`, showAllEntries: a => `入口をすべて表示 (${fmtInt(a.n)})`,
    listTerms: "用語をすべて一覧", hideTerms: "一覧を閉じる", tocHide: "隠す", tocShow: "表示",
    entryMode: "読み方の深さ", entryFull: "初めて読む (全体図)", entryDelta: "前提あり (差分・要点)",
    deltaSummary: "差分サマリー", deltaIssue: "最大リスク", deltaDecision: "採用した方針",
    sysStepper: "流れのステップに注目", sysAllSteps: "すべてのステップ", sysAllCount: a => `全 ${fmtInt(a.n)} ステップ`, sysPrev: "前へ", sysNext: "次へ",
    sysStepOf: a => `ステップ ${a.i} / ${a.n}`, sysFocusStep: a => `ステップ ${a.n} に注目`,
    callouts: "注釈", hideAnswer: "答えを隠す",
    visualsTitle: "仕組みのビジュアルモデル",
    vaKind: { analogy: "たとえ", contrast: "比較", cards: "概念カード" },
    vaAnchor: "身近なモデル:", vaFamiliar: "身近なたとえ", vaConcept: "この設計では", vaBreaksWhen: "成り立たなくなる条件:", vaOutcome: "結果:",
    evolutionTitle: "設計の進化", evoRail: "進化の段階", evoAllStages: "すべての段階",
    evoFixesPrev: "前段階からの改善:", evoBreaks: "破綻する点:", evoBreaksBadge: "破綻点", evoHolds: "成立",
    lensesTitle: "ストレステスト観点", lensFilter: "カテゴリで絞り込む", lensAll: "すべて",
    lensKind: { security: "セキュリティ", concurrency: "並行性", ux: "UX", scale: "規模", failure: "障害", ops: "運用" },
    lensQuestion: "問い:", lensImpact: "影響:", lensMitigation: "緩和策:",
  },
};

let P = null; // page context, set once by boot()

function ui(path, args) {
  const pick = dict => path.split(".").reduce((o, k) => (o && own(o, k) ? o[k] : undefined), dict);
  let t = pick(UI[P ? P.lang : "en"]);
  if (t === undefined) t = pick(UI.en);
  if (t === undefined) return path;
  return typeof t === "function" ? t(args || {}) : t;
}
const locale = () => (P && P.lang === "ja" ? "ja-JP" : "en-US");
const fmtInt = n => new Intl.NumberFormat(locale(), { maximumFractionDigits: 0 }).format(n);
const plural = (n, one, other) => `${fmtInt(n)} ${new Intl.PluralRules(locale()).select(n) === "one" ? one : other}`;
function fmtNumber(n) {
  const unit = n.unit || "";
  return new Intl.NumberFormat(locale(), { maximumFractionDigits: 3 }).format(n.v) + (NO_SPACE_UNITS.includes(unit) ? "" : " ") + unit;
}
function fmtClock(ms) {
  ms = Math.round(ms);
  const f = (k, a) => ui("clockFmt." + k, a);
  if (ms < 1000) return f("ms", { n: fmtInt(ms) });
  if (ms < TIME_UNITS_MS.min) return f("s", { n: new Intl.NumberFormat(locale(), { maximumFractionDigits: 1 }).format(ms / 1000) });
  const { s: S, min: MIN, h: H } = TIME_UNITS_MS;
  if (ms < H) return f("ms2", { m: Math.floor(ms / MIN), s: Math.round((ms % MIN) / S) });
  return f("h", { h: Math.floor(ms / H), m: Math.round((ms % H) / MIN) });
}
function raw(text) {
  if (text == null) return "";
  if (typeof text === "string") return text;
  return P.lang === "ja" && text.ja ? text.ja : text.en;
}
const tx = text => raw(text).replace(PH, (m, name) => (own(P.numbers, name) ? fmtNumber(P.numbers[name]) : m));
function valueText(v) { return v === null || v === undefined ? "null" : typeof v === "string" ? v : JSON.stringify(v); }
function backing(n) {
  if (n.tag === "verified" && n.ev) return evidenceLabel(n.ev);
  return raw(n.tag === "measured" ? n.source : n.basis);
}
// Prose with each {{number}} wrapped so its evidence tag shows inline; { terms: true } also makes each
// glossary term a focusable term.
function txNode(text, opts) {
  const s = raw(text), frag = document.createDocumentFragment();
  const plain = str => frag.append(...(opts && opts.terms ? termed(str) : [str]));
  let last = 0;
  s.replace(PH, (m, name, off) => {
    plain(s.slice(last, off));
    last = off + m.length;
    const n = get(P.numbers, name);
    frag.append(n ? h("span", { class: "numtag t-" + n.tag, title: ui("tag." + n.tag) + ": " + backing(n) }, fmtNumber(n)) : m);
    return m;
  });
  plain(s.slice(last));
  return frag;
}
// A string as nodes, each glossary term a button described by its definition in the Terms list.
const termed = str => splitTerms(str, P.terms).map(p => (typeof p === "string" ? p
  : h("button", { type: "button", class: "term", "data-term": String(p.i), "aria-describedby": "term-def-" + p.i }, p.term)));
function hasJa(doc) {
  let found = false;
  const walk = v => {
    if (found || v == null) return;
    if (Array.isArray(v)) v.forEach(walk);
    else if (typeof v === "object") { if (typeof v.ja === "string" && typeof v.en === "string") found = true; else Object.values(v).forEach(walk); }
  };
  walk(doc);
  return found;
}

/* ============ DOM and SVG helpers ============ */

const SVGNS = "http://www.w3.org/2000/svg";
function setAttrs(e, attrs) {
  for (const k in attrs || {}) {
    const v = attrs[k];
    if (v == null || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? "" : String(v));
  }
}
function h(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  setAttrs(e, attrs);
  for (const k of kids.flat(Infinity)) if (k != null && k !== false) e.append(k instanceof Node ? k : String(k));
  return e;
}
function sv(tag, attrs, parent, text) {
  const e = document.createElementNS(SVGNS, tag);
  setAttrs(e, attrs);
  if (text != null) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}
const $ = id => document.getElementById(id);
const pad2 = n => String(n).padStart(2, "0");
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
function truncate(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; }
function textW(str, px) { let w = 0; for (const ch of String(str)) w += ch.codePointAt(0) > 0x2e80 ? px : px * 0.58; return w; }
const MONO_W = 6.7; // px per character of the 11px mono face used in boxes

/* ============ evidence ============ */

function evidenceAt(eid) {
  const e = get(P.doc.evidence || {}, eid);
  const at = e ? parseAt(e.at) : null;
  if (at && !at.rev) at.rev = (P.doc.subject || {}).sha || null;
  return at;
}
function evidenceLabel(eid) {
  const e = get(P.doc.evidence || {}, eid);
  if (!e) return eid;
  if (own(e, "absent")) return raw(e.absent);
  const at = evidenceAt(eid);
  return at ? `${at.path}:${at.line}` : eid;
}
function evidenceTag(eid) { const e = get(P.doc.evidence || {}, eid); return e && own(e, "absent") ? "verified-absent" : "verified"; }
function evidenceHref(eid) {
  const at = evidenceAt(eid), repo = String((P.doc.subject || {}).repo || "");
  if (!at || !at.rev || !/^https?:\/\//.test(repo)) return null;
  return `${repo.replace(/\/+$/, "")}/blob/${at.rev}/${at.path}#L${at.line}`;
}
function evidenceChip(eid) {
  const tag = evidenceTag(eid), e = get(P.doc.evidence || {}, eid) || {};
  const title = tag === "verified-absent" ? ui("absenceCheck", { pattern: e.git_grep, hits: e.hits }) : ui("anchorCheck", { anchor: e.anchor || "" });
  const href = evidenceHref(eid), label = evidenceLabel(eid);
  const body = [tag === "verified-absent" ? h("span", { class: "chip-k" }, ui("tag." + tag)) : null, h("code", null, label)];
  return href ? h("a", { class: "ev t-" + tag, href, target: "_blank", rel: "noopener", title }, body)
              : h("span", { class: "ev t-" + tag, title }, body);
}
/* ============ actors: who calls the cache, the store or the queue ============ */

function defaultActor(doc) {
  for (const r of ACTOR_ROLES) { const n = doc.nodes.find(x => x.role === r); if (n) return n.id; }
  return doc.nodes[0].id;
}
function nextActor(a, actor) {
  const role = id => (P.nodeById[id] || {}).role;
  if (a[0] === "send") return ACTOR_ROLES.includes(role(a[2])) ? a[2] : actor;
  if (a[0] === "reply") return ACTOR_ROLES.includes(role(a[2])) ? a[2] : a[1];
  if (a[0] === "pickup") return a[2];
  return actor;
}
// The actor before each effective step of a scenario.
function actorsFor(entries) {
  let actor = defaultActor(P.doc);
  return entries.map(e => { const before = actor; for (const a of e.step.do) actor = nextActor(a, actor); return before; });
}

/* ============ step arrows: what one step moves, derived from its actions ============ */

// Replays one step's actions from the state before it and returns every arrow it draws.
function stepArrows(prevState, entry, actor) {
  const state = clone(prevState), out = newOut(), arrows = [];
  const A = (from, to, kind, label) => {
    if (!from || !to || from === to) return;
    const last = arrows[arrows.length - 1];
    // Back-to-back identical moves (five pickups from one queue) are one numbered move.
    if (last && last.from === from && last.to === to && last.kind === kind) { last.label = last.label + ", " + label; last.times++; return; }
    arrows.push({ from, to, kind, label, times: 1 });
  };
  for (const a of entry.step.do) {
    const [name, x, y, z] = a;
    if (name === "send") A(x, y, "req", z != null ? tx(z) : "");
    else if (name === "reply") A(x, y, "res", z != null ? tx(z) : "");
    else if (name === "enqueue") A(actor, x, "job", y);
    else if (name === "pickup") A(x, y, "job", state.queues[x][0] || "");
    else if (name === "cache.get") A(actor, x, "data", ui("arrow.get", { key: y, r: own(state.caches[x], y) ? ui("hit") : ui("miss") }));
    else if (name === "cache.set") A(actor, x, "data", ui("arrow.set", { key: y, v: valueText(isRef(z) ? (get(state.vars, z.slice(1)) || {}).v : z) }));
    else if (name === "cache.set-if-fresh") A(actor, x, "data", ui("arrow.fresh", { key: y }));
    else if (name === "cache.del") A(actor, x, "data", ui("arrow.del", { key: y }));
    else if (name === "db.read") A(actor, x, "data", ui("arrow.read", { key: y, v: valueText(get(state.stores[x], y)) }));
    else if (name === "db.write") A(actor, x, "data", ui("arrow.write", { key: y, v: valueText(isRef(z) ? (get(state.vars, z.slice(1)) || {}).v : z) }));
    try { applyAction(state, out, a, P.numbers); } catch (e) { break; }
    actor = nextActor(a, actor);
  }
  return arrows;
}

/* ============ what one step changed (the light card's list, the heavy caption's line) ============ */

function changes(prev, cur) {
  const C = (k, a) => ui("change." + k, a), out = [];
  if (cur.hit) out.push(C("hit", { r: cur.hit === "hit" ? ui("hit") : ui("miss") }));
  for (const c of Object.keys(cur.caches)) {
    const before = prev.caches[c] || {}, after = cur.caches[c];
    const keys = Object.keys(before).concat(Object.keys(after).filter(k => !own(before, k)));
    for (const key of keys) {
      const a = get(before, key), b = get(after, key);
      if (same(a, b)) continue;
      out.push(b === null ? C("removed", { c, key }) : C("set", { c, key, v: valueText(b.v) }) + (b.stale ? C("staleSuffix") : ""));
    }
  }
  for (const st of Object.keys(cur.stores)) {
    const before = prev.stores[st] || {};
    for (const key of Object.keys(cur.stores[st])) {
      if (!own(before, key) || !same(before[key], cur.stores[st][key])) out.push(C("set", { c: st, key, v: valueText(cur.stores[st][key]) }));
    }
  }
  for (const name of Object.keys(cur.vars)) if (!same(get(prev.vars, name), cur.vars[name])) out.push(C("holds", { name, v: valueText(cur.vars[name].v) }));
  for (const q of Object.keys(cur.queues)) if (!same(prev.queues[q], cur.queues[q])) out.push(C("queue", { q: label(q), n: cur.queues[q].length }));
  for (const w of Object.keys(cur.workers)) {
    if (!same(prev.workers[w], cur.workers[w])) out.push(C("worker", { w: label(w), b: cur.workers[w].filter(j => j !== null).length, n: cur.workers[w].length }));
  }
  for (const name of Object.keys(cur.counters)) if (get(prev.counters, name) !== cur.counters[name]) out.push(C("counter", { name, v: fmtInt(cur.counters[name]) }));
  if (cur.clock_ms !== prev.clock_ms) out.push(C("clock", { t: fmtClock(cur.clock_ms) }));
  return out;
}
const label = id => tx((P.nodeById[id] || {}).label || id);

/* ============ layout: columns by role, rows by declaration order ============ */

const COMPACT_COLUMNS = 5; // more role columns than this and the gaps shrink so the map stays legible
const G = { pad: 20, top: 44, colGap: 84, colGapCompact: 52, rowGap: 22, narrowW: 360, narrowPad: 12, narrowGap: 12, rowH: 24, slot: 20, slotStep: 26, perRow: 6 };

// The widest content each box must hold across every state of every scenario.
function measureNeeds() {
  const need = { rows: {}, textW: {} };
  const bump = (id, rows, w) => { need.rows[id] = Math.max(need.rows[id] || 0, rows); need.textW[id] = Math.max(need.textW[id] || 0, w); };
  const all = [P.init].concat(...Object.values(P.states).filter(Array.isArray));
  for (const st of all) {
    for (const [c, kv] of Object.entries(st.caches)) {
      const ghosts = (st.skipped || []).filter(k => k.cache === c && !own(kv, k.key));
      let w = 0;
      for (const [k, e] of Object.entries(kv)) w = Math.max(w, (k.length + valueText(e.v).length) * MONO_W + 70);
      for (const g of ghosts) w = Math.max(w, (g.key.length + 12) * MONO_W + 40);
      bump(c, Object.keys(kv).length + ghosts.length, w);
    }
    for (const [s, kv] of Object.entries(st.stores)) {
      let w = 0;
      for (const [k, v] of Object.entries(kv)) w = Math.max(w, (k.length + valueText(v).length) * MONO_W + 44);
      bump(s, Object.keys(kv).length, w);
    }
  }
  return need;
}

const MAX_BOX_W = 300;
function nodeSize(n, need, fullW) {
  const lw = textW(tx(n.label), 13.5) + 28;
  if (n.role === "queue") return { w: fullW || Math.min(MAX_BOX_W, Math.max(214, lw)), h: 74 };
  if (n.role === "worker") {
    const k = n.slots || 1, per = Math.min(k, G.perRow), rows = Math.ceil(k / G.perRow);
    return { w: fullW || Math.min(MAX_BOX_W, Math.max(170, lw + 70, 24 + per * G.slotStep)), h: 36 + rows * G.slotStep + 18 };
  }
  if (n.role === "cache" || n.role === "store") {
    const rows = Math.max(1, need.rows[n.id] || 0);
    return { w: fullW || Math.min(MAX_BOX_W, Math.max(200, lw, need.textW[n.id] || 0)), h: 34 + rows * G.rowH + 8 };
  }
  const refW = n.ref ? textW(n.ref, 10.5) * 1.05 + 24 : 0;
  return { w: fullW || Math.min(220, Math.max(132, lw, refW)), h: n.ref ? 58 : 48 };
}

function layoutWide(need) {
  const cols = ROLES.map(r => P.doc.nodes.filter(n => n.role === r)).filter(c => c.length);
  const sizes = cols.map(c => c.map(n => nodeSize(n, need)));
  const colW = sizes.map(z => Math.max(...z.map(s => s.w)));
  const colH = sizes.map(z => z.reduce((a, s) => a + s.h, 0) + (z.length - 1) * G.rowGap);
  const maxH = Math.max(...colH), pos = {}, zones = [], extents = [];
  const gap = cols.length > COMPACT_COLUMNS ? G.colGapCompact : G.colGap;
  let x = G.pad;
  cols.forEach((c, ci) => {
    let y = G.top + (maxH - colH[ci]) / 2;
    zones.push({ x, y: 24, role: c[0].role });
    extents.push({ x0: x, x1: x + colW[ci] });
    c.forEach((n, ri) => {
      const z = sizes[ci][ri];
      pos[n.id] = { x: x + (colW[ci] - z.w) / 2, y, w: z.w, h: z.h, col: ci, row: ri, band: ci };
      y += z.h + G.rowGap;
    });
    x += colW[ci] + gap;
  });
  return { mode: "wide", W: x - gap + G.pad, H: G.top + maxH + G.pad, pos, zones, cols: extents };
}

function layoutNarrow(need) {
  const inner = G.narrowW - 2 * G.narrowPad, pos = {}, zones = [];
  let y = 6, band = 0;
  for (const r of ROLES) {
    const nodes = P.doc.nodes.filter(n => n.role === r);
    if (!nodes.length) continue;
    zones.push({ x: G.narrowPad, y: y + 14, role: r });
    y += 24;
    const boxy = ["queue", "worker", "cache", "store"].includes(r);
    for (let i = 0, row = 0; i < nodes.length; row++) {
      const pair = boxy ? [nodes[i]] : nodes.slice(i, i + 2);
      const w = pair.length === 2 ? (inner - 10) / 2 : inner;
      const sizes = pair.map(n => nodeSize(n, need, w));
      const hh = Math.max(...sizes.map(s => s.h));
      pair.forEach((n, k) => { pos[n.id] = { x: G.narrowPad + k * (w + 10), y, w, h: hh, col: k, row, band }; });
      y += hh + G.narrowGap;
      i += pair.length;
    }
    y += 6;
    band++;
  }
  return { mode: "narrow", W: G.narrowW, H: y, pos, zones };
}

// An edge keeps its curve unless the curve crosses a box it does not connect; then it is routed
// orthogonally: through the gutters beside its own columns and along a horizontal channel clear
// of every box in the columns between (wide), or down the side margin (narrow).
const EDGE_CLEAR = 8;       // px a routed channel keeps from the boxes it passes
const EDGE_CORNER = 10;     // corner radius of a routed edge
const CHANNEL_TOP = 30;     // highest channel: under the column labels, above every box
const CURVE_SAMPLES = 24;   // points per curve segment when testing it against the boxes
const SAME_PX = 0.5;        // points, or a bend, closer than this are one

function edgePath(A, B, L) {
  const d = curvePath(A, B, L.mode);
  if (!crossesBox(samplePath(d), L, A, B)) return d;
  if (L.mode !== "wide") return routeNarrow(A, B, L);
  return A.col === B.col ? d : routeWide(A, B, L);
}

function samplePath(d) {
  const tok = d.match(/[MLC]|-?[\d.]+(?:e-?\d+)?/g) || [], pts = [];
  let i = 0, cmd = "", cur = [0, 0];
  const num = () => +tok[i++];
  const pt = () => [num(), num()];
  while (i < tok.length) {
    if (/^[MLC]$/.test(tok[i])) cmd = tok[i++];
    if (cmd === "M") { cur = pt(); pts.push(cur); continue; }
    const c1 = cmd === "C" ? pt() : null, c2 = cmd === "C" ? pt() : null, end = pt();
    for (let k = 1; k <= CURVE_SAMPLES; k++) {
      const t = k / CURVE_SAMPLES, u = 1 - t;
      pts.push(c1 ? [0, 1].map(j => u * u * u * cur[j] + 3 * u * u * t * c1[j] + 3 * u * t * t * c2[j] + t * t * t * end[j])
                  : [cur[0] + (end[0] - cur[0]) * t, cur[1] + (end[1] - cur[1]) * t]);
    }
    cur = end;
  }
  return pts;
}

function crossesBox(pts, L, A, B) {
  return Object.values(L.pos).some(p => p !== A && p !== B &&
    pts.some(([x, y]) => x > p.x && x < p.x + p.w && y > p.y && y < p.y + p.h));
}

// The y nearest `want` in [lo, hi] that sits in no blocked interval.
function freeLine(blocked, want, lo, hi) {
  let best = null, at = lo;
  const consider = (a, b) => { if (b < a) return; const y = clamp(want, a, b); if (best === null || Math.abs(y - want) < Math.abs(best - want)) best = y; };
  for (const [a, b] of blocked.slice().sort((p, q) => p[0] - q[0])) { consider(at, a); at = Math.max(at, b); }
  consider(at, hi);
  return best === null ? lo : best;
}

function routeWide(A, B, L) {
  const dir = B.col > A.col ? 1 : -1, ay = A.y + A.h / 2, by = B.y + B.h / 2;
  const x1 = dir > 0 ? A.x + A.w : A.x, x2 = dir > 0 ? B.x : B.x + B.w;
  const gutter = c => (L.cols[c].x1 + L.cols[c + 1].x0) / 2; // between column c and c+1
  const gA = gutter(dir > 0 ? A.col : A.col - 1), gB = gutter(dir > 0 ? B.col - 1 : B.col);
  const lo = Math.min(A.col, B.col), hi = Math.max(A.col, B.col);
  const blocked = Object.values(L.pos).filter(p => p.col > lo && p.col < hi).map(p => [p.y - EDGE_CLEAR, p.y + p.h + EDGE_CLEAR]);
  const cy = freeLine(blocked, (ay + by) / 2, CHANNEL_TOP, L.H - EDGE_CLEAR);
  return roundedPath([[x1, ay], [gA, ay], [gA, cy], [gB, cy], [gB, by], [x2, by]], EDGE_CORNER);
}

function routeNarrow(A, B, L) {
  const down = B.y > A.y, s = down ? 1 : -1, ax = A.x + A.w / 2, bx = B.x + B.w / 2;
  const y1 = down ? A.y + A.h : A.y, y2 = down ? B.y : B.y + B.h, half = G.narrowGap / 2;
  const side = (ax + bx) / 2 < L.W / 2 ? G.narrowPad / 2 : L.W - G.narrowPad / 2;
  return roundedPath([[ax, y1], [ax, y1 + s * half], [side, y1 + s * half], [side, y2 - s * half], [bx, y2 - s * half], [bx, y2]], half);
}

function roundedPath(points, r) {
  const pts = [];
  for (const p of points) { const q = pts[pts.length - 1]; if (!q || Math.hypot(p[0] - q[0], p[1] - q[1]) > SAME_PX) pts.push(p); }
  const bend = (a, b, c) => Math.abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) > SAME_PX;
  const k = pts.filter((p, i) => i === 0 || i === pts.length - 1 || bend(pts[i - 1], p, pts[i + 1]));
  const f = v => Math.round(v * 10) / 10;
  let d = `M${f(k[0][0])} ${f(k[0][1])}`;
  for (let i = 1; i < k.length - 1; i++) {
    const [px, py] = k[i - 1], [x, y] = k[i], [nx, ny] = k[i + 1];
    const l1 = Math.hypot(x - px, y - py), l2 = Math.hypot(nx - x, ny - y), rr = Math.min(r, l1 / 2, l2 / 2);
    d += ` L${f(x - (x - px) / l1 * rr)} ${f(y - (y - py) / l1 * rr)} Q${f(x)} ${f(y)} ${f(x + (nx - x) / l2 * rr)} ${f(y + (ny - y) / l2 * rr)}`;
  }
  const z = k[k.length - 1];
  return d + ` L${f(z[0])} ${f(z[1])}`;
}

function curvePath(A, B, mode) {
  const ax = A.x + A.w / 2, ay = A.y + A.h / 2, bx = B.x + B.w / 2, by = B.y + B.h / 2;
  const bulgeRight = () => {
    const x1 = A.x + A.w, x2 = B.x + B.w, bx2 = Math.max(x1, x2) + 40;
    return `M${x1} ${ay} C${bx2} ${ay} ${bx2} ${by} ${x2} ${by}`;
  };
  if (mode === "wide") {
    if (A.col !== B.col) {
      const dir = bx > ax ? 1 : -1, x1 = dir > 0 ? A.x + A.w : A.x, x2 = dir > 0 ? B.x : B.x + B.w;
      const dx = Math.max(24, Math.abs(x2 - x1) / 2);
      return `M${x1} ${ay} C${x1 + dir * dx} ${ay} ${x2 - dir * dx} ${by} ${x2} ${by}`;
    }
    if (Math.abs(A.row - B.row) === 1) {
      const down = by > ay, y1 = down ? A.y + A.h : A.y, y2 = down ? B.y : B.y + B.h;
      return `M${ax} ${y1} L${bx} ${y2}`;
    }
    return bulgeRight();
  }
  if (A.band !== B.band) {
    const down = by > ay, y1 = down ? A.y + A.h : A.y, y2 = down ? B.y : B.y + B.h;
    const dy = Math.max(16, Math.abs(y2 - y1) / 2) * (down ? 1 : -1);
    return `M${ax} ${y1} C${ax} ${y1 + dy} ${bx} ${y2 - dy} ${bx} ${y2}`;
  }
  if (Math.abs(ay - by) < 2) {
    const dir = bx > ax ? 1 : -1, x1 = dir > 0 ? A.x + A.w : A.x, x2 = dir > 0 ? B.x : B.x + B.w;
    return `M${x1} ${ay} L${x2} ${by}`;
  }
  return bulgeRight();
}

// Every pair of nodes any scenario connects, so the map does not change between steps.
function collectEdges() {
  const pairs = new Map();
  const add = (a, b, kind) => {
    if (!a || !b || a === b) return;
    const key = [a, b].sort().join("|");
    if (!pairs.has(key) || pairs.get(key) === "data") pairs.set(key, kind);
  };
  for (const sid of P.order) {
    const entries = P.entries[sid];
    if (!entries) continue;
    let actor = defaultActor(P.doc);
    for (const e of entries) {
      for (const a of e.step.do) {
        const [name, x, y] = a;
        if (name === "send" || name === "reply") add(x, y, "msg");
        else if (name === "enqueue") add(actor, x, "feed");
        else if (name === "pickup") add(x, y, "feed");
        else if (/^(cache\.(get|set|set-if-fresh|del)|db\.(read|write))$/.test(name)) add(actor, x, "data");
        actor = nextActor(a, actor);
      }
    }
  }
  return pairs;
}

/* ============ the map: static frame once, then render(state) as often as needed ============ */

let mapSeq = 0;
function buildMap(host, opts) {
  const need = P.need, narrow = opts && opts.narrow;
  const L = narrow ? layoutNarrow(need) : layoutWide(need);
  const id = "m" + (++mapSeq);
  const svg = sv("svg", { viewBox: `0 0 ${L.W} ${L.H}`, class: "map " + L.mode, role: "img", "aria-labelledby": id + "-t" });
  svg.style.maxWidth = L.W + "px"; // never scale a map above its natural size
  host.replaceChildren(svg);
  const title = sv("title", { id: id + "-t" }, svg, "");
  const defs = sv("defs", null, svg);
  const hatch = sv("pattern", { id: id + "-hatch", width: 7, height: 7, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }, defs);
  sv("rect", { width: 7, height: 7, class: "hatch-bg" }, hatch);
  sv("line", { x1: 0, y1: 0, x2: 0, y2: 7, class: "hatch-line" }, hatch);
  for (const k of ["req", "res", "job", "data"]) {
    const m = sv("marker", { id: `${id}-arr-${k}`, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse" }, defs);
    sv("path", { d: "M0 0 L10 5 L0 10 z", class: "arrowhead " + k }, m);
  }
  for (const z of L.zones) sv("text", { class: "zone", x: z.x, y: z.y }, svg, ui("role." + z.role));
  const layers = {};
  for (const k of ["edges", "overlay", "nodes", "labels", "chips", "dots"]) layers[k] = sv("g", { class: "layer-" + k }, svg);
  const M = { svg, title, L, id, layers, nodes: {}, edgeKinds: collectEdges() };
  for (const [key, kind] of M.edgeKinds) {
    const [a, b] = key.split("|");
    if (L.pos[a] && L.pos[b]) sv("path", { class: "edge " + kind, "data-edge": key, d: edgePath(L.pos[a], L.pos[b], L) }, layers.edges);
  }
  for (const n of P.doc.nodes) {
    const p = L.pos[n.id];
    const g = sv("g", { class: `node r-${n.role}` + (n.outside_diff ? " ctx" : ""), "data-node": n.id }, layers.nodes);
    sv("title", null, g, tx(n.label) + (n.ref ? " · " + n.ref : ""));
    sv("rect", { class: "box", x: p.x, y: p.y, width: p.w, height: p.h, rx: 8 }, g);
    const body = ["queue", "worker", "cache", "store"].includes(n.role);
    if (body) {
      sv("text", { class: "lbl", x: p.x + 12, y: p.y + 20 }, g, truncate(tx(n.label), Math.floor((p.w - 90) / 7.6)));
    } else {
      const ly = n.ref ? p.y + p.h / 2 - 3 : p.y + p.h / 2 + 5;
      sv("text", { class: "lbl", x: p.x + p.w / 2, y: ly, "text-anchor": "middle" }, g, truncate(tx(n.label), Math.floor((p.w - 16) / 7.4)));
      if (n.ref) sv("text", { class: "sub", x: p.x + p.w / 2, y: ly + 16, "text-anchor": "middle" }, g, truncate(n.ref, Math.floor((p.w - 12) / 6.3)));
    }
    M.nodes[n.id] = { g, p, role: n.role, dyn: sv("g", { class: "dyn" }, g) };
  }
  return M;
}

function chipAt(parent, x, y, text, cls) {
  const g = sv("g", { class: "chip " + (cls || ""), transform: `translate(${x},${y})` }, parent);
  sv("rect", { width: 54, height: 22, rx: 5 }, g);
  sv("text", { x: 27, y: 15, "text-anchor": "middle" }, g, truncate(text, 8));
  sv("title", null, g, text);
  return g;
}
const qPos = (p, i) => [p.x + 10 + Math.min(i, VIS - 1) * 60, p.y + 34];
const slotPos = (p, k) => [p.x + 12 + (k % G.perRow) * G.slotStep, p.y + 32 + Math.floor(k / G.perRow) * G.slotStep];
const rowY = (p, i) => p.y + 30 + i * G.rowH;

// render = f(state). info: { active, inferred, hit: cacheId|null, hazards, skipped, failures, prev, pending }
function renderMap(M, state, info) {
  info = info || {};
  const active = info.active || [], hz = info.hazards || [], sk = info.skipped || [], pend = info.pending || {};
  const hasFocus = active.length > 0;
  M.svg.classList.toggle("has-focus", hasFocus);
  if (!hasFocus) M.layers.edges.querySelectorAll("path.edge.edge-on").forEach(p => p.classList.remove("edge-on"));
  for (const n of P.doc.nodes) {
    const N = M.nodes[n.id], p = N.p, d = N.dyn, on = active.includes(n.id);
    N.g.classList.toggle("on", on);
    N.g.classList.toggle("dash", on && !!info.inferred);
    N.g.classList.toggle("failed", state.failed.includes(n.id));
    d.replaceChildren();
    if (n.role === "queue") {
      const jobs = state.queues[n.id] || [];
      jobs.slice(0, VIS).forEach((j, i) => {
        const [x, y] = qPos(p, i), c = chipAt(d, x, y, j);
        if (pend.queue === n.id && pend.index === i) c.setAttribute("opacity", 0);
      });
      if (jobs.length > VIS) sv("text", { class: "more", x: p.x + p.w - 10, y: p.y + 50, "text-anchor": "end" }, d, ui("more", { n: jobs.length - VIS }));
      if (!jobs.length) sv("text", { class: "empty", x: p.x + 12, y: p.y + 50 }, d, ui("empty"));
      sv("text", { class: "meta", x: p.x + p.w - 10, y: p.y + 20, "text-anchor": "end" }, d, String(jobs.length));
    } else if (n.role === "worker") {
      const slots = state.workers[n.id] || [];
      slots.forEach((j, k) => {
        const [x, y] = slotPos(p, k), busy = j !== null && !(pend.worker === n.id && pend.slot === k);
        const r = sv("rect", { class: "slot" + (busy ? " busy" : ""), x, y, width: G.slot, height: G.slot, rx: 4 }, d);
        if (j !== null) sv("title", null, r, j);
      });
      const b = slots.filter(j => j !== null).length;
      sv("text", { class: "meta", x: p.x + p.w - 10, y: p.y + 20, "text-anchor": "end" }, d, ui("busyOf", { b, n: slots.length }));
      const run = slots.filter(j => j !== null);
      sv("text", { class: "sub", x: p.x + 12, y: p.y + p.h - 8 }, d, run.length ? truncate(ui("running") + ": " + run.join(", "), Math.floor((p.w - 20) / 6.3)) : "");
    } else if (n.role === "cache") {
      const kv = state.caches[n.id] || {}, keys = Object.keys(kv);
      keys.forEach((k, i) => cacheRow(M, d, p, i, k, kv[k], hz.some(x => x.cache === n.id && x.key === k)));
      sk.filter(x => x.cache === n.id && !own(kv, x.key)).forEach((x, i) => ghostRow(d, p, keys.length + i, x.key));
      if (!keys.length && !sk.some(x => x.cache === n.id)) sv("text", { class: "empty", x: p.x + 12, y: rowY(p, 0) + 15 }, d, ui("empty"));
      if (info.hit && info.hitCache === n.id) badge(d, p, info.hit === "hit" ? ui("hit") : ui("miss"), info.hit);
    } else if (n.role === "store") {
      const kv = state.stores[n.id] || {}, keys = Object.keys(kv), prev = info.prev ? info.prev.stores[n.id] || {} : kv;
      keys.forEach((k, i) => {
        const y = rowY(p, i), chg = !own(prev, k) || !same(prev[k], kv[k]);
        sv("rect", { class: "row" + (chg ? " chg" : ""), x: p.x + 8, y, width: p.w - 16, height: G.rowH - 4, rx: 4 }, d);
        sv("text", { class: "key", x: p.x + 14, y: y + 14 }, d, truncate(k, 22));
        sv("text", { class: "val", x: p.x + p.w - 14, y: y + 14, "text-anchor": "end" }, d, truncate(valueText(kv[k]), 18));
      });
      if (!keys.length) sv("text", { class: "empty", x: p.x + 12, y: rowY(p, 0) + 15 }, d, ui("empty"));
    }
    if (state.failed.includes(n.id)) {
      const f = (info.failures || []).find(x => x.node === n.id);
      badge(d, p, ui("failedBadge"), "failed");
      if (f && f.label && !["queue", "worker", "cache", "store"].includes(n.role)) {
        sv("text", { class: "faillbl", x: p.x + p.w / 2, y: p.y + p.h + 14, "text-anchor": "middle" }, d, truncate(tx(f.label), 30));
      }
    }
  }
  M.title.textContent = mapSummary(state, info);
}

function cacheRow(M, d, p, i, k, e, hazard) {
  const y = rowY(p, i), w = p.w - 16;
  sv("rect", { class: "row" + (e.stale ? " stale" : "") + (hazard ? " hazard" : ""), x: p.x + 8, y, width: w, height: G.rowH - 4, rx: 4 }, d);
  if (e.stale) sv("rect", { class: "hatch", x: p.x + 8, y, width: w, height: G.rowH - 4, rx: 4, fill: `url(#${M.id}-hatch)` }, d);
  sv("text", { class: "key", x: p.x + (hazard ? 30 : 14), y: y + 14 }, d, truncate(k, 18));
  const right = p.x + p.w - 14;
  sv("text", { class: "val", x: right, y: y + 14, "text-anchor": "end" }, d, truncate(valueText(e.v), 14));
  if (e.stale) sv("text", { class: "stale-tag", x: right - Math.min(14, valueText(e.v).length) * MONO_W - 8, y: y + 14, "text-anchor": "end" }, d, ui("stale"));
  if (hazard) {
    sv("circle", { class: "hz-mark", cx: p.x + 19, cy: y + 10, r: 8 }, d);
    sv("text", { class: "hz-mark-t", x: p.x + 19, y: y + 14, "text-anchor": "middle" }, d, "!");
  }
}
function ghostRow(d, p, i, key) {
  const y = rowY(p, i);
  sv("rect", { class: "row ghost", x: p.x + 8, y, width: p.w - 16, height: G.rowH - 4, rx: 4 }, d);
  sv("text", { class: "key", x: p.x + 14, y: y + 14 }, d, truncate(key, 18));
  sv("text", { class: "val skipped", x: p.x + p.w - 14, y: y + 14, "text-anchor": "end" }, d, ui("skippedTag"));
}
function badge(d, p, text, kind) {
  const w = textW(text, 10.5) + 14, x = p.x + p.w - w - 6, y = p.y - 9;
  sv("rect", { class: "badge " + kind, x, y, width: w, height: 18, rx: 9 }, d);
  sv("text", { class: "badge-t " + kind, x: x + w / 2, y: y + 13, "text-anchor": "middle" }, d, text);
}
function mapSummary(state, info) {
  const parts = [];
  if ((info.active || []).length) parts.push("Active: " + info.active.map(label).join(", ") + ".");
  for (const [c, kv] of Object.entries(state.caches)) parts.push(`${label(c)}: ` + (Object.keys(kv).map(k => `${k} = ${valueText(kv[k].v)}${kv[k].stale ? " (stale)" : ""}`).join(", ") || ui("empty")) + ".");
  for (const [s, kv] of Object.entries(state.stores)) parts.push(`${label(s)}: ` + (Object.keys(kv).map(k => `${k} = ${valueText(kv[k])}`).join(", ") || ui("empty")) + ".");
  for (const [q, jobs] of Object.entries(state.queues)) parts.push(`${label(q)}: ${jobs.length}.`);
  for (const [w, sl] of Object.entries(state.workers)) parts.push(`${label(w)}: ${ui("busyOf", { b: sl.filter(j => j !== null).length, n: sl.length })}.`);
  if (state.failed.length) parts.push(ui("failedBadge") + ": " + state.failed.map(label).join(", ") + ".");
  return parts.join(" ");
}

// Each arrow of a step gets a numbered badge at a point clear of every box and of the other
// badges; the labels go in a numbered list beside the map, so nothing overlaps.
const BADGE_R = 9;
const BADGE_TRIES = [0.5, 0.6, 0.7, 0.8, 0.4, 0.88, 0.3, 0.2, 0.12];
function insideBox(L, x, y) {
  return Object.values(L.pos).some(p => x > p.x - BADGE_R && x < p.x + p.w + BADGE_R && y > p.y - BADGE_R && y < p.y + p.h + BADGE_R);
}
function drawArrows(M, arrows) {
  const g = M.layers.overlay, tags = M.layers.labels, L = M.L, placed = [];
  g.replaceChildren();
  tags.replaceChildren();
  const activeEdges = new Set(arrows.map(a => [a.from, a.to].sort().join("|")));
  M.layers.edges.querySelectorAll("path.edge").forEach(p => {
    p.classList.toggle("edge-on", activeEdges.has(p.getAttribute("data-edge")));
  });
  arrows.forEach((a, k) => {
    const A = L.pos[a.from], B = L.pos[a.to];
    if (!A || !B) return;
    const shift = a.kind === "res" ? 6 : a.kind === "data" ? -6 : 0;
    const tf = L.mode === "wide" ? `translate(0,${shift})` : `translate(${shift},0)`;
    const grp = sv("g", { class: "arrow " + a.kind, transform: tf }, g);
    const path = sv("path", { d: edgePath(A, B, L), "marker-end": `url(#${M.id}-arr-${a.kind})` }, grp);
    let pt = null;
    try {
      const len = path.getTotalLength();
      const pts = BADGE_TRIES.map(t => path.getPointAtLength(len * t));
      const free = q => !insideBox(L, q.x, q.y) && placed.every(o => Math.hypot(o.x - q.x, o.y - q.y) > 2 * BADGE_R + 2);
      pt = pts.find(free) || pts.find(q => !insideBox(L, q.x, q.y)) || pts[0];
    } catch (e) { pt = { x: (A.x + A.w / 2 + B.x + B.w / 2) / 2, y: (A.y + A.h / 2 + B.y + B.h / 2) / 2 }; }
    placed.push(pt);
    const b = sv("g", { class: "abadge " + a.kind, transform: tf }, tags);
    sv("circle", { cx: pt.x, cy: pt.y, r: BADGE_R }, b);
    sv("text", { x: pt.x, y: pt.y + 4, "text-anchor": "middle" }, b, String(k + 1));
    sv("title", null, b, `${k + 1}. ${a.label || ""} (${label(a.from)} → ${label(a.to)})`);
  });
}
function clipWidth(s, maxW, px) {
  s = String(s);
  if (textW(s, px) <= maxW) return s;
  let out = "";
  for (const ch of s) { if (textW(out + ch + "…", px) > maxW) break; out += ch; }
  return out + "…";
}
function drawCallouts(M, step) {
  const list = step && Array.isArray(step.callouts) ? step.callouts : [];
  if (!list.length) return;
  const L = M.L, ph = 20, padX = 8, margin = 4, placed = [];
  const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
  const maxPw = Math.max(40, L.W - 2 * margin);
  for (const c of list) {
    const p = get(L.pos, c.node);
    if (!p) continue;
    const full = tx(c.text), pill = clipWidth(truncate(full, 36), Math.max(16, maxPw - padX * 2), 11);
    const pw = Math.min(maxPw, Math.max(40, Math.ceil(textW(pill, 11) + padX * 2)));
    const x = clamp(p.x + p.w / 2 - pw / 2, margin, Math.max(margin, L.W - pw - margin));
    const maxY = Math.max(margin, L.H - ph - margin);
    let y = p.y + p.h + 6 <= maxY ? p.y + p.h + 6 : p.y - ph - 6;
    y = clamp(y, margin, maxY);
    let box = { x, y, w: pw, h: ph };
    let dir = 1;
    for (let tries = 0; tries < 6 && placed.some(o => overlaps(box, o)); tries++) {
      let nextY = y + dir * (ph + 4);
      if (nextY > maxY || nextY < margin) { dir = -dir; nextY = clamp(y + dir * (ph + 4), margin, maxY); }
      y = nextY;
      box = { x, y, w: pw, h: ph };
    }
    placed.push(box);
    const grp = sv("g", { class: "callout-pill", "data-callout-node": c.node, transform: `translate(${Math.round(box.x)},${Math.round(box.y)})` }, M.layers.labels);
    sv("title", null, grp, `${label(c.node)}: ${full}`);
    sv("rect", { width: pw, height: ph, rx: 10 }, grp);
    sv("text", { x: pw / 2, y: 14, "text-anchor": "middle" }, grp, pill);
  }
}
function stepCalloutsEl(step) {
  const list = step && Array.isArray(step.callouts) ? step.callouts : [];
  if (!list.length) return null;
  return h("ul", { class: "step-callouts", "aria-label": ui("callouts") },
    list.map(c => h("li", { class: "step-callout" }, h("b", null, label(c.node)), " ", txNode(c.text, { terms: true }))));
}
function movesList(arrows) {
  if (!arrows.length) return null;
  return h("ol", { class: "moves", "aria-label": ui("moves") }, arrows.map((a, k) => h("li", { class: a.kind },
    h("span", { class: "mv-n", "aria-hidden": "true" }, String(k + 1)),
    h("span", { class: "mv-t" }, a.label ? h("code", null, a.label) : null,
      h("span", { class: "mv-ft" }, `${label(a.from)} → ${label(a.to)}` + (a.times > 1 ? ` ×${a.times}` : ""))))));
}

/* ============ shared page parts ============ */

const DELTA_CLOSE = new Set(["system", "before", "outline", "diagrams", "numbers", "evidence", "reference"]);
const DELTA_OPEN = new Set(["walk", "steps", "visuals", "issues", "evolution", "lenses", "decision"]);

function applyEntryState(mode, updateFolds) {
  if (!P.readable) { document.documentElement.removeAttribute("data-entry"); return; }
  P.entry = mode === "delta" ? "delta" : "full";
  document.documentElement.setAttribute("data-entry", P.entry);
  const bar = $("entrybar");
  if (bar) bar.querySelectorAll("button[data-entry]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.entry === P.entry)));
  const strip = $("delta-strip");
  if (strip) strip.hidden = P.entry !== "delta";
  if (updateFolds) {
    document.querySelectorAll("details.fold[data-sec]").forEach(d => {
      const key = d.dataset.sec;
      const open = P.entry === "delta"
        ? (DELTA_OPEN.has(key) ? true : DELTA_CLOSE.has(key) ? false : d.open)
        : !closedByDefault(key);
      d.open = open;
      P.folds[key] = open;
    });
  }
}
function setEntry(mode) { if (P.readable) applyEntryState(mode, true); }

function entryBar() {
  if (!P.readable) return null;
  return h("div", { class: "seg entrybar", id: "entrybar", role: "group", "aria-label": ui("entryMode") },
    h("button", { type: "button", "data-entry": "full", "aria-pressed": String(P.entry === "full"), onclick: () => setEntry("full") }, ui("entryFull")),
    h("button", { type: "button", "data-entry": "delta", "aria-pressed": String(P.entry === "delta"), onclick: () => setEntry("delta") }, ui("entryDelta")));
}

function deltaStrip(onShow, sum) {
  if (!P.readable) return null;
  const items = [];
  const verdict = sum.how || sum.purpose;
  const w = sum.watch;
  const watchText = w && w.text ? txNode(w.text, { terms: true }) : null;
  if (verdict || watchText) {
    const body = [];
    if (verdict) body.push(h("p", null, own(verdict, "code") ? h("code", null, tx(verdict.code)) : txNode(verdict, { terms: true })));
    if (watchText) body.push(h("p", { class: "muted" }, watchText));
    items.push(h("div", { class: "delta-item delta-verdict" }, h("span", { class: "delta-k" }, ui("deltaSummary")), body));
  }
  const worst = worstIssue(P.doc);
  if (worst) {
    const fixId = Array.isArray(worst.fixed_by) && worst.fixed_by.find(f => P.scen[f]);
    const issueJump = onShow ? h("button", { type: "button", class: "link", onclick: () => onShow(worst.id) }, tx(worst.title))
      : h("a", { href: "#sc-" + worst.id }, tx(worst.title));
    const fixJump = fixId ? (onShow ? h("button", { type: "button", class: "btn sm", onclick: () => onShow(fixId) }, ui("showFix"))
      : h("a", { class: "btn sm", href: "#sc-" + fixId }, ui("showFix"))) : null;
    items.push(h("div", { class: "delta-item delta-issue" }, h("span", { class: "delta-k" }, ui("deltaIssue")),
      h("p", { class: "chips" }, h("span", { class: "sev s-" + worst.severity }, ui("severity." + worst.severity)), issueJump, fixJump)));
  }
  const d = P.doc.decision, chosen = d && (d.options || []).find(o => o.id === d.chosen);
  if (chosen) {
    items.push(h("div", { class: "delta-item delta-decision" }, h("span", { class: "delta-k" }, ui("deltaDecision")),
      h("p", null, h("a", { href: "#sec-decision" }, h("b", null, tx(chosen.label)))),
      d.deciding_factor ? h("p", { class: "muted" }, txNode(d.deciding_factor, { terms: true })) : null));
  }
  return h("section", { class: "delta-strip", id: "delta-strip", "aria-label": ui("deltaSummary"), hidden: P.entry !== "delta" },
    h("div", { class: "delta-items" }, items));
}

function headTools() {
  const tools = h("div", { class: "tools" });
  const eb = entryBar();
  if (eb) tools.append(eb);
  if (P.tier === "heavy" && P.hasJa) {
    const grp = h("div", { class: "seg", role: "group", "aria-label": ui("lang") });
    for (const [l, t] of [["en", "EN"], ["ja", "日本語"]]) {
      grp.append(h("button", { type: "button", "aria-pressed": String(P.lang === l), lang: l, onclick: () => setLang(l) }, t));
    }
    tools.append(grp);
  }
  tools.append(h("button", { type: "button", class: "btn", id: "theme-btn", onclick: cycleTheme }, ui("theme", { mode: ui("theme" + cap(P.theme)) })));
  return tools;
}

// The first screen: what this is, the purpose in one sentence, three TL;DR cards, then four tiles
// that each open the section behind them. The lede follows as muted detail.
function hero(onShow) {
  const sub = P.doc.subject || {}, sum = heroSummary(P.doc);
  const kicker = h("p", { class: "kicker" },
    h("span", { class: "kchip" }, ui("subjectKind." + sub.kind, { n: sub.pr })),
    sub.repo ? h("code", null, sub.repo) : null,
    sub.sha ? h("code", { title: sub.sha }, sub.sha.slice(0, SHORT_SHA)) : null);
  const card = (k, body, extra) => body ? h("li", { class: "tl tl-" + k }, h("h2", { class: "tl-k" }, ui("tldr" + cap(k))), body, extra) : null;
  const prose = v => (v && own(v, "code") ? h("p", null, h("code", null, tx(v.code))) : v ? h("p", null, txNode(v, { terms: true })) : null);
  const w = sum.watch, issue = w && w.issue ? P.scen[w.issue] : null;
  const watch = w && w.text ? prose(w.text) : issue ? h("p", null, tx(issue.title)) : null;
  const cards = [card("what", prose(sum.what)), card("how", prose(sum.how)),
    card("watch", watch, issue ? h("p", { class: "chips" }, h("span", { class: "sev s-" + issue.severity }, ui("severity." + issue.severity)), whatIfChip(issue)) : null)].filter(Boolean);
  const up = P.doc.parent;
  const crumb = up ? h("p", { class: "crumb" }, h("a", { href: "../" + up.page + "/index.html#card-" + up.part }, "← ", ui("rd.backTo"), " ", tx(up.title))) : null;
  return h("header", { class: "hero" },
    crumb,
    h("div", { class: "hero-top" }, kicker, headTools()),
    h("h1", null, tx(P.doc.title)),
    sum.purpose ? h("p", { class: "purpose-lead" }, txNode(sum.purpose, { terms: true })) : null,
    deltaStrip(onShow, sum),
    cards.length ? h("ul", { class: "tldr", "aria-label": ui("tldr") }, cards) : null,
    glance(),
    sum.lede ? h("p", { class: "lede" }, h("span", { class: "lede-k" }, ui("details")), " ", txNode(sum.lede, { terms: true })) : null);
}
const SHORT_SHA = 7;
const TILE_DETAIL_MAX = 90;

// The section a tile opens, by the data that makes the section exist (tiles are drawn first).
function glanceTarget(key) {
  const c = P.doc.context;
  if (key === "changes") return c || P.terms.length ? "before" : P.tier === "heavy" ? "walk" : "steps";
  if (key === "confidence") return Object.keys(P.doc.evidence || {}).length ? "evidence" : Object.keys(P.numbers).length ? "numbers" : null;
  return key === "risks" ? "issues" : "decision";
}
function tile(key, value, detail, extra) {
  const sec = glanceTarget(key);
  const body = [h("span", { class: "tile-k" }, ui("tile" + cap(key))), h("span", { class: "tile-v" }, value), detail ? h("span", { class: "tile-d" }, detail) : null];
  return h("li", { class: "tile tile-" + key },
    sec ? h("a", { class: "tile-a", href: "#sec-" + sec }, body, h("span", { class: "tile-go", "aria-hidden": "true" }, "→")) : h("div", { class: "tile-a" }, body), extra);
}
function glance() {
  const c = P.doc.context || {}, tiles = [];
  const changes = [[(c.entry_points || []).length, "entryPoints"], [P.diagrams.length, "diagrams"], [P.doc.scenarios.length, "scenarios"]]
    .filter(([n]) => n).map(([n, k]) => ui("count." + k, { n }));
  if (changes.length) tiles.push(tile("changes", changes[0], changes.slice(1).join(" · ")));
  const issues = P.doc.scenarios.filter(s => s.severity), worst = worstIssue(P.doc);
  if (issues.length) {
    tiles.push(tile("risks", [ui("count.issues", { n: issues.length }), " ", h("span", { class: "sev s-" + worst.severity }, ui("severity." + worst.severity))],
      ui("worst", { title: truncate(tx(worst.title), TILE_DETAIL_MAX) })));
  }
  const d = P.doc.decision, chosen = d && (d.options || []).find(o => o.id === d.chosen);
  if (chosen) tiles.push(tile("decision", truncate(tx(chosen.label), TILE_DETAIL_MAX), ui("ofOptions", { n: d.options.length })));
  const conf = confidenceOf(P.doc);
  if (conf.total) {
    const pct = Math.round((100 * conf.verified) / conf.total), cited = countTags().verified;
    tiles.push(tile("confidence", [ui("confValue", { p: fmtInt(pct) }), h("span", { class: "meter", "aria-hidden": "true" }, h("i", { style: "--p:" + pct + "%" }))],
      [ui("confSteps", { v: conf.verified, n: conf.total }), cited ? " · " + ui("count.cited", { n: cited }) : ""],
      h("button", { type: "button", class: "link pop-btn", id: "conf-pop-btn", "aria-expanded": "false", "aria-controls": "conf-pop" }, ui("howSure"))));
  }
  if (!tiles.length) return null;
  return h("section", { class: "glance", "aria-labelledby": "glance-h" }, h("h2", { id: "glance-h", class: "eyebrow" }, ui("glance")),
    h("ul", { class: "tiles" }, tiles),
    conf.total ? h("div", { class: "pop", id: "conf-pop", role: "group", "aria-labelledby": "conf-pop-h", hidden: true },
      h("h3", { id: "conf-pop-h" }, ui("howSure")), howto("pop-legend")) : null);
}

// The Confidence tile's popover: the button toggles it; Escape or a click outside closes it and
// Escape returns focus to the button.
function wirePopovers() {
  const openPop = () => { const pop = $("conf-pop"); return pop && !pop.hidden ? pop : null; };
  const closePop = pop => { pop.hidden = true; $("conf-pop-btn").setAttribute("aria-expanded", "false"); };
  document.addEventListener("click", e => {
    const button = e.target && e.target.closest ? e.target.closest(".pop-btn") : null;
    if (button) {
      const pop = $(button.getAttribute("aria-controls")), open = pop.hidden;
      pop.hidden = !open; button.setAttribute("aria-expanded", String(open));
      return;
    }
    const pop = openPop();
    if (pop && !pop.contains(e.target)) closePop(pop);
  });
  document.addEventListener("keydown", e => {
    const pop = openPop();
    if (e.key !== "Escape" || !pop) return;
    e.preventDefault();
    closePop(pop);
    $("conf-pop-btn").focus();
  });
}
const cap = s => s.charAt(0).toUpperCase() + s.slice(1);

function countTags() {
  const ev = Object.values(P.doc.evidence || {});
  const nums = Object.values(P.numbers);
  let inferred = 0;
  for (const s of P.doc.scenarios) for (const st of s.steps) if (stepTag(st) === "inferred") inferred++;
  return {
    verified: ev.filter(e => !own(e, "absent")).length, "verified-absent": ev.filter(e => own(e, "absent")).length,
    measured: nums.filter(n => n.tag === "measured").length, estimated: nums.filter(n => n.tag === "estimated").length, inferred,
  };
}
function howto(cls) {
  const counts = countTags();
  return h("div", { class: "howto" + (cls ? " " + cls : ""), role: "group", "aria-label": ui("howto") },
    Object.keys(counts).map(t => h("div", { class: "how t-" + t },
      h("b", null, ui("tag." + t)), h("p", null, ui("tagHelp." + t)), h("span", { class: "count" }, ui("tagCount." + t, { n: counts[t] })))));
}

function mapLegend() {
  const roles = new Set(P.doc.nodes.map(n => n.role));
  const items = [["req", "dot req"], ["res", "dot res"]];
  if (roles.has("queue")) items.push(["job", "card"], ["more", "plus"]);
  if (roles.has("worker")) items.push(["slot", "sq"]);
  if (roles.has("cache")) items.push(["stale", "hatchsw"], ["hazard", "hz"]);
  items.push(["failed", "failsw"], ["inferred", "dashsw"]);
  if (P.doc.nodes.some(n => n.outside_diff)) items.push(["context", "ctxsw"]);
  return h("div", { class: "legend", "aria-label": ui("mapLegend") },
    items.map(([k, cls]) => h("span", null, cls === "plus" ? h("b", { class: "plus" }, "+N") : h("i", { class: cls, "aria-hidden": "true" }), ui("legend." + k))));
}

/* ============ sections: each one after Contents folds; a link opens what it points into ============ */

const CLOSED_BY_DEFAULT = ["evidence", "lenses"];
// A readable page about a concept or plan leads with how it works; the supporting sections wait to be opened.
const READABLE_CLOSED = ["decision", "numbers", "reference"];
const closedByDefault = key => CLOSED_BY_DEFAULT.includes(key) || (P.readable && (P.doc.subject || {}).kind !== "pr" && READABLE_CLOSED.includes(key));
const SECTION_TITLE = { system: "systemMap", before: "beforeWatch", visuals: "visualsTitle", outline: "outline", diagrams: "diagrams", walk: "walkthrough", steps: "stepCards",
                        issues: "issues", evolution: "evolutionTitle", lenses: "lensesTitle", decision: "decision", numbers: "numbers", evidence: "evidenceTitle",
                        reference: "reference" };
// A section the reader folds stays folded when the page redraws (language, narrow/wide).
function fold(key, title, kids, cls) {
  const open = own(P.folds, key) ? P.folds[key] : !closedByDefault(key);
  const d = h("details", { class: "fold " + (cls || ""), id: "sec-" + key, "data-sec": key, open },
    h("summary", null, h("h2", { id: key + "-h" }, title)), h("div", { class: "fold-body" }, kids));
  d.addEventListener("toggle", () => {
    P.folds[key] = d.open;
    if (key === "walk" && !d.open) { cancel(); stopCompare(); }
    if (key === "system" && d.open && P.sysRefit) P.sysRefit();
  });
  return d;
}
// Every folded section holding el, outermost included, opens; el itself if it is a section.
function openTo(el) {
  for (let d = el && el.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
}
const openWalk = () => openTo($("sec-walk"));
function hashId() {
  try { return location.hash.length > 1 ? decodeURIComponent(location.hash.slice(1)) : null; } catch (e) { return null; } // fail-open: a malformed %-escape links nowhere
}

const plainOutline = () => P.readable && P.outline.some(o => o.lines.some(l => l.says));
const secTitle = k => (k === "outline" && plainOutline() ? ui("rd.outlineTitle")
  : k === "evolution" && P.doc.evolution && P.doc.evolution.title ? tx(P.doc.evolution.title) : ui(SECTION_TITLE[k]));
const secAnswer = k => (k === "outline" && plainOutline() ? ui("rd.outlineAnswer") : ui("answers." + k));
function sectionCount(key) {
  const n = (k, v) => ui("count." + k, { n: v }), c = P.doc.context || {};
  const steps = P.doc.scenarios.reduce((a, s) => a + (s.steps || []).length, 0);
  const ev = Object.values(P.doc.evidence || {}), absent = ev.filter(e => own(e, "absent")).length;
  const sys = P.doc.system || {}, sysCount = { parts: 0, links: (sys.links || []).length };
  (function walk(items) { for (const x of items || []) { if (Array.isArray(x.items)) walk(x.items); else sysCount.parts++; } })(sys.items);
  const parts = {
    system: [n("sysParts", sysCount.parts), n("sysLinks", sysCount.links)],
    before: [(c.entry_points || []).length && n("entryPoints", c.entry_points.length), P.terms.length && n("terms", P.terms.length)],
    visuals: [n("visuals", (P.doc.visual_aids || []).length)],
    outline: [n("lines", P.outline.reduce((a, o) => a + o.lines.length, 0))],
    diagrams: [n("diagrams", P.diagrams.length)],
    walk: [n("scenarios", P.doc.scenarios.length), n("steps", steps)],
    issues: [n("issues", P.doc.scenarios.filter(s => s.severity).length)],
    evolution: [n("stages", ((P.doc.evolution || {}).stages || []).length)],
    lenses: [n("lenses", (P.doc.lenses || []).length)],
    decision: [n("options", ((P.doc.decision || {}).options || []).length)],
    numbers: [n("numbers", Object.keys(P.numbers).length)],
    evidence: [ev.length - absent && n("cited", ev.length - absent), absent && n("absences", absent)],
    reference: [n("files", P.reference.length), n("symbols", P.reference.reduce((a, f) => a + f.symbols.length, 0))],
  };
  parts.steps = parts.walk;
  const out = (parts[key] || []).filter(Boolean);
  if (key === "before" && !out.length) out.push(n("inScope", (c.in_scope || []).length));
  return out.join(" · ");
}

// The book-index card: a row per section present on the page, in page order. From SIDE_NAV_PX up it is
// a sticky side nav (CSS); below that it sits on top and its list can be hidden.
function contentsCard(root) {
  const keys = [...root.querySelectorAll("details.fold[data-sec]")].map(d => d.dataset.sec);
  const setAll = open => document.querySelectorAll("details.fold").forEach(d => { d.open = open; });
  const nav = h("nav", { class: "panel contents", "aria-labelledby": "contents-h" });
  const toggle = h("button", { type: "button", class: "btn sm toc-toggle", "aria-expanded": "true", "aria-controls": "toc-list" }, ui("tocHide"));
  toggle.addEventListener("click", () => {
    const open = toggle.getAttribute("aria-expanded") !== "true";
    toggle.setAttribute("aria-expanded", String(open));
    toggle.textContent = ui(open ? "tocHide" : "tocShow");
    nav.classList.toggle("collapsed", !open);
  });
  nav.append(h("div", { class: "toc-head" }, h("h2", { id: "contents-h" }, ui("contents")), toggle),
    h("div", { class: "toc-tools" },
      h("button", { type: "button", class: "btn sm", id: "expand-all", onclick: () => setAll(true) }, ui("expandAll")),
      h("button", { type: "button", class: "btn sm", id: "collapse-all", onclick: () => setAll(false) }, ui("collapseAll"))),
    h("ol", { class: "toc", id: "toc-list" }, keys.map(k => h("li", null, h("a", { href: "#sec-" + k },
      h("span", { class: "toc-t" }, secTitle(k)), h("span", { class: "toc-lead", "aria-hidden": "true" }),
      h("span", { class: "toc-n" }, sectionCount(k)), h("span", { class: "toc-w" }, secAnswer(k)))))));
  return nav;
}
// Everything after the hero moves into one column beside (or under) the Contents nav.
function layoutDoc(app) {
  const main = h("div", { class: "doc-main" });
  const heroEl = app.querySelector(".hero");
  while (heroEl.nextSibling) main.append(heroEl.nextSibling);
  app.append(h("div", { class: "doc" }, contentsCard(main), main));
  watchSections(main);
}

// The Contents row of the section under the reading line is marked current while the page scrolls.
const SPY_LINE = 0.15; // fraction of the viewport height, from the top
const SPY = { io: null, onScroll: null };
function watchSections(root) {
  if (SPY.io) SPY.io.disconnect();
  if (SPY.onScroll) removeEventListener("scroll", SPY.onScroll);
  const secs = [...root.querySelectorAll("details.fold[data-sec]")];
  if (!secs.length) return;
  const mark = () => {
    const line = innerHeight * SPY_LINE;
    let cur = secs[0];
    for (const d of secs) if (d.isConnected && d.getBoundingClientRect().top <= line) cur = d;
    document.querySelectorAll("nav.contents .toc a").forEach(a => {
      if (a.getAttribute("href") === "#" + cur.id) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
    });
  };
  // Scrolling moves the line; the observer also catches a section folding or opening above it.
  SPY.onScroll = mark;
  addEventListener("scroll", mark, { passive: true });
  if (typeof IntersectionObserver === "function") {
    SPY.io = new IntersectionObserver(mark, { rootMargin: `0px 0px -${Math.round((1 - SPY_LINE) * 100)}% 0px` });
    secs.forEach(d => SPY.io.observe(d));
  }
  mark();
}

// An in-page link into a folded section opens it before the browser scrolls to the target.
function wireSections() {
  document.addEventListener("click", e => {
    const a = e.target && e.target.closest ? e.target.closest('a[href^="#"]') : null;
    if (!a) return;
    let id = null;
    try { id = decodeURIComponent(a.getAttribute("href").slice(1)); } catch (err) { return; } // fail-open: a malformed link goes nowhere
    if (id && $(id)) openTo($(id));
  }, true);
  addEventListener("hashchange", onHash);
}
function onHash() {
  const id = hashId(), m = id && STEP_HASH.exec("#" + id);
  if (!id) return;
  if (P.tier === "heavy" && m && (m[1] === "compare" ? $("tab-compare") : P.scen[m[1]])) {
    openWalk();
    if (m[1] === "compare") selectTab("compare"); else selectTab(m[1], m[2] != null ? +m[2] : 0, false);
    $(m[1] === "compare" ? "compare-panel" : "stage").scrollIntoView({ block: "start" });
    return;
  }
  const t = P.tier === "light" ? showLightTarget(id) : $(id);
  if (t) { openTo(t); t.scrollIntoView({ block: "start" }); }
}

/* ============ diagrams: mermaid from cdnjs, loaded only when the page has a diagram ============ */

// Pinned build; integrity is cdnjs's own SRI for this file, checked against a hash of the download.
const MERMAID = {
  src: "https://cdnjs.cloudflare.com/ajax/libs/mermaid/11.15.0/mermaid.min.js",
  integrity: "sha512-HH52omhHpZF6RfVnGiQwYgYm4H/ya2xsZYLl5xJ4+tLfX+rN4+8zF7V/H/KLeicPrKZYi1g6iBmVkk2AhXTGlg==",
};
const MERMAID_LOAD_MS = 15000;
const DG_MIN_SCALE = 0.6; // smaller than this and a diagram's labels stop being readable
const DG = { load: null, seq: 0, onShow: null };

function loadMermaid() {
  if (DG.load) return DG.load;
  DG.load = new Promise((res, rej) => {
    const timer = setTimeout(() => rej(new Error("mermaid load timed out")), MERMAID_LOAD_MS);
    const done = ok => { clearTimeout(timer); ok && window.mermaid && typeof window.mermaid.render === "function" ? res(window.mermaid) : rej(new Error("mermaid did not load")); };
    document.head.append(h("script", { id: "mermaid-js", src: MERMAID.src, integrity: MERMAID.integrity, crossorigin: "anonymous",
      referrerpolicy: "no-referrer", async: true, onload: () => done(true), onerror: () => done(false) }));
  });
  DG.load.catch(() => {});
  return DG.load;
}
const isDark = () => P.theme === "dark" || (P.theme === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);

// mermaid's SVG string becomes nodes through an inert parser; securityLevel strict has already
// sanitised it, and scripts or on* handlers are dropped again here.
function svgFrom(markup, title) {
  const body = new DOMParser().parseFromString(markup, "text/html").body;
  const svg = body.querySelector("svg");
  if (!svg) throw new Error("mermaid returned no svg");
  svg.querySelectorAll("script").forEach(n => n.remove());
  for (const el of [svg, ...svg.querySelectorAll("*")]) for (const a of [...el.attributes]) if (/^on/i.test(a.name)) el.removeAttribute(a.name);
  // Shrinks to fit its box down to DG_MIN_SCALE of natural size; wider than that, it scrolls in the box.
  const natural = parseFloat(svg.style.maxWidth) || (svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal.width : 0);
  if (natural) {
    svg.setAttribute("width", String(Math.ceil(natural)));
    svg.style.maxWidth = "100%";
    svg.style.minWidth = Math.ceil(natural * DG_MIN_SCALE) + "px";
  }
  svg.removeAttribute("height");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", title);
  return document.adoptNode(svg);
}

function diagramsPanel(onShow) {
  if (!P.diagrams.length) return null;
  DG.onShow = onShow;
  const sw = P.diagrams.length > 1 ? h("div", { class: "seg dg-switch", role: "group", "aria-label": ui("diagrams") },
    P.diagrams.map((d, k) => h("button", { type: "button", "data-dg": String(k), "aria-pressed": String(k === P.dgCur), "aria-controls": "dg-fig",
      onclick: () => { P.dgCur = k; fillDiagram(); } }, tx(d.title)))) : null;
  return fold("diagrams", ui("diagrams"), [sw, h("figure", { class: "dg", id: "dg-fig", "aria-labelledby": "dg-title" })], "panel dgs");
}
function fillDiagram() {
  const fig = $("dg-fig"), d = P.diagrams[P.dgCur];
  if (!fig || !d) return;
  document.querySelectorAll(".dg-switch button").forEach(b => b.setAttribute("aria-pressed", String(+b.dataset.dg === P.dgCur)));
  const tag = stepTag(d), sid = d.scenario && P.scen[d.scenario] ? d.scenario : null;
  const watch = !sid ? null : DG.onShow
    ? h("button", { type: "button", class: "btn sm", onclick: () => DG.onShow(sid) }, h("span", { "aria-hidden": "true" }, "▶ "), ui("dgWatch"))
    : h("a", { href: "#sc-" + sid }, ui("dgWalk"));
  fig.classList.toggle("inferred", tag === "inferred");
  fig.replaceChildren(h("h3", { id: "dg-title", class: "dg-title" }, tx(d.title)),
    h("div", { class: "dg-box", id: "dg-box", tabindex: "0", role: "region", "aria-label": tx(d.title) }),
    h("figcaption", { class: "dg-cap" }, d.caption ? h("p", null, txNode(d.caption, { terms: true })) : null,
      h("p", { class: "chips" }, d.kind ? h("span", { class: "kind" }, ui("dgKind." + d.kind)) : null,
        h("span", { class: "tagchip t-" + tag }, ui("tag." + tag)), watch, widthToggle(fig),
        (d.ev || []).length <= EV_INLINE_MAX ? evShort(d.ev || []) : null),
      (d.ev || []).length > EV_INLINE_MAX ? evShort(d.ev) : null));
  drawDiagram();
}
// A long evidence list folds behind a count so the diagram stays the thing you read.
const EV_INLINE_MAX = 6;
function evShort(ids) {
  if (ids.length <= EV_INLINE_MAX) return ids.map(evidenceChip);
  return h("details", { class: "dg-ev" }, h("summary", null, ids.length + " " + ui("dgEv")),
    h("p", { class: "chips" }, ids.map(evidenceChip)));
}
// Beside the outline a wide diagram is squeezed: it takes the full width when it would not fit
// (DG.wide null = automatic), and the reader can switch either way.
function widthToggle(fig) {
  if (!fig.closest(".pair")) return null;
  return h("button", { type: "button", class: "btn sm dg-wide", "aria-pressed": String(!!pairOf(fig)?.classList.contains("wide")),
    onclick: e => { DG.wide = !pairOf(fig).classList.contains("wide"); setWide(fig, DG.wide); e.currentTarget.setAttribute("aria-pressed", String(DG.wide)); } },
    h("span", { "aria-hidden": "true" }, "⤢ "), ui("dgWide"));
}
const pairOf = el => el.closest(".pair");
function setWide(el, on) {
  const pair = pairOf(el);
  if (!pair) return;
  pair.classList.toggle("wide", on);
  document.querySelectorAll(".dg-wide").forEach(b => b.setAttribute("aria-pressed", String(on)));
}
const WIDE_RATIO = 1.15;
function fitWidth(box, svg) {
  if (DG.wide !== null && DG.wide !== undefined) { setWide(box, DG.wide); return; }
  const natural = svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal.width : 0;
  if (!box.clientWidth) return; // folded: nothing to measure
  const column = pairOf(box)?.classList.contains("wide") ? box.clientWidth / 2 : box.clientWidth; // side-by-side width
  setWide(box, natural > column * WIDE_RATIO);
}
async function drawDiagram() {
  const box = $("dg-box"), d = P.diagrams[P.dgCur], my = ++DG.seq, id = "dg-svg-" + my;
  if (!box || !d) return;
  box.dataset.state = "loading";
  box.replaceChildren(h("p", { class: "muted dg-wait", role: "status" }, ui("dgLoading")));
  let svg = null, why = "dgOffline";
  try {
    const mermaid = await loadMermaid();
    why = "dgFailed";
    mermaid.initialize({ startOnLoad: false, securityLevel: "strict", theme: isDark() ? "dark" : "default", fontFamily: getComputedStyle(document.body).fontFamily });
    svg = svgFrom((await mermaid.render(id, String(d.source))).svg, tx(d.title));
  } catch (e) {
    // fail-open: no network, a blocked CDN or a source mermaid rejects all show the source instead
    for (const leftover of [$(id), $("d" + id)]) if (leftover && !box.contains(leftover)) leftover.remove();
  }
  if (my !== DG.seq || !box.isConnected) return;
  box.dataset.state = svg ? "ready" : "fallback";
  box.replaceChildren(...(svg ? [svg] : [h("p", { class: "banner note dg-note", role: "note" }, ui(why)),
    h("pre", { class: "dg-src", "aria-label": tx(d.title) }, h("code", null, String(d.source)))]));
  if (svg) fitWidth(box, svg);
}
const redrawDiagram = () => { if ($("dg-box")) drawDiagram(); };

// The outline and the diagram sit side by side on a wide screen and stack below that.
function outlineAndDiagrams(jump, onShow) {
  const kids = [outlinePanel(jump), diagramsPanel(onShow)].filter(Boolean);
  if (kids.length < 2) return kids[0] || null;
  return h("div", { class: "pair" }, kids);
}

/* ============ system map: one picture of how the parts group and connect ============ */
let sysSeq = 0;
const SYS_READABLE_SCALE = 0.85; // share of its drawn size the smallest text keeps on a readable page (10.5px text stays near 9px)
function systemPanel(onShow) {
  const sys = P.doc.system;
  P.sysRefit = null;
  if (!sys || typeof SystemMap === "undefined") return null;
  const names = Object.create(null), nodesById = Object.create(null), kinds = new Set();
  let nParts = 0, nGroups = 0;
  (function walk(items) {
    for (const n of items) {
      names[n.id] = tx(n.label);
      nodesById[n.id] = n;
      if (Array.isArray(n.items)) { nGroups++; walk(n.items); }
      else { nParts++; if (n.kind) kinds.add(n.kind); }
    }
  })(sys.items);
  const narrow = innerWidth < NARROW_PX;
  const L = SystemMap.layout(sys, { tx, narrow }), R = SystemMap.route(sys, L, { tx });
  const holder = h("div", { class: "sys-holder", tabindex: "0", role: "region", "aria-label": ui("systemMap") });
  const SYS_MIN_SCALE = 0.7; // a wide map scrolls sideways before its labels shrink below this share of their size
  const svgOpts = { tx, id: "sm" + (++sysSeq), title: ui("sysSummary", { parts: nParts, groups: nGroups, links: sys.links.length }) };
  const jSteps = Array.isArray(sys.journey) ? sys.journey : [];
  const total = jSteps.length;
  if (P.sysStep > total) P.sysStep = 0;

  let stepper = null, stepCallout = null, journey = null;
  let allBtn = null, posEl = null;

  const applySysFocus = () => {
    const svg = holder.querySelector("svg.sysmap");
    if (!svg) return;
    const n = P.sysStep || 0;
    svg.classList.toggle("has-focus", n > 0);
    svg.querySelectorAll(".sys-focus, .sys-dim").forEach(el => el.classList.remove("sys-focus", "sys-dim"));
    if (n <= 0) return;
    const byId = new Map();
    svg.querySelectorAll("g.sys-part").forEach(g => byId.set(g.getAttribute("data-part"), g));
    svg.querySelectorAll("g.sys-group").forEach(g => byId.set(g.getAttribute("data-group"), g));
    const focusIds = new Set();
    const addWithAncestors = id => {
      let cur = id;
      while (cur && !focusIds.has(cur)) {
        focusIds.add(cur);
        const el = byId.get(cur);
        cur = el ? el.getAttribute("data-parent") : null;
      }
    };
    svg.querySelectorAll("path.sys-link").forEach(p => {
      const match = p.getAttribute("data-n") === String(n);
      p.classList.add(match ? "sys-focus" : "sys-dim");
      if (match) {
        const [a, b] = (p.getAttribute("data-link") || "").split("|");
        if (a) addWithAncestors(a);
        if (b) addWithAncestors(b);
      }
    });
    svg.querySelectorAll("g.sys-lbl").forEach(g => {
      const match = g.getAttribute("data-n") === String(n);
      g.classList.add(match ? "sys-focus" : "sys-dim");
    });
    svg.querySelectorAll("g.sys-part").forEach(g => {
      g.classList.add(focusIds.has(g.getAttribute("data-part")) ? "sys-focus" : "sys-dim");
    });
    svg.querySelectorAll("g.sys-group").forEach(g => {
      g.classList.add(focusIds.has(g.getAttribute("data-group")) ? "sys-focus" : "sys-dim");
    });
  };

  const renderStepUI = () => {
    if (!total) return;
    const n = P.sysStep || 0;
    if (allBtn) allBtn.setAttribute("aria-pressed", String(n === 0));
    if (posEl) posEl.textContent = n === 0 ? ui("sysAllCount", { n: total }) : ui("sysStepOf", { i: n, n: total });
    if (journey) {
      journey.querySelectorAll("li[data-step-n]").forEach(li => {
        const on = Number(li.dataset.stepN) === n;
        li.classList.toggle("is-focused", on);
        const badge = li.querySelector("button.sys-n");
        if (badge) badge.setAttribute("aria-pressed", String(on));
      });
    }
    if (!stepCallout) return;
    if (n <= 0) {
      stepCallout.hidden = true;
      stepCallout.replaceChildren();
      return;
    }
    const st = jSteps[n - 1];
    const seen = new Set(), callouts = [];
    for (const l of sys.links.filter(x => x.n === n)) {
      for (const id of [l.from, l.to]) {
        if (seen.has(id)) continue;
        seen.add(id);
        const node = nodesById[id];
        if (node && node.callout) callouts.push(h("li", { class: "sys-part-callout-item" }, h("b", null, names[id]), ": ", txNode(node.callout, { terms: true })));
      }
    }
    stepCallout.replaceChildren(
      h("div", { class: "sys-step-head" },
        h("span", { class: "sys-n", "aria-hidden": "true" }, String(n)),
        h("strong", null, txNode(st.title, { terms: true }))),
      st.why ? h("p", { class: "sys-step-why" }, txNode(st.why, { terms: true })) : null,
      callouts.length ? h("ul", { class: "sys-step-callouts" }, callouts) : null);
    stepCallout.hidden = false;
  };

  const focusStep = n => {
    if (!total) return;
    P.sysStep = clamp(Number(n) || 0, 0, total);
    applySysFocus();
    renderStepUI();
  };

  const draw = (L2, R2) => {
    holder.innerHTML = SystemMap.svg(sys, L2, R2, svgOpts);
    holder.firstElementChild.style.minWidth = Math.round(R2.bounds.w * SYS_MIN_SCALE) + "px";
    if (P.sysMark) P.sysMark();
    applySysFocus();
  };
  P.sysMark = null;
  draw(L, R);
  // Readable pages redraw once the column's real width is known: the columns drop until the text stays above 90% of its size.
  if (P.readable && !narrow) P.sysRefit = () => {
    const w = holder.clientWidth;
    if (!w) return;
    const c = SystemMap.arrange(sys, { tx, narrow, fitW: Math.round(w / SYS_READABLE_SCALE) });
    if (c.R.bounds.w !== R.bounds.w || c.R.bounds.h !== R.bounds.h) draw(c.L, c.R);
  };
  if (total) {
    holder.addEventListener("click", e => {
      const jump = e.target && e.target.closest ? e.target.closest("a.sys-jump") : null;
      if (!jump) return;
      const lbl = jump.querySelector(".sys-lbl[data-n]");
      const n = Number(jump.getAttribute("data-n") || (lbl && lbl.getAttribute("data-n")));
      if (n >= 1 && n <= total) {
        e.preventDefault();
        focusStep(n);
      }
    });
    allBtn = h("button", { type: "button", class: "btn sm sys-step-all", "aria-pressed": String(P.sysStep === 0), onclick: () => focusStep(0) }, ui("sysAllSteps"));
    posEl = h("span", { class: "sys-step-pos", "aria-live": "polite" }, P.sysStep ? ui("sysStepOf", { i: P.sysStep, n: total }) : ui("sysAllCount", { n: total }));
    stepper = h("div", { class: "sys-stepper", role: "group", "aria-label": ui("sysStepper") },
      allBtn,
      h("button", { type: "button", class: "btn sm sys-step-prev", onclick: () => focusStep(P.sysStep <= 1 ? total : P.sysStep - 1) }, ui("sysPrev")),
      posEl,
      h("button", { type: "button", class: "btn sm sys-step-next", onclick: () => focusStep(P.sysStep >= total ? 1 : P.sysStep + 1) }, ui("sysNext")));
    stepCallout = h("div", { class: "sys-step-callout", id: "sys-step-callout", "aria-live": "polite", hidden: true });
  }
  const styles = SystemMap.STYLES.filter(k => sys.links.some(l => (l.style || "call") === k));
  const key = (cls) => { const k = sv("svg", { class: "sys-key", viewBox: "0 0 30 10", width: 30, height: 10, "aria-hidden": "true" }); sv("path", { class: "sys-link " + cls, d: "M1 5 L29 5" }, k); return k; };
  const inferred = sys.links.some(l => l.tag === "inferred" || !(l.ev || []).length);
  const legend = h("ul", { class: "sys-legend", "aria-label": ui("sysLegend") },
    styles.map(k => h("li", null, key("st-" + k), h("span", null, ui("sysStyle." + k)))),
    inferred ? h("li", null, key("st-call inferred"), h("span", null, ui("sysInferred"))) : null,
    [...kinds].map(k => h("li", null, h("span", { class: "sys-swatch k-" + k, "aria-hidden": "true" }), h("span", null, ui("sysKind." + k)))));
  journey = total ? h("div", { class: "sys-journey" }, h("h3", null, ui("sysJourney")),
    h("ol", null, jSteps.map((st, i) => {
      const n = i + 1, sid = st.scenario && P.scen[st.scenario] ? st.scenario : null;
      const watch = !sid ? null : onShow
        ? h("button", { type: "button", class: "btn sm", onclick: () => onShow(sid) }, h("span", { "aria-hidden": "true" }, "▶ "), ui("dgWatch"))
        : h("a", { href: "#sc-" + sid }, ui("dgWalk"));
      return h("li", { id: "sys-j" + n, "data-step-n": String(n) },
        h("button", { type: "button", class: "sys-n", "aria-pressed": String(P.sysStep === n), "aria-label": ui("sysFocusStep", { n }), title: ui("sysFocusStep", { n }), onclick: () => focusStep(n) }, String(n)),
        h("div", null, h("p", { class: "sys-jt" }, txNode(st.title, { terms: true }), " ", watch),
          st.why ? h("p", { class: "sys-why" }, txNode(st.why, { terms: true })) : null,
          h("ul", { class: "sys-hops" }, sys.links.filter(l => l.n === n).map(l =>
            h("li", null, `${names[l.from]} → ${names[l.to]}`, l.label ? [" · ", h("span", { class: "muted" }, tx(l.label))] : null)))));
    }))) : null;
  if (total) renderStepUI();
  const cards = partCards(sys, holder);
  if (P.sysMark) P.sysMark();
  const table = h("details", { class: "sys-all" }, h("summary", null, ui("sysConnections", { n: sys.links.length })),
    h("div", { class: "tbl" }, h("table", null,
      h("thead", null, h("tr", null, ["sysFrom", "sysTo", "sysWhat", "sysStyleCol", "sysEv"].map(k => h("th", null, ui(k))))),
      h("tbody", null, sys.links.map(l => h("tr", null,
        h("td", null, names[l.from]), h("td", null, names[l.to]), h("td", null, l.label ? tx(l.label) : ""),
        h("td", null, ui("sysStyle." + (l.style || "call"))),
        h("td", null, (l.ev || []).length ? h("span", { class: "chips" }, evShort(l.ev)) : h("span", { class: "tagchip t-inferred" }, ui("tag.inferred")))))))));
  const cap = sys.caption ? h("p", { class: "muted sys-cap" }, txNode(sys.caption, { terms: true })) : null;
  return fold("system", ui("systemMap"), [sys.title ? h("h3", { class: "sys-title" }, tx(sys.title)) : null, cap, cards ? h("p", { class: "muted sys-hint" }, ui("rd.clickHint")) : null, holder, stepper, stepCallout, legend, journey, cards, table], "panel sys");
}

// Part cards (readable pages): a card for every part or group that has `about`. Clicking the same box on the map opens it.
function partCards(sys, holder) {
  const nodes = [];
  (function walk(items) { for (const n of items) { if (n.about) nodes.push(n); if (Array.isArray(n.items)) walk(n.items); } })(sys.items);
  if (!P.readable || !nodes.length) return null;
  const ids = new Set(nodes.map(n => n.id));
  const byId = new Map(nodes.map(n => [n.id, n]));
  const openCard = target => {
    const g = target && target.closest && target.closest("g.sys-part, g.sys-group");
    const id = g && (g.dataset.part || g.dataset.group), card = id && ids.has(id) && document.getElementById("card-" + id);
    if (!card) return false;
    openTo(card);
    card.scrollIntoView({ block: "nearest" });
    card.classList.add("flash");
    setTimeout(() => card.classList.remove("flash"), 1600);
    return true;
  };
  holder.addEventListener("click", e => { openCard(e.target); });
  holder.addEventListener("keydown", e => {
    if (e.key !== "Enter" && e.key !== " ") return;
    if (openCard(e.target)) e.preventDefault();
  });
  P.sysMark = () => holder.querySelectorAll("g.sys-part, g.sys-group").forEach(g => {
    const id = g.dataset.part || g.dataset.group, n = byId.get(id);
    if (!n) return;
    g.classList.add("has-card");
    g.setAttribute("tabindex", "0");
    g.setAttribute("role", "button");
    g.setAttribute("aria-label", tx(n.label));
  });
  const card = n => {
    const a = n.about, rows = [["rd.takes", a.takes], ["rd.gives", a.gives], ["rd.why", a.why]].filter(r => r[1]);
    const ev = (a.ev || []).length ? h("span", { class: "chips" }, evShort(a.ev)) : h("span", { class: "tagchip t-inferred" }, ui("tag.inferred"));
    return h("details", { class: "sys-card", id: "card-" + n.id },
      h("summary", null, h("span", { class: "sys-card-n" }, tx(n.label)), " ", h("span", { class: "sys-card-d" }, tx(a.does))),
      h("div", { class: "sys-card-b" },
        n.sub ? h("p", { class: "muted" }, tx(n.sub)) : null,
        n.callout ? h("p", { class: "sys-part-callout" }, txNode(n.callout, { terms: true })) : null,
        h("p", { class: "sys-card-does" }, txNode(a.does, { terms: true })),
        rows.length ? h("dl", null, rows.map(r => h("div", null, h("dt", null, ui(r[0])), h("dd", null, txNode(r[1], { terms: true }))))) : null,
        h("p", { class: "chips" }, ev),
        a.open ? h("p", null, h("a", { class: "btn sm", href: "../" + a.open.page + "/index.html" }, "→ ", a.open.title ? tx(a.open.title) : ui("rd.deeper"))) : null));
  };
  return h("div", { class: "sys-parts" }, h("h3", null, ui("rd.partsTitle")), nodes.map(card));
}

/* ============ before you watch: purpose, scope, entry points, terms ============ */

// onShow(scenarioId) switches the player to that scenario (heavy); light links to its section.
// The hero leads with the TL;DR's "what" when there is one; the purpose then opens this section
// unless it says the same. Each list shows its first few items behind a "Show all".
const SCOPE_SHOWN = 4;
const OTHER_ROUTES_SHOWN = 3;
function beforeWatch(onShow) {
  const c = P.doc.context;
  if (!c && !P.terms.length) return null;
  const parts = [];
  if (c) {
    const head = heroSummary(P.doc).purpose;
    if (c.purpose && textKey(c.purpose) !== textKey(head)) parts.push(h("p", { class: "purpose" }, txNode(c.purpose, { terms: true })));
    if (c.why_now) parts.push(h("p", { class: "why" }, h("b", null, ui("whyNow")), " ", txNode(c.why_now)));
    const list = (k, items) => {
      const ul = h("ul", { id: "scope-" + k }, items.map(x => h("li", null, txNode(x))));
      return h("div", { class: "scope s-" + k }, h("h3", null, ui((P.doc.subject || {}).kind === "pr" ? k : k + "Page")), ul,
        showAll(ul, [...ul.children].map((li, i) => i < SCOPE_SHOWN), ui("showAll", { n: items.length })));
    };
    parts.push(h("div", { class: "scopes" }, list("inScope", c.in_scope || []),
      (c.out_of_scope || []).length ? list("outScope", c.out_of_scope) : null));
    if ((c.entry_points || []).length) parts.push(entryTable(c.entry_points, onShow));
  }
  if (P.terms.length) parts.push(termCloud());
  return fold("before", ui("beforeWatch"), parts, "panel before");
}
// Hides the rows not kept and returns the button that shows them all (null when nothing is hidden).
function showAll(holder, keep, label) {
  const extra = [...holder.children].filter((r, i) => !keep[i]);
  if (!extra.length) return null;
  extra.forEach(r => { r.hidden = true; });
  const button = h("button", { type: "button", class: "btn sm show-all", "aria-expanded": "false", "aria-controls": holder.id }, label);
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(open));
    button.textContent = open ? ui("showFewer") : label;
    extra.forEach(r => { r.hidden = !open; });
  });
  return button;
}
// Terms as chips that show their meaning in the shared popup; the full list is one toggle away.
function termCloud() {
  const termList = h("dl", { id: "terms-list", hidden: !P.readable }, P.terms.map((t, i) => h("div", null,
    h("dt", null, t.term), h("dd", { id: "term-def-" + i }, txNode(t.means), t.example ? [" ", h("code", null, tx(t.example))] : null))));
  const button = h("button", { type: "button", class: "btn sm terms-toggle", "aria-expanded": String(!!P.readable), "aria-controls": "terms-list" }, ui(P.readable ? "hideTerms" : "listTerms"));
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(open));
    button.textContent = ui(open ? "hideTerms" : "listTerms");
    termList.hidden = !open;
  });
  return h("div", { class: "terms" }, h("h3", null, P.readable ? ui("rd.termsTitle") : ui("terms")),
    h("ul", { class: "term-cloud" }, P.terms.map((t, i) => h("li", null,
      h("button", { type: "button", class: "term chip-term", "data-term": String(i), "aria-describedby": "term-def-" + i }, t.term)))),
    button, termList);
}

function entryTable(eps, onShow) {
  const walk = ep => {
    const s = ep.scenario && P.scen[ep.scenario], note = ep.note ? txNode(ep.note) : null;
    if (!s) return note || h("span", { class: "muted" }, ui("sameGates"));
    const go = onShow
      ? h("button", { type: "button", class: "btn sm", onclick: () => onShow(ep.scenario) }, h("span", { "aria-hidden": "true" }, "▶ "), ui("animated"))
      : h("a", { href: "#sc-" + ep.scenario }, ui("walked"));
    return [go, " ", h("span", { class: "muted" }, tx(s.title)), note ? [" · ", note] : null];
  };
  const animated = eps.map(ep => !!(ep.scenario && P.scen[ep.scenario]));
  let others = 0;
  const keep = animated.map(a => a || others++ < OTHER_ROUTES_SHOWN);
  const body = h("tbody", { id: "ep-rows" }, eps.map(ep => h("tr", null,
    h("td", null, h("code", null, tx(ep.label)), ep.ev ? [" ", evidenceChip(ep.ev)] : null),
    h("td", null, ep.kind ? h("span", { class: "kind" }, ui("epKind." + ep.kind)) : null),
    h("td", null, walk(ep)))));
  const label = ui(eps.every(ep => ep.kind === "route") ? "showAllRoutes" : "showAllEntries", { n: eps.length });
  return h("div", { class: "eps" }, h("h3", null, ui("entryPoints")), h("div", { class: "tbl" }, h("table", null,
    h("thead", null, h("tr", null, h("th", null, ui("entryCol")), h("th", null, ui("entryKindCol")), h("th", null, ui("walkCol")))),
    body)), showAll(body, keep, label));
}

// One shared popup shows a term's meaning on hover, on focus and on tap; Esc or a tap elsewhere
// closes it. Screen readers get the meaning from aria-describedby, so the popup is aria-hidden.
const TIP = { el: null, btn: null, pinned: false, timer: 0 };
const TIP_HIDE_MS = 160; // long enough to move the pointer from the term onto the popup
const TIP_GAP = 6;
const TIP_EDGE = 8;
function tipEl() {
  if (TIP.el && TIP.el.isConnected) return TIP.el;
  TIP.el = h("div", { class: "term-tip", id: "term-tip", "aria-hidden": "true", hidden: true });
  TIP.el.addEventListener("mouseenter", () => clearTimeout(TIP.timer));
  TIP.el.addEventListener("mouseleave", () => { if (!TIP.pinned) hideTipSoon(); });
  document.body.append(TIP.el);
  return TIP.el;
}
function showTip(btn, opts) {
  const t = P.terms[+btn.dataset.term];
  if (!t) return;
  clearTimeout(TIP.timer);
  if (TIP.btn && TIP.btn !== btn) TIP.btn.classList.remove("open");
  const el = tipEl();
  el.replaceChildren(h("b", null, t.term), " ", txNode(t.means), t.example ? h("code", null, tx(t.example)) : null);
  el.hidden = false;
  TIP.btn = btn; TIP.pinned = !!(opts && opts.pinned);
  btn.classList.add("open");
  const r = btn.getBoundingClientRect(), vw = document.documentElement.clientWidth;
  const left = clamp(r.left, TIP_EDGE, Math.max(TIP_EDGE, vw - el.offsetWidth - TIP_EDGE));
  const below = r.bottom + TIP_GAP + el.offsetHeight <= innerHeight || r.top < el.offsetHeight + TIP_GAP;
  el.style.left = (left + scrollX) + "px";
  el.style.top = ((below ? r.bottom + TIP_GAP : r.top - TIP_GAP - el.offsetHeight) + scrollY) + "px";
}
function hideTip() {
  clearTimeout(TIP.timer);
  if (TIP.el) TIP.el.hidden = true;
  if (TIP.btn) TIP.btn.classList.remove("open");
  TIP.btn = null; TIP.pinned = false;
}
function hideTipSoon() { clearTimeout(TIP.timer); TIP.timer = setTimeout(hideTip, TIP_HIDE_MS); }
function wireTerms() {
  const termOf = e => (e.target && e.target.closest ? e.target.closest(".term") : null);
  document.addEventListener("mouseover", e => { const b = termOf(e); if (b && !TIP.pinned) showTip(b); });
  document.addEventListener("mouseout", e => { const b = termOf(e); if (b && !TIP.pinned && !b.contains(e.relatedTarget)) hideTipSoon(); });
  document.addEventListener("focusin", e => { const b = termOf(e); if (b && TIP.btn !== b) showTip(b); });
  document.addEventListener("focusout", e => { if (termOf(e) && !(TIP.el && TIP.el.contains(e.relatedTarget))) hideTip(); });
  document.addEventListener("click", e => {
    const b = termOf(e);
    if (b) { if (TIP.btn === b && TIP.pinned) hideTip(); else showTip(b, { pinned: true }); return; }
    if (TIP.pinned && !(TIP.el && TIP.el.contains(e.target))) hideTip();
  });
  document.addEventListener("keydown", e => { if (e.key === "Escape" && TIP.el && !TIP.el.hidden) { e.preventDefault(); hideTip(); } });
  addEventListener("resize", hideTip);
}

/* ============ origin of a scenario ============ */

const ORIGINS = ["in-code", "what-if", "found-in-review"];
const ORIGIN_MARK = { "in-code": "✓", "what-if": "?", "found-in-review": "•" };
function originBanner(s) {
  if (!ORIGINS.includes(s.origin)) return null;
  return h("p", { class: "banner origin o-" + s.origin, role: "note" }, h("b", { "aria-hidden": "true" }, ORIGIN_MARK[s.origin]), " ", ui("origin." + s.origin));
}
const isWhatIfIssue = s => !!(s && s.severity && s.origin === "what-if");
const whatIfChip = s => (isWhatIfIssue(s) ? h("span", { class: "wi" }, ui("whatIf")) : null);

/* ============ workflow outline ============ */

// jump(scenarioId, step) shows that step: the player in heavy, the card in light.
function outlinePanel(jump) {
  if (!P.outline.length) return null;
  const plain = plainOutline();
  const blocks = P.outline.map((o, oi) => h("div", { class: "ol" },
    h("h3", null, h("code", null, tx(o.title)), plain && P.scen[o.scenario] ? h("span", { class: "ol-sc" }, " · ", tx(P.scen[o.scenario].title)) : null),
    h("ol", { class: "ol-lines" }, (o.lines || []).map((ln, li) => h("li", null, plain && ln.says ? outlineSays(o, oi, ln, li, jump) : outlineLine(o, oi, ln, li, jump))))));
  if (!plain) return fold("outline", ui("outline"), blocks, "panel outline");
  const body = h("div", { class: "ol-body ol-hide-code" }, blocks);
  const toggle = h("button", { type: "button", class: "btn sm", "aria-pressed": "false" }, ui("rd.showCode"));
  toggle.addEventListener("click", () => {
    const on = body.classList.toggle("ol-hide-code") === false;
    toggle.setAttribute("aria-pressed", String(on));
    toggle.textContent = ui(on ? "rd.hideCode" : "rd.showCode");
  });
  return fold("outline", ui("rd.outlineTitle"), [h("p", { class: "ol-tools" }, toggle), body], "panel outline plain");
}
// One outline line in plain words: the sentence, the code under it, and a link to the step that plays it out, named by its title.
function outlineSays(o, oi, ln, li, jump) {
  const theirs = P.entries[o.scenario] || [];
  const steps = (ln.steps || []).filter(j => Number.isInteger(j) && theirs[j]);
  const inferred = ln.tag === "inferred" || !ln.ev;
  const to = steps.length ? `${o.scenario}.${steps[0]}` : null;
  const name = steps.length ? "→ " + tx(theirs[steps[0]].step.t) + (steps.length > 1 ? ` +${steps.length - 1}` : "") : null;
  const link = !steps.length ? null : P.tier === "heavy"
    ? h("button", { type: "button", class: "link ol-go", onclick: () => jump(o.scenario, steps[0]) }, name)
    : h("a", { class: "ol-go", href: "#" + to, onclick: () => jump(o.scenario, steps[0]) }, name);
  return h("div", { class: "ol-line ol-plain" + (inferred ? " inferred" : ""), "data-ol": oi + "." + li, style: "--ind:" + clamp(+ln.indent || 0, 0, 6),
                    title: ln.ev ? evidenceLabel(ln.ev) : ui("tag.inferred") },
    h("p", { class: "ol-says" }, txNode(ln.says, { terms: true })), h("code", { class: "ol-code" }, ln.code), link);
}
function outlineLine(o, oi, ln, li, jump) {
  const theirs = P.entries[o.scenario] || [];
  const steps = (ln.steps || []).filter(j => Number.isInteger(j) && theirs[j]);
  const inferred = ln.tag === "inferred" || !ln.ev;
  const attrs = { class: "ol-line" + (inferred ? " inferred" : ""), "data-ol": oi + "." + li, style: "--ind:" + clamp(+ln.indent || 0, 0, 6),
                  title: ln.ev ? evidenceLabel(ln.ev) : ui("tag.inferred") };
  const body = [h("code", null, ln.code), steps.length ? h("span", { class: "ol-n" }, ui("stepRef", { n: steps.map(j => j + 1).join(", ") })) : null];
  if (!steps.length) return h("div", attrs, body);
  const to = `${o.scenario}.${steps[0]}`;
  if (P.tier === "heavy") return h("button", Object.assign(attrs, { type: "button", onclick: () => jump(o.scenario, steps[0]) }), body);
  return h("a", Object.assign(attrs, { href: "#" + to, onclick: () => jump(o.scenario, steps[0]) }), body);
}
function markOutline(sid, i) {
  const on = new Set(outlineHits(P.outline, P.entries, sid, i).map(x => x.o + "." + x.l));
  document.querySelectorAll(".ol-line[data-ol]").forEach(b => {
    const cur = on.has(b.dataset.ol);
    b.classList.toggle("cur", cur);
    if (cur && b.tagName !== "DIV") b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
  });
}

/* ============ code for a step: pseudocode and the real lines at the pinned commit ============ */

function stepCode(sid, i) {
  const step = P.entries[sid][i].step;
  let pseudo = null, fromOutline = false;
  if (Array.isArray(step.code) && step.code.length) pseudo = step.code.map(c => ({ code: String(c), indent: 0 }));
  else {
    const hits = outlineHits(P.outline, P.entries, sid, i).map(x => P.outline[x.o].lines[x.l]);
    if (hits.length) { pseudo = hits.map(ln => ({ code: ln.code, indent: clamp(+ln.indent || 0, 0, 6) })); fromOutline = true; }
  }
  return { pseudo, fromOutline, snips: stepSnippets(step, P.snippets) };
}
const PSEUDO_INDENT = "  ";
function pseudoBlock(pseudo, fromOutline) {
  return h("div", { class: "pseudo" }, fromOutline ? h("p", { class: "muted src" }, ui("fromOutline")) : null,
    h("pre", { tabindex: "0" }, h("code", null, pseudo.map(l => PSEUDO_INDENT.repeat(l.indent) + l.code).join("\n"))));
}
function snippetList(snips) {
  return snips.map(s => {
    const href = evidenceHref(s.ev), where = `${s.path}:${s.hl}`;
    const head = [href ? h("a", { href, target: "_blank", rel: "noopener" }, h("code", null, where)) : h("code", null, where),
      s.sha ? h("code", { class: "muted", title: s.sha }, "@" + s.sha.slice(0, 7)) : null];
    return h("figure", { class: "snip" }, h("figcaption", null, head),
      h("pre", { tabindex: "0" }, h("code", null, s.lines.map((t, k) => {
        const n = s.start + k, hl = n === s.hl;
        return h("span", { class: "ln" + (hl ? " hl" : "") }, h("span", { class: "lno", "aria-hidden": "true" }, String(n)), t + "\n");
      }))));
  });
}
// Light: under a static card, the pseudocode then the real code, folded.
function cardCode(sid, i) {
  const c = stepCode(sid, i);
  if (!c.pseudo && !c.snips.length) return null;
  return h("details", { class: "card-code" }, h("summary", null, ui("code")),
    c.pseudo ? [h("h4", null, ui("pseudo")), pseudoBlock(c.pseudo, c.fromOutline)] : null,
    c.snips.length ? [h("h4", null, ui("real")), snippetList(c.snips)] : null);
}
// Heavy: the pane follows the player; the Real code tab exists only while the step has a snippet.
function codePane() {
  const tab = (k, label) => h("button", { type: "button", id: "code-" + k, "aria-pressed": "false", "aria-controls": "code-body", onclick: () => { PL.codeView = k; renderCode(PL.sid, PL.i); } }, label);
  return h("section", { class: "panel codepane", id: "codepane", "aria-labelledby": "code-h" },
    h("div", { class: "code-head" }, h("h2", { id: "code-h" }, ui("code")),
      h("div", { class: "seg", role: "group", "aria-label": ui("code") }, tab("pseudo", ui("pseudo")), tab("real", ui("real")))),
    h("div", { id: "code-body", class: "code-body" }));
}
function renderCode(sid, i) {
  const box = $("codepane"), sts = P.states[sid];
  if (!box) return;
  box.hidden = !Array.isArray(sts) || !sts[i];
  if (box.hidden) return;
  const c = stepCode(sid, i), real = c.snips.length > 0;
  const view = real && (PL.codeView === "real" || !c.pseudo) ? "real" : "pseudo";
  $("code-real").hidden = !real;
  $("code-pseudo").setAttribute("aria-pressed", String(view === "pseudo"));
  $("code-real").setAttribute("aria-pressed", String(view === "real"));
  $("code-body").replaceChildren(...(view === "real" ? snippetList(c.snips)
    : c.pseudo ? [pseudoBlock(c.pseudo, c.fromOutline)] : [h("p", { class: "muted" }, ui("noCode"))]));
}

function issuesPanel(onShow) {
  const issues = P.doc.scenarios.filter(s => s.severity);
  if (!issues.length) return null;
  const rows = issues.map(s => h("tr", null,
    h("td", null, h("span", { class: "kind" }, ui("kind." + s.kind)), " ", whatIfChip(s), whatIfChip(s) ? " " : null, onShow ? h("button", { type: "button", class: "link", onclick: () => onShow(s.id) }, tx(s.title)) : h("a", { href: "#sc-" + s.id }, tx(s.title))),
    h("td", null, h("span", { class: "sev s-" + s.severity }, ui("severity." + s.severity))),
    h("td", null, s.fixed_by ? s.fixed_by.map(f => {
      const fs = P.scen[f];
      return onShow ? h("button", { type: "button", class: "link", onclick: () => onShow(f) }, tx(fs ? fs.title : f)) : h("a", { href: "#sc-" + f }, tx(fs ? fs.title : f));
    }) : h("span", { class: "muted" }, ui("open")))));
  return fold("issues", ui("issues"),
    h("div", { class: "tbl" }, h("table", null,
      h("thead", null, h("tr", null, h("th", null, ui("issueCol")), h("th", null, ui("severityCol")), h("th", null, ui("fixCol")))),
      h("tbody", null, rows))), "panel");
}

function decisionPanel(onShow) {
  const d = P.doc.decision;
  if (!d) return null;
  const opts = d.options.map(o => {
    const chosen = o.id === d.chosen;
    return h("article", { class: "opt" + (chosen ? " chosen" : "") + (o.fit === "fail" ? " fails" : "") },
      h("div", { class: "opt-head" }, h("h3", null, tx(o.label)),
        h("span", { class: "fit f-" + o.fit }, o.fit === "pass" ? ui("solves") : ui("notSolves")),
        chosen ? h("span", { class: "chosen-b" }, ui("chosen")) : null),
      h("div", { class: "pc" },
        h("div", null, h("h4", null, ui("pros")), h("ul", { class: "pros" }, o.pros.map(x => h("li", null, txNode(x))))),
        h("div", null, h("h4", null, ui("cons")), h("ul", { class: "cons" }, o.cons.map(x => h("li", null, txNode(x)))))),
      o.scenario && P.scen[o.scenario] ? (onShow ? h("button", { type: "button", class: "link", onclick: () => onShow(o.scenario) }, ui("showScenario"))
        : h("a", { class: "link", href: "#sc-" + o.scenario }, ui("showScenario"))) : null);
  });
  return fold("decision", ui("decision"), [
    h("div", { class: "opts" }, opts),
    h("dl", { class: "dec" },
      h("div", null, h("dt", null, ui("deciding")), h("dd", null, txNode(d.deciding_factor))),
      h("div", null, h("dt", null, ui("revisit")), h("dd", null, txNode(d.revisit_when))),
      h("div", null, h("dt", null, ui("source")), h("dd", null, h("code", null, d.source))))], "panel decision");
}

function numbersPanel() {
  const names = Object.keys(P.numbers);
  if (!names.length) return null;
  // With no Evidence section the tag legend lives here, so what each tag means is never lost.
  const legend = Object.keys(P.doc.evidence || {}).length ? null : howto();
  return fold("numbers", ui("numbers"), [legend,
    h("div", { class: "tbl" }, h("table", null,
      h("thead", null, h("tr", null, h("th", null, ui("nameCol")), h("th", null, ui("valueCol")), h("th", null, ui("tagCol")), h("th", null, ui("backedCol")))),
      h("tbody", null, names.map(k => {
        const n = P.numbers[k];
        return h("tr", null, h("td", null, h("code", null, k)), h("td", { class: "n" }, fmtNumber(n)),
          h("td", null, h("span", { class: "tagchip t-" + n.tag }, ui("tag." + n.tag))),
          h("td", null, n.tag === "verified" && n.ev ? evidenceChip(n.ev) : raw(n.tag === "measured" ? n.source : n.basis)));
      }))))], "panel");
}

function evidencePanel() {
  const ids = Object.keys(P.doc.evidence || {});
  if (!ids.length) return null;
  return fold("evidence", ui("evidence", { n: ids.length }), [howto(),
    h("div", { class: "tbl" }, h("table", null,
      h("thead", null, h("tr", null, h("th", null, ui("idCol")), h("th", null, ui("whereCol")), h("th", null, ui("checkCol")))),
      h("tbody", null, ids.map(id => {
        const e = P.doc.evidence[id];
        const check = own(e, "absent") ? ui("absenceCheck", { pattern: e.git_grep, hits: e.hits }) + " · " + e.path : ui("anchorCheck", { anchor: e.anchor });
        return h("tr", null, h("td", null, h("code", null, id)), h("td", null, evidenceChip(id)), h("td", null, check));
      }))))], "panel ev-panel");
}

// Every function and class in the files behind the page, as `flow build` read them from git.
function referencePanel() {
  if (!P.reference.length) return null;
  const files = P.reference.map(f => h("div", { class: "ref-file" },
    h("h3", null, h("code", null, f.path)),
    f.doc ? h("p", { class: "muted" }, f.doc) : null,
    h("div", { class: "tbl" }, h("table", null,
      h("thead", null, h("tr", null, ["symbolCol", "linesCol", "whatCol", "usedCol", "branchesCol"].map(k => h("th", null, ui(k))))),
      h("tbody", null, f.symbols.map(s => h("tr", { id: "ref-" + f.path + ":" + s.name },
        h("td", null, h("code", { title: s.signature }, s.name), (s.decorators || []).map(d => h("div", { class: "muted" }, h("code", null, "@" + d)))),
        h("td", { class: "n" }, s.line + "–" + s.end),
        h("td", null, s.note ? txNode(s.note) : s.doc ? s.doc : h("span", { class: "muted" }, ui("noDoc"))),
        h("td", null, (s.used_by || []).length ? s.used_by.map((u, i) => [i ? ", " : "", h("code", null, u)]) : "—"),
        h("td", { class: "n" }, String(s.branches)))))))));
  return fold("reference", ui("reference"), [h("p", { class: "muted" }, ui("refLede")), files], "panel ref-panel");
}

function footer() { return h("footer", { class: "foot" }, h("p", null, ui("footer", { tier: P.tier }))); }

function banners(st) {
  const out = [];
  for (const x of st.hazards) out.push(h("p", { class: "banner hazard", role: "note" }, h("b", null, "!"), " ", ui("hazard", { cache: label(x.cache), key: x.key, store: label(x.store), skey: x.store_key })));
  for (const x of st.skipped || []) out.push(h("p", { class: "banner skipped", role: "note" }, h("b", null, "✓"), " ", ui("skipped", { cache: label(x.cache), key: x.key, store: label(x.store), skey: x.store_key, read: valueText(x.read), current: valueText(x.current) })));
  for (const f of st.failures) out.push(h("p", { class: "banner failure", role: "note" }, h("b", null, "×"), " ", ui("failed", { node: label(f.node), label: f.label ? tx(f.label) : "" })));
  for (const n of st.notes) out.push(h("p", { class: "banner note" }, txNode(n)));
  return out;
}

function stepChips(step) {
  const tag = stepTag(step);
  return h("p", { class: "chips" },
    h("span", { class: "tagchip t-" + tag }, ui("tag." + tag)),
    (step.ev || []).map(evidenceChip));
}

function itemEvidence(item) {
  const ev = Array.isArray(item && item.ev) && item.ev.length ? evShort(item.ev) : [h("span", { class: "tagchip t-inferred" }, ui("tag.inferred"))];
  return h("p", { class: "chips" }, ev);
}

/* ============ visual mental-model aids (analogy, contrast, cards) ============ */

function visualsPanel() {
  const aids = Array.isArray(P.doc.visual_aids) ? P.doc.visual_aids : [];
  if (!aids.length) return null;
  const renderSide = (side, cls) => h("div", { class: "va-side " + cls },
    h("h4", null, tx(side.label)),
    Array.isArray(side.visual) && side.visual.length
      ? h("ul", { class: "va-visual-chips" }, side.visual.map(v => h("li", null, h("code", null, tx(v))))) : null,
    h("p", { class: "va-state" }, txNode(side.state, { terms: true })),
    h("p", { class: "va-outcome" }, h("b", null, ui("vaOutcome")), " ", txNode(side.outcome, { terms: true })));
  const renderAid = aid => {
    const head = h("div", { class: "va-head" },
      h("span", { class: "pill va-kind k-" + aid.kind }, ui("vaKind." + aid.kind)),
      h("h3", null, tx(aid.title)));
    let body = null;
    if (aid.kind === "analogy") {
      body = [
        h("p", { class: "va-anchor" }, h("b", null, ui("vaAnchor")), " ", txNode(aid.anchor, { terms: true })),
        h("div", { class: "tbl" }, h("table", { class: "va-map" },
          h("thead", null, h("tr", null, h("th", null, ui("vaFamiliar")), h("th", null, ui("vaConcept")))),
          h("tbody", null, (aid.maps || []).map(m => h("tr", null,
            h("td", null, txNode(m.familiar, { terms: true })),
            h("td", null, txNode(m.concept, { terms: true }))))))),
        aid.breaks_when ? h("p", { class: "va-breaks" }, h("b", null, ui("vaBreaksWhen")), " ", txNode(aid.breaks_when, { terms: true })) : null,
      ];
    } else if (aid.kind === "contrast") {
      body = h("div", { class: "va-sides" }, renderSide(aid.before, "va-before"), renderSide(aid.after, "va-after"));
    } else if (aid.kind === "cards") {
      body = h("ol", { class: "va-step-cards" }, (aid.cards || []).map((c, idx) => h("li", { class: "va-step-card" },
        h("div", { class: "va-step-head" }, h("span", { class: "va-step-n", "aria-hidden": "true" }, String(idx + 1)), h("h4", null, tx(c.label))),
        c.visual ? h("p", { class: "va-visual-line" }, h("code", { class: "va-visual-badge" }, tx(c.visual))) : null,
        h("p", { class: "va-step-summary" }, txNode(c.summary, { terms: true })),
        c.highlight ? h("p", { class: "va-step-hl" }, txNode(c.highlight, { terms: true })) : null)));
    }
    return h("article", { class: "va-card va-" + aid.kind, id: "va-" + aid.id },
      head, body,
      aid.caption ? h("p", { class: "muted va-cap" }, txNode(aid.caption, { terms: true })) : null,
      itemEvidence(aid));
  };
  return fold("visuals", ui("visualsTitle"), h("div", { class: "va-list" }, aids.map(renderAid)), "panel visuals");
}

/* ============ opt-in evolution ladder (v1 -> v2 -> v3) ============ */

function evolutionPanel(onShow) {
  const evo = P.doc.evolution;
  if (!evo || !Array.isArray(evo.stages) || !evo.stages.length) return null;
  const stages = evo.stages;
  const rail = h("div", { class: "seg evo-rail", role: "group", "aria-label": ui("evoRail") });
  const list = h("ol", { class: "evo-stages" });
  const selectStage = which => {
    rail.querySelectorAll("button[data-stage]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.stage === which)));
    list.querySelectorAll("li.evo-stage").forEach(li => { li.hidden = which !== "all" && li.dataset.stage !== which; });
  };
  rail.append(h("button", { type: "button", "data-stage": "all", "aria-pressed": "true", onclick: () => selectStage("all") }, ui("evoAllStages")));
  stages.forEach((st, idx) => {
    rail.append(h("button", { type: "button", "data-stage": String(idx), "aria-pressed": "false", "aria-label": `${st.version}: ${tx(st.label)}`, onclick: () => selectStage(String(idx)) }, st.version));
    const isFinal = idx === stages.length - 1;
    const status = st.breaks ? h("span", { class: "evo-status is-breaks" }, ui("evoBreaksBadge"))
      : isFinal ? h("span", { class: "evo-status is-holds" }, ui("evoHolds")) : null;
    const scJump = st.scenario && P.scen[st.scenario]
      ? (onShow ? h("button", { type: "button", class: "link", onclick: () => onShow(st.scenario) }, ui("showScenario"))
        : h("a", { class: "link", href: "#sc-" + st.scenario }, ui("showScenario"))) : null;
    list.append(h("li", { class: "evo-stage" + (st.breaks ? " has-breaks" : isFinal ? " is-final" : ""), "data-stage": String(idx) },
      h("div", { class: "evo-head" }, h("span", { class: "evo-ver" }, st.version), h("h3", null, tx(st.label)), status),
      st.fixes_from_prev ? h("p", { class: "evo-fixes" }, h("b", null, ui("evoFixesPrev")), " ", txNode(st.fixes_from_prev, { terms: true })) : null,
      h("p", { class: "evo-idea" }, txNode(st.idea, { terms: true })),
      st.breaks ? h("p", { class: "evo-breaks" }, h("b", null, ui("evoBreaks")), " ", txNode(st.breaks, { terms: true })) : null,
      h("div", { class: "evo-foot" }, itemEvidence(st), scJump)));
  });
  return fold("evolution", secTitle("evolution"), [
    evo.caption ? h("p", { class: "muted evo-cap" }, txNode(evo.caption, { terms: true })) : null,
    rail, list,
  ], "panel evolution");
}

/* ============ optional collapsible stress-test lenses ============ */

const LENS_KIND_ORDER = ["security", "concurrency", "ux", "scale", "failure", "ops"];
function lensesPanel(onShow) {
  const lenses = Array.isArray(P.doc.lenses) ? P.doc.lenses : [];
  if (!lenses.length) return null;
  const presentKinds = LENS_KIND_ORDER.filter(k => lenses.some(l => l.kind === k));
  const filters = h("div", { class: "seg lens-filters", role: "group", "aria-label": ui("lensFilter") });
  const grid = h("div", { class: "lens-grid" });
  const filterBy = kind => {
    filters.querySelectorAll("button[data-kind]").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.kind === kind)));
    grid.querySelectorAll("article.lens-card").forEach(c => { c.hidden = kind !== "all" && c.dataset.kind !== kind; });
  };
  filters.append(h("button", { type: "button", "data-kind": "all", "aria-pressed": "true", onclick: () => filterBy("all") }, ui("lensAll")));
  for (const k of presentKinds) {
    filters.append(h("button", { type: "button", "data-kind": k, "aria-pressed": "false", onclick: () => filterBy(k) }, ui("lensKind." + k)));
  }
  for (const ln of lenses) {
    const scJump = ln.scenario && P.scen[ln.scenario]
      ? (onShow ? h("button", { type: "button", class: "link", onclick: () => onShow(ln.scenario) }, ui("showScenario"))
        : h("a", { class: "link", href: "#sc-" + ln.scenario }, ui("showScenario"))) : null;
    grid.append(h("article", { class: "lens-card", id: "lens-" + ln.id, "data-kind": ln.kind },
      h("div", { class: "lens-head" },
        h("span", { class: "pill lens-kind k-" + ln.kind }, ui("lensKind." + ln.kind)),
        ln.severity ? h("span", { class: "sev s-" + ln.severity }, ui("severity." + ln.severity)) : null,
        h("h3", null, tx(ln.label))),
      h("p", { class: "lens-q" }, h("b", null, ui("lensQuestion")), " ", txNode(ln.question, { terms: true })),
      h("p", { class: "lens-impact" }, h("b", null, ui("lensImpact")), " ", txNode(ln.impact, { terms: true })),
      ln.mitigation ? h("p", { class: "lens-mit" }, h("b", null, ui("lensMitigation")), " ", txNode(ln.mitigation, { terms: true })) : null,
      h("div", { class: "lens-foot" }, itemEvidence(ln), scJump)));
  }
  return fold("lenses", ui("lensesTitle"), [filters, grid], "panel lenses");
}

let chkSeq = 0;
function inlineCheck(sid, i) {
  const chk = checkFor(sid, i);
  if (!chk) return null;
  const key = checkKey(sid, i), seq = ++chkSeq, qId = "chk-q-" + seq, ansId = "chk-ans-" + seq, revealed = PL.revealed.has(key);
  const box = h("div", { class: "check light-check" + (revealed ? " done" : ""), role: "group", "aria-labelledby": qId });
  const ans = h("div", { class: "check-ans", id: ansId, hidden: !revealed },
    h("b", null, ui("answer")), h("p", null, txNode(chk.answer, { terms: true })));
  const btn = h("button", { type: "button", class: "btn primary light-reveal", "aria-expanded": String(revealed), "aria-controls": ansId },
    revealed ? ui("hideAnswer") : ui("reveal"));
  btn.addEventListener("click", () => {
    const open = btn.getAttribute("aria-expanded") !== "true";
    btn.setAttribute("aria-expanded", String(open));
    btn.textContent = ui(open ? "hideAnswer" : "reveal");
    ans.hidden = !open;
    box.classList.toggle("done", open);
    if (open) PL.revealed.add(key); else PL.revealed.delete(key);
  });
  box.append(h("b", null, ui("predict")), h("p", { id: qId }, txNode(chk.q, { terms: true })), btn, ans);
  return box;
}

/* ============ light tier: one static card per step ============ */

function renderLight(app) {
  const narrow = innerWidth < NARROW_PX;
  app.replaceChildren(hero(null));
  for (const x of [systemPanel(null), beforeWatch(null), visualsPanel(), outlineAndDiagrams((sid, i) => showLightTarget(`${sid}.${i}`), null)]) if (x) app.append(x);
  const mapHost = h("figure", { class: "mapfig" });
  const overview = h("section", { class: "panel", id: "flow-main", tabindex: "-1" }, h("h2", null, ui("map")), mapHost, mapLegend());
  app.append(fold("steps", ui("stepCards"), [overview, P.order.map(sid => lightScenario(sid, narrow))], "bare"));
  const M0 = buildMap(mapHost, { narrow });
  renderMap(M0, P.init, {});
  for (const x of [issuesPanel(null), evolutionPanel(null), lensesPanel(null), decisionPanel(null), numbersPanel(), evidencePanel(), referencePanel(), footer()]) if (x) app.append(x);
  layoutDoc(app);
  applyEntryState(P.entry, false);
  if (P.sysRefit) P.sysRefit();
  fillDiagram();
  // Cards are drawn after they are in the document: arrow labels need path lengths.
  for (const job of P.pendingCards.splice(0)) job();
  // The cards did not exist when the browser looked for the #<scenario>.<step> target.
  const id = hashId(), target = id ? showLightTarget(id) : null;
  if (target) target.scrollIntoView({ block: "start" });
}
// A card an inherited step folds away is opened before anything scrolls to it.
function showLightTarget(id) {
  const target = $(id);
  openTo(target);
  if (target && target.hidden) {
    const more = target.parentElement.querySelector(".same button");
    if (more && more.getAttribute("aria-expanded") !== "true") more.click();
  }
  return target;
}

function lightScenario(sid, narrow) {
  const s = P.scen[sid], sts = P.states[sid];
  const sec = h("section", { class: "scenario", id: "sc-" + sid, "aria-labelledby": "sch-" + sid });
  const badges = [h("span", { class: "kind" }, ui("kind." + s.kind))];
  if (s.severity) badges.push(h("span", { class: "sev s-" + s.severity }, ui("severity." + s.severity)));
  badges.push(whatIfChip(s));
  sec.append(h("div", { class: "sc-head" }, h("h2", { id: "sch-" + sid }, tx(s.title)), badges));
  const ob = originBanner(s);
  if (ob) sec.append(ob);
  if (!Array.isArray(sts)) { sec.append(errorBox(ui("scenarioError"), sts && sts.error)); return sec; }
  const fixLine = [];
  if (s.fixed_by) fixLine.push(ui("fixedBy") + ": ", s.fixed_by.map((f, i) => [i ? ", " : "", h("a", { href: "#sc-" + f }, tx((P.scen[f] || {}).title || f))]));
  else if (s.severity && s.open) fixLine.push(ui("open"));
  if (fixLine.length) sec.append(h("p", { class: "fixline" }, fixLine));
  const ol = h("ol", { class: "cards" });
  const inheritedN = sts.filter(x => x.inherited).length;
  if (inheritedN) {
    const from = s.branch.from, more = h("button", { type: "button", class: "link", "aria-expanded": "false" }, ui("showSame"));
    const note = h("li", { class: "same" }, h("p", null, ui("sameSteps", { n: inheritedN, title: tx(P.scen[from].title) }), " ", more));
    ol.append(note);
    const hidden = [];
    more.addEventListener("click", () => {
      const open = more.getAttribute("aria-expanded") !== "true";
      more.setAttribute("aria-expanded", String(open));
      hidden.forEach(li => { li.hidden = !open; });
    });
    sts.forEach((st, i) => { if (st.inherited) { const li = lightCard(sid, i, narrow); li.hidden = true; hidden.push(li); ol.append(li); } });
    sts.forEach((st, i) => { if (!st.inherited) ol.append(lightCard(sid, i, narrow)); });
  } else {
    sts.forEach((st, i) => ol.append(lightCard(sid, i, narrow)));
  }
  sec.append(ol);
  return sec;
}

// Readable pages: every scenario's steps as an article, no click needed. The animated player is one switch away.
function readPanel(jump) {
  const sec = h("div", { class: "rd", id: "rd-panel" }, h("p", { class: "muted rd-hint" }, ui("rd.readHint")));
  for (const sid of P.order) {
    const s = P.scen[sid], sts = P.states[sid];
    const badges = [h("span", { class: "kind" }, ui("kind." + s.kind))];
    if (s.severity) badges.push(h("span", { class: "sev s-" + s.severity }, ui("severity." + s.severity)));
    badges.push(whatIfChip(s));
    const part = h("section", { class: "rd-sc", id: "rd-" + sid, "aria-labelledby": "rdh-" + sid },
      h("div", { class: "sc-head" }, h("h3", { id: "rdh-" + sid }, tx(s.title)), badges));
    const ob = originBanner(s);
    if (ob) part.append(ob);
    if (!Array.isArray(sts)) { part.append(errorBox(ui("scenarioError"), sts && sts.error)); sec.append(part); continue; }
    const same = sts.filter(x => x.inherited).length;
    if (same) part.append(h("p", { class: "muted" }, ui("sameSteps", { n: same, title: tx(P.scen[s.branch.from].title) })));
    const ol = h("ol", { class: "rd-steps" });
    sts.forEach((st, i) => {
      if (st.inherited) return;
      const entry = P.entries[sid][i], step = entry.step, prev = i ? sts[i - 1] : P.init, ch = changes(prev, st);
      ol.append(h("li", { class: "rd-step" + (stepTag(step) === "inferred" ? " inferred" : ""), id: `rd-${sid}.${i}` },
        h("div", { class: "card-head" }, h("span", { class: "num" }, pad2(i + 1)), h("h4", null, termed(tx(step.t))), step.time ? h("span", { class: "time" }, tx(step.time)) : null),
        step.d ? h("p", { class: "d" }, txNode(step.d, { terms: true })) : null,
        stepChips(step), inlineCheck(sid, i), banners(st), stepCalloutsEl(step),
        ch.length ? h("div", { class: "after" }, h("span", { class: "after-k" }, ui("afterStep")), h("ul", null, ch.map(c => h("li", null, h("code", null, c))))) : null,
        cardCode(sid, i),
        P.tier === "heavy" ? h("p", null, h("button", { type: "button", class: "btn sm", onclick: () => jump(sid, i) }, h("span", { "aria-hidden": "true" }, "▶ "), ui("rd.watchStep"))) : null));
    });
    part.append(ol);
    sec.append(part);
  }
  return sec;
}

function lightCard(sid, i, narrow) {
  const sts = P.states[sid], st = sts[i], entry = P.entries[sid][i], step = entry.step;
  const prev = i ? sts[i - 1] : P.init, tag = stepTag(step);
  const ch = changes(prev, st);
  const arrows = stepArrows(prev, entry, P.actors[sid][i]);
  const text = h("div", { class: "card-text" },
    h("div", { class: "card-head" }, h("span", { class: "num" }, pad2(i + 1)), h("h3", null, termed(tx(step.t))),
      step.time ? h("span", { class: "time" }, tx(step.time)) : null),
    step.d ? h("p", { class: "d" }, txNode(step.d, { terms: true })) : null,
    stepChips(step), inlineCheck(sid, i), banners(st), stepCalloutsEl(step), movesList(arrows),
    h("div", { class: "after" }, h("span", { class: "after-k" }, ui("afterStep")),
      ch.length ? h("ul", null, ch.map(c => h("li", null, h("code", null, c)))) : h("span", { class: "muted" }, ui("noChange"))));
  const fig = h("figure", { class: "card-map" });
  const li = h("li", { class: "card" + (tag === "inferred" ? " inferred" : "") + (st.hazards.length ? " has-hazard" : ""), id: `${sid}.${i}`, "data-step": String(i) }, text, fig, cardCode(sid, i));
  if (!narrow && P.wideMap) li.classList.add("stack");
  P.pendingCards.push(() => {
    const M = buildMap(fig, { narrow });
    renderMap(M, st, { active: st.active, inferred: tag === "inferred", hit: st.hit, hitCache: lastGetCache(step), hazards: st.hazards, skipped: st.skipped, failures: st.failures, prev });
    drawArrows(M, arrows);
    drawCallouts(M, step);
  });
  return li;
}

function lastGetCache(step) {
  let c = null;
  for (const a of step.do) if (a[0] === "cache.get") c = a[1];
  return c;
}

function errorBox(title, detail) {
  return h("div", { class: "errorbox", role: "alert" }, h("b", null, title), detail ? h("code", null, detail) : null);
}

/* ============ heavy tier: the animated player ============ */

const CANCEL = { cancel: true };
const PL = { sid: null, i: 0, playing: false, tk: { off: false }, revealed: new Set(), wasAuto: false, M: null, rafs: new Set() };
const reduced = () => P.reducedMotion;
const speed = () => +(($("speed") || {}).value || 1);
// One animation frame: requestAnimationFrame, or a timer when frames are not produced
// (headless browsers, some embedded viewers); whichever fires first wins.
const FRAME_FALLBACK_MS = 32;
function nextFrame(cb) {
  let done = false;
  const run = t => { if (done) return; done = true; cancelAnimationFrame(raf); clearTimeout(tm); cb(t === undefined ? performance.now() : t); };
  const raf = requestAnimationFrame(run), tm = setTimeout(run, FRAME_FALLBACK_MS);
  return () => { done = true; cancelAnimationFrame(raf); clearTimeout(tm); };
}
const ease = t => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

function tween(ms, fn) {
  const tk = PL.tk;
  if (tk.off) { const p = Promise.reject(CANCEL); p.catch(() => {}); return p; }
  if (reduced() || !ms) { fn(1); return Promise.resolve(); }
  ms /= speed();
  const p = new Promise((res, rej) => {
    const t0 = performance.now();
    (function f() {
      if (tk.off) return rej(CANCEL);
      const t = Math.min(1, (performance.now() - t0) / ms);
      fn(ease(t));
      t < 1 ? nextFrame(f) : res();
    })();
  });
  p.catch(() => {});
  return p;
}
function hold(ms) {
  const tk = PL.tk;
  if (tk.off) { const p = Promise.reject(CANCEL); p.catch(() => {}); return p; }
  const p = new Promise((res, rej) => {
    const t0 = performance.now(), dur = ms / speed();
    (function f() { if (tk.off) return rej(CANCEL); performance.now() - t0 >= dur ? res() : nextFrame(f); })();
  });
  p.catch(() => {});
  return p;
}
function cancel() {
  PL.tk.off = true;
  PL.tk = { off: false };
  setPlaying(false);
  if (PL.M) { PL.M.layers.dots.replaceChildren(); PL.M.layers.chips.replaceChildren(); }
}
function setPlaying(on) {
  PL.playing = on;
  const b = $("play");
  if (b) { b.textContent = on ? ui("pause") : ui("play"); b.setAttribute("aria-pressed", String(on)); }
}

function pulse(id) {
  const N = PL.M && PL.M.nodes[id];
  if (!N || reduced()) return;
  N.g.classList.remove("pulse");
  void N.g.getBBox();
  N.g.classList.add("pulse");
}

async function flyPath(d, kind, tag) {
  const M = PL.M;
  const guide = sv("path", { d, class: "guide" }, M.layers.dots);
  const len = guide.getTotalLength();
  const dot = sv("circle", { class: "dot " + kind, r: 6.5 }, M.layers.dots);
  const lab = tag ? sv("text", { class: "atag " + kind, "text-anchor": "middle" }, M.layers.dots, truncate(tag, 28)) : null;
  const at = t => { const pt = guide.getPointAtLength(len * t); dot.setAttribute("cx", pt.x); dot.setAttribute("cy", pt.y); if (lab) { lab.setAttribute("x", pt.x); lab.setAttribute("y", pt.y - 12); lab.setAttribute("opacity", t < TAG_FADE_FROM ? 1 : (1 - t) / (1 - TAG_FADE_FROM)); } };
  at(0);
  try { await tween(Math.max(360, len * 2.4), at); } finally { guide.remove(); dot.remove(); if (lab) lab.remove(); }
}
async function fly(from, to, kind, tag) {
  const L = PL.M.L;
  if (!from || !to || from === to || !L.pos[from] || !L.pos[to]) return;
  await flyPath(edgePath(L.pos[from], L.pos[to], L), kind, tag);
  pulse(to);
}
async function flyChip(from, to, text) {
  const c = chipAt(PL.M.layers.chips, from[0], from[1], text, "flying");
  try {
    await tween(560, e => c.setAttribute("transform", `translate(${from[0] + (to[0] - from[0]) * e},${from[1] + (to[1] - from[1]) * e})`));
  } finally { c.remove(); }
}
const centerOf = id => { const p = PL.M.L.pos[id]; return [p.x + p.w / 2 - 27, p.y + p.h / 2 - 11]; };

function liveInfo(out, extra) {
  return Object.assign({ active: out.active, hazards: out.hazards, skipped: out.skipped, failures: out.failures, inferred: PL.inferred }, extra || {});
}

async function animateAction(a, state, out, actor, prev) {
  const M = PL.M, L = M.L, [name, x, y, z] = a;
  const apply = () => applyAction(state, out, a, P.numbers);
  const draw = extra => renderMap(M, state, liveInfo(out, Object.assign({ prev }, extra)));
  switch (name) {
    case "send": case "reply":
      await fly(x, y, name === "send" ? "req" : "res", z != null ? tx(z) : "");
      apply(); draw(); return;
    case "enqueue": {
      const idx = state.queues[x].length;
      apply(); draw({ pending: { queue: x, index: idx } });
      const p = L.pos[x], to = idx < VIS ? qPos(p, idx) : [p.x + p.w - 66, p.y + 34];
      await flyChip(actor && L.pos[actor] ? centerOf(actor) : to, to, y);
      draw(); return;
    }
    case "pickup": {
      const job = state.queues[x][0], k = state.workers[y].indexOf(null);
      const from = qPos(L.pos[x], 0);
      apply(); draw({ pending: { worker: y, slot: k } });
      if (k >= 0 && job != null) {
        const [sx, sy] = slotPos(L.pos[y], k);
        await flyChip(from, [sx + G.slot / 2 - 27, sy + G.slot / 2 - 11], job);
      }
      draw(); pulse(y); return;
    }
    case "free": apply(); draw(); pulse(x); await hold(220); return;
    case "cache.get": {
      const hit = own(state.caches[x], y);
      await fly(actor, x, "req", ui("arrow.get", { key: y, r: "?" }).replace(/ → \?$/, ""));
      apply(); draw({ hit: out.hit, hitCache: x });
      await fly(x, actor, "res", hit ? ui("hit") : ui("miss"));
      return;
    }
    case "cache.set": case "cache.set-if-fresh": {
      const v = isRef(z) ? (get(state.vars, z.slice(1)) || {}).v : z;
      await fly(actor, x, "req", name === "cache.set" ? ui("arrow.set", { key: y, v: valueText(v) }) : ui("arrow.fresh", { key: y }));
      apply(); draw(); pulse(x); return;
    }
    case "cache.del": await fly(actor, x, "req", ui("arrow.del", { key: y })); apply(); draw(); pulse(x); return;
    case "cache.expire": {
      const keys = Object.keys(state.caches[x]), i = keys.indexOf(y), p = L.pos[x];
      if (i >= 0) {
        const bar = sv("rect", { class: "ttl", x: p.x + 8, y: rowY(p, i) + G.rowH - 7, width: p.w - 16, height: 3 }, M.layers.chips);
        try { await tween(900, e => bar.setAttribute("width", (p.w - 16) * (1 - e))); } finally { bar.remove(); }
      }
      apply(); draw(); return;
    }
    case "mark-stale": apply(); draw(); pulse(x); return;
    case "db.read": {
      const v = get(state.stores[x], y);
      await fly(actor, x, "req", ui("arrow.read", { key: y, v: "?" }).replace(/ → \?$/, ""));
      apply(); draw(); await fly(x, actor, "res", valueText(v)); return;
    }
    case "db.write": {
      const v = isRef(z) ? (get(state.vars, z.slice(1)) || {}).v : z;
      await fly(actor, x, "req", ui("arrow.write", { key: y, v: valueText(v) }));
      apply(); draw(); pulse(x); return;
    }
    case "wait": {
      const from = state.clock_ms; apply(); const to = state.clock_ms;
      await tween(900, e => renderStats(state, { clock: from + (to - from) * e }));
      draw(); return;
    }
    case "counter": {
      const from = get(state.counters, x) || 0; apply(); const to = state.counters[x];
      await tween(600, e => renderStats(state, { counter: [x, from + (to - from) * e] }));
      draw(); return;
    }
    case "fail": {
      apply(); draw();
      const N = M.nodes[x];
      if (N && !reduced()) { N.g.classList.remove("shake"); void N.g.getBBox(); N.g.classList.add("shake"); }
      await hold(300); return;
    }
    default: apply(); draw();
  }
}

async function animateStep(i) {
  const sid = PL.sid, sts = P.states[sid], st = sts[i], entry = P.entries[sid][i];
  const prev = i ? sts[i - 1] : P.init;
  PL.inferred = stepTag(entry.step) === "inferred";
  const state = clone(prev), out = newOut();
  let actor = P.actors[sid][i];
  PL.M.layers.overlay.replaceChildren();
  PL.M.layers.labels.replaceChildren();
  renderMap(PL.M, prev, { prev, inferred: PL.inferred });
  if (!reduced()) {
    for (const a of entry.step.do) {
      await animateAction(a, state, out, actor, prev);
      renderStats(state);
      actor = nextActor(a, actor);
    }
  }
  showFinal(i);
}

function finalInfo(sid, i) {
  const sts = P.states[sid], st = sts[i], step = P.entries[sid][i].step;
  return { active: st.active, inferred: stepTag(step) === "inferred", hit: st.hit, hitCache: lastGetCache(step), hazards: st.hazards, skipped: st.skipped, failures: st.failures, prev: i ? sts[i - 1] : P.init };
}
function showFinal(i) {
  const sid = PL.sid, sts = P.states[sid], st = sts[i];
  renderMap(PL.M, st, finalInfo(sid, i));
  drawArrows(PL.M, stepArrows(i ? sts[i - 1] : P.init, P.entries[sid][i], P.actors[sid][i]));
  drawCallouts(PL.M, P.entries[sid][i].step);
  renderStats(st);
}

function checkFor(sid, i) { return (P.doc.checks || []).find(c => c.scenario === sid && c.step === i) || null; }
const checkKey = (sid, i) => sid + "." + i;

async function go(i, auto) {
  cancel();
  const sid = PL.sid, sts = P.states[sid];
  if (!Array.isArray(sts) || !sts.length) return;
  PL.i = clamp(i, 0, sts.length - 1);
  PL.wasAuto = auto;
  syncHash();
  const prev = PL.i ? sts[PL.i - 1] : P.init;
  renderMap(PL.M, prev, { prev });
  PL.M.layers.overlay.replaceChildren();
  PL.M.layers.labels.replaceChildren();
  renderStats(prev);
  showCaption(PL.i);
  if (pendingCheck()) return;
  setPlaying(auto);
  const my = PL.tk;
  try {
    for (;;) {
      await animateStep(PL.i);
      if (!PL.playing || my !== PL.tk) break;
      await hold(HOLD_MS);
      if (PL.i >= sts.length - 1) break;
      PL.i++;
      syncHash();
      showCaption(PL.i);
      if (pendingCheck()) return;
    }
  } catch (e) { if (e !== CANCEL) throw e; return; }
  setPlaying(false);
}
function pendingCheck() {
  const c = checkFor(PL.sid, PL.i);
  if (!c || PL.revealed.has(checkKey(PL.sid, PL.i))) return false;
  setPlaying(false);
  return true;
}
function reveal() {
  PL.revealed.add(checkKey(PL.sid, PL.i));
  go(PL.i, PL.wasAuto);
}

function showCaption(i) {
  const sid = PL.sid, sts = P.states[sid], st = sts[i], entry = P.entries[sid][i], step = entry.step;
  const prev = i ? sts[i - 1] : P.init, chk = checkFor(sid, i), revealed = PL.revealed.has(checkKey(sid, i));
  const cap = $("caption");
  const head = h("div", { class: "cap-head" },
    h("span", { class: "num" }, ui("stepOf", { i: pad2(i + 1), n: pad2(sts.length) })),
    h("h2", { id: "cap-title" }, termed(tx(step.t))),
    step.time ? h("span", { class: "time" }, tx(step.time)) : null);
  const parts = [head];
  if (st.inherited) parts.push(h("p", { class: "inh" }, ui("inherited", { title: tx(P.scen[st.origin].title) })));
  if (step.d) parts.push(h("p", { class: "d" }, txNode(step.d, { terms: true })));
  parts.push(stepChips(step));
  if (chk && !revealed) {
    parts.push(h("div", { class: "check", role: "group", "aria-labelledby": "chk-q" },
      h("b", null, ui("predict")), h("p", { id: "chk-q" }, txNode(chk.q)),
      h("button", { type: "button", class: "btn primary", id: "reveal", onclick: reveal }, ui("reveal"))));
  } else {
    if (chk) parts.push(h("div", { class: "check done" }, h("b", null, ui("answer")), h("p", null, txNode(chk.answer))));
    parts.push(...banners(st));
    const co = stepCalloutsEl(step);
    if (co) parts.push(co);
    const ml = movesList(stepArrows(prev, entry, P.actors[sid][i]));
    if (ml) parts.push(ml);
    const ch = changes(prev, st);
    parts.push(h("p", { class: "after-line" }, h("span", { class: "after-k" }, ui("afterStep")), " ", ch.length ? ch.join(" · ") : ui("noChange")));
  }
  hideTip();
  cap.replaceChildren(...parts);
  markOutline(sid, i);
  renderCode(sid, i);
  [...$("steps").querySelectorAll("button")].forEach((b, j) => {
    b.classList.toggle("cur", j === i);
    b.classList.toggle("done", j < i);
    if (j === i) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
  });
}

function statColumns(sid) {
  const sts = P.states[sid], cols = [];
  if (!Array.isArray(sts)) return cols;
  if (sts.some(s => s.clock_ms > 0)) cols.push({ k: "clock" });
  const names = [];
  for (const s of sts) for (const n of Object.keys(s.counters)) if (!names.includes(n)) names.push(n);
  for (const n of names) cols.push({ k: "counter", name: n });
  if (Object.keys(P.init.queues).length && sts.some(s => Object.values(s.queues).some(q => q.length))) cols.push({ k: "waiting" });
  if (Object.keys(P.init.workers).length) cols.push({ k: "busy" });
  if (sts.some(s => Object.keys(s.vars).length)) cols.push({ k: "holds" });
  return cols;
}
function renderStats(state, live) {
  const box = $("stats");
  if (!box || !PL.cols) return;
  live = live || {};
  const cells = PL.cols.map(c => {
    let k, v;
    if (c.k === "clock") { k = ui("clock"); v = fmtClock(live.clock != null ? live.clock : state.clock_ms); }
    else if (c.k === "counter") { k = c.name.replace(/_/g, " "); v = fmtInt(live.counter && live.counter[0] === c.name ? live.counter[1] : get(state.counters, c.name) || 0); }
    else if (c.k === "waiting") { k = ui("waiting"); v = fmtInt(Object.values(state.queues).reduce((a, q) => a + q.length, 0)); }
    else if (c.k === "busy") { const all = Object.values(state.workers).flat(); k = ui("busy"); v = `${all.filter(j => j !== null).length} / ${all.length}`; }
    else { k = ui("holds"); v = Object.entries(state.vars).map(([n, x]) => `${n} = ${valueText(x.v)}`).join(", ") || "—"; }
    return h("div", { class: "stat" + (c.k === "holds" ? " wide" : "") }, h("span", null, k), h("b", null, v));
  });
  box.hidden = !cells.length;
  box.replaceChildren(...cells);
}

function syncHash() {
  try { history.replaceState(null, "", "#" + (PL.compare ? "compare" : PL.sid + "." + PL.i)); } catch (e) { /* fail-open: a file:// page may refuse history writes */ }
}

// Tabs: every scenario that is not reached through an issue's before/after toggle.
function tabScenarios() {
  const viaToggle = new Set();
  for (const s of P.doc.scenarios) for (const f of s.fixed_by || []) if (P.scen[f]) viaToggle.add(f);
  return P.order.filter(id => !viaToggle.has(id));
}
function issueOf(fixId) { return P.doc.scenarios.find(s => (s.fixed_by || []).includes(fixId)) || null; }

let setMode = () => {}; // set by renderHeavy on a readable page: "read" shows the article, "watch" the animated player
function renderHeavy(app) {
  const tabsIds = tabScenarios();
  const tabs = h("div", { class: "tabs", role: "tablist", "aria-label": ui("scenarios") });
  const mkTab = (id, text, kind) => h("button", { type: "button", role: "tab", id: "tab-" + id, "data-tab": id, "aria-selected": "false", "aria-controls": id === "compare" ? "compare-panel" : "stage", tabindex: "-1", onclick: () => selectTab(id) },
    kind ? h("span", { class: "kind" }, ui("kind." + kind)) : null, whatIfChip(P.scen[id]), h("span", { class: "tt" }, text));
  for (const id of tabsIds) tabs.append(mkTab(id, tx(P.scen[id].title), P.scen[id].kind));
  if (Array.isArray(P.doc.compare) && P.doc.compare.length >= 2) tabs.append(mkTab("compare", ui("compareTab"), null));
  tabs.addEventListener("keydown", e => {
    const btns = [...tabs.querySelectorAll("[role=tab]")], at = btns.indexOf(document.activeElement);
    if (at < 0) return;
    let to = null;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") to = (at + 1) % btns.length;
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") to = (at - 1 + btns.length) % btns.length;
    else if (e.key === "Home") to = 0; else if (e.key === "End") to = btns.length - 1;
    if (to === null) return;
    e.preventDefault(); btns[to].focus(); btns[to].click();
  });
  const controls = h("div", { class: "controls", id: "controls" },
    h("button", { type: "button", class: "btn", id: "prev", onclick: () => go(PL.i - 1, false) }, ui("back")),
    h("button", { type: "button", class: "btn primary", id: "play", "aria-pressed": "false", onclick: onPlay }, ui("play")),
    h("button", { type: "button", class: "btn", id: "next", onclick: onNext }, ui("next")),
    h("button", { type: "button", class: "btn", id: "replay", onclick: () => { PL.revealed.clear(); go(0, true); } }, ui("replay")),
    h("label", { class: "speed" }, h("span", null, ui("speed")),
      h("select", { id: "speed" }, ["0.5", "1", "2"].map(v => h("option", { value: v, selected: v === "1" }, v + "×")))));
  const bar = h("div", { class: "bar" }, tabs, controls);
  const fixbar = h("div", { class: "fixbar", id: "fixbar", hidden: true });
  const stage = h("section", { class: "stage", id: "stage", role: "tabpanel", "aria-labelledby": "cap-title" },
    h("div", { class: "stage-origin", id: "origin", hidden: true }),
    h("div", { class: "caption", id: "caption", "aria-live": "polite" }),
    h("div", { class: "stats", id: "stats" }),
    h("figure", { class: "svgbox", id: "svgbox" }),
    mapLegend());
  const side = h("div", { class: "side" },
    h("nav", { class: "panel steps-panel", "aria-label": ui("steps") }, h("h2", null, ui("steps")), h("ol", { class: "steps", id: "steps" })));
  const main = h("div", { class: "main" + (P.wideMap ? " wide-map" : "") + (P.hasCode ? " has-code" : ""), id: "flow-main", tabindex: "-1" },
    stage, P.hasCode ? codePane() : null, side);
  const compare = h("section", { class: "panel compare", id: "compare-panel", role: "tabpanel", "aria-labelledby": "tab-compare", hidden: true });
  // Readable pages open the walkthrough as an article; every route into the player switches to it first.
  const toWatch = () => { if (P.readable) setMode("watch"); };
  const show = id => { openWalk(); toWatch(); selectTab(id); };
  const showScenario = id => {
    openWalk(); toWatch();
    selectTab(id, 0, !reduced());
    const tab = document.querySelector('[role=tab][aria-selected="true"]');
    if (tab) tab.focus();
  };
  const jump = (id, i) => { openWalk(); toWatch(); selectTab(id, i, false); $("stage").scrollIntoView({ block: "nearest" }); };
  let walkKids = [bar, fixbar, main, compare];
  if (P.readable) {
    const watchWrap = h("div", { class: "watch-wrap", id: "watch-wrap" }, ...walkKids);
    const readEl = readPanel(jump);
    const modeBar = h("div", { class: "modebar", role: "group", "aria-label": ui("walkthrough") },
      ["read", "watch"].map(m => h("button", { type: "button", class: "btn", "data-mode": m, "aria-pressed": "false", onclick: () => setMode(m) }, ui(m === "read" ? "rd.readTab" : "rd.watchTab"))));
    setMode = m => {
      P.mode = m;
      const watch = m === "watch";
      readEl.hidden = watch; watchWrap.hidden = !watch;
      modeBar.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String((b.dataset.mode === "watch") === watch)));
      if (!watch) cancel();
      else if (PL.sid && Array.isArray(P.states[PL.sid]) && P.states[PL.sid][PL.i]) {
        showCaption(PL.i);
        if (pendingCheck()) {
          const prev = PL.i ? P.states[PL.sid][PL.i - 1] : P.init;
          renderMap(PL.M, prev, { prev });
          PL.M.layers.overlay.replaceChildren();
          PL.M.layers.labels.replaceChildren();
          renderStats(prev);
        } else {
          showFinal(PL.i);
        }
      }
    };
    walkKids = [modeBar, readEl, watchWrap];
  }
  const walk = fold("walk", ui("walkthrough"), walkKids, "bare walk");
  app.replaceChildren(hero(showScenario), ...[systemPanel(showScenario), beforeWatch(showScenario), visualsPanel(), outlineAndDiagrams(jump, showScenario), walk,
    issuesPanel(show), evolutionPanel(showScenario), lensesPanel(showScenario), decisionPanel(show), numbersPanel(), evidencePanel(), referencePanel()].filter(Boolean), footer());
  layoutDoc(app);
  applyEntryState(P.entry, false);
  if (P.sysRefit) P.sysRefit();
  PL.M = buildMap($("svgbox"), { narrow: innerWidth < NARROW_PX });
  if (P.readable) setMode(P.mode || "read");
  document.addEventListener("keydown", onKey);
  const m = STEP_HASH.exec(location.hash);
  if (m && m[1] === "compare" && $("tab-compare")) { if (P.readable) setMode("watch"); selectTab("compare"); }
  else if (m && P.scen[m[1]]) { if (P.readable) setMode("watch"); selectTab(m[1], m[2] != null ? +m[2] : 0, false); }
  else {
    const wanted = P.readable ? hashId() : null; // selecting a tab rewrites the hash: a readable page keeps the link it was opened with (a card, a section)
    const firstTab = tabsIds[0] || P.order[0];
    const wantAuto = !reduced() && !P.readable;
    const stageEl = $("stage");
    if (wantAuto && stageEl && typeof IntersectionObserver === "function") {
      selectTab(firstTab, 0, false);
      const io = new IntersectionObserver(entries => {
        if (!entries.some(en => en.isIntersecting && en.intersectionRatio >= 0.3)) return;
        io.disconnect();
        if (!PL.compare && !PL.playing && PL.sid === firstTab && PL.i === 0 && !reduced()) go(0, true);
      }, { threshold: 0.3 });
      io.observe(stageEl);
    } else {
      selectTab(firstTab, 0, wantAuto);
    }
    const id = wanted || hashId(), target = id && $(id);
    if (target) { openTo(target); target.scrollIntoView({ block: "start" }); }
  }
  fillDiagram();
}

function onPlay() {
  if (PL.compare) return;
  if (pendingCheckShown()) { reveal(); return; }
  if (PL.playing) { cancel(); return; }
  const last = P.states[PL.sid].length - 1;
  go(PL.i >= last ? 0 : PL.i, true);
}
function onNext() {
  if (pendingCheckShown()) { reveal(); return; }
  go(PL.i + 1, false);
}
const pendingCheckShown = () => !!$("reveal");
function onKey(e) {
  if (e.altKey || e.ctrlKey || e.metaKey || PL.compare || !($("sec-walk") || {}).open || ($("watch-wrap") || {}).hidden) return;
  const t = e.target, tag = t && t.tagName;
  if (tag === "SELECT" || tag === "INPUT" || tag === "TEXTAREA" || (t && t.getAttribute && t.getAttribute("role") === "tab")) return;
  if (e.key === "ArrowRight") { e.preventDefault(); onNext(); }
  else if (e.key === "ArrowLeft") { e.preventDefault(); go(PL.i - 1, false); }
  else if (e.key === "Home") { e.preventDefault(); go(0, false); }
  else if (e.key === "End") {
    const sts = P.states[PL.sid];
    if (Array.isArray(sts) && sts.length) { e.preventDefault(); go(sts.length - 1, false); }
  }
  else if (e.key === " ") {
    if (tag === "BUTTON" || tag === "A" || tag === "SUMMARY" || (t && t.isContentEditable) || (t && t.closest && t.closest("button, a, summary, [role=button], [role=link], [role=checkbox], [role=switch], [role=tab]"))) return;
    e.preventDefault();
    onPlay();
  }
}

function selectTab(id, step, auto) {
  const isCompare = id === "compare";
  const tabId = isCompare ? "compare" : (issueOf(id) && !tabScenarios().includes(id) ? issueOf(id).id : id);
  document.querySelectorAll("[role=tab]").forEach(b => {
    const on = b.dataset.tab === tabId;
    b.setAttribute("aria-selected", String(on));
    b.tabIndex = on ? 0 : -1;
  });
  PL.compare = isCompare;
  $("flow-main").hidden = isCompare;
  $("controls").hidden = isCompare;
  $("compare-panel").hidden = !isCompare;
  if (isCompare) { cancel(); $("fixbar").hidden = true; buildCompare(); syncHash(); return; }
  stopCompare();
  setScenario(id);
  go(step || 0, auto === undefined ? !reduced() : auto);
}

function setScenario(sid) {
  PL.sid = sid;
  PL.cols = statColumns(sid);
  const sts = P.states[sid], ol = $("steps");
  ol.replaceChildren();
  renderFixbar(sid);
  const ob = originBanner(P.scen[sid]);
  $("origin").hidden = !ob;
  $("origin").replaceChildren(...(ob ? [ob] : []));
  const broken = !Array.isArray(sts);
  $("svgbox").hidden = broken;
  $("stats").hidden = broken;
  if (broken) {
    if ($("codepane")) $("codepane").hidden = true;
    markOutline(sid, -1);
    $("caption").replaceChildren(errorBox(ui("scenarioError"), sts && sts.error));
    return;
  }
  sts.forEach((st, i) => {
    const step = P.entries[sid][i].step, marks = [];
    if (st.hazards.length) marks.push(h("span", { class: "mk hz", title: "stale-writeback" }, "!"));
    if (st.failures.length) marks.push(h("span", { class: "mk fl" }, "×"));
    if ((st.skipped || []).length) marks.push(h("span", { class: "mk sk" }, "✓"));
    if (checkFor(sid, i)) marks.push(h("span", { class: "mk ck", title: ui("predict") }, "?"));
    ol.append(h("li", null, h("button", { type: "button", class: "step-btn" + (stepTag(step) === "inferred" ? " inferred" : "") + (st.inherited ? " inh" : ""), onclick: () => go(i, false) },
      h("span", { class: "n" }, pad2(i + 1)), h("span", { class: "t" }, tx(step.t)), marks)));
  });
}

function renderFixbar(sid) {
  const bar = $("fixbar"), s = P.scen[sid];
  const issue = s.kind === "fix" ? issueOf(sid) : s;
  const fixes = issue && issue.fixed_by ? issue.fixed_by.filter(f => P.scen[f]) : [];
  if (!issue || !fixes.length) { bar.hidden = true; bar.replaceChildren(); return; }
  const grp = h("div", { class: "seg", role: "group", "aria-label": ui("fixGroup") });
  const keep = () => PL.i;
  grp.append(h("button", { type: "button", "aria-pressed": String(sid === issue.id), onclick: () => { const i = keep(); setScenario(issue.id); go(i, false); } }, ui("before")));
  for (const f of fixes) {
    grp.append(h("button", { type: "button", "aria-pressed": String(sid === f), onclick: () => { const i = keep(); setScenario(f); go(i, false); } }, ui("after", { title: tx(P.scen[f].title) })));
  }
  bar.replaceChildren(grp);
  bar.hidden = false;
}

/* ============ compare: scenarios on one clock ============ */

const CMP = { t: 0, run: false, stop: null, last: 0, model: null };

function compareModel() {
  const ids = P.doc.compare.filter(id => Array.isArray(P.states[id]));
  const byTime = ids.some(id => P.states[id].some(s => s.clock_ms > 0));
  const lanes = ids.map(id => {
    const sts = P.states[id], segs = sts.map((st, k) => {
      const step = P.entries[id][k].step, t0 = byTime ? (k ? sts[k - 1].clock_ms : 0) : k, t1 = byTime ? st.clock_ms : k + 1;
      return { k, t0, t1, title: tx(step.t), est: stepTag(step) === "inferred" || waitTags(step).includes("estimated"), tag: waitTags(step)[0] || (byTime ? "" : "step"), st };
    });
    return { id, title: tx(P.scen[id].title), kind: P.scen[id].kind, segs, end: segs.length ? segs[segs.length - 1].t1 : 0 };
  });
  const tmax = Math.max(1, ...lanes.map(l => l.end));
  const counters = [];
  for (const l of lanes) for (const s of l.segs) for (const n of Object.keys(s.st.counters)) if (!counters.includes(n)) counters.push(n);
  return { lanes, tmax, byTime, counters };
}
function waitTags(step) {
  return step.do.filter(a => a[0] === "wait").map(a => { const m = ONE_PLACEHOLDER.exec(a[1]); const n = m && get(P.numbers, m[1]); return n ? n.tag : ""; });
}
const fmtT = t => (t <= 0 ? "0" : CMP.model.byTime ? fmtClock(t) : ui("stepUnit", { n: Math.round(t) }));

// Clock ticks land on round times (5 s, 1 min, 5 min…); a step axis on round counts.
const TIME_TICKS_MS = [100, 250, 500, 1e3, 2e3, 5e3, 1e4, 15e3, 3e4, 6e4, 12e4, 3e5, 6e5, 9e5, 18e5, 36e5, 72e5, 216e5, 432e5];
function niceStep(tmax, target, byTime) {
  const want = tmax / target;
  if (byTime) return TIME_TICKS_MS.find(t => t >= want) || TIME_TICKS_MS[TIME_TICKS_MS.length - 1];
  return Math.max(1, Math.ceil(want));
}

function buildCompare() {
  const box = $("compare-panel");
  CMP.model = compareModel();
  const md = CMP.model, narrow = innerWidth < NARROW_PX;
  const W = narrow ? 360 : 1100, X0 = narrow ? 12 : 340, X1 = narrow ? 300 : 960, ROW = narrow ? 40 : 26;
  const sc = (X1 - X0) / md.tmax;
  const svg = sv("svg", { viewBox: `0 0 ${W} 100`, class: "race", role: "img", "aria-label": ui("compareTitle") });
  let y = 16;
  const bars = [];
  const grid = sv("g", null, svg);
  for (const lane of md.lanes) {
    sv("text", { class: "rgrp", x: 12, y: y + 14 }, svg, truncate(lane.title, narrow ? 46 : 60));
    y += 24;
    const rows = md.byTime ? lane.segs.filter(s => s.t1 > s.t0) : lane.segs;
    for (const s of rows) {
      if (narrow) { sv("text", { class: "rlab", x: X0, y: y + 11 }, svg, truncate(s.title, 52)); y += 15; }
      else sv("text", { class: "rlab", x: 12, y: y + 13 }, svg, truncate(s.title, 46));
      sv("rect", { class: "rtrack", x: X0 + s.t0 * sc, y, width: Math.max(2, (s.t1 - s.t0) * sc), height: 16, rx: 3 }, svg);
      const bar = sv("rect", { class: `rbar l${md.lanes.indexOf(lane) % 4}` + (s.est ? " est" : "") + (s.st.hazards.length || s.st.failures.length ? " bad" : ""), x: X0 + s.t0 * sc, y, width: 0, height: 16, rx: 3 }, svg);
      sv("title", null, bar, `${s.title}: ${fmtT(s.t0)} → ${fmtT(s.t1)}`);
      if (s.tag && !narrow) sv("text", { class: "rtag t-" + s.tag, x: X0 + s.t1 * sc + 6, y: y + 12 }, svg, s.tag === "step" ? "" : ui("tag." + s.tag));
      bars.push({ bar, a: s.t0, b: s.t1 });
      y += ROW - (narrow ? 15 : 0) + (narrow ? 12 : 0);
    }
    const markX = X0 + lane.end * sc;
    sv("path", { class: "rmark", d: `M${markX} ${y} l5 7 l-5 7 l-5 -7 z` }, svg);
    const right = !narrow || markX < W / 2;
    sv("text", { class: "rmile", x: right && narrow ? markX + 9 : markX - 9, y: y + 11, "text-anchor": right && narrow ? "start" : "end" }, svg, ui("doneAt", { t: fmtT(lane.end) }));
    for (const s of lane.segs) {
      if (!(s.st.hazards.length || s.st.failures.length)) continue;
      const x = X0 + s.t1 * sc;
      sv("circle", { class: "rbad", cx: x, cy: y + 7, r: 5 }, svg);
    }
    y += 30;
  }
  const step = niceStep(md.tmax, narrow ? 3 : 6, md.byTime);
  for (let t = 0; t <= md.tmax + 1e-9; t += step) {
    const x = X0 + t * sc;
    sv("line", { class: "rgrid", x1: x, y1: 8, x2: x, y2: y - 10 }, grid);
    sv("text", { class: "rtick", x, y: y + 4, "text-anchor": "middle" }, svg, fmtT(t));
  }
  const head = sv("line", { class: "rhead", x1: X0, y1: 8, x2: X0, y2: y - 10 }, svg);
  svg.setAttribute("viewBox", `0 0 ${W} ${y + 14}`);
  CMP.bars = bars; CMP.head = head; CMP.X0 = X0; CMP.sc = sc;
  const cards = h("div", { class: "rcards" }, md.lanes.map((l, i) => h("div", { class: "rcard l" + (i % 4) },
    h("h3", null, l.title),
    h("div", { class: "rvals" },
      md.counters.map(n => h("div", null, h("span", null, n.replace(/_/g, " ")), h("b", { "data-c": l.id + "|" + n }, "0"))),
      h("div", null, h("span", null, ui("hazards")), h("b", { "data-h": l.id }, "0")),
      h("div", null, h("span", null, ui("failures")), h("b", { "data-f": l.id }, "0"))))));
  const table = h("div", { class: "tbl" }, h("table", null,
    h("thead", null, h("tr", null, h("th", null, ""), md.lanes.map(l => h("th", null, l.title)))),
    h("tbody", null,
      h("tr", null, h("td", null, ui("totalTime")), md.lanes.map(l => h("td", { class: "n" }, fmtT(l.end)))),
      md.counters.map(n => h("tr", null, h("td", null, n.replace(/_/g, " ")), md.lanes.map(l => {
        const last = l.segs[l.segs.length - 1];
        return h("td", { class: "n" }, fmtInt(last ? get(last.st.counters, n) || 0 : 0));
      }))),
      h("tr", null, h("td", null, ui("hazards")), md.lanes.map(l => h("td", { class: "n" }, fmtInt(l.segs.reduce((a, s) => a + s.st.hazards.length, 0))))),
      h("tr", null, h("td", null, ui("failures")), md.lanes.map(l => h("td", { class: "n" }, fmtInt(l.segs.reduce((a, s) => a + s.st.failures.length, 0))))))));
  box.replaceChildren(
    h("div", { class: "race-head" },
      h("div", null, h("h2", null, ui("compareTitle")), h("p", { class: "muted" }, ui("compareLede"), md.byTime ? "" : " " + ui("timeAxisSteps"))),
      h("div", { class: "controls" },
        h("button", { type: "button", class: "btn primary", id: "r-play", onclick: () => (CMP.run ? stopCompare() : playCompare()) }, ui("play")),
        h("button", { type: "button", class: "btn", onclick: () => { stopCompare(); CMP.t = 0; renderCompare(); playCompare(); } }, ui("replay")))),
    h("div", { class: "clock", id: "r-clock", "aria-live": "off" }),
    h("figure", { class: "svgbox" }, svg), cards, table);
  stopCompare();
  CMP.t = reduced() ? md.tmax : 0;
  renderCompare();
  if (!reduced()) playCompare();
}

function counterAt(lane, name, t) {
  let v = 0;
  for (const s of lane.segs) {
    const before = s.k ? get(lane.segs[s.k - 1].st.counters, name) || 0 : 0, after = get(s.st.counters, name) || 0;
    if (t >= s.t1) { v = after; continue; }
    if (t > s.t0 && s.t1 > s.t0) v = before + (after - before) * (t - s.t0) / (s.t1 - s.t0);
    break;
  }
  return v;
}
function renderCompare() {
  const md = CMP.model, t = CMP.t;
  for (const r of CMP.bars) r.bar.setAttribute("width", Math.max(0, Math.min(t, r.b) - r.a) * CMP.sc);
  const x = CMP.X0 + t * CMP.sc;
  CMP.head.setAttribute("x1", x); CMP.head.setAttribute("x2", x);
  $("r-clock").textContent = fmtT(t);
  for (const l of md.lanes) {
    for (const n of md.counters) { const b = document.querySelector(`[data-c="${l.id}|${n}"]`); if (b) b.textContent = fmtInt(counterAt(l, n, t)); }
    const done = l.segs.filter(s => s.t1 <= t + 1e-9);
    const hb = document.querySelector(`[data-h="${l.id}"]`), fb = document.querySelector(`[data-f="${l.id}"]`);
    if (hb) hb.textContent = fmtInt(done.reduce((a, s) => a + s.st.hazards.length, 0));
    if (fb) fb.textContent = fmtInt(done.reduce((a, s) => a + s.st.failures.length, 0));
  }
}
function tickCompare(now) {
  if (!CMP.run) return;
  const dt = now - CMP.last; CMP.last = now;
  CMP.t = Math.min(CMP.model.tmax, CMP.t + (dt / COMPARE_RUN_MS) * CMP.model.tmax * speed());
  renderCompare();
  if (CMP.t >= CMP.model.tmax) { stopCompare(); return; }
  CMP.stop = nextFrame(tickCompare);
}
function playCompare() {
  if (CMP.t >= CMP.model.tmax) CMP.t = 0;
  CMP.run = true; CMP.last = performance.now();
  const b = $("r-play"); if (b) b.textContent = ui("pause");
  CMP.stop = nextFrame(tickCompare);
}
function stopCompare() {
  CMP.run = false; if (CMP.stop) CMP.stop();
  const b = $("r-play"); if (b) b.textContent = ui("play");
}

/* ============ theme, language, boot ============ */

function readPref(k) { try { return localStorage.getItem(STORE_KEYS[k]); } catch (e) { return null; } } // fail-open: storage may be blocked
function writePref(k, v) { try { localStorage.setItem(STORE_KEYS[k], v); } catch (e) { /* fail-open: storage may be blocked */ } }
function applyTheme() {
  const root = document.documentElement;
  if (P.theme === "auto") root.removeAttribute("data-theme"); else root.setAttribute("data-theme", P.theme);
  const b = $("theme-btn"); if (b) b.textContent = ui("theme", { mode: ui("theme" + cap(P.theme)) });
  redrawDiagram();
}
function cycleTheme() {
  const order = ["auto", "light", "dark"];
  P.theme = order[(order.indexOf(P.theme) + 1) % order.length];
  writePref("theme", P.theme);
  applyTheme();
}
function setLang(l) {
  if (l === P.lang) return;
  P.lang = l;
  writePref("lang", l);
  rerender();
}
function rerender() {
  const app = $("flow-app"), keep = { sid: PL.sid, i: PL.i, compare: PL.compare };
  cancel(); stopCompare(); hideTip();
  document.documentElement.lang = P.lang;
  P.need = measureNeeds();
  P.wideMap = layoutWide(P.need).W > WIDE_MAP_W;
  document.removeEventListener("keydown", onKey);
  if (P.tier === "heavy") {
    renderHeavy(app);
    if (keep.compare) selectTab("compare"); else if (keep.sid) selectTab(keep.sid, keep.i, false);
  } else renderLight(app);
}

function makeContext(data) {
  const doc = data.scenario;
  if (!doc || !Array.isArray(doc.scenarios) || !Array.isArray(doc.nodes) || !doc.nodes.length) throw new Error(ui("noScenario"));
  P = { doc, tier: data.tier === "heavy" ? "heavy" : "light", numbers: doc.numbers || {}, lang: "en", theme: "auto",
        nodeById: {}, scen: scenarioIndex(doc), order: doc.scenarios.map(s => s.id), states: {}, entries: {}, actors: {}, pendingCards: [] };
  for (const n of doc.nodes) put(P.nodeById, n.id, n);
  P.hasJa = P.tier === "heavy" && hasJa(doc);
  const snippets = data.snippets;
  P.snippets = snippets && typeof snippets === "object" && !Array.isArray(snippets) ? snippets : {};
  P.reference = Array.isArray(data.reference) ? data.reference.filter(f => f && typeof f.path === "string" && Array.isArray(f.symbols)) : [];
  P.terms = Array.isArray(doc.terms) ? doc.terms.filter(t => t && typeof t.term === "string" && t.term) : [];
  P.outline = Array.isArray(doc.outline) ? doc.outline.filter(o => o && Array.isArray(o.lines)) : [];
  P.diagrams = Array.isArray(doc.diagrams) ? doc.diagrams.filter(d => d && typeof d.source === "string" && d.source.trim()) : [];
  P.dgCur = 0;
  P.folds = {};
  P.entry = "full";
  P.sysStep = 0;
  P.readable = doc.layout === "readable"; // opt-in per page; every other page draws exactly as before
  const lang = readPref("lang");
  if (P.hasJa && lang === "ja") P.lang = "ja";
  P.theme = ["light", "dark"].includes(readPref("theme")) ? readPref("theme") : "auto";
  P.init = Object.assign(initialState(doc), { step: -1, active: [], messages: [], hit: null, failures: [], notes: [], hazards: [], skipped: [] });
  for (const sid of P.order) {
    try {
      P.entries[sid] = effectiveSteps(sid, P.scen);
      P.states[sid] = reduceScenario(doc, sid);
      P.actors[sid] = actorsFor(P.entries[sid]);
    } catch (e) {
      P.states[sid] = { error: e.message };
    }
  }
  P.hasCode = P.outline.length > 0 || doc.scenarios.some(s => (s.steps || []).some(st => Array.isArray(st.code) && st.code.length))
    || P.order.some(sid => (P.entries[sid] || []).some(e => stepSnippets(e.step, P.snippets).length));
  const mq = matchMedia("(prefers-reduced-motion: reduce)");
  P.reducedMotion = mq.matches;
  mq.addEventListener("change", e => { P.reducedMotion = e.matches; });
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (P.theme === "auto") redrawDiagram(); });
  P.need = measureNeeds();
  P.wideMap = layoutWide(P.need).W > WIDE_MAP_W;
  return P;
}

function boot() {
  const root = document.documentElement, app = $("flow-app");
  try {
    makeContext(JSON.parse($("flow-data").textContent));
    root.lang = P.lang;
    applyTheme();
    (P.tier === "heavy" ? renderHeavy : renderLight)(app);
    wireTerms();
    wireSections();
    wirePopovers();
    app.removeAttribute("aria-busy");
    const broken = P.order.filter(id => !Array.isArray(P.states[id]));
    root.setAttribute("data-flow-steps", P.order.map(id => id + ":" + (Array.isArray(P.states[id]) ? P.states[id].length : "error")).join(","));
    if (broken.length) root.setAttribute("data-flow-error", broken.map(id => id + ": " + P.states[id].error).join("; "));
    else root.setAttribute("data-flow-ok", "true");
    let narrow = innerWidth < NARROW_PX;
    addEventListener("resize", () => { const now = innerWidth < NARROW_PX; if (now !== narrow) { narrow = now; rerender(); } });
  } catch (e) {
    root.setAttribute("data-flow-error", String((e && e.message) || e));
    app.removeAttribute("aria-busy");
    app.replaceChildren(errorBox(P ? ui("fatal") : UI.en.fatal, String((e && e.message) || e)));
  }
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
