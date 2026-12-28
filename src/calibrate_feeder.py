"""Bayesian calibration of the easy-bike charging model against measured feeder load.

Use: measured hourly (or finer) load of
  * one or more TREATED feeders in an easy-bike area (e.g. Kamrangirchar, Jatrabari, Mirpur), and
  * one or more CONTROL feeders with similar housing but few easy bikes (strongly recommended),
for the same days (at least 2 weeks; 4 weeks is better, see output/calibration/synthetic/recovery.csv).

    python src/calibrate_feeder.py data/feeder_measurements.csv --treated 30613 --control 40308 [--prior-vehicles 3000]
    python src/calibrate_feeder.py data/feeder_measurements.csv --treated 30613 --control none     (no control feeder)
    python src/calibrate_feeder.py --synthetic                                                     (recovery test)

Input CSV (template: data/feeder_measurements_TEMPLATE.csv): timestamp, feeder, load_kW
  timestamp = start of the interval, local time (Asia/Dhaka); any interval of 60 min or less.

Model, for day d and hour h (Bayesian, adaptive Metropolis, no extra packages):
  y_treated(d,h) = a + k * base(d,h) * (1 + S(h)) + EV(h; N, kwh, mix, shift) + e
  S(h) = c1 sin + c2 cos (24 h) + c3 sin + c4 cos (12 h): the treated feeder's daily shape may differ smoothly from the
         control's (prior sd 0.04 each). An evening difference overlaps charging onset, so this term widens the intervals.
  e follows an AR(1) process within each day (correlation rho); its sd is sigma by day and sigma*exp(lam) from 19:00 to
  08:00, when charging adds its own variation.
  base = the control feeder load (sum of control feeders); with --control none, the PGCB national hourly shape of the
         same day, normalised (weak: confounds any shape difference between the feeder and the nation).
  EV   = N vehicles plugging in at the surveyed times (Awal et al. 2019: mix of the two published tables, shifted by
         'shift' hours), each charging along the measured lead-acid curve (Fattah 2018) until it has drawn 'kwh' from
         the grid, unplugging 06:00-08:00 (survey). Same physics as src/easybike_survey_model.py.
Priors (cited):
  N      log-normal around the model's estimate for that feeder (output/optimization/feeder_hosting.csv,
         'vehicles_charging_central'), factor 2 either way (sd of log = 0.7). Fleet size is the least known input.
  kwh    Normal(9.32, 1.5) kWh from the grid per vehicle-night, 5-14 (Das et al. 2025 citing Al-Amin & Sahabuddin 2023;
         10-12 kWh in CPD 2025 and Awal et al. 2019).
  mix    Uniform(0, 1) between the two survey tables (Awal et al. 2019).
  shift  Normal(0, 1) h, limited to +-3 h (timing may have changed since the 2019 survey).
  a, k   weak priors; c1..c4 Normal(0, 0.04); sigma half-normal; lam Normal(0, 1); rho uniform(-0.95, 0.95).
N and kwh are only weakly separable (the night energy N*kwh is well identified; the split rests on the kwh prior and on
the curve shape). Results report both and the night energy.
Writes output/calibration/<name>/.
"""
import os, sys, json, argparse
import numpy as np, pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)
ETA = 0.80                                                   # charger efficiency AC->DC, ASSUMPTION (as in the model)

# ---------------------------------------------------------------- forward model (same as src/easybike_survey_model.py)
MIN = 48 * 60
ARR = {"A": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.20), (21.5, 0.50), (22.0, 1.0)],     # EICT 2019 Table I
       "B": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.40), (21.5, 0.90), (22.0, 1.0)]}     # Energy Consumption Analysis Table I
DEP = [(30.0, 1.0), (30.5, 0.60), (31.5, 0.30), (32.0, 0.0)]
SURV = np.interp(np.arange(MIN) / 60, *zip(*DEP)); SURV[:30 * 60] = 1.0
cc = pd.read_csv(R("data", "charge_curve_fattah2018.csv"))
E_FULL = float(cc.dc_power_kW.sum())
CURVE = np.interp(np.arange(600) + 0.5, np.arange(10) * 60 + 30, cc.dc_power_kW.values)
CURVE *= E_FULL / (CURVE.sum() / 60)
REM = np.cumsum(CURVE[::-1])[::-1] / 60
MGRID = np.arange(MIN) / 60.0


def ev_profile_kw(n, kwh, mix, shift):
    """Hourly mean easy-bike load (kW) for clock hours 0..23 of one night."""
    tA = np.array([p[0] for p in ARR["A"]]) + shift
    cdf = (1 - mix) * np.interp(MGRID, tA, [p[1] for p in ARR["A"]]) + mix * np.interp(MGRID, tA, [p[1] for p in ARR["B"]])
    arr = np.diff(cdf, prepend=0.0)
    need = kwh * ETA
    if need >= E_FULL:
        g = CURVE * need / E_FULL
    else:
        i0 = int(np.searchsorted(-REM, -need)); g = CURVE[i0:] * need / (CURVE[i0:].sum() / 60)
    load = np.convolve(arr, g / ETA)[:MIN] * SURV * n       # kW
    day = load[:1440] + load[1440:]
    return day.reshape(24, 60).mean(axis=1)


# ---------------------------------------------------------------- data
def smooth_base(df):
    """Control load as each day's mean times the average daily shape: removes hour-to-hour noise of the control feeder,
    which otherwise biases the easy-bike estimate low (errors in variables; see output/calibration/synthetic/recovery.csv)."""
    m = df.groupby("day").base.transform("mean")
    return m * (df.base / m).groupby(df.h).transform("mean")


def load_measurements(path, treated, control, smooth=False):
    m = pd.read_csv(path, dtype={"feeder": str})
    m["timestamp"] = pd.to_datetime(m.timestamp)
    m["hour"] = m.timestamp.dt.floor("h")
    h = m.groupby(["feeder", "hour"]).load_kW.mean().unstack(0)
    y = h[treated].sum(axis=1, min_count=len(treated))
    if control:
        base = h[control].sum(axis=1, min_count=len(control))
    else:
        base = pgcb_shape(y.index)
    df = pd.DataFrame({"y": y, "base": base}).dropna()
    df["day"] = df.index.normalize(); df["h"] = df.index.hour
    full = df.groupby("day").h.count() == 24
    df = df[df.day.isin(full[full].index)].copy()
    if smooth and control:
        df["base"] = smooth_base(df)
    return df


def pgcb_shape(index):
    x = pd.read_excel(R("raw", "grid", "pgcb", "PGCB_date_power_demand.xlsx"))
    x["datetime"] = pd.to_datetime(x.datetime); x = x[x.datetime.dt.minute == 0]
    s = pd.to_numeric(x.demand_mw, errors="coerce").groupby(x.datetime).mean()
    s = s / s.groupby(s.index.normalize()).transform("mean")
    out = s.reindex(index)
    if out.isna().mean() > 0.5:                              # dates outside the PGCB series: same month, mean shape
        mshape = s.groupby([s.index.month, s.index.hour]).mean()
        out = pd.Series([mshape.get((t.month, t.hour), np.nan) for t in index], index=index)
    return out


# ---------------------------------------------------------------- Bayesian model
NAMES = ["logN", "kwh", "mix", "shift", "a", "k", "c1", "c2", "c3", "c4", "logsig", "lam", "rho"]
_W = 2 * np.pi * np.arange(24) / 24
HARM = np.c_[np.sin(_W), np.cos(_W), np.sin(2 * _W), np.cos(2 * _W)]
NIGHT = ((np.arange(24) >= 19) | (np.arange(24) < 8)).astype(float)


def make_logpost(df, n0):
    y = df.y.values; base = df.base.values; hh = df.h.values
    y_scale = float(np.std(y)); k0 = float(np.median(y) / np.median(base))

    nd = len(y) // 24
    def logpost(th):
        logN, kwh, mix, shift, a, k, c1, c2, c3, c4, logsig, lam, rho = th
        if not (5 <= kwh <= 14 and 0 <= mix <= 1 and -3 <= shift <= 3 and k > 0 and -8 < logsig < 12 and -3 < lam < 3 and -0.95 < rho < 0.95):
            return -np.inf
        ev = ev_profile_kw(np.exp(logN), kwh, mix, shift)[hh]
        mu = a + k * base * (1 + (HARM @ np.array([c1, c2, c3, c4]))[hh]) + ev
        sig = np.exp(logsig + lam * NIGHT[hh])
        r = ((y - mu) / sig).reshape(nd, 24)
        u = r[:, 1:] - rho * r[:, :-1]
        ll = -0.5 * (np.sum(u ** 2) + (1 - rho ** 2) * np.sum(r[:, 0] ** 2)) + 0.5 * nd * np.log(1 - rho ** 2) - np.sum(np.log(sig))
        lp = (-0.5 * ((logN - np.log(n0)) / 0.7) ** 2 - 0.5 * ((kwh - 9.32) / 1.5) ** 2 - 0.5 * (shift / 1.0) ** 2
              - 0.5 * (a / (2 * y_scale + 1e-9)) ** 2 - 0.5 * (np.log(k / k0) / 1.0) ** 2 - 0.5 * (np.exp(logsig) / y_scale) ** 2
              - 0.5 * (c1 ** 2 + c2 ** 2 + c3 ** 2 + c4 ** 2) / 0.04 ** 2 - 0.5 * lam ** 2)
        return ll + lp
    th0 = np.array([np.log(n0), 9.32, 0.5, 0.0, 0.0, k0, 0.0, 0.0, 0.0, 0.0, np.log(0.1 * y_scale + 1e-6), 0.0, 0.3])
    return logpost, th0


def init_fit(logpost, th0, df, n0):
    """Start the chain near the best fit: least squares for a, k, sigma on a coarse grid of the others."""
    best = (-np.inf, th0)
    for lN in np.log(n0) + np.linspace(-1.4, 1.4, 9):
        for kwh in (7.5, 9.32, 11.5):
            for mix in (0.0, 0.5, 1.0):
                for sh in (-1.0, 0.0, 1.0):
                    ev = ev_profile_kw(np.exp(lN), kwh, mix, sh)[df.h.values]
                    X = np.c_[np.ones(len(df)), df.base.values]
                    (a, k), *_ = np.linalg.lstsq(X, df.y.values - ev, rcond=None)
                    if k <= 0:
                        continue
                    s = np.std(df.y.values - ev - X @ [a, k])
                    th = np.array([lN, kwh, mix, sh, a, k, 0.0, 0.0, 0.0, 0.0, np.log(s + 1e-6), 0.0, 0.3])
                    lp = logpost(th)
                    if lp > best[0]:
                        best = (lp, th)
    return best[1]


def adaptive_metropolis(logpost, th0, n_iter=40000, burn=15000, seed=1):
    """Haario et al. (2001) adaptive Metropolis."""
    rng = np.random.default_rng(seed); d = len(th0)
    scale0 = np.abs(th0) * 0.02 + np.array([0.05, 0.2, 0.05, 0.1, 1.0, 0.01, 0.005, 0.005, 0.005, 0.005, 0.05, 0.05, 0.05])
    cov = np.diag(scale0 ** 2); th = th0.copy(); lp = logpost(th)
    chain = np.empty((n_iter, d)); acc = 0; sd = 2.38 ** 2 / d
    for i in range(n_iter):
        if i > 2000 and i % 500 == 0:
            cov = np.cov(chain[i // 2:i].T) * sd + 1e-10 * np.eye(d)
        prop = rng.multivariate_normal(th, cov if i > 2000 else np.diag(scale0 ** 2))
        lpp = logpost(prop)
        if np.log(rng.random()) < lpp - lp:
            th, lp = prop, lpp; acc += 1 if i >= burn else 0
        chain[i] = th
    return chain[burn:], acc / (n_iter - burn)


def summarise(chain, df, truth=None):
    s = pd.DataFrame(chain, columns=NAMES)
    s["vehicles"] = np.exp(s.logN)
    s["night_energy_kWh"] = s.vehicles * s.kwh
    pk = []
    for r in s.iloc[::50].itertuples():
        pk.append(ev_profile_kw(r.vehicles, r.kwh, r.mix, r.shift).max())
    rows = []
    for col, lab in [("vehicles", "Easy bikes charging per night on the feeder(s)"), ("kwh", "kWh from the grid per vehicle-night"),
                     ("night_energy_kWh", "Easy-bike energy per night (kWh)"), ("mix", "Arrival mix (0 = EICT table, 1 = later table)"),
                     ("shift", "Shift of plug-in times (h)")]:
        q = s[col].quantile([0.05, 0.5, 0.95]).values
        rows.append(dict(parameter=lab, p5=q[0], median=q[1], p95=q[2], truth=(truth or {}).get(col, np.nan)))
    q = np.quantile(pk, [0.05, 0.5, 0.95])
    rows.append(dict(parameter="Easy-bike peak on the feeder(s) (kW, hourly mean)", p5=q[0], median=q[1], p95=q[2],
                     truth=(truth or {}).get("peak_kW", np.nan)))
    return pd.DataFrame(rows), s


def plot_fit(df, s, path, title):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    med = s.median()
    prof = df.groupby("h")[["y", "base"]].mean()
    ev = np.array([ev_profile_kw(r.vehicles, r.kwh, r.mix, r.shift) for r in s.iloc[::200].itertuples()])
    fit_base = med.a + med.k * prof.base * (1 + HARM @ med[["c1", "c2", "c3", "c4"]].values.astype(float))
    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=170)
    ax.plot(prof.index, prof.y, "k.-", lw=1.5, label="Measured treated feeder (mean day)")
    ax.plot(prof.index, fit_base, color="#8a8a8a", lw=1.5, label="Fitted base load (from control)")
    ax.fill_between(prof.index, fit_base + np.quantile(ev, 0.05, axis=0), fit_base + np.quantile(ev, 0.95, axis=0), color="#1f6fb2", alpha=.25,
                    label="Base + easy-bike charging, 90 % interval")
    ax.plot(prof.index, fit_base + np.median(ev, axis=0), color="#1f6fb2", lw=2, label="Base + easy-bike charging, median")
    ax.set_xticks(range(0, 24, 3)); ax.set_xlabel("Hour of day"); ax.set_ylabel("Load (kW)"); ax.set_title(title, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False); ax.grid(axis="y", alpha=.3); ax.legend(frameon=False, fontsize=7.5)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def calibrate(df, n0, name, truth=None, title=None, n_iter=40000):
    out = R("output", "calibration", name); os.makedirs(out, exist_ok=True)
    logpost, th0 = make_logpost(df, n0)
    th0 = init_fit(logpost, th0, df, n0)
    chain, acc = adaptive_metropolis(logpost, th0, n_iter=n_iter)
    tab, s = summarise(chain, df, truth)
    tab["acceptance"] = round(acc, 3); tab["days"] = df.day.nunique()
    tab.round(3).to_csv(os.path.join(out, "posterior_summary.csv"), index=False)
    s.iloc[::10].round(4).to_csv(os.path.join(out, "posterior_samples.csv.gz"), index=False)
    plot_fit(df, s, os.path.join(out, "fit.png"), title or name)
    return tab


# ---------------------------------------------------------------- synthetic recovery test
CASES = [("Control feeder, 28 days", 28, 0.0, True, False), ("Control feeder, smoothed, 28 days", 28, 0.0, True, True),
         ("Control feeder, smoothed, 14 days", 14, 0.0, True, True), ("Control feeder, smoothed, 7 days", 7, 0.0, True, True),
         ("Control feeder, smoothed, 8 % shape mismatch, 28 days", 28, 0.08, True, True),
         ("No control feeder (PGCB shape), 8 % shape mismatch, 28 days", 28, 0.08, False, False)]
HH = np.arange(24)
MISMATCH = np.exp(-(HH - 19.5) ** 2 / (2 * 1.5 ** 2)) - 0.5 * np.exp(-(HH - 11) ** 2 / (2 * 2.0 ** 2))   # evening lighting bump, midday dip


def winter_shapes():
    x = pd.read_excel(R("raw", "grid", "pgcb", "PGCB_date_power_demand.xlsx"))
    x["datetime"] = pd.to_datetime(x.datetime); x = x[x.datetime.dt.minute == 0]
    s = pd.to_numeric(x.demand_mw, errors="coerce").groupby(x.datetime).mean()["2023-11-01":"2025-02-28"]
    s = s[s.index.month.isin([11, 12, 1, 2])]
    return {d: g.values / g.values.mean() for d, g in s.groupby(s.index.normalize()) if len(g) == 24}


def make_case(shapes, nd, mismatch, use_ctrl, seed, smooth=False):
    """Synthetic treated + control feeders with known easy-bike charging. Truth and the prior's error vary by seed."""
    rng = np.random.default_rng(seed)
    truth = dict(vehicles=float(rng.uniform(1500, 4000)), kwh=float(rng.uniform(8, 12)), mix=float(rng.uniform(0, 1)), shift=float(rng.uniform(-1, 1)))
    ev = ev_profile_kw(truth["vehicles"], truth["kwh"], truth["mix"], truth["shift"])
    truth["night_energy_kWh"] = truth["vehicles"] * truth["kwh"]; truth["peak_kW"] = float(ev.max())
    keys = sorted(shapes); i0 = int(rng.integers(0, len(keys) - nd)); days = keys[i0:i0 + nd]
    recs = []
    for d in days:
        sh = shapes[d]
        ctrl = 6000 * sh * (1 + 0.03 * rng.standard_normal(24))                       # control feeder, kW, 3 % noise
        tb = 5000 * sh * (1 + mismatch * MISMATCH) * (1 + 0.03 * rng.standard_normal(24))
        y = tb + ev * (1 + 0.05 * rng.standard_normal(24))                            # charging varies 5 % hour to hour
        recs += [(d + pd.Timedelta(hours=h), y[h], ctrl[h]) for h in range(24)]
    df = pd.DataFrame(recs, columns=["t", "y", "base"]).set_index("t")
    df["day"] = df.index.normalize(); df["h"] = df.index.hour
    if not use_ctrl:
        df["base"] = np.concatenate([shapes[d] for d in days])
    elif smooth:
        df["base"] = smooth_base(df)
    n0 = truth["vehicles"] * float(np.exp(rng.normal(0, 0.5)))                     # the prior guess is off by about x1.6
    return df, truth, n0


def _rep(args):
    ci, rep, shapes = args
    name, nd, mm, uc, sm = CASES[ci]
    df, truth, n0 = make_case(shapes, nd, mm, uc, seed=1000 * (ci + 1) + rep, smooth=sm)
    logpost, th0 = make_logpost(df, n0)
    th0 = init_fit(logpost, th0, df, n0)
    chain, acc = adaptive_metropolis(logpost, th0, n_iter=60000, burn=25000, seed=rep)
    tab, _ = summarise(chain, df, truth)
    tab.insert(0, "case", name); tab.insert(1, "replicate", rep); tab["acceptance"] = acc
    return tab


def synthetic(reps=20):
    """Recovery test: data made from the model with known values, then calibrated; bias and 90 % coverage per case."""
    from concurrent.futures import ProcessPoolExecutor
    shapes = winter_shapes()
    out = R("output", "calibration", "synthetic"); os.makedirs(out, exist_ok=True)
    for ci, (name, nd, mm, uc, sm) in enumerate(CASES):                                 # one example fit per case, with figure
        df, truth, n0 = make_case(shapes, nd, mm, uc, seed=1000 * (ci + 1) + 99, smooth=sm)
        calibrate(df, n0, os.path.join("synthetic", f"case{ci + 1}"), truth=truth, title=f"Synthetic test: {name}", n_iter=30000)
    jobs = [(ci, r, shapes) for ci in range(len(CASES)) for r in range(reps)]
    with ProcessPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2)) as ex:
        res = pd.concat(list(ex.map(_rep, jobs)), ignore_index=True)
    res["inside_90pct"] = (res.truth >= res.p5) & (res.truth <= res.p95)
    res["error_pct"] = 100 * (res["median"] - res.truth) / res.truth.abs().clip(lower=1e-9)
    res["width_pct"] = 100 * (res.p95 - res.p5) / res.truth.abs().clip(lower=1e-9)
    res.round(4).to_csv(os.path.join(out, "recovery_replicates.csv"), index=False)
    keep = ["Easy bikes charging per night on the feeder(s)", "Easy-bike energy per night (kWh)", "Easy-bike peak on the feeder(s) (kW, hourly mean)", "Shift of plug-in times (h)"]
    r = res[res.parameter.isin(keep)].copy()
    r.loc[r.parameter == "Shift of plug-in times (h)", "error_pct"] = np.nan                  # shift is in hours, not %
    r["abs_error_h"] = np.where(r.parameter == "Shift of plug-in times (h)", (r["median"] - r.truth).abs(), np.nan)
    summ = r.groupby(["case", "parameter"], sort=False).agg(replicates=("replicate", "count"), coverage_90pct=("inside_90pct", "mean"),
                                                            median_abs_error_pct=("error_pct", lambda v: v.abs().median()),
                                                            median_error_pct=("error_pct", "median"),
                                                            median_abs_error_h=("abs_error_h", "median")).reset_index()
    summ["coverage_90pct"] = (100 * summ.coverage_90pct).round(0)
    summ.round(2).to_csv(os.path.join(out, "recovery.csv"), index=False)
    print(summ.round(2).to_string(index=False))
    t = pd.DataFrame({"timestamp": pd.date_range("2025-01-06", periods=48, freq="h")})
    tmpl = pd.concat([t.assign(feeder="TREATED_FEEDER_ID", load_kW=""), t.assign(feeder="CONTROL_FEEDER_ID", load_kW="")])
    tmpl.to_csv(R("data", "feeder_measurements_TEMPLATE.csv"), index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="?"); ap.add_argument("--treated"); ap.add_argument("--control", default="none")
    ap.add_argument("--prior-vehicles", type=float); ap.add_argument("--name", default="feeder"); ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--raw-control", action="store_true", help="use the control feeder hour by hour instead of smoothed (default: smoothed)")
    a = ap.parse_args()
    if a.synthetic:
        synthetic(); sys.exit()
    tr = a.treated.split(","); ctl = [] if a.control == "none" else a.control.split(",")
    n0 = a.prior_vehicles
    if n0 is None:
        fh = pd.read_csv(R("output", "optimization", "feeder_hosting.csv"), dtype={"feeder": str}).set_index("feeder")
        n0 = float(sum(fh.vehicles_charging_central.get(f, np.nan) for f in tr))
        assert np.isfinite(n0), "feeder not in DPDC list: give --prior-vehicles"
    df = load_measurements(a.csv, tr, ctl, smooth=not a.raw_control)
    tab = calibrate(df, n0, a.name, title=f"Feeder {a.treated}" + (f" vs control {a.control}" if ctl else ""))
    print(tab.round(2).to_string(index=False))
