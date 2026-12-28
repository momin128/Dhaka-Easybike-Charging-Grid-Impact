"""Easy-bike charging-load model for Dhaka, version 2: surveyed timing, measured charge curve, real DPDC transformers.

Usage (from the repository root):  python src/easybike_survey_model.py
       FLEET=1e6 OUT=output/survey_model_1M python src/easybike_survey_model.py
Run src/easybike_model.py (assumed-timing model) first: this model reuses data/thana_population.csv and data/thanas.geojson.

What changed against the assumed-timing model (src/easybike_model.py):
  * plug-in and unplug times from a survey of >200 easy bikes (Awal et al. 2019, two papers; data/plugin_share_awal2019.csv)
    instead of a uniform 21:00-24:00 window and an 08:00 departure;
  * a measured lead-acid charge curve (Fattah 2018, AIUB thesis, Appendix B; data/charge_curve_fattah2018.csv) instead of
    constant power; a vehicle that needs less than a full charge joins the curve where its remaining energy matches;
  * energy per vehicle-night 9.32 kWh (survey cited by Das et al. 2025) instead of 7 kWh;
  * the city peak is spread over the real DPDC distribution transformers (public GIS, raw/dpdc_gis/) and summed per feeder.
Every value without a document source is an ASSUMPTION and is labelled so in <OUT>/parameters.csv.
"""
import csv
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, "data", *p)
FLEET = float(os.environ.get("FLEET", "2e6"))
OUT = os.environ.get("OUT", "output/survey_model")
O = lambda *p: os.path.join(ROOT, OUT, *p)
os.makedirs(O(), exist_ok=True)

CPD = "CPD 2025, Electric Three-Wheelers in Urban Transport Networks (raw/reports/CPD_2026_...pdf)"
AWAL = "Awal, Islam, Khan (2019) EICT 2019 and Awal et al. (2019) Energy Consumption Analysis of E3Ws (raw/*.pdf); data/plugin_share_awal2019.csv"
FATTAH = "Fattah (2018) MEng thesis AIUB, Table B.1 (raw/ThesisBook...pdf); data/charge_curve_fattah2018.csv"
DAS = "Das et al. (2025) Engineering Reports, citing Al-Amin & Sahabuddin (2023) Cleaner Eng. Technol. 14:100637 (raw/papers/Das_2025_pedal_charger.pdf)"
KHAN = "Khan et al. (2022) The Million Improvised Electric Rickshaws in Bangladesh (raw/*.pdf)"

# ---------------------------------------------------------------- parameters (value, low, high, unit, source)
P = {
    "fleet": (FLEET, 0.5e6, 2.0e6, "vehicles", f"{CPD}: 0.5-1 million rickshaws in operation (sec. 4.7.1); about 2 million E3Ws inside Dhaka (Table 3). Central {FLEET/1e6:g} million" + (" = CPD Table 3" if FLEET == 2e6 else " = comparison run")),
    "kwh_day": (9.32, 7.0, 12.0, "kWh from the grid per vehicle per charging night", f"{DAS}: 9.32 kWh per vehicle per day (survey); high 12 kWh = {AWAL} and {CPD} (10-12 kWh per full charge); low 7 kWh = assumed-timing model central value (ASSUMPTION)"),
    "eta": (0.80, 0.75, 0.90, "charger efficiency, AC (grid) to DC (battery)", f"ASSUMPTION; consistent with 9.05 kWh DC per full charge measured by {FATTAH} and 10-12 kWh AC per full charge in {CPD}"),
    "share": (0.9, 0.5, 1.0, "share of fleet charging on a given night", f"ASSUMPTION; low 0.5 = assumption of 50 % active vehicles in {AWAL}"),
    "arrival_mix": (0.5, 0.0, 1.0, "weight of the later-arriving survey variant (0 = EICT table, 1 = Energy Consumption table)", f"{AWAL}: 20 % connected 19-20 h, 20-40 % 20-21 h, 50-90 % 21-22 h, 100 % 22-06 h; central = average of the two published tables"),
    "tariff_flat": (9.62, 9.62, 9.62, "BDT/kWh", f"{CPD}: p. 34, Figure 20"),
    "tariff_peak": (12.14, 12.14, 12.14, "BDT/kWh", f"{CPD}: p. 34, Figure 20; peak window 17:00-23:00 = ASSUMPTION"),
    "solar_share": (0.3, 0.3, 0.3, "share of fleet moved to daytime hubs 10-16 h (scenario)", "ASSUMPTION (scenario)"),
    "midday_share": (0.2, 0.2, 0.2, "share of fleet that also tops up 13-16 h (scenario)", f"ASSUMPTION; {KHAN} report charging slots 22-06 h and 13-16 h"),
    "midday_frac": (0.3, 0.3, 0.3, "share of daily energy taken in the midday top-up (scenario)", "ASSUMPTION (scenario)"),
    "heat_factor": (1.2, 1.2, 1.2, "energy multiplier, hot season or aged batteries (scenario)", "ASSUMPTION (scenario)"),
}
with open(O("parameters.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["parameter", "central", "low", "high", "unit", "source"])
    for k, v in P.items():
        w.writerow([k, *v])
C = {k: v[0] for k, v in P.items()}

# ---------------------------------------------------------------- 1. timing from the survey and the measured charge curve
MIN = 48 * 60
ARR = {"A": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.20), (21.5, 0.50), (22.0, 1.0)],     # EICT 2019 Table I (share connected per hour)
       "B": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.40), (21.5, 0.90), (22.0, 1.0)]}     # Energy Consumption Analysis Table I
DEP = [(30.0, 1.0), (30.5, 0.60), (31.5, 0.30), (32.0, 0.0)]                         # share still connected 06-08 h (both papers)


def arrival_density(mix):
    """Share of vehicles plugging in per minute on the 48 h axis (19:00-22:00), mixing survey variants A and B."""
    m = np.arange(19 * 60, 22 * 60 + 1) / 60
    cdf = (1 - mix) * np.interp(m, *zip(*ARR["A"])) + mix * np.interp(m, *zip(*ARR["B"]))
    a = np.zeros(MIN); a[19 * 60:22 * 60] = np.diff(cdf)
    return a / a.sum()


SURV = np.interp(np.arange(MIN) / 60, *zip(*DEP))          # share of vehicles still connected
SURV[:30 * 60] = 1.0

cc = pd.read_csv(D("charge_curve_fattah2018.csv"))
E_FULL_DC = float(cc.dc_power_kW.sum())                      # 9.05 kWh DC per full charge (10 h)
t_mid = np.arange(10) * 60 + 30
CURVE = np.interp(np.arange(600) + 0.5, t_mid, cc.dc_power_kW.values)   # kW DC per minute, 10 h
CURVE *= E_FULL_DC / (CURVE.sum() / 60)                       # keep the measured energy
REM = np.cumsum(CURVE[::-1])[::-1] / 60                        # kWh DC still to come from minute i on


def vehicle_curve(kwh_ac, eta, time_scale=1.0):
    """AC kW per minute for one vehicle that needs kwh_ac from the grid. Partial charge = join the curve late;
    more than a full charge = bigger battery, same shape scaled up. time_scale < 1 = faster charger."""
    need_dc = kwh_ac * eta
    if need_dc >= E_FULL_DC:
        g = CURVE * need_dc / E_FULL_DC
    else:
        i0 = int(np.searchsorted(-REM, -need_dc))              # first minute with remaining energy <= need
        g = CURVE[i0:].copy(); g *= need_dc / (g.sum() / 60)
    if time_scale != 1.0:
        n = max(1, int(round(len(g) * time_scale)))
        g = np.interp(np.linspace(0, len(g) - 1, n), np.arange(len(g)), g) / time_scale
    return g / eta


def profile(n_veh, kwh_ac, eta, arr, time_scale=1.0, depart=True, start_at=None, outage=None):
    """Fleet load (MW per minute of a 24 h day), delivered and unmet MWh. arr = plug-in density on the 48 h axis.
    start_at = clock hour before which charging is held (timer); outage = (from, to) hours with no supply (charging pauses)."""
    g = vehicle_curve(kwh_ac, eta, time_scale)
    on = np.ones(MIN, bool)
    if outage:
        on[int(outage[0] * 60):int(outage[1] * 60)] = False
    load = np.zeros(MIN)
    for s in np.nonzero(arr)[0]:
        s0 = max(s, int(start_at * 60)) if start_at else s
        idx = np.nonzero(on[s0:])[0][:len(g)] + s0
        load[idx] += arr[s] * g[:len(idx)]
    if depart:
        load *= SURV
    load *= n_veh / 1000                                        # MW
    day = load[:1440] + load[1440:]
    deliv = load.sum() / 60
    return day, deliv, n_veh * kwh_ac / 1000 - deliv


N = C["fleet"] * C["share"]; K = C["kwh_day"]; ETA = C["eta"]
A0 = arrival_density(C["arrival_mix"])
uniform_day = np.zeros(MIN); uniform_day[10 * 60:11 * 60] = 1 / 60
uniform_mid = np.zeros(MIN); uniform_mid[13 * 60:13 * 60 + 30] = 1 / 30
scen = {
    "uncontrolled": profile(N, K, ETA, A0),
    "timer_from_23h": profile(N, K, ETA, A0, start_at=23.0),                       # charging held until the end of the 17-23 h peak tariff
    "faster_8h_chargers": profile(N, K, ETA, A0, time_scale=0.8),
}
dsol = profile(N * C["solar_share"], K, ETA, uniform_day, time_scale=0.6, depart=False)
dnig = profile(N * (1 - C["solar_share"]), K, ETA, A0)
scen["solar_hubs_30pct"] = tuple(a + b for a, b in zip(dsol, dnig))
mid_day = profile(N * C["midday_share"], K * C["midday_frac"], ETA, uniform_mid, depart=False)
mid_ngt = profile(N * C["midday_share"], K * (1 - C["midday_frac"]), ETA, A0)
rest = profile(N * (1 - C["midday_share"]), K, ETA, A0)
scen["midday_topup_20pct"] = tuple(a + b + c for a, b, c in zip(mid_day, mid_ngt, rest))
scen["outage_00-02"] = profile(N, K, ETA, A0, outage=(24, 26))
scen["hot_season"] = profile(N, K * C["heat_factor"], ETA, A0)

t15 = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 15, 30, 45)]
prof = pd.DataFrame({"time": t15})
rows = []
for name, (day, deliv, unmet) in scen.items():
    prof[name + "_MW"] = day.reshape(96, 15).mean(axis=1).round(2)
    pk = int(np.argmax(day))
    e_peak = day[17 * 60:23 * 60].sum() / 60; e_all = day.sum() / 60
    cost = (e_peak * C["tariff_peak"] + (e_all - e_peak) * C["tariff_flat"]) * 1000 / 1e6
    rows.append([name, round(day.max(), 1), f"{pk // 60:02d}:{pk % 60:02d}", round(day[19 * 60:23 * 60].mean(), 1), round(deliv, 1),
                 round(unmet, 1), round(100 * unmet / (deliv + unmet), 2), round(cost, 2)])
prof.to_csv(O("profiles_15min.csv"), index=False)
sc = pd.DataFrame(rows, columns=["scenario", "peak_MW", "peak_time", "mean_MW_19_23h", "delivered_MWh", "unmet_MWh", "unmet_pct", "electricity_cost_MBDT_per_night"])
sc.to_csv(O("scenarios.csv"), index=False)
base_day = scen["uncontrolled"][0]; pk_mw = base_day.max()

# ---------------------------------------------------------------- 2. per thana (same two keys as the assumed-timing model)
z = pd.read_csv(D("thana_population.csv"))
for key, col in [("population", "pop"), ("local_streets", "local_street_km")]:
    s = z[col] / z[col].sum()
    z[f"vehicles_{key}"] = (C["fleet"] * s).round(0)
    z[f"energy_MWh_{key}"] = (N * K / 1000 * s).round(2)
    z[f"peak_MW_{key}"] = (pk_mw * s).round(2)
    z[f"peak_MW_per_km2_{key}"] = (z[f"peak_MW_{key}"] / z.area_km2).round(3)
tcols = ["thana", "area_km2", "pop", "density_per_km2", "local_street_km"] + [c for c in z.columns if c.startswith(("vehicles_", "energy_MWh_", "peak_MW_"))]
z[tcols].sort_values("peak_MW_population", ascending=False).to_csv(O("thana_results.csv"), index=False, float_format="%.3f")

# ---------------------------------------------------------------- 3. real DPDC distribution transformers and feeders
from shapely.geometry import Point, shape
from shapely.strtree import STRtree
tg = json.load(open(D("thanas.geojson"), encoding="utf-8"))
polys = [shape(f["geometry"]) for f in tg["features"]]; pnames = [f["properties"]["thana"] for f in tg["features"]]
tree = STRtree(polys)
dt = json.load(open(os.path.join(ROOT, "raw/dpdc_gis/distribution_transformers.geojson")))
recs = []
for f in dt["features"]:
    g = f.get("geometry"); p = f["properties"]
    if not g or not g.get("coordinates") or not p.get("CapacityinKVA"):
        continue
    pt = Point(g["coordinates"][:2])
    hit = [i for i in tree.query(pt) if polys[i].contains(pt)]
    recs.append({"feeder": p.get("FeederID"), "kva": float(p["CapacityinKVA"]), "thana": pnames[hit[0]] if hit else None,
                 "lon": g["coordinates"][0], "lat": g["coordinates"][1]})
dts = pd.DataFrame(recs)
inside = dts[dts.thana.notna()].copy()
# DPDC share of each thana = share of its area inside DPDC's published feeder service areas (the rest is DESCO)
from shapely.ops import unary_union
fpoly = json.load(open(os.path.join(ROOT, "raw/dpdc_gis/feeder_polygons.geojson")))
dpdc_area = unary_union([shape(f["geometry"]).buffer(0) for f in fpoly["features"] if f.get("geometry")])
z["dpdc_area_share"] = [polys[pnames.index(t)].intersection(dpdc_area).area / polys[pnames.index(t)].area if t in pnames else 0.0 for t in z.thana]
tp = (z.set_index("thana")["peak_MW_population"] * z.set_index("thana")["dpdc_area_share"])
kva_th = inside.groupby("thana").kva.sum()
inside["eb_kW"] = inside.apply(lambda r: tp.get(r.thana, 0) * 1000 * r.kva / kva_th[r.thana], axis=1)   # by kVA within the thana (Kersting 2017 allocation)
inside["eb_pct_of_kva"] = 100 * inside.eb_kW / (inside.kva * 0.9)                                          # pf 0.90 (DPDC average, via feeder-level-impact code/params_v2.py)
covered_MW = float(tp[tp.index.isin(kva_th.index)].sum())
fd = inside.groupby("feeder").agg(transformers=("kva", "size"), dt_kVA=("kva", "sum"), easybike_peak_MW=("eb_kW", lambda s: s.sum() / 1000),
                                  thanas=("thana", lambda s: "; ".join(sorted(set(s))))).reset_index()
fd["easybike_pct_of_dt_capacity"] = 100 * fd.easybike_peak_MW * 1000 / (fd.dt_kVA * 0.9)
fd.sort_values("easybike_peak_MW", ascending=False).to_csv(O("dpdc_feeder_load.csv"), index=False, float_format="%.3f")
inside.to_csv(O("dpdc_transformer_load.csv"), index=False, float_format="%.4f")

# ---------------------------------------------------------------- 4. national grid comparison (PGCB)
pg = pd.read_excel(os.path.join(ROOT, "raw/grid/pgcb/PGCB_date_power_demand.xlsx"), usecols=["datetime", "demand_mw", "load_shedding"])
pg["datetime"] = pd.to_datetime(pg["datetime"]); pg = pg.dropna(subset=["demand_mw"])
last = pg[pg.datetime >= pg.datetime.max() - pd.Timedelta(days=365)].copy(); last["hour"] = last.datetime.dt.hour
hp = last.groupby("hour").agg(national_demand_MW=("demand_mw", "mean"), load_shedding_MW=("load_shedding", "mean")).reset_index()
eb = pd.DataFrame({"hour": range(24), "easybike_uncontrolled_MW": base_day.reshape(24, 60).mean(axis=1),
                   "easybike_timer_23h_MW": scen["timer_from_23h"][0].reshape(24, 60).mean(axis=1),
                   "easybike_solar_hubs_MW": scen["solar_hubs_30pct"][0].reshape(24, 60).mean(axis=1)})
gc = hp.merge(eb, on="hour"); gc["easybike_share_pct"] = 100 * gc.easybike_uncontrolled_MW / gc.national_demand_MW
gc.round(2).to_csv(O("grid_comparison_hourly.csv"), index=False)
h_nat = int(hp.national_demand_MW.idxmax())

# ---------------------------------------------------------------- 5. uncertainty (Monte Carlo)
rng = np.random.default_rng(20261219)
M = 20000
R = np.linspace(0.3, 1.5, 61)                                   # DC need / full charge
def per_vehicle_curves(mix):
    out = []
    for r in R:
        g = vehicle_curve(r * E_FULL_DC, 1.0)                    # DC kW for one vehicle (eta applied later)
        arr = arrival_density(mix); load = np.zeros(MIN)
        for s in np.nonzero(arr)[0]:
            n = min(len(g), MIN - s); load[s:s + n] += arr[s] * g[:n]
        load *= SURV; out.append(load[:1440] + load[1440:])
    return np.array(out)
CA, CB = per_vehicle_curves(0.0), per_vehicle_curves(1.0)
tri = lambda k: rng.triangular(P[k][1], P[k][0], P[k][2], M)
fleet, kwh, share = tri("fleet"), tri("kwh_day"), tri("share")
eta = rng.uniform(P["eta"][1], P["eta"][2], M); mix = rng.uniform(0, 1, M)
r = np.clip(kwh * eta / E_FULL_DC, R[0], R[-1])
pos = (r - R[0]) / (R[1] - R[0]); i = np.minimum(pos.astype(int), len(R) - 2); fr = pos - i
peak = np.empty(M); peak_h = np.empty(M)
for a in range(0, M, 1000):
    b = slice(a, a + 1000)
    cur = ((1 - fr[b])[:, None] * ((1 - mix[b])[:, None] * CA[i[b]] + mix[b][:, None] * CB[i[b]])
           + fr[b][:, None] * ((1 - mix[b])[:, None] * CA[i[b] + 1] + mix[b][:, None] * CB[i[b] + 1]))
    mw = cur * (fleet[b] * share[b] / eta[b] / 1000)[:, None]
    peak[b] = mw.max(axis=1); peak_h[b] = mw.argmax(axis=1) / 60
energy = fleet * share * kwh / 1e6
mc = pd.DataFrame({"fleet": fleet, "kwh_day": kwh, "eta": eta, "share": share, "arrival_mix": mix, "peak_MW": peak})
rank = lambda x: pd.Series(x).rank().values
imp = [(k, float(np.corrcoef(rank(mc[k]), rank(mc.peak_MW))[0, 1])) for k in ["fleet", "kwh_day", "eta", "share", "arrival_mix"]]
pd.DataFrame(imp, columns=["input", "spearman_rank_correlation_with_peak"]).to_csv(O("uncertainty_drivers.csv"), index=False, float_format="%.3f")
edges = np.arange(0, np.ceil(peak.max() / 250) * 250 + 250, 250); hh, _ = np.histogram(peak, edges)
pd.DataFrame({"peak_MW_bin": [f"{int(edges[j])} to {int(edges[j + 1])}" for j in range(len(hh))], "share_of_draws_pct": (100 * hh / M).round(2)}).to_csv(O("uncertainty_peak_hist.csv"), index=False)

# ---------------------------------------------------------------- summary
pk_t = int(np.argmax(base_day))
S = [("vehicles_charging_per_night", N, "fleet x share (central)"),
     ("energy_per_night_MWh", N * K / 1000, "central, from the grid"),
     ("full_charge_DC_kWh", E_FULL_DC, "measured, Fattah 2018"),
     ("peak_uncontrolled_MW", pk_mw, "central, all of Dhaka city"),
     ("peak_time_uncontrolled", f"{pk_t // 60:02d}:{pk_t % 60:02d}", "clock time of the city peak"),
     ("load_at_national_peak_hour_MW", float(base_day.reshape(24, 60).mean(axis=1)[h_nat]), f"mean over {h_nat:02d}:00-{h_nat + 1:02d}:00, the hour of highest PGCB demand"),
     ("peak_MW_p5", np.percentile(peak, 5), "Monte Carlo 20,000 draws"), ("peak_MW_p50", np.percentile(peak, 50), ""), ("peak_MW_p95", np.percentile(peak, 95), ""),
     ("peak_time_p50_h", np.percentile(peak_h, 50), "clock hour of the peak, median over draws"),
     ("energy_GWh_p5", np.percentile(energy, 5), ""), ("energy_GWh_p50", np.percentile(energy, 50), ""), ("energy_GWh_p95", np.percentile(energy, 95), ""),
     ("easybike_share_of_national_at_01h_pct", float(gc.loc[gc.hour == 1, "easybike_share_pct"].iloc[0]), "uncontrolled, central"),
     ("easybike_share_of_national_at_20h_pct", float(gc.loc[gc.hour == 20, "easybike_share_pct"].iloc[0]), "uncontrolled, central"),
     ("dpdc_transformers_used", len(inside), f"of {len(dts)} with kVA and location; the rest lie outside the 42 city thanas"),
     ("dpdc_feeders_with_easybike_load", len(fd), "DPDC feeders with at least one transformer inside the city thanas"),
     ("city_peak_in_dpdc_area_MW", covered_MW, "thana peaks x share of thana area inside DPDC feeder polygons; the rest is DESCO area"),
     ("dpdc_feeders_over_20pct_of_dt_capacity", int((fd.easybike_pct_of_dt_capacity > 20).sum()), "easy-bike peak > 20 % of summed transformer capacity"),
     ("dpdc_feeders_over_50pct_of_dt_capacity", int((fd.easybike_pct_of_dt_capacity > 50).sum()), "")]
with open(O("summary.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["key", "value", "note"])
    for k, v, n in S:
        w.writerow([k, f"{v:.3f}" if isinstance(v, (float, np.floating)) else v, n])
print(sc.to_string(index=False)); print()
for k, v, _ in S:
    print(f"{k:48s} {v if isinstance(v, str) else round(float(v), 3)}")
print(imp)
print(fd.sort_values("easybike_peak_MW", ascending=False).head(8).to_string(index=False))
