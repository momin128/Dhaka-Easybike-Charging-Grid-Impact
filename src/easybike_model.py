"""Open-data charging-load model for battery three-wheelers (easy-bikes / battery rickshaws) in Dhaka city.

Usage (from the repository root):  python src/easybike_model.py
       FLEET=1e6 OUT=output/fleet_1M python src/easybike_model.py   (comparison run with another central fleet)
Inputs : data/thanas.csv (src/BuildZones.java), data/dhaka_ward_population_2022_citypopulation.csv,
         raw/grid/pgcb/PGCB_date_power_demand.xlsx, raw/grid/DESCO_*_daily_demand_Mendeley.csv
Outputs: data/parameters.csv, data/thana_population.csv, output/*.csv (profiles, thana results, uncertainty,
         grid comparison), output/summary.csv

No travel-survey data is used: the fleet is allocated to thanas by a key (population, or local-street length),
and every vehicle charges once per night in a garage. All values without a document source are ASSUMPTIONS and are
labelled so in data/parameters.csv.
"""
import csv, os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, "data", *p)
FLEET = float(os.environ.get("FLEET", "2e6"))                     # central fleet; 2 million = CPD 2025 Table 3
OUT = os.environ.get("OUT", "output")
O = lambda *p: os.path.join(ROOT, OUT, *p)
os.makedirs(O(), exist_ok=True)
CPD = "CPD 2025, Electric Three-Wheelers in Urban Transport Networks (raw/reports/CPD_2026_...pdf)"

# ---------------------------------------------------------------- parameters (value, low, high, unit, source)
P = {
    "fleet":        (FLEET, 0.5e6, 2.0e6, "vehicles", f"{CPD}: 0.5-1 million rickshaws in operation (city corporations, sec. 4.7.1); about 2 million E3Ws inside Dhaka (Table 3). Central value {FLEET/1e6:g} million" + (" = CPD Table 3" if FLEET == 2e6 else " = ASSUMPTION (comparison run)")),
    "kwh":          (7.0, 4.0, 12.0, "kWh from the grid per vehicle per night", f"{CPD}: 10-12 kWh per full charge (p. 15, Rangpur); batteries 48 V 58-120 Ah (rickshaw) to 60 V 120 Ah (easy-bike) = 2.8-7.2 kWh (Table 7). Central 7 kWh = ~5.5 kWh battery / 0.8 charger+battery efficiency = ASSUMPTION"),
    "hours":        (11.0, 10.0, 13.0, "h per full charge", f"{CPD}: 10-12 h (p. 32) and 12-13 h (p. 15)"),
    "share":        (0.9, 0.8, 1.0, "share of fleet charging on a given night", "ASSUMPTION"),
    "start_from":   (21.0, 21.0, 21.0, "h, earliest garage plug-in", f"{CPD}: charging mostly after 9 PM (p. 32, Khulna)"),
    "start_to":     (24.0, 23.0, 25.0, "h, latest plug-in (uniform spread)", "ASSUMPTION"),
    "depart":       (8.0, 7.0, 9.0, "h next morning, vehicle leaves the garage", "ASSUMPTION"),
    "tariff_flat":  (9.62, 9.62, 9.62, "BDT/kWh", f"{CPD}: tariffs BDT 9.62 per unit flat to 12.14 per unit peak (p. 34, Figure 20)"),
    "tariff_peak":  (12.14, 12.14, 12.14, "BDT/kWh", f"{CPD}: p. 34, Figure 20; peak window 17:00-23:00 = ASSUMPTION"),
    "solar_share":  (0.3, 0.3, 0.3, "share of fleet moved to daytime hubs (scenario)", "ASSUMPTION (scenario)"),
    "heat_factor":  (1.2, 1.2, 1.2, "energy multiplier, hot season / aged batteries (scenario)", "ASSUMPTION (scenario)"),
}
with open(D("parameters.csv") if OUT == "output" else O("parameters.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["parameter", "central", "low", "high", "unit", "source"])
    for k, v in P.items(): w.writerow([k, *v])
C = {k: v[0] for k, v in P.items()}

# ---------------------------------------------------------------- 1. thana population (census 2022 mapped to 2017 polygons)
z = pd.read_csv(D("thanas.csv"))
NAME = {"Biman Bandar Thana": "Biman Bandar", "Kotwali (Dhaka)": "Kotwali", "Mirpur (Dhaka)": "Mirpur", "Mohammadpur (Dhaka)": "Mohammadpur",
        "Tejgaon Ind. Area": "Tejgaon Shilpa Elaka", "Kamrangir Char": "Kamrangirchar", "Chalk Bazar": "Chawkbazar", "Sher-E-Bangla Nagar": "Sher-e-Bangla Nagar"}
z["census_name"] = z["thana"].map(lambda n: NAME.get(n, n))
cen = pd.read_csv(D("dhaka_ward_population_2022_citypopulation.csv"))
cen = cen[cen.status == "City District"].copy()
cen["name"] = cen["name"].str.split(" (", regex=False).str[0]
cen["pop"] = cen["population_2022"].str.replace(",", "").astype(int)
cen = cen.groupby("name")["pop"].sum()
# new 2022 thanas -> 2017 polygon(s); (parents, certain?)
NEW = {"Uttara Paschim": (["Uttara"], True), "Uttara Purba": (["Uttara"], True), "Banani": (["Gulshan"], True), "Mugda": (["Sabujbagh"], True),
       "Wari": (["Sutrapur"], True), "Shahjahanpur": (["Motijheel"], True),
       "Hatirjheel": (["Ramna", "Tejgaon", "Rampura"], False), "Rupnagar": (["Mirpur", "Pallabi"], False), "Bhasantek": (["Kafrul", "Pallabi"], False)}
z["pop"] = z["census_name"].map(cen).fillna(0.0)
z["method"] = np.where(z["pop"] > 0, "census, same name", "")
fp = dict(zip(z.census_name, z.building_footprint_km2))
for new, (parents, certain) in NEW.items():
    p = cen.get(new, 0); tot = sum(fp[q] for q in parents)
    for q in parents:
        i = z.index[z.census_name == q][0]
        z.loc[i, "pop"] += p * fp[q] / tot
        z.loc[i, "method"] = (z.loc[i, "method"] + "; " if z.loc[i, "method"] else "") + f"+{new}" + ("" if certain else " (split by footprint, ASSUMPTION)")
unmatched = sorted(set(cen.index) - set(z.census_name) - set(NEW))
assert not unmatched, unmatched
assert abs(z["pop"].sum() - cen.sum()) < 1, (z["pop"].sum(), cen.sum())
# validation of a pure proxy (footprint share x city total) on thanas whose census value needs no mapping
z["pop_proxy_footprint"] = cen.sum() * z.building_footprint_km2 / z.building_footprint_km2.sum()
v = z[z.method == "census, same name"]
r = np.corrcoef(v["pop"], v["pop_proxy_footprint"])[0, 1]
mape = float(np.mean(np.abs(v["pop_proxy_footprint"] - v["pop"]) / v["pop"]) * 100)
z["local_street_km"] = z.road_km_residential + z.road_km_living_street
z["density_per_km2"] = z["pop"] / z.area_km2
z.to_csv(D("thana_population.csv"), index=False, float_format="%.3f")

# ---------------------------------------------------------------- 2. charging profiles (1-minute resolution, folded to 24 h)
MIN = 48 * 60
def profile(n_veh, kwh, hours, a, b, outage=None, depart=None, fixed_power=None):
    """n_veh vehicles start uniformly between a and b (h, may exceed 24), charge kwh at constant power.
    Returns (load MW per minute of a 24 h day, delivered MWh, unmet MWh). Outage = (from h, to h) with zero power (absolute
    hours on the 48 h axis); depart = h on the 48 h axis when every vehicle leaves."""
    power = fixed_power if fixed_power else kwh / hours                    # kW per vehicle
    need_min = int(round(kwh / power * 60))
    starts = np.arange(int(a * 60), int(b * 60) + (1 if b == a else 0))
    if len(starts) == 0: starts = np.array([int(a * 60)])
    wt = n_veh / len(starts)
    on = np.ones(MIN, bool)
    if outage: on[int(outage[0] * 60):int(outage[1] * 60)] = False
    load = np.zeros(MIN); delivered_min = 0.0
    end_lim = int(depart * 60) if depart else MIN
    for s in starts:
        idx = np.nonzero(on[s:end_lim])[0][:need_min] + s
        load[idx] += wt * power / 1000                                     # MW
        delivered_min += wt * len(idx)
    day = load[:1440] + load[1440:]
    deliv = delivered_min * power / 60 / 1000                              # MWh
    total = n_veh * kwh / 1000
    return day, deliv, total - deliv

N = C["fleet"] * C["share"]; K = C["kwh"]; Hh = C["hours"]
latest = C["depart"] + 24 - Hh
scen = {
    "uncontrolled": profile(N, K, Hh, C["start_from"], C["start_to"], depart=C["depart"] + 24),
    # everyone plugs in at 21:00: with an 11 h charge the 21:00-08:00 window is exactly full, so starts cannot be spread
    "plug_in_by_21": profile(N, K, Hh, C["start_from"], max(C["start_from"], latest), depart=C["depart"] + 24),
    # faster (8 h) chargers, plug-in 21-24 as today: finishes before departure but raises the peak
    "faster_8h_chargers": profile(N, K, 8.0, C["start_from"], C["start_to"], depart=C["depart"] + 24),
}
# daytime solar hubs: 30 % of vehicles charge 10:00-16:00 at the power needed to finish in 6 h (start 10:00-10:59)
dsol = profile(N * C["solar_share"], K, 6.0, 10.0, 11.0)
dnig = profile(N * (1 - C["solar_share"]), K, Hh, C["start_from"], C["start_to"], depart=C["depart"] + 24)
scen["solar_hubs_30pct"] = (dsol[0] + dnig[0], dsol[1] + dnig[1], dsol[2] + dnig[2])
# resilience
scen["outage_00-02_uncontrolled"] = profile(N, K, Hh, C["start_from"], C["start_to"], outage=(24, 26), depart=C["depart"] + 24)
scen["outage_00-02_plug_in_by_21"] = profile(N, K, Hh, C["start_from"], max(C["start_from"], latest), outage=(24, 26), depart=C["depart"] + 24)
scen["hot_season_uncontrolled"] = profile(N, K * C["heat_factor"], Hh * C["heat_factor"], C["start_from"], C["start_to"], depart=C["depart"] + 24)

t15 = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
prof = pd.DataFrame({"time": t15})
rows = []
for name, (day, deliv, unmet) in scen.items():
    q = day.reshape(96, 15).mean(axis=1)
    prof[name + "_MW"] = q.round(2)
    pk = int(np.argmax(day))
    peak_tou = (17 * 60, 23 * 60)
    e_peak = day[peak_tou[0]:peak_tou[1]].sum() / 60; e_all = day.sum() / 60
    cost = (e_peak * C["tariff_peak"] + (e_all - e_peak) * C["tariff_flat"]) * 1000 / 1e6        # million BDT per night
    rows.append([name, round(day.max(), 1), f"{pk // 60:02d}:{pk % 60:02d}", round(deliv, 1), round(unmet, 1), round(100 * unmet / (deliv + unmet), 2), round(cost, 2)])
prof.to_csv(O("profiles_15min.csv"), index=False)
sc = pd.DataFrame(rows, columns=["scenario", "peak_MW", "peak_time", "delivered_MWh", "unmet_MWh", "unmet_pct", "electricity_cost_MBDT_per_night"])
sc.to_csv(O("scenarios.csv"), index=False)

# ---------------------------------------------------------------- 3. per thana (two allocation keys)
base_day = scen["uncontrolled"][0]
pk_mw = base_day.max()
for key, col in [("population", "pop"), ("local_streets", "local_street_km")]:
    s = z[col] / z[col].sum()
    z[f"vehicles_{key}"] = (C["fleet"] * s).round(0)
    z[f"energy_MWh_{key}"] = (N * K / 1000 * s).round(2)
    z[f"peak_MW_{key}"] = (pk_mw * s).round(2)                 # same time profile in every thana (no local data)
    z[f"peak_MW_per_km2_{key}"] = (z[f"peak_MW_{key}"] / z.area_km2).round(3)
cols = ["thana", "census_name", "area_km2", "pop", "method", "density_per_km2", "local_street_km", "buildings", "building_footprint_km2"] + \
       [c for c in z.columns if c.startswith(("vehicles_", "energy_MWh_", "peak_MW_"))]
z[cols].sort_values("peak_MW_population", ascending=False).to_csv(O("thana_results.csv"), index=False, float_format="%.3f")

# ---------------------------------------------------------------- 4. national grid comparison (PGCB) and DESCO context
pg = pd.read_excel(os.path.join(ROOT, "raw/grid/pgcb/PGCB_date_power_demand.xlsx"), usecols=["datetime", "demand_mw", "load_shedding"])
pg["datetime"] = pd.to_datetime(pg["datetime"]); pg = pg.dropna(subset=["demand_mw"])
last = pg[pg.datetime >= pg.datetime.max() - pd.Timedelta(days=365)].copy()
last["hour"] = last.datetime.dt.hour
hp = last.groupby("hour").agg(national_demand_MW=("demand_mw", "mean"), load_shedding_MW=("load_shedding", "mean")).reset_index()
eb = pd.DataFrame({"hour": range(24), "easybike_uncontrolled_MW": base_day.reshape(24, 60).mean(axis=1),
                   "easybike_solar_hubs_MW": scen["solar_hubs_30pct"][0].reshape(24, 60).mean(axis=1)})
gc = hp.merge(eb, on="hour"); gc["easybike_share_pct"] = 100 * gc.easybike_uncontrolled_MW / gc.national_demand_MW
gc.round(2).to_csv(O("grid_comparison_hourly.csv"), index=False)
desco = {}
for a in ["Gulshan", "Mirpur"]:
    d = pd.read_csv(os.path.join(ROOT, f"raw/grid/DESCO_{a}_daily_demand_Mendeley.csv"))
    desco[a] = float(d["Total Demand"].mean())

# ---------------------------------------------------------------- 5. uncertainty (Monte Carlo over the parameter ranges)
rng = np.random.default_rng(20261219)
M = 20000
def tri(k): lo, c, hi = P[k][1], P[k][0], P[k][2]; return rng.triangular(lo, c, hi, M)
fleet, kwh, hrs, share = tri("fleet"), tri("kwh"), rng.uniform(P["hours"][1], P["hours"][2], M), rng.uniform(P["share"][1], P["share"][2], M)
sto = rng.uniform(P["start_to"][1], P["start_to"][2], M)
# peak of uniform-start constant-power charging: all vehicles overlap when duration >= start window
win = sto - 21.0
peak = fleet * share * (kwh / hrs) / 1000 * np.minimum(1.0, hrs / win)
energy = fleet * share * kwh / 1e6                                   # GWh per night
mc = pd.DataFrame({"fleet": fleet, "kwh": kwh, "hours": hrs, "share": share, "start_to": sto, "peak_MW": peak, "energy_GWh": energy})
def rank(x): return pd.Series(x).rank().values
imp = [(k, float(np.corrcoef(rank(mc[k]), rank(mc.peak_MW))[0, 1])) for k in ["fleet", "kwh", "hours", "share", "start_to"]]
pd.DataFrame(imp, columns=["input", "spearman_rank_correlation_with_peak"]).to_csv(O("uncertainty_drivers.csv"), index=False, float_format="%.3f")
edges = np.arange(0, np.ceil(peak.max() / 250) * 250 + 250, 250)
h, _ = np.histogram(peak, edges)
pd.DataFrame({"peak_MW_bin": [f"{int(edges[i])} to {int(edges[i + 1])}" for i in range(len(h))], "share_of_draws_pct": (100 * h / M).round(2)}).to_csv(O("uncertainty_peak_hist.csv"), index=False)

# ---------------------------------------------------------------- summary
S = [("city_population_2022", cen.sum(), "BBS census 2022 via citypopulation.de (ward sums = city totals)"),
     ("city_area_km2", z.area_km2.sum(), "2017 thana polygons (HDX), 42 city thanas"),
     ("proxy_check_r", r, "correlation census vs building-footprint proxy, thanas with unchanged names"),
     ("proxy_check_mape_pct", mape, "mean absolute % error of the footprint proxy on those thanas"),
     ("vehicles_charging_per_night", N, "fleet x share (central)"),
     ("night_window_min_peak_MW", N * K / 1000 / (C["depart"] + 24 - C["start_from"]), "lowest possible night peak: energy spread evenly over 21:00-08:00"),
     ("energy_per_night_MWh", N * K / 1000, "central"),
     ("peak_uncontrolled_MW", pk_mw, "central, all of Dhaka city"),
     ("peak_MW_p5", np.percentile(peak, 5), "Monte Carlo 20,000 draws"), ("peak_MW_p50", np.percentile(peak, 50), ""), ("peak_MW_p95", np.percentile(peak, 95), ""),
     ("energy_GWh_p5", np.percentile(energy, 5), ""), ("energy_GWh_p50", np.percentile(energy, 50), ""), ("energy_GWh_p95", np.percentile(energy, 95), ""),
     ("pgcb_period", f"{last.datetime.min():%Y-%m-%d} to {last.datetime.max():%Y-%m-%d}", "last 365 days in the PGCB file"),
     ("pgcb_mean_demand_MW", last.demand_mw.mean(), ""), ("pgcb_mean_demand_01h_MW", float(hp.loc[hp.hour == 1, "national_demand_MW"].iloc[0]), ""),
     ("easybike_share_of_national_at_01h_pct", float(gc.loc[gc.hour == 1, "easybike_share_pct"].iloc[0]), "uncontrolled, central"),
     ("desco_gulshan_mean_daily_demand", desco["Gulshan"], "DESCO 'Total Demand', daily sum of hourly values (Mendeley)"),
     ("desco_mirpur_mean_daily_demand", desco["Mirpur"], "")]
with open(O("summary.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["key", "value", "note"])
    for k, v, n in S: w.writerow([k, f"{v:.3f}" if isinstance(v, (float, np.floating)) else v, n])
print(sc.to_string(index=False)); print(); [print(f"{k:42s} {v if isinstance(v, str) else round(float(v), 3)}") for k, v, _ in S]
print(); print(z[cols].sort_values("peak_MW_population", ascending=False).head(8)[["thana", "pop", "density_per_km2", "peak_MW_population", "peak_MW_local_streets", "method"]].to_string(index=False))
print(imp)
