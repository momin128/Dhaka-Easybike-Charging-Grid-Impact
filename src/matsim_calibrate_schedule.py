"""Schedule calibration of the agent model: make each simulated easy bike come home at its surveyed return time.

The plans (src/matsim_build_plans.py) set stop dwell times from an estimated driving time. Routed trips on the real
network take longer for many agents, so in the first run they came home 0.9 h late on average (median 0.6 h) and 36 %
plugged in after 22:00, although the survey (Awal et al. 2019) has every vehicle connected by 22:00.
This script reads a finished run, measures each agent's lateness (first plug-in time minus planned return) and spreads
the correction over that agent's 25 stops: dwell_new = max(60 s, dwell - lateness / 25). Early agents get longer dwells.
Agents with no charging session (did not reach the garage) get the 90th-percentile correction.
Usage: python src/matsim_calibrate_schedule.py matsim/run1      -> rewrites data/matsim/stops.csv (backup stops_<run>.csv)
"""
import os, sys, shutil
import numpy as np, pandas as pd
R = lambda *p: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), *p)
run = sys.argv[1]
D = os.environ.get("MATSIM_DATA", R("data", "matsim"))   # MATSIM_DATA: other folder for seed runs
st = os.path.join(D, "stops.csv")
shutil.copy(st, os.path.join(D, f"stops_before_{os.path.basename(run)}_correction.csv"))
e = pd.read_csv(R(run, "ev_charging_activities.csv.gz"), sep=None, engine="python")
ag = pd.read_csv(os.path.join(D, "agents.csv")).set_index("id")
late = (e.groupby("vehicle_id").start_time.min() - ag.target_return_s).reindex(ag.index)
fill = late.quantile(0.9)
print(f"lateness before (h): mean {late.mean()/3600:.2f}, median {late.median()/3600:.2f}, missing {late.isna().sum()} -> {fill/3600:.2f} h")
late = late.fillna(fill)
s = pd.read_csv(st)
legs = s.groupby("id").seq.transform("count")
s["dwell_s"] = (s.dwell_s - s.id.map(late) / legs).clip(lower=60).round()
s.to_csv(st, index=False)
print("new dwell (min): mean", round(s.dwell_s.mean() / 60, 1), "; at the 60 s floor:", int((s.dwell_s <= 60).sum()), "stops")
