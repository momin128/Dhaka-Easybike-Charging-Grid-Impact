"""Interactive versions of the paper's Figs. 2-6 for the SimWrapper "Figures" tab (output/dashboard-18.yaml).

Same data and series as src/figures/make_paper_figs.py, written as small CSV files in output/paperfigs/ so that SimWrapper
draws them as charts and maps with values on hover. Fig. 1 (framework diagram) stays a picture on the Overview tab.
Run after the models and src/simwrapper_dashboards.py:  python src/simwrapper_paper_figs.py
"""
import os

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
D = "output/paperfigs"
os.makedirs(D, exist_ok=True)
w = lambda df, name: df.to_csv(f"{D}/{name}", index=False)
hhmm = lambda h: f"{int(h % 24):02d}:{int(round((h % 1) * 60)):02d}"

# ---- Fig. 2 -------------------------------------------------------------------------------------
ARR = {"Survey table 1 (%)": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.20), (21.5, 0.50), (22.0, 1.0)],
       "Survey table 2 (%)": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.40), (21.5, 0.90), (22.0, 1.0)]}
DEP = [(30.0, 1.0), (30.5, 0.60), (31.5, 0.30), (32.0, 0.0)]
hh = np.arange(18, 33.01, 0.25)
f2a = pd.DataFrame({"Time": [hhmm(h) for h in hh]})
for k, pts in ARR.items():
    f2a[k] = (100 * np.interp(hh, *zip(*pts)) * np.interp(hh, *zip(*DEP))).round(1)
w(f2a, "fig2a_plugin.csv")

cc = pd.read_csv("data/charge_curve_fattah2018.csv")
w(pd.DataFrame({"Hours since plug-in": [f"{i}-{i + 1}" for i in range(len(cc))], "Battery power (kW)": cc.dc_power_kW.round(3)}), "fig2b_charge.csv")

order = list(range(48, 96)) + list(range(0, 48))                        # 12:00 to 11:45
ps = pd.read_csv("output/survey_model/profiles_15min.csv")
ref = pd.read_csv("output/survey_model/equal_energy_reference.csv")
ag = pd.read_csv("output/matsim/charging_compare.csv")                 # already 12:00 to 11:45
f2c = pd.DataFrame({"Time": ps.time.values[order],
                    "Constant power plug-in 21-24 h": ref.uniform_21_24_MW.values[order],
                    "Constant power surveyed plug-in": ref.survey_constant_MW.values[order],
                    "Survey timing measured curve": ps.uncontrolled_MW.values[order].round(1),
                    "Agent model MATSim": ag["Agent model (MATSim)"].values})
w(f2c, "fig2c_city_load.csv")

# ---- Fig. 3 (maps use the dashboard files; only the capped share is added) ----------------------
fd = pd.read_csv("output/dash/dpdc_feeders.csv", dtype={"feeder": str})
fd["peak_pct_of_capacity"] = fd.easybike_pct_of_dt_capacity.round(1)
w(fd[["feeder", "peak_pct_of_capacity", "easybike_peak_MW", "transformers", "thanas"]], "fig3b_feeders.csv")

# ---- Fig. 4 -------------------------------------------------------------------------------------
op = pd.read_csv("output/optimization/profiles_15min.csv")
g = pd.read_csv("output/survey_model/grid_comparison_hourly.csv")
hrs = (12 + np.arange(len(op)) * 0.25) % 24
nat = np.interp(hrs, np.r_[g.hour, 24], np.r_[g.national_demand_MW, g.national_demand_MW.iloc[0]])
Sx = lambda n: op[f"Survey: {n} (MW)"].values
f4a = pd.DataFrame({"Time": op.time})
for n, lab in [("Uncontrolled", "Uncontrolled"), ("Timer from 23:00", "Timer from 23:00"),
               ("Optimised: lowest bill (time-of-use)", "Lowest bill ToU only"),
               ("Spread rule, full energy", "Local spread rule"), ("Optimised: lowest Dhaka peak", "Lowest peak (LP)")]:
    f4a[lab] = Sx(n).round(1)
w(f4a.iloc[20:85], "fig4a_strategies.csv")
f4b = pd.DataFrame({"Time": op.time, "National demand PGCB (GW)": (nat / 1000).round(3),
                    "With uncontrolled easy-bikes (GW)": ((nat + Sx("Uncontrolled")) / 1000).round(3),
                    "With valley filling (GW)": ((nat + Sx("Optimised: fill the national night valley")) / 1000).round(3)})
w(f4b.iloc[20:85], "fig4b_national.csv")

# ---- Fig. 5 -------------------------------------------------------------------------------------
ts = pd.read_csv("output/feeder_powerflow/timeseries.csv", dtype={"feeder": str})
c0 = ts[(ts.conductor == "ACSR Dog") & (ts.base_util == 0.3) & (ts.fleet == 1.0)]
NAMES = {"30608": "Manda", "41206": "Matuail", "20206": "Boishakhi"}
ST = {"No easy bikes": "No_easy_bikes", "Uncontrolled": "Uncontrolled", "Coordinated (lowest peak)": "Coordinated"}
for fid, nm in NAMES.items():
    s = c0[c0.feeder == fid]
    for col, tag in [("line_loading_max_pct", "line"), ("vmin_lv_pu", "voltage")]:
        t = s.pivot(index="time", columns="strategy", values=col)
        t = t.loc[s[s.strategy == "Uncontrolled"].time.values, list(ST)].rename(columns=ST).reset_index().rename(columns={"time": "Time"})
        w(t, f"fig5_{nm.lower()}_{tag}.csv")

# ---- Fig. 6 -------------------------------------------------------------------------------------
h = pd.read_csv("output/survey_model/uncertainty_peak_hist.csv")
w(h.rename(columns={"peak_MW_bin": "City peak (MW)", "share_of_draws_pct": "Share of draws (%)"}), "fig6a_montecarlo.csv")
NICE = {"fleet": "Fleet size", "kwh_day": "kWh per vehicle", "eta": "Charger efficiency", "share": "Share charging", "arrival_mix": "Plug-in timing"}
d = pd.read_csv("output/survey_model/uncertainty_drivers.csv")
d = d.reindex(d.spearman_rank_correlation_with_peak.abs().sort_values(ascending=False).index)
w(pd.DataFrame({"Input": d.input.map(NICE), "Rank correlation with peak": d.spearman_rank_correlation_with_peak.round(3)}), "fig6b_drivers.csv")
rc = pd.read_csv("output/calibration/synthetic/recovery.csv")
rc = rc[rc.parameter == "Easy-bike energy per night (kWh)"].set_index("case")
CASES = [("Control feeder, smoothed, 7 days", "Matched control 7 d"), ("Control feeder, smoothed, 28 days", "Matched control 28 d"),
         ("Control feeder, smoothed, 8 % shape mismatch, 28 days", "Control 8 % off"),
         ("No control feeder (PGCB shape), 8 % shape mismatch, 28 days", "No control")]
w(pd.DataFrame({"Case": [n for _, n in CASES],
                "Median error night energy (%)": [rc.loc[k, "median_error_pct"] for k, _ in CASES],
                "Median absolute error (%)": [rc.loc[k, "median_abs_error_pct"] for k, _ in CASES],
                "Truth inside 90 % interval (%)": [rc.loc[k, "coverage_90pct"] for k, _ in CASES]}), "fig6c_calibration.csv")

# ---- dashboard --------------------------------------------------------------------------------
S = pd.read_csv("output/survey_model/summary.csv").set_index("key")["value"]
p5, p50, p95 = (float(S[k]) for k in ["peak_MW_p5", "peak_MW_p50", "peak_MW_p95"])


def line(title, ds, cols, desc="", xname="Time", yname="", x="Time", width=1):
    c = ", ".join(f'"{k}"' for k in cols)
    return (f'    - type: "line"\n      title: "{title}"\n' + (f'      description: "{desc}"\n' if desc else "") + f'      width: {width}\n' +
            f'      dataset: "paperfigs/{ds}"\n      x: "{x}"\n      columns: [{c}]\n      xAxisName: "{xname}"\n      yAxisName: "{yname}"\n')


def bar(title, ds, x, cols, desc="", xname="", yname=""):
    c = ", ".join(f'"{k}"' for k in cols)
    return (f'    - type: "bar"\n      title: "{title}"\n' + (f'      description: "{desc}"\n' if desc else "") +
            f'      dataset: "paperfigs/{ds}"\n      x: "{x}"\n      columns: [{c}]\n      xAxisName: "{xname}"\n      yAxisName: "{yname}"\n')


def mapp(title, desc, shapes, join, ds, col, breaks, ramp, center, zoom):
    return (f'    - type: "map"\n      title: "{title}"\n      description: "{desc}"\n      height: 12\n'
            f'      center: {center}\n      zoom: {zoom}\n      shapes:\n        file: "{shapes}"\n        join: "{join}"\n'
            f'      datasets:\n        d: "{ds}"\n      display:\n        fill:\n          dataset: "d"\n          columnName: "{col}"\n'
            f'          join: "{join}"\n          colorRamp:\n            ramp: "{ramp}"\n            steps: {len(breaks.split(",")) + 1}\n'
            f'            breakpoints: "{breaks}"\n')


COL5 = {"No_easy_bikes": ("No easy-bikes", "#8A8A8A"), "Uncontrolled": ("Uncontrolled", "#D9762B"), "Coordinated": ("Coordinated", "#2F6FB5")}


def plotly5(title, ds, yname, yrange, limits):
    t = "".join(f'        - {{type: "scatter", mode: "lines", x: "$v.Time", y: "$v.{c}", name: "{n}", line: {{color: "{col}", width: 2}}}}\n'
                for c, (n, col) in COL5.items())
    shp = "".join(f'          - {{type: "line", xref: "paper", x0: 0, x1: 1, y0: {v}, y1: {v}, line: {{color: "#555555", dash: "{d}", width: 1}}}}\n'
                  for v, d in limits)
    return (f'    - type: "plotly"\n      title: "{title}"\n      datasets:\n        v: "paperfigs/{ds}"\n      traces:\n{t}'
            f'      layout:\n        xaxis: {{title: {{text: "Hour"}}}}\n        yaxis: {{title: {{text: "{yname}"}}, range: {yrange}}}\n'
            f'        shapes:\n{shp}')


def caption(text):
    return f'    - type: "text"\n      title: ""\n      file: "paperfigs/{text}"\n'


CAP = {
    "cap2.md": "**Fig. 2.** (a) Share of easy-bikes connected, from the two published survey tables (Awal et al. 2019). (b) Measured battery-side charging power of a lead-acid pack (Fattah 2018). (c) City load of 2 million easy-bikes with the same nightly energy: constant power with plug-in over 21:00–24:00 or at surveyed times, survey timing with the measured curve, and the agent-based MATSim simulation.",
    "cap3.md": "**Fig. 3.** (a) Peak charging load per thana, fleet placed by population. (b) Easy-bike peak as a share of the summed transformer capacity of each DPDC feeder (south Dhaka; north Dhaka has no public feeder map). Household load is not included in (b).",
    "cap4.md": "**Fig. 4.** (a) Dhaka easy-bike load under five charging strategies for the same energy need (the timer leaves 5.4 % undelivered). (b) National demand (PGCB hourly mean, Jun 2024–Jun 2025) with Dhaka's easy-bikes uncontrolled and with valley filling.",
    "cap5.md": "**Fig. 5.** Highest 11 kV line loading (top) and lowest DT voltage at the 0.4 kV side (bottom) on three rebuilt DPDC feeders, 17:00–09:00, without easy-bikes, uncontrolled and coordinated (2 million fleet). Dashed lines: 100 % loading; 0.95 and 0.90 pu.",
    "cap6.md": f"**Fig. 6.** (a) City peak over 20,000 Monte Carlo draws (fleet mode 2 million); 5th, 50th and 95th percentiles {p5:,.0f}, {p50:,.0f} and {p95:,.0f} MW. (b) Spearman rank correlation of each input with the peak. (c) Calibration test on 20 synthetic feeders per case: median error of night energy and coverage of the 90 % interval.",
}
for k, v in CAP.items():
    open(f"{D}/{k}", "w", encoding="utf-8").write(v.replace("(c)", "(c\u200b)") + "\n")

y = ('header:\n  tab: "Figures"\n  title: "Figures of the paper (interactive)"\n'
     '  description: "Figs. 2-6 of the paper drawn from the same data; move the mouse over a chart or map to read the values. Fig. 1 is on the Overview tab."\n'
     'layout:\n')
y += "  fig2:\n" + line("Fig. 2a Surveyed plug-in", "fig2a_plugin.csv", list(ARR), yname="Vehicles connected (%)", xname="Hour") \
    + bar("Fig. 2b Measured charge", "fig2b_charge.csv", "Hours since plug-in", ["Battery power (kW)"], xname="Hours since plug-in", yname="Battery power (kW)") \
    + line("Fig. 2c Dhaka easy-bike load, 2 M vehicles (MW)", "fig2c_city_load.csv", list(f2c.columns[1:]), yname="City load (MW)", xname="Hour", width=2)
y += "  cap2:\n" + caption("cap2.md")
y += "  fig3:\n" + mapp("Fig. 3a Peak per thana, 2 M vehicles (MW/km²)", "Fleet placed by population", "dash/thanas.geojson", "thana", "dash/thanas.csv",
                        "peak_MW_per_km2_population", "2,4,8,12,16", "Magma", "[90.41, 23.78]", 10.6) \
    + mapp("Fig. 3b DPDC feeders, peak vs. transformer capacity (%)", "Household load not included", "dash/dpdc_feeders.geojson", "feeder",
           "paperfigs/fig3b_feeders.csv", "peak_pct_of_capacity", "10,20,50,100", "YlOrRd", "[90.42, 23.73]", 11.4)
y += "  cap3:\n" + caption("cap3.md")
y += "  fig4:\n" + line("Fig. 4a Charging strategies, 2 M vehicles (MW)", "fig4a_strategies.csv", list(f4a.columns[1:]), yname="Dhaka easy-bike load (MW)", xname="Hour") \
    + line("Fig. 4b National system (GW)", "fig4b_national.csv", list(f4b.columns[1:]), yname="National demand (GW)", xname="Hour")
y += "  cap4:\n" + caption("cap4.md")
for tag, yname, yr, lim in [("line", "Max. line loading (%)", "[0, 270]", [(100, "dash")]),
                             ("voltage", "Min. DT voltage (pu)", "[0.88, 1.0]", [(0.95, "dash"), (0.90, "dot")])]:
    y += f"  fig5{tag}:\n"
    for j, (fid, nm) in enumerate(NAMES.items()):
        y += plotly5(f"Fig. 5{'abc'[j]} {nm} ({fid}): {yname}", f"fig5_{nm.lower()}_{tag}.csv", yname, yr, lim)
y += "  cap5:\n" + caption("cap5.md")
y += "  fig6:\n" + bar("Fig. 6a Monte Carlo, 20,000 draws", "fig6a_montecarlo.csv", "City peak (MW)", ["Share of draws (%)"], xname="City peak (MW)", yname="Share of draws (%)") \
    + bar("Fig. 6b Drivers", "fig6b_drivers.csv", "Input", ["Rank correlation with peak"], yname="Rank correlation with peak") \
    + bar("Fig. 6c Calibration test: median error", "fig6c_calibration.csv", "Case", ["Median error night energy (%)"], yname="Median error, night energy (%)") \
    + bar("Fig. 6c Calibration test: coverage", "fig6c_calibration.csv", "Case", ["Truth inside 90 % interval (%)"], yname="Truth inside 90 % interval (%)")
y += "  cap6:\n" + caption("cap6.md")
open("output/dashboard-18.yaml", "w", encoding="utf-8").write(y)
print("written", sorted(os.listdir(D)))
