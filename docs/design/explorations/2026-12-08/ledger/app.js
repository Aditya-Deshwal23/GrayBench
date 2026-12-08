// Ledger — Traffic replay (exploration 2026-12-08). Data: window.Replay (shared/replay-core.js).
(function () {
  "use strict";
  const X = window.Replay;
  const $ = (id) => document.getElementById(id);
  const run = X.run;
  const D = run.duration_s;
  const C = X.demo.recorded_run.requests.columns;

  X.initTheme($("theme"));
  X.initKeys();

  const date = new Date(run.date + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  $("where").textContent = `Recorded runs, ${run.run_id}`;
  $("standfirst").textContent =
    `On ${date} a load generator sent ${X.fmt.int(run.sent)} requests at ${run.rate_per_s} per second for ${D} seconds, ` +
    `through two gateways to five service pods, on a ${run.machine}. Envoy balanced the traffic on its own; no picker ` +
    `was in the path. The run passed ${run.checks_passed.passed} of its ${run.checks_passed.of} checks; the first ` +
    `${run.warmup_s} seconds are warm-up.`;

  // ---- figure 1: the fan -----------------------------------------------------------------------
  const stage = $("stage");
  const canvas = $("fan");
  const labels = {};
  function lab(key, cls, html) {
    const el = document.createElement("div");
    el.className = "lab " + cls;
    el.innerHTML = html;
    stage.appendChild(el);
    labels[key] = el;
  }
  X.gateways.forEach((g, i) => lab("g" + i, "gw", `Gateway ${g.id}<small id="gin${i}"></small>`));
  X.pods.forEach((p, i) => lab("p" + i, "pod", `${p.name.slice(-5)} <span class="n" id="pcpu${i}"></span><small>${p.node}</small>`));
  let geo = null;
  function layout() {
    const r = stage.getBoundingClientRect();
    const narrow = r.width < 560;
    const gx = narrow ? 52 : r.width * 0.14;
    const px = r.width - (narrow ? 104 : 168);
    const gws = X.gateways.map((_, i) => ({ x: gx, y: r.height * (i ? 0.66 : 0.34) }));
    const pods = X.pods.map((_, i) => ({ x: px, y: r.height * (0.12 + (0.76 * i) / 4) }));
    geo = { w: r.width, h: r.height, gws, pods, start: gx + (narrow ? 54 : 64), end: px - 12 };
    gws.forEach((g, i) => Object.assign(labels["g" + i].style, { left: g.x + "px", top: g.y + "px" }));
    pods.forEach((p, i) => Object.assign(labels["p" + i].style, { left: p.x + "px", top: p.y + "px" }));
  }
  function seg(gi, pi) {
    return { a: { x: geo.start, y: geo.gws[gi].y }, b: { x: geo.end, y: geo.pods[pi].y } };
  }
  let hits = [];
  let flight = { perPod: [], perGw: [] };
  function draw() {
    if (!geo) return;
    const { ctx, w, h } = X.fitCanvas(canvas);
    const t = X.state.t;
    ctx.clearRect(0, 0, w, h);
    const rule = X.cssVar("--rule");
    const cls = X.classes.map((_, i) => X.cssVar(`--class-${i}`));
    ctx.lineWidth = 1;
    ctx.strokeStyle = rule;
    for (let gi = 0; gi < geo.gws.length; gi++)
      for (let pi = 0; pi < geo.pods.length; pi++) {
        const s = seg(gi, pi);
        ctx.beginPath();
        ctx.moveTo(s.a.x, s.a.y);
        ctx.bezierCurveTo((s.a.x + s.b.x) / 2, s.a.y, (s.a.x + s.b.x) / 2, s.b.y, s.b.x, s.b.y);
        ctx.stroke();
      }
    const sel = X.state.selected;
    if (sel >= 0 && C.pod[sel] >= 0) {
      const s = seg(C.gateway[sel], C.pod[sel]);
      ctx.strokeStyle = X.cssVar("--accent");
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(s.a.x, s.a.y);
      ctx.bezierCurveTo((s.a.x + s.b.x) / 2, s.a.y, (s.a.x + s.b.x) / 2, s.b.y, s.b.x, s.b.y);
      ctx.stroke();
    }
    for (const i of X.answered(t - 1, t)) {
      if (C.pod[i] < 0) continue;
      const age = t - (C.t_send_us[i] + C.latency_us[i]) / 1e6;
      const p = geo.pods[C.pod[i]];
      ctx.globalAlpha = 1 - age * 0.8;
      ctx.fillStyle = cls[C.class[i]];
      ctx.fillRect(p.x - 10 - age * 54, p.y - 9, 1.5, 6);
    }
    ctx.globalAlpha = 1;
    hits = [];
    const perPod = new Array(X.pods.length).fill(0);
    const perGw = new Array(X.gateways.length).fill(0);
    for (const i of X.inFlight(t)) {
      perGw[C.gateway[i]]++;
      if (C.pod[i] < 0) continue;
      perPod[C.pod[i]]++;
      const s = seg(C.gateway[i], C.pod[i]);
      const u = X.progress(i, t);
      // point on the cubic used for the line
      const mx = (s.a.x + s.b.x) / 2;
      const x = (1 - u) ** 3 * s.a.x + 3 * (1 - u) ** 2 * u * mx + 3 * (1 - u) * u * u * mx + u ** 3 * s.b.x;
      const y = (1 - u) ** 3 * s.a.y + 3 * (1 - u) ** 2 * u * s.a.y + 3 * (1 - u) * u * u * s.b.y + u ** 3 * s.b.y;
      ctx.fillStyle = cls[C.class[i]];
      ctx.beginPath();
      ctx.arc(x, y, 4.5, 0, Math.PI * 2);
      ctx.fill();
      if (i === sel) {
        ctx.strokeStyle = X.cssVar("--accent");
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.arc(x, y, 9, 0, Math.PI * 2);
        ctx.stroke();
      }
      hits.push({ i, x, y });
    }
    perGw.forEach((n, i) => ($("gin" + i).textContent = `${n} in flight`));
    flight = { perPod, perGw };
  }
  canvas.addEventListener("click", (e) => {
    const r = canvas.getBoundingClientRect();
    const i = X.nearest(hits, e.clientX - r.left, e.clientY - r.top, 12);
    if (i >= 0) X.select(i);
  });

  // ---- ruler and controls -------------------------------------------------------------------------
  const seek = $("seek");
  seek.max = String(D);
  seek.addEventListener("input", () => X.seek(Number(seek.value)));
  $("play").addEventListener("click", () => X.toggle());
  $("speeds").insertAdjacentHTML(
    "beforeend",
    X.speeds.map((s) => `<button type="button" data-speed="${s}" aria-pressed="${s === X.state.speed}">${s}×</button>`).join(""),
  );
  $("speeds").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) X.setSpeed(Number(b.dataset.speed));
  });
  function scale() {
    const svg = $("scale");
    const w = svg.getBoundingClientRect().width;
    let html = `<rect x="0" y="0" width="${(run.warmup_s / D) * w}" height="6"/>`;
    for (let s = 0; s <= D; s += 10) {
      const x = (s / D) * w;
      const major = s % 60 === 0;
      html += `<line x1="${x}" x2="${x}" y1="0" y2="${major ? 7 : 4}"/>`;
      if (major) html += `<text x="${x}" y="19" text-anchor="${s === 0 ? "start" : s === D ? "end" : "middle"}">${X.fmt.clock(s)}</text>`;
    }
    svg.innerHTML = html;
  }

  // ---- figure 2: small multiples ------------------------------------------------------------------
  const ps = X.perSecond.classes;
  const H = 96;
  const multiples = X.classes.map((c, ci) => {
    const el = document.createElement("div");
    el.className = "multiple";
    el.style.setProperty("--c", `var(--class-${ci})`);
    el.innerHTML = `<h3><span class="key">${c.name}</span><span class="v">target ${c.slo_ms} ms</span></h3>
      <svg role="img" aria-label="${c.name}: p99 and p50 latency per second against the ${c.slo_ms} ms target"></svg>
      <p class="read"></p>`;
    $("multiples").appendChild(el);
    const vals = ps.p99_ms[c.name].filter((v) => v !== null);
    const ymax = Math.max(c.slo_ms * 1.15, ...vals) * 1.05;
    return { el, svg: el.querySelector("svg"), v: el.querySelector(".read"), c, ci, ymax, hover: -1, w: 0 };
  });
  const L = 34;
  function path(vals, w, ymax) {
    let d = "";
    let pen = false;
    vals.forEach((v, k) => {
      if (v === null) return void (pen = false);
      const x = L + ((k + 0.5) / D) * (w - L);
      const y = H - 14 - (v / ymax) * (H - 20);
      d += `${pen ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`;
      pen = true;
    });
    return d;
  }
  function drawMultiples() {
    for (const m of multiples) {
      const w = m.svg.getBoundingClientRect().width;
      m.w = w;
      const y0 = H - 14;
      const ys = y0 - (m.c.slo_ms / m.ymax) * (H - 20);
      m.svg.setAttribute("viewBox", `0 0 ${w} ${H}`);
      m.svg.innerHTML = `<rect class="warm" x="${L}" y="0" width="${(run.warmup_s / D) * (w - L)}" height="${y0}"/>
        <line class="axis" x1="${L}" x2="${w}" y1="${y0}" y2="${y0}"/>
        <line class="slo" x1="${L}" x2="${w}" y1="${ys}" y2="${ys}"/>
        <text x="${L - 6}" y="${ys + 4}" text-anchor="end">${m.c.slo_ms}</text>
        <text x="${L - 6}" y="${y0 + 4}" text-anchor="end">0</text>
        ${[0, 60, 120, 180, 240].map((s) => `<text x="${L + (s / D) * (w - L)}" y="${H - 1}" text-anchor="${s === 0 ? "start" : s === D ? "end" : "middle"}">${s} s</text>`).join("")}
        <path class="p50" d="${path(ps.p50_ms[m.c.name], w, m.ymax)}"/>
        <path class="p99" d="${path(ps.p99_ms[m.c.name], w, m.ymax)}"/>
        <line class="hover" x1="-9" x2="-9" y1="0" y2="${y0}"/>
        <line class="head" y1="0" y2="${y0}"/>`;
      const sec = (e) => {
        const r = m.svg.getBoundingClientRect();
        return Math.max(0, Math.min(D - 1, Math.floor(((e.clientX - r.left - L) / (r.width - L)) * D)));
      };
      m.svg.onmousemove = (e) => {
        m.hover = sec(e);
        const x = L + ((m.hover + 0.5) / D) * (w - L);
        m.svg.querySelector(".hover").setAttribute("x1", x);
        m.svg.querySelector(".hover").setAttribute("x2", x);
        readouts();
      };
      m.svg.onmouseleave = () => {
        m.hover = -1;
        m.svg.querySelector(".hover").setAttribute("x1", -9);
        m.svg.querySelector(".hover").setAttribute("x2", -9);
        readouts();
      };
      m.svg.onclick = (e) => X.seek(sec(e));
    }
    heads();
  }
  function heads() {
    for (const m of multiples) {
      const hl = m.svg.querySelector(".head");
      if (!hl) continue;
      const x = L + (X.state.t / D) * (m.w - L);
      hl.setAttribute("x1", x);
      hl.setAttribute("x2", x);
    }
    const c = $("cpu").querySelector(".head");
    if (c) {
      const x = L + (X.state.t / D) * (cpuW - L);
      c.setAttribute("x1", x);
      c.setAttribute("x2", x);
    }
  }
  function readouts() {
    const k = X.second(X.state.t);
    for (const m of multiples) {
      const kk = m.hover >= 0 ? m.hover : k;
      const p99 = X.classP99(m.ci, kk);
      m.v.innerHTML =
        p99 === null
          ? `Second ${kk}: no ${m.c.name} requests.`
          : `Second ${kk}: p99 <span class="n">${X.fmt.ms(p99)}</span> ms, p50 <span class="n">${X.fmt.ms(X.classP50(m.ci, kk))}</span> ms, ${X.classN(m.ci, kk)} requests${m.hover >= 0 ? " (pointer)" : ""}.`;
    }
  }

  // ---- figure 3: CPU per pod ------------------------------------------------------------------------
  let cpuW = 0;
  function drawCpu() {
    const svg = $("cpu");
    const w = svg.getBoundingClientRect().width;
    cpuW = w;
    const h = 150;
    const y0 = h - 16;
    const limit = X.pods[0].cpu_limit_m;
    const ymax = limit * 1.1;
    const y = (m) => y0 - (m / ymax) * (y0 - 6);
    const sel = X.state.selected >= 0 ? C.pod[X.state.selected] : -1;
    let html = `<line class="axis" x1="${L}" x2="${w}" y1="${y0}" y2="${y0}"/>
      <line class="limit" x1="${L}" x2="${w}" y1="${y(limit)}" y2="${y(limit)}"/>
      <text x="${L - 6}" y="${y(limit) + 4}" text-anchor="end">${limit}</text>
      <text x="${L - 6}" y="${y0 + 4}" text-anchor="end">0</text>
      <text x="${w}" y="${y(limit) - 5}" text-anchor="end">limit per pod, millicores</text>`;
    X.pods.forEach((p, pi) => {
      let d = "";
      X.perSecond.pod_cpu_cores[p.name].forEach((v, k) => {
        if (v === null) return;
        d += `${d ? "L" : "M"}${(L + ((k + 0.5) / D) * (w - L)).toFixed(1)},${y(v * 1000).toFixed(1)}`;
      });
      html += `<path class="podline${pi === sel ? " on" : ""}" d="${d}"><title>${p.name}</title></path>`;
    });
    html += `<line class="head" y1="0" y2="${y0}"/>`;
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.innerHTML = html;
    heads();
  }
  function podTable() {
    const k = X.second(X.state.t);
    const row = (label, node, name, limit, fl) =>
      `<tr><td>${label}</td><td class="hide-s">${node}</td><td class="r n">${X.fmt.millicores(X.podCpu(name, k))} m</td><td class="r n">${limit}</td><td class="r n">${fl}</td></tr>`;
    let html = "";
    X.pods.forEach((p, i) => (html += row(p.name.replace(/^svc-[0-9a-f]+-/, "svc-…"), p.node, p.name, p.cpu_limit_m, flight.perPod[i] ?? 0)));
    X.gateways.forEach((g, i) => (html += row(`Gateway ${g.id}`, g.node, g.pod, g.cpu_limit_m, flight.perGw[i] ?? 0)));
    X.otherPods.forEach((o) => (html += row("Postgres", o.node, o.name, o.cpu_limit_m, "—")));
    $("pods").innerHTML = html;
    X.pods.forEach((p, i) => ($("pcpu" + i).textContent = `${X.fmt.millicores(X.podCpu(p.name, k))} m`));
    $("cap3").innerHTML = `<b>Figure 3.</b> CPU used by each service pod per second, in millicores, against its ${X.pods[0].cpu_limit_m} m limit; the highlighted line is the pod of the selected request. The table reads second <span class="n">${k}</span>. In flight counts requests sent and not yet answered at the replay position; Postgres work is not recorded per request.`;
  }

  // ---- margin -------------------------------------------------------------------------------------
  function inspector() {
    const i = X.state.selected;
    if (i < 0) return void ($("inspect").innerHTML = "<p>Select a dot in Figure 1.</p>");
    const r = X.request(i);
    const pct = (r.latencyMs / r.sloMs) * 100;
    $("inspect").innerHTML = `<p class="big n">${X.fmt.ms(r.latencyMs)} ms</p>
      <p>${pct <= 100 ? "Within" : "Over"} the <span class="key dot" style="--c:var(--class-${r.classIndex})">${r.className}</span> target of ${r.sloMs} ms, at ${pct.toFixed(pct < 10 ? 1 : 0)} % of it.</p>
      <dl>
        <dt>Request</dt><dd class="n">${r.lid}</dd>
        <dt>Sent</dt><dd><span class="n">${X.fmt.s(r.sentS)}</span> s into the run</dd>
        <dt>Gateway</dt><dd>${r.gateway.id}</dd>
        <dt>Pod</dt><dd>${r.pod ? `${r.pod.name}, on ${r.pod.node}` : "no pod echo"}</dd>
        <dt>Status</dt><dd>${r.status === 0 ? "no response" : "HTTP " + r.status}</dd>
      </dl>`;
  }
  function recentList() {
    $("recent").innerHTML = X.recent(X.state.t, 8)
      .map((i) => {
        const r = X.request(i);
        return `<li><button type="button" data-i="${i}" ${i === X.state.selected ? 'aria-current="true"' : ""}><span class="n">${X.fmt.s(r.sentS)} s</span><span class="key dot" style="--c:var(--class-${r.classIndex})">${r.className}</span><span class="n">${X.fmt.ms(r.latencyMs)} ms</span></button></li>`;
      })
      .join("");
  }
  $("recent").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) X.select(Number(b.dataset.i));
  });
  const gen = X.demo.manifest.generated_by;
  $("sources").innerHTML = `<p>Requests: the load generator's own log of run <span class="n">${run.run_id}</span>.</p>
    <p>CPU: the pods' cgroup counters, sampled every second.</p>
    <p>Archive SHA-256 <span class="n">${X.sources.archiveSha.slice(0, 12)}…</span>; extracted by the demo-data tool at commit <span class="n">${gen.script_commit.slice(0, 7)}</span>.</p>`;

  // ---- wiring ----------------------------------------------------------------------------------------
  function clock() {
    $("clock").textContent = `${X.fmt.clock(X.state.t)}.${Math.floor((X.state.t % 1) * 10)} of ${X.fmt.clock(D)}`;
    seek.value = X.state.t.toFixed(1);
    seek.setAttribute("aria-valuetext", `${X.state.t.toFixed(1)} seconds of ${D}`);
  }
  let quarter = -1;
  X.on((kind) => {
    if (kind === "frame") {
      draw();
      clock();
      heads();
      const q = Math.floor(X.state.t * 4);
      if (q !== quarter) {
        quarter = q;
        recentList();
      }
    } else if (kind === "second") {
      readouts();
      podTable();
    } else if (kind === "play") {
      $("play").textContent = X.state.playing ? "Pause" : "Play";
      $("announce").textContent = X.state.playing ? "Replay playing" : `Replay paused at ${X.state.t.toFixed(1)} seconds`;
    } else if (kind === "speed") {
      document.querySelectorAll("#speeds button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.speed) === X.state.speed)));
    } else if (kind === "select") {
      inspector();
      recentList();
      drawCpu();
      draw();
    } else if (kind === "theme") draw();
  });
  function relayout() {
    layout();
    scale();
    drawMultiples();
    drawCpu();
    draw();
  }
  window.addEventListener("resize", relayout);
  document.fonts.ready.then(relayout);
  relayout();
  X.select(X.defaultSelection());
  X.seek(X.state.t);
})();
