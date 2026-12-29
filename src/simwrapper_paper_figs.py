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
f4b["Base (GW)"] = 8.0                                              # lower edge of the paper's y-axis (fill drawn down to it)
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

# ---- dashboard: plotly panels styled like the paper figures (src/figures/make_paper_figs.py) --------
import json

S = pd.read_csv("output/survey_model/summary.csv").set_index("key")["value"]
RUN = pd.read_csv("output/matsim/run_info.csv").set_index("Item").Value
p5, p50, p95 = (float(S[k]) for k in ["peak_MW_p5", "peak_MW_p50", "peak_MW_p95"])
BLUE, ORANGE, GREY, DARK, LBLUE, GREEN, PURPLE, LGREY = "#1F5FA8", "#D9762B", "#8C8C8C", "#222222", "#8DB3DD", "#2E7D4F", "#7B4FA0", "#C9C6BC"
fmt = lambda v: f"{float(v):,.0f}"
J = lambda o: json.dumps(o, ensure_ascii=False)


def ln(ds, col, name, color, dash="solid", width=2, shape="linear", x="Time"):
    return {"type": "scatter", "mode": "lines", "x": f"${ds}.{x}", "y": f"${ds}.{col}", "name": name,
            "line": {"color": color, "dash": dash, "width": width, "shape": shape}}


def anchor(xs, ys):
    """Invisible points that make SimWrapper's autorange cover the paper's axis range (it ignores layout ranges)."""
    return {"type": "scatter", "mode": "markers", "x": xs, "y": ys, "marker": {"opacity": 0}, "showlegend": False, "hoverinfo": "skip"}


INSIDE_TL = {"x": 0.02, "y": 0.98, "xanchor": "left", "yanchor": "top", "bgcolor": "rgba(255,255,255,0.7)"}
INSIDE_TR = {"x": 0.98, "y": 0.98, "xanchor": "right", "yanchor": "top", "bgcolor": "rgba(255,255,255,0.7)"}
INSIDE_BC = {"x": 0.5, "y": 0.04, "xanchor": "center", "yanchor": "bottom", "bgcolor": "rgba(255,255,255,0.7)"}


def panel(title, datasets, traces, layout, width=1):
    y = f'    - type: "plotly"\n      title: "{title}"\n      width: {width}\n      datasets:\n'
    y += "".join(f'        {k}: "paperfigs/{v}"\n' for k, v in datasets.items())
    y += "      traces:\n" + "".join(f"        - {J(t)}\n" for t in traces)
    y += f"      layout: {J(layout)}\n"
    return y


def axes(xt="Hour", yt="", yr=None, ticks=None, xr=None, ycat=False, legend=None):
    xa = {"title": {"text": xt}}
    if ticks: xa.update({"tickmode": "array", "tickvals": ticks, "ticktext": [t[:2] for t in ticks], "tickangle": 0})
    if xr: xa.update({"range": xr, "autorange": False})
    ya = {"title": {"text": yt}, "gridcolor": "#E6E6E6"}
    if yr: ya.update({"range": yr, "autorange": False})
    if ycat: ya.update({"automargin": True})
    return {"xaxis": xa, "yaxis": ya, "legend": legend or {"orientation": "h", "y": -0.3}, "showlegend": legend is not None}


def mapp(title, desc, shapes, join, ds, col, breaks, colors, center, zoom):
    return (f'    - type: "map"\n      title: "{title}"\n      description: "{desc}"\n      height: 12\n'
            f'      center: {center}\n      zoom: {zoom}\n      shapes:\n        file: "{shapes}"\n        join: "{join}"\n'
            f'      datasets:\n        d: "{ds}"\n      display:\n        fill:\n          dataset: "d"\n          columnName: "{col}"\n'
            f'          join: "{join}"\n          fixedColors: {J(colors)}\n          colorRamp:\n            steps: {len(colors)}\n'
            f'            breakpoints: "{breaks}"\n')


def caption(name):
    return f'    - type: "text"\n      title: ""\n      file: "paperfigs/{name}"\n'


CAP = {
    "cap2.md": "**Fig. 2.** (a) Share of easy-bikes connected, from the two published survey tables (Awal et al. 2019). (b) Measured battery-side charging power of a lead-acid pack (Fattah 2018). (c) City load of 2 million easy-bikes with the same nightly energy: constant power with plug-in over 21:00–24:00 or at surveyed times, survey timing with the measured curve, and the agent-based MATSim simulation.",
    "cap3.md": "**Fig. 3.** (a) Peak charging load per thana, fleet placed by population. (b) Easy-bike peak as a share of the summed transformer capacity of each DPDC feeder (south Dhaka; north Dhaka has no public feeder map). Household load is not included in (b).",
    "cap4.md": "**Fig. 4.** (a) Dhaka easy-bike load under five charging strategies for the same energy need (the timer leaves 5.4 % undelivered). (b) National demand (PGCB hourly mean, Jun 2024–Jun 2025) with Dhaka's easy-bikes uncontrolled and with valley filling.",
    "cap5.md": "**Fig. 5.** Highest 11 kV line loading (top) and lowest DT voltage at the 0.4 kV side (bottom) on three rebuilt DPDC feeders, 17:00–09:00, without easy-bikes, uncontrolled and coordinated (2 million fleet). Dashed lines: 100 % loading; 0.95 and 0.90 pu.",
    "cap6.md": f"**Fig. 6.** (a) City peak over 20,000 Monte Carlo draws (fleet mode 2 million); 5th, 50th and 95th percentiles {p5:,.0f}, {p50:,.0f} and {p95:,.0f} MW. (b) Spearman rank correlation of each input with the peak. (c) Calibration test on 20 synthetic feeders per case: median error of night energy and coverage of the 90 % interval.",
}
for k, v in CAP.items():
    open(f"{D}/{k}", "w", encoding="utf-8").write(v.replace("(c)", "(c\u200b)") + "\n")

# extra columns for numeric axes
f2b = pd.DataFrame({"Hour": range(len(cc) + 1), "Battery power (kW)": list(cc.dc_power_kW.round(3)) + [round(cc.dc_power_kW.iloc[-1], 3)]})
w(f2b, "fig2b_charge.csv")
h6 = pd.read_csv(f"{D}/fig6a_montecarlo.csv")
h6["Bin centre (MW)"] = h6["City peak (MW)"].str.split(" to ").str[0].astype(float) + 125
w(h6, "fig6a_montecarlo.csv")
d6 = pd.read_csv(f"{D}/fig6b_drivers.csv").iloc[::-1]                     # smallest first: largest bar on top, as in the paper
w(d6, "fig6b_drivers.csv")
c6 = pd.read_csv(f"{D}/fig6c_calibration.csv").iloc[::-1]
w(c6, "fig6c_calibration.csv")

T2 = ["18:00", "21:00", "00:00", "03:00", "06:00", "09:00"]
T12 = ["12:00", "15:00", "18:00", "21:00", "00:00", "03:00", "06:00", "09:00"]
T4 = ["17:00", "20:00", "23:00", "02:00", "05:00", "08:00"]

y = ('header:\n  tab: "Figures"\n  title: "Figures of the paper (interactive)"\n'
     '  description: "Figs. 2-6 of the paper, drawn from the same data with the same colours and axes; move the mouse over a chart or map to read the values. Fig. 1 is on the Overview tab."\n'
     'layout:\n')

y += "  fig2:\n"
y += panel("Fig. 2a Surveyed plug-in", {"a": "fig2a_plugin.csv"},
           [ln("a", "Survey table 1 (%)", "Survey table 1", BLUE), ln("a", "Survey table 2 (%)", "Survey table 2", BLUE, "dash"), anchor(["18:00", "18:00"], [0, 105])],
           axes(yt="Vehicles connected (%)", ticks=T2, legend=INSIDE_BC))
y += panel("Fig. 2b Measured charge", {"b": "fig2b_charge.csv"},
           [ln("b", "Battery power (kW)", "Battery power", ORANGE, shape="hv", x="Hour"), anchor([0, 0], [0, 1.3])],
           axes(xt="Hours since plug-in", yt="Battery power (kW)"))
y += panel("Fig. 2c Dhaka easy-bike load, 2 M vehicles", {"c": "fig2c_city_load.csv"},
           [ln("c", "Constant power plug-in 21-24 h", f"Constant power, plug-in 21–24 h ({fmt(ref.uniform_21_24_MW.max())} MW)", GREY, "dash", 1.5),
            ln("c", "Constant power surveyed plug-in", f"Constant power, surveyed plug-in ({fmt(ref.survey_constant_MW.max())} MW)", GREY, "dot", 1.8),
            ln("c", "Survey timing measured curve", f"Survey timing, measured curve ({fmt(S.peak_uncontrolled_MW)} MW)", BLUE, width=2.5),
            ln("c", "Agent model MATSim", f"Agent model, MATSim ({fmt(RUN['Grid peak, full fleet (MW)'])} MW)", ORANGE, width=1.8),
            anchor(["12:00", "12:00"], [0, 3300])],
           axes(yt="City load (MW)", ticks=T12, legend=INSIDE_TL), width=2)
y += "  cap2:\n" + caption("cap2.md")

y += "  fig3:\n"
y += mapp("Fig. 3a Peak per thana, 2 M vehicles (MW/km²)", "Fleet placed by population", "dash/thanas.geojson", "thana", "dash/thanas.csv",
          "peak_MW_per_km2_population", "2,4,8,12,16", ["#FDE9B8", "#FBC46A", "#F28E2B", "#D1495B", "#8E2C6B", "#3B1C4A"], "[90.41, 23.78]", 10.6)
y += mapp("Fig. 3b DPDC feeders, peak vs. transformer capacity (%)", "Household load not included", "dash/dpdc_feeders.geojson", "feeder",
          "paperfigs/fig3b_feeders.csv", "peak_pct_of_capacity", "10,20,50,100", ["#FFF5D6", "#FBD38A", "#F28E2B", "#C0392B", "#6E1A1A"], "[90.42, 23.73]", 11.4)
y += "  cap3:\n" + caption("cap3.md")

L4 = [("Uncontrolled", GREY, "solid", 1.6), ("Timer from 23:00", ORANGE, "dash", 1.6), ("Lowest bill ToU only", PURPLE, "dot", 1.8),
      ("Local spread rule", LBLUE, "solid", 2.0), ("Lowest peak (LP)", BLUE, "solid", 2.5)]
NAME4 = {"Lowest bill ToU only": "Lowest bill, ToU only"}
y += "  fig4:\n"
y += panel("Fig. 4a Charging strategies, 2 M vehicles", {"s": "fig4a_strategies.csv"},
           [ln("s", c, f"{NAME4.get(c, c)} ({fmt(f4a[c].max())} MW)", col, dash, wd) for c, col, dash, wd in L4] + [anchor(["17:00", "17:00"], [0, 2700])],
           axes(yt="Dhaka easy-bike load (MW)", ticks=T4, legend={"orientation": "h", "y": -0.3}))
nat_tr = ln("n", "National demand PGCB (GW)", "National demand (PGCB)", "#BBBBBB", width=1)
nat_tr.update({"fill": "tonexty", "fillcolor": "rgba(200,200,200,0.5)"})     # filled down to an invisible 8 GW base line
y += panel("Fig. 4b National system", {"n": "fig4b_national.csv"},
           [{"type": "scatter", "mode": "lines", "x": "$n.Time", "y": "$n.Base (GW)", "line": {"width": 0}, "showlegend": False, "hoverinfo": "skip"},
            nat_tr,
            ln("n", "With uncontrolled easy-bikes (GW)", f"+ uncontrolled ({f4b['With uncontrolled easy-bikes (GW)'].max():.1f} GW)", GREY, width=1.8),
            ln("n", "With valley filling (GW)", f"+ valley filling ({f4b['With valley filling (GW)'].max():.1f} GW)", GREEN, width=2.2),
            anchor(["17:00", "17:00"], [8, 15.5])],
           axes(yt="National demand (GW)", ticks=T4, legend={"orientation": "h", "y": -0.3}))
y += "  cap4:\n" + caption("cap4.md")

COL5 = {"No_easy_bikes": ("No easy-bikes", GREY, 1.5), "Uncontrolled": ("Uncontrolled", ORANGE, 2.2), "Coordinated": ("Coordinated", BLUE, 2.2)}
T5 = ["17:00", "21:00", "01:00", "05:00", "09:00"]
for tag, yname, yr, lim in [("line", "Max. line loading (%)", None, [(100, "dash", DARK)]),
                            ("voltage", "Min. DT voltage (pu)", [0.88, 1.0], [(0.95, "dash", DARK), (0.90, "dot", GREY)])]:
    y += f"  fig5{tag}:\n"
    for j, (fid, nm) in enumerate(NAMES.items()):
        lay = axes(yt=yname, ticks=T5, legend=INSIDE_TR if (tag == "line" and j == 2) else None)
        lay["shapes"] = [{"type": "line", "xref": "paper", "x0": 0, "x1": 1, "y0": v, "y1": v, "line": {"color": c, "dash": d, "width": 1}} for v, d, c in lim]
        y += panel(f"Fig. 5{'abc'[j]} {nm} ({fid}): {yname}", {"v": f"fig5_{nm.lower()}_{tag}.csv"},
                   [ln("v", k, n, c, width=wd) for k, (n, c, wd) in COL5.items()] + ([anchor(["17:00", "17:00"], yr)] if yr else []), lay)
y += "  cap5:\n" + caption("cap5.md")

y += "  fig6:\n"
lay = axes(xt="City peak (MW)", yt="Share of draws (%)")
lay["shapes"] = [{"type": "line", "yref": "paper", "y0": 0, "y1": 1, "x0": v, "x1": v, "line": {"color": BLUE, "dash": d, "width": 1.2}}
                 for v, d in [(p5, "dash"), (p50, "solid"), (p95, "dash")]]
lay["annotations"] = [{"x": v, "y": 1.04, "yref": "paper", "text": t, "showarrow": False, "font": {"color": BLUE, "size": 11}}
                      for v, t in [(p5, "P5"), (p50, "P50"), (p95, "P95")]]
y += panel("Fig. 6a Monte Carlo, 20,000 draws", {"h": "fig6a_montecarlo.csv"},
           [{"type": "bar", "x": "$h.Bin centre (MW)", "y": "$h.Share of draws (%)", "name": "Share of draws", "width": 240,
             "marker": {"color": LGREY}, "customdata": "$h.City peak (MW)", "hovertemplate": "%{customdata} MW: %{y:.1f} %<extra></extra>"}], lay)
lay = axes(xt="Rank correlation with peak", yt="", ycat=True)
y += panel("Fig. 6b Drivers", {"d": "fig6b_drivers.csv"},
           [{"type": "bar", "orientation": "h", "x": "$d.Rank correlation with peak", "y": "$d.Input", "name": "Spearman rank correlation",
             "marker": {"color": [BLUE if i == "Fleet size" else LGREY for i in d6.Input]}}], lay)
lay = axes(xt="Median error, night energy (%)", yt="", ycat=True)
lay["annotations"] = [{"x": 0.3, "y": c, "text": f"{v:.0f}% cov.", "showarrow": False, "xanchor": "left", "font": {"size": 11}}
                      for c, v in zip(c6.Case, c6["Truth inside 90 % interval (%)"])]
y += panel("Fig. 6c Calibration test", {"k": "fig6c_calibration.csv"},
           [{"type": "bar", "orientation": "h", "x": "$k.Median error night energy (%)", "y": "$k.Case", "name": "Median error",
             "marker": {"color": [BLUE if c.startswith("Matched") else LGREY for c in c6.Case]},
             "customdata": "$k.Truth inside 90 % interval (%)",
             "hovertemplate": "%{y}: median error %{x:.1f} %, truth inside 90 % interval %{customdata:.0f} %<extra></extra>"},
            anchor([-9, 6], [c6.Case.iloc[0]] * 2)], lay)
y += "  cap6:\n" + caption("cap6.md")
open("output/dashboard-18.yaml", "w", encoding="utf-8").write(y)
print("written", sorted(os.listdir(D)))
