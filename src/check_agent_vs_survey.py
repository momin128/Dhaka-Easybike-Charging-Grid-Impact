"""Consistency check of the MATSim agent model against the data it was built from (NOT independent validation).

Compares simulated plug-in times, distance, trips and energy with:
  Awal et al. (2019) survey of >200 easy bikes: share connected by 20:00, 21:00, 22:00 (data/plugin_share_awal2019.csv)
  Khan et al. (2022): about 100 km and 40 trips per day, 10 h on the road
  Das et al. (2025), citing Al-Amin & Sahabuddin (2023): 9.32 kWh from the grid per vehicle per day
Writes output/calibration/agent_consistency.csv.
"""
import os
import numpy as np, pandas as pd
R = lambda *p: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), *p)
e = pd.read_csv(R("matsim", "run2", "ev_charging_activities.csv.gz"), sep=None, engine="python")
a = pd.read_csv(R("data", "matsim", "agents.csv"))
ts = pd.read_csv(R("output", "matsim", "trip_stats.csv")).set_index("Indicator").Value
ri = pd.read_csv(R("output", "matsim", "run_info.csv")).set_index("Item").Value
n = len(a); h = e.start_time / 3600
rows = []
# survey shares are per clock hour (19-20 h: 20 %, 20-21 h: 20-40 %, 21-22 h: 50-90 %, 22-06 h: 100 %); both models
# read each hour's share at its midpoint (src/easybike_survey_model.py, ARR), so compare at 19:30, 20:30, 21:30 and 22:00
for clock, lo, hi in [(19.5, 20, 20), (20.5, 20, 40), (21.5, 50, 90), (22.0, 100, 100)]:
    share = 100 * (h <= clock).sum() / n
    lab = f"{int(clock):02d}:{int(round(clock % 1 * 60)):02d}"
    rows.append([f"Plugged in by {lab} (%)", round(share, 1), f"{lo}" if lo == hi else f"{lo}-{hi}", "Awal et al. 2019 (two tables)",
                 "inside" if lo - 5 <= share <= hi + 5 else "outside"])
late = 100 * (h > 22).sum() / n
rows.append(["Plugged in after 22:00 (%)", round(late, 1), "0", "Awal et al. 2019: all connected 22:00-06:00", "outside" if late > 5 else "inside"])
km = float(ts["Distance per easy bike per day, mean (km)"])
rows.append(["Distance per easy bike per day (km)", km, "about 100", "Khan et al. 2022", "inside" if 85 <= km <= 115 else "outside"])
tr = float(ts["Trips per easy bike per day (mean)"])
rows.append(["Trips per easy bike per day", tr, "about 40", "Khan et al. 2022", "inside" if 32 <= tr <= 48 else "outside"])
hrs = float(ts["Driving time per easy bike per day, mean (h)"])
rows.append(["Driving time per day (h)", hrs, "about 10 on the road (incl. waiting)", "Khan et al. 2022", "not comparable"])
en = float(ri["Grid energy per day, full fleet (MWh)"]) * 1000 / 1.8e6
rows.append(["Grid energy per vehicle-night (kWh)", round(en, 2), "9.32", "Das et al. 2025 citing Al-Amin & Sahabuddin 2023", "inside" if abs(en - 9.32) / 9.32 < 0.1 else "outside"])
out = pd.DataFrame(rows, columns=["Indicator", "Agent model", "Observed", "Source", "Agreement (within 5 points or 10-15 %)"])
os.makedirs(R("output", "calibration"), exist_ok=True)
out.to_csv(R("output", "calibration", "agent_consistency.csv"), index=False)
print(out.to_string(index=False))
