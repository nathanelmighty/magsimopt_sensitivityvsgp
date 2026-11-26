"""
gp_shap_nsga2.py — Fit GPs, run 3-objective NSGA-II on surrogate, plot SHAP.

Objectives (all minimized):
    F1 = -(ND2FE14B+CE2FE14B)/(monazite_kg+scrap_kg)   [MAX yield]
    F2 = Σ|Q|/alloy_kg                                  [MIN energy/kg alloy]
    F3 = (NAOH+HCL+AR)/alloy_kg                         [MIN reagent/kg alloy]

Run:  python gp_shap_nsga2.py
Out:  pareto_front.csv, shap_yield.png, shap_energy.png, shap_reagent.png
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.gaussian_process import GaussianProcessRegressor
from sklearn.gaussian_process.kernels import Matern, ConstantKernel
from sklearn.preprocessing import StandardScaler
from pymoo.core.problem import Problem
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.optimize import minimize

CSV      = "lhs_data.csv"
OUT      = "pareto_front.csv"
POP      = 100
N_GEN    = 250
SEED     = 42

FEATURES = [
    "FEFEED_FE", "BFEED_B", "MONAZIN_NDPO4", "MONAZIN_CEPO4",
    "MONAZIN_LAPO4", "MONAZIN_THO2", "SCRAPIN_TOTAL", "NAOHSOL_TOTAL",
    "NAOHSCR_TOTAL", "HCLNEUT_TOTAL", "B4_FRAC_MSEFL", "B4_FRAC_MSECL",
    "HEAT101_TEMP", "HEAT101_PRES", "CALC1_TEMP", "CALC1_PRES",
    "ARPURGE_AR",
]
BOUNDS = np.array([
    [10.0,   20.0], [0.5,     2.0], [1.0,     3.0], [3.0,     7.0],
    [1.5,     3.5], [0.4,     1.2], [3.0,     7.0], [80.0,  150.0],
    [10.0,   20.0], [18.0,   35.0], [0.10,    0.30], [0.10,    0.30],
    [900.0, 1300.0], [0.8,     2.0], [700.0, 1000.0], [0.8,     2.0],
    [5.0,    20.0],
])

# ── load & compute objectives ────────────────────────────────────
df = pd.read_csv(CSV)
df = df[(df.run_rc >= 0) & (df.feasible == True) & (df.s3_cs_mass > 0)].copy()
print(f"[INFO] training on {len(df)} feasible runs")

alloy_kmol = df.nd2fe14b + df.ce2fe14b
alloy_kg   = df.s3_cs_mass                                 # magnet-alloy mass
monazin_kg = (df.monazin_mx + df.monazin_cs).clip(lower=1.0)
scrapin_kg = df.scrapin_mx.clip(lower=1.0)

q_total    = (df.q_digest.abs() + df.q_calc.abs()
              + df.q_heat.abs() + df.q_b8.abs())

yield_obj   = -alloy_kmol / (monazin_kg + scrapin_kg)      # MAX → negate
energy_obj  =  q_total / alloy_kg                          # MIN
reagent_obj = (df.NAOHSOL_TOTAL + df.NAOHSCR_TOTAL
               + df.HCLNEUT_TOTAL + df.ARPURGE_AR) / alloy_kg   # MIN

Y_raw = np.column_stack([yield_obj, energy_obj, reagent_obj])
X_raw = df[FEATURES].values

# sanity print of scale
print(f"  yield   range: [{yield_obj.min():.4g}, {yield_obj.max():.4g}]  "
      f"kmol alloy / kg feed")
print(f"  energy  range: [{energy_obj.min():.4g}, {energy_obj.max():.4g}]  "
      f"cal/s per kg alloy")
print(f"  reagent range: [{reagent_obj.min():.4g}, {reagent_obj.max():.4g}]  "
      f"kmol reagent / kg alloy")

sx = StandardScaler().fit(X_raw)
sy = StandardScaler().fit(Y_raw)
X_s = sx.transform(X_raw)
Y_s = sy.transform(Y_raw)

# ── train 3 independent GPs ──────────────────────────────────────
kern = ConstantKernel(1.0) * Matern(nu=2.5,
                                    length_scale=np.ones(len(FEATURES)))
gps = []
for j, name in enumerate(["yield", "energy", "reagent"]):
    print(f"[INFO] fitting GP for {name}…")
    gp = GaussianProcessRegressor(kernel=kern, n_restarts_optimizer=2,
                                  normalize_y=False, alpha=1e-6)
    gp.fit(X_s, Y_s[:, j])
    gps.append(gp)
    print(f"  ✓ kernel: {gp.kernel_}")

# ── NSGA-II problem on the surrogate ─────────────────────────────
class AspenSurrogate(Problem):
    def __init__(self):
        super().__init__(n_var=len(FEATURES), n_obj=3,
                         xl=BOUNDS[:, 0], xu=BOUNDS[:, 1])

    def _evaluate(self, X, out, *args, **kwargs):
        Xs = sx.transform(X)
        out["F"] = np.column_stack([g.predict(Xs) for g in gps])

print(f"[INFO] NSGA-II: pop={POP}, gen={N_GEN}")
res = minimize(AspenSurrogate(), NSGA2(pop_size=POP),
               ("n_gen", N_GEN), seed=SEED, verbose=True)

# ── decode Pareto front back to physical units ───────────────────
F_phys = sy.inverse_transform(res.F)
pareto = pd.DataFrame(res.X, columns=FEATURES)
pareto["yield_obj"]    = -F_phys[:, 0]      # un-negate
pareto["energy_obj"]   =  F_phys[:, 1]
pareto["reagent_obj"]  =  F_phys[:, 2]

# GP uncertainty on the front
for j, name in enumerate(["yield", "energy", "reagent"]):
    _, std = gps[j].predict(sx.transform(res.X), return_std=True)
    pareto[f"{name}_std"] = std * sy.scale_[j]

# sort by yield descending
pareto = pareto.sort_values("yield_obj", ascending=False).reset_index(drop=True)
pareto.insert(0, "rank", range(1, len(pareto) + 1))
pareto.to_csv(OUT, index=False)
print(f"\n[INFO] {len(pareto)} Pareto points → {OUT}")
print(f"  yield   span: [{pareto.yield_obj.min():.4g}, "
      f"{pareto.yield_obj.max():.4g}]")
print(f"  energy  span: [{pareto.energy_obj.min():.4g}, "
      f"{pareto.energy_obj.max():.4g}]")
print(f"  reagent span: [{pareto.reagent_obj.min():.4g}, "
      f"{pareto.reagent_obj.max():.4g}]")

# ── SHAP analysis ─────────────────────────────────────────────────
print("\n[INFO] computing SHAP explanations…")
try:
    import shap

    bg = shap.sample(X_s, 50, random_state=SEED)
    X_explain = X_s[:min(150, len(X_s))]

    for j, name in enumerate(["yield", "energy", "reagent"]):
        print(f"  → shap_{name}.png")
        f = lambda x, j=j: gps[j].predict(x)
        expl = shap.KernelExplainer(f, bg)
        sv = expl.shap_values(X_explain, nsamples=200)
        plt.figure()
        shap.summary_plot(sv, X_explain, feature_names=FEATURES,
                          show=False, plot_size=(11, 7))
        plt.tight_layout()
        plt.savefig(f"shap_{name}.png", dpi=120)
        plt.close()
except ImportError:
    print("  [WARN] shap not installed — pip install shap")