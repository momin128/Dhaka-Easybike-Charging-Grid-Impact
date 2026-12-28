"""Tables and text for the SimWrapper tabs "Optimised charging" (output/dashboard-15.yaml) and
"Feeder power flow" (output/dashboard-17.yaml).

Reads the results of src/optimize_charging.py (output/optimization/) and writes the small
dash_*.csv files and md_optimisation.md that the dashboard shows.
Run after src/optimize_charging.py and src/dpdc_feeder_powerflow.py:  python src/simwrapper_result_tables.py
"""
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
O = os.path.join(ROOT, "output", "optimization")

p = pd.read_csv(os.path.join(O, "profiles_15min.csv"))
keep = {
    "Survey: Uncontrolled (MW)": "Uncontrolled",
    "Survey: Timer from 23:00 (MW)": "Timer from 23:00",
    "Survey: Spread rule, full energy (MW)": "Spread rule in each charger",
    "Survey: Optimised: lowest Dhaka peak (MW)": "Optimised lowest peak",
    "Survey: Optimised: fill the national night valley (MW)": "Optimised national valley",
    "Survey: Optimised: lowest bill (time-of-use) (MW)": "Optimised lowest bill",
}
p[["time"] + list(keep)].rename(columns=keep).iloc[20:85].to_csv(os.path.join(O, "dash_profiles.csv"), index=False)
agent = {
    "Agent: Uncontrolled (MW)": "Agent uncontrolled",
    "Agent: Spread rule, full energy (MW)": "Agent spread rule",
    "Agent: Optimised: lowest Dhaka peak (MW)": "Agent optimised lowest peak",
}
p[["time"] + list(agent)].rename(columns=agent).iloc[20:100].to_csv(os.path.join(O, "dash_profiles_agent.csv"), index=False)

s = pd.read_csv(os.path.join(O, "scenarios.csv"))
s = s[s.scenario != "Spread rule in each charger"]          # older rule that left 1.4 % undelivered; not used in the paper
s = s.rename(columns={
    "cohorts": "Vehicles from", "scenario": "Scenario", "peak_MW": "Dhaka peak (MW)", "peak_time": "Peak time",
    "national_peak_with_easybikes_MW": "National peak incl. easy bikes (MW)", "not_delivered_pct": "Energy not delivered (%)",
    "bill_million_BDT_per_night": "Bill (million BDT per night)", "how": "How"})
s["Vehicles from"] = s["Vehicles from"].map({"Survey": "Survey-based model", "Agent": "Agent model"})
s.drop(columns=["load_at_national_peak_19_20h_MW", "energy_MWh"]).to_csv(os.path.join(O, "dash_scenarios.csv"), index=False)

h = pd.read_csv(os.path.join(O, "feeder_hosting_summary.csv"))
h = h[h.scenario != "Spread rule in each charger"]
h.rename(columns={
    "scenario": "Charging", "kW_per_vehicle_at_peak": "kW per vehicle at peak",
    "feeders_over_20pct": "Feeders over 20 % of capacity", "feeders_over_50pct": "Feeders over 50 % of capacity",
    "vehicles_hostable_at_20pct_all_feeders": "Vehicles hostable at 20 % (all feeders)", "feeders": "Feeders",
}).to_csv(os.path.join(O, "dash_hosting.csv"), index=False)

f = pd.read_csv(os.path.join(O, "feeder_hosting.csv"), dtype={"feeder": str})
pd.DataFrame({
    "feeder": f.feeder,
    "uncontrolled_pct": f["Uncontrolled | peak % of capacity"].clip(upper=150),
    "optimised_pct": f["Optimised: lowest Dhaka peak | peak % of capacity"].clip(upper=150),
}).to_csv(os.path.join(O, "dash_feeders.csv"), index=False)

# ---- text panel, numbers taken from the result files ------------------------------------------
r = pd.read_csv(os.path.join(O, "scenarios.csv")).set_index(["cohorts", "scenario"])


def g(c, sc, col="peak_MW"):
    return r.loc[(c, sc), col]


su, so, ss = g("Survey", "Uncontrolled"), g("Survey", "Optimised: lowest Dhaka peak"), g("Survey", "Spread rule, full energy")
au, ao, as_ = g("Agent", "Uncontrolled"), g("Agent", "Optimised: lowest Dhaka peak"), g("Agent", "Spread rule, full energy")
bill_u = g("Survey", "Uncontrolled", "bill_million_BDT_per_night")
bill_t = g("Survey", "Optimised: lowest bill (time-of-use)", "bill_million_BDT_per_night")
bill_c = g("Survey", "Optimised: lowest bill, peak capped", "bill_million_BDT_per_night")
hs = pd.read_csv(os.path.join(O, "feeder_hosting_summary.csv")).set_index("scenario")
hu, ho = hs.loc["Uncontrolled"], hs.loc["Optimised: lowest Dhaka peak"]

md = f"""**What is optimised.** Every easy bike must still get its night energy (9.32 kWh from the grid, Das et al. 2025) before it leaves in the morning. Charging power can be lowered or paused but never raised above the measured lead-acid charge curve (Fattah 2018), which falls as the battery fills. Plug-in and departure times come from the survey (Awal et al. 2019) or from the agent model. Solved as a linear program (scipy HiGHS), `src/optimize_charging.py`.

**Main results, 2 million vehicles (survey timing)**
- Coordinated charging cuts the Dhaka peak from {su:,.0f} to {so:,.0f} MW ({(so/su-1)*100:.0f} %). With the agent model's plug-in times the cut is similar: {au:,.0f} to {ao:,.0f} MW ({(ao/au-1)*100:.0f} %).
- A simple rule inside each charger, with no communication (spread the remaining energy evenly over the time left, switch to full power when the taper needs all the time left), reaches {ss:,.0f} MW, {(su-ss)/(su-so)*100:.0f} % of the possible cut, and delivers the same energy as the optimum. Agent model: {as_:,.0f} MW, {(au-as_)/(au-ao)*100:.0f} % of the cut.
- A timer that starts at 23:00 makes the peak worse ({g('Survey', 'Timer from 23:00'):,.0f} MW) and leaves {g('Survey', 'Timer from 23:00', 'not_delivered_pct'):.1f} % of energy undelivered. Minimising the bill under the 17:00–23:00 peak tariff (CPD 2026) alone gives a 23:15 peak of {g('Survey', 'Optimised: lowest bill (time-of-use)'):,.0f} MW with a bill {(1-bill_t/bill_u)*100:.1f} % lower; with a peak cap the peak is {g('Survey', 'Optimised: lowest bill, peak capped'):,.0f} MW and the bill {(1-bill_c/bill_u)*100:.1f} % lower than uncontrolled.
- Filling the national night valley lowers the national peak with easy bikes from {g('Survey', 'Uncontrolled', 'national_peak_with_easybikes_MW'):,.0f} to {g('Survey', 'Optimised: fill the national night valley', 'national_peak_with_easybikes_MW'):,.0f} MW.
- DPDC feeders where the easy-bike peak exceeds 20 % of transformer capacity fall from {hu.feeders_over_20pct:.0f} to {ho.feeders_over_20pct:.0f} of {hu.feeders:.0f} (over 50 %: {hu.feeders_over_50pct:.0f} to {ho.feeders_over_50pct:.0f}). At a 20 % limit the feeders host {ho.vehicles_hostable_at_20pct_all_feeders/1e6:.2f} million vehicles instead of {hu.vehicles_hostable_at_20pct_all_feeders/1e6:.2f} million.

**Assumptions:** charger efficiency 0.8, 90 % of the fleet charging, power factor 0.9, peak window 17:00–23:00. Household base load on each feeder is not included. The power limit uses the upper envelope of the measured curve, so the uncontrolled peak here ({su:,.0f} MW) is {(su/2282-1)*100:.0f} % above the survey-based model (2,282 MW).
"""
md = md.replace("(-", "(\u2212")
open(os.path.join(O, "md_optimisation.md"), "w", encoding="utf-8").write(md)
print(md)

# ---- tab "Feeder power flow" (output/dashboard-17.yaml) -----------------------------------------
F = os.path.join(ROOT, "output", "feeder_powerflow")
res = pd.read_csv(os.path.join(F, "results.csv"), dtype={"feeder": str})
res = res.rename(columns={
    "name": "Feeder", "conductor": "Conductor", "base_util": "Household load (share of DT rating)", "fleet_M": "Fleet (million)",
    "strategy": "Charging", "vmin_lv_pu": "Lowest voltage (pu)", "hours_below_095": "Hours below 0.95 pu",
    "dt_loading_max_pct": "Highest DT loading (%)", "dts_over_100pct_max": "DTs over 100 %",
    "line_loading_max_pct": "Highest 11 kV line loading (%)", "eb_peak_MW": "Easy-bike peak (MW)", "base_peak_MW": "Household peak (MW)"})
cols = ["Feeder", "Conductor", "Household load (share of DT rating)", "Fleet (million)", "Charging", "Lowest voltage (pu)",
        "Hours below 0.95 pu", "Highest DT loading (%)", "DTs over 100 %", "Highest 11 kV line loading (%)",
        "Easy-bike peak (MW)", "Household peak (MW)"]
res[cols].to_csv(os.path.join(F, "dash_results.csv"), index=False)
print("feeder power-flow table:", len(res), "rows")
