#!/usr/bin/env node
/**
 * extract_framer_dna.mjs
 *
 * Zero-dependency Node 26 + local Google Chrome CDP extractor.
 * Visits live URLs at 1440x900, reads computed styles (getComputedStyle),
 * converts area-weighted colors to exact OKLCH + hex + WCAG 2.1 contrast,
 * and measures typography, border-radius distribution, elevation strategy,
 * polarity, max content width, and gradient / purple-slop incidence.
 *
 * Skips anti-bot / Cloudflare / CAPTCHA pages immediately without bypassing.
 *
 * Usage:
 *   node extract_framer_dna.mjs --urls-file urls.json --out framer_corpus_raw.json [--concurrency 4] [--timeout 22000]
 */

import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";

// ---------- Color math: sRGB <-> Linear <-> OKLab <-> OKLCH & WCAG 2.1 ----------

function srgbChannelToLinear(c8) {
  const c = c8 / 255;
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

export function rgbToHex(r, g, b) {
  const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
  return (
    "#" +
    [clamp(r), clamp(g), clamp(b)]
      .map((v) => v.toString(16).padStart(2, "0"))
      .join("")
  );
}

export function rgbToOklab(r8, g8, b8) {
  const r = srgbChannelToLinear(r8);
  const g = srgbChannelToLinear(g8);
  const b = srgbChannelToLinear(b8);

  const l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b;
  const m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b;
  const s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b;

  const l_ = Math.cbrt(l);
  const m_ = Math.cbrt(m);
  const s_ = Math.cbrt(s);

  return {
    L: 0.2104542553 * l_ + 0.793617785 * m_ - 0.0040720468 * s_,
    a: 1.9779984951 * l_ - 2.428592205 * m_ + 0.4505937099 * s_,
    b: 0.0259040371 * l_ + 0.7827717662 * m_ - 0.808675766 * s_,
  };
}

export function rgbToOklch(r8, g8, b8) {
  const { L, a, b } = rgbToOklab(r8, g8, b8);
  const C = Math.sqrt(a * a + b * b);
  let H = (Math.atan2(b, a) * 180) / Math.PI;
  if (H < 0) H += 360;
  if (C < 0.0004) H = 0;
  return { L, C, H };
}

export function formatOklch({ L, C, H }) {
  const lPct = (L * 100).toFixed(1);
  const cVal = C.toFixed(4);
  const hVal = C < 0.0005 ? "0" : H.toFixed(1);
  return `oklch(${lPct}% ${cVal} ${hVal})`;
}

export function relativeLuminance(r8, g8, b8) {
  const R = srgbChannelToLinear(r8);
  const G = srgbChannelToLinear(g8);
  const B = srgbChannelToLinear(b8);
  return 0.2126 * R + 0.7152 * G + 0.0722 * B;
}

export function contrastRatio(rgb1, rgb2) {
  const l1 = relativeLuminance(rgb1[0], rgb1[1], rgb1[2]);
  const l2 = relativeLuminance(rgb2[0], rgb2[1], rgb2[2]);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return Number(((lighter + 0.05) / (darker + 0.05)).toFixed(2));
}

function oklabDist(rgb1, rgb2) {
  const o1 = rgbToOklab(rgb1[0], rgb1[1], rgb1[2]);
  const o2 = rgbToOklab(rgb2[0], rgb2[1], rgb2[2]);
  return Math.hypot(o1.L - o2.L, o1.a - o2.a, o1.b - o2.b);
}

function enrichColor(rgb) {
  if (!rgb) return null;
  const oklch = rgbToOklch(rgb[0], rgb[1], rgb[2]);
  return {
    hex: rgbToHex(rgb[0], rgb[1], rgb[2]),
    oklch: formatOklch(oklch),
    L: Number(oklch.L.toFixed(4)),
    C: Number(oklch.C.toFixed(4)),
    H: Number(oklch.H.toFixed(1)),
  };
}

// ---------- Minimal CDP Client over Node 26 built-in WebSocket ----------

class CDPClient {
  constructor(wsUrl) {
    this.wsUrl = wsUrl;
    this.ws = null;
    this.id = 0;
    this.pending = new Map();
    this.listeners = new Map();
  }

  async connect() {
    await new Promise((resolve, reject) => {
      const ws = new WebSocket(this.wsUrl);
      this.ws = ws;
      ws.addEventListener("open", () => resolve());
      ws.addEventListener("error", (err) => reject(err));
      ws.addEventListener("message", (ev) => {
        const msg = JSON.parse(typeof ev.data === "string" ? ev.data : ev.data.toString());
        if (msg.id !== undefined && this.pending.has(msg.id)) {
          const { res, rej } = this.pending.get(msg.id);
          this.pending.delete(msg.id);
          if (msg.error) rej(new Error(msg.error.message || JSON.stringify(msg.error)));
          else res(msg.result);
        } else if (msg.method) {
          const fns = this.listeners.get(msg.method);
          if (fns) for (const fn of fns) fn(msg.params, msg.sessionId);
        }
      });
    });
  }

  send(method, params = {}, sessionId = undefined) {
    return new Promise((resolve, reject) => {
      const id = ++this.id;
      this.pending.set(id, { res: resolve, rej: reject });
      const payload = sessionId ? { id, method, params, sessionId } : { id, method, params };
      this.ws.send(JSON.stringify(payload));
    });
  }

  on(method, fn) {
    if (!this.listeners.has(method)) this.listeners.set(method, new Set());
    this.listeners.get(method).add(fn);
    return () => this.listeners.get(method)?.delete(fn);
  }

  close() {
    try {
      this.ws?.close();
    } catch {}
  }
}

async function launchChrome(port) {
  const userDataDir = mkdtempSync(join(tmpdir(), "chrome-dna-"));
  const proc = spawn(
    CHROME_PATH,
    [
      "--headless=new",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${userDataDir}`,
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-background-networking",
      "--disable-sync",
      "--disable-extensions",
      "--disable-popup-blocking",
      "--mute-audio",
      "--window-size=1440,900",
      "about:blank",
    ],
    { stdio: ["ignore", "pipe", "pipe"] }
  );

  let wsUrl = null;
  const start = Date.now();
  while (Date.now() - start < 15000) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/json/version`);
      if (res.ok) {
        const info = await res.json();
        wsUrl = info.webSocketDebuggerUrl;
        break;
      }
    } catch {}
    await new Promise((r) => setTimeout(r, 150));
  }
  if (!wsUrl) {
    proc.kill("SIGKILL");
    throw new Error("Timed out waiting for Chrome DevTools endpoint");
  }
  return {
    proc,
    wsUrl,
    cleanup: () => {
      try {
        proc.kill("SIGTERM");
      } catch {}
      setTimeout(() => {
        try {
          proc.kill("SIGKILL");
        } catch {}
        try {
          rmSync(userDataDir, { recursive: true, force: true });
        } catch {}
      }, 400);
    },
  };
}

// ---------- In-Page Measurement Script ----------

const EXTRACT_PAGE_EXPRESSION = `(() => {
  const title = (document.title || "").trim();
  const bodyTextSample = ((document.body && document.body.innerText) || "").slice(0, 1200);
  const lowerTitle = title.toLowerCase();
  const lowerBody = bodyTextSample.toLowerCase();

  // Anti-bot / Cloudflare / CAPTCHA detection (skip immediately, never bypass)
  const antiBotMarkers = [
    lowerTitle.includes("just a moment"),
    lowerTitle.includes("attention required"),
    lowerTitle.includes("access denied"),
    lowerTitle.includes("verify you are human"),
    lowerTitle.includes("security check"),
    lowerTitle.includes("ddos-guard"),
    lowerTitle.includes("bot protection"),
    lowerBody.includes("checking your browser before accessing"),
    lowerBody.includes("verify you are human"),
    lowerBody.includes("enable javascript and cookies to continue"),
    lowerBody.includes("cf-browser-verification"),
    Boolean(document.querySelector("#cf-challenge-running, #challenge-running, .cf-turnstile, iframe[src*='challenges.cloudflare.com'], iframe[src*='hcaptcha.com'], iframe[src*='recaptcha/api2/bframe']"))
  ];
  if (antiBotMarkers.some(Boolean)) {
    return { blocked: true, reason: "antibot_or_captcha", title, sample: bodyTextSample.slice(0, 200) };
  }

  // Helper: convert any CSS color string into [r, g, b, a] via offscreen 1x1 canvas
  const canvas = document.createElement("canvas");
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });

  const colorCache = new Map();
  function parseColor(str) {
    if (!str || str === "transparent" || str === "rgba(0, 0, 0, 0)" || str === "none") return null;
    if (colorCache.has(str)) return colorCache.get(str);
    const m = str.match(/^rgba?\\(\\s*([\\d.]+)[,\\s]+([\\d.]+)[,\\s]+([\\d.]+)(?:[,\\s/]+([\\d.]+))?\\s*\\)$/i);
    if (m) {
      const val = [Math.round(+m[1]), Math.round(+m[2]), Math.round(+m[3]), m[4] === undefined ? 1 : +m[4]];
      colorCache.set(str, val);
      return val;
    }
    try {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = "rgba(0,0,0,0)";
      ctx.fillStyle = str;
      ctx.fillRect(0, 0, 1, 1);
      const d = ctx.getImageData(0, 0, 1, 1).data;
      const val = [d[0], d[1], d[2], Number((d[3] / 255).toFixed(3))];
      colorCache.set(str, val);
      return val;
    } catch {
      colorCache.set(str, null);
      return null;
    }
  }

  function blend(fg, bg) {
    const a = fg[3];
    if (a >= 0.995) return [fg[0], fg[1], fg[2]];
    return [
      Math.round(fg[0] * a + bg[0] * (1 - a)),
      Math.round(fg[1] * a + bg[1] * (1 - a)),
      Math.round(fg[2] * a + bg[2] * (1 - a)),
    ];
  }

  function bucketKey(rgb) {
    const q = (v) => Math.min(255, Math.round(v / 4) * 4);
    return q(rgb[0]) + "," + q(rgb[1]) + "," + q(rgb[2]);
  }

  const htmlBg = parseColor(getComputedStyle(document.documentElement).backgroundColor);
  const bodyBg = parseColor(getComputedStyle(document.body).backgroundColor);
  let rootBg = [255, 255, 255];
  if (htmlBg && htmlBg[3] > 0.1) rootBg = blend(htmlBg, rootBg);
  if (bodyBg && bodyBg[3] > 0.1) rootBg = blend(bodyBg, rootBg);

  const bgBuckets = new Map();
  const surfaceBuckets = new Map();
  const borderBuckets = new Map();
  const textBuckets = new Map();
  const accentBuckets = new Map();

  function addBucket(map, rgb, weight) {
    if (!rgb || weight <= 0) return;
    const k = bucketKey(rgb);
    const cur = map.get(k);
    if (!cur) {
      map.set(k, { rSum: rgb[0] * weight, gSum: rgb[1] * weight, bSum: rgb[2] * weight, weight });
    } else {
      cur.rSum += rgb[0] * weight;
      cur.gSum += rgb[1] * weight;
      cur.bSum += rgb[2] * weight;
      cur.weight += weight;
    }
  }

  addBucket(bgBuckets, rootBg, 1440 * 900 * 0.45);

  const allEls = Array.from(document.querySelectorAll("*")).slice(0, 3500);
  const cardRadii = [];
  const buttonRadii = [];
  const allRadii = [];
  const containerWidths = [];

  let shadowCards = 0;
  let hairlineCards = 0;
  let tonalCards = 0;
  let totalCards = 0;
  let gradientCount = 0;
  const gradientSamples = [];

  let h1Best = null;
  let bodyBest = null;
  let monoBest = null;

  const vw = 1440;
  const maxScanY = 3600;

  for (const el of allEls) {
    const tag = el.tagName;
    if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT" || tag === "META" || tag === "LINK" || tag === "HEAD") continue;
    const rect = el.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) continue;
    if (rect.top > maxScanY || rect.bottom < -100) continue;

    const cs = getComputedStyle(el);
    if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.08) continue;

    const clippedW = Math.min(rect.right, vw) - Math.max(rect.left, 0);
    const clippedH = Math.min(rect.bottom, maxScanY) - Math.max(rect.top, 0);
    if (clippedW <= 0 || clippedH <= 0) continue;
    const area = clippedW * clippedH;

    if (cs.backgroundImage && cs.backgroundImage.includes("gradient(")) {
      gradientCount++;
      if (gradientSamples.length < 8) gradientSamples.push(cs.backgroundImage.slice(0, 180));
    }

    const bgc = parseColor(cs.backgroundColor);
    let effBg = rootBg;
    if (bgc && bgc[3] > 0.04) {
      effBg = blend(bgc, rootBg);
      if (rect.width >= 900 && rect.height >= 220) {
        addBucket(bgBuckets, effBg, area);
      }
      if (rect.width >= 80 && rect.height >= 40 && rect.width < 1400) {
        addBucket(surfaceBuckets, effBg, Math.min(area, 600000));
      }
      const isInteractive =
        tag === "BUTTON" ||
        tag === "A" ||
        el.getAttribute("role") === "button" ||
        (rect.width >= 48 && rect.width <= 360 && rect.height >= 24 && rect.height <= 68);
      if (isInteractive && bgc[3] > 0.4) {
        addBucket(accentBuckets, effBg, Math.min(area, 25000) * (tag === "BUTTON" || tag === "A" ? 4 : 1.5));
      }
    }

    const bw = Math.max(
      parseFloat(cs.borderTopWidth) || 0,
      parseFloat(cs.borderBottomWidth) || 0,
      parseFloat(cs.borderLeftWidth) || 0,
      parseFloat(cs.borderRightWidth) || 0
    );
    if (bw > 0 && bw <= 4) {
      const bc =
        parseColor(cs.borderTopColor) ||
        parseColor(cs.borderBottomColor) ||
        parseColor(cs.borderLeftColor) ||
        parseColor(cs.borderRightColor);
      if (bc && bc[3] > 0.03) {
        const effBorder = blend(bc, rootBg);
        addBucket(borderBuckets, effBorder, Math.min(rect.width + rect.height, 2000));
      }
    }

    let directTextLen = 0;
    for (const node of el.childNodes) {
      if (node.nodeType === 3) {
        const t = node.textContent.trim();
        if (t.length > 0) directTextLen += t.length;
      }
    }
    const h1Text = tag === "H1" ? (el.innerText || "").trim() : "";
    if (tag === "H1" && h1Text.length >= 3) {
      const h1Fs = parseFloat(cs.fontSize) || 16;
      const h1Fw = parseInt(cs.fontWeight, 10) || 400;
      const h1Ls = cs.letterSpacing === "normal" ? 0 : parseFloat(cs.letterSpacing) || 0;
      const h1Lh = cs.lineHeight === "normal" ? null : parseFloat(cs.lineHeight) || null;
      if (!h1Best || h1Best.tag !== "H1" || h1Fs > h1Best.fontSize) {
        h1Best = {
          tag: "H1",
          fontFamily: cs.fontFamily || "",
          fontSize: Number(h1Fs.toFixed(2)),
          fontWeight: h1Fw,
          letterSpacingPx: Number(h1Ls.toFixed(2)),
          letterSpacingEm: Number((h1Ls / h1Fs).toFixed(4)),
          lineHeightRatio: h1Lh ? Number((h1Lh / h1Fs).toFixed(2)) : null,
          sampleText: h1Text.slice(0, 80),
        };
      }
    }
    if (directTextLen > 0) {
      const fs = parseFloat(cs.fontSize) || 16;
      const tc = parseColor(cs.color);
      if (tc && tc[3] > 0.15) {
        const effText = blend(tc, effBg);
        const weight = Math.min(directTextLen, 220) * (fs / 14);
        addBucket(textBuckets, effText, weight);
        if (tag === "A" || tag === "BUTTON" || tag === "SPAN") {
          addBucket(accentBuckets, effText, Math.min(directTextLen, 40) * fs * 0.6);
        }
      }

      const fw = parseInt(cs.fontWeight, 10) || 400;
      const ls = cs.letterSpacing === "normal" ? 0 : parseFloat(cs.letterSpacing) || 0;
      const lh = cs.lineHeight === "normal" ? null : parseFloat(cs.lineHeight) || null;
      const ff = cs.fontFamily || "";

      if (
        (tag === "H1" || (fs >= 34 && rect.top < 1100)) &&
        directTextLen >= 3 &&
        (!h1Best || (tag === "H1" && h1Best.tag !== "H1") || (tag === h1Best.tag && fs > h1Best.fontSize))
      ) {
        h1Best = {
          tag,
          fontFamily: ff,
          fontSize: Number(fs.toFixed(2)),
          fontWeight: fw,
          letterSpacingPx: Number(ls.toFixed(2)),
          letterSpacingEm: Number((ls / fs).toFixed(4)),
          lineHeightRatio: lh ? Number((lh / fs).toFixed(2)) : null,
          sampleText: el.innerText.trim().slice(0, 80),
        };
      }

      if (
        (tag === "P" || tag === "LI" || tag === "DIV" || tag === "SPAN") &&
        fs >= 12 &&
        fs <= 22 &&
        directTextLen >= 30
      ) {
        const score = directTextLen * (tag === "P" ? 2.5 : 1);
        if (!bodyBest || score > bodyBest.score) {
          bodyBest = {
            score,
            fontFamily: ff,
            fontSize: Number(fs.toFixed(2)),
            fontWeight: fw,
            lineHeightRatio: lh ? Number((lh / fs).toFixed(2)) : null,
          };
        }
      }

      if (
        !monoBest &&
        (tag === "CODE" || tag === "PRE" || tag === "KBD" || /mono|courier|fira code|jetbrains|ibm plex mono|geist mono|sf mono/i.test(ff))
      ) {
        monoBest = {
          fontFamily: ff,
          fontSize: Number(fs.toFixed(2)),
        };
      }
    }

    const br = parseFloat(cs.borderTopLeftRadius) || 0;
    const isCard =
      rect.width >= 160 &&
      rect.width <= 1280 &&
      rect.height >= 72 &&
      rect.height <= 900 &&
      tag !== "BODY" &&
      tag !== "HTML" &&
      tag !== "MAIN" &&
      tag !== "SECTION";

    const hasDistinctBg = bgc && bgc[3] > 0.08 && (
      Math.abs(effBg[0] - rootBg[0]) + Math.abs(effBg[1] - rootBg[1]) + Math.abs(effBg[2] - rootBg[2]) > 14
    );
    const hasShadow = cs.boxShadow && cs.boxShadow !== "none" && !cs.boxShadow.includes("0px 0px 0px");
    const hasBorder = bw > 0 && bw <= 2.5;

    if (isCard && (hasDistinctBg || hasShadow || hasBorder)) {
      totalCards++;
      if (hasShadow) shadowCards++;
      if (hasBorder) hairlineCards++;
      if (hasDistinctBg && !hasShadow && !hasBorder) tonalCards++;
      if (br < Math.min(rect.width, rect.height) * 0.45) {
        cardRadii.push(Math.round(br));
      }
      allRadii.push(Math.round(br));
    }

    if ((tag === "BUTTON" || (tag === "A" && hasDistinctBg)) && rect.width >= 44 && rect.height >= 24 && rect.height <= 68) {
      buttonRadii.push(Math.round(br >= rect.height / 2 - 1 ? 999 : br));
    }

    if (rect.width >= 760 && rect.width <= 1380 && rect.height >= 120) {
      const centerDist = Math.abs((rect.left + rect.right) / 2 - vw / 2);
      if (centerDist <= 45) {
        containerWidths.push(Math.round(rect.width));
      }
    }
  }

  if (!bodyBest) {
    const bcs = getComputedStyle(document.body);
    const bfs = parseFloat(bcs.fontSize) || 16;
    bodyBest = {
      fontFamily: bcs.fontFamily || "",
      fontSize: Number(bfs.toFixed(2)),
      fontWeight: parseInt(bcs.fontWeight, 10) || 400,
      lineHeightRatio: bcs.lineHeight === "normal" ? null : Number((parseFloat(bcs.lineHeight) / bfs).toFixed(2)),
    };
  }

  function topBuckets(map, limit = 16) {
    return Array.from(map.values())
      .sort((a, b) => b.weight - a.weight)
      .slice(0, limit)
      .map((b) => ({
        rgb: [Math.round(b.rSum / b.weight), Math.round(b.gSum / b.weight), Math.round(b.bSum / b.weight)],
        weight: Math.round(b.weight),
      }));
  }

  const loadedFonts = [];
  try {
    const seenF = new Set();
    for (const f of document.fonts) {
      if (f.status === "loaded") {
        const clean = f.family.replace(/^["']|["']$/g, "");
        if (!seenF.has(clean)) {
          seenF.add(clean);
          loadedFonts.push(clean);
        }
      }
    }
  } catch {}

  return {
    blocked: false,
    title,
    finalUrl: location.href,
    rootBg,
    bgTop: topBuckets(bgBuckets, 10),
    surfaceTop: topBuckets(surfaceBuckets, 14),
    borderTop: topBuckets(borderBuckets, 8),
    textTop: topBuckets(textBuckets, 12),
    accentTop: topBuckets(accentBuckets, 20),
    h1: h1Best,
    body: bodyBest,
    mono: monoBest,
    loadedFonts: loadedFonts.slice(0, 12),
    cardRadii: cardRadii.slice(0, 120),
    buttonRadii: buttonRadii.slice(0, 80),
    containerWidths: containerWidths.slice(0, 80),
    elevationCounts: { totalCards, shadowCards, hairlineCards, tonalCards },
    gradientCount,
    gradientSamples,
  };
})()`;

// ---------- Post-processing Raw In-Page Measurements ----------

function primaryFontName(stack) {
  if (!stack) return null;
  const parts = stack.split(",").map((s) => s.trim().replace(/^["']|["']$/g, ""));
  const generic = new Set(["sans-serif", "serif", "monospace", "system-ui", "ui-sans-serif", "ui-serif", "ui-monospace", "-apple-system", "blinkmacsystemfont", "segoe ui"]);
  for (const p of parts) {
    if (p && !generic.has(p.toLowerCase()) && !p.startsWith("__") && !p.endsWith("Placeholder")) {
      return p;
    }
  }
  return parts[0] || null;
}

function percentile(arr, p) {
  if (!arr.length) return null;
  const s = [...arr].sort((a, b) => a - b);
  const idx = Math.min(s.length - 1, Math.max(0, Math.floor((p / 100) * (s.length - 1))));
  return s[idx];
}

function modeBucket(arr, step = 4, capPill = false) {
  if (!arr.length) return null;
  const counts = new Map();
  for (const v of arr) {
    const b = capPill && v >= 999 ? 999 : Math.round(v / step) * step;
    counts.set(b, (counts.get(b) || 0) + 1);
  }
  let best = null;
  let bestC = -1;
  for (const [k, c] of counts) {
    if (c > bestC) {
      bestC = c;
      best = k;
    }
  }
  return best;
}

function synthesizeMeasurement(meta, raw) {
  const bgRgb = (raw.bgTop[0] && raw.bgTop[0].rgb) || raw.rootBg || [255, 255, 255];
  const bgLum = relativeLuminance(bgRgb[0], bgRgb[1], bgRgb[2]);
  const polarity = bgLum < 0.22 ? "dark" : "light";

  const surfaces = [];
  for (const cand of [...raw.surfaceTop, ...raw.bgTop]) {
    const ok = rgbToOklch(cand.rgb[0], cand.rgb[1], cand.rgb[2]);
    if (ok.C > 0.065) continue;
    if (oklabDist(cand.rgb, bgRgb) < 0.018) continue;
    if (surfaces.some((s) => oklabDist(s, cand.rgb) < 0.025)) continue;
    surfaces.push(cand.rgb);
    if (surfaces.length >= 2) break;
  }
  const surface1Rgb = surfaces[0] || null;
  const surface2Rgb = surfaces[1] || null;

  let borderRgb = null;
  for (const cand of raw.borderTop) {
    if (oklabDist(cand.rgb, bgRgb) >= 0.02) {
      borderRgb = cand.rgb;
      break;
    }
  }

  const contrastTexts = raw.textTop
    .map((t) => ({
      rgb: t.rgb,
      weight: t.weight,
      cr: contrastRatio(t.rgb, bgRgb),
      ok: rgbToOklch(t.rgb[0], t.rgb[1], t.rgb[2]),
    }))
    .filter((t) => t.cr >= 2.2);

  const highContrastNeutral = contrastTexts.filter((t) => t.cr >= 4.5 && t.ok.C < 0.07);
  const inkCand =
    highContrastNeutral[0] ||
    [...contrastTexts].sort((a, b) => b.cr - a.cr)[0] ||
    { rgb: polarity === "dark" ? [245, 245, 245] : [18, 18, 18] };
  const inkRgb = inkCand.rgb;

  let mutedRgb = null;
  for (const t of contrastTexts) {
    if (t.ok.C > 0.06) continue;
    if (oklabDist(t.rgb, inkRgb) < 0.08) continue;
    if (oklabDist(t.rgb, bgRgb) < 0.12) continue;
    if (t.cr < contrastRatio(inkRgb, bgRgb) - 0.8) {
      mutedRgb = t.rgb;
      break;
    }
  }

  const chromaticAccents = raw.accentTop
    .map((a) => ({
      rgb: a.rgb,
      weight: a.weight,
      ok: rgbToOklch(a.rgb[0], a.rgb[1], a.rgb[2]),
    }))
    .filter((a) => a.ok.C >= 0.065 && oklabDist(a.rgb, bgRgb) > 0.06);

  if (!chromaticAccents.length) {
    for (const s of raw.surfaceTop) {
      const ok = rgbToOklch(s.rgb[0], s.rgb[1], s.rgb[2]);
      if (ok.C >= 0.065 && oklabDist(s.rgb, bgRgb) > 0.06) {
        chromaticAccents.push({ rgb: s.rgb, weight: s.weight, ok });
      }
    }
  }
  const accentRgb = chromaticAccents[0]?.rgb || null;
  const hasPurpleIndigoAccent = chromaticAccents
    .slice(0, 3)
    .some((a) => a.ok.C >= 0.09 && a.ok.H >= 265 && a.ok.H <= 315);

  const h1Px = raw.h1?.fontSize || null;
  const bodyPx = raw.body?.fontSize || 16;
  const scaleRatio = h1Px && bodyPx ? Number((h1Px / bodyPx).toFixed(2)) : null;

  const { totalCards, shadowCards, hairlineCards, tonalCards } = raw.elevationCounts;
  let elevationStrategy = "flat-editorial";
  if (totalCards > 0) {
    const shadowRate = shadowCards / totalCards;
    const hairlineRate = hairlineCards / totalCards;
    const tonalRate = tonalCards / totalCards;
    if (hairlineRate >= 0.45 && shadowRate < 0.35) elevationStrategy = "hairline";
    else if (tonalRate >= 0.45 && shadowRate < 0.35) elevationStrategy = "tonal-shift";
    else if (shadowRate >= 0.45) elevationStrategy = "soft-ambient";
    else elevationStrategy = hairlineRate >= tonalRate ? "hairline" : "tonal-shift";
  }

  const maxWidthPx = modeBucket(raw.containerWidths, 20, false) || percentile(raw.containerWidths, 50);

  return {
    id: meta.id,
    url: meta.url,
    finalUrl: raw.finalUrl,
    category: meta.category,
    sourceType: meta.sourceType,
    status: "ok",
    title: raw.title,
    polarity,
    palette: {
      bg: enrichColor(bgRgb),
      surface_1: enrichColor(surface1Rgb),
      surface_2: enrichColor(surface2Rgb),
      border: enrichColor(borderRgb),
      ink: enrichColor(inkRgb),
      ink_muted: enrichColor(mutedRgb),
      accent: enrichColor(accentRgb),
      is_monochrome_or_achromatic: !accentRgb,
      has_purple_indigo_accent: hasPurpleIndigoAccent,
    },
    contrast: {
      ink_on_bg: contrastRatio(inkRgb, bgRgb),
      muted_on_bg: mutedRgb ? contrastRatio(mutedRgb, bgRgb) : null,
      accent_on_bg: accentRgb ? contrastRatio(accentRgb, bgRgb) : null,
    },
    typography: {
      display: primaryFontName(raw.h1?.fontFamily || raw.body?.fontFamily),
      display_stack: raw.h1?.fontFamily || null,
      body: primaryFontName(raw.body?.fontFamily),
      body_stack: raw.body?.fontFamily || null,
      mono: primaryFontName(raw.mono?.fontFamily),
      h1_px: h1Px,
      h1_rem: h1Px ? Number((h1Px / 16).toFixed(2)) : null,
      body_px: bodyPx,
      body_rem: Number((bodyPx / 16).toFixed(2)),
      scale_ratio: scaleRatio,
      h1_tracking_em: raw.h1?.letterSpacingEm ?? null,
      display_weight: raw.h1?.fontWeight ?? null,
      body_weight: raw.body?.fontWeight ?? null,
      loaded_fonts: raw.loadedFonts,
    },
    geometry: {
      card_radius_median_px: percentile(raw.cardRadii, 50),
      card_radius_mode_px: modeBucket(raw.cardRadii, 2),
      button_radius_mode_px: modeBucket(raw.buttonRadii, 2, true),
      elevation_strategy: elevationStrategy,
      elevation_counts: raw.elevationCounts,
      max_content_width_px: maxWidthPx,
      gradient_count: raw.gradientCount,
    },
  };
}

// ---------- Visit One URL via CDP ----------

async function extractOne(cdp, meta, timeoutMs) {
  let targetId = null;
  try {
    const created = await cdp.send("Target.createTarget", { url: "about:blank" });
    targetId = created.targetId;
    const { sessionId } = await cdp.send("Target.attachToTarget", { targetId, flatten: true });

    await cdp.send("Page.enable", {}, sessionId);
    await cdp.send("Network.enable", {}, sessionId);
    await cdp.send(
      "Emulation.setDeviceMetricsOverride",
      { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false },
      sessionId
    );
    await cdp.send(
      "Network.setUserAgentOverride",
      {
        userAgent:
          "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
      },
      sessionId
    );

    let mainStatus = null;
    const unsubResp = cdp.on("Network.responseReceived", (p, sid) => {
      if (sid === sessionId && p.type === "Document" && mainStatus === null) {
        mainStatus = p.response?.status ?? null;
      }
    });

    let loadResolved = false;
    const loadPromise = new Promise((resolve) => {
      const unsubLoad = cdp.on("Page.loadEventFired", (_p, sid) => {
        if (sid === sessionId && !loadResolved) {
          loadResolved = true;
          unsubLoad();
          resolve("load");
        }
      });
      setTimeout(() => {
        if (!loadResolved) {
          loadResolved = true;
          unsubLoad();
          resolve("timeout_soft");
        }
      }, Math.min(timeoutMs - 4000, 14000));
    });

    await Promise.race([
      cdp.send("Page.navigate", { url: meta.url }, sessionId),
      new Promise((_, rej) => setTimeout(() => rej(new Error("navigate_timeout")), timeoutMs)),
    ]);

    await loadPromise;
    unsubResp();

    if (mainStatus && (mainStatus === 403 || mainStatus === 429 || mainStatus === 503)) {
      return {
        id: meta.id,
        url: meta.url,
        category: meta.category,
        sourceType: meta.sourceType,
        status: "skipped_antibot",
        reason: `http_${mainStatus}`,
      };
    }

    await Promise.race([
      cdp.send(
        "Runtime.evaluate",
        {
          expression: `new Promise(r => { Promise.race([document.fonts.ready, new Promise(x => setTimeout(x, 2200))]).then(() => setTimeout(r, 1200)); })`,
          awaitPromise: true,
        },
        sessionId
      ),
      new Promise((r) => setTimeout(r, 3800)),
    ]);

    const evalRes = await Promise.race([
      cdp.send(
        "Runtime.evaluate",
        {
          expression: EXTRACT_PAGE_EXPRESSION,
          returnByValue: true,
        },
        sessionId
      ),
      new Promise((_, rej) => setTimeout(() => rej(new Error("eval_timeout")), 6000)),
    ]);

    const raw = evalRes?.result?.value;
    if (!raw) {
      return {
        id: meta.id,
        url: meta.url,
        category: meta.category,
        sourceType: meta.sourceType,
        status: "error",
        reason: "empty_eval_result",
      };
    }
    if (raw.blocked) {
      return {
        id: meta.id,
        url: meta.url,
        category: meta.category,
        sourceType: meta.sourceType,
        status: "skipped_antibot",
        reason: raw.reason,
        title: raw.title,
      };
    }
    return synthesizeMeasurement(meta, raw);
  } catch (err) {
    return {
      id: meta.id,
      url: meta.url,
      category: meta.category,
      sourceType: meta.sourceType,
      status: "error",
      reason: err.message || String(err),
    };
  } finally {
    if (targetId) {
      try {
        await cdp.send("Target.closeTarget", { targetId });
      } catch {}
    }
  }
}

// ---------- CLI Entry ----------

function parseArgs(argv) {
  const args = { urlsFile: null, out: "framer_corpus_raw.json", concurrency: 4, timeout: 22000, port: 9229 };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--urls-file") args.urlsFile = argv[++i];
    else if (argv[i] === "--out") args.out = argv[++i];
    else if (argv[i] === "--concurrency") args.concurrency = Number(argv[++i]);
    else if (argv[i] === "--timeout") args.timeout = Number(argv[++i]);
    else if (argv[i] === "--port") args.port = Number(argv[++i]);
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv);
  if (!args.urlsFile) {
    console.error("Usage: node extract_framer_dna.mjs --urls-file <file.json> --out <out.json>");
    process.exit(1);
  }

  const targets = JSON.parse(readFileSync(args.urlsFile, "utf8"));
  console.log(`Launching headless Chrome on port ${args.port} for ${targets.length} URLs (concurrency=${args.concurrency})...`);

  const chrome = await launchChrome(args.port);
  const cdp = new CDPClient(chrome.wsUrl);
  await cdp.connect();

  const results = new Array(targets.length);
  let nextIdx = 0;

  async function worker() {
    while (true) {
      const idx = nextIdx++;
      if (idx >= targets.length) break;
      const meta = targets[idx];
      const t0 = Date.now();
      const res = await extractOne(cdp, meta, args.timeout);
      results[idx] = res;
      const dt = ((Date.now() - t0) / 1000).toFixed(1);
      if (res.status === "ok") {
        console.log(
          `[${idx + 1}/${targets.length}] OK (${dt}s) ${meta.id} | ${res.polarity} | bg=${res.palette.bg.hex} accent=${res.palette.accent?.hex || "none"} | font=${res.typography.display}/${res.typography.body} | r=${res.geometry.card_radius_median_px}px | ${res.geometry.elevation_strategy}`
        );
      } else {
        console.log(`[${idx + 1}/${targets.length}] ${res.status.toUpperCase()} (${dt}s) ${meta.id} (${res.reason})`);
      }
    }
  }

  try {
    await Promise.all(Array.from({ length: args.concurrency }, () => worker()));
  } finally {
    cdp.close();
    chrome.cleanup();
  }

  const ok = results.filter((r) => r.status === "ok");
  const skipped = results.filter((r) => r.status === "skipped_antibot");
  const errored = results.filter((r) => r.status === "error");

  const payload = {
    extracted_at: new Date().toISOString(),
    viewport: "1440x900",
    summary: {
      total_attempted: targets.length,
      succeeded: ok.length,
      framer_succeeded: ok.filter((r) => r.sourceType === "framer").length,
      flagship_succeeded: ok.filter((r) => r.sourceType === "flagship").length,
      skipped_antibot: skipped.length,
      errored: errored.length,
    },
    results,
  };

  writeFileSync(args.out, JSON.stringify(payload, null, 2));
  console.log(`\nSaved ${args.out}`);
  console.log(JSON.stringify(payload.summary, null, 2));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().catch((err) => {
    console.error(err);
    process.exit(1);
  });
}
