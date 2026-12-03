"""Figures for the GrayBench final package (all from result files written by analyze5.py / run5.py / estbench.py)."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import common  # noqa: F401
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from stats5 import tci
from scen5 import PRIMARY, STRESS

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "figures"); os.makedirs(OUT, exist_ok=True)
S = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]          # reference categorical slots 1-5 (validated, light mode)
GRAY, INK, INK2 = "#9c9c9c", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": "#ececec", "grid.linewidth": 0.8})
G = json.load(open(os.path.join(HERE, "results", "gate5_eval.json")))
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
def plain_log(ax, ticks):
    ax.xaxis.set_major_locator(FixedLocator(ticks)); ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
NAME = {"c3cg2_pg": "C3-CG2 (per-gateway, this work)", "c3cg2_sh": "C3-CG2 (shared picker, this work)", "c3cg_v1": "C3-CG v1 (frozen)",
        "peakpc": "Per-class Peak-EWMA (contrib)", "prequal": "Prequal-style (optimistic approx.)", "c3cls": "Class-conditioned C3",
        "c3": "C3-style (approx.)", "lor": "Least-request (EG default)", "envoy_od": "Per-class LR + outlier detection", "rr": "Round robin",
        "orca_cls": "ORCA per-class (approx.)", "pg_noBus": "ablation: no evidence exchange", "pg_gxLoad": "ablation: v1 load term G·local",
        "pg_localOcc": "ablation: v1 occupancy guard", "pg_v1Probes": "ablation: v1 probes (per-gateway budget)", "pg_v1Detect": "ablation: v1 detection rule",
        "pg_altExpo": "ablation: cubic queue term (x = 3)"}

# ---- Fig 1: worst-case regret with bootstrap intervals ----
w = G["worst_case_regret"]; arms = sorted(w, key=lambda a: w[a]["value"])
fig, ax = plt.subplots(figsize=(8.6, 0.34 * len(arms) + 1.2))
for i, a in enumerate(arms):
    fam = 0 if a.startswith("c3cg2") else 1 if a == "c3cg_v1" else 2 if a.startswith("pg_") else 3
    col = [S[0], S[1], S[2], GRAY][fam]; y = len(arms) - 1 - i; v = w[a]["value"]; lo, hi = w[a]["ci"]
    ax.plot([lo, hi], [y, y], color=col, lw=2, solid_capstyle="round"); ax.plot([v], [y], "o", ms=7, color=col, mec="white", mew=1.5)
    ax.text(hi * 1.04, y, f"{v:.2f}", va="center", fontsize=8.5, color=INK2)
ax.set_yticks(range(len(arms))); ax.set_yticklabels([NAME.get(a, a) for a in arms][::-1], fontsize=8.5)
ax.set_xscale("log"); plain_log(ax, [1, 1.5, 2, 3, 5, 10, 20, 50]); ax.set_xlabel("worst-case regret over the 18 PRIMARY scenarios (log scale, lower is better)")
ax.set_title("Confirmatory set C, 30 paired seeds. Dot = worst-scenario regret,\nbar = 95% bootstrap interval. SIMULATED.", fontsize=9, loc="left", color=INK)
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], color=S[0], marker="o", lw=2, label="C3-CG2 (this work)"), Line2D([], [], color=S[1], marker="o", lw=2, label="C3-CG v1"),
                   Line2D([], [], color=S[2], marker="o", lw=2, label="C3-CG2 ablations"), Line2D([], [], color=GRAY, marker="o", lw=2, label="baselines")],
          loc="upper right", fontsize=8, frameon=False)
ax.grid(axis="y", visible=False); fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig1_v2_worst_case_regret.png"), dpi=170); plt.close(fig)

# ---- Fig 2: per-scenario np99_aff (mean, 95% t-interval) for five arms ----
df = pd.read_csv(os.path.join(HERE, "results", "conf.csv")); df = df[df.status == "ok"]
A5 = ["lor", "peakpc", "prequal", "c3cg_v1", "c3cg2_pg"]
fig, ax = plt.subplots(figsize=(8.6, 9.2)); off = np.linspace(-0.3, 0.3, len(A5))
for j, a in enumerate(A5):
    for i, s in enumerate(PRIMARY):
        x = df[(df.scenario == s) & (df.arm == a)].np99_aff.values; m, lo, hi, _ = tci(x); y = len(PRIMARY) - 1 - i + off[j]
        ax.plot([lo, hi], [y, y], color=S[j], lw=2); ax.plot([m], [y], "o", ms=5.5, color=S[j], mec="white", mew=1)
ax.set_yticks(range(len(PRIMARY))); ax.set_yticklabels(PRIMARY[::-1]); ax.set_xscale("log"); plain_log(ax, [0.4, 0.5, 0.7, 1, 1.5, 2, 3, 4]); ax.axvline(1.0, color=GRAY, lw=0.8, ls="--")
ax.text(1.01, len(PRIMARY) - 0.4, "at SLO", fontsize=8, color=INK2)
ax.set_xlabel("p99 latency / class SLO of the affected classes (mean of 30 seeds, 95% t-interval; log scale, lower is better)")
ax.set_title("Per-scenario results, confirmatory set C. SIMULATED.", fontsize=9.5, loc="left", color=INK)
ax.legend(handles=[Line2D([], [], color=S[j], marker="o", lw=2, label=NAME[a]) for j, a in enumerate(A5)], loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=2, fontsize=8, frameon=False)
ax.grid(axis="y", visible=False); fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig2_v2_per_scenario.png"), dpi=170); plt.close(fig)

# ---- Fig 3: detectability (EST-1) ----
e = pd.read_csv(os.path.join(HERE, "results", "estbench.csv")); rule = "z1.645_2t"
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.6), gridspec_kw=dict(width_ratios=[1.35, 1]))
for j, f in enumerate([2.0, 3.0, 8.0]):
    t = e[(e.rule == rule) & (e.f == f)].groupby("rate").detected.mean(); a1.plot(t.index, t.values, "-o", color=S[j], lw=2, ms=5, label=f"{f:g}x slowdown")
a1.set_xscale("log"); plain_log(a1, [0.25, 0.5, 1, 2, 5, 10]); a1.set_xlabel("receipts per second for the faulty cell (log scale)"); a1.set_ylabel("P(detected within 60 s)")
a1.set_title("Selected rule: z = 1.645, 2 fresh ticks", fontsize=9.5, loc="left"); a1.legend(fontsize=8, frameon=False, loc="lower right"); a1.set_ylim(-0.03, 1.05)
h = e[e.f == 1.0].groupby("rule").apply(lambda x: x.false_events.sum() / x.cell_hours.sum())
order = ["v1_exact", "z1.645_1t", "z1.645_2t", "v1_I6fresh", "z2.326_3t", "bonf_z2.935_3t", "z1.645_6t"]
lab = {"v1_exact": "v1 (3 ticks, stale OK)", "z1.645_1t": "1 fresh tick", "z1.645_2t": "2 fresh ticks (C3-CG2)", "v1_I6fresh": "3 fresh ticks",
       "z2.326_3t": "z 2.33, 3 ticks", "bonf_z2.935_3t": "Bonferroni z 2.94", "z1.645_6t": "6 fresh ticks"}
a2.barh([lab[r] for r in order][::-1], [h[r] for r in order][::-1], color=S[0], height=0.55)
for i, r in enumerate(order[::-1]): a2.text(h[r] + 0.005, i, f"{h[r]:.2f}", va="center", fontsize=8, color=INK2)
a2.set_xlabel("false accusations per healthy cell-hour"); a2.set_title("No fault (40 cell-hours)", fontsize=9.5, loc="left"); a2.grid(axis="y", visible=False)
fig.suptitle("EST-1 estimator benchmark: synthetic receipts through the frozen estimator. SIMULATED.", fontsize=9, x=0.01, ha="left", color=INK)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig3_detectability.png"), dpi=170); plt.close(fig)

# ---- Fig 4: stress family ----
sp = os.path.join(HERE, "results", "stress.csv")
if os.path.exists(sp):
    st = pd.read_csv(sp); st = st[st.status == "ok"]; A4 = ["lor", "peakpc", "c3cg_v1", "c3cg2_pg"]; cols = [S[0], S[1], S[3], S[4]]
    sc = [s for s in STRESS if s in set(st.scenario)]
    fig, ax = plt.subplots(figsize=(8.6, 0.3 * len(sc) + 1.6)); off = np.linspace(-0.25, 0.25, len(A4))
    for j, a in enumerate(A4):
        for i, s in enumerate(sc):
            x = st[(st.scenario == s) & (st.arm == a)].np99_aff.values
            if len(x) < 3: continue
            m, lo, hi, _ = tci(x); y = len(sc) - 1 - i + off[j]
            ax.plot([lo, hi], [y, y], color=cols[j], lw=1.6); ax.plot([m], [y], "o", ms=4.5, color=cols[j], mec="white", mew=0.8)
    ax.set_yticks(range(len(sc))); ax.set_yticklabels(sc[::-1], fontsize=8); ax.set_xscale("log"); plain_log(ax, [0.3, 0.5, 0.7, 1, 1.5, 2, 3]); ax.axvline(1.0, color=GRAY, lw=0.8, ls="--")
    ax.set_xlabel("affected-class p99 / SLO (mean of 20 seeds, 95% t-interval; log scale)")
    ax.set_title("Stress family (exploratory, seeds 73000-73019). SIMULATED.", fontsize=9.5, loc="left")
    ax.legend(handles=[Line2D([], [], color=cols[j], marker="o", lw=2, label=NAME[a]) for j, a in enumerate(A4)], loc="upper center", bbox_to_anchor=(0.5, -0.04), ncol=2, fontsize=8, frameon=False)
    ax.grid(axis="y", visible=False); fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig4_stress.png"), dpi=170); plt.close(fig)
print("figures written to", OUT)
