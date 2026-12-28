"""Download the DPDC public GIS layers used by the feeder screening and power flow into raw/dpdc_gis/.

The layers are published by DPDC on ArcGIS Online (owner "ashadalif"). They are not stored in this repository
because the data remain DPDC's property. About 180 MB; takes a few minutes.
The paper used the snapshot downloaded on 25 Dec 2026; the live layers may have changed since.

Usage (from the repository root):  python src/download_dpdc_gis.py
"""
import json
import os
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "raw", "dpdc_gis")
BASE = "https://services9.arcgis.com/JrBT6JVVu83wFjjB/arcgis/rest/services/"
LAYERS = {
    "distribution_transformers": "DistributionTransformer_Alif_gdb",
    "feeder_polygons": "DPDC_FeederPoly_Algorithm_Final_gdb",
    "feeder_poles": "FeederWisePole_Local_Table",
    "feeder_cable_length": "DPDC_FeederWiseCableLength_AGOL",
    "feeder_summary": "FeederWiseData",
}


def get(url):
    return json.load(urllib.request.urlopen(url, timeout=180))


os.makedirs(OUT, exist_ok=True)
for name, service in LAYERS.items():
    url = BASE + service + "/FeatureServer/0"
    meta = get(url + "?f=json")
    step = meta.get("maxRecordCount", 1000)
    geo = meta.get("geometryType") is not None
    features, offset = [], 0
    while True:
        q = {"where": "1=1", "outFields": "*", "resultOffset": offset, "resultRecordCount": step,
             "f": "geojson" if geo else "json", "outSR": 4326}
        d = get(url + "/query?" + urllib.parse.urlencode(q))
        f = d.get("features", [])
        features += f
        offset += len(f)
        more = d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")
        if not f or (len(f) < step and not more):
            break
    out = {"type": "FeatureCollection", "features": features} if geo else {"fields": meta.get("fields"), "features": features}
    fn = os.path.join(OUT, name + (".geojson" if geo else ".json"))
    json.dump(out, open(fn, "w"))
    json.dump(meta, open(os.path.join(OUT, name + "_metadata.json"), "w"))
    print(f"{name}: {len(features)} records -> {os.path.relpath(fn, ROOT)}")
