"""Optimised (coordinated) overnight charging of Dhaka easy bikes under the measured lead-acid taper.

Question: how much can coordinated charging lower the night peak, and how many easy bikes can each real DPDC feeder
host, when every bike must still get its energy before it leaves in the morning?

Linear program (scipy HiGHS). Vehicles are grouped in cohorts with the same plug-in time, departure time and energy need.
For one vehicle of cohort c and 15-minute step t:
    p[c,t] >= 0                      DC charging power, kW
    e[c,t+1] = e[c,t] + p[c,t]*dt    energy charged so far, kWh
    p[c,t] <= a_k + b_k * SOC[c,t]   for every segment k of the concave upper envelope of the measured charge curve
                                     (power falls as the lead-acid battery fills; SOC = soc0 + e/cap)
    e[c,end] + u[c] = need[c]        u = energy not delivered before departure (penalised)
Grid load L[t] = sum_c n_c * p[c,t] / eta.

Objectives: minimum Dhaka peak; valley filling of national demand (PGCB); minimum bill under a time-of-use tariff.
Reference cases (simulated, not optimised): uncontrolled, timer from 23:00, and a local 'spread' rule in each charger.

Inputs (all cited in data/ and output/survey_model/parameters.csv):
  survey timing        data/plugin_share_awal2019.csv (Awal et al. 2019, two papers)
  charge curve         data/charge_curve_fattah2018.csv (Fattah 2018, AIUB MEng thesis, Table B.1)
  energy per night     9.32 kWh AC (Das et al. 2025 citing Al-Amin & Sahabuddin 2023)
  fleet, share, eta    2 million (CPD 2025, Table 3), 0.9 and 0.8 (ASSUMPTIONS)
  tariff               9.62 / 12.14 BDT/kWh (CPD 2025, p. 34); peak window 17:00-23:00 = ASSUMPTION
  national demand      output/survey_model/grid_comparison_hourly.csv (PGCB hourly means, UCI dataset 1175)
  feeders              output/survey_model/dpdc_feeder_load.csv (DPDC public GIS, summed transformer kVA)
  agent cohorts        matsim/run2/ev_charging_activities.csv.gz + data/matsim/agents.csv (MATSim agent model)
Writes output/optimization/.
"""
import os, gzip
import numpy as np, pandas as pd
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)
OUT = R("output", "optimization"); os.makedirs(OUT, exist_ok=True)

FLEET, SHARE, KWH_AC, ETA = 2.0e6, 0.9, 9.32, 0.80
N_VEH = FLEET * SHARE
DT = 0.25                                   # h
T0 = 12.0                                   # axis starts 12:00, 26 h long
NT = int(26 / DT)
clock = lambda i: f"{int((T0 + i * DT) % 24):02d}:{int(round(((T0 + i * DT) % 1) * 60)):02d}"
BIG = 1e4                                   # penalty per kWh not delivered (far above any tariff)

# ---------------------------------------------------------------- measured charge curve as power limit by state of charge
cc = pd.read_csv(R("data", "charge_curve_fattah2018.csv"))
kw = cc.dc_power_kW.values
E_FULL = float(kw.sum())                                    # 9.05 kWh DC over 10 h
soc_pts = np.concatenate([[0], np.cumsum(kw)[:-1] / E_FULL])  # SOC at the start of each measured hour
pts = sorted(zip(soc_pts, kw)) + [(1.0, kw[-1])]


def upper_hull(p):
    h = []
    for q in p:
        while len(h) >= 2 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) >= 0:
            h.pop()
        h.append(q)
    return h


hull = upper_hull(pts)
SEG = [((y1 - y0) / (x1 - x0), y0 - (y1 - y0) / (x1 - x0) * x0) for (x0, y0), (x1, y1) in zip(hull[:-1], hull[1:])]   # (b, a)
PMAX = max(kw)
f_soc = lambda s: min(PMAX, min(a + b * s for b, a in SEG))
pd.DataFrame(hull, columns=["soc", "kW_dc"]).to_csv(os.path.join(OUT, "charge_limit_envelope.csv"), index=False)

# ---------------------------------------------------------------- cohorts from the survey
ARR = {"A": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.20), (21.5, 0.50), (22.0, 1.0)],
       "B": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.40), (21.5, 0.90), (22.0, 1.0)]}
DEP = [(30.0, 1.0), (30.5, 0.60), (31.5, 0.30), (32.0, 0.0)]


def survey_cohorts(mix=0.5):
    tq = np.arange(19.0, 22.0001, DT)
    cdf = (1 - mix) * np.interp(tq, *zip(*ARR["A"])) + mix * np.interp(tq, *zip(*ARR["B"]))
    pa = np.diff(cdf)                                         # share plugging in during each 15 min
    tdq = np.arange(30.0, 32.0001, DT)
    pdp = -np.diff(np.interp(tdq, *zip(*DEP)))                # share leaving during each 15 min
    need = KWH_AC * ETA
    out = []
    for i, a in enumerate(pa):
        for j, d in enumerate(pdp):
            if a * d > 0:
                out.append(dict(n=N_VEH * a * d, ia=int(round((tq[i] - T0) / DT)), idp=int(round((tdq[j] - T0) / DT)),
                                need=need, cap=E_FULL, soc0=max(0.0, 1 - need / E_FULL)))
    return out


def agent_cohorts():
    """Plug-in time, departure and energy need of each simulated bike (MATSim run, 1 % sample, scaled to N_VEH)."""
    e = pd.read_csv(R("matsim", "run2", "ev_charging_activities.csv.gz"), sep=None, engine="python")
    a = pd.read_csv(R("data", "matsim", "agents.csv")).set_index("id")
    e = e.join(a[["dep2_s", "target_return_s"]], on="vehicle_id")
    e["arr_h"] = e.start_time / 3600
    e["dep_h"] = (e.start_time + (e.dep2_s - e.target_return_s)) / 3600
    cap = 8.4                                                 # battery of the agent model (Fattah 2018)
    e["need"] = (cap - e.start_charge_kWh).clip(lower=0)
    e["ia"] = (np.floor((e.arr_h - T0) / (2 * DT)) * 2).clip(0, NT - 2).astype(int)     # 30-min groups (keeps the LP small)
    e["idp"] = (np.floor((e.dep_h - T0) / (2 * DT)) * 2).clip(upper=NT).astype(int)
    e = e[e.idp > e.ia + 1]
    e["nb"] = e.need.round()                                  # 1 kWh groups
    g = e.groupby(["ia", "idp", "nb"]).size().reset_index(name="k")
    sc = N_VEH / g.k.sum()
    return [dict(n=r.k * sc, ia=int(r.ia), idp=int(r.idp), need=float(r.nb), cap=cap, soc0=max(0.0, 1 - r.nb / cap)) for r in g.itertuples()]


# ---------------------------------------------------------------- simulated rules
def hours_to_finish(s0, s1, cap, n=40):
    """Hours a battery needs to go from SOC s0 to s1 at the full measured power (taper envelope)."""
    if s1 <= s0:
        return 0.0
    ss = np.linspace(s0, s1, n + 1); mid = (ss[:-1] + ss[1:]) / 2
    return float(sum((ss[1] - ss[0]) * cap / max(f_soc(m), 1e-6) for m in mid))


def simulate(coh, rule="uncontrolled", start_h=None):
    L = np.zeros(NT); unmet = 0.0
    for c in coh:
        e = 0.0; t0 = c["ia"]
        if start_h is not None:
            t0 = max(t0, int(round((start_h - T0) / DT)))
        for t in range(t0, min(c["idp"], NT)):
            soc = c["soc0"] + e / c["cap"]
            p = min(f_soc(soc), (c["need"] - e) / DT)
            if rule == "spread":                              # local rule: spread the rest evenly over the time left
                p = min(p, max((c["need"] - e) / ((c["idp"] - t) * DT), 0.0) * 1.05)
            elif rule == "spread_full":                       # same rule, but the charger also knows its own taper and goes to
                left = (c["idp"] - t) * DT                    # full power once the time it needs at full power fills the time left
                if hours_to_finish(soc, c["soc0"] + c["need"] / c["cap"], c["cap"]) < left - DT:
                    p = min(p, max((c["need"] - e) / left, 0.0) * 1.05)
            p = max(p, 0.0); e += p * DT
            L[t] += c["n"] * p / ETA / 1000
        unmet += c["n"] * max(c["need"] - e, 0) / ETA / 1000
    return L, unmet


# ---------------------------------------------------------------- linear program
def optimise(coh, objective="peak", base=None, price=None, cap_mw=None):
    idx = []; off = 0
    for c in coh:
        w = list(range(c["ia"], min(c["idp"], NT)))
        idx.append((off, w)); off += 2 * len(w) + 1           # p for each step, e after each step, u
    nz = off + 1                                              # z
    rows, cols, vals, b_ub = [], [], [], []
    Aeq_r, Aeq_c, Aeq_v, b_eq = [], [], [], []
    r = 0; req = 0
    load_terms = [[] for _ in range(NT)]
    for c, (o, w) in zip(coh, idx):
        m = len(w); P = lambda k: o + k; E = lambda k: o + m + k; U = o + 2 * m
        for k, t in enumerate(w):
            # e_k = e_{k-1} + p_k dt   (e_{-1} = 0)
            Aeq_r += [req, req]; Aeq_c += [E(k), P(k)]; Aeq_v += [1.0, -DT]
            if k > 0:
                Aeq_r.append(req); Aeq_c.append(E(k - 1)); Aeq_v.append(-1.0)
            b_eq.append(0.0); req += 1
            # taper: p_k <= a + b*(soc0 + e_{k-1}/cap)
            for b_, a_ in SEG:
                rows.append(r); cols.append(P(k)); vals.append(1.0)
                if k > 0:
                    rows.append(r); cols.append(E(k - 1)); vals.append(-b_ / c["cap"])
                b_ub.append(a_ + b_ * c["soc0"]); r += 1
            load_terms[t].append((P(k), c["n"] / ETA / 1000))
        Aeq_r += [req, req]; Aeq_c += [E(m - 1), U]; Aeq_v += [1.0, 1.0]; b_eq.append(c["need"]); req += 1
    cost = np.zeros(nz)
    for c, (o, w) in zip(coh, idx):
        cost[o + 2 * len(w)] = BIG * c["n"] / ETA / 1000
    for t in range(NT):
        if not load_terms[t]:
            continue
        if objective in ("peak", "national") or cap_mw is not None:
            for j, v in load_terms[t]:
                rows.append(r); cols.append(j); vals.append(v)
            if objective in ("peak", "national"):
                rows.append(r); cols.append(nz - 1); vals.append(-1.0)
                b_ub.append(-(base[t] if objective == "national" else 0.0))
            else:
                b_ub.append(cap_mw)
            r += 1
        if objective == "cost":
            for j, v in load_terms[t]:
                cost[j] += price[t] * v * DT
    if objective in ("peak", "national"):
        cost[nz - 1] = 1.0 * 1e3                              # MW of peak weighs far more than any kWh cost term
    A = coo_matrix((vals, (rows, cols)), shape=(r, nz)).tocsr()
    Aeq = coo_matrix((Aeq_v, (Aeq_r, Aeq_c)), shape=(req, nz)).tocsr()
    ub = [(0, PMAX)] * nz
    for c, (o, w) in zip(coh, idx):
        m = len(w)
        for k in range(m, 2 * m):
            ub[o + k] = (0, c["need"])
        ub[o + 2 * m] = (0, c["need"])
    ub[nz - 1] = (0, None)
    res = linprog(cost, A_ub=A, b_ub=b_ub, A_eq=Aeq, b_eq=b_eq, bounds=ub, method="highs")
    assert res.status == 0, res.message
    x = res.x; L = np.zeros(NT); unmet = 0.0
    for c, (o, w) in zip(coh, idx):
        m = len(w)
        for k, t in enumerate(w):
            L[t] += c["n"] * x[o + k] / ETA / 1000
        unmet += c["n"] * x[o + 2 * m] / ETA / 1000
    return L, unmet


if __name__ == "__main__":
    # ---------------------------------------------------------------- inputs on the time axis
    hrs = (T0 + np.arange(NT) * DT) % 24
    g = pd.read_csv(R("output", "survey_model", "grid_comparison_hourly.csv"))
    nat = np.interp(hrs, np.r_[g.hour, 24], np.r_[g.national_demand_MW, g.national_demand_MW.iloc[0]])
    TARIFF_FLAT, TARIFF_PEAK = 9.62, 12.14                        # BDT/kWh, CPD 2025 p. 34
    price = np.where((hrs >= 17) & (hrs < 23), TARIFF_PEAK, TARIFF_FLAT)

    rows, prof = [], pd.DataFrame({"time": [clock(i) for i in range(NT)]})


    def record(name, model, L, unmet, note):
        pk = int(np.argmax(L)); e = L.sum() * DT
        bill = float((L * price).sum() * DT * 1000 / 1e6)
        rows.append(dict(cohorts=model, scenario=name, peak_MW=round(L.max(), 1), peak_time=clock(pk),
                         load_at_national_peak_19_20h_MW=round(L[int((19 - T0) / DT):int((20 - T0) / DT)].mean(), 1),
                         national_peak_with_easybikes_MW=round((nat + L).max(), 0),
                         energy_MWh=round(e, 0), not_delivered_pct=round(100 * unmet / (e + unmet), 2),
                         bill_million_BDT_per_night=round(bill, 2), how=note))
        prof[f"{model}: {name} (MW)"] = L.round(1)


    for model, coh in [("Survey", survey_cohorts()), ("Agent", agent_cohorts())]:
        print(model, len(coh), "cohorts", flush=True)
        record("Uncontrolled", model, *simulate(coh), "simulated: full measured power from plug-in")
        record("Timer from 23:00", model, *simulate(coh, start_h=23.0), "simulated: charging held until the 17-23 h peak tariff ends")
        record("Spread rule in each charger", model, *simulate(coh, "spread"), "simulated: each charger spreads the rest of its energy evenly over the time left; no communication")
        record("Spread rule, full energy", model, *simulate(coh, "spread_full"), "simulated: spread rule that switches to full power when the taper needs all the time left; no communication")
        Lp, up = optimise(coh, "peak"); print(" peak done", round(Lp.max()), flush=True)
        record("Optimised: lowest Dhaka peak", model, Lp, up, "linear program, minimise the highest 15-min load")
        record("Optimised: fill the national night valley", model, *optimise(coh, "national", base=nat), "linear program, minimise the highest national demand including easy bikes")
        record("Optimised: lowest bill (time-of-use)", model, *optimise(coh, "cost", price=price), "linear program, minimise the electricity bill under the 17-23 h peak tariff")
        record("Optimised: lowest bill, peak capped", model, *optimise(coh, "cost", price=price, cap_mw=Lp.max() * 1.05),
               "linear program, lowest bill with load held within 5 % of the lowest possible peak")

    sc = pd.DataFrame(rows); sc.to_csv(os.path.join(OUT, "scenarios.csv"), index=False)
    prof.to_csv(os.path.join(OUT, "profiles_15min.csv"), index=False)
    print(sc[["cohorts", "scenario", "peak_MW", "peak_time", "national_peak_with_easybikes_MW", "not_delivered_pct", "bill_million_BDT_per_night"]].to_string(index=False))

    # ---------------------------------------------------------------- feeder hosting (load scales with vehicles, so per-vehicle peak is exact)
    fd = pd.read_csv(R("output", "survey_model", "dpdc_feeder_load.csv"), dtype={"feeder": str})
    s = sc[sc.cohorts == "Survey"].set_index("scenario").peak_MW
    unc = s["Uncontrolled"]
    PF = 0.9                                                      # power factor, ASSUMPTION (as in output/survey_model)
    cap_mw = fd.dt_kVA * PF / 1000
    veh_now = fd.easybike_peak_MW / unc * N_VEH                   # easy bikes charging on the feeder (central case)
    hrow = []
    for name in ["Uncontrolled", "Spread rule in each charger", "Optimised: lowest Dhaka peak"]:
        kw_per_veh = s[name] / N_VEH * 1000
        pk = veh_now * kw_per_veh / 1000
        pct = 100 * pk / cap_mw
        for lim in (20, 50):
            fd[f"{name} | hostable at {lim}% (vehicles)"] = (lim / 100 * cap_mw * 1000 / kw_per_veh).round(0)
        fd[f"{name} | peak % of capacity"] = pct.round(1)
        hrow.append(dict(scenario=name, kW_per_vehicle_at_peak=round(kw_per_veh, 3),
                         feeders_over_20pct=int((pct > 20).sum()), feeders_over_50pct=int((pct > 50).sum()),
                         vehicles_hostable_at_20pct_all_feeders=int(fd[f"{name} | hostable at 20% (vehicles)"].sum()),
                         feeders=len(fd)))
    hs = pd.DataFrame(hrow); hs.to_csv(os.path.join(OUT, "feeder_hosting_summary.csv"), index=False)
    fd["vehicles_charging_central"] = veh_now.round(0)
    fd.to_csv(os.path.join(OUT, "feeder_hosting.csv"), index=False)
    print(hs.to_string(index=False))
