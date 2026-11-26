import pandas as pd
import matplotlib.pyplot as plt

# ---------------- Aspen Plus OAT sensitivity data ----------------
s1 = pd.DataFrame({
    "x": [0.05,0.075,0.1,0.125,0.15,0.175,0.2,0.225,0.25,0.275,0.3,0.325,0.35,0.375,0.4],
    "RE": [12.421125,12.0070875,11.59305,11.1790125,10.764975,10.3509375,9.9369,
           9.5228625,9.108825,8.6947875,8.28075,7.8667125,7.452675,7.0386375,6.6246],
    "QHEAT101": [180519.226,175585.917,170652.609,165719.301,160785.992,155852.684,
                 150919.377,145986.069,141052.761,136119.453,131186.145,126252.836,
                 121319.528,116386.22,111452.912],
    "NDMSECL": [0.873908333,1.3108625,1.74781667,2.18477083,2.621725,3.05867917,
                3.49563333,3.9325875,4.36954167,4.80649583,5.24345,5.68040417,
                6.11735833,6.5543125,6.99126667],
    "QCACL1": [780766.909]*15
})

s2 = pd.DataFrame({
    "x": [3.5,3.71428571,3.92857143,4.14285714,4.35714286,4.57142857,4.78571429,
          5.0,5.21428571,5.42857143,5.64285714,5.85714286,6.07142857,6.28571429,6.5],
    "RE": [3.31514155,3.5181094,3.72107725,3.9240451,4.12701295,4.3299808,4.53294865,
           4.7359165,4.93888435,5.1418522,5.34482005,5.5477879,5.75075575,5.9537236,6.15669145],
    "QHEAT101": [154522.334,155110.216,155698.097,156285.979,156873.86,157461.742,
                 158049.624,158637.505,159225.387,159813.269,160401.15,160989.032,
                 161576.913,162164.795,162752.677],
    "QCACL1": [692247.515,694964.513,697681.319,700397.929,703114.34,705830.548,
               708546.549,711262.34,713977.916,716693.274,719408.409,722123.317,
               724837.993,727552.433,730266.632]
})

s4 = pd.DataFrame({
    "T": [750,764.285714,778.571429,792.857143,807.142857,821.428571,835.714286,
          850,864.285714,878.571429,892.857143,907.142857,921.428571,935.714286,950],
    "RE": [9.9369]*15,
    "QCACL1": [715422.017,724432.849,733536.585,742741.048,752055.245,761489.496,
               771055.584,780766.909,790638.662,800688.017,810934.34,821399.437,
               832107.83,843087.081,854368.184],
    "QHEAT101": [190126.312,184719.813,179257.571,173734.892,168146.375,162485.824,
                 156746.172,150919.377,144996.325,138966.712,132818.918,126539.86,
                 120114.824,113527.273,106758.611]
})
s4["NET"] = s4["QCACL1"] + s4["QHEAT101"]

# Figure X.1
fig, ax1 = plt.subplots(figsize=(6,4))
ax1.plot(s1["x"], s1["RE"], "o-", color="tab:blue", label="RE oxide proxy")
ax1.set_xlabel("B4 TO-MSECL fraction")
ax1.set_ylabel("RE oxide proxy, kmol/hr", color="tab:blue")
ax1.tick_params(axis="y", labelcolor="tab:blue")
ax2 = ax1.twinx()
ax2.plot(s1["x"], s1["QHEAT101"], "s--", color="tab:red", label="QHEAT101")
ax2.set_ylabel("QHEAT101, cal/sec", color="tab:red")
ax2.tick_params(axis="y", labelcolor="tab:red")
plt.title("OAT sensitivity: B4 chloride-MSE split")
fig.tight_layout()
plt.savefig("fig_X1_B4_MSECL_sensitivity.png", dpi=300)

# Figure X.4
fig, ax1 = plt.subplots(figsize=(6,4))
ax1.plot(s4["T"], s4["QCACL1"], "o-", label="QCACL1")
ax1.plot(s4["T"], s4["QHEAT101"], "s--", label="QHEAT101")
ax1.plot(s4["T"], s4["NET"], "^-.", label="QCACL1 + QHEAT101")
ax1.set_xlabel("CALC-1 temperature, °C")
ax1.set_ylabel("Duty, cal/sec")
ax1.legend()
plt.title("OAT sensitivity: calcination temperature")
fig.tight_layout()
plt.savefig("fig_X4_CALC_T_sensitivity.png", dpi=300)

# ---------------- Pareto front figures ----------------
p = pd.read_csv("pareto_front.csv")

plt.figure(figsize=(6,4))
sc = plt.scatter(p["energy_obj"], p["yield_obj"], c=p["B4_FRAC_MSECL"], cmap="viridis")
plt.colorbar(sc, label="B4_FRAC_MSECL")
plt.xlabel("energy_obj")
plt.ylabel("yield_obj")
plt.title("Pareto front coloured by chloride-MSE split")
plt.tight_layout()
plt.savefig("fig_X5_pareto_energy_yield_msecl.png", dpi=300)

plt.figure(figsize=(6,4))
sc = plt.scatter(p["energy_obj"], p["reagent_obj"], c=p["NAOHSOL_TOTAL"], cmap="plasma")
plt.colorbar(sc, label="NAOHSOL_TOTAL, kmol/hr")
plt.xlabel("energy_obj")
plt.ylabel("reagent_obj")
plt.title("Pareto front coloured by caustic flow")
plt.tight_layout()
plt.savefig("fig_X6_pareto_energy_reagent_caustic.png", dpi=300)