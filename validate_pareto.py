"""
validate_pareto.py — Re-run 5 Pareto points in real Aspen, report GP error.

Run:  python validate_pareto.py
Out:  pareto_validation.csv
"""
import os
import numpy as np
import pandas as pd
import win32com.client as win32

BKP_FILE = r"D:\magsimopt\magsim.bkp"
PARETO   = "pareto_front.csv"
OUT      = "pareto_validation.csv"
N_VALID  = 5

IN_PATHS = {
    "FEFEED_FE":       [r"\Data\Streams\FEFEED\Input\FLOW\MIXED\FE"],
    "BFEED_B":         [r"\Data\Streams\BFEED\Input\FLOW\MIXED\B"],
    "MONAZIN_NDPO4":   [r"\Data\Streams\MONAZ-IN\Input\FLOW\CISOLID\NDPO4"],
    "MONAZIN_CEPO4":   [r"\Data\Streams\MONAZ-IN\Input\FLOW\CISOLID\CEPO4"],
    "MONAZIN_LAPO4":   [r"\Data\Streams\MONAZ-IN\Input\FLOW\CISOLID\LAPO4"],
    "MONAZIN_THO2":    [r"\Data\Streams\MONAZ-IN\Input\FLOW\CISOLID\THO2"],
    "SCRAPIN_TOTAL":   [r"\Data\Streams\SCRAP-IN\Input\TOTFLOW\MIXED"],
    "NAOHSOL_TOTAL":   [r"\Data\Streams\NAOH-SOL\Input\TOTFLOW\MIXED"],
    "NAOHSCR_TOTAL":   [r"\Data\Streams\NAOH-SCR\Input\TOTFLOW\MIXED"],
    "HCLNEUT_TOTAL":   [r"\Data\Streams\HCL-NEUT\Input\TOTFLOW\MIXED"],
    "B4_FRAC_MSEFL":   [r"\Data\Blocks\B4\Input\FRAC\TO-MSEFL"],
    "B4_FRAC_MSECL":   [r"\Data\Blocks\B4\Input\FRAC\TO-MSECL"],
    "HEAT101_TEMP":    [r"\Data\Blocks\HEAT-101\Input\TEMP"],
    "HEAT101_PRES":    [r"\Data\Blocks\HEAT-101\Input\PRES"],
    "CALC1_TEMP":      [r"\Data\Blocks\CALC-1\Input\TEMP"],
    "CALC1_PRES":      [r"\Data\Blocks\CALC-1\Input\PRES"],
    "ARPURGE_AR":      [r"\Data\Streams\ARPURGE\Input\FLOW\MIXED\AR",
                        r"\Data\Streams\ARPURGE\Input\TOTFLOW\MIXED"],
}
OUT_PATHS = {
    "nd2fe14b":   [r"\Data\Streams\S3\Output\MOLEFLOW\CISOLID\ND2FE14B"],
    "ce2fe14b":   [r"\Data\Streams\S3\Output\MOLEFLOW\CISOLID\CE2FE14B"],
    "s3_cs_mass": [r"\Data\Streams\S3\Output\MASSFLMX\CISOLID"],
    "monazin_mx": [r"\Data\Streams\MONAZ-IN\Output\MASSFLMX\MIXED"],
    "monazin_cs": [r"\Data\Streams\MONAZ-IN\Output\MASSFLMX\CISOLID"],
    "scrapin_mx": [r"\Data\Streams\SCRAP-IN\Output\MASSFLMX\MIXED"],
    "q_digest":   [r"\Data\Blocks\DIGEST-1\Output\QCALC"],
    "q_calc":     [r"\Data\Blocks\CALC-1\Output\QCALC"],
    "q_heat":     [r"\Data\Blocks\HEAT-101\Output\QCALC"],
    "q_b8":       [r"\Data\Blocks\B8\Output\QCALC"],
}
FEATURES = list(IN_PATHS.keys())


def write(paths, v):
    for p in paths:
        n = aspen.Tree.FindNode(p)
        if n is not None:
            n.Value = v
            return True
    return False


def read(paths):
    for p in paths:
        n = aspen.Tree.FindNode(p)
        if n is not None and n.Value is not None:
            return float(n.Value)
    return 0.0


# pick 5 well-spaced Pareto points
df = pd.read_csv(PARETO)
print(f"[INFO] {len(df)} Pareto points available")
idx = np.linspace(0, len(df) - 1, N_VALID).astype(int)
points = df.iloc[idx].reset_index(drop=True)

aspen = win32.Dispatch("Apwn.Document")
aspen.InitFromArchive2(os.path.abspath(BKP_FILE))
aspen.Visible = False
aspen.SuppressDialogs = 1

rows = []
for i, p in points.iterrows():
    print(f"\n[{i+1}/{N_VALID}] Pareto #{int(p['rank'])}")
    for k in FEATURES:
        write(IN_PATHS[k], float(p[k]))
    aspen.Engine.Run2()

    real = {k: read(v) for k, v in OUT_PATHS.items()}
    alloy_kmol = real["nd2fe14b"] + real["ce2fe14b"]
    alloy_kg   = max(real["s3_cs_mass"], 1.0)
    monazin_kg = max(real["monazin_mx"] + real["monazin_cs"], 1.0)
    scrapin_kg = max(real["scrapin_mx"], 1.0)
    q_tot      = (abs(real["q_digest"]) + abs(real["q_calc"])
                  + abs(real["q_heat"])   + abs(real["q_b8"]))

    yield_real   = -alloy_kmol / (monazin_kg + scrapin_kg)
    energy_real  =  q_tot / alloy_kg
    reagent_real = (p.NAOHSOL_TOTAL + p.NAOHSCR_TOTAL
                    + p.HCLNEUT_TOTAL + p.ARPURGE_AR) / alloy_kg

    def rel_err(gp, asp):
        return abs(gp - asp) / max(abs(asp), 1e-9)

    row = {
        "rank":           int(p["rank"]),
        **{k: p[k] for k in FEATURES},
        "yield_gp":       p.yield_obj,
        "yield_aspen":    -yield_real,           # keep sign consistent
        "yield_err":      rel_err(p.yield_obj, -yield_real),
        "energy_gp":      p.energy_obj,
        "energy_aspen":   energy_real,
        "energy_err":     rel_err(p.energy_obj, energy_real),
        "reagent_gp":     p.reagent_obj,
        "reagent_aspen":  reagent_real,
        "reagent_err":    rel_err(p.reagent_obj, reagent_real),
        "nd2fe14b_real":  real["nd2fe14b"],
        "ce2fe14b_real":  real["ce2fe14b"],
        "alloy_mass_real":alloy_kg,
    }
    rows.append(row)
    print(f"  yield:   GP={p.yield_obj:+.5f}  Aspen={-yield_real:+.5f}  "
          f"err={100*row['yield_err']:.1f}%")
    print(f"  energy:  GP={p.energy_obj:.5f}  Aspen={energy_real:.5f}  "
          f"err={100*row['energy_err']:.1f}%")
    print(f"  reagent: GP={p.reagent_obj:.5f}  Aspen={reagent_real:.5f}  "
          f"err={100*row['reagent_err']:.1f}%")

val = pd.DataFrame(rows)
val.to_csv(OUT, index=False)
aspen.Close()
aspen.Quit()

print("\n" + "=" * 60)
print(f"  VALIDATION SUMMARY → {OUT}")
print("=" * 60)
print(f"  mean yield   err: {100*val.yield_err.mean():.2f} %")
print(f"  mean energy  err: {100*val.energy_err.mean():.2f} %")
print(f"  mean reagent err: {100*val.reagent_err.mean():.2f} %")
print("=" * 60)