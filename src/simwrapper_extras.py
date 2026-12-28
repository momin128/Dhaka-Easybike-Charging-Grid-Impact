"""Extra files for the SimWrapper dashboards: 2 M vs 1 M comparison tables, parameters copy and a workflow SVG.
Run after both model runs:  python src/simwrapper_extras.py
"""
import os, shutil
import pandas as pd

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
O = lambda *p: os.path.join(B, "output", *p)

# profiles: uncontrolled and solar hubs, 2 M vs 1 M
p2, p1 = pd.read_csv(O("profiles_15min.csv")), pd.read_csv(O("fleet_1M", "profiles_15min.csv"))
pd.DataFrame({"time": p2.time,
              "uncontrolled_2M_MW": p2.uncontrolled_MW, "uncontrolled_1M_MW": p1.uncontrolled_MW,
              "solar_hubs_2M_MW": p2.solar_hubs_30pct_MW, "solar_hubs_1M_MW": p1.solar_hubs_30pct_MW,
              "faster_8h_2M_MW": p2.faster_8h_chargers_MW}).to_csv(O("compare_profiles.csv"), index=False)

# scenarios side by side
s2, s1 = pd.read_csv(O("scenarios.csv")), pd.read_csv(O("fleet_1M", "scenarios.csv"))
pd.DataFrame({"scenario": s2.scenario, "peak_2M_MW": s2.peak_MW, "peak_1M_MW": s1.peak_MW,
              "unmet_pct": s2.unmet_pct, "cost_2M_MBDT": s2.electricity_cost_MBDT_per_night,
              "cost_1M_MBDT": s1.electricity_cost_MBDT_per_night}).to_csv(O("compare_scenarios.csv"), index=False)

# grid share by hour
g2, g1 = pd.read_csv(O("grid_comparison_hourly.csv")), pd.read_csv(O("fleet_1M", "grid_comparison_hourly.csv"))
pd.DataFrame({"hour": g2.hour, "share_2M_pct": g2.easybike_share_pct, "share_1M_pct": g1.easybike_share_pct,
              "cpd_reference_pct": 5.0, "load_shedding_MW": g2.load_shedding_MW}).to_csv(O("compare_grid_share.csv"), index=False)

# headline numbers
k2 = pd.read_csv(O("summary.csv")).set_index("key").value
k1 = pd.read_csv(O("fleet_1M", "summary.csv")).set_index("key").value
keys = ["vehicles_charging_per_night", "energy_per_night_MWh", "peak_uncontrolled_MW", "peak_MW_p5", "peak_MW_p50", "peak_MW_p95",
        "easybike_share_of_national_at_01h_pct"]
pd.DataFrame({"quantity": keys, "fleet_2M": [round(float(k2[k]), 1) for k in keys],
              "fleet_1M": [round(float(k1[k]), 1) for k in keys]}).to_csv(O("compare_summary.csv"), index=False)

shutil.copy(os.path.join(B, "data", "parameters.csv"), O("parameters.csv"))

# workflow diagram as a plain SVG (data -> model steps -> outputs)
cols = [("OPEN DATA", [(0, "OpenStreetMap + HDX"), (1, "Census 2022 (BBS)"), (3, "CPD 2025 field study"), (4, "PGCB + DESCO demand"), (5, "Ranges + assumptions")]),
        ("MODEL STEPS", [(i, t) for i, t in enumerate(["1 Zones", "2 Population per thana", "3 Fleet shares", "4 Charging model", "5 Grid comparison", "6 Monte Carlo"])]),
        ("OUTPUTS", [(i, t) for i, t in enumerate(["42 thanas, 302 km²", "10.3 M people mapped", "Thana peaks and maps", "Profiles, peaks, costs", "18% of demand at 01:00", "Peak 797-2,173 MW (P5-P95)"])])]
X, BW, BH, Y0, DY = [20, 320, 620], 240, 50, 70, 70
s = ['<svg xmlns="http://www.w3.org/2000/svg" width="880" height="500" viewBox="0 0 880 500" font-family="Arial, sans-serif">',
     '<rect width="880" height="500" fill="#F7F6F1"/>',
     '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0 0L10 5L0 10z" fill="#777"/></marker></defs>',
     '<text x="20" y="30" font-size="18" font-weight="bold" fill="#14213D">Six steps turn open data into thana-level charging load</text>']
for ci, (title, items) in enumerate(cols):
    s.append(f'<text x="{X[ci] + BW / 2}" y="58" font-size="12" font-weight="bold" fill="#2F6FB5" text-anchor="middle">{title}</text>')
    for r, t in items:
        y = Y0 + r * DY; acc = ci == 1 and r == 3
        s.append(f'<rect x="{X[ci]}" y="{y}" width="{BW}" height="{BH}" rx="8" fill="{"#DCE8F5" if acc else "#FFFDF8"}" stroke="{"#2F6FB5" if acc else "#BBB"}" stroke-width="{2 if acc else 1}"/>')
        s.append(f'<text x="{X[ci] + BW / 2}" y="{y + 30}" font-size="14" font-weight="bold" fill="#14213D" text-anchor="middle">{t}</text>')
for r in [0, 1, 3, 4, 5]:
    y = Y0 + r * DY + BH / 2; s.append(f'<line x1="{X[0] + BW}" y1="{y}" x2="{X[1] - 2}" y2="{y}" stroke="#777" marker-end="url(#a)"/>')
for r in range(6):
    y = Y0 + r * DY + BH / 2; s.append(f'<line x1="{X[1] + BW}" y1="{y}" x2="{X[2] - 2}" y2="{y}" stroke="#777" marker-end="url(#a)"/>')
for r in range(4):
    s.append(f'<line x1="{X[1] + BW / 2}" y1="{Y0 + r * DY + BH}" x2="{X[1] + BW / 2}" y2="{Y0 + (r + 1) * DY - 2}" stroke="#777" marker-end="url(#a)"/>')
s.append('</svg>')
open(O("fig_workflow.svg"), "w", encoding="utf-8").write("\n".join(s))
print("written compare_*.csv, parameters.csv, fig_workflow.svg")
