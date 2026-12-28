"""Collect every model result into output/dash/ with plain names for the SimWrapper dashboards (output/dashboard-*.yaml).

Main results = src/easybike_survey_model.py (surveyed plug-in times, measured charge curve), 2 M and 1 M fleet.
"Earlier assumption" = src/easybike_model.py (plug-in 21:00-24:00, constant power), kept for comparison.
Run after both models and the grid scripts. Usage: python src/simwrapper_dashboards.py
"""
import os
import shutil

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DST = "output/dash"
os.makedirs(DST, exist_ok=True)
S = lambda p: pd.read_csv(p).set_index("key")["value"]
main, main1, old, old1 = S("output/survey_model/summary.csv"), S("output/survey_model_1M/summary.csv"), S("output/summary.csv"), S("output/fleet_1M/summary.csv")
f = lambda x: float(x)

# headline numbers
rows = [
    ("Night peak, uncontrolled (MW)", main["peak_uncontrolled_MW"], main1["peak_uncontrolled_MW"], old["peak_uncontrolled_MW"], old1["peak_uncontrolled_MW"]),
    ("Peak, 5th percentile (MW)", main["peak_MW_p5"], main1["peak_MW_p5"], old["peak_MW_p5"], old1["peak_MW_p5"]),
    ("Peak, median (MW)", main["peak_MW_p50"], main1["peak_MW_p50"], old["peak_MW_p50"], old1["peak_MW_p50"]),
    ("Peak, 95th percentile (MW)", main["peak_MW_p95"], main1["peak_MW_p95"], old["peak_MW_p95"], old1["peak_MW_p95"]),
    ("Energy per night (MWh)", main["energy_per_night_MWh"], main1["energy_per_night_MWh"], old["energy_per_night_MWh"], old1["energy_per_night_MWh"]),
    ("Share of national demand at 01:00 (%)", main["easybike_share_of_national_at_01h_pct"], main1["easybike_share_of_national_at_01h_pct"], old["easybike_share_of_national_at_01h_pct"], old1["easybike_share_of_national_at_01h_pct"]),
    ("DPDC feeders above 20 % of transformer capacity", main["dpdc_feeders_over_20pct_of_dt_capacity"], main1["dpdc_feeders_over_20pct_of_dt_capacity"], None, None),
    ("DPDC feeders above 50 % of transformer capacity", main["dpdc_feeders_over_50pct_of_dt_capacity"], main1["dpdc_feeders_over_50pct_of_dt_capacity"], None, None),
]
h = pd.DataFrame(rows, columns=["Result", "2 million vehicles", "1 million vehicles", "Earlier assumption, 2 million", "Earlier assumption, 1 million"])
for c in h.columns[1:]:
    h[c] = pd.to_numeric(h[c]).round(1)
h.to_csv(f"{DST}/headline.csv", index=False)

# inputs with sources
pd.DataFrame([
    ("Fleet", "2 million (1 million comparison)", "CPD 2025 Table 3; city corporations 0.5-1 million (sec. 4.7.1)", "same"),
    ("Plug-in times", "20 % by 20:00, 20-40 % 20-21 h, 50-90 % 21-22 h, all by 22:00", "Survey of >200 easy bikes, Awal et al. 2019 (two papers)", "uniform 21:00-24:00"),
    ("Unplug times", "40 % leave 06-07 h, 30 % 07-08 h, rest by 08:00", "Same survey", "all at 08:00"),
    ("Charge profile", "measured lead-acid taper, about 1.25 kW falling to 0.55 kW from the grid", "Fattah 2018, AIUB MEng thesis, Table B.1 (9.05 kWh DC over 10 h)", "constant 0.64 kW"),
    ("Energy per vehicle-night", "9.32 kWh (range 7-12)", "Al-Amin & Sahabuddin 2023 survey, cited by Das et al. 2025", "7 kWh"),
    ("Charger efficiency", "0.80 (0.75-0.90)", "ASSUMPTION, consistent with CPD 10-12 kWh per full charge", "-"),
    ("Share charging per night", "0.9 (0.5-1.0)", "ASSUMPTION; 0.5 = Awal et al. assumption", "0.9 (0.8-1.0)"),
    ("Grid", "18,741 DPDC transformers on 651 feeders; PGCB national demand", "DPDC public GIS (ArcGIS Online); PGCB via UCI 1175", "national demand only"),
], columns=["Input", "Value used", "Source", "Earlier assumption"]).to_csv(f"{DST}/inputs.csv", index=False)

# load over the day
p, p1 = pd.read_csv("output/survey_model/profiles_15min.csv"), pd.read_csv("output/survey_model_1M/profiles_15min.csv")
o, o1 = pd.read_csv("output/profiles_15min.csv"), pd.read_csv("output/fleet_1M/profiles_15min.csv")
pd.DataFrame({"time": p.time, "2 million vehicles": p.uncontrolled_MW, "1 million vehicles": p1.uncontrolled_MW,
              "Earlier assumption 2 million": o.uncontrolled_MW, "Earlier assumption 1 million": o1.uncontrolled_MW}).to_csv(f"{DST}/load_day.csv", index=False)
NAMES = {"uncontrolled": "Uncontrolled", "timer_from_23h": "Timer: charging held until 23:00", "faster_8h_chargers": "Faster chargers (8 h)",
         "solar_hubs_30pct": "30 % at daytime solar hubs", "midday_topup_20pct": "20 % top up 13:00-16:00",
         "outage_00-02": "Power cut 00:00-02:00", "hot_season": "Hot season (+20 % energy)"}
ren = {f"{k}_MW": v for k, v in NAMES.items()}
p.rename(columns=ren).to_csv(f"{DST}/scenarios_day_2M.csv", index=False)
s2, s1 = pd.read_csv("output/survey_model/scenarios.csv"), pd.read_csv("output/survey_model_1M/scenarios.csv")
pd.DataFrame({"Scenario": s2.scenario.map(NAMES), "Peak 2 M (MW)": s2.peak_MW, "Peak 1 M (MW)": s1.peak_MW, "Time of peak": s2.peak_time,
              "Energy missing at departure (%)": s2.unmet_pct.clip(lower=0), "Bill 2 M (million BDT per night)": s2.electricity_cost_MBDT_per_night}).to_csv(f"{DST}/scenarios.csv", index=False)

# national grid
g, g1 = pd.read_csv("output/survey_model/grid_comparison_hourly.csv"), pd.read_csv("output/survey_model_1M/grid_comparison_hourly.csv")
pd.DataFrame({"hour": g.hour, "National demand (MW)": g.national_demand_MW, "Load shedding (MW)": g.load_shedding_MW,
              "Easy bikes 2 million (MW)": g.easybike_uncontrolled_MW, "Easy bikes 1 million (MW)": g1.easybike_uncontrolled_MW,
              "Share of national demand 2 million (%)": g.easybike_share_pct, "Share of national demand 1 million (%)": g1.easybike_share_pct}).round(2).to_csv(f"{DST}/national.csv", index=False)

# thanas, feeders, substations
shutil.copy("output/survey_model/thana_results.csv", f"{DST}/thanas.csv")
shutil.copy("output/thanas.geojson", f"{DST}/thanas.geojson")
shutil.copy("output/survey_model/dpdc_feeders.geojson", f"{DST}/dpdc_feeders.geojson")
fd = pd.read_csv("output/survey_model/dpdc_feeder_load_map.csv", dtype={"feeder": str})
fd.to_csv(f"{DST}/dpdc_feeders.csv", index=False)
fd.sort_values("easybike_peak_MW", ascending=False).head(25)[["feeder", "thanas", "transformers", "dt_kVA", "easybike_peak_MW", "easybike_pct_of_dt_capacity"]].round(1) \
  .rename(columns={"feeder": "DPDC feeder", "thanas": "Thanas", "transformers": "Transformers", "dt_kVA": "Transformer kVA",
                   "easybike_peak_MW": "Easy-bike peak (MW)", "easybike_pct_of_dt_capacity": "% of transformer capacity"}).to_csv(f"{DST}/dpdc_top_feeders.csv", index=False)
sa = pd.read_csv("output/survey_model/grid_impact/substation_assignment.csv")
sa = sa[sa.peak_MW_2M > 0][["name", "operator", "voltage", "peak_MW_2M", "peak_MW_1M", "thanas"]].round(1)
sa.rename(columns={"name": "Substation (OpenStreetMap)", "operator": "Operator", "voltage": "Voltage (V)", "peak_MW_2M": "Peak 2 M (MW)",
                   "peak_MW_1M": "Peak 1 M (MW)", "thanas": "Thanas assigned"}).to_csv(f"{DST}/substations.csv", index=False)

# test feeder
hs = pd.read_csv("output/survey_model/grid_impact/hosting_summary.csv")
hs.rename(columns={"scenario": "Scenario", "layout": "Garages on the feeder", "vehicles_until_below_0.90pu": "Easy bikes until voltage < 0.90 pu",
                   "worst_vmin_at_2000": "Lowest voltage with 2,000 (pu)", "peak_head_MW_at_2000": "Feeder peak with 2,000 (MW)"}).round(3).to_csv(f"{DST}/test_feeder.csv", index=False)
sw = pd.read_csv("output/survey_model/grid_impact/hosting_sweep.csv")
sw["series"] = sw.scenario + " - " + sw.layout
sw.pivot(index="vehicles", columns="series", values="worst_vmin_pu").reset_index().round(4).to_csv(f"{DST}/test_feeder_sweep.csv", index=False)

# uncertainty
NICE = {"fleet": "Fleet size", "kwh_day": "Energy per vehicle", "eta": "Charger efficiency", "share": "Share charging", "arrival_mix": "Plug-in timing"}
u = pd.read_csv("output/survey_model/uncertainty_drivers.csv"); u["input"] = u.input.map(NICE)
u.rename(columns={"input": "Input", "spearman_rank_correlation_with_peak": "Rank correlation with peak"}).to_csv(f"{DST}/drivers.csv", index=False)
pd.read_csv("output/survey_model/uncertainty_peak_hist.csv").rename(columns={"peak_MW_bin": "Peak (MW)", "share_of_draws_pct": "Share of draws (%)"}).to_csv(f"{DST}/peak_hist.csv", index=False)
hs1 = pd.read_csv("output/survey_model_1M/uncertainty_peak_hist.csv").rename(columns={"peak_MW_bin": "Peak (MW)", "share_of_draws_pct": "Share of draws (%)"})
hs1.to_csv(f"{DST}/peak_hist_1M.csv", index=False)

# survey and measured data
cc = pd.read_csv("data/charge_curve_fattah2018.csv")
cc[["clock", "current_A", "pack_V_est", "dc_power_kW"]].rename(columns={"clock": "Clock", "current_A": "Charging current (A)", "pack_V_est": "Pack voltage (V)",
                                                                         "dc_power_kW": "Battery power (kW)"}).to_csv(f"{DST}/charge_curve.csv", index=False)
pl = pd.read_csv("data/plugin_share_awal2019.csv")
pl.rename(columns={"period": "Period", "share_connected_pct_Awal2019_EICT": "Connected, EICT table (%)",
                   "share_connected_pct_Awal2019_EnergyConsumption": "Connected, Energy Consumption table (%)", "note": "Note"}).to_csv(f"{DST}/plugin_survey.csv", index=False)
pl.iloc[:, :3].set_axis(["Period", "Connected EICT table (%)", "Connected Energy Consumption table (%)"], axis=1).to_csv(f"{DST}/plugin_survey_chart.csv", index=False)
pr = pd.read_csv("output/survey_model/parameters.csv")
pr.to_csv(f"{DST}/parameters.csv", index=False)

# figures (neutral labels)
x = [i / 4 for i in range(96)]
fig, ax = plt.subplots(figsize=(10, 4.6))
ax.plot(x, p.uncontrolled_MW, color="#A84B0F", lw=2.4, label="2 million vehicles")
ax.plot(x, p1.uncontrolled_MW, color="#2B4FD6", lw=2.2, label="1 million vehicles")
ax.plot(x, p.timer_from_23h_MW, color="#1F6E54", lw=1.6, ls="-.", label="2 million, timer from 23:00")
ax.plot(x, o.uncontrolled_MW, color="#999", lw=1.6, ls="--", label="earlier assumption (plug-in 21-24 h, constant power), 2 million")
ax.set_xlim(0, 24); ax.set_xticks(range(0, 25, 3)); ax.set_xlabel("hour"); ax.set_ylabel("charging load, MW"); ax.grid(alpha=.3)
ax2 = ax.twinx(); ax2.fill_between(g.hour + 0.5, g.national_demand_MW, color="#172440", alpha=.07, step="mid")
ax2.set_ylabel("national demand, MW (shaded)"); ax2.set_ylim(0, g.national_demand_MW.max() * 1.25)
ax.legend(fontsize=8, loc="upper center"); ax.set_title("Dhaka easy-bike charging load over the day")
fig.tight_layout(); fig.savefig(f"{DST}/fig_load_day.png", dpi=150)
for src, name in [("report/figure1_overview.png", "fig_overview.png"), ("report/figure2_timeline.png", "fig_workplan.png"),
                  ("output/survey_model/fig_dpdc_feeders.png", "fig_dpdc_feeders.png"), ("output/survey_model/grid_impact/fig_dhaka_substations.png", "fig_substations.png"),
                  ("output/survey_model/grid_impact/fig_hosting_sweep.png", "fig_test_feeder_sweep.png"), ("output/survey_model/grid_impact/fig_daily_2000.png", "fig_test_feeder_day.png"),
                  ("output/fig_thana_population_density.png", "fig_population_density.png"), ("output/fig_workflow.svg", "fig_workflow.svg")]:
    if os.path.exists(src):                     # the two report/ pictures are kept in output/dash/ in the public repository
        shutil.copy(src, f"{DST}/{name}")
print("written", sorted(os.listdir(DST)))
