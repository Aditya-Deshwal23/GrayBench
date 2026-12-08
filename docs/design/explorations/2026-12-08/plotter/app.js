// Plotter — Traffic replay (exploration 2026-12-08). Data: window.Replay (shared/replay-core.js).
(function () {
  "use strict";
  const X = window.Replay;
  const $ = (id) => document.getElementById(id);
  const run = X.run;
  const D = run.duration_s;
  const C = X.demo.recorded_run.requests.columns;

  X.initTheme($("theme"));
  X.initKeys();

  const date = new Date(run.date + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  $("runid").textContent = run.run_id;
  $("runfacts").textContent = `${date}. ${run.machine}. ${run.rate_per_s} requests/s for ${D} s (${run.warmup_s} s warm-up), seed ${run.seed}. ${run.checks_passed.passed} of ${run.checks_passed.of} checks passed.`;
  $("bay-src").textContent = `${X.fmt.int(run.sent)} requests, loadgen log`;

  // ---- readouts -----------------------------------------------------------------------------------
  const readouts = X.classes.map((c, ci) => {
    const el = document.createElement("div");
    el.className = "readout";
    el.style.setProperty("--c", `var(--class-${ci})`);
    el.innerHTML = `<div class="name">${c.name} p99<span>target ${c.slo_ms} ms</span></div><div class="val"></div><div class="sub"></div>`;
    $("readouts").appendChild(el);
    return { val: el.querySelector(".val"), sub: el.querySelector(".sub"), c, ci };
  });
  function readoutUpdate() {
    const k = X.second(X.state.t);
    for (const r of readouts) {
      const p99 = X.classP99(r.ci, k);
      r.val.className = "val" + (p99 !== null && p99 > r.c.slo_ms ? " over" : "");
      r.val.innerHTML = p99 === null ? "—" : `${X.fmt.ms(p99)}<small>ms</small>`;
      r.sub.textContent = p99 === null ? `no requests in second ${k}` : `p50 ${X.fmt.ms(X.classP50(r.ci, k))} ms, ${X.classN(r.ci, k)} requests, second ${k}`;
    }
  }

  // ---- patch bay ----------------------------------------------------------------------------------
  const bay = $("bay");
  const canvas = $("bay-c");
  const jacks = [];
  function jack(cls, html) {
    const el = document.createElement("div");
    el.className = "jack " + cls;
    el.innerHTML = html;
    bay.appendChild(el);
    jacks.push(el);
    return el;
  }
  const gwJ = X.gateways.map((g, i) => jack("left", `<b>Gateway ${g.id}</b><span class="mono" id="gwfl${i}"></span>`));
  const podJ = X.pods.map((p, i) => jack("right", `<b>${p.name.slice(-5)}</b><span class="mono" id="podv${i}"></span>`));
  let geo = null;
  function layout() {
    const r = bay.getBoundingClientRect();
    const narrow = r.width < 560;
    const gx = narrow ? 92 : r.width * 0.2;
    const px = r.width - (narrow ? 104 : r.width * 0.2);
    geo = {
      w: r.width,
      h: r.height,
      gws: X.gateways.map((_, i) => ({ x: gx, y: r.height * (i ? 0.7 : 0.3) })),
      pods: X.pods.map((_, i) => ({ x: px, y: r.height * (0.12 + (0.76 * i) / 4) })),
    };
    geo.gws.forEach((g, i) => Object.assign(gwJ[i].style, { left: g.x + "px", top: g.y + "px" }));
    geo.pods.forEach((p, i) => Object.assign(podJ[i].style, { left: p.x + "px", top: p.y + "px" }));
  }
  // a cable sags below the straight line between its jacks (quadratic curve)
  function cable(gi, pi) {
    const a = geo.gws[gi];
    const b = geo.pods[pi];
    return { a, b, c: { x: (a.x + b.x) / 2, y: Math.max(a.y, b.y) + 26 + 10 * pi } };
  }
  const at = (k, u) => ({
    x: (1 - u) ** 2 * k.a.x + 2 * (1 - u) * u * k.c.x + u * u * k.b.x,
    y: (1 - u) ** 2 * k.a.y + 2 * (1 - u) * u * k.c.y + u * u * k.b.y,
  });
  let hits = [];
  function draw() {
    if (!geo) return;
    const { ctx, w, h } = X.fitCanvas(canvas);
    const t = X.state.t;
    ctx.clearRect(0, 0, w, h);
    const sel = X.state.selected;
    const cls = X.classes.map((_, i) => X.cssVar(`--class-${i}`));
    ctx.lineCap = "round";
    for (let gi = 0; gi < geo.gws.length; gi++)
      for (let pi = 0; pi < geo.pods.length; pi++) {
        const k = cable(gi, pi);
        const on = sel >= 0 && C.gateway[sel] === gi && C.pod[sel] === pi;
        ctx.strokeStyle = on ? X.cssVar("--accent") : X.cssVar("--cable");
        ctx.lineWidth = on ? 4 : 3;
        ctx.beginPath();
        ctx.moveTo(k.a.x, k.a.y);
        ctx.quadraticCurveTo(k.c.x, k.c.y, k.b.x, k.b.y);
        ctx.stroke();
      }
    const frame = X.cssVar("--frame");
    for (const p of [...geo.gws, ...geo.pods]) {
      ctx.fillStyle = X.cssVar("--surface");
      ctx.strokeStyle = frame;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(p.x, p.y, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = frame;
      ctx.beginPath();
      ctx.arc(p.x, p.y, 3, 0, Math.PI * 2);
      ctx.fill();
    }
    hits = [];
    const perGw = new Array(X.gateways.length).fill(0);
    for (const i of X.inFlight(t)) {
      perGw[C.gateway[i]]++;
      if (C.pod[i] < 0) continue;
      const p = at(cable(C.gateway[i], C.pod[i]), X.progress(i, t));
      ctx.fillStyle = cls[C.class[i]];
      ctx.fillRect(p.x - 5, p.y - 5, 10, 10);
      if (i === sel) {
        ctx.strokeStyle = X.cssVar("--text-1");
        ctx.lineWidth = 2;
        ctx.strokeRect(p.x - 9, p.y - 9, 18, 18);
      }
      hits.push({ i, x: p.x, y: p.y });
    }
    perGw.forEach((n, i) => ($("gwfl" + i).textContent = `${n} in flight`));
    const ans = new Array(X.pods.length).fill(0);
    for (const i of X.answered(t - 1, t)) if (C.pod[i] >= 0) ans[C.pod[i]]++;
    const k = X.second(t);
    X.pods.forEach((p, i) => ($("podv" + i).textContent = `${X.fmt.millicores(X.podCpu(p.name, k))}m CPU${geo.w < 560 ? "" : ","} ${ans[i]} answered`));
  }
  canvas.addEventListener("click", (e) => {
    const r = canvas.getBoundingClientRect();
    const i = X.nearest(hits, e.clientX - r.left, e.clientY - r.top, 14);
    if (i >= 0) X.select(i);
  });

  // ---- probe ---------------------------------------------------------------------------------------
  function probe() {
    const i = X.state.selected;
    if (i < 0) return void ($("probe").innerHTML = `<p class="verdict">Click a square in the patch bay.</p>`);
    const r = X.request(i);
    const pct = (r.latencyMs / r.sloMs) * 100;
    $("probe").innerHTML = `<div class="big">${X.fmt.ms(r.latencyMs)}<small> ms</small></div>
      <div class="verdict">${pct <= 100 ? "Within" : "Over"} the ${r.className} target of ${r.sloMs} ms: ${pct.toFixed(pct < 10 ? 1 : 0)} % of it.</div>
      <dl>
        <dt>Request</dt><dd class="mono">${r.lid}</dd>
        <dt>Class</dt><dd><span class="swatch" style="--c:var(--class-${r.classIndex})"></span>${r.className}</dd>
        <dt>Sent</dt><dd class="mono">${X.fmt.s(r.sentS)} s</dd>
        <dt>Answered</dt><dd class="mono">${r.doneS === null ? "—" : X.fmt.s(r.doneS) + " s"}</dd>
        <dt>Gateway</dt><dd>${r.gateway.id}, ${r.gateway.node}</dd>
        <dt>Pod</dt><dd>${r.pod ? `${r.pod.name}, ${r.pod.node}` : "no pod echo"}</dd>
        <dt>Status</dt><dd class="mono">${r.status === 0 ? "no response" : "HTTP " + r.status}</dd>
        <dt>Source</dt><dd>loadgen log of ${run.run_id}</dd>
      </dl>`;
  }
  $("prev").addEventListener("click", () => X.select(Math.max(0, X.state.selected - 1)));
  $("next").addEventListener("click", () => X.select(Math.min(X.n - 1, X.state.selected + 1)));

  // ---- transport ------------------------------------------------------------------------------------
  const seek = $("seek");
  seek.max = String(D);
  seek.addEventListener("input", () => X.seek(Number(seek.value)));
  $("play").addEventListener("click", () => X.toggle());
  $("speed").innerHTML = X.speeds.map((s) => `<option value="${s}" ${s === X.state.speed ? "selected" : ""}>${s}×</option>`).join("");
  $("speed").addEventListener("change", (e) => X.setSpeed(Number(e.target.value)));

  // ---- recorder: class rows (p99 ÷ target) and pod rows (CPU ÷ limit) -------------------------------------
  const rows = [
    ...X.classes.map((c, ci) => ({ kind: "class", label: c.name, ci, ref: c.slo_ms, v: (k) => X.classP99(ci, k) })),
    { kind: "sep", label: "CPU of limit" },
    ...X.pods.map((p) => ({ kind: "pod", label: p.name.replace(/^svc-[0-9a-f]+-/, "svc-…"), ref: p.cpu_limit_m, v: (k) => (X.podCpu(p.name, k) === null ? null : X.podCpu(p.name, k) * 1000) })),
  ];
  $("rows-l").innerHTML = rows
    .map((r) => (r.kind === "sep" ? `<div class="sep">${r.label}</div>` : `<div>${r.kind === "class" ? `<span class="swatch" style="--c:var(--class-${r.ci})"></span>${r.label} p99` : r.label}</div>`))
    .join("");
  function hex(c) {
    const m = c.trim().replace("#", "");
    return [0, 2, 4].map((i) => parseInt(m.slice(i, i + 2), 16));
  }
  function mix(a, b, u) {
    return `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * u)).join(",")})`;
  }
  const RH = 18;
  let stripW = 0;
  function drawStrip() {
    const cv = $("strip");
    cv.style.height = rows.length * RH + "px";
    const { ctx, w } = X.fitCanvas(cv);
    stripW = w;
    const lo = hex(X.cssVar("--surface-2"));
    const hi = hex(X.cssVar("--accent"));
    const over = X.cssVar("--critical");
    $("ramp").style.background = `linear-gradient(to right, ${mix(lo, hi, 0)}, ${mix(lo, hi, 1)})`;
    const cw = w / D;
    rows.forEach((r, ri) => {
      if (r.kind === "sep") return;
      for (let k = 0; k < D; k++) {
        const v = r.v(k);
        if (v === null) continue;
        const u = v / r.ref;
        ctx.fillStyle = u > 1 ? over : mix(lo, hi, Math.sqrt(u));
        ctx.fillRect(k * cw, ri * RH + 2, Math.ceil(cw), RH - 4);
      }
    });
    ctx.strokeStyle = X.cssVar("--border-control");
    ctx.setLineDash([3, 3]);
    ctx.lineWidth = 1;
    ctx.strokeRect(0.5, 0.5, (run.warmup_s / D) * w, rows.length * RH - 1);
    ctx.setLineDash([]);
    const x = (X.state.t / D) * w;
    ctx.fillStyle = X.cssVar("--signal");
    ctx.fillRect(x - 1.5, 0, 3, rows.length * RH);
    ctx.fillStyle = X.cssVar("--frame");
    ctx.fillRect(x - 0.5, 0, 1, rows.length * RH);
  }
  function rightValues() {
    const k = X.second(X.state.t);
    $("rows-r").innerHTML = rows
      .map((r) => {
        if (r.kind === "sep") return `<div class="sep">second ${k}</div>`;
        const v = r.v(k);
        if (v === null) return `<div>—</div>`;
        const pct = (v / r.ref) * 100;
        return `<div class="${pct > 100 ? "over" : ""}">${pct.toFixed(0)} %</div>`;
      })
      .join("");
  }
  const stripEl = $("strip");
  function cellAt(e) {
    const r = stripEl.getBoundingClientRect();
    const k = Math.max(0, Math.min(D - 1, Math.floor(((e.clientX - r.left) / r.width) * D)));
    const ri = Math.max(0, Math.min(rows.length - 1, Math.floor((e.clientY - r.top) / RH)));
    return { k, row: rows[ri] };
  }
  stripEl.addEventListener("mousemove", (e) => {
    const { k, row } = cellAt(e);
    if (row.kind === "sep") return void ($("hover").textContent = "");
    const v = row.v(k);
    $("hover").textContent =
      v === null
        ? `${row.label}, second ${k}: no data`
        : row.kind === "class"
          ? `${row.label} p99, second ${k}: ${X.fmt.ms(v)} ms of ${row.ref} ms`
          : `${row.label}, second ${k}: ${Math.round(v)}m of ${row.ref}m CPU`;
  });
  stripEl.addEventListener("mouseleave", () => ($("hover").textContent = ""));
  stripEl.addEventListener("click", (e) => X.seek(cellAt(e).k));

  // ---- wiring ------------------------------------------------------------------------------------------
  function clock() {
    $("clock").textContent = `${X.fmt.clock(X.state.t)}.${Math.floor((X.state.t % 1) * 10)}`;
    seek.value = X.state.t.toFixed(1);
    seek.setAttribute("aria-valuetext", `${X.state.t.toFixed(1)} seconds of ${D}`);
  }
  X.on((kind) => {
    if (kind === "frame") {
      draw();
      clock();
      drawStrip();
    } else if (kind === "second") {
      readoutUpdate();
      rightValues();
    } else if (kind === "play") {
      $("play").textContent = X.state.playing ? "Pause" : "Play";
      $("play").setAttribute("aria-pressed", String(X.state.playing));
      $("announce").textContent = X.state.playing ? "Replay playing" : `Replay paused at ${X.state.t.toFixed(1)} seconds`;
    } else if (kind === "speed") {
      $("speed").value = String(X.state.speed);
    } else if (kind === "select") {
      probe();
      draw();
    } else if (kind === "theme") {
      draw();
      drawStrip();
    }
  });
  function relayout() {
    layout();
    draw();
    drawStrip();
  }
  window.addEventListener("resize", relayout);
  document.fonts.ready.then(relayout);
  relayout();
  X.select(X.defaultSelection());
  X.seek(X.state.t);
})();
