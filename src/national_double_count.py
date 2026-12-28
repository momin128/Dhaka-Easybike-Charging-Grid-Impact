"""How much the national comparison could double count today's easy-bike charging (reviewer request).

PGCB hourly demand (output/survey_model/grid_comparison_hourly.csv) already contains the charging of today's fleet.
CPD reports about 750 MW for all electric three-wheelers in Bangladesh (Mahmud, CPD presentation, 22 Dec 2025, citing
The Daily Star 2024). Upper-bound case: all 750 MW is in PGCB demand at the easy-bike peak, with the survey-model shape
(Survey: Uncontrolled). The national results are recomputed on demand minus that load; 0 MW = the paper's main case.
Writes output/optimization/national_double_count.csv.
"""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import optimize_charging as oc

hrs = (oc.T0 + np.arange(oc.NT) * oc.DT) % 24
g = pd.read_csv(oc.R("output", "survey_model", "grid_comparison_hourly.csv"))
nat = np.interp(hrs, np.r_[g.hour, 24], np.r_[g.national_demand_MW, g.national_demand_MW.iloc[0]])
coh = oc.survey_cohorts()
Lu, _ = oc.simulate(coh)
shape = Lu / Lu.max()
i0, i1 = int(round((24 - oc.T0) / oc.DT)), int(round((25 - oc.T0) / oc.DT))   # 00:00-01:00
rows = []
for existing in (0, 375, 750):
    base = nat - existing * shape
    Lv, _ = oc.optimise(coh, "national", base=base)
    rows.append(dict(existing_charging_in_PGCB_MW=existing,
                     national_peak_without_easybikes_MW=round(base.max()), national_peak_uncontrolled_MW=round((base + Lu).max()),
                     national_peak_valley_filling_MW=round((base + Lv).max()),
                     easybike_share_of_demand_00_01h_pct=round(100 * Lu[i0:i1].mean() / base[i0:i1].mean(), 1),
                     added_load_net_of_existing_at_00_01h_MW=round((Lu - existing * shape)[i0:i1].mean())))
    print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(oc.R("output", "optimization", "national_double_count.csv"), index=False)
