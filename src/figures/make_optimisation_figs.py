"""Figures for the charging optimisation (src/optimize_charging.py)."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
p = pd.read_csv("output/optimization/profiles_15min.csv")
x = np.arange(len(p)); g = pd.read_csv("output/survey_model/grid_comparison_hourly.csv")
hrs = (12 + x * 0.25) % 24
nat = np.interp(hrs, np.r_[g.hour, 24], np.r_[g.national_demand_MW, g.national_demand_MW.iloc[0]])
S = lambda n: p[f"Survey: {n} (MW)"]
fig, ax = plt.subplots(1, 2, figsize=(13, 5.6), dpi=170)
for n, c, ls in [("Uncontrolled", "#8a8a8a", "-"), ("Timer from 23:00", "#c0504d", "--"), ("Spread rule in each charger", "#e3a21a", "-"),
                 ("Optimised: lowest Dhaka peak", "#1f6fb2", "-"), ("Optimised: lowest bill (time-of-use)", "#7b4fa0", ":")]:
    ax[0].plot(x, S(n), color=c, ls=ls, lw=2, label=f"{n} (peak {S(n).max():,.0f} MW)")
tk = [i for i in x if hrs[i] % 3 == 0 and i < 96]
for a in ax:
    a.set_xticks(tk); a.set_xticklabels([f"{int(hrs[i]):02d}:00" for i in tk]); a.set_xlim(20, 84)
    a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", alpha=.3)
ax[0].set_ylabel("Easy-bike grid load, Dhaka (MW)"); ax[0].legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
ax[0].set_title("Dhaka easy-bike load, 2 million vehicles", fontsize=10)
ax[1].fill_between(x, nat, color="#172440", alpha=.08, label="National demand, PGCB hourly mean (Jun 2024 to Jun 2025)")
for n, c in [("Uncontrolled", "#8a8a8a"), ("Optimised: fill the national night valley", "#1f6e54")]:
    ax[1].plot(x, nat + S(n), color=c, lw=2, label=f"+ easy bikes, {n.lower()} (peak {(nat + S(n)).max():,.0f} MW)")
ax[1].set_ylim(8000, 15500); ax[1].set_ylabel("National demand (MW)"); ax[1].legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=1)
ax[1].set_title("National demand with Dhaka easy bikes", fontsize=10)
fig.tight_layout(); fig.savefig("output/optimization/fig_optimised_charging.png")
print("ok")
