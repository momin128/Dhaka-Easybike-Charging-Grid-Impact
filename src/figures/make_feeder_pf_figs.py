"""Figure for the DPDC feeder power flow (src/dpdc_feeder_powerflow.py)."""
import json, pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
O = "output/feeder_powerflow/"
ts = pd.read_csv(O + "timeseries.csv", dtype={"feeder": str})
fi = pd.read_csv(O + "feeders.csv", dtype={"feeder": str}).set_index("feeder")
c = ts[(ts.conductor == "ACSR Dog") & (ts.base_util == 0.3) & (ts.fleet == 1.0)]
col = {"No easy bikes": "#9AA0A8", "Uncontrolled": "#D9762B", "Simple rule in each charger": "#9DBFE6", "Coordinated (lowest peak)": "#2F6FB5"}
fig, ax = plt.subplots(3, 3, figsize=(12, 9.6), dpi=160, gridspec_kw={"width_ratios": [1, 1.25, 1.25]})
fig.subplots_adjust(top=0.86, bottom=0.07, left=0.05, right=0.98, hspace=0.45, wspace=0.28)
fig.text(0.01, 0.975, "The 11 kV main line, not voltage, limits easy-bike charging on rebuilt DPDC feeders", fontsize=14, fontweight="bold", va="top")
fig.text(0.01, 0.94, "2 million fleet, household load calibrated to DPDC feeder data, ACSR Dog conductor; 17:00 to 09:00", fontsize=10, color="#555555", va="top")
for i, fid in enumerate(["30608", "41206", "20206"]):
    net = json.load(open(O + f"network_{fid}.json")); xy = {int(k): v for k, v in net["xy"].items()}
    a = ax[i, 0]
    for f_, t_, L in net["lines"]:
        a.plot([xy[f_][0], xy[t_][0]], [xy[f_][1], xy[t_][1]], color="#555555", lw=1)
    d = np.array([xy[b] for b in net["dt_bus"]]); a.scatter(d[:, 0], d[:, 1], s=10, color="#2F6FB5", zorder=3)
    a.scatter([xy[0][0]], [xy[0][1]], s=60, marker="s", color="#D9762B", zorder=4)
    a.set_aspect("equal"); a.axis("off")
    r = fi.loc[fid]
    a.set_title(f"{r['name']} ({fid}): {int(r.DTs)} transformers, {r.kVA / 1000:.1f} MVA, {r.route_km:.1f} km", fontsize=9, loc="left")
    s = c[c.feeder == fid]; x = np.arange(len(s[s.strategy == "Uncontrolled"]))
    for st, cc in col.items():
        q = s[s.strategy == st]
        ax[i, 1].plot(np.arange(len(q)), q.line_loading_max_pct, color=cc, lw=2.4 if st != "No easy bikes" else 1.6, label=st)
        ax[i, 2].plot(np.arange(len(q)), q.vmin_lv_pu, color=cc, lw=2.4 if st != "No easy bikes" else 1.6)
    ax[i, 1].axhline(100, color="#222222", ls="--", lw=1); ax[i, 2].axhline(0.95, color="#222222", ls="--", lw=1); ax[i, 2].axhline(0.90, color="#999999", ls=":", lw=1)
    ax[i, 1].set_title("Highest 11 kV line loading (%)", fontsize=9, loc="left"); ax[i, 2].set_title("Lowest voltage at a transformer, 0.4 kV side (pu)", fontsize=9, loc="left")
    for a2 in ax[i, 1:]:
        tl = s[s.strategy == "Uncontrolled"].time.values
        a2.set_xticks(range(0, len(tl), 12)); a2.set_xticklabels(tl[::12], fontsize=8)
        a2.spines[["top", "right"]].set_visible(False); a2.grid(axis="y", color="#E5E5E5")
    ax[i, 2].set_ylim(0.88, 1.0)
h, l = ax[0, 1].get_legend_handles_labels(); fig.legend(h, l, frameon=False, fontsize=9, loc="upper right", ncol=4, bbox_to_anchor=(0.99, 0.925))
ax[0, 0].text(0.0, -0.08, "square = substation (OpenStreetMap); dots = DPDC transformers; lines = rebuilt route", transform=ax[0, 0].transAxes, fontsize=7.5, color="#555555")
fig.savefig(O + "fig_feeder_powerflow.png"); print("ok")
