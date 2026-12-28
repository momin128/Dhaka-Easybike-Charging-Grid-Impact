"""Agent model against survey-based model, grid charging load (output/matsim/charging_compare.csv)."""
import csv, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
r = list(csv.DictReader(open("output/matsim/charging_compare.csv")))
info = {row["Item"]: row["Value"] for row in csv.DictReader(open("output/matsim/run_info.csv"))}
x = range(len(r)); a = [float(d["Agent model (MATSim)"]) for d in r]; s = [float(d["Survey-based model"]) for d in r]
fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
ax.plot(x, s, color="#8a8a8a", lw=2, label="Survey-based model (peak 2,282 MW at 23:13)")
ax.plot(x, a, color="#1f6fb2", lw=2, label=f"Agent model, MATSim (peak {float(info['Grid peak, full fleet (MW)']):,.0f} MW at {info['Time of grid peak']})")
t = [i for i in x if r[i]["time"].endswith(":00") and int(r[i]["time"][:2]) % 3 == 0]
ax.set_xticks(t); ax.set_xticklabels([r[i]["time"] for i in t])
ax.set_ylabel("Grid load (MW)"); ax.set_xlabel("Time of day (12:00 to 12:00)")
ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", alpha=.3); ax.legend(frameon=False, fontsize=8, loc="upper left")
fig.tight_layout(); fig.savefig("output/matsim/fig_agent_vs_survey.png"); print("ok")
