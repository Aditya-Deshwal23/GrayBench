// Switchyard — Traffic replay (exploration 2026-12-08). Data: window.Replay (shared/replay-core.js).
(function () {
  "use strict";
  const X = window.Replay;
  const $ = (id) => document.getElementById(id);
  const run = X.run;
  const D = run.duration_s;

  X.initTheme($("theme"));
  X.initKeys();
  $("crumb-run").textContent = run.run_id;

  // ---- facts -----------------------------------------------------------------------------------
  const date = new Date(run.date + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
  const facts = [
    ["Recorded", date],
    ["Machine", run.machine],
    ["Load", `${run.rate_per_s} requests/s for ${D} s, first ${run.warmup_s} s warm-up`],
    ["Routing", run.routing],
    ["Checks passed", `${run.checks_passed.passed} of ${run.checks_passed.of}`],
    ["Seed", String(run.seed)],
  ];
  $("facts").innerHTML = facts.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("");
  $("yard-source").textContent = `${X.fmt.int(run.sent)} requests, ${X.sources.requests}`;

  // ---- track geometry --------------------------------------------------------------------------
  const stage = $("stage");
  const canvas = $("yard");
  const nodes = {};
  function mkNode(key, cls, html) {
    const el = document.createElement("div");
    el.className = "node " + cls;
    el.innerHTML = html;
    stage.appendChild(el);
    nodes[key] = el;
    return el;
  }
  mkNode("lg", "lg", `<div class="box">Load generator</div><div class="sub">${run.rate_per_s} req/s</div>`);
  X.gateways.forEach((g, i) =>
    mkNode("g" + i, "gw", `<div class="box">Gateway ${g.id}</div><div class="sub" id="gwsub${i}"></div>`),
  );
  X.pods.forEach((p, i) =>
    mkNode("p" + i, "pod", `<div class="box">${p.name.slice(-5)} <span class="num" id="podcpu${i}"></span></div><div class="sub">${p.node}</div>`),
  );

  let geo = null;
  function layout() {
    const r = stage.getBoundingClientRect();
    const w = r.width;
    const h = r.height;
    const narrow = w < 560;
    const podX = w - (narrow ? 86 : 176);
    const lg = { x: narrow ? 44 : 70, y: h / 2 };
    const gws = X.gateways.map((_, i) => ({ x: w * (narrow ? 0.3 : 0.24), y: h * (i === 0 ? 0.3 : 0.7) }));
    const pods = X.pods.map((_, i) => ({ x: podX, y: h * (0.12 + (0.76 * i) / 4) }));
    const ladder = [w * (narrow ? 0.48 : 0.44), w * (narrow ? 0.56 : 0.52)];
    const paths = gws.map((g, gi) =>
      pods.map((p) => [
        { x: g.x + (narrow ? 34 : 52), y: g.y },
        { x: ladder[gi], y: g.y },
        { x: ladder[gi], y: p.y },
        { x: p.x - 8, y: p.y },
      ]),
    );
    geo = { w, h, lg, gws, pods, paths, ladder };
    place(nodes.lg, lg);
    gws.forEach((g, i) => place(nodes["g" + i], g));
    pods.forEach((p, i) => place(nodes["p" + i], p));
  }
  function place(el, p) {
    el.style.left = p.x + "px";
    el.style.top = p.y + "px";
  }
  function along(path, f) {
    let total = 0;
    const seg = [];
    for (let i = 1; i < path.length; i++) {
      const l = Math.hypot(path[i].x - path[i - 1].x, path[i].y - path[i - 1].y);
      seg.push(l);
      total += l;
    }
    let d = f * total;
    for (let i = 0; i < seg.length; i++) {
      if (d <= seg[i] || i === seg.length - 1) {
        const u = seg[i] ? Math.min(1, d / seg[i]) : 0;
        return { x: path[i].x + (path[i + 1].x - path[i].x) * u, y: path[i].y + (path[i + 1].y - path[i].y) * u };
      }
      d -= seg[i];
    }
    return path[path.length - 1];
  }
  function track(ctx, path) {
    ctx.beginPath();
    ctx.moveTo(path[0].x, path[0].y);
    for (let i = 1; i < path.length - 1; i++) ctx.arcTo(path[i].x, path[i].y, path[i + 1].x, path[i + 1].y, 12);
    ctx.lineTo(path[path.length - 1].x, path[path.length - 1].y);
    ctx.stroke();
  }

  // ---- drawing ---------------------------------------------------------------------------------
  let hits = [];
  function draw() {
    if (!geo) return;
    const { ctx, w, h } = X.fitCanvas(canvas);
    const t = X.state.t;
    ctx.clearRect(0, 0, w, h);
    const trackC = X.cssVar("--track");
    const classC = X.classes.map((_, i) => X.cssVar(`--class-${i}`));
    ctx.lineWidth = 2;
    ctx.strokeStyle = trackC;
    for (const g of geo.gws) {
      ctx.beginPath();
      ctx.moveTo(geo.lg.x + 56, geo.lg.y);
      ctx.lineTo(geo.lg.x + 76, geo.lg.y);
      ctx.lineTo(g.x - 56, g.y);
      ctx.stroke();
    }
    for (const row of geo.paths) for (const p of row) track(ctx, p);

    const sel = X.state.selected;
    if (sel >= 0) {
      const r = X.request(sel);
      if (r.podIndex >= 0) {
        ctx.strokeStyle = X.cssVar("--accent");
        ctx.lineWidth = 2;
        track(ctx, geo.paths[r.gatewayIndex][r.podIndex]);
      }
    }

    // answered in the last second: ticks under each pod label, fresh on the left
    const C = X.demo.recorded_run.requests.columns;
    for (const i of X.answered(t - 1, t)) {
      const done = (C.t_send_us[i] + C.latency_us[i]) / 1e6;
      const age = t - done;
      if (age < 0 || age > 1 || C.pod[i] < 0) continue;
      const p = geo.pods[C.pod[i]];
      const lane = p.x - 14 - geo.ladder[1] - 24;
      ctx.globalAlpha = 1 - age * 0.85;
      ctx.fillStyle = classC[C.class[i]];
      ctx.fillRect(p.x - 14 - age * lane, p.y + 5, 2, 8);
    }
    ctx.globalAlpha = 1;

    hits = [];
    const fl = X.inFlight(t);
    const perPod = new Array(X.pods.length).fill(0);
    const perGw = new Array(X.gateways.length).fill(0);
    for (const i of fl) {
      const gi = C.gateway[i];
      const pi = C.pod[i];
      perGw[gi]++;
      if (pi < 0) continue;
      perPod[pi]++;
      const pt = along(geo.paths[gi][pi], X.progress(i, t));
      ctx.fillStyle = classC[C.class[i]];
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 4, 0, Math.PI * 2);
      ctx.fill();
      hits.push({ i, x: pt.x, y: pt.y });
      if (i === sel) {
        ctx.strokeStyle = X.cssVar("--accent");
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(pt.x, pt.y, 8, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    perGw.forEach((n, i) => ($("gwsub" + i).textContent = `${n} in flight`));
    inFlightNow = { perPod, perGw };
  }
  let inFlightNow = { perPod: [], perGw: [] };

  canvas.addEventListener("click", (e) => {
    const r = canvas.getBoundingClientRect();
    const i = X.nearest(hits, e.clientX - r.left, e.clientY - r.top, 12);
    if (i >= 0) X.select(i);
  });

  // ---- transport --------------------------------------------------------------------------------
  const seekEl = $("seek");
  seekEl.max = String(D);
  const band = $("band");
  band.style.left = "0%";
  band.style.width = (run.warmup_s / D) * 100 + "%";
  band.insertAdjacentHTML("afterend", `<span class="band-l" style="left:4px">warm-up</span>`);
  seekEl.addEventListener("input", () => X.seek(Number(seekEl.value)));
  $("play").addEventListener("click", () => X.toggle());
  $("speeds").innerHTML = X.speeds
    .map((s) => `<button type="button" data-speed="${s}" aria-pressed="${s === X.state.speed}">${s}×</button>`)
    .join("");
  $("speeds").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) X.setSpeed(Number(b.dataset.speed));
  });

  // ---- latency strips ---------------------------------------------------------------------------
  const ps = X.perSecond.classes;
  const strips = X.classes.map((c, ci) => {
    const el = document.createElement("div");
    el.className = "strip";
    el.style.setProperty("--c", `var(--class-${ci})`);
    el.innerHTML = `<div class="who"><b>${c.name}</b><span>target ${c.slo_ms} ms</span></div>
      <svg role="img" aria-label="${c.name}: p99 and p50 latency per second over the run, with the ${c.slo_ms} ms target"></svg>
      <div class="now num"></div>`;
    $("strips").appendChild(el);
    const p99 = ps.p99_ms[c.name];
    const ymax = Math.max(c.slo_ms * 1.12, ...p99.filter((v) => v !== null)) * 1.04;
    return { el, svg: el.querySelector("svg"), now: el.querySelector(".now"), c, ci, ymax, hover: -1 };
  });
  function line(vals, w, h, ymax) {
    let d = "";
    let pen = false;
    vals.forEach((v, k) => {
      if (v === null) {
        pen = false;
        return;
      }
      const x = ((k + 0.5) / D) * w;
      const y = h - (v / ymax) * (h - 4) - 2;
      d += `${pen ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`;
      pen = true;
    });
    return d;
  }
  function drawStrips() {
    for (const s of strips) {
      const w = s.svg.getBoundingClientRect().width;
      const h = 52;
      const ySlo = h - (s.c.slo_ms / s.ymax) * (h - 4) - 2;
      s.w = w;
      s.svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
      s.svg.innerHTML = `<rect class="warm" x="0" y="0" width="${(run.warmup_s / D) * w}" height="${h}"/>
        <line class="slo" x1="0" x2="${w}" y1="${ySlo}" y2="${ySlo}"/>
        <text x="${w - 2}" y="${ySlo - 3}" text-anchor="end">${s.c.slo_ms}</text>
        <path class="p50" d="${line(ps.p50_ms[s.c.name], w, h, s.ymax)}"/>
        <path class="p99" d="${line(ps.p99_ms[s.c.name], w, h, s.ymax)}"/>
        <line class="hover-line" y1="0" y2="${h}" x1="-9" x2="-9"/>
        <line class="head-line" y1="0" y2="${h}"/>`;
    }
    moveHeads();
  }
  function moveHeads() {
    const x = (X.state.t / D) * 100;
    for (const s of strips) {
      const hl = s.svg.querySelector(".head-line");
      if (!hl) continue;
      const px = (X.state.t / D) * s.w;
      hl.setAttribute("x1", px);
      hl.setAttribute("x2", px);
    }
    return x;
  }
  function readouts() {
    const k = X.second(X.state.t);
    for (const s of strips) {
      const kk = s.hover >= 0 ? s.hover : k;
      const p99 = X.classP99(s.ci, kk);
      const p50 = X.classP50(s.ci, kk);
      const n = X.classN(s.ci, kk);
      const over = p99 !== null && p99 > s.c.slo_ms;
      s.now.innerHTML =
        p99 === null
          ? `<b>—</b><span>no requests</span><span>in second ${kk}</span>`
          : `<b class="${over ? "over" : ""}">${X.fmt.ms(p99)} ms</b><span>p50 ${X.fmt.ms(p50)} ms</span><span>${n} requests${s.hover >= 0 ? ", second " + kk : ""}</span>`;
    }
  }
  strips.forEach((s) => {
    const sec = (e) => {
      const r = s.svg.getBoundingClientRect();
      return Math.max(0, Math.min(D - 1, Math.floor(((e.clientX - r.left) / r.width) * D)));
    };
    s.svg.addEventListener("mousemove", (e) => {
      s.hover = sec(e);
      const hl = s.svg.querySelector(".hover-line");
      const px = ((s.hover + 0.5) / D) * s.w;
      hl.setAttribute("x1", px);
      hl.setAttribute("x2", px);
      readouts();
    });
    s.svg.addEventListener("mouseleave", () => {
      s.hover = -1;
      s.svg.querySelector(".hover-line").setAttribute("x1", -9);
      s.svg.querySelector(".hover-line").setAttribute("x2", -9);
      readouts();
    });
    s.svg.addEventListener("click", (e) => X.seek(sec(e)));
  });

  // ---- load table --------------------------------------------------------------------------------
  function loadTable() {
    const k = X.second(X.state.t);
    const row = (name, label, node, limit, inflight) => {
      const v = X.podCpu(name, k);
      const share = v === null ? 0 : Math.min(1, (v * 1000) / limit);
      return `<tr><td title="${node}">${label}</td>
        <td class="num bar" style="--share:${(share * 100).toFixed(1)}%">${X.fmt.millicores(v)}<span class="lim"> / ${limit}</span></td>
        <td class="num">${inflight}</td></tr>`;
    };
    let html = `<tr class="group"><td colspan="3">Service pods</td></tr>`;
    X.pods.forEach((p, i) => (html += row(p.name, p.name.replace(/^svc-[0-9a-f]+-/, "svc-…"), p.node, p.cpu_limit_m, inFlightNow.perPod[i] ?? 0)));
    html += `<tr class="group"><td colspan="3">Gateways and database</td></tr>`;
    X.gateways.forEach((g, i) => (html += row(g.pod, `Gateway ${g.id}`, g.node, g.cpu_limit_m, inFlightNow.perGw[i] ?? 0)));
    X.otherPods.forEach((o) => (html += row(o.name, "Postgres", o.node, o.cpu_limit_m, "—")));
    $("load").innerHTML = html;
    X.pods.forEach((p, i) => ($("podcpu" + i).textContent = `${X.fmt.millicores(X.podCpu(p.name, k))}m CPU`));
    $("load-note").textContent = `Second ${k} of ${D}. CPU is the pod's cgroup use over that second against its limit; in flight counts requests sent but not yet answered at the replay position. Postgres in-flight work is not recorded per request.`;
  }

  // ---- inspector ----------------------------------------------------------------------------------
  function inspector() {
    const i = X.state.selected;
    if (i < 0) {
      $("inspect").innerHTML = `<p>Click a dot on the map or pick a request below.</p>`;
      return;
    }
    const r = X.request(i);
    const ratio = r.latencyMs / r.sloMs;
    $("inspect").innerHTML = `
      <div class="verdict"><b class="num">${X.fmt.ms(r.latencyMs)} ms</b><span>${ratio <= 1 ? "within" : "over"} the ${r.className} target of ${r.sloMs} ms (${(ratio * 100).toFixed(ratio < 0.1 ? 1 : 0)} % of it)</span></div>
      <dl class="kv">
        <dt>Request</dt><dd class="num">${r.lid}</dd>
        <dt>Class</dt><dd><span class="cls" style="--c:var(--class-${r.classIndex})">${r.className}</span></dd>
        <dt>Sent at</dt><dd class="num">${X.fmt.s(r.sentS)} s into the run</dd>
        <dt>Answered at</dt><dd class="num">${r.doneS === null ? "—" : X.fmt.s(r.doneS) + " s"}</dd>
        <dt>Gateway</dt><dd>${r.gateway.id} <span style="color:var(--text-3)">(${X.fmt.shortPod(r.gateway.pod)})</span></dd>
        <dt>Pod</dt><dd>${r.pod ? `${r.pod.name} <span style="color:var(--text-3)">on ${r.pod.node}</span>` : "— (no pod echo)"}</dd>
        <dt>Status</dt><dd class="num">${r.status === 0 ? "no response" : "HTTP " + r.status}</dd>
        <dt>Source</dt><dd style="color:var(--text-3)">${X.sources.requests}, run ${run.run_id}</dd>
      </dl>`;
  }
  function recentList() {
    const ids = X.recent(X.state.t, 10);
    $("recent").innerHTML = ids
      .map((i) => {
        const r = X.request(i);
        return `<li><button type="button" data-i="${i}" ${i === X.state.selected ? 'aria-current="true"' : ""}>
          <span class="num">${X.fmt.s(r.sentS)} s</span><span class="cls" style="--c:var(--class-${r.classIndex})">${r.className}</span>
          <span class="num">${X.fmt.ms(r.latencyMs)} ms</span></button></li>`;
      })
      .join("");
  }
  $("recent").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (b) X.select(Number(b.dataset.i));
  });

  // ---- wiring -----------------------------------------------------------------------------------
  function clock() {
    $("clock").innerHTML = `${X.fmt.clock(X.state.t)}.${Math.floor((X.state.t % 1) * 10)} <span>/ ${X.fmt.clock(D)}</span>`;
    seekEl.value = X.state.t.toFixed(1);
    seekEl.setAttribute("aria-valuetext", `${X.state.t.toFixed(1)} seconds of ${D}`);
  }
  let quarter = -1;
  X.on((kind) => {
    if (kind === "frame") {
      draw();
      clock();
      moveHeads();
      const q = Math.floor(X.state.t * 4);
      if (q !== quarter) {
        quarter = q;
        recentList();
      }
    }
    if (kind === "second") {
      readouts();
      loadTable();
    }
    if (kind === "play") {
      $("play").textContent = X.state.playing ? "Pause" : "Play";
      $("announce").textContent = X.state.playing ? "Replay playing" : `Replay paused at ${X.state.t.toFixed(1)} seconds`;
    }
    if (kind === "speed") {
      document.querySelectorAll("#speeds button").forEach((b) => b.setAttribute("aria-pressed", String(Number(b.dataset.speed) === X.state.speed)));
    }
    if (kind === "select") {
      inspector();
      recentList();
      draw();
    }
    if (kind === "theme") {
      draw();
    }
  });
  function relayout() {
    layout();
    drawStrips();
    draw();
  }
  window.addEventListener("resize", relayout);
  document.fonts.ready.then(relayout);
  relayout();
  X.select(X.defaultSelection());
  X.seek(X.state.t);
})();
