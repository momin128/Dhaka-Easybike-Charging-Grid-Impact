"""Figure for the feeder calibration recovery test (src/calibrate_feeder.py --synthetic)."""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
r = pd.read_csv("output/calibration/synthetic/recovery.csv")
r = r[r.parameter == "Easy-bike energy per night (kWh)"]
lab = {"Control feeder, 28 days": "Control, hour by hour\n28 days", "Control feeder, smoothed, 28 days": "Control, smoothed\n28 days",
       "Control feeder, smoothed, 14 days": "Control, smoothed\n14 days", "Control feeder, smoothed, 7 days": "Control, smoothed\n7 days",
       "Control feeder, smoothed, 8 % shape mismatch, 28 days": "Control 8 % off\nin shape, 28 days",
       "No control feeder (PGCB shape), 8 % shape mismatch, 28 days": "No control\n(national shape)"}
order = ["Control feeder, smoothed, 7 days", "Control feeder, smoothed, 14 days", "Control feeder, smoothed, 28 days",
         "Control feeder, 28 days", "Control feeder, smoothed, 8 % shape mismatch, 28 days", "No control feeder (PGCB shape), 8 % shape mismatch, 28 days"]
r = r.set_index("case").loc[order]
fig = plt.figure(figsize=(13, 4.4), dpi=170)
a0 = fig.add_axes([0.0, 0.02, 0.5, 0.96]); a0.imshow(plt.imread("output/calibration/synthetic/case2/fit.png")); a0.axis("off")
a1 = fig.add_axes([0.56, 0.2, 0.18, 0.68]); a2 = fig.add_axes([0.8, 0.2, 0.18, 0.68])
y = np.arange(len(r))[::-1]; col = ["#1f6fb2"] * 3 + ["#8a8a8a"] * 3
a1.barh(y, r.median_error_pct, color=col); a1.axvline(0, color="k", lw=.8)
a1.set_yticks(y); a1.set_yticklabels([lab[c] for c in r.index], fontsize=7.5); a1.set_xlabel("Median error, night energy (%)", fontsize=8)
a2.barh(y, r.coverage_90pct, color=col); a2.axvline(90, color="k", lw=.8, ls="--"); a2.set_yticks(y); a2.set_yticklabels([])
a2.set_xlim(0, 100); a2.set_xlabel("Truth inside 90 % interval (%)", fontsize=8)
for a in (a1, a2):
    a.spines[["top", "right"]].set_visible(False); a.tick_params(labelsize=7.5)
fig.text(0.56, 0.93, "Recovery test: 20 synthetic feeders per case, known easy-bike load", fontsize=9)
fig.savefig("output/calibration/fig_calibration_test.png"); print("ok")
