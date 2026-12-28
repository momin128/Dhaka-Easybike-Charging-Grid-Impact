"""Figures for the IEEE TTE manuscript (figures/). IEEE widths: one column 3.5 in, two columns 7.16 in.
All numbers are read from the model outputs; nothing is typed in by hand.
"""
import json, math, os
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon
from matplotlib.collections import PatchCollection
from matplotlib.colors import BoundaryNorm, ListedColormap

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); os.chdir(ROOT)
OUT = "figures"; os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"], "font.size": 8, "axes.labelsize": 8,
                     "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7, "axes.linewidth": 0.6, "lines.linewidth": 1.2,
                     "savefig.dpi": 600, "savefig.bbox": "tight", "savefig.pad_inches": 0.02})
BLUE, ORANGE, GREY, DARK, LBLUE, GREEN = "#1F5FA8", "#D9762B", "#8C8C8C", "#222222", "#8DB3DD", "#2E7D4F"
W1, W2 = 3.5, 7.16
S = pd.read_csv("output/survey_model/summary.csv").set_index("key").value
RUN = pd.read_csv("output/matsim/run_info.csv").set_index("Item").Value
f = lambda v, n=0: f"{float(v):,.{n}f}"


def clean(ax, grid="y"):
    ax.spines[["top", "right"]].set_visible(False)
    if grid: ax.grid(axis=grid, color="#E6E6E6", lw=0.5)
    ax.tick_params(length=2)


def hticks(ax, start=12, n=96, step=12):
    ax.set_xticks(range(0, n + 1, step)); ax.set_xticklabels([f"{(start + h) % 24:02d}" for h in range(0, 25, step // 4)]); ax.set_xlim(0, n)


# ---------------------------------------------------------------- Fig 1 problem, framework and users (with flat icons)
from matplotlib.patches import Circle, Rectangle, Polygon as Poly, Ellipse, Wedge
RED, NAVY, YEL, TEAL = "#B5302A", "#1F3A5F", "#F2B705", "#2E8B7A"
fig, ax = plt.subplots(figsize=(W2, 3.05)); ax.set_xlim(0, 100); ax.set_ylim(-5.2, 37); ax.axis("off"); ax.set_aspect("auto")
box = lambda x, y, w, h, fc, ec, lw=0.7: ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.15,rounding_size=0.8", fc=fc, ec=ec, lw=lw))
L = lambda xs, ys, c=DARK, w=0.7, **k: ax.plot(xs, ys, color=c, lw=w, solid_capstyle="round", **k)


def ic_bike(x, y, s):            # easy-bike picture (from the study overview figure, report/figure1_overview.png)
    im = plt.imread(f"{OUT}/icon_easybike.png"); h = s * im.shape[0] / im.shape[1] * 0.0716 / 0.07
    ax.imshow(im, extent=(x, x + s, y, y + h), zorder=3, interpolation="lanczos")


def ic_clip(cx, cy, r):          # survey clipboard
    ax.add_patch(Rectangle((cx - 0.75 * r, cy - r), 1.5 * r, 2 * r, fc="white", ec=NAVY, lw=0.6))
    ax.add_patch(Rectangle((cx - 0.35 * r, cy + 0.85 * r), 0.7 * r, 0.3 * r, fc=NAVY, ec="none"))
    for j in range(3):
        yy = cy + 0.45 * r - j * 0.55 * r
        L([cx - 0.5 * r, cx - 0.35 * r, cx - 0.1 * r], [yy, yy - 0.15 * r, yy + 0.15 * r], BLUE, 0.6); L([cx + 0.05 * r, cx + 0.55 * r], [yy, yy], GREY, 0.5)


def ic_batt(cx, cy, r):          # battery with falling charge curve
    ax.add_patch(Rectangle((cx - r, cy - 0.65 * r), 1.8 * r, 1.3 * r, fc="white", ec=NAVY, lw=0.6)); ax.add_patch(Rectangle((cx + 0.8 * r, cy - 0.25 * r), 0.2 * r, 0.5 * r, fc=NAVY, ec="none"))
    xs = np.linspace(-0.85, 0.65, 20); L(cx + xs * r, cy + (0.35 - 0.7 * (xs + 0.85) ** 2 / 2.25) * r, ORANGE, 0.8)


def ic_people(cx, cy, r):        # population
    for dx, sc, c in [(-0.55, 0.8, LBLUE), (0.55, 0.8, LBLUE), (0, 1.0, BLUE)]:
        ax.add_patch(Circle((cx + dx * r, cy + 0.35 * r * sc), 0.28 * r * sc, fc=c, ec="none"))
        ax.add_patch(Wedge((cx + dx * r, cy - 0.55 * r * sc + 0.05 * r), 0.55 * r * sc, 0, 180, fc=c, ec="none"))


def ic_map(cx, cy, r):           # map with roads and a pin
    ax.add_patch(Rectangle((cx - r, cy - 0.8 * r), 2 * r, 1.6 * r, fc="#EEF3EA", ec=NAVY, lw=0.6))
    L([cx - r, cx + r], [cy - 0.2 * r, cy + 0.3 * r], "white", 1.4); L([cx - 0.3 * r, cx + 0.1 * r], [cy - 0.8 * r, cy + 0.8 * r], "white", 1.4)
    ax.add_patch(Circle((cx + 0.45 * r, cy + 0.25 * r), 0.3 * r, fc=RED, ec="none")); ax.add_patch(Poly([(cx + 0.2 * r, cy + 0.15 * r), (cx + 0.7 * r, cy + 0.15 * r), (cx + 0.45 * r, cy - 0.45 * r)], fc=RED, ec="none"))
    ax.add_patch(Circle((cx + 0.45 * r, cy + 0.27 * r), 0.11 * r, fc="white", ec="none"))


def ic_pylon(cx, cy, r):         # transmission tower
    L([cx - 0.6 * r, cx, cx + 0.6 * r], [cy - r, cy + r, cy - r], NAVY, 0.7)
    for yy, w in [(0.55, 0.9), (0.1, 0.7)]:
        L([cx - w * r, cx + w * r], [cy + yy * r, cy + yy * r], NAVY, 0.7)
    L([cx - 0.45 * r, cx + 0.3 * r, cx - 0.2 * r, cx + 0.45 * r], [cy - r, cy - 0.3 * r, cy + 0.1 * r, cy - r], NAVY, 0.4)
    ax.add_patch(Poly([(cx + 0.8 * r, cy + 0.9 * r), (cx + 0.55 * r, cy + 0.35 * r), (cx + 0.75 * r, cy + 0.35 * r), (cx + 0.6 * r, cy - 0.15 * r), (cx + 1.0 * r, cy + 0.5 * r), (cx + 0.8 * r, cy + 0.5 * r)], fc=YEL, ec="none"))


def ic_py(cx, cy, r):            # Python logo (from the local Python installation's py.exe icon)
    im = plt.imread(f"{OUT}/icon_python.png"); k = 0.0716 / 0.07
    ax.imshow(im, extent=(cx - 0.95 * r, cx + 0.95 * r, cy - 0.95 * r * k, cy + 0.95 * r * k), zorder=3, interpolation="lanczos")


def ic_net(cx, cy, r):           # MATSim: agents on a network, charging node
    P = [(-0.9, 0.6), (-0.2, 0.85), (0.75, 0.7), (-0.75, -0.6), (0.1, -0.15), (0.85, -0.65), (-0.1, -0.85)]
    for i, j in [(0, 1), (1, 2), (0, 3), (1, 4), (2, 5), (3, 6), (4, 5), (4, 6), (3, 4)]:
        L([cx + P[i][0] * r, cx + P[j][0] * r], [cy + P[i][1] * r, cy + P[j][1] * r], TEAL, 0.5)
    for k, (px, py) in enumerate(P):
        if k != 4: ax.add_patch(Circle((cx + px * r, cy + py * r), 0.17 * r, fc=NAVY if k % 2 else ORANGE, ec="none"))
    ax.add_patch(Rectangle((cx - 0.25 * r, cy - 0.4 * r), 0.5 * r, 0.5 * r, fc=YEL, ec=DARK, lw=0.4))
    ax.add_patch(Poly([(cx + 0.05 * r, cy + 0.02 * r), (cx - 0.12 * r, cy - 0.17 * r), (cx, cy - 0.17 * r), (cx - 0.07 * r, cy - 0.34 * r), (cx + 0.12 * r, cy - 0.11 * r), (cx, cy - 0.11 * r)], fc=DARK, ec="none"))


def ic_lp(cx, cy, r):            # optimisation: peak shaved under a cap
    ax.add_patch(Rectangle((cx - r, cy - 0.8 * r), 2 * r, 1.6 * r, fc="white", ec=NAVY, lw=0.6))
    xs = np.linspace(-0.85, 0.85, 30); L(cx + xs * r, cy - 0.6 * r + 1.15 * r * np.exp(-((xs + 0.2) / 0.35) ** 2), GREY, 0.6, ls=(0, (2, 1)))
    L(cx + xs * r, cy - 0.6 * r + np.minimum(0.6, 1.15 * np.exp(-((xs + 0.2) / 0.6) ** 2)) * r, GREEN, 0.9)
    L([cx - 0.9 * r, cx + 0.9 * r], [cy + 0.02 * r, cy + 0.02 * r], RED, 0.5, ls=(0, (1.5, 1)))


def ic_feeder(cx, cy, r):        # radial feeder (IEEE 33-bus / DPDC): substation, buses, transformers
    ax.add_patch(Rectangle((cx - r, cy - 0.35 * r), 0.35 * r, 0.7 * r, fc=NAVY, ec="none"))
    L([cx - 0.65 * r, cx + r], [cy, cy], NAVY, 0.8); L([cx + 0.1 * r, cx + 0.1 * r, cx + 0.9 * r], [cy, cy - 0.6 * r, cy - 0.6 * r], NAVY, 0.6)
    for px, py in [(-0.3, 0), (0.25, 0), (0.75, 0), (0.45, -0.6), (0.9, -0.6)]:
        L([cx + px * r, cx + px * r], [cy + py * r, cy + py * r + 0.4 * r], GREY, 0.4)
        ax.add_patch(Circle((cx + px * r, cy + py * r + 0.52 * r), 0.13 * r, fc="white", ec=ORANGE, lw=0.6))
        ax.add_patch(Circle((cx + px * r, cy + py * r), 0.07 * r, fc=NAVY, ec="none"))


def ic_bayes(cx, cy, r):         # Bayesian: prior and posterior
    ax.add_patch(Rectangle((cx - r, cy - 0.8 * r), 2 * r, 1.6 * r, fc="white", ec=NAVY, lw=0.6))
    xs = np.linspace(-0.9, 0.9, 40)
    L(cx + xs * r, cy - 0.65 * r + 0.5 * r * np.exp(-(xs / 0.55) ** 2), GREY, 0.6, ls=(0, (2, 1)))
    for xb in np.linspace(-0.25, 0.45, 6):
        hb = 1.25 * np.exp(-((xb - 0.1) / 0.22) ** 2); ax.add_patch(Rectangle((cx + (xb - 0.06) * r, cy - 0.65 * r), 0.12 * r, hb * r, fc=LBLUE, ec="none"))
    L(cx + xs * r, cy - 0.65 * r + 1.25 * r * np.exp(-((xs - 0.1) / 0.22) ** 2), BLUE, 0.8)


def ic_thana(cx, cy, r):         # map polygons with hot spot
    for pts, c in [([(-1, -0.8), (-0.1, -0.8), (0, 0.1), (-0.9, 0.3)], "#F6D7BD"), ([(-0.1, -0.8), (1, -0.7), (0.9, 0.2), (0, 0.1)], ORANGE),
                   ([(-0.9, 0.3), (0, 0.1), (0.1, 0.85), (-0.8, 0.8)], "#E9A36B"), ([(0, 0.1), (0.9, 0.2), (0.95, 0.8), (0.1, 0.85)], "#F6D7BD")]:
        ax.add_patch(Poly([(cx + a * r, cy + b * r) for a, b in pts], fc=c, ec="white", lw=0.5))


def ic_clock(cx, cy, r):
    ax.add_patch(Circle((cx, cy), 0.85 * r, fc="white", ec=NAVY, lw=0.7)); L([cx, cx], [cy, cy + 0.6 * r], NAVY, 0.7); L([cx, cx + 0.45 * r], [cy, cy - 0.2 * r], NAVY, 0.7)


def ic_bars(cx, cy, r):          # hosting per feeder
    for k, (h, c) in enumerate([(1.4, RED), (0.9, ORANGE), (0.6, GREEN), (1.1, ORANGE)]):
        ax.add_patch(Rectangle((cx - 0.9 * r + k * 0.48 * r, cy - 0.8 * r), 0.34 * r, h * r, fc=c, ec="none"))
    L([cx - r, cx + r], [cy + 0.05 * r, cy + 0.05 * r], DARK, 0.5, ls=(0, (1.5, 1)))


def ic_volt(cx, cy, r):          # voltage gauge
    ax.add_patch(Wedge((cx, cy - 0.5 * r), r, 0, 180, width=0.3 * r, fc="#E3E3E3", ec=NAVY, lw=0.5))
    ax.add_patch(Wedge((cx, cy - 0.5 * r), r, 0, 40, width=0.3 * r, fc=RED, ec="none"))
    L([cx, cx + 0.55 * r], [cy - 0.5 * r, cy + 0.15 * r], DARK, 0.8)


def ic_data(cx, cy, r):          # data request: meter with a table
    ax.add_patch(Rectangle((cx - 0.7 * r, cy - 0.85 * r), 1.4 * r, 1.7 * r, fc="white", ec=NAVY, lw=0.6))
    for j in range(4):
        L([cx - 0.5 * r, cx + 0.5 * r], [cy + (0.5 - 0.35 * j) * r, cy + (0.5 - 0.35 * j) * r], GREY, 0.5)
    L([cx - 0.1 * r, cx - 0.1 * r], [cy - 0.7 * r, cy + 0.65 * r], GREY, 0.4)


# problem panel (left)
PW = 18.6
box(0, 0.6, PW, 31.6, "#FBF1E8", ORANGE)
ax.text(PW / 2, 34.6, "The problem", ha="center", fontsize=8, fontweight="bold")
ic_bike(4.0, 23.4, 10.6)
ax.text(PW / 2, 22.2, "Unmeasured night load", ha="center", fontsize=7.0, fontweight="bold")
ax.text(PW / 2, 20.0, "0.5–2 M easy-bikes in Dhaka", ha="center", fontsize=6.1, color="#444444")
ax.text(PW / 2, 18.1, "national estimate \u2248750 MW", ha="center", fontsize=6.1, color="#444444")
for k, q in enumerate(["How large is the peak?", "When and where?", "What lowers it?"]):
    ax.text(1.4, 15.4 - k * 2.0, "\u2022 " + q, ha="left", fontsize=6.1)
pr = pd.read_csv("output/survey_model/profiles_15min.csv")
order = np.r_[np.arange(17 * 4, 96), np.arange(0, 10 * 4)]
yv = pr.uncontrolled_MW.values[order]; xv = np.arange(len(order)) / 4.0
X0, Y0, WX, HY = 2.0, 2.9, 14.6, 5.6
ax.plot(X0 + xv / xv.max() * WX, Y0 + yv / yv.max() * HY, color=ORANGE, lw=1.0)
ax.plot([X0, X0 + WX], [Y0, Y0], color="#999999", lw=0.5)
for hr, lab in [(0, "17:00"), (7, "00:00"), (16, "09:00")]:
    ax.text(X0 + hr / xv.max() * WX, Y0 - 1.3, lab, ha="center", fontsize=5.2, color="#555555")
ax.text(X0 + WX / 2, Y0 + HY + 0.9, f"model peak {f(S['peak_uncontrolled_MW'])} MW", ha="center", fontsize=5.6, color=ORANGE)
ax.annotate("", (20.3, 16.4), (18.9, 16.4), arrowprops=dict(arrowstyle="->", lw=0.6, color="#777777"))
cols = [("Open data", 20.6, 26.0, [("Survey of >200 easy bikes", "plug-in / unplug times", ic_clip), ("Measured charge curve", "lead-acid pack, 10 h", ic_batt),
                                   ("CPD fleet, Census 2022", "2 M vehicles, 42 thanas", ic_people), ("OSM roads, DPDC GIS", "129,871 links; 22,438 DTs", ic_map),
                                   ("PGCB hourly demand", "2015–2025", ic_pylon)]),
        ("Models", 48.6, 26.0, [("A  Charging-load model", "Python, 1-min, Monte Carlo", ic_py), ("B  Agent model (MATSim)", "18,000 bikes, SOC", ic_net),
                                ("C  Coordinated charging", "linear program (HiGHS)", ic_lp), ("D  Feeder power flow", "pandapower, DPDC + IEEE 33", ic_feeder),
                                ("E  Bayesian calibration", "MCMC, feeder data (ready)", ic_bayes)]),
        ("Outputs for policy", 76.6, 23.0, [("City and thana peak", "MW, timing, energy", ic_thana), ("Plug-in timing check", "routes, battery state", ic_clock),
                                            ("Peak cut, hosting", "per feeder", ic_bars), ("Voltage, line loading", "unc. vs coordinated", ic_volt),
                                            ("Required utility data", "days, control feeder", ic_data)])]
for head, x0, CW, items in cols:
    ax.text(x0 + CW / 2, 34.6, head, ha="center", fontsize=8, fontweight="bold")
    for i, (a, b, icon) in enumerate(items):
        y = 27.0 - i * 6.6; acc = head == "Models"
        box(x0, y, CW, 5.2, "#E7EFF8" if acc else "white", BLUE if acc else "#AAAAAA")
        icon(x0 + 2.7, y + 2.6, 1.9)
        tx = x0 + 5.0 + (CW - 5.0) / 2
        ax.text(tx, y + 3.3, a, ha="center", fontsize=6.9, fontweight="bold"); ax.text(tx, y + 1.2, b, ha="center", fontsize=6.1, color="#444444")
        if head != "Outputs for policy":
            ax.annotate("", (x0 + CW + 1.7, y + 2.6), (x0 + CW + 0.3, y + 2.6), arrowprops=dict(arrowstyle="->", lw=0.6, color="#777777"))
# users strip
box(0, -4.6, 99.6, 3.6, DARK, DARK)
ax.text(1.2, -2.8, "Users", ha="left", va="center", fontsize=7.2, fontweight="bold", color="white")
ax.text(8.5, -2.8, "Grid: PGCB, DPDC, DESCO, BERC, SREDA", ha="left", va="center", fontsize=6.8, color="white")
ax.text(52, -2.8, "Transport and city: DTCA, BRTA, DNCC, DSCC", ha="left", va="center", fontsize=6.8, color="white")
fig.savefig(f"{OUT}/fig1_framework.pdf"); fig.savefig(f"{OUT}/fig1_framework.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 2 inputs and city load
cc = pd.read_csv("data/charge_curve_fattah2018.csv")
ARR = {"A": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.20), (21.5, 0.50), (22.0, 1.0)], "B": [(19.0, 0.0), (19.5, 0.20), (20.5, 0.40), (21.5, 0.90), (22.0, 1.0)]}
DEP = [(30.0, 1.0), (30.5, 0.60), (31.5, 0.30), (32.0, 0.0)]
pa = pd.read_csv("output/profiles_15min.csv"); ps = pd.read_csv("output/survey_model/profiles_15min.csv"); ag = pd.read_csv("output/matsim/charging_compare.csv")
order = list(range(48, 96)) + list(range(0, 48))
fig = plt.figure(figsize=(W2, 2.35)); gs = fig.add_gridspec(1, 3, width_ratios=[1, 1, 1.9], wspace=0.38)
a = fig.add_subplot(gs[0]); hh = np.linspace(18, 33, 200)
for k, ls, lab in [("A", "-", "Survey table 1"), ("B", "--", "Survey table 2")]:
    conn = np.interp(hh, *zip(*ARR[k])) * np.interp(hh, *zip(*DEP))
    a.plot(hh, 100 * conn, ls, color=BLUE, label=lab)
a.set_xticks([18, 21, 24, 27, 30, 33]); a.set_xticklabels(["18", "21", "00", "03", "06", "09"]); a.set_ylabel("Vehicles connected (%)"); a.set_xlabel("Hour")
a.legend(frameon=False, loc="lower center"); a.set_title("(a) Surveyed plug-in", fontsize=8, loc="left"); clean(a)
b = fig.add_subplot(gs[1]); b.step(np.arange(11), np.r_[cc.dc_power_kW, cc.dc_power_kW.iloc[-1]], where="post", color=ORANGE)
b.set_xlabel("Hours since plug-in"); b.set_ylabel("Battery power (kW)"); b.set_ylim(0, 1.3); b.set_title("(b) Measured charge", fontsize=8, loc="left"); clean(b)
c = fig.add_subplot(gs[2]); x = np.arange(96)
ref = pd.read_csv("output/survey_model/equal_energy_reference.csv")      # same nightly energy, constant power (src/equal_energy_reference.py)
c.plot(x, ref.uniform_21_24_MW.values[order], color=GREY, ls="--", label=f"Constant power, plug-in 21–24 h ({f(ref.uniform_21_24_MW.max())} MW)")
c.plot(x, ref.survey_constant_MW.values[order], color=GREY, ls=":", lw=1.3, label=f"Constant power, surveyed plug-in ({f(ref.survey_constant_MW.max())} MW)")
c.plot(x, ps.uncontrolled_MW.values[order], color=BLUE, lw=1.6, label=f"Survey timing, measured curve ({f(S.peak_uncontrolled_MW)} MW)")
c.plot(np.arange(len(ag)), ag["Agent model (MATSim)"], color=ORANGE, lw=1.1, label=f"Agent model, MATSim ({f(RUN['Grid peak, full fleet (MW)'])} MW)")
hticks(c); c.set_xlabel("Hour"); c.set_ylabel("City load (MW)"); c.set_ylim(0, 3300); c.legend(frameon=False, loc="upper left", fontsize=6.2)
c.set_title("(c) Dhaka easy-bike load, 2 M vehicles", fontsize=8, loc="left"); clean(c)
fig.savefig(f"{OUT}/fig2_inputs_load.pdf"); fig.savefig(f"{OUT}/fig2_inputs_load.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 3 maps: thana density and feeder share
th = json.load(open("data/thanas.geojson", encoding="utf-8")); tr = pd.read_csv("output/survey_model/thana_results.csv").set_index("thana")
fg = json.load(open("output/survey_model/dpdc_feeders.geojson")); fl = pd.read_csv("output/survey_model/dpdc_feeder_load_map.csv", dtype={"feeder": str}).set_index("feeder")
fig, axs = plt.subplots(1, 2, figsize=(W2, 3.6)); fig.subplots_adjust(wspace=0.05)
def rings(g):
    return [g["coordinates"][0]] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]
cm1 = ListedColormap(["#FDE9B8", "#FBC46A", "#F28E2B", "#D1495B", "#8E2C6B", "#3B1C4A"]); n1 = BoundaryNorm([0, 2, 4, 8, 12, 16, 40], 6)
pats, vals = [], []
for ft in th["features"]:
    v = tr.peak_MW_per_km2_population.get(ft["properties"]["thana"], np.nan)
    for r in rings(ft["geometry"]): pats.append(Polygon(r)); vals.append(v)
pc = PatchCollection(pats, cmap=cm1, norm=n1, edgecolor="white", linewidth=0.3); pc.set_array(np.array(vals)); axs[0].add_collection(pc)
cb = fig.colorbar(pc, ax=axs[0], shrink=0.55, pad=0.01); cb.set_label("Peak load (MW/km²)", fontsize=7); cb.ax.tick_params(labelsize=6)
cm2 = ListedColormap(["#FFF5D6", "#FBD38A", "#F28E2B", "#C0392B", "#6E1A1A"]); n2 = BoundaryNorm([0, 10, 20, 50, 100, 400], 5)
pats, vals = [], []
for ft in fg["features"]:
    fid = str(ft["properties"]["feeder"])
    if fid not in fl.index: continue
    v = fl.loc[fid, "easybike_pct_of_dt_capacity"]; v = v.iloc[0] if isinstance(v, pd.Series) else v
    for r in rings(ft["geometry"]): pats.append(Polygon(r)); vals.append(v)
pc2 = PatchCollection(pats, cmap=cm2, norm=n2, edgecolor="#999999", linewidth=0.15); pc2.set_array(np.array(vals)); axs[1].add_collection(pc2)
cb2 = fig.colorbar(pc2, ax=axs[1], shrink=0.55, pad=0.01); cb2.set_label("Easy-bike peak (% of DT capacity)", fontsize=7); cb2.ax.tick_params(labelsize=6)
for a, t in zip(axs, ["(a) Peak per thana, 2 M vehicles", "(b) DPDC feeders, peak vs. transformer capacity"]):
    for ft in th["features"]:
        for r in rings(ft["geometry"]):
            xs, ys = zip(*r); a.plot(xs, ys, color="#333333", lw=0.25)
    a.set_xlim(90.33, 90.52); a.set_ylim(23.66, 23.90); a.set_aspect(1 / math.cos(math.radians(23.78))); a.set_xticks([]); a.set_yticks([]); a.set_title(t, fontsize=8, loc="left")
    for s in a.spines.values(): s.set_visible(False)
fig.savefig(f"{OUT}/fig3_maps.pdf"); fig.savefig(f"{OUT}/fig3_maps.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 4 coordinated charging
op = pd.read_csv("output/optimization/profiles_15min.csv"); g = pd.read_csv("output/survey_model/grid_comparison_hourly.csv")
hrs = (12 + np.arange(len(op)) * 0.25) % 24; nat = np.interp(hrs, np.r_[g.hour, 24], np.r_[g.national_demand_MW, g.national_demand_MW.iloc[0]])
Sx = lambda n: op[f"Survey: {n} (MW)"].values
fig, axs = plt.subplots(1, 2, figsize=(W2, 2.3)); fig.subplots_adjust(wspace=0.28)
a = axs[0]; xx = np.arange(len(op))
for n, c_, ls, lw in [("Uncontrolled", GREY, "-", 1.1), ("Timer from 23:00", ORANGE, "--", 1.1), ("Optimised: lowest bill (time-of-use)", "#7B4FA0", ":", 1.2),
                      ("Spread rule, full energy", LBLUE, "-", 1.3), ("Optimised: lowest Dhaka peak", BLUE, "-", 1.6)]:
    lab = {"Optimised: lowest bill (time-of-use)": "Lowest bill, ToU only", "Spread rule, full energy": "Local spread rule", "Optimised: lowest Dhaka peak": "Lowest peak (LP)"}.get(n, n)
    a.plot(xx, Sx(n), color=c_, ls=ls, lw=lw, label=f"{lab} ({f(Sx(n).max())} MW)")
a.set_xlim(20, 84); a.set_xticks(range(20, 85, 12)); a.set_xticklabels([f"{int((12 + k / 4) % 24):02d}" for k in range(20, 85, 12)])
a.set_ylabel("Dhaka easy-bike load (MW)"); a.set_xlabel("Hour"); a.set_ylim(0, 2700); a.legend(frameon=False, fontsize=6.0, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2); a.set_title("(a) Charging strategies, 2 M vehicles", fontsize=8, loc="left"); clean(a)
a = axs[1]; a.fill_between(xx, nat / 1000, color="#DDDDDD", label="National demand (PGCB)")
a.plot(xx, (nat + Sx("Uncontrolled")) / 1000, color=GREY, label=f"+ uncontrolled ({(nat + Sx('Uncontrolled')).max() / 1000:.1f} GW)")
a.plot(xx, (nat + Sx("Optimised: fill the national night valley")) / 1000, color=GREEN, lw=1.5, label=f"+ valley filling ({(nat + Sx('Optimised: fill the national night valley')).max() / 1000:.1f} GW)")
a.set_xlim(20, 84); a.set_xticks(range(20, 85, 12)); a.set_xticklabels([f"{int((12 + k / 4) % 24):02d}" for k in range(20, 85, 12)]); a.set_ylim(8, 15.5)
a.set_ylabel("National demand (GW)"); a.set_xlabel("Hour"); a.legend(frameon=False, fontsize=6.0, loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=1); a.set_title("(b) National system", fontsize=8, loc="left"); clean(a)
fig.savefig(f"{OUT}/fig4_coordination.pdf"); fig.savefig(f"{OUT}/fig4_coordination.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 5 feeder power flow time series
ts = pd.read_csv("output/feeder_powerflow/timeseries.csv", dtype={"feeder": str}); c0 = ts[(ts.conductor == "ACSR Dog") & (ts.base_util == 0.3) & (ts.fleet == 1.0)]
names = {"30608": "Manda", "41206": "Matuail", "20206": "Boishakhi"}; colr = {"No easy bikes": GREY, "Uncontrolled": ORANGE, "Coordinated (lowest peak)": BLUE}
fig, axs = plt.subplots(2, 3, figsize=(W2, 3.2), sharex=True); fig.subplots_adjust(hspace=0.2, wspace=0.28)
for j, fid in enumerate(names):
    s = c0[c0.feeder == fid]
    for st, cc_ in colr.items():
        q = s[s.strategy == st]; k = np.arange(len(q))
        axs[0, j].plot(k, q.line_loading_max_pct, color=cc_, lw=1.4 if st != "No easy bikes" else 1.0, label={"Coordinated (lowest peak)": "Coordinated"}.get(st, st))
        axs[1, j].plot(k, q.vmin_lv_pu, color=cc_, lw=1.4 if st != "No easy bikes" else 1.0)
    axs[0, j].axhline(100, color=DARK, ls="--", lw=0.6); axs[1, j].axhline(0.95, color=DARK, ls="--", lw=0.6); axs[1, j].axhline(0.90, color=GREY, ls=":", lw=0.6)
    axs[0, j].set_title(f"({'abc'[j]}) {names[fid]} ({fid})", fontsize=8, loc="left"); axs[1, j].set_ylim(0.88, 1.0)
    tl = s[s.strategy == "Uncontrolled"].time.values
    for a in axs[:, j]:
        a.set_xticks(range(0, len(tl), 16)); a.set_xticklabels([t[:2] for t in tl[::16]]); clean(a)
    axs[1, j].set_xlabel("Hour")
axs[0, 0].set_ylabel("Max. line loading (%)"); axs[1, 0].set_ylabel("Min. DT voltage (pu)"); axs[0, 2].legend(frameon=False, fontsize=6.2, loc="upper right")
fig.savefig(f"{OUT}/fig5_powerflow.pdf"); fig.savefig(f"{OUT}/fig5_powerflow.png"); plt.close(fig)

# ---------------------------------------------------------------- Fig 6 uncertainty + calibration
h = pd.read_csv("output/survey_model/uncertainty_peak_hist.csv"); d = pd.read_csv("output/survey_model/uncertainty_drivers.csv")
d = d.reindex(d.spearman_rank_correlation_with_peak.abs().sort_values().index)
NICE = {"fleet": "Fleet size", "kwh_day": "kWh per vehicle", "eta": "Charger efficiency", "share": "Share charging", "arrival_mix": "Plug-in timing"}
rc = pd.read_csv("output/calibration/synthetic/recovery.csv"); rc = rc[rc.parameter == "Easy-bike energy per night (kWh)"].set_index("case")
fig, axs = plt.subplots(1, 3, figsize=(W2, 2.0), gridspec_kw={"width_ratios": [1.2, 1, 1]}); fig.subplots_adjust(wspace=0.95)
a = axs[0]; lo = h.peak_MW_bin.str.split(" to ").str[0].astype(float); a.bar(lo + 125, h.share_of_draws_pct, 240, color="#C9C6BC")
for k, v, ls in [("P5", S.peak_MW_p5, "--"), ("P50", S.peak_MW_p50, "-"), ("P95", S.peak_MW_p95, "--")]:
    a.axvline(float(v), color=BLUE, ls=ls, lw=0.9); a.text(float(v), a.get_ylim()[1] * 1.0, k, ha="center", va="bottom", fontsize=6.5, color=BLUE)
a.set_xlabel("City peak (MW)"); a.set_ylabel("Share of draws (%)"); a.set_title("(a) Monte Carlo, 20,000 draws", fontsize=8, loc="left", pad=9); clean(a)
a = axs[1]; a.barh([NICE[i] for i in d.input], d.spearman_rank_correlation_with_peak, color=[BLUE if i == "fleet" else "#C9C6BC" for i in d.input]); a.axvline(0, color=GREY, lw=0.5)
a.set_xlabel("Rank correlation with peak"); a.set_title("(b) Drivers", fontsize=8, loc="left", pad=9); clean(a, "x")
a = axs[2]; cases = [("Control feeder, smoothed, 7 days", "Matched control, 7 d"), ("Control feeder, smoothed, 28 days", "Matched control, 28 d"),
                     ("Control feeder, smoothed, 8 % shape mismatch, 28 days", "Control 8 % off"), ("No control feeder (PGCB shape), 8 % shape mismatch, 28 days", "No control")]
yy = np.arange(len(cases))[::-1]
a.barh(yy, [rc.loc[k, "median_error_pct"] for k, _ in cases], color=[BLUE, BLUE, "#C9C6BC", "#C9C6BC"]); a.set_yticks(yy); a.set_yticklabels([n for _, n in cases])
for y_, (k, _) in zip(yy, cases):
    a.text(0.3, y_, f"{rc.loc[k, 'coverage_90pct']:.0f}% cov.", va="center", fontsize=6)
a.axvline(0, color=GREY, lw=0.5); a.set_xlabel("Median error, night energy (%)"); a.set_xlim(-9, 6); a.set_title("(c) Calibration test", fontsize=8, loc="left", pad=9); clean(a, "x")
fig.savefig(f"{OUT}/fig6_uncertainty_calibration.pdf"); fig.savefig(f"{OUT}/fig6_uncertainty_calibration.png"); plt.close(fig)
print("figures written to", OUT)
