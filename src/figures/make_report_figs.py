"""Report figures for the survey-based model (main results). Writes output/survey_model/fig_*.png.
Inputs: output/survey_model/ (2 M) and output/survey_model_1M/ (1 M), output/optimization/, output/matsim/.
"""
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

O = "output/survey_model/"; O1 = "output/survey_model_1M/"
BLUE, GREY, DARK, ORANGE, LIGHT = "#2F6FB5", "#C3C1B6", "#222222", "#D9762B", "#9DBFE6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
S = pd.read_csv(O + "summary.csv").set_index("key").value
S1 = pd.read_csv(O1 + "summary.csv").set_index("key").value
f = lambda v, d=0: f"{float(v):,.{d}f}"


def titled(fig, title, sub):
    fig.text(0.01, 0.975, title, fontsize=14, fontweight="bold", color=DARK, va="top")
    fig.text(0.01, 0.925, sub, fontsize=10, color="#555555", va="top")


def clean(ax):
    ax.spines[["top", "right", "left"]].set_visible(False); ax.grid(axis="y", color="#E5E5E5"); ax.tick_params(length=0)


# ---------------------------------------------------------------- 1 workflow
cols = [("OPEN DATA", [("OpenStreetMap + HDX", "buildings, streets, thanas"), ("Census 2022 (BBS)", "ward and thana population"), ("CPD 2025 field study", "fleet 2 M, tariff"),
                       ("Survey + charge curve", "Awal 2019, Fattah 2018"), ("OSM roads", "129,871 links"), ("PGCB + DPDC GIS", "demand, 651 feeders")]),
        ("MODEL STEPS", [("1 Zones", "BuildZones.java"), ("2 Population per thana", "name fixes, footprint splits"), ("3 Fleet shares", "population key, street key"),
                         ("4 Charging model", "survey timing, measured curve"), ("5 Agent model", "MATSim, 18,000 bikes"), ("6 Coordinated charging", "linear program")]),
        ("OUTPUTS", [("42 thanas, 302 km²", "data/thanas.csv"), ("10.3 M people mapped", "data/thana_population.csv"), ("Thana and feeder peaks", "thana_results, dpdc_feeder_load"),
                     (f"{f(S['peak_uncontrolled_MW'])} MW at {S['peak_time_uncontrolled']}", "profiles, scenarios, Monte Carlo"), ("Same peak, 102 km/day", "output/matsim/"),
                     ("−32 % coordinated peak", "1.04 M bikes hostable")])]
fig, ax = plt.subplots(figsize=(10, 6.6), dpi=160); ax.set_xlim(0, 30); ax.set_ylim(0, 22); ax.axis("off")
fig.text(0.02, 0.97, "Six steps turn open data into thana- and feeder-level charging load", fontsize=14, fontweight="bold", va="top")
xs = [0.5, 10.6, 20.7]; bw, bh = 8.8, 2.4
for ci, (head, items) in enumerate(cols):
    ax.text(xs[ci] + bw / 2, 20.6, head, ha="center", fontsize=10, fontweight="bold", color="#555555")
    for i, (a, b) in enumerate(items):
        y = 17.4 - i * 3.2
        acc = ci == 1 and i in (3, 5)
        ax.add_patch(FancyBboxPatch((xs[ci], y), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.3", fc="#DCE8F5" if acc else "white", ec=BLUE if acc else "#C9C6BC", lw=1.6 if acc else 1))
        ax.text(xs[ci] + bw / 2, y + 1.55, a, ha="center", fontsize=10.5, fontweight="bold")
        ax.text(xs[ci] + bw / 2, y + 0.65, b, ha="center", fontsize=9, color="#555555")
        if ci < 2:
            ax.annotate("", (xs[ci + 1], y + bh / 2), (xs[ci] + bw, y + bh / 2), arrowprops=dict(arrowstyle="->", color="#AAAAAA"))
        if ci == 1 and i < 5:
            ax.annotate("", (xs[1] + bw / 2, y - 0.8), (xs[1] + bw / 2, y), arrowprops=dict(arrowstyle="->", color="#AAAAAA"))
ax.text(0.5, 0.2, "All outputs feed the SimWrapper dashboard (output/dashboard-*.yaml)", fontsize=9, color="#555555")
fig.savefig(O + "fig_workflow.png", bbox_inches="tight"); plt.close(fig)

# ---------------------------------------------------------------- 2 load over the day
p, p1 = pd.read_csv(O + "profiles_15min.csv"), pd.read_csv(O1 + "profiles_15min.csv")
order = list(range(48, 96)) + list(range(0, 48)); x = np.arange(96)
fig, ax = plt.subplots(figsize=(9, 5.2), dpi=160); fig.subplots_adjust(top=0.82, bottom=0.12, left=0.08, right=0.98)
titled(fig, f"2 million easy-bikes draw up to {f(S['peak_uncontrolled_MW'])} MW around 23:00", "Dhaka city, MW, noon to noon; surveyed plug-in times and measured charge curve; dotted = 1 M fleet")
for col, c, lw, ls, lab in [("faster_8h_chargers_MW", GREY, 1.6, "-", "Faster 8 h chargers"), ("timer_from_23h_MW", ORANGE, 1.6, "--", "Timer from 23:00"),
                            ("solar_hubs_30pct_MW", "#9AA0A8", 1.6, "-", "Solar hubs 30%"), ("uncontrolled_MW", BLUE, 3, "-", "Uncontrolled")]:
    ax.plot(x, p[col].values[order], color=c, lw=lw, ls=ls)
ax.plot(x, p1.uncontrolled_MW.values[order], color=GREY, lw=1.6, ls=":")
sc = pd.read_csv(O + "scenarios.csv").set_index("scenario")
ax.text(41, 2900, f"Faster 8 h chargers, {f(sc.loc['faster_8h_chargers','peak_MW'])} MW", fontsize=9.5, color="#555555", ha="right")
ax.text(41, 2380, f"Uncontrolled, {f(sc.loc['uncontrolled','peak_MW'])} MW", fontsize=10, color=BLUE, fontweight="bold", ha="right")
ax.text(68, 2420, f"Timer from 23:00, {f(sc.loc['timer_from_23h','peak_MW'])} MW", fontsize=9.5, color=ORANGE)
ax.text(34, 1660, f"Solar hubs 30%, {f(sc.loc['solar_hubs_30pct','peak_MW'])} MW", fontsize=9.5, color="#555555", ha="right")
ax.text(34, 1180, f"1 M fleet, {f(S1['peak_uncontrolled_MW'])} MW", fontsize=9.5, color="#777777", ha="right")
ax.text(78, 1250, "solar hubs by day", fontsize=9, color="#555555")
ax.set_xticks(range(0, 97, 12)); ax.set_xticklabels([f"{(12 + h) % 24:02d}:00" for h in range(0, 25, 3)]); ax.set_xlim(0, 96)
ax.set_ylim(0, 3100); ax.set_ylabel("MW"); ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}")); clean(ax)
fig.savefig(O + "fig_load_day.png"); plt.close(fig)

# ---------------------------------------------------------------- 3 thana dot chart
t = pd.read_csv(O + "thana_results.csv").sort_values("peak_MW_population")
t["name"] = t.thana.str.replace(" (Dhaka)", "", regex=False)
fig, ax = plt.subplots(figsize=(9, 11), dpi=160); fig.subplots_adjust(top=0.9, bottom=0.06, left=0.2, right=0.97)
titled(fig, "Pallabi carries most load by population; Badda leads by local streets",
       "Peak load per thana, MW, uncontrolled, 2 M fleet (halve for 1 M), two ways of placing the fleet")
y = np.arange(len(t))
ax.hlines(y, t[["peak_MW_population", "peak_MW_local_streets"]].min(axis=1), t[["peak_MW_population", "peak_MW_local_streets"]].max(axis=1), color=GREY, lw=1.5)
ax.scatter(t.peak_MW_local_streets, y, s=46, facecolor="white", edgecolor="#444444", lw=1.5, zorder=3, label="placed by residential and living-street km (OSM)")
ax.scatter(t.peak_MW_population, y, s=46, color=BLUE, zorder=4, label="placed by census population")
ax.set_yticks(y); ax.set_yticklabels(t.name, fontsize=9); ax.set_ylim(-0.8, len(t) - 0.2)
ax.legend(loc="lower right", frameon=False, fontsize=9)
for nm in ("Pallabi", "Badda"):
    r = t[t.name == nm].iloc[0]
    ax.text(max(r.peak_MW_population, r.peak_MW_local_streets) + 4, y[t.name.values == nm][0], f"{r.peak_MW_population:.1f} / {r.peak_MW_local_streets:.1f} MW", va="center", fontsize=9, color="#444444")
ax.set_xlim(0, 320); ax.set_xlabel(f"MW at the city peak ({S['peak_time_uncontrolled']}); 42 thanas, each key sums to {f(S['peak_uncontrolled_MW'])} MW")
ax.spines[["top", "right", "left"]].set_visible(False); ax.grid(axis="x", color="#E5E5E5"); ax.tick_params(length=0)
fig.savefig(O + "fig_thana_keys.png"); plt.close(fig)

# ---------------------------------------------------------------- 4 national grid
g, g1 = pd.read_csv(O + "grid_comparison_hourly.csv"), pd.read_csv(O1 + "grid_comparison_hourly.csv")
hrs = [(12 + k) % 24 for k in range(24)]; gi, g1i = g.set_index("hour").loc[hrs], g1.set_index("hour").loc[hrs]
fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 6.4), dpi=160, gridspec_kw={"height_ratios": [2.2, 1]}); fig.subplots_adjust(top=0.86, bottom=0.07, left=0.08, right=0.98, hspace=0.45)
titled(fig, f"2 million easy-bikes add up to {g.easybike_share_pct.max():.0f}% to national demand around midnight", "% of mean PGCB demand by hour, Jun 2024 to Jun 2025; blue = 2 M fleet, grey = 1 M fleet")
xx = np.arange(24)
a1.bar(xx - 0.2, gi.easybike_share_pct, 0.4, color=BLUE); a1.bar(xx + 0.2, g1i.easybike_share_pct, 0.4, color=GREY)
a1.axhline(5, color="#888888", ls="--", lw=1); a1.text(-0.4, 5.6, "CPD 2025: 5% of capacity", fontsize=9, color="#555555")
a1.text(xx[gi.easybike_share_pct.values.argmax()] - 0.2, g.easybike_share_pct.max() + 0.6, f"{g.easybike_share_pct.max():.1f}%", ha="center", fontsize=9.5, color=BLUE, fontweight="bold")
a1.set_xticks(xx[::3]); a1.set_xticklabels([f"{h:02d}:00" for h in hrs[::3]]); a1.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5)); a1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(decimals=0)); clean(a1)
a2.bar(xx, gi.load_shedding_MW, 0.7, color=GREY); a2.set_title("Load shedding, mean MW by hour (same period; shown for timing, not cause)", loc="left", fontsize=10, fontweight="bold")
a2.set_xticks(xx[::3]); a2.set_xticklabels([f"{h:02d}:00" for h in hrs[::3]]); clean(a2)
fig.savefig(O + "fig_national.png"); plt.close(fig)

# ---------------------------------------------------------------- 5 uncertainty
h, d = pd.read_csv(O + "uncertainty_peak_hist.csv"), pd.read_csv(O + "uncertainty_drivers.csv")
d = d.reindex(d.spearman_rank_correlation_with_peak.abs().sort_values().index)
NICE = {"fleet": "Fleet size", "kwh_day": "kWh per vehicle", "eta": "Charger efficiency", "share": "Share charging", "arrival_mix": "Plug-in timing"}
fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.5, 4.8), dpi=160, gridspec_kw={"width_ratios": [1.6, 1]}); fig.subplots_adjust(top=0.8, bottom=0.25, left=0.07, right=0.97, wspace=0.45)
titled(fig, f"With 2 M as the likeliest fleet: median peak {f(S['peak_MW_p50'])} MW, 90% range {f(S['peak_MW_p5'])}–{f(S['peak_MW_p95'])} MW",
       "20,000 draws. Left: share of draws per 250 MW bin. Right: rank correlation with the peak")
lo = h.peak_MW_bin.str.split(" to ").str[0].astype(float)
a1.bar(lo + 125, h.share_of_draws_pct, 240, color=GREY)
for k, v, st in [("P5", S["peak_MW_p5"], "--"), ("P50", S["peak_MW_p50"], "-"), ("P95", S["peak_MW_p95"], "--")]:
    a1.axvline(float(v), color=BLUE, ls=st, lw=2 if k == "P50" else 1.3); a1.text(float(v), a1.get_ylim()[1] * 1.02, f"{k} {f(v)}", color=BLUE, ha="center", fontsize=9, fontweight="bold")
a1.axvline(float(S["peak_uncontrolled_MW"]), color="#888888", ls=":", lw=1)
tr = matplotlib.transforms.blended_transform_factory(a1.transData, a1.transAxes)
a1.set_ylim(0, h.share_of_draws_pct.max() * 1.12)
a1.plot([float(S1["peak_MW_p5"]), float(S1["peak_MW_p95"])], [-0.3, -0.3], color=GREY, lw=4, clip_on=False, solid_capstyle="round", transform=tr)
a1.plot([float(S1["peak_MW_p50"])], [-0.3], "o", color="#999999", clip_on=False, transform=tr)
a1.text(float(S1["peak_MW_p95"]) + 60, -0.3, f"1 M as likeliest: {f(S1['peak_MW_p5'])}–{f(S1['peak_MW_p95'])} MW, median {f(S1['peak_MW_p50'])}", va="center", fontsize=8.5, color="#555555", clip_on=False, transform=tr)
a1.set_xlim(0, 3000); a1.set_xlabel("city peak, MW", labelpad=4); a1.xaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}")); a1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(decimals=0)); clean(a1)
a2.barh([NICE[i] for i in d.input], d.spearman_rank_correlation_with_peak, color=[BLUE if i == "fleet" else GREY for i in d.input])
for yv, v in enumerate(d.spearman_rank_correlation_with_peak):
    a2.text(max(v, 0) + 0.02, yv, f"{v:+.2f}", va="center", ha="left", fontsize=9)
a2.axvline(0, color="#999999", lw=0.8); a2.set_xlim(-0.3, 1.0); a2.spines[["top", "right", "bottom"]].set_visible(False); a2.tick_params(length=0); a2.set_xticks([])
fig.savefig(O + "fig_uncertainty.png"); plt.close(fig)
print("ok")
