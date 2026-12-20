// Injected by tests/test_flow.sh into a copy of a built readable page (never shipped). After boot it
// drives the page the way a reader does and leaves the broken contracts as JSON on <html data-readable>:
// the article is what shows first, the code waits behind a switch, every journey step carries its
// sentence, the map fits its column and keeps readable text, dual-entry switches cleanly, stepped
// visual focus dims non-active elements, and interactive callouts/visuals/checks/evolution/lenses work.
setTimeout(function () {
  var out = { problems: [], facts: {} };
  var P = function (s) { out.problems.push(s); };
  var shown = function (el) { return !!el && !el.hidden && !el.closest("[hidden]") && el.getClientRects().length > 0; };
  try {
    var payload = {};
    try { payload = JSON.parse(document.getElementById("flow-data").textContent).scenario || {}; } catch (e) { P("flow-data is not JSON"); }
    var read = document.getElementById("rd-panel"), watch = document.getElementById("watch-wrap");
    if (document.documentElement.getAttribute("data-flow-ok") !== "true") P("the page did not render (no data-flow-ok)");
    if (document.documentElement.scrollWidth > innerWidth + 1) P("page scrolls sideways: " + document.documentElement.scrollWidth + "px wide at " + innerWidth + "px");
    if (!read || !watch) { P("no read panel or no watch wrapper"); }
    else {
      if (!shown(read)) P("the article is hidden at load");
      if (shown(watch)) P("the animated player is showing at load");
      out.facts.readSteps = document.querySelectorAll(".rd-step").length;
      if (!out.facts.readSteps) P("the article holds no steps");
    }

    // AC-1: Dual-entry toggle (readable pages only): default full, switch to delta and back cleanly.
    var entryBar = document.getElementById("entrybar"), deltaStrip = document.getElementById("delta-strip");
    var fullBtn = entryBar && entryBar.querySelector('button[data-entry="full"]');
    var deltaBtn = entryBar && entryBar.querySelector('button[data-entry="delta"]');
    if (!entryBar || !fullBtn || !deltaBtn || !deltaStrip) {
      P("missing #entrybar or #delta-strip on readable page");
    } else {
      if (document.documentElement.getAttribute("data-entry") !== "full") P("initial data-entry is not full");
      if (fullBtn.getAttribute("aria-pressed") !== "true" || deltaBtn.getAttribute("aria-pressed") !== "false") P("initial #entrybar pressed state is wrong");
      if (shown(deltaStrip)) P("#delta-strip is visible in full mode");
      var initOpen = {};
      document.querySelectorAll("details.fold[data-sec]").forEach(function (d) { initOpen[d.dataset.sec] = d.open; });
      if (payload.lenses && initOpen.lenses !== false) P("#sec-lenses did not start closed at load");
      deltaBtn.click();
      deltaBtn.click(); // idempotent double-click
      if (document.documentElement.getAttribute("data-entry") !== "delta") P("clicking delta did not set data-entry=delta");
      if (deltaBtn.getAttribute("aria-pressed") !== "true" || fullBtn.getAttribute("aria-pressed") !== "false") P("delta pressed state wrong");
      if (!shown(deltaStrip)) P("#delta-strip stayed hidden in delta mode");
      ["system", "before", "outline", "diagrams", "numbers", "evidence", "reference"].forEach(function (k) {
        var sec = document.querySelector('details.fold[data-sec="' + k + '"]');
        if (sec && sec.open) P("delta mode did not fold onboarding section " + k);
      });
      ["walk", "steps", "visuals", "issues", "evolution", "lenses", "decision"].forEach(function (k) {
        var sec = document.querySelector('details.fold[data-sec="' + k + '"]');
        if (sec && !sec.open) P("delta mode did not open delta section " + k);
      });
      fullBtn.click();
      fullBtn.click(); // idempotent double-click
      if (document.documentElement.getAttribute("data-entry") !== "full") P("switching back to full did not set data-entry=full");
      if (shown(deltaStrip)) P("#delta-strip stayed visible after returning to full");
      Object.keys(initOpen).forEach(function (k) {
        var sec = document.querySelector('details.fold[data-sec="' + k + '"]');
        if (sec && sec.open !== initOpen[k]) P("returning to full did not restore open state of " + k);
      });
      out.facts.entryToggle = true;
    }

    var codes = document.querySelectorAll(".ol-plain .ol-code"), tool = document.querySelector(".ol-tools button");
    out.facts.plainLines = document.querySelectorAll(".ol-plain .ol-says").length;
    if (codes.length) {
      if (shown(codes[0])) P("outline code is showing before anyone asked for it");
      if (!tool) P("no Show the code switch");
      else { tool.click(); if (!shown(codes[0])) P("Show the code did not show the code"); tool.click(); if (shown(codes[0])) P("Hide the code did not hide it"); }
    }
    var steps = document.querySelectorAll(".sys-journey > ol > li").length, whys = document.querySelectorAll(".sys-journey .sys-why").length;
    out.facts.journey = steps; out.facts.why = whys;
    if (steps && steps !== whys) P("journey: " + whys + " sentences for " + steps + " steps");
    var holder = document.querySelector(".sys-holder"), svg = document.querySelector("svg.sysmap");
    if (holder && svg && innerWidth >= 640) {
      if (holder.scrollWidth > holder.clientWidth + 1) P("the map scrolls sideways in a " + holder.clientWidth + "px column");
      var vb = svg.viewBox.baseVal, scale = svg.getBoundingClientRect().width / vb.width;
      out.facts.mapScale = Math.round(scale * 100) / 100;
      if (scale * 10.5 < 8.9) P("map text is " + Math.round(scale * 105) / 10 + "px at its smallest");
    }

    // AC-2: Stepped visual focus on svg.sysmap with journey
    if (holder && svg && steps) {
      var stepper = document.querySelector(".sys-stepper");
      var calloutBox = document.getElementById("sys-step-callout");
      if (!stepper || !calloutBox) P("missing .sys-stepper or #sys-step-callout on system map with journey");
      else {
        if (stepper.getBoundingClientRect().top < holder.getBoundingClientRect().bottom - 2) P(".sys-stepper does not sit below .sys-holder");
        var allBtn = stepper.querySelector(".sys-step-all"), nextBtn = stepper.querySelector(".sys-step-next");
        if (!allBtn || allBtn.getAttribute("aria-pressed") !== "true") P(".sys-stepper does not default to All steps");
        if (svg.classList.contains("has-focus") || svg.querySelectorAll(".sys-dim").length) P("svg.sysmap dims elements before stepping");
        if (shown(calloutBox)) P("#sys-step-callout is visible in All steps");
        nextBtn.click();
        if (!svg.classList.contains("has-focus")) P("clicking Next did not add .has-focus to svg.sysmap");
        if (!svg.querySelector('path.sys-link[data-n="1"].sys-focus')) P("step 1 link did not get .sys-focus");
        if (!svg.querySelector('g.sys-lbl[data-n="1"].sys-focus')) P("step 1 tag did not get .sys-focus");
        var focusedParts = svg.querySelectorAll("g.sys-part.sys-focus");
        if (!focusedParts.length) P("step 1 endpoints did not get .sys-focus");
        // Verify ancestor g.sys-group of every focused part also got .sys-focus
        Array.prototype.forEach.call(focusedParts, function (g) {
          var pid = g.getAttribute("data-parent");
          while (pid) {
            var grp = svg.querySelector('g.sys-group[data-group="' + pid + '"]');
            if (grp && !grp.classList.contains("sys-focus")) P("ancestor group " + pid + " did not get .sys-focus");
            pid = grp ? grp.getAttribute("data-parent") : null;
          }
        });
        if (svg.querySelectorAll("path.sys-link").length > svg.querySelectorAll('path.sys-link[data-n="1"]').length && !svg.querySelectorAll(".sys-dim").length) {
          P("non-active elements did not get .sys-dim on svg.sysmap");
        }
        if (!shown(calloutBox)) P("#sys-step-callout did not show when step 1 was focused");
        out.facts.sysStepCallouts = calloutBox.querySelectorAll(".sys-part-callout-item").length;
        // Click journey badge button .sys-n (step 2 if available, else 1)
        var targetN = steps >= 2 ? 2 : 1;
        var badge = document.querySelector('.sys-journey li[data-step-n="' + targetN + '"] button.sys-n');
        if (!badge) P("missing journey .sys-n focus button");
        else {
          badge.click();
          if (badge.getAttribute("aria-pressed") !== "true" || !svg.querySelector('path.sys-link[data-n="' + targetN + '"].sys-focus')) {
            P("clicking journey .sys-n did not focus step " + targetN);
          }
        }
        // Click delegated a.sys-jump inside svg.sysmap
        var jump = svg.querySelector('a.sys-jump[data-n="1"]');
        if (jump) {
          jump.dispatchEvent(new MouseEvent("click", { bubbles: true, cancelable: true }));
          if (!svg.querySelector('path.sys-link[data-n="1"].sys-focus')) P("clicking .sys-jump did not focus step 1");
        }
        allBtn.click();
        if (svg.classList.contains("has-focus") || svg.querySelectorAll(".sys-dim, .sys-focus").length || shown(calloutBox)) {
          P("clicking All steps did not clear focus/dimming on svg.sysmap");
        }
        out.facts.sysFocus = true;
      }
    }

    // AC-3: Spatial contiguity callouts in readable article mode
    var hasStepCallouts = (payload.scenarios || []).some(function (s) {
      return (s.steps || []).some(function (st) { return Array.isArray(st.callouts) && st.callouts.length; });
    });
    out.facts.rdCallouts = document.querySelectorAll("#rd-panel .step-callouts .step-callout").length;
    if (hasStepCallouts && !out.facts.rdCallouts) P("step.callouts did not render in readable article mode");

    // AC-4: visual_aids rendering
    var aids = Array.isArray(payload.visual_aids) ? payload.visual_aids : [];
    var secVisuals = document.getElementById("sec-visuals");
    if (aids.length) {
      if (!secVisuals || !secVisuals.open) P("#sec-visuals missing or closed at load");
      var vaCards = document.querySelectorAll("#sec-visuals .va-card");
      out.facts.visualAids = vaCards.length;
      if (vaCards.length !== aids.length) P("expected " + aids.length + " .va-card(s), got " + vaCards.length);
      aids.forEach(function (a) {
        if (!document.querySelector('#va-' + a.id + '.va-' + a.kind)) P("missing visual aid card #va-" + a.id + " (.va-" + a.kind + ")");
      });
    } else if (secVisuals) {
      P("#sec-visuals rendered when visual_aids is absent");
    }

    // AC-6: Active retrieval checks in readable article mode
    var checks = Array.isArray(payload.checks) ? payload.checks : [];
    if (checks.length) {
      var revBtn = document.querySelector("#rd-panel .check.light-check .light-reveal");
      if (!revBtn) P("readable article mode did not render .light-reveal for checks");
      else {
        var ans = document.getElementById(revBtn.getAttribute("aria-controls"));
        if (!ans || revBtn.getAttribute("aria-expanded") !== "false" || shown(ans)) P("readable check answer was not hidden initially");
        revBtn.click();
        if (revBtn.getAttribute("aria-expanded") !== "true" || !shown(ans)) P("clicking .light-reveal did not show the answer in readable mode");
        revBtn.click();
        if (revBtn.getAttribute("aria-expanded") !== "false" || shown(ans)) P("clicking .light-reveal again did not hide the answer in readable mode");
        out.facts.readableCheckReveal = true;
      }
    }

    // AC-7: Opt-in evolution rail
    var evo = payload.evolution;
    var secEvo = document.getElementById("sec-evolution");
    if (evo && Array.isArray(evo.stages) && evo.stages.length) {
      if (!secEvo || !secEvo.open) P("#sec-evolution missing or closed at load");
      var railBtns = secEvo ? secEvo.querySelectorAll(".evo-rail button[data-stage]") : [];
      var evoStages = secEvo ? secEvo.querySelectorAll("li.evo-stage") : [];
      out.facts.evoStages = evoStages.length;
      if (railBtns.length !== evo.stages.length + 1) P(".evo-rail button count mismatch");
      if (evoStages.length !== evo.stages.length) P(".evo-stage count mismatch");
      var st0Btn = secEvo && secEvo.querySelector('.evo-rail button[data-stage="0"]');
      var stAllBtn = secEvo && secEvo.querySelector('.evo-rail button[data-stage="all"]');
      if (st0Btn && stAllBtn && evoStages.length >= 2) {
        st0Btn.click();
        if (evoStages[0].hidden || !evoStages[1].hidden) P("clicking stage 0 in .evo-rail did not filter stages");
        stAllBtn.click();
        if (evoStages[0].hidden || evoStages[1].hidden) P("clicking All stages in .evo-rail did not restore all stages");
        out.facts.evoRail = true;
      }
    } else if (secEvo) {
      P("#sec-evolution rendered when evolution is absent");
    }

    // AC-8: Collapsible lenses (closed by default) + kind filters
    var lenses = Array.isArray(payload.lenses) ? payload.lenses : [];
    var secLenses = document.getElementById("sec-lenses");
    if (lenses.length) {
      if (!secLenses) P("#sec-lenses missing when lenses are authored");
      else {
        if (secLenses.open) P("#sec-lenses must start closed by default");
        secLenses.open = true;
        var lensCards = secLenses.querySelectorAll("article.lens-card");
        out.facts.lenses = lensCards.length;
        if (lensCards.length !== lenses.length) P("expected " + lenses.length + " .lens-card(s), got " + lensCards.length);
        var kindBtn = secLenses.querySelector('.lens-filters button[data-kind]:not([data-kind="all"])');
        var allKindBtn = secLenses.querySelector('.lens-filters button[data-kind="all"]');
        if (kindBtn && allKindBtn) {
          var targetKind = kindBtn.dataset.kind;
          kindBtn.click();
          Array.prototype.forEach.call(lensCards, function (c) {
            if (c.hidden !== (c.dataset.kind !== targetKind)) P("lens filter " + targetKind + " failed on card " + c.id);
          });
          allKindBtn.click();
          Array.prototype.forEach.call(lensCards, function (c) {
            if (c.hidden) P("lens filter All did not restore card " + c.id);
          });
          out.facts.lensFilter = true;
        }
        secLenses.open = false;
      }
    } else if (secLenses) {
      P("#sec-lenses rendered when lenses is absent");
    }

    var btn = document.querySelector('.modebar [data-mode="watch"]'), back = document.querySelector('.modebar [data-mode="read"]');
    if (!btn || !back) P("no Read / Watch switch");
    else {
      btn.click();
      if (!shown(watch)) P("Watch did not show the player");
      if (shown(read)) P("the article is still showing in Watch");
      if (!shown(document.getElementById("stage"))) P("the stage is hidden in Watch");
      // AC-2 & AC-3 in Watch mode: svg.map stepped focus (.has-focus, .edge-on) and .callout-pill
      var mapSvg = document.querySelector("#stage svg.map");
      var firstStep = payload.scenarios && payload.scenarios[0] && payload.scenarios[0].steps && payload.scenarios[0].steps[0];
      if (mapSvg && mapSvg.querySelectorAll("g.node.on").length) {
        if (!mapSvg.classList.contains("has-focus")) P("svg.map missing .has-focus on active step in Watch mode");
        if (mapSvg.querySelectorAll(".arrow").length && !mapSvg.querySelectorAll("path.edge.edge-on").length) {
          P("svg.map missing .edge-on on active edge in Watch mode");
        }
        out.facts.mapFocus = true;
      }
      if (firstStep && Array.isArray(firstStep.callouts) && firstStep.callouts.length) {
        var pills = mapSvg ? mapSvg.querySelectorAll(".callout-pill").length : 0;
        var capCos = document.querySelectorAll("#caption .step-callouts .step-callout").length;
        out.facts.mapCallouts = pills;
        if (pills !== firstStep.callouts.length) P("expected " + firstStep.callouts.length + " .callout-pill(s) on svg.map, got " + pills);
        if (capCos !== firstStep.callouts.length) P("expected " + firstStep.callouts.length + " .step-callout(s) in #caption, got " + capCos);
      }
      back.click();
      if (shown(watch)) P("Read did not hide the player");
      if (!shown(read)) P("Read did not show the article");
    }
    var go = document.querySelector(".ol-go");
    if (go) { go.click(); if (!shown(watch)) P("an outline link did not open the player"); if (back) back.click(); }
    var cardEls = document.querySelectorAll(".sys-card");
    out.facts.cards = cardEls.length;
    if (cardEls.length) {
      var marked = document.querySelector("svg.sysmap .has-card");
      if (!marked) P("no part on the map is marked as having a card");
      else {
        marked.dispatchEvent(new MouseEvent("click", { bubbles: true }));
        var card = document.getElementById("card-" + (marked.dataset.part || marked.dataset.group));
        if (!card || !card.open) P("clicking a part on the map did not open its card");
      }
      var hasPartCallout = false;
      (function walk(items) {
        (items || []).forEach(function (n) {
          if (n.about && n.callout) hasPartCallout = true;
          if (Array.isArray(n.items)) walk(n.items);
        });
      })((payload.system || {}).items);
      out.facts.partCardCallouts = document.querySelectorAll(".sys-card .sys-part-callout").length;
      if (hasPartCallout && !out.facts.partCardCallouts) P("sys-part.callout did not render as .sys-part-callout in part card");
      var deeper = document.querySelector(".sys-card a.btn");
      if (deeper && !/^\.\.\/[a-z0-9-]+\/index\.html$/.test(deeper.getAttribute("href"))) P("a card link to its own page is malformed");
      var hasOpen = false;
      (function walkOpen(items) {
        (items || []).forEach(function (n) {
          if (n.about && n.about.open) hasOpen = true;
          if (Array.isArray(n.items)) walkOpen(n.items);
        });
      })((payload.system || {}).items);
      if (hasOpen && !deeper) P("a card has no link to its own page");
    }
    if (payload.parent) {
      var crumb = document.querySelector(".crumb a");
      if (!crumb || crumb.getAttribute("href").indexOf("../" + payload.parent.page + "/index.html#card-") !== 0) P("the deeper page has no way back to its parent");
    }
    var watchBtn = document.querySelector(".sys-journey .btn");
    if (watchBtn) { watchBtn.click(); if (!shown(watch)) P("a journey Watch button did not open the player"); if (back) back.click(); }
  } catch (e) { P("probe threw: " + (e && e.message || e)); }
  document.documentElement.setAttribute("data-readable", JSON.stringify(out));
}, 2500);
