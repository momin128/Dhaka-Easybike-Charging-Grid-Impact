"""Analyse the synthetic MATSim easy-bike run (matsim/run2, schedule-calibrated) for the SimWrapper dashboards.

Writes output/matsim/*: run info, trips, traffic per link and per road type, stuck agents, trip origin/destination
points (lon/lat), charging profile vs the survey-based model, plug-in times and state of charge, charging per thana.

Scaling: the run is a 1 % sample of 1.8 million active easy bikes (2 million x 0.9 share charging per day;
see src/matsim_build_plans.py), so counts and energy are multiplied by 100. Grid power = battery power / 0.80
(charger efficiency, ASSUMPTION used in src/easybike_survey_model.py). The road network carries the sample at full
capacity (no congestion feedback); volume/capacity is reported for information only.
Run:  python src/matsim_analysis.py
"""
import gzip, math, os, re, xml.etree.ElementTree as ET
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(ROOT, "matsim", os.environ.get("MATSIM_RUN", "run2"))   # run2 = schedule-calibrated (src/matsim_calibrate_schedule.py); run1 = first run
OUT = os.path.join(ROOT, "output", "matsim"); os.makedirs(OUT, exist_ok=True)
SCALE, ETA, PCE = 100.0, 0.80, 0.5


def utm46_to_wgs(x, y):
    """Inverse UTM zone 46N (EPSG:32646 -> WGS84), Snyder (1987) USGS PP 1395 series formulas."""
    a, f, k0 = 6378137.0, 1 / 298.257223563, 0.9996
    e2 = f * (2 - f); ep2 = e2 / (1 - e2); lon0 = math.radians(93.0)
    x = np.asarray(x, float) - 500000.0; y = np.asarray(y, float)
    m = y / k0; mu = m / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p1 = mu + (3 * e1 / 2 - 27 * e1 ** 3 / 32) * np.sin(2 * mu) + (21 * e1 ** 2 / 16 - 55 * e1 ** 4 / 32) * np.sin(4 * mu) \
        + (151 * e1 ** 3 / 96) * np.sin(6 * mu)
    n1 = a / np.sqrt(1 - e2 * np.sin(p1) ** 2); t1 = np.tan(p1) ** 2; c1 = ep2 * np.cos(p1) ** 2
    r1 = a * (1 - e2) / (1 - e2 * np.sin(p1) ** 2) ** 1.5; d = x / (n1 * k0)
    lat = p1 - (n1 * np.tan(p1) / r1) * (d ** 2 / 2 - (5 + 3 * t1 + 10 * c1 - 4 * c1 ** 2 - 9 * ep2) * d ** 4 / 24
                                         + (61 + 90 * t1 + 298 * c1 + 45 * t1 ** 2 - 252 * ep2 - 3 * c1 ** 2) * d ** 6 / 720)
    lon = lon0 + (d - (1 + 2 * t1 + c1) * d ** 3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1 ** 2 + 8 * ep2 + 24 * t1 ** 2) * d ** 5 / 120) / np.cos(p1)
    return np.degrees(lon), np.degrees(lat)


def hhmm(s):
    s = int(s) % 86400
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}"


# ---------- network ----------
root = ET.parse(gzip.open(os.path.join(RUN, "output_network.xml.gz"))).getroot()
nodes = {n.get("id"): (float(n.get("x")), float(n.get("y"))) for n in root.iter("node")}
links = []
for l in root.iter("link"):
    typ = ""
    for at in l.iter("attribute"):
        if at.get("name") == "type": typ = at.text or ""
    links.append((l.get("id"), l.get("from"), l.get("to"), float(l.get("length")), float(l.get("capacity")), float(l.get("freespeed")), typ))
net = pd.DataFrame(links, columns=["link_id", "from", "to", "length_m", "capacity_veh_h", "freespeed_ms", "road_type"]).set_index("link_id")
print("links", len(net))

# ---------- events: link entries per hour, stuck, missing energy ----------
rx_t = re.compile(r'time="([0-9.]+)"'); rx_l = re.compile(r'link="([^"]+)"'); rx_p = re.compile(r'person="([^"]+)"')
enter = {}; stuck = []; empty = {}
with gzip.open(os.path.join(RUN, "output_events.xml.gz"), "rt", encoding="utf-8") as f:
    for line in f:
        if 'type="entered link"' in line:
            h = int(float(rx_t.search(line).group(1)) // 3600)
            key = (rx_l.search(line).group(1), h); enter[key] = enter.get(key, 0) + 1
        elif 'type="stuckAndAbort"' in line:
            stuck.append((rx_p.search(line).group(1), float(rx_t.search(line).group(1)), (rx_l.search(line) or [None, ""])[1] if rx_l.search(line) else ""))
        elif 'type="missing_energy"' in line:
            v = re.search(r'vehicle="([^"]+)"', line).group(1)
            if v not in empty: empty[v] = (float(rx_t.search(line).group(1)), rx_l.search(line).group(1))
vol = pd.Series(enter).rename("n").reset_index(); vol.columns = ["link_id", "hour", "n"]

agents = pd.read_csv(os.path.join(ROOT, "data", "matsim", "agents.csv")).set_index("id")

# ---------- traffic per link (daily, peak hour) ----------
daily = vol.groupby("link_id").n.sum() * SCALE
peak = vol.groupby("link_id").n.max() * SCALE
tr = net.join(daily.rename("easybikes_per_day")).join(peak.rename("easybikes_peak_hour")).fillna({"easybikes_per_day": 0, "easybikes_peak_hour": 0})
tr["vc_peak_hour"] = (tr.easybikes_peak_hour * PCE / tr.capacity_veh_h).round(2)
tr["veh_km_per_day"] = tr.easybikes_per_day * tr.length_m / 1000
# map file: both directions summed into one line per node pair, only used links
tr["pair"] = [tuple(sorted(p)) for p in zip(tr["from"], tr["to"])]
used = tr[tr.easybikes_per_day > 0]
grp = used.groupby("pair").agg(easybikes_per_day=("easybikes_per_day", "sum"), vc_peak_hour=("vc_peak_hour", "max"),
                               road_type=("road_type", "first")).reset_index()
fx, fy = zip(*[nodes[p[0]] for p in grp.pair]); tx, ty = zip(*[nodes[p[1]] for p in grp.pair])
flon, flat = utm46_to_wgs(fx, fy); tlon, tlat = utm46_to_wgs(tx, ty)
grp["id"] = ["L%d" % i for i in range(len(grp))]
feats = ['{"type":"Feature","properties":{"id":"%s"},"geometry":{"type":"LineString","coordinates":[[%.5f,%.5f],[%.5f,%.5f]]}}'
         % (i, a, b, c, d) for i, a, b, c, d in zip(grp.id, flon, flat, tlon, tlat)]
open(os.path.join(OUT, "links.geojson"), "w").write('{"type":"FeatureCollection","features":[' + ",".join(feats) + "]}")
grp["vc_peak_hour"] = grp.vc_peak_hour.replace(np.inf, 99).fillna(0)  # 5 links have zero capacity (inf); text values make SimWrapper list every value in the legend
grp[["id", "road_type", "easybikes_per_day", "vc_peak_hour"]].round(2).to_csv(os.path.join(OUT, "links.csv"), index=False)

# per road type and hour
vh = vol.join(net[["length_m", "capacity_veh_h", "road_type"]], on="link_id")
vh["vkm"] = vh.n * SCALE * vh.length_m / 1000
rt_hour = vh.pivot_table(index="hour", columns="road_type", values="vkm", aggfunc="sum").fillna(0).reindex(range(0, 40), fill_value=0)
rt_hour.index = [f"{h % 24:02d}:00" + (" (+1)" if h >= 24 else "") for h in rt_hour.index]
rt_hour.round(0).rename_axis("hour").to_csv(os.path.join(OUT, "vkm_by_road_type_hour.csv"))
rt = tr.groupby("road_type").agg(network_km=("length_m", lambda x: x.sum() / 1000), easybike_km_per_day=("veh_km_per_day", "sum"),
                                 links_over_capacity_peak=("vc_peak_hour", lambda x: int((x > 1).sum()))).round(0)
rt["share_of_km_pct"] = (100 * rt.easybike_km_per_day / rt.easybike_km_per_day.sum()).round(1)
rt.reset_index().to_csv(os.path.join(OUT, "traffic_by_road_type.csv"), index=False)

# ---------- legs / trips (one row per car leg; the overnight garage stay splits the day) ----------
legs = pd.read_csv(os.path.join(RUN, "output_legs.csv.gz"), sep=";")
legs = legs[legs["mode"] == "car"].copy()
legs["dep_s"] = pd.to_timedelta(legs.dep_time).dt.total_seconds(); legs["tt_s"] = pd.to_timedelta(legs.trav_time).dt.total_seconds()
legs["km"] = legs.distance / 1000
bins = [0, 1, 2, 3, 4, 5, 7, 10, 1e9]; lab = ["0-1", "1-2", "2-3", "3-4", "4-5", "5-7", "7-10", "10+"]
dist = pd.cut(legs.km, bins, labels=lab, right=False).value_counts().reindex(lab)
pd.DataFrame({"distance_km": lab, "trips_full_fleet": (dist.values * SCALE).astype(int),
              "share_pct": (100 * dist.values / dist.sum()).round(1)}).to_csv(os.path.join(OUT, "trip_distance.csv"), index=False)
dh = (legs.dep_s // 3600).astype(int).value_counts().reindex(range(0, 40), fill_value=0)
pd.DataFrame({"hour": [f"{h % 24:02d}:00" + (" (+1)" if h >= 24 else "") for h in dh.index],
              "departures_full_fleet": (dh.values * SCALE).astype(int)}).to_csv(os.path.join(OUT, "departures_by_hour.csv"), index=False)
per = legs.groupby("person").agg(km=("km", "sum"), h=("tt_s", lambda x: x.sum() / 3600), trips=("km", "size"))
trip_stats = pd.DataFrame([
    ["Easy bikes simulated (1 % sample)", len(agents)],
    ["Easy bikes represented", int(len(agents) * SCALE)],
    ["Trips per easy bike per day (mean)", round(per.trips.mean(), 1)],
    ["Trip length, mean (km)", round(legs.km.mean(), 2)],
    ["Trip length, median (km)", round(legs.km.median(), 2)],
    ["Distance per easy bike per day, mean (km)", round(per.km.mean(), 1)],
    ["Distance per easy bike per day, 5-95 % (km)", f"{per.km.quantile(.05):.0f}-{per.km.quantile(.95):.0f}"],
    ["Driving time per easy bike per day, mean (h)", round(per.h.mean(), 1)],
    ["Average driving speed (km/h)", round(legs.distance.sum() / legs.tt_s.sum() * 3.6, 1)],
    ["Easy-bike km per day, full fleet (million km)", round(legs.km.sum() * SCALE / 1e6, 1)],
], columns=["Indicator", "Value"])
trip_stats.to_csv(os.path.join(OUT, "trip_stats.csv"), index=False)

# trip origin/destination points (lon/lat) for hexagon maps
slon, slat = utm46_to_wgs(legs.start_x, legs.start_y); elon, elat = utm46_to_wgs(legs.end_x, legs.end_y)
od = pd.DataFrame({"start_x": slon.round(5), "start_y": slat.round(5), "end_x": elon.round(5), "end_y": elat.round(5),
                   "dep_hour": (legs.dep_s // 3600).astype(int) % 24, "km": legs.km.round(2)})
od.to_csv(os.path.join(OUT, "trips_od.csv.gz"), index=False, compression="gzip")

# ---------- stuck agents and vehicles that ran out of energy ----------
st = pd.DataFrame(stuck, columns=["person", "time_s", "link"])
st["thana"] = st.person.map(agents.thana)
ch = pd.read_csv(os.path.join(RUN, "ev_charging_activities.csv.gz"), sep=";")
first_plug = {}
with gzip.open(os.path.join(RUN, "output_events.xml.gz"), "rt", encoding="utf-8") as f:
    for line in f:
        if 'type="energy_charged"' in line:
            v = re.search(r'vehicle="([^"]+)"', line).group(1)
            if v not in first_plug:
                first_plug[v] = float(rx_t.search(line).group(1)) - 300  # first 5-min charging step ends 300 s after plug-in
plug = pd.Series(first_plug, name="plug_in_s")
never_home = sorted(set(agents.index) - set(plug.index))
late = plug[plug > 26 * 3600]
stuck_tbl = pd.DataFrame([
    ["Easy bikes simulated", len(agents)],
    ["Did not finish the day before 16:00 next day (stuck at simulation end)", len(st)],
    ["Never reached the garage", len(never_home)],
    ["Came home after 02:00", int(len(late))],
    ["Battery ran empty during the day (needs a top-up)", len(empty)],
    ["Battery ran empty, share (%)", round(100 * len(empty) / len(agents), 1)],
], columns=["Indicator", "Easy bikes (1 % sample)"])
stuck_tbl.to_csv(os.path.join(OUT, "stuck_summary.csv"), index=False)
emp = pd.DataFrame([(v, t, agents.thana.get(v)) for v, (t, l) in empty.items()], columns=["vehicle", "time_s", "thana"])
eh = (emp.time_s // 3600).astype(int).value_counts().reindex(range(6, 40), fill_value=0)
pd.DataFrame({"hour": [f"{h % 24:02d}:00" + (" (+1)" if h >= 24 else "") for h in eh.index],
              "battery_ran_empty": eh.values}).to_csv(os.path.join(OUT, "empty_by_hour.csv"), index=False)
th = agents.groupby("thana").size().rename("easybikes_sample").to_frame()
th["ran_empty"] = emp.groupby("thana").size(); th["stuck"] = st.groupby("thana").size()
th["km_per_day_mean"] = per.join(agents.thana, how="left").groupby("thana").km.mean().round(1)
th = th.fillna(0)
th["ran_empty_pct"] = (100 * th.ran_empty / th.easybikes_sample).round(1)

# ---------- charging ----------
prof = pd.read_csv(os.path.join(RUN, "charging_profile.csv"))
prof["grid_MW_full_fleet"] = prof.battery_kw * SCALE / ETA / 1000
prof["t"] = prof.bin_start_s
# compare on 15-min clock with the survey-based model (output/dash/load_day.csv, 2 million vehicles)
q = (prof.t // 900).astype(int)
m15 = prof.groupby(q).grid_MW_full_fleet.mean()
clock = pd.Series(m15.values, index=(m15.index * 900) % 86400).groupby(level=0).sum()  # fold the next morning onto the clock
base = pd.read_csv(os.path.join(ROOT, "output", "dash", "load_day.csv"))
base["s"] = [int(h) * 3600 + int(m) * 60 for h, m in (t.split(":") for t in base.time)]
cmp_ = pd.DataFrame({"time": [hhmm(s) for s in range(0, 86400, 900)],
                     "Agent model (MATSim)": [round(clock.get(s, 0.0), 1) for s in range(0, 86400, 900)]})
cmp_ = cmp_.merge(base[["time", "2 million vehicles"]].rename(columns={"2 million vehicles": "Survey-based model"}), on="time", how="left")
# start the day at 12:00 so the night is in one piece
cmp_ = pd.concat([cmp_.iloc[48:], cmp_.iloc[:48]])
cmp_.to_csv(os.path.join(OUT, "charging_compare.csv"), index=False)

# plug-in time distribution vs survey arrival curve (mix of A and B, src/easybike_survey_model.py)
pin = ((plug % 86400) // 1800 * 1800)
pc = pin.value_counts(normalize=True).sort_index()
A = [(19, 0), (19.5, .2), (20.5, .2), (21.5, .5), (22, 1)]; B = [(19, 0), (19.5, .2), (20.5, .4), (21.5, .9), (22, 1)]
cdf = lambda k, h: np.interp(h, [x for x, _ in k], [y for _, y in k])
rows = []
for s in range(12 * 3600, 36 * 3600, 1800):
    h0, h1 = s / 3600, (s + 1800) / 3600
    survey = 0.5 * (cdf(A, h1) - cdf(A, h0)) + 0.5 * (cdf(B, h1) - cdf(B, h0))
    rows.append([hhmm(s), round(100 * pc.get(s % 86400, 0.0), 2), round(100 * survey, 2)])
pd.DataFrame(rows, columns=["time", "Agent model plug-in (%)", "Survey arrivals (%)"]).to_csv(os.path.join(OUT, "plugin_compare.csv"), index=False)

soc = (ch.start_charge_kWh / 8.4 * 100).clip(0, 100)
sb = pd.cut(soc, range(0, 101, 10), right=False, include_lowest=True).value_counts().sort_index()
pd.DataFrame({"soc_at_plug_in_pct": [f"{i}-{i + 10}" for i in range(0, 100, 10)], "easybikes": sb.values}).to_csv(os.path.join(OUT, "soc_at_plugin.csv"), index=False)

tb = pd.read_csv(os.path.join(RUN, "charging_by_thana.csv"))
tb["grid_kW"] = tb.battery_kwh * 3600 / 300 / ETA
th["energy_MWh_full_fleet"] = (tb.groupby("thana").battery_kwh.sum() * SCALE / ETA / 1000).round(1)
th["peak_MW_full_fleet"] = (tb.groupby(["thana", "bin_start_s"]).grid_kW.sum().groupby("thana").max() * SCALE / 1000).round(1)
th = th.fillna(0).reset_index()
th.to_csv(os.path.join(OUT, "thanas_agent.csv"), index=False)

pk = prof.grid_MW_full_fleet.idxmax()
info = pd.DataFrame([
    ["Model", "MATSim 2025 with the ev contrib, synthetic easy-bike agents (not validated)"],
    ["Sample", f"{len(agents):,} agents = 1 % of 1.8 million easy bikes charging per day"],
    ["Road network", f"OpenStreetMap primary to living street, {len(net):,} links, {net.length_m.sum() / 1000:,.0f} km (one direction each)"],
    ["Distance per easy bike per day (km)", round(per.km.mean(), 1)],
    ["Easy bikes that charged at the garage", f"{len(plug):,} of {len(agents):,}"],
    ["Plug-in time, median", hhmm(plug.median())],
    ["Grid peak, full fleet (MW)", round(prof.grid_MW_full_fleet.max(), 0)],
    ["Time of grid peak", hhmm(prof.t[pk])],
    ["Grid energy per day, full fleet (MWh)", round(prof.battery_kwh.sum() * SCALE / ETA / 1000, 0)],
    ["Survey-based model, 2 million vehicles: peak (MW) / time / energy (MWh)", "2,282 / 23:13 / 16,776"],
], columns=["Item", "Value"])
info.to_csv(os.path.join(OUT, "run_info.csv"), index=False)
print(info.to_string(index=False)); print(stuck_tbl.to_string(index=False)); print(trip_stats.to_string(index=False)); print(rt)
