"""Energy-based reference profiles with the SAME nightly energy as the survey model (reviewer request).

The earlier assumed-timing model (src/easybike_model.py, 1,145 MW) used 7 kWh per vehicle and an 11 h charge, so it carried
10.9 GWh per night against 16.8 GWh in the survey model; it is not an equal-energy reference. Here every case uses
1.8 million vehicles charging (2 million x 0.9) x 9.32 kWh from the grid (Das et al. 2025; data/parameters.csv):
  flat_21_08        energy divided by the 11 h window 21:00-08:00, constant load
  uniform_21_24     plug-in spread evenly over 21:00-24:00 (CPD 2025: charging mostly after 9 PM), each vehicle at
                    constant power E/(08:00 - plug-in) until 08:00
  survey_constant   surveyed plug-in 19:00-22:00 and unplug 06:00-08:00 (Awal et al. 2019, mix of tables A and B),
                    constant power E/(unplug - plug-in)
Writes output/survey_model/equal_energy_reference.csv (15-min clock) and prints peak and energy.
"""
import os
import numpy as np, pandas as pd
R = lambda *p: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), *p)
N, E = 2.0e6 * 0.9, 9.32
t = np.arange(12 * 60, 36 * 60) / 60                         # 1-min axis, 12:00 to 12:00 next day


def load(starts, w_s, ends, w_e):
    L = np.zeros_like(t)
    for s, ws in zip(starts, w_s):
        for d, wd in zip(ends, w_e):
            m = (t >= s) & (t < d); L[m] += N * ws * wd * E / (d - s) / 1000
    return L


A = [(19, 0), (19.5, .2), (20.5, .2), (21.5, .5), (22, 1)]; B = [(19, 0), (19.5, .2), (20.5, .4), (21.5, .9), (22, 1)]
D = [(30, 1), (30.5, .6), (31.5, .3), (32, 0)]
q = np.linspace(19, 22, 181); cdf = 0.5 * np.interp(q, *zip(*A)) + 0.5 * np.interp(q, *zip(*B))
dq = np.linspace(30, 32, 121); pdp = -np.diff(np.interp(dq, *zip(*D)))
u = np.linspace(21, 24, 181)
cases = {"flat_21_08": np.where((t >= 21) & (t < 32), N * E / 11 / 1000, 0.0),
         "uniform_21_24": load((u[1:] + u[:-1]) / 2, np.full(180, 1 / 180), [32.0], [1.0]),
         "survey_constant": load((q[1:] + q[:-1]) / 2, np.diff(cdf), (dq[1:] + dq[:-1]) / 2, pdp)}
out = pd.DataFrame({"time": [f"{int(h % 24):02d}:{int(round(h % 1 * 60)):02d}" for h in t[::15]]})
for k, L in cases.items():
    out[f"{k}_MW"] = L.reshape(-1, 15).mean(axis=1).round(1)
    print(f"{k:16s} peak {L.max():7.0f} MW at {int(t[L.argmax()] % 24):02d}:{int(t[L.argmax()] % 1 * 60):02d}, energy {L.sum() / 60 / 1000:.1f} GWh")
out = pd.concat([out.iloc[48:], out.iloc[:48]]).sort_values("time")
out.to_csv(R("output", "survey_model", "equal_energy_reference.csv"), index=False)
