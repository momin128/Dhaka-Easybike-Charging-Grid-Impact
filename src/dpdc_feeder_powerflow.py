"""24-hour power flow on rebuilt DPDC 11 kV feeders with easy-bike charging (pandapower).

Three feeders from the DPDC public GIS with complete data (every distribution transformer, DT, hangs from a GIS pole of
the same feeder; at least 3 poles per DT), one each with high, medium and low easy-bike load in the screening
(output/optimization/feeder_hosting.csv):
    30608 Manda (Sabujbagh), 41206 Matuail (Jatrabari, Kadamtali), 20206 Boishakhi (Dhanmondi, Hazaribagh, Mohammadpur)

What is real (DPDC GIS, raw/dpdc_gis/): DT kVA, %Z, copper and no-load losses, the pole each DT hangs from, pole and DT
positions. What is rebuilt: line connectivity, as the Euclidean minimum spanning tree over the feeder's poles (the public
layers carry no connectivity), rooted at the nearest OpenStreetMap substation and pruned to the paths that reach a DT pole.
Method after the feeder-level-impact repository (Sadman, MIT licence; code/feeder_reconstruct.py).

Assumptions (each varied in the sensitivity runs):
  11 kV conductor  ACSR Dog, R20 = 0.2733 ohm/km (BS 215-2), 285 A; X = 0.35 ohm/km (typical 11 kV overhead, ASSUMPTION);
                   sensitivity ACSR Wolf, R20 = 0.1828 ohm/km, 400 A (ASSUMPTION for the rating)
  R at 50 degC     R20 x (1 + 0.00403 x 30) (aluminium temperature coefficient)
  substation bus   11 kV held at 1.00 pu by the 33/11 kV on-load tap changer (ASSUMPTION, as in the repository)
  household load   each DT loaded to u x kVA at the national evening peak, u = 0.30, calibrated: the Jalkuri feeder
                   (14.1 MVA of DTs) imported 10,375,205 kWh in Jul-Oct 2023 (DPDC Executive Summary 2023, Table 33, via the
                   repository's params_v2.py) = 3.51 MW mean = 0.249 MW per MVA; with pf 0.9 and the mean of the PGCB shape
                   (0.902) this gives u = 0.307. Sensitivity u = 0.20 and 0.45. Shaped by the PGCB national hourly mean (output/survey_model/grid_comparison_hourly.csv),
                   power factor 0.9 (DPDC Executive Summary 2023, Table 2, via the repository)
  easy-bike load   each DT's share of the city's easy-bike peak (output/survey_model/dpdc_transformer_load.csv, by kVA
                   inside the thana) times the city profile of each charging strategy (output/optimization/profiles_15min.csv),
                   power factor 0.95 (ASSUMPTION)
  limits           voltage at the DT 0.415 kV side >= 0.95 pu and >= 0.90 pu; DT and line loading <= 100 % (common
                   planning limits, ASSUMPTION)
Writes output/feeder_powerflow/.
"""
import os, json, collections, math
import numpy as np, pandas as pd
import pandapower as pp
from scipy.spatial import Delaunay
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import minimum_spanning_tree, breadth_first_order, dijkstra

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda *p: os.path.join(ROOT, *p)
OUT = R("output", "feeder_powerflow"); os.makedirs(OUT, exist_ok=True)
FEEDERS = {"30608": "Manda", "41206": "Matuail", "20206": "Boishakhi"}
COND = {"ACSR Dog": (0.2733, 0.285), "ACSR Wolf": (0.1828, 0.400)}
X_OHM_KM = 0.35
R_EARTH = 6371008.8

# ---------------------------------------------------------------- data
dts_all = [f["properties"] | {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}
           for f in json.load(open(R("raw", "dpdc_gis", "distribution_transformers.geojson")))["features"] if f.get("geometry")]
poles_all = [f["attributes"] for f in json.load(open(R("raw", "dpdc_gis", "feeder_poles.json")))["features"]]
subs = []
for e in json.load(open(R("raw", "osm_power", "dhaka_power_substations_overpass.json")))["elements"]:
    lat = e.get("lat", e.get("center", {}).get("lat")); lon = e.get("lon", e.get("center", {}).get("lon"))
    if lat: subs.append((e.get("tags", {}).get("name", str(e["id"])), lon, lat))
eb = pd.read_csv(R("output", "survey_model", "dpdc_transformer_load.csv"), dtype={"feeder": str})
city_peak_kW = float(pd.read_csv(R("output", "survey_model", "summary.csv")).set_index("key").value["peak_uncontrolled_MW"]) * 1000
prof = pd.read_csv(R("output", "optimization", "profiles_15min.csv"))
STRAT = {"No easy bikes": None, "Uncontrolled": "Survey: Uncontrolled (MW)", "Simple rule in each charger": "Survey: Spread rule, full energy (MW)",
         "Coordinated (lowest peak)": "Survey: Optimised: lowest Dhaka peak (MW)"}
hrs = (12 + np.arange(len(prof)) * 0.25) % 24
g = pd.read_csv(R("output", "survey_model", "grid_comparison_hourly.csv"))
nat = np.interp(hrs, np.r_[g.hour, 24], np.r_[g.national_demand_MW, g.national_demand_MW.iloc[0]])
base_shape = nat / nat.max()
T = np.arange(20, 84)                                         # 17:00 to 09:00 next day, 15-min steps


def project(lon, lat, lon0, lat0):
    return R_EARTH * math.cos(math.radians(lat0)) * np.radians(np.asarray(lon) - lon0), R_EARTH * np.radians(np.asarray(lat) - lat0)


def rebuild(fid, topology="mst"):
    """topology: 'mst' = minimum spanning tree over all poles (main case); alternatives for the sensitivity test:
    'spt' = shortest-path tree from the substation over the same pole graph (each pole fed by its shortest route, fewer shared trunks);
    'dt_mst' = minimum spanning tree over the substation and the DT poles only (straight spans between transformers)."""
    poles = {}
    for p in poles_all:
        if p["FeederID"] == fid and p["LocationCodeX"] and p["LocationCodeY"]:
            poles.setdefault(str(p["PoleID"]).strip(), (p["LocationCodeX"], p["LocationCodeY"]))
    dts = [a for a in dts_all if a["FeederID"] == fid and a.get("FromPole") and str(a["FromPole"]).strip() in poles]
    clon = np.mean([v[0] for v in poles.values()]); clat = np.mean([v[1] for v in poles.values()])
    sname, slon, slat = min(subs, key=lambda s: (s[1] - clon) ** 2 + ((s[2] - clat) * 1.0) ** 2)
    keys = list(poles)
    lon = np.array([slon] + [poles[k][0] for k in keys]); lat = np.array([slat] + [poles[k][1] for k in keys])
    x, y = project(lon, lat, slon, slat); xy = np.c_[x, y]
    _, first, inv = np.unique(np.round(xy, 0), axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    node_of_pole = {k: int(inv[i + 1]) for i, k in enumerate(keys)}; root = int(inv[0]); P = xy[first]
    if topology == "dt_mst":                                  # keep only the substation and the poles that carry a DT
        dt_set = sorted({node_of_pole[str(a["FromPole"]).strip()] for a in dts} | {root})
        remap = {n: i for i, n in enumerate(dt_set)}
        node_of_pole = {k: remap[v] for k, v in node_of_pole.items() if v in remap}; root = remap[root]; P = P[dt_set]
    tri = Delaunay(P); e = set()
    for s in tri.simplices:
        for i in range(3):
            a, b = sorted((s[i], s[(i + 1) % 3])); e.add((a, b))
    e = np.array(sorted(e)); w = np.hypot(*(P[e[:, 0]] - P[e[:, 1]]).T)
    G = coo_matrix((w, (e[:, 0], e[:, 1])), shape=(len(P), len(P))).tocsr()
    if topology == "spt":
        _, pr = dijkstra(G, directed=False, indices=root, return_predecessors=True)
        ch = [n for n in range(len(P)) if pr[n] >= 0]
        Tm = coo_matrix(([float(np.hypot(*(P[n] - P[pr[n]]))) for n in ch], (ch, [pr[n] for n in ch])), shape=G.shape).tocsr()
    else:
        Tm = minimum_spanning_tree(G)
    Tm = Tm + Tm.T
    order, pred = breadth_first_order(Tm, root, directed=False, return_predecessors=True)
    dt_nodes = collections.defaultdict(list)
    for a in dts:
        dt_nodes[node_of_pole[str(a["FromPole"]).strip()]].append(a)
    keep = {root}
    for n in dt_nodes:
        while n != root and n not in keep:
            keep.add(n); n = pred[n]
    children = collections.defaultdict(list)
    for n in keep:
        if n != root: children[pred[n]].append(n)
    is_bus = {n for n in keep if n == root or n in dt_nodes or len(children[n]) != 1}
    bus_id = {n: i for i, n in enumerate([m for m in order if m in is_bus])}
    lines = []
    for n in is_bus:
        if n == root: continue
        L, m = 0.0, n
        while True:
            p = pred[m]; L += float(np.hypot(*(P[m] - P[p]))); m = p
            if m in is_bus: break
        lines.append((bus_id[m], bus_id[n], L))
    xy_bus = {bus_id[n]: P[n] for n in is_bus}
    dtrows = [(bus_id[n], a) for n, L in dt_nodes.items() for a in L]
    return dict(fid=fid, sub=sname, root_lonlat=(slon, slat), lines=lines, dts=dtrows, xy=xy_bus, n_bus=len(bus_id),
                route_km=sum(l[2] for l in lines) / 1000, first_km=[l[2] for l in lines if l[0] == 0][0] / 1000 if any(l[0] == 0 for l in lines) else 0)


def build_net(fd, cond):
    r20, imax = COND[cond]
    net = pp.create_empty_network()
    mv = [pp.create_bus(net, vn_kv=11.0, name=f"mv{i}") for i in range(fd["n_bus"])]
    pp.create_ext_grid(net, mv[0], vm_pu=1.0)
    rT = r20 * (1 + 0.00403 * 30)
    for a, b, L in fd["lines"]:
        pp.create_line_from_parameters(net, mv[a], mv[b], length_km=max(L, 1) / 1000, r_ohm_per_km=rT, x_ohm_per_km=X_OHM_KM,
                                       c_nf_per_km=10.0, max_i_ka=imax)
    dt_meta = []
    for bus, a in fd["dts"]:
        kva = float(a["CapacityinKVA"] or 0)
        if kva <= 0: continue
        lv = pp.create_bus(net, vn_kv=0.415)
        cu = float(a.get("CopperLosses") or 0); nl = float(a.get("NoLoadLossesW") or 0)
        zk = float(str(a.get("Impedance") or 4).replace("%", "")) or 4.0
        vkr = min(max(cu / (kva * 10), 0.5), zk * 0.9)
        t = pp.create_transformer_from_parameters(net, mv[bus], lv, sn_mva=kva / 1000, vn_hv_kv=11.0, vn_lv_kv=0.415, vk_percent=zk,
                                                  vkr_percent=vkr, pfe_kw=nl / 1000, i0_percent=float(a.get("MagnetizingCurrent") or 1.6), shift_degree=150)
        lb = pp.create_load(net, lv, p_mw=0, q_mvar=0); le = pp.create_load(net, lv, p_mw=0, q_mvar=0)
        dt_meta.append(dict(trafo=t, lv=lv, load_base=lb, load_eb=le, kVA=kva, lon=a["lon"], lat=a["lat"]))
    return net, dt_meta


def eb_share(fid, meta):
    """Easy-bike peak (kW) per DT from the screening file, matched by position and kVA; scaled to the city peak."""
    e = eb[eb.feeder == fid].copy()
    out = []
    for m in meta:
        d = (e.lon - m["lon"]) ** 2 + (e.lat - m["lat"]) ** 2 + ((e.kva - m["kVA"]) / 1e4) ** 2
        out.append(float(e.loc[d.idxmin(), "eb_kW"]) if len(e) else 0.0)
    return np.array(out) / city_peak_kW                   # share of the city's uncontrolled peak


def run(fd, cond="ACSR Dog", u=0.30, fleet_scale=1.0, strategies=STRAT):
    net, meta = build_net(fd, cond)
    share = eb_share(fd["fid"], meta)
    kva = np.array([m["kVA"] for m in meta])
    res = []; ts = []
    tanb = math.tan(math.acos(0.9)); tane = math.tan(math.acos(0.95))
    for sname, col in strategies.items():
        city = prof[col].values if col else np.zeros(len(prof))       # MW, LP framework, uncontrolled peak 2,382 MW
        city = city * (city_peak_kW / 1000) / prof[STRAT["Uncontrolled"]].max()   # rescale to the survey-model peak
        vmin, dtmax, lnmax, loss = [], [], [], 0.0
        for k in T:
            pb = u * kva / 1000 * 0.9 * base_shape[k]                         # MW
            pe = share * city[k] * fleet_scale                                 # MW
            net.load.loc[[m["load_base"] for m in meta], "p_mw"] = pb; net.load.loc[[m["load_base"] for m in meta], "q_mvar"] = pb * tanb
            net.load.loc[[m["load_eb"] for m in meta], "p_mw"] = pe; net.load.loc[[m["load_eb"] for m in meta], "q_mvar"] = pe * tane
            pp.runpp(net, init="results" if k > T[0] else "auto", numba=False)
            vlv = net.res_bus.vm_pu.values[[m["lv"] for m in meta]]
            vmin.append(vlv.min()); dtmax.append(net.res_trafo.loading_percent.max()); lnmax.append(net.res_line.loading_percent.max())
            loss += (net.res_line.pl_mw.sum() + net.res_trafo.pl_mw.sum()) * 0.25
            ts.append(dict(feeder=fd["fid"], conductor=cond, base_util=u, fleet=fleet_scale, strategy=sname, time=f"{int(hrs[k]):02d}:{int(hrs[k] % 1 * 60):02d}",
                           vmin_lv_pu=round(vlv.min(), 4), dt_loading_max_pct=round(dtmax[-1], 1), line_loading_max_pct=round(lnmax[-1], 1),
                           dts_over_100pct=int((net.res_trafo.loading_percent > 100).sum()), eb_MW=round(pe.sum(), 3), base_MW=round(pb.sum(), 3)))
        tsd = pd.DataFrame(ts[-len(T):])
        res.append(dict(feeder=fd["fid"], name=FEEDERS[fd["fid"]], conductor=cond, base_util=u, fleet_M=2 * fleet_scale, strategy=sname,
                        vmin_lv_pu=round(min(vmin), 3), hours_below_095=tsd.vmin_lv_pu.lt(0.95).sum() * 0.25, hours_below_090=tsd.vmin_lv_pu.lt(0.90).sum() * 0.25,
                        dt_loading_max_pct=round(max(dtmax), 1), dts_over_100pct_max=int(tsd.dts_over_100pct.max()), line_loading_max_pct=round(max(lnmax), 1),
                        losses_MWh_17_09=round(loss, 2), eb_peak_MW=round(tsd.eb_MW.max(), 2), base_peak_MW=round(tsd.base_MW.max(), 2)))
    return res, ts


if __name__ == "__main__" and len(os.sys.argv) > 1 and os.sys.argv[1] == "topology":
    # topology sensitivity (reviewer request): same feeders, loads and strategies on two other rebuilt routes
    rows = []
    for fid in FEEDERS:
        for topo in ["mst", "spt", "dt_mst"]:
            fd = rebuild(fid, topo)
            r, _ = run(fd, "ACSR Dog", 0.30, 1.0, STRAT)
            for x in r:
                rows.append(x | dict(topology=topo, route_km=round(fd["route_km"], 2), buses=fd["n_bus"]))
            print(fid, topo, round(fd["route_km"], 1), [(x["strategy"], x["vmin_lv_pu"], x["line_loading_max_pct"]) for x in r], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "results_topology.csv"), index=False)
    os.sys.exit()

if __name__ == "__main__":
    allr, allts, info = [], [], []
    for fid in FEEDERS:
        fd = rebuild(fid)
        info.append(dict(feeder=fid, name=FEEDERS[fid], substation_osm=fd["sub"], buses=fd["n_bus"], lines=len(fd["lines"]), DTs=len(fd["dts"]),
                         kVA=sum(float(a["CapacityinKVA"] or 0) for _, a in fd["dts"]), route_km=round(fd["route_km"], 2), first_span_km=round(fd["first_km"], 2)))
        print(info[-1], flush=True)
        json.dump(dict(lines=fd["lines"], xy={k: v.tolist() for k, v in fd["xy"].items()}, dt_bus=[b for b, _ in fd["dts"]], root_lonlat=fd["root_lonlat"]),
                  open(os.path.join(OUT, f"network_{fid}.json"), "w"))
        cases = [("ACSR Dog", 0.30, 1.0, STRAT), ("ACSR Dog", 0.30, 0.5, STRAT),
                 ("ACSR Dog", 0.20, 1.0, {k: STRAT[k] for k in ["No easy bikes", "Uncontrolled", "Coordinated (lowest peak)"]}),
                 ("ACSR Dog", 0.45, 1.0, {k: STRAT[k] for k in ["No easy bikes", "Uncontrolled", "Coordinated (lowest peak)"]}),
                 ("ACSR Wolf", 0.30, 1.0, {k: STRAT[k] for k in ["No easy bikes", "Uncontrolled", "Coordinated (lowest peak)"]})]
        for cond, u, fs, st in cases:
            r, ts = run(fd, cond, u, fs, st); allr += r; allts += ts
            print(cond, u, fs, [(x["strategy"], x["vmin_lv_pu"], x["dt_loading_max_pct"], x["line_loading_max_pct"]) for x in r], flush=True)
    pd.DataFrame(info).to_csv(os.path.join(OUT, "feeders.csv"), index=False)
    pd.DataFrame(allr).to_csv(os.path.join(OUT, "results.csv"), index=False)
    pd.DataFrame(allts).to_csv(os.path.join(OUT, "timeseries.csv"), index=False)
