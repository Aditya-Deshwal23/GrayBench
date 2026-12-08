// Shared replay core for the stage-1 design explorations (task C3, D-056). Not production code.
// Reads only window.GRAYBENCH_DEMO (data/demo-data.js, generated from console/demo-data/v1 by
// tools/console/demo_data.py bundle). Every value shown comes from that file; nothing is invented,
// sampled or interpolated. Each direction draws its own screen on top of this core.
(function () {
  "use strict";
  const DEMO = window.GRAYBENCH_DEMO;
  const R = DEMO.recorded_run;
  const C = R.requests.columns;
  const N = C.t_send_us.length;
  const US = 1e6;

  let maxLatency = 0;
  for (let i = 0; i < N; i++) if (C.latency_us[i] > maxLatency) maxLatency = C.latency_us[i];

  // First index with t_send_us >= x (requests are ordered by send time).
  function lowerBound(x) {
    let lo = 0;
    let hi = N;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (C.t_send_us[mid] < x) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  }

  const params = new URLSearchParams(location.search);
  const listeners = [];
  const state = {
    t: 0,
    playing: false,
    speed: 1,
    selected: -1,
  };

  function clamp(v, lo, hi) {
    return Number.isFinite(v) ? Math.min(hi, Math.max(lo, v)) : lo;
  }

  function emit(kind) {
    for (const fn of listeners) fn(kind, state);
  }

  // Requests in flight at time t (seconds): sent at or before t and not yet answered.
  function inFlight(t) {
    const tu = t * US;
    const out = [];
    const start = lowerBound(tu - maxLatency);
    const end = lowerBound(tu + 1);
    for (let i = start; i < end; i++) {
      const done = C.t_send_us[i] + C.latency_us[i];
      if (C.latency_us[i] >= 0 && done > tu) out.push(i);
    }
    return out;
  }

  // Requests answered in (a, b] seconds.
  function answered(a, b) {
    const out = [];
    const start = lowerBound(a * US - maxLatency);
    const end = lowerBound(b * US + 1);
    for (let i = start; i < end; i++) {
      if (C.latency_us[i] < 0) continue;
      const done = C.t_send_us[i] + C.latency_us[i];
      if (done > a * US && done <= b * US) out.push(i);
    }
    return out;
  }

  // The k most recently sent requests at or before t, newest first.
  function recent(t, k) {
    const end = lowerBound(t * US + 1);
    const out = [];
    for (let i = end - 1; i >= 0 && out.length < k; i--) out.push(i);
    return out;
  }

  function request(i) {
    const cls = R.classes[C.class[i]];
    const pod = C.pod[i] >= 0 ? R.pods[C.pod[i]] : null;
    const gw = R.gateways[C.gateway[i]];
    const latencyMs = C.latency_us[i] >= 0 ? C.latency_us[i] / 1000 : null;
    return {
      index: i,
      lid: C.lid[i],
      classIndex: C.class[i],
      className: cls.name,
      sloMs: cls.slo_ms,
      gatewayIndex: C.gateway[i],
      gateway: gw,
      podIndex: C.pod[i],
      pod,
      sentS: C.t_send_us[i] / US,
      latencyMs,
      doneS: latencyMs === null ? null : (C.t_send_us[i] + C.latency_us[i]) / US,
      status: C.status[i],
    };
  }

  // Fraction of the request's recorded lifetime elapsed at t (0 at send, 1 at response).
  function progress(i, t) {
    const lat = C.latency_us[i];
    if (lat <= 0) return 1;
    return clamp((t * US - C.t_send_us[i]) / lat, 0, 1);
  }

  const second = (t) => clamp(Math.floor(t), 0, R.run.duration_s - 1);
  const ps = R.per_second;

  const fmt = {
    ms(v) {
      if (v === null || v === undefined) return "—";
      if (v < 10) return v.toFixed(2);
      if (v < 100) return v.toFixed(1);
      return Math.round(v).toLocaleString("en-GB");
    },
    s(v) {
      return v.toFixed(1);
    },
    clock(v) {
      const m = Math.floor(v / 60);
      const s = Math.floor(v % 60);
      return `${m}:${String(s).padStart(2, "0")}`;
    },
    int(v) {
      return Number(v).toLocaleString("en-GB");
    },
    cores(v) {
      return v === null || v === undefined ? "—" : v.toFixed(3);
    },
    millicores(v) {
      return v === null || v === undefined ? "—" : Math.round(v * 1000).toLocaleString("en-GB");
    },
    shortPod(name) {
      return name.replace(/^envoy-graybench-graybench-[0-9a-f]+-[0-9a-f]+-/, "envoy-…");
    },
  };

  // ---- playback --------------------------------------------------------------------------------
  let last = 0;
  let lastSecond = second(state.t);
  function frame(now) {
    if (!state.playing) return;
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    seek(state.t + dt * state.speed, true);
    if (state.t >= R.run.duration_s) {
      pause();
      return;
    }
    requestAnimationFrame(frame);
  }
  function play() {
    if (state.playing) return;
    if (state.t >= R.run.duration_s) state.t = 0;
    state.playing = true;
    last = performance.now();
    emit("play");
    requestAnimationFrame(frame);
  }
  function pause() {
    if (!state.playing) return;
    state.playing = false;
    emit("play");
  }
  function toggle() {
    state.playing ? pause() : play();
  }
  function seek(t, fromFrame) {
    state.t = clamp(t, 0, R.run.duration_s);
    const s = second(state.t);
    emit("frame");
    if (s !== lastSecond || !fromFrame) {
      lastSecond = s;
      emit("second");
    }
  }
  function setSpeed(v) {
    state.speed = v;
    emit("speed");
  }
  function select(i) {
    state.selected = i;
    emit("select");
  }

  // ---- theme ------------------------------------------------------------------------------------
  function initTheme(button) {
    const root = document.documentElement;
    const fromUrl = params.get("theme");
    const theme =
      fromUrl === "dark" || fromUrl === "light"
        ? fromUrl
        : root.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    root.dataset.theme = theme;
    const label = () => (root.dataset.theme === "dark" ? "Light theme" : "Dark theme");
    if (button) {
      button.textContent = label();
      button.addEventListener("click", () => {
        root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
        button.textContent = label();
        emit("theme");
      });
    }
  }

  // ---- keyboard: Space play/pause, ←/→ 1 s (Shift 10 s), Home/End, [ ] speed, J/K select ------
  const SPEEDS = [0.25, 0.5, 1, 2, 4];
  function initKeys() {
    document.addEventListener("keydown", (e) => {
      const tag = (e.target && e.target.tagName) || "";
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      if (tag === "INPUT" && e.target.type !== "range") return;
      const onRange = tag === "INPUT" && e.target.type === "range";
      if (e.key === " " && tag !== "BUTTON") {
        e.preventDefault();
        toggle();
      } else if (!onRange && (e.key === "ArrowRight" || e.key === "ArrowLeft")) {
        e.preventDefault();
        seek(state.t + (e.key === "ArrowRight" ? 1 : -1) * (e.shiftKey ? 10 : 1));
      } else if (!onRange && e.key === "Home") {
        seek(0);
      } else if (!onRange && e.key === "End") {
        seek(R.run.duration_s);
      } else if (e.key === "]" || e.key === "[") {
        const k = SPEEDS.indexOf(state.speed) + (e.key === "]" ? 1 : -1);
        setSpeed(SPEEDS[clamp(k, 0, SPEEDS.length - 1)]);
      } else if (e.key === "j" || e.key === "k") {
        const base = state.selected >= 0 ? state.selected : lowerBound(state.t * US + 1) - 1;
        select(clamp(base + (e.key === "j" ? 1 : -1), 0, N - 1));
      }
    });
  }

  // Opening position (documented in EXPLORATIONS.md): ?t= if given, else the first send time after
  // the warm-up at which at least three requests are in flight (else the end of the warm-up).
  function openingTime() {
    const fromUrl = params.get("t");
    if (fromUrl !== null) return clamp(Number(fromUrl), 0, R.run.duration_s);
    const w = R.run.measured_window_s[0];
    for (let i = lowerBound(w * US); i < N; i++) {
      const t = C.t_send_us[i] / US;
      if (inFlight(t).length >= 3) return t;
    }
    return w;
  }
  state.t = openingTime();

  // Default selection: the most recently sent request still in flight at the start time.
  function defaultSelection() {
    const fl = inFlight(state.t);
    return fl.length ? fl[fl.length - 1] : recent(state.t, 1)[0] ?? 0;
  }

  // Hit test helper for canvas dots: pts = [{i, x, y}], returns the nearest index within r px.
  function nearest(pts, x, y, r) {
    let best = -1;
    let bd = r * r;
    for (const p of pts) {
      const d = (p.x - x) ** 2 + (p.y - y) ** 2;
      if (d <= bd) {
        bd = d;
        best = p.i;
      }
    }
    return best;
  }

  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  // A crisp canvas sized to its CSS box.
  function fitCanvas(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const r = canvas.getBoundingClientRect();
    const w = Math.max(1, Math.round(r.width * dpr));
    const h = Math.max(1, Math.round(r.height * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    const ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    return { ctx, w: r.width, h: r.height };
  }

  const sources = {
    run: `${R.run.run_id}`,
    requests: "requests.jsonl.gz (loadgen)",
    cpu: "pod cgroup CPU, 1 s samples",
    archiveSha: DEMO.manifest.fixtures.find((f) => f.file === "recorded-run.json").archive.sha256,
    fixtureSha: DEMO.manifest.fixtures.find((f) => f.file === "recorded-run.json").sha256,
  };

  window.Replay = {
    demo: DEMO,
    run: R.run,
    classes: R.classes,
    gateways: R.gateways,
    pods: R.pods,
    otherPods: R.other_pods,
    perSecond: ps,
    n: N,
    state,
    sources,
    fmt,
    on: (fn) => listeners.push(fn),
    play,
    pause,
    toggle,
    seek,
    setSpeed,
    select,
    speeds: SPEEDS,
    inFlight,
    answered,
    recent,
    request,
    progress,
    second,
    nearest,
    cssVar,
    fitCanvas,
    initTheme,
    initKeys,
    defaultSelection,
    classP99: (c, k) => ps.classes.p99_ms[R.classes[c].name][k],
    classP50: (c, k) => ps.classes.p50_ms[R.classes[c].name][k],
    classN: (c, k) => ps.classes.n[R.classes[c].name][k],
    podCpu: (name, k) => ps.pod_cpu_cores[name][k],
    prefersReducedMotion: matchMedia("(prefers-reduced-motion: reduce)").matches,
  };
})();
