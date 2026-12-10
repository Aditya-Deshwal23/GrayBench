# Console demo day — operator guide

Created 2026-12-10 (C3 stage 2, D-067). The console runs on the **Mac development machine** only: the one action it
offers, a fresh testbed run, is refused on any other setup. Everything below uses this repository's own commands; none
of them is new.

## What you need

- The Mac, **on the charger** (the testbed check refuses to run on battery).
- **Docker Desktop** running, set to 4 CPUs (the testbed profile M4 on this Mac, `deploy/TESTBED.md` §12).
- The tools and the Python environment, once per clone: `make tools`, then
  `python3.13 -m venv .venv && .venv/bin/pip install -e '.[dev,console]' -r sim/requirements-frozen.txt`.

## Terminal sequence (from the repository root)

| Step | Command | What it starts or changes | What it does not do |
|---|---|---|---|
| 1 | `open -a Docker`, then wait until `docker info` answers | Docker Desktop | — |
| 2 | `make kind-up` | the kind cluster `graybench` with Envoy Gateway (idempotent; repairs a half-up cluster) | no GrayBench workload |
| 3 | `make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5` | builds the svc, picker and loadgen images, loads them into kind, installs the testbed (5 svc pods with Toxiproxy, depstub, Postgres, routes) and writes the deploy record the console checks | no traffic, no run, no routing arm |
| 4 (optional) | `make it TEST=kind_up` | nothing; checks the cluster and the testbed pods | — |
| 5 | `make console` | builds the web console, starts the console API on 127.0.0.1:8787 and the web on http://127.0.0.1:4173/ | does not start Docker, kind, the testbed or a run |

Open **http://127.0.0.1:4173/**. Ctrl+C in that terminal stops the API and the web; a testbed run that was already
started keeps running to its end and cleans up after itself.

Steps 1–3 take minutes and change the testbed, so do them before the audience arrives. Step 5 alone is enough to show
everything except a fresh run (the recorded run, the simulation results and the configured testbed need no cluster).

## Click-through

1. **Overview** — three kinds of data, each labelled: *Testbed run* (started here), *Recorded run* (an earlier run,
   replayed), *Simulation* (the frozen simulator). "Testbed now" is a live observation (kubectl get) with its age.
2. **Testbed** — configured facts (classes and routes, this machine's deploy, pinned versions) on the left, live
   observations (gateways, routes, nodes, pods) on the right.
3. **Traffic replay** — "a replay of a run recorded on 8 Dec 2026 — not new traffic". Press **Play** (or Space); click
   a dot or a request on the right to inspect it. Nothing moves until you press Play.
4. **Testbed run** — the preflight must show **Ready: every check passed**. Press **Start testbed run…**, read the
   confirmation aloud (cluster `kind-graybench`, 50 requests/s for 60 s, seed 69011, no fault, "not a measurement"),
   then **Start run**. The steps advance: Pod check → Load (60 s) → Result checks → Cleanup. The load itself takes
   60 s; the whole run's length on this Mac is not measured yet (expect a few minutes; the console stops a run after
   15 minutes at the latest).
5. **Results** — the simulation results, the recorded run and this console's runs in separate, labelled sections.
6. **Picker** — what runs today is a functional stub; the GrayBench algorithm has run only in simulation.

## What a fresh run looks like

- **Passed:** "Passed — The check reported PASS 6/6 checks", the per-class table (requests, p50, p99 against the
  target) and **Cleaned up**. Say: *this checks that the testbed works end to end on the development machine; it is a
  functional check, not a measurement.*
- **Failed:** "Failed" with the failing check (for example a class's p99 over its target). This can happen on the
  development Mac, which is not a measurement host. Say exactly that; the run is not retried automatically.
- **Something was left behind:** the console shows the `kubectl delete` lines to run in a terminal; it never runs them.

## When the testbed is unavailable

The preflight says why and shows the command that fixes it (for example "On the charger", "Cluster answers:
connection refused" → `make kind-up`, "Workloads Ready: 0 of 5 svc pods Ready" →
`make deploy-testbed TESTBED_PROFILE=m4 TESTBED_HOST=mac-m5`). The Start button stays disabled. Say: *the live testbed
is not up on this machine right now; everything else on screen is recorded or simulated and labelled as such.* The
replay, results and picker pages work without the cluster.

## Added 2026-12-10 (evening): the first real runs and two things that looked like errors

- **The first real console runs** (Mac, profile M4, host mac-m5; `K8S-dev`, functional check, not a measurement):
  `console-20261210t131520z-b85b34` and `console-20261210t131735z-b7d071`, both **Passed — PASS 6/6 checks**,
  **Cleaned up**, about 72 s each from Start to the end. Expect a run to take a little over a minute.
- **While a run is in progress** the preflight shows **Busy: a run is in progress** and the Start button is disabled;
  the run's steps are shown above the preflight. This is expected: one run at a time. (Before this change it showed a
  red "Refused" for the same state.) Wait for the run to end; the preflight turns Ready again by itself.
- **`make deploy-testbed` failed with "another operation (install/upgrade/rollback) is in progress"**: an earlier deploy
  was interrupted while helm waited (Ctrl-C), and an earlier failed upgrade had left a volume whose Secret no longer
  existed, so new pods never started. `make deploy-testbed` now repairs both by itself before the upgrade and prints
  what it did (`== release state …`). If it says a helm process is still running, wait for it to end (helm gives up
  after 6 minutes) and run the command again. Do not press Ctrl-C while `helm upgrade` waits; in another terminal,
  `.tools/bin/kubectl --context kind-graybench -n graybench get pods` shows what it is waiting for.
