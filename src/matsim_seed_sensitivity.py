"""Full-profile comparison of the MATSim agent model with the survey-based model, for the main run and the seed runs.

Runs: matsim/run2 (plans seed 20261226, the paper's run) and matsim/seed_<k>/run2 (src/run_matsim_seeds.sh).
For each run: city load of the full fleet (x100 sample, /0.80 charger efficiency, as src/matsim_analysis.py) on a 15-min
clock, compared with the survey model (output/dash/load_day.csv, 2 million vehicles) from 17:00 to 09:00:
peak, peak time, energy, plug-in share by 22:00, share of batteries run empty, RMSE, largest gap and correlation.
Writes output/matsim/seed_sensitivity.csv and output/matsim/seed_profiles_15min.csv.
"""
import os, glob
import numpy as np, pandas as pd
R = lambda *p: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), *p)
SCALE, ETA = 100.0, 0.80
hh = lambda s: f"{int(s // 3600) % 24:02d}:{int(s % 3600 // 60):02d}"

base = pd.read_csv(R("output", "dash", "load_day.csv"))
base["s"] = [int(h) * 3600 + int(m) * 60 for h, m in (t.split(":") for t in base.time)]
sv = base.set_index("s")["2 million vehicles"]
night = [s % 86400 for s in range(17 * 3600, 33 * 3600, 900)]                  # 17:00 to 09:00

runs = [("20261226 (paper)", R("matsim", "run2"))]
for d in sorted(glob.glob(R("matsim", "seed_*", "run2"))):
    k = int(d.split("seed_")[1].split(os.sep)[0].split("/")[0]); runs.append((str(20261226 + k), d))
rows, prof = [], pd.DataFrame({"time": [hh(s) for s in night], "Survey-based model": [sv[s] for s in night]})
for seed, d in runs:
    if not os.path.exists(os.path.join(d, "charging_profile.csv")):
        continue
    p = pd.read_csv(os.path.join(d, "charging_profile.csv"))
    p["MW"] = p.battery_kw * SCALE / ETA / 1000
    m15 = p.groupby((p.bin_start_s // 900).astype(int)).MW.mean()
    clk = pd.Series(m15.values, index=(m15.index * 900) % 86400).groupby(level=0).sum()
    a = np.array([clk.get(s, 0.0) for s in night]); b = np.array([sv[s] for s in night])
    e = pd.read_csv(os.path.join(d, "ev_charging_activities.csv.gz"), sep=None, engine="python")
    plug = e.groupby("vehicle_id").start_time.min()
    dd = R("data", "matsim") if "seed_" not in d else R("data", "matsim_seed_" + d.replace("\\", "/").split("seed_")[1].split("/")[0])
    n_ag = len(pd.read_csv(os.path.join(dd, "agents.csv")))
    emp = pd.read_csv(os.path.join(d, "vehicles_ran_empty.csv"))
    pk = int(p.MW.idxmax())
    rows.append({"plans seed": seed, "agent peak (MW)": round(p.MW.max()), "peak time": hh(p.bin_start_s[pk]),
                 "energy (MWh)": round(p.battery_kw.sum() * 300 / 3600 * SCALE / ETA / 1000),
                 "plugged in by 22:00 (%)": round(100 * (plug <= 22 * 3600).sum() / n_ag, 1),
                 "batteries run empty (%)": round(100 * emp.vehicle.nunique() / n_ag, 1),
                 "RMSE 17-09 h vs survey (MW)": round(float(np.sqrt(((a - b) ** 2).mean()))),
                 "largest 15-min gap (MW)": round(float(np.abs(a - b).max())), "gap time": hh(night[int(np.abs(a - b).argmax())]),
                 "correlation": round(float(np.corrcoef(a, b)[0, 1]), 3),
                 "agent at 22:00 (MW)": round(clk.get(22 * 3600, 0.0)), "survey at 22:00 (MW)": round(sv[22 * 3600])})
    prof[f"Agent, seed {seed}"] = a.round(1)
out = pd.DataFrame(rows); out.to_csv(R("output", "matsim", "seed_sensitivity.csv"), index=False)
prof.to_csv(R("output", "matsim", "seed_profiles_15min.csv"), index=False)
print(out.to_string(index=False))
