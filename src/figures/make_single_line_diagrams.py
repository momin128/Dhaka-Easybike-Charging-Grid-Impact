"""Single-line diagrams of the networks solved in pandapower, coloured by the night-peak power flow.

1) IEEE 33-bus test feeder (Baran & Wu 1989, pandapower case33bw), as in src/grid_impact_pandapower.py:
   base load = case33bw nominal load x national hourly shape (PGCB); easy bikes spread over the buses in proportion to the
   existing load (layout 'spread'); 1,000 vehicles (illustrative, above the 750 at which uncontrolled charging first drops a
   bus below 0.90 pu, output/survey_model/grid_impact/hosting_summary.csv); per-vehicle profiles of uncontrolled and
   coordinated charging from output/optimization/profiles_15min.csv; power factor 0.95.
2) The three rebuilt DPDC 11 kV feeders of src/dpdc_feeder_powerflow.py (same networks and inputs), 2 million fleet.
Each diagram is drawn at the 15-minute step with the lowest voltage, for uncontrolled and coordinated charging.
Writes output/feeder_powerflow/fig_sld_ieee33.png and fig_sld_dpdc.png.
"""
import os, sys, collections
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, LinearSegmentedColormap
from matplotlib.cm import ScalarMappable
import pandapower as pp, pandapower.networks as pn

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.chdir(ROOT)
import dpdc_feeder_powerflow as dfp                     # rebuild(), build_net(), eb_share(), profiles

OUT = os.path.join(ROOT, "output", "feeder_powerflow")
VCMAP = LinearSegmentedColormap.from_list("v", ["#7F1D1D", "#D9762B", "#F2C94C", "#BFD9EE", "#2F6FB5"])
VNORM = Normalize(0.88, 1.0)
LCMAP = LinearSegmentedColormap.from_list("l", ["#9AA0A8", "#9AA0A8", "#D9762B", "#7F1D1D"])
LNORM = Normalize(0, 250)
UNC, COORD = dfp.STRAT["Uncontrolled"], dfp.STRAT["Coordinated (lowest peak)"]
N_VEH_CITY = 1.8e6


def colorbars(fig, rect_v, rect_l):
    for rect, cmap, norm, lab in [(rect_v, VCMAP, VNORM, "Bus voltage (pu)"), (rect_l, LCMAP, LNORM, "Line loading (% of rating)")]:
        cax = fig.add_axes(rect); cb = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=cax, orientation="horizontal")
        cb.set_label(lab, fontsize=8); cb.ax.tick_params(labelsize=7)


def draw(ax, pos, edges, vm, load, dt_nodes=(), root=0, labels=False, ev_nodes=()):
    for (a, b), lp in zip(edges, load):
        (xa, ya), (xb, yb) = pos[a], pos[b]
        c = LCMAP(LNORM(lp)); w = 1.2 + 2.4 * min(lp, 250) / 250
        ax.plot([xa, xa, xb] if ya != yb else [xa, xb], [ya, yb, yb] if ya != yb else [ya, yb], color=c, lw=w, solid_capstyle="butt", zorder=1)
    for n, (x, y) in pos.items():
        if n == root:
            ax.plot([x, x], [y - 0.6, y + 0.6], color="#222222", lw=5, solid_capstyle="butt", zorder=3)
            ax.plot([x], [y], marker="s", ms=9, color="#D9762B", zorder=4)
            ax.text(x, y - 0.85, "substation", ha="center", va="top", fontsize=6.5, color="#333333")
            continue
        ax.plot([x, x], [y - 0.28, y + 0.28], color=VCMAP(VNORM(vm[n])), lw=4.2, solid_capstyle="butt", zorder=3)
        if n in dt_nodes:
            ax.plot([x], [y - 0.42], marker="o", ms=3.2, mfc="none", mec="#444444", mew=0.8, zorder=4)
            ax.plot([x], [y - 0.62], marker="o", ms=3.2, mfc="none", mec="#444444", mew=0.8, zorder=4)
        if n in ev_nodes:
            ax.annotate("", (x, y - 0.75), (x, y - 0.3), arrowprops=dict(arrowstyle="-|>", color="#2F6FB5", lw=0.9), zorder=4)
        if labels:
            ax.text(x, y + 0.42, str(n + 1), ha="center", fontsize=6.5, color="#333333")
    ax.set_aspect("auto"); ax.axis("off")


# ---------------------------------------------------------------- 1 IEEE 33-bus
net = pn.case33bw(); p0, q0 = net.load.p_mw.copy(), net.load.q_mvar.copy()
w = (p0 / p0.sum()).values; qf = np.tan(np.arccos(0.95)); N = 1000
prof = dfp.prof
per_veh = {k: prof[c].values * (dfp.city_peak_kW / 1000) / prof[UNC].max() * 1000 / N_VEH_CITY for k, c in [("u", UNC), ("c", COORD)]}   # kW per vehicle
lines = [(int(r.from_bus), int(r.to_bus)) for r in net.line.itertuples() if r.in_service]
pos = {}
for i in range(18): pos[i] = (i * 1.0, 0.0)
for k, b in enumerate(range(18, 22)): pos[b] = (1.6 + k, -2.0)
for k, b in enumerate(range(22, 25)): pos[b] = (2.6 + k, 2.0)
for k, b in enumerate(range(25, 33)): pos[b] = (6.0 + k, -4.0)
snap = {}
for key in ("u", "c"):
    best = None
    for t in dfp.T:
        ev = N * per_veh[key][t] / 1000
        net.load["p_mw"] = p0.values * dfp.base_shape[t] + ev * w; net.load["q_mvar"] = q0.values * dfp.base_shape[t] + ev * w * qf
        pp.runpp(net, numba=False, max_iteration=30)
        if best is None or net.res_bus.vm_pu.min() < best[0]:
            best = (net.res_bus.vm_pu.min(), t, net.res_bus.vm_pu.values.copy(), dict(zip(lines, net.res_line.loading_percent.values)), ev)
    snap[key] = best
fig, axs = plt.subplots(2, 1, figsize=(11, 7.2), dpi=170); fig.subplots_adjust(top=0.86, bottom=0.12, left=0.03, right=0.99, hspace=0.25)
fig.text(0.01, 0.975, "IEEE 33-bus test feeder with 1,000 charging easy bikes, at the hour of lowest voltage", fontsize=13, fontweight="bold", va="top")
fig.text(0.01, 0.935, "Bars = buses coloured by voltage; arrows = buses with easy-bike load (spread by existing load). Test feeder, not a Dhaka feeder.",
         fontsize=8.5, color="#555555", va="top")
for ax, key, title in [(axs[0], "u", "Uncontrolled charging"), (axs[1], "c", "Coordinated charging (lowest peak)")]:
    vmin, t, vm, ld, ev = snap[key]
    draw(ax, pos, lines, vm, [0 for e in lines], root=0, labels=True, ev_nodes=set(net.load.bus.values))
    ax.set_title(f"{title}: {dfp.hrs[t]:05.2f} h, easy bikes {ev:.2f} MW, lowest voltage {vmin:.3f} pu (bus {int(np.argmin(vm)) + 1})".replace(".", ":", 1) if False else
                 f"{title}: {int(dfp.hrs[t]):02d}:{int(dfp.hrs[t] % 1 * 60):02d}, easy bikes {ev:.2f} MW, lowest voltage {vmin:.3f} pu (bus {int(np.argmin(vm)) + 1})", loc="left", fontsize=10)
    ax.set_xlim(-1.4, 18); ax.set_ylim(-5, 3)
cax = fig.add_axes([0.70, 0.06, 0.25, 0.018]); cb = fig.colorbar(ScalarMappable(norm=VNORM, cmap=VCMAP), cax=cax, orientation="horizontal")
cb.set_label("Bus voltage (pu)", fontsize=8); cb.ax.tick_params(labelsize=7)
fig.savefig(os.path.join(OUT, "fig_sld_ieee33.png")); plt.close(fig)
print("ieee33", {k: (round(v[0], 3), int(dfp.hrs[v[1]])) for k, v in snap.items()})


# ---------------------------------------------------------------- 2 DPDC feeders
def tree_layout(fd):
    """x = electrical distance from the substation (km along the rebuilt route); y = leaf order (no crossings)."""
    ch = collections.defaultdict(list); L = {}
    for a, b, l in fd["lines"]:
        ch[a].append(b); L[b] = l / 1000
    x = {0: 0.0}; y = {}; nxt = [0]
    def leafcount(n):
        return 1 if not ch[n] else sum(leafcount(c) for c in ch[n])
    def place(n):
        kids = sorted(ch[n], key=leafcount, reverse=True)
        if not kids:
            y[n] = nxt[0]; nxt[0] += 1; return
        for c in kids:
            x[c] = x[n] + L[c]; place(c)
        y[n] = y[kids[0]]
    place(0)
    return {n: (x[n], -y[n]) for n in x}


fig, axs = plt.subplots(3, 2, figsize=(12, 13.5), dpi=170); fig.subplots_adjust(top=0.92, bottom=0.08, left=0.03, right=0.99, hspace=0.22, wspace=0.06)
fig.text(0.01, 0.985, "Rebuilt DPDC 11 kV feeders at the step of lowest voltage, 2 million fleet", fontsize=13, fontweight="bold", va="top")
fig.text(0.01, 0.97, "x = distance from the substation along the rebuilt route (km); bars = buses coloured by voltage at the 0.4 kV side of the transformers; "
         "lines coloured and sized by loading; circle pairs = distribution transformers. Household load 30 % of rating, ACSR Dog.", fontsize=8.5, color="#555555", va="top", wrap=True)
summ = []
for i, fid in enumerate(dfp.FEEDERS):
    fd = dfp.rebuild(fid); net, meta = dfp.build_net(fd, "ACSR Dog"); share = dfp.eb_share(fid, meta)
    kva = np.array([m["kVA"] for m in meta]); tb, te = np.tan(np.arccos(0.9)), np.tan(np.arccos(0.95))
    pos = tree_layout(fd); edges = [(a, b) for a, b, _ in fd["lines"]]
    dt_bus_of = collections.defaultdict(list)
    for (b, _), m in zip([x for x in fd["dts"] if float(x[1]["CapacityinKVA"] or 0) > 0], meta):
        dt_bus_of[b].append(m["lv"])
    for j, (key, col, title) in enumerate([("u", UNC, "Uncontrolled"), ("c", COORD, "Coordinated (lowest peak)")]):
        city = dfp.prof[col].values * (dfp.city_peak_kW / 1000) / dfp.prof[UNC].max()
        best = None
        for t in dfp.T:
            pb = 0.30 * kva / 1000 * 0.9 * dfp.base_shape[t]; pe = share * city[t]
            net.load.loc[[m["load_base"] for m in meta], "p_mw"] = pb; net.load.loc[[m["load_base"] for m in meta], "q_mvar"] = pb * tb
            net.load.loc[[m["load_eb"] for m in meta], "p_mw"] = pe; net.load.loc[[m["load_eb"] for m in meta], "q_mvar"] = pe * te
            pp.runpp(net, numba=False)
            v = net.res_bus.vm_pu.values
            vmin = min(v[m["lv"]] for m in meta)
            if best is None or vmin < best[0]:
                vm = {b: (min(v[x] for x in dt_bus_of[b]) if b in dt_bus_of else v[b]) for b in pos}
                best = (vmin, t, vm, net.res_line.loading_percent.values.copy())
        vmin, t, vm, ld = best
        ax = axs[i, j]
        draw(ax, pos, edges, vm, ld, dt_nodes=set(dt_bus_of), root=0)
        ax.set_title(f"{dfp.FEEDERS[fid]} ({fid}), {title}: {int(dfp.hrs[t]):02d}:{int(dfp.hrs[t] % 1 * 60):02d}, lowest {vmin:.3f} pu, main line {ld.max():.0f}%",
                     loc="left", fontsize=9.5)
        xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
        ax.set_xlim(-0.12 * max(xs), max(xs) * 1.03); ax.set_ylim(min(ys) - 1.5, max(ys) + 1.0)
        ax.set_xlabel("km from substation", fontsize=7.5)
        ax.axis("on"); ax.set_yticks([]); ax.spines[["top", "right", "left"]].set_visible(False); ax.tick_params(labelsize=7)
        summ.append(dict(feeder=fid, charging=title, time=f"{int(dfp.hrs[t]):02d}:{int(dfp.hrs[t] % 1 * 60):02d}", vmin=round(vmin, 3), main_line_pct=round(ld.max(), 1)))
colorbars(fig, [0.50, 0.03, 0.2, 0.01], [0.76, 0.03, 0.2, 0.01])
fig.savefig(os.path.join(OUT, "fig_sld_dpdc.png")); plt.close(fig)
print(pd.DataFrame(summ).to_string(index=False))
