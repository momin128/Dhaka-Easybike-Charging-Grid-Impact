"""Prototype grid-impact study of easy-bike charging on a TEST feeder (pandapower).

This does NOT model a real Dhaka feeder: DPDC/DESCO feeder data are not public.
It uses the IEEE 33-bus distribution test feeder (Baran & Wu 1989, 12.66 kV,
pandapower.networks.case33bw) as a stand-in for an 11 kV Dhaka feeder.

Inputs (all from this project):
  output/profiles_15min.csv        city-wide easy-bike charging profiles (MW) per scenario
  output/summary.csv               vehicles charging per night (1.8 million, central case)
  output/grid_comparison_hourly.csv  PGCB national hourly demand -> shape of the base load

ASSUMPTIONS (marked, to be replaced with DPDC/DESCO data):
  - base load of the feeder follows the national hourly shape, peak = case33bw nominal load
  - easy-bike chargers run at power factor 0.95
  - planning voltage limit 0.95 pu, emergency limit 0.90 pu
  - garages are spread over the feeder in proportion to existing load ("spread"),
    or concentrated on the far end of the main branch, buses 12-17 ("far end")

Outputs: output/grid_impact/*.csv and *.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn

IN = os.environ.get("IN", "output")                 # model output folder (output = assumed timing, output/survey_model = survey-based)
OUT = os.environ.get("OUT", "output/grid_impact")
os.makedirs(OUT, exist_ok=True)
PF = 0.95
QF = np.tan(np.arccos(PF))

prof = pd.read_csv(f"{IN}/profiles_15min.csv")
summ = pd.read_csv(f"{IN}/summary.csv").set_index("key")["value"]
n_city = float(summ["vehicles_charging_per_night"])          # 1.8 million
prof["hour"] = prof["time"].str.slice(0, 2).astype(int)
hourly = prof.groupby("hour").mean(numeric_only=True)          # MW, city-wide
SCEN = {
    "uncontrolled": "uncontrolled_MW",
    "plug-in by 21:00": "plug_in_by_21_MW",              # assumed-timing model only
    "timer from 23:00": "timer_from_23h_MW",            # survey-based model only
    "faster 8 h chargers": "faster_8h_chargers_MW",
    "30 % to daytime solar hubs": "solar_hubs_30pct_MW",
}
SCEN = {k: v for k, v in SCEN.items() if v in prof.columns}
# kW per charging vehicle, by hour
per_veh_kw = {s: hourly[c].values * 1000.0 / n_city for s, c in SCEN.items()}

nat = pd.read_csv("output/grid_comparison_hourly.csv").sort_values("hour")
shape = (nat["national_demand_MW"] / nat["national_demand_MW"].max()).values  # 24 values, max 1

base = pn.case33bw()
p0 = base.load.p_mw.copy()
q0 = base.load.q_mvar.copy()
w_spread = (p0 / p0.sum()).values
far_buses = [12, 13, 14, 15, 16, 17]
w_far = np.array([1.0 / len(far_buses) if b in far_buses else 0.0 for b in base.load.bus])


def run_day(n_veh, scen, weights):
    """Run 24 hourly power flows; return per-hour min voltage, head MW, losses."""
    rows = []
    for h in range(24):
        net = base
        ev_mw = n_veh * per_veh_kw[scen][h] / 1000.0
        net.load["p_mw"] = p0.values * shape[h] + ev_mw * weights
        net.load["q_mvar"] = q0.values * shape[h] + ev_mw * weights * QF
        try:
            pp.runpp(net, numba=False, max_iteration=30)
        except pp.LoadflowNotConverged:  # voltage collapse: feeder cannot carry this load
            rows.append({"hour": h, "ev_MW": ev_mw, "vmin_pu": np.nan, "vmin_bus": -1,
                         "head_MW": np.nan, "loss_MW": np.nan})
            continue
        rows.append({
            "hour": h, "ev_MW": ev_mw,
            "vmin_pu": net.res_bus.vm_pu.min(),
            "vmin_bus": int(net.res_bus.vm_pu.idxmin()),
            "head_MW": float(net.res_ext_grid.p_mw.iloc[0]),
            "loss_MW": float(net.res_line.pl_mw.sum()),
        })
    return pd.DataFrame(rows)


# 1) daily profiles at one illustrative size: 2,000 vehicles on the feeder (ASSUMPTION)
N_ILLU = 2000
days = []
for s in SCEN:
    for lay, w in (("spread", w_spread), ("far end", w_far)):
        df = run_day(N_ILLU, s, w)
        df["scenario"], df["layout"], df["vehicles"] = s, lay, N_ILLU
        days.append(df)
df0 = run_day(0, "uncontrolled", w_spread)
df0["scenario"], df0["layout"], df0["vehicles"] = "no easy bikes", "-", 0
days = pd.concat([df0] + days, ignore_index=True)
days.to_csv(f"{OUT}/daily_2000_vehicles.csv", index=False)

# 2) hosting-capacity sweep: worst-hour voltage vs number of vehicles
sweep = []
for s in SCEN:
    for lay, w in (("spread", w_spread), ("far end", w_far)):
        for n in range(0, 5001, 250):
            df = run_day(n, s, w)
            sweep.append({"scenario": s, "layout": lay, "vehicles": n,
                          "worst_vmin_pu": df.vmin_pu.min() if df.vmin_pu.notna().all() else np.nan,
                          "worst_hour": int(df.loc[df.vmin_pu.fillna(-1).idxmin(), "hour"]),
                          "peak_head_MW": df.head_MW.max(),
                          "daily_loss_MWh": df.loss_MW.sum()})
sweep = pd.DataFrame(sweep)
sweep.to_csv(f"{OUT}/hosting_sweep.csv", index=False)


def first_below(g, lim):
    bad = g[(g.worst_vmin_pu < lim) | g.worst_vmin_pu.isna()]
    return int(bad.vehicles.min()) if len(bad) else None


host = []
for (s, lay), g in sweep.groupby(["scenario", "layout"]):
    host.append({"scenario": s, "layout": lay,
                 "vehicles_until_below_0.90pu": first_below(g, 0.90),
                 "worst_vmin_at_2000": float(g[g.vehicles == 2000].worst_vmin_pu.iloc[0]),
                 "peak_head_MW_at_2000": float(g[g.vehicles == 2000].peak_head_MW.iloc[0])})
host = pd.DataFrame(host)
host.to_csv(f"{OUT}/hosting_summary.csv", index=False)
print(host.to_string(index=False))
print("no easy bikes: worst vmin", round(df0.vmin_pu.min(), 3), "peak head MW", round(df0.head_MW.max(), 2))

# figures
cols = {"uncontrolled": "#A84B0F", "plug-in by 21:00": "#2B4FD6", "timer from 23:00": "#2B4FD6",
        "faster 8 h chargers": "#6B3FA0", "30 % to daytime solar hubs": "#1F6E54"}
fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
ax[0].plot(df0.hour, df0.head_MW, color="#888", lw=2, label="no easy bikes")
for s in SCEN:
    d = days[(days.scenario == s) & (days.layout == "spread")]
    ax[0].plot(d.hour, d.head_MW, color=cols[s], lw=2, label=s)
ax[0].set_title("Feeder-head load, 2,000 easy bikes on the feeder")
ax[0].set_xlabel("hour"); ax[0].set_ylabel("MW"); ax[0].set_xticks(range(0, 24, 3)); ax[0].legend(fontsize=8)
ax[1].plot(df0.hour, df0.vmin_pu, color="#888", lw=2, label="no easy bikes")
for s in SCEN:
    d = days[(days.scenario == s) & (days.layout == "far end")]
    ax[1].plot(d.hour, d.vmin_pu, color=cols[s], lw=2, label=s)
ax[1].axhline(0.95, color="k", ls=":", lw=1); ax[1].axhline(0.90, color="k", ls="--", lw=1)
ax[1].set_title("Lowest bus voltage, garages at the far end")
ax[1].set_xlabel("hour"); ax[1].set_ylabel("pu"); ax[1].set_xticks(range(0, 24, 3))
for a in ax:
    a.grid(alpha=.3)
fig.suptitle("IEEE 33-bus TEST feeder, not a Dhaka feeder (illustrative)", fontsize=10)
fig.tight_layout(); fig.savefig(f"{OUT}/fig_daily_2000.png", dpi=150)

fig, ax = plt.subplots(figsize=(7, 4.4))
for s in SCEN:
    for lay, ls in (("spread", "-"), ("far end", "--")):
        g = sweep[(sweep.scenario == s) & (sweep.layout == lay)]
        ax.plot(g.vehicles, g.worst_vmin_pu, ls, color=cols[s], lw=2,
                label=f"{s}, {lay}")
ax.axhline(0.95, color="k", ls=":", lw=1); ax.axhline(0.90, color="k", ls="--", lw=1)
ax.set_xlabel("easy bikes charging on the feeder"); ax.set_ylabel("worst-hour lowest voltage (pu)")
ax.set_title("How many easy bikes can a test feeder host?")
ax.grid(alpha=.3); ax.legend(fontsize=7, ncol=2)
fig.tight_layout(); fig.savefig(f"{OUT}/fig_hosting_sweep.png", dpi=150)
print("saved", OUT)
