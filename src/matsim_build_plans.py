"""Synthetic daily plans for the MATSim easy-bike model (input to src/BuildDhakaScenario.java).

Each agent is one easy bike that drives on this day. Sources:
  fleet 2 million x 90 % charging (data/parameters.csv, CPD 2025 Table 3) x SAMPLE;
  garage thana in proportion to Census 2022 population (data/thana_population.csv), random point inside the thana;
  leave the garage 06:00-08:00 and return 19:00-22:00: survey of >200 easy bikes (Awal et al. 2019; data/plugin_share_awal2019.csv);
  about 10 h on the road, about 40 passenger trips and about 100 km per day (Khan et al. 2022) -> ASSUMPTION: 25 vehicle legs of
  1.0-4.5 km straight-line length (about 90 km by road with a 1.3 detour factor), stops inside the 42 city thanas.
Next-morning departure (end of the charging activity) is drawn from the same survey.
Usage: python src/matsim_build_plans.py [sample=0.01] [seed=20261226]
Writes data/matsim/agents.csv and data/matsim/stops.csv (WGS84 lon/lat, times in seconds after midnight).
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
from shapely.geometry import Point, shape
from shapely.ops import unary_union
from shapely.prepared import prep

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = float(sys.argv[1]) if len(sys.argv) > 1 else 0.01
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 20261226
# DETOUR 2.0 and SPEED 18 km/h measured from MATSim fastest-path routes on the OSM network (test run, 200 agents);
# DMIN/DMAX shortened so the routed day is about 97 km (Khan et al. 2022 report about 100 km/day)
FLEET, SHARE, LEGS, DMIN, DMAX, DETOUR, SPEED_KMH = 2.0e6, 0.9, 25, 0.57, 2.55, 2.0, 18.0
OUT = os.environ.get("MATSIM_DATA", os.path.join(ROOT, "data", "matsim")); os.makedirs(OUT, exist_ok=True)   # MATSIM_DATA: other folder for seed runs
rng = np.random.default_rng(SEED)

tg = json.load(open(os.path.join(ROOT, "data", "thanas.geojson"), encoding="utf-8"))
polys = {f["properties"]["thana"]: shape(f["geometry"]).buffer(0) for f in tg["features"]}
city = prep(unary_union(list(polys.values())))
pop = pd.read_csv(os.path.join(ROOT, "data", "thana_population.csv")).set_index("thana")["pop"]
names = [t for t in pop.index if t in polys]
w = pop[names].values / pop[names].sum()

KX, KY = 101.9, 110.9          # km per degree lon / lat at 23.8 N


def point_in(poly):
    x0, y0, x1, y1 = poly.bounds
    while True:
        p = Point(rng.uniform(x0, x1), rng.uniform(y0, y1))
        if poly.contains(p):
            return p.x, p.y


def cdf_sample(knots, n):
    """Inverse-CDF sample from piecewise-linear (hour, cumulative share) knots."""
    h, c = zip(*knots)
    return np.interp(rng.uniform(0, 1, n), c, h) * 3600


# survey: departure 06-08 h (share still connected 1.0 / 0.6 / 0.3 / 0.0 at 06:00 / 06:30 / 07:30 / 08:00)
DEP = [(6.0, 0.0), (6.5, 0.4), (7.5, 0.7), (8.0, 1.0)]
# survey: plug-in, average of the two published tables (20 % by 19:30, 30 % by 20:30, 70 % by 21:30, 100 % by 22:00)
ARR = [(19.0, 0.0), (19.5, 0.20), (20.5, 0.30), (21.5, 0.70), (22.0, 1.0)]

n = int(round(FLEET * SHARE * SAMPLE))
garage_th = rng.choice(names, size=n, p=w)
dep1, ret, dep2 = cdf_sample(DEP, n), cdf_sample(ARR, n), cdf_sample(DEP, n) + 24 * 3600
agents, stops = [], []
for i in range(n):
    gx, gy = point_in(polys[garage_th[i]])
    x, y, pts = gx, gy, []
    for k in range(LEGS):
        for _ in range(50):
            d = rng.uniform(DMIN, DMAX); a = rng.uniform(0, 2 * math.pi)
            nx, ny = x + d * math.cos(a) / KX, y + d * math.sin(a) / KY
            if city.contains(Point(nx, ny)):
                break
        else:
            nx, ny = gx, gy
        pts.append((nx, ny, d)); x, y = nx, ny
    back = math.hypot((x - gx) * KX, (y - gy) * KY)
    road_km = DETOUR * (sum(p[2] for p in pts) + back)
    drive_s = road_km / SPEED_KMH * 3600
    dwell = max(60.0, (ret[i] - dep1[i] - drive_s) / LEGS)
    for k, (sx, sy, _) in enumerate(pts):
        stops.append((f"eb{i}", k, round(sx, 6), round(sy, 6), round(dwell)))
    agents.append((f"eb{i}", garage_th[i], round(gx, 6), round(gy, 6), round(dep1[i]), round(ret[i]), round(dep2[i]), round(road_km, 1)))
pd.DataFrame(agents, columns=["id", "thana", "lon", "lat", "dep1_s", "target_return_s", "dep2_s", "est_road_km"]).to_csv(os.path.join(OUT, "agents.csv"), index=False)
pd.DataFrame(stops, columns=["id", "seq", "lon", "lat", "dwell_s"]).to_csv(os.path.join(OUT, "stops.csv"), index=False)
print(f"{n} agents (sample {SAMPLE}), {len(stops)} stops; estimated road km per vehicle: mean {np.mean([a[7] for a in agents]):.1f}")
