"""Machine-readable part of PREREG5.md (frozen by hash in PREREG5_STAMP.json before any validation run)."""
from c3cg2 import C3CG2
from gripsim2 import policies as P
from gripsim2.caps_policies import OrcaWRR, C3Rank, C3Class
from baselines5 import PeakPC, OracleEvidence

# ---- C3-CG2 candidates (options fixed from the dev phase; only `expo` is tuned on validation) ----
COMMON_V2 = dict(evidence="bus", xdelay=0.0, occ="backend", probes="excl", pbudget="fleet", plaus=True, epoch=True, censor=True, fresh=True, bad_ticks=2)
PG = dict(COMMON_V2, load="share")                       # per-gateway pickers + evidence exchange (no shared in-path state)
SH = dict(COMMON_V2, load="global", occ="global")         # one shared picker (exact global outstanding for picker-routed traffic)

# ---- equal validation tuning budget: 3 settings per tunable arm (first listed = tie-break preference) ----
GRID = {
    "c3cg2_pg": ("expo", [3.0, 2.0, 1.0]),
    "c3cg2_sh": ("expo", [3.0, 2.0, 1.0]),
    "peakpc":   ("tau", [10000.0, 3000.0, 30000.0]),
    "prequal":  ("q_rif", [0.5, 0.34, 0.75]),
    "c3":       ("alpha", [0.9, 0.8, 0.95]),
    "c3cls":    ("a_cell", [0.25, 0.15, 0.5]),
    "orca_cls": ("period", [1000.0, 3000.0, 10000.0]),
    "envoy_od": ("consec", [5, 3, 10]),
}
FIXED = {"lor": (P.LOR, {}), "rr": (P.RR, {})}
CLASSES = {"c3cg2_pg": (C3CG2, PG), "c3cg2_sh": (C3CG2, SH), "peakpc": (PeakPC, {}), "prequal": (P.Prequal, {}), "c3": (C3Rank, {}),
           "c3cls": (C3Class, dict(tau=8000.0)), "orca_cls": (OrcaWRR, dict(per_class=True, blackout=2000.0)), "envoy_od": (P.EnvoyPC, dict(base_ej=30000.0))}
TIE_TOL = 0.01          # validation objective within 1 % (in exp(mean log)) -> earlier-listed setting wins

# ---- ablations of the selected c3cg2_pg configuration (confirmatory, PRIMARY family) ----
ABLATIONS = {
    "pg_noBus":     dict(evidence="local"),
    "pg_gxLoad":    dict(load="gx"),
    "pg_localOcc":  dict(occ="local"),
    "pg_v1Probes":  dict(probes="voi", pbudget="gw"),
    "pg_v1Detect":  dict(fresh=False, bad_ticks=3),
    "pg_altExpo":   None,                                  # expo = 3 if the tuned expo != 3, else expo = 1
}
STRESS_EXTRA = {"pg_noSafe": dict(plaus=False, epoch=False, censor=False)}

# ---- hypotheses thresholds ----
H1_SCENARIOS = ["cell4u", "cell4e", "cell8z", "two4u", "multi4u", "shift4", "inter4u"]; H1_EFFECT = -20.0; H1_MIN_PASS = 6
NONINF_MARGIN = 5.0
DEPLOYABLE_EG = ["lor", "rr", "envoy_od", "orca_cls"]; CONTRIB = ["peakpc"]; LITERATURE = ["c3", "c3cls", "prequal"]
H6_FE_MAX = 0.10; H6_PROBE_MAX = 0.016
ALPHA = 0.05; BOOT = 2000
