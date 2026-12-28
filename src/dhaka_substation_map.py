"""Map easy-bike charging peak per thana and assign it to the nearest OpenStreetMap substation.

Inputs:
  data/thanas.geojson                               42 city thana polygons (HDX, 2017)
  output/thana_results.csv                          modelled peak MW per thana (fleet 2 million, central case)
  raw/osm_power/dhaka_power_substations_overpass.json  OSM power=substation, fetched from Overpass (ODbL)

LIMITS (stated on the map):
  - OSM holds only part of Dhaka's substations; most tagged ones are 132/230 kV grid
    substations, very few 33/11 kV distribution substations. Feeders are not in OSM.
  - Nearest-substation assignment by thana centroid is a rough proxy, not the real
    supply area of each substation.
Outputs: output/grid_impact/substation_assignment.csv, fig_dhaka_substations.png
"""
import json
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon
import os
import pandas as pd

IN = os.environ.get("IN", "output")
OUT = os.environ.get("OUT", "output/grid_impact")
g = json.load(open("data/thanas.geojson", encoding="utf-8"))
res = pd.read_csv(f"{IN}/thana_results.csv").set_index("thana")
osm = json.load(open("raw/osm_power/dhaka_power_substations_overpass.json"))

subs = []
for e in osm["elements"]:
    t = e.get("tags", {})
    if t.get("power") != "substation":
        continue
    lat = e.get("lat", e.get("center", {}).get("lat"))
    lon = e.get("lon", e.get("center", {}).get("lon"))
    subs.append({"osm_id": f"{e['type']}/{e['id']}", "name": t.get("name", ""),
                 "operator": t.get("operator", ""), "voltage": t.get("voltage", ""),
                 "lat": lat, "lon": lon})
subs = pd.DataFrame(subs)


def rings(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"][0]]
    return [p[0] for p in geom["coordinates"]]


def centroid(ring):
    a = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        c = x0 * y1 - x1 * y0
        a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    a *= 0.5
    return cx / (6 * a), cy / (6 * a)


def dist_km(lat1, lon1, lat2, lon2):
    k = math.pi / 180
    x = (lon2 - lon1) * k * math.cos((lat1 + lat2) / 2 * k)
    y = (lat2 - lat1) * k
    return 6371 * math.hypot(x, y)


rows, patches, vals = [], [], []
for f in g["features"]:
    name = f["properties"].get("thana")
    rs = rings(f["geometry"])
    big = max(rs, key=len)
    cx, cy = centroid(big)
    mw = float(res.loc[name, "peak_MW_population"]) if name in res.index else 0.0
    d = subs.apply(lambda s: dist_km(cy, cx, s.lat, s.lon), axis=1)
    i = d.idxmin()
    rows.append({"thana": name, "peak_MW_2M": mw, "nearest_osm_substation": subs.loc[i, "osm_id"],
                 "substation_name": subs.loc[i, "name"], "distance_km": round(float(d[i]), 2)})
    for r in rs:
        patches.append(Polygon(r, closed=True)); vals.append(mw)

asg = pd.DataFrame(rows)
asg.to_csv(f"{OUT}/thana_to_substation.csv", index=False)
agg = asg.groupby("nearest_osm_substation").agg(peak_MW_2M=("peak_MW_2M", "sum"),
                                                 thanas=("thana", lambda s: "; ".join(s)))
subs = subs.merge(agg, left_on="osm_id", right_index=True, how="left").fillna({"peak_MW_2M": 0})
subs["peak_MW_1M"] = subs["peak_MW_2M"] / 2
subs.sort_values("peak_MW_2M", ascending=False).to_csv(f"{OUT}/substation_assignment.csv", index=False)
print(subs.sort_values("peak_MW_2M", ascending=False)[["name", "operator", "voltage", "peak_MW_2M"]].head(12).to_string(index=False))
print("substations:", len(subs), " with load assigned:", int((subs.peak_MW_2M > 0).sum()))

fig, ax = plt.subplots(figsize=(7, 10))
pc = PatchCollection(patches, cmap="YlOrBr", edgecolor="#777", linewidth=0.4)
pc.set_array(vals); ax.add_collection(pc)
cb = fig.colorbar(pc, ax=ax, shrink=0.5); cb.set_label("thana easy-bike peak, MW (2 M fleet; 1 M = half)")
s = subs
ax.scatter(s.lon, s.lat, s=20 + s.peak_MW_2M * 3, facecolor="none", edgecolor="#1F3A93", linewidth=1.4,
           label="OSM substation (ring size = assigned peak)")
for _, r in s[s.peak_MW_2M > 60].iterrows():
    ax.annotate(((r["name"] if r["name"] and r["name"].isascii() else "") or r["operator"] or r["osm_id"])[:22], (r.lon, r.lat), fontsize=7, xytext=(4, 4), textcoords="offset points")
ax.set_xlim(90.33, 90.52); ax.set_ylim(23.66, 23.90); ax.set_aspect(1 / math.cos(23.78 * math.pi / 180))
ax.set_title("Dhaka: modelled easy-bike charging peak by thana,\nassigned to the nearest OpenStreetMap substation", fontsize=11)
ax.text(0.01, 0.01, "Substations: OpenStreetMap (ODbL), incomplete - mostly 132/230 kV grid stations.\n"
        "Assignment by nearest thana centroid is a rough proxy for supply areas.",
        transform=ax.transAxes, fontsize=7, va="bottom")
ax.legend(loc="upper right", fontsize=7)
fig.tight_layout(); fig.savefig(f"{OUT}/fig_dhaka_substations.png", dpi=150)
print("saved")
