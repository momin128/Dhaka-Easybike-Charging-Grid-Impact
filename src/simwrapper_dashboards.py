"""Collect every model result into output/dash/ with plain names for the SimWrapper dashboards (output/dashboard-*.yaml).

Main results = src/easybike_survey_model.py (surveyed plug-in times, measured charge curve), 2 M and 1 M fleet.
Energy-based references with the same nightly energy (constant power) = src/equal_energy_reference.py, as in the paper (v3).
Paper figures (Figs. 1-6) are shown on the Overview and Figures tabs; pictures that repeat an interactive chart are not used.
Run after both models and the grid scripts. Usage: python src/simwrapper_dashboards.py
"""
import os
import shutil

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
DST = "output/dash"
os.makedirs(DST, exist_ok=True)
S = lambda p: pd.read_csv(p).set_index("key")["value"]
main, main1 = S("output/survey_model/summary.csv"), S("output/survey_model_1M/summary.csv")
eq = pd.read_csv("output/survey_model/equal_energy_reference.csv")              # 2 M fleet; 1 M = half (linear in fleet)
EQ = {"flat_21_08_MW": "energy over 11 h 21:00-08:00", "uniform_21_24_MW": "plug-in spread 21:00-24:00", "survey_constant_MW": "surveyed plug-in times"}
f = lambda x: float(x)

# headline numbers
rows = [("Night peak, uncontrolled (MW)", main["peak_uncontrolled_MW"], main1["peak_uncontrolled_MW"])]
rows += [(f"Same energy at constant power, {v} (MW)", eq[k].max(), eq[k].max() / 2) for k, v in EQ.items()]
rows += [
    ("Peak, 5th percentile (MW)", main["peak_MW_p5"], main1["peak_MW_p5"]),
    ("Peak, median (MW)", main["peak_MW_p50"], main1["peak_MW_p50"]),
    ("Peak, 95th percentile (MW)", main["peak_MW_p95"], main1["peak_MW_p95"]),
    ("Energy per night (MWh)", main["energy_per_night_MWh"], main1["energy_per_night_MWh"]),
    ("Share of national demand at 01:00 (%)", main["easybike_share_of_national_at_01h_pct"], main1["easybike_share_of_national_at_01h_pct"]),
    ("DPDC feeders above 20 % of transformer capacity", main["dpdc_feeders_over_20pct_of_dt_capacity"], main1["dpdc_feeders_over_20pct_of_dt_capacity"]),
    ("DPDC feeders above 50 % of transformer capacity", main["dpdc_feeders_over_50pct_of_dt_capacity"], main1["dpdc_feeders_over_50pct_of_dt_capacity"]),
]
h = pd.DataFrame(rows, columns=["Result", "2 million vehicles", "1 million vehicles"])
for c in h.columns[1:]:
    h[c] = pd.to_numeric(h[c]).round(1)
h.to_csv(f"{DST}/headline.csv", index=False)

# inputs with sources
pd.DataFrame([
    ("Fleet", "2 million (1 million comparison)", "CPD 2025 Table 3; city corporations 0.5-1 million (sec. 4.7.1)", "same"),
    ("Plug-in times", "20 % by 20:00, 20-40 % 20-21 h, 50-90 % 21-22 h, all by 22:00", "Survey of >200 easy bikes, Awal et al. 2019 (two papers)", "uniform 21:00-24:00, or the surveyed times"),
    ("Unplug times", "40 % leave 06-07 h, 30 % 07-08 h, rest by 08:00", "Same survey", "all at 08:00"),
    ("Charge profile", "measured lead-acid taper, about 1.25 kW falling to 0.55 kW from the grid", "Fattah 2018, AIUB MEng thesis, Table B.1 (9.05 kWh DC over 10 h)", "constant power E/T until 08:00"),
    ("Energy per vehicle-night", "9.32 kWh (range 7-12)", "Al-Amin & Sahabuddin 2023 survey, cited by Das et al. 2025", "same (16.8 GWh per night)"),
    ("Charger efficiency", "0.80 (0.75-0.90)", "ASSUMPTION, consistent with CPD 10-12 kWh per full charge", "same"),
    ("Share charging per night", "0.9 (0.5-1.0)", "ASSUMPTION; 0.5 = Awal et al. assumption", "same"),
    ("Grid", "18,741 DPDC transformers on 651 feeders; PGCB national demand", "DPDC public GIS (ArcGIS Online); PGCB via UCI 1175", "-"),
], columns=["Input", "Value used", "Source", "Energy-based reference (same energy)"]).to_csv(f"{DST}/inputs.csv", index=False)

# load over the day
p, p1 = pd.read_csv("output/survey_model/profiles_15min.csv"), pd.read_csv("output/survey_model_1M/profiles_15min.csv")
ld = pd.DataFrame({"time": p.time, "2 million vehicles": p.uncontrolled_MW, "1 million vehicles": p1.uncontrolled_MW})
SHORT = {"flat_21_08_MW": "Constant power 21-08 h", "uniform_21_24_MW": "Constant power plug-in 21-24 h", "survey_constant_MW": "Constant power surveyed plug-in"}
ld = ld.merge(eq.rename(columns=SHORT), on="time", how="left")      # same nightly energy, 2 million
ld.to_csv(f"{DST}/load_day.csv", index=False)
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

# figures: the paper's figures (v3), reduced for the web; other pictures only where no interactive chart shows the same
from PIL import Image
FIGS = "report/paper/figs" if os.path.isdir("report/paper/figs") else "figures"
for n in ["fig1_framework"]:                       # Figs. 2-6 are drawn interactively by src/simwrapper_paper_figs.py
    src = f"{FIGS}/{n}_word.png" if os.path.exists(f"{FIGS}/{n}_word.png") else f"{FIGS}/{n}.png"   # the version in the Word paper
    im = Image.open(src).convert("RGB")
    im.thumbnail((1800, 1800))
    im.save(f"{DST}/paper_{n}.png", optimize=True)
for src, name in [("output/survey_model/grid_impact/fig_dhaka_substations.png", "fig_substations.png"),
                  ("output/survey_model/grid_impact/fig_daily_2000.png", "fig_test_feeder_day.png")]:
    if os.path.exists(src):
        shutil.copy(src, f"{DST}/{name}")
for old in ["paper_fig2_inputs_load.png", "paper_fig3_maps.png", "paper_fig4_coordination.png", "paper_fig5_powerflow.png",
            "paper_fig6_uncertainty_calibration.png", "md_figures.md", "fig_load_day.png", "fig_overview.png", "fig_workplan.png", "fig_dpdc_feeders.png", "fig_test_feeder_sweep.png",
            "fig_population_density.png", "fig_workflow.png", "fig_workflow.svg"]:
    if os.path.exists(f"{DST}/{old}"):
        os.remove(f"{DST}/{old}")                  # replaced by the paper figures or shown by an interactive chart
print("written", sorted(os.listdir(DST)))
