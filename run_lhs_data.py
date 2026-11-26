"""
run_lhs_data.py — LHS sweep for the new model with B8 magnet-alloy production.

Captures S3 (ND2FE14B + CE2FE14B), B8 heat duty, all upstream duties, GHGs.

Run:  python run_lhs_data.py
Out:  lhs_data.csv
"""
import os, time
import numpy as np
import pandas as pd
import win32com.client as win32

BKP_FILE = r"D:\magsimopt\magsim.bkp"
OUT_CSV  = "lhs_data.csv"
N_SAMPLES = 250          # 17 vars → ~15×d comfortable
SEED      = 42
CKPT_EVERY = 25

# ── decision variables: (baseline, low, high) ──────────────────────
FREE = {
    "FEFEED_FE":       (14.00,   10.0,  20.0),
    "BFEED_B":         ( 1.00,    0.5,   2.0),
    "MONAZIN_NDPO4":   ( 2.041,   1.0,   3.0),
    "MONAZIN_CEPO4":   ( 5.10,    3.0,   7.0),
    "MONAZIN_LAPO4":   ( 2.50,    1.5,   3.5),
    "MONAZIN_THO2":    ( 0.85,    0.4,   1.2),
    "SCRAPIN_TOTAL":   ( 4.87,    3.0,   7.0),
    "NAOHSOL_TOTAL":   (115.0,   80.0, 150.0),
    "NAOHSCR_TOTAL":   (15.5,    10.0,  20.0),
    "HCLNEUT_TOTAL":   (25.5,    18.0,  35.0),
    "B4_FRAC_MSEFL":   (0.20,    0.10,   0.30),
    "B4_FRAC_MSECL":   (0.20,    0.10,   0.30),
    "HEAT101_TEMP":    (1100.0,  900.0,1300.0),
    "HEAT101_PRES":    (1.013,   0.8,    2.0),
    "CALC1_TEMP":      ( 850.0,  700.0,1000.0),
    "CALC1_PRES":      (1.013,   0.8,    2.0),
    "ARPURGE_AR":      (10.00,   5.0,   20.0),   # NEW: AR purge to B8
}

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
    # ── magnet alloy product in S3 ────────────────────────
    "nd2fe14b":  [r"\Data\Streams\S3\Output\MOLEFLOW\CISOLID\ND2FE14B"],
    "ce2fe14b":  [r"\Data\Streams\S3\Output\MOLEFLOW\CISOLID\CE2FE14B"],
    "cao_s3":    [r"\Data\Streams\S3\Output\MOLEFLOW\CISOLID\CAO"],
    "s3_cs_mass":[r"\Data\Streams\S3\Output\MASSFLMX\CISOLID"],
    "s3_mx_mass":[r"\Data\Streams\S3\Output\MASSFLMX\MIXED"],

    # ── intermediate product (still useful) ───────────────
    "nd2o3_hf":  [r"\Data\Streams\HOTFEED\Output\MOLEFLOW\CISOLID\ND2O3"],
    "ce2o3_hf":  [r"\Data\Streams\HOTFEED\Output\MOLEFLOW\CISOLID\CE2O3"],

    # ── feeds ──────────────────────────────────────────────
    "monazin_mx":[r"\Data\Streams\MONAZ-IN\Output\MASSFLMX\MIXED"],
    "monazin_cs":[r"\Data\Streams\MONAZ-IN\Output\MASSFLMX\CISOLID"],
    "scrapin_mx":[r"\Data\Streams\SCRAP-IN\Output\MASSFLMX\MIXED"],

    # ── heat duties (cal/sec) ─────────────────────────────
    "q_digest":  [r"\Data\Blocks\DIGEST-1\Output\QCALC",
                  r"\Data\Blocks\DIGEST-1\Output\QNET"],
    "q_calc":    [r"\Data\Blocks\CALC-1\Output\QCALC"],
    "q_heat":    [r"\Data\Blocks\HEAT-101\Output\QCALC"],
    "q_b8":      [r"\Data\Blocks\B8\Output\QCALC"],

    # ── GHGs (currently 0 in your .bkp — recorded anyway) ──
    "co2":       [r"\Data\Streams\GHG-FL\Output\MOLEFLOW\MIXED\CO2"],
    "cf4":       [r"\Data\Streams\GHG-FL\Output\MOLEFLOW\MIXED\CF4"],
    "c2f6":      [r"\Data\Streams\GHG-FL\Output\MOLEFLOW\MIXED\C2F6"],
}


def lhs(n, d):
    s = np.random.uniform(size=(n, d))
    for j in range(d):
        s[:, j] = (np.random.permutation(n) + s[:, j]) / n
    return s


def write(paths, v):
    for p in paths:
        try:
            n = aspen.Tree.FindNode(p)
            if n is not None:
                n.Value = v
                return True
        except Exception:
            continue
    return False


def read(paths):
    for p in paths:
        try:
            n = aspen.Tree.FindNode(p)
            if n is not None and n.Value is not None:
                return float(n.Value)
        except Exception:
            continue
    return 0.0


# ═══════════════════════════════════════════════════════════════════
# Main
# ═══════════════════════════════════════════════════════════════════
np.random.seed(SEED)
aspen = win32.Dispatch("Apwn.Document")
aspen.InitFromArchive2(os.path.abspath(BKP_FILE))
aspen.Visible = False
aspen.SuppressDialogs = 1
print(f"[INFO] opened {BKP_FILE}")

names = list(FREE.keys())
S = lhs(N_SAMPLES, len(names))
scaled = {n: FREE[n][1] + S[:, j] * (FREE[n][2] - FREE[n][1])
          for j, n in enumerate(names)}

rows, t_start = [], time.time()

for i in range(N_SAMPLES):
    t0 = time.time()
    try:
        for n in names:
            if not write(IN_PATHS[n], float(scaled[n][i])):
                raise RuntimeError(f"cannot write {n}")

        rc = aspen.Engine.Run2()
        if rc is None:
            rc = 0
        rc = int(rc)

        row = {n: float(scaled[n][i]) for n in names}
        for k, paths in OUT_PATHS.items():
            row[k] = read(paths)

        row["run_rc"] = rc
        row["feasible"] = (
            rc >= 0
            and (row["nd2fe14b"] > 0)
            and (row["ce2fe14b"] > 0)
            and (row["s3_cs_mass"] > 0)
        )
        rows.append(row)

        dt = time.time() - t0
        avg = (time.time() - t_start) / (i + 1)
        feas = sum(r["feasible"] for r in rows)
        print(f"[{i+1:>3}/{N_SAMPLES}]  dt={dt:5.1f}s  "
              f"alloy={row['nd2fe14b']:.3f}+{row['ce2fe14b']:.3f}  "
              f"mass_S3={row['s3_cs_mass']:.0f}  "
              f"qΣ={abs(row['q_digest'])+abs(row['q_calc'])+abs(row['q_heat'])+abs(row['q_b8']):.0f}  "
              f"feas={row['feasible']}  ({feas})")
    except Exception as e:
        print(f"[{i+1:>3}/{N_SAMPLES}] FAILED: {e}")

    if (i + 1) % CKPT_EVERY == 0 or i == N_SAMPLES - 1:
        pd.DataFrame(rows).to_csv(OUT_CSV, index=False)
        print(f"  [ckpt] {len(rows)} rows → {OUT_CSV}")

df = pd.DataFrame(rows)
print(f"\n[DONE] {len(df)} runs → {OUT_CSV}")
print(f"  feasible: {int(df.feasible.sum())}/{len(df)}")

aspen.Close()
aspen.Quit()