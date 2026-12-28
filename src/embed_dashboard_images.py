"""Embed the images of the SimWrapper text panels into their markdown files, so the dashboards work without a second
file server on port 8001 and can be shared (GitHub Pages, Zenodo, any computer).

Templates keep the original links (http://localhost:8001/<path relative to output/>) in output/dash/md_templates/.
Each run rebuilds the markdown next to the dashboards with the images as base64 data URIs.
Run after any figure is regenerated:  python src/embed_dashboard_images.py
"""
import base64, glob, os, re, shutil

B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(B, "output"); TPL = os.path.join(OUT, "dash", "md_templates")
FILES = ["dash/md_calibration_fig.md", "dash/md_feeders.md", "dash/md_feeder_pf_fig.md", "dash/md_figures.md",
         "dash/md_overview.md", "dash/md_testfeeder.md", "survey_model/figures.md"]
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}
os.makedirs(TPL, exist_ok=True)
pat = re.compile(r"\((?:http://localhost:\d+/)([^)\s]+\.(?:png|jpe?g|svg))\)", re.I)

for rel in FILES:
    tpl = os.path.join(TPL, rel.replace("/", "__"))
    if not os.path.exists(tpl):                      # first run: keep the original as the template
        shutil.copy(os.path.join(OUT, rel), tpl)
    text = open(tpl, encoding="utf-8").read()
    def data_uri(m):
        p = os.path.join(OUT, m.group(1))
        b64 = base64.b64encode(open(p, "rb").read()).decode()
        return f"(data:{MIME[os.path.splitext(p)[1].lower()]};base64,{b64})"
    new, n = pat.subn(data_uri, text)
    open(os.path.join(OUT, rel), "w", encoding="utf-8").write(new)
    print(f"{rel}: {n} image(s) embedded, {len(new) / 1e6:.1f} MB")
