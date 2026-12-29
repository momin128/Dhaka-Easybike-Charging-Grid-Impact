<div align="center">

# Charging Behaviour and Grid Impacts of Electric Three-Wheelers in Dhaka: Peak Demand, Coordination, and Feeder Constraints

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/momin128/Dhaka-Easybike-Charging-Grid-Impact/blob/main/notebooks/dhaka_easybike_colab.ipynb)
[![Code: MIT](https://img.shields.io/badge/Code-MIT-blue.svg)](LICENSE)
[![Data: CC BY 4.0](https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg)](LICENSE-DATA)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)
![MATSim 2026.0](https://img.shields.io/badge/MATSim-2026.0-1f6feb.svg)
![SimWrapper](https://img.shields.io/badge/Dashboards-SimWrapper-2ea44f.svg)

**Mohammad Mominur Rahman¹** and co-authors

<sub>¹ Department of Urban Planning and Environment, KTH Royal Institute of Technology, Stockholm, Sweden</sub>

*Manuscript for IEEE Transactions on Transportation Electrification. Data, code, results and interactive dashboards of the paper.*

---

</div>

## Summary

About 2 million battery three-wheelers, called **easy-bikes**, run in Dhaka. Almost all have lead-acid packs that are
charged overnight in small garages. Their charging load is usually estimated as daily energy divided by charging hours.
This repository holds the data and code of an open-data study that replaces that shortcut with charging behaviour and
a measured charge curve, and follows the load down to the city's 11 kV feeders:

1. **City load model.** Surveyed plug-in times (Awal et al. 2019) and a measured lead-acid charge curve (Fattah 2018),
   with 20,000 Monte Carlo draws. For the same energy, the energy-based shortcut misses a quarter to a third of the night
   peak: 2 million easy-bikes draw **2,282 MW**, not 1,525–1,781 MW.
2. **Agent model (MATSim).** 18,000 simulated easy-bikes (1 % sample) drive on the OpenStreetMap road network of Dhaka and
   charge with the same curve when they get home. Peak 2,254 MW, against 2,282 MW in the city model.
3. **Coordinated charging.** A linear program that respects the charge taper and each vehicle's departure cuts the peak by
   **32 %**. A simple rule inside each charger, with no communication, gets **71 %** of that cut. A 23:00 timer or a
   time-of-use tariff alone creates a rebound peak.
4. **Feeders.** The city peak is spread over 18,741 DPDC distribution transformers (651 feeders). Power flow on three
   11 kV feeders rebuilt from DPDC's public GIS shows that the **main line, not voltage, binds first**: 174–254 % of its
   rating uncontrolled, 147–190 % with coordination.
5. **Calibration.** A Bayesian method that estimates the fleet's night energy from one week of feeder data, tested on
   synthetic feeders (median error 2–4 %).

<p align="center"><img src="figures/fig1_framework_word.png" width="90%" alt="Problem, modelling framework and users"></p>
<p align="center"><sub>Fig. 1. Problem, modelling framework and users. Five models (A–E) turn open and published data into results for grid and transport policy.</sub></p>

---

## Interactive dashboards (SimWrapper)

All results can be explored in **18 interactive [SimWrapper](https://simwrapper.app) dashboards**. Move the mouse over any
chart, map or table to read the exact value: time and MW on the load curves, feeder name and number on the DPDC map,
road link and daily easy-bikes on the traffic map, and so on. The pictures below show each dashboard with the pointer on
a chart.

### 🌐 Website: **<https://momin128.github.io/dhaka-easybike-dashboards/>**

Click the link and the dashboards open in your browser, exactly as below, with nothing to install. Each dashboard has its
own link: `https://momin128.github.io/dhaka-easybike-dashboards/files/?tab=1` to `?tab=18`.

**Or open them from your own copy (no installation, Chrome or Edge):**

1. Download this repository (green **Code** button → *Download ZIP*) and unzip it, or `git clone` it.
2. Open <https://simwrapper.app> in Google Chrome or Microsoft Edge.
3. Click **Add local folder…** and choose the `output/` folder of the repository. Allow the browser to view the files.
4. The dashboards open as tabs: *Overview*, *Charging demand*, … , *Figures*.

Any other browser: run a small local file server, then open <https://simwrapper.app/local/>:

```bash
pip install simwrapper
cd output
simwrapper serve          # serves the folder on http://localhost:8000
```

Nothing is uploaded: SimWrapper runs in the browser and reads the files from your computer
([SimWrapper file management](https://docs.simwrapper.app/docs/file-management)).

| | |
|:---:|:---:|
| <img src="figures/simwrapper/01_overview.jpg" width="100%"> | <img src="figures/simwrapper/02_charging_demand.jpg" width="100%"> |
| **1. Overview.** Headline results (2,282 MW against 1,525–1,781 MW for the same energy at constant power), Monte Carlo percentiles, inputs and their sources, and Fig. 1 of the paper. | **2. Charging demand.** Citywide load over the day for 2 and 1 million vehicles, the energy-based references with the same energy, and all scenarios. Pointer: 1,525 MW, energy spread evenly over 21:00–08:00. |
| <img src="figures/simwrapper/03_thanas.jpg" width="100%"> | <img src="figures/simwrapper/04_dpdc_feeders.jpg" width="100%"> |
| **3. Thanas.** Population density and charging peak per km² in the 42 city thanas. Pointer: values of one thana in the side panel. | **4. DPDC feeders.** Easy-bike peak per feeder (MW) and as % of transformer capacity, 712 feeder areas. Pointer: feeder 20411, Jigatola, 1.11 MW. |
| <img src="figures/simwrapper/05_national_grid.jpg" width="100%"> | <img src="figures/simwrapper/06_test_feeder.jpg" width="100%"> |
| **5. National grid.** Easy-bike load against PGCB hourly demand and load shedding. Pointer: 771 MW at 03:00 with 1 million vehicles. | **6. Test feeder.** Lowest voltage on the IEEE 33-bus feeder against the number of easy-bikes, per charging pattern. |
| <img src="figures/simwrapper/07_uncertainty.jpg" width="100%"> | <img src="figures/simwrapper/08_survey_inputs.jpg" width="100%"> |
| **7. Uncertainty.** Peak distribution over 20,000 Monte Carlo draws and what drives it. Pointer: 21 % of draws at 1,500–1,750 MW. | **8. Survey and inputs.** Surveyed plug-in shares, the measured charge curve and every parameter with its source. |
| <img src="figures/simwrapper/09_agent_model.jpg" width="100%"> | <img src="figures/simwrapper/10_ev_charging.jpg" width="100%"> |
| **9. Agent model.** MATSim run summary and grid load of the agent model against the survey-based model. | **10. EV charging.** Plug-in times, state of charge at plug-in, charging peak and empty batteries per thana. |
| <img src="figures/simwrapper/11_trips.jpg" width="100%"> | <img src="figures/simwrapper/12_traffic.jpg" width="100%"> |
| **11. Trips.** Trip statistics, trip-length distribution and departures by hour. Pointer: 12.8 million trips of 2–3 km per day. | **12. Traffic.** Easy-bikes per day on each road and peak-hour volume/capacity. Pointer: one road link with 241,300 easy-bikes per day. |
| <img src="figures/simwrapper/13_stuck_agents.jpg" width="100%"> | <img src="figures/simwrapper/14_trips_map.jpg" width="100%"> |
| **13. Stuck agents.** Vehicles that did not finish their day and batteries that ran empty, by hour and thana. | **14. Trips map.** Where the simulated trips start and end (hexagons; switch origins/destinations at the bottom left). |
| <img src="figures/simwrapper/15_optimised_charging.jpg" width="100%"> | <img src="figures/simwrapper/16_calibration.jpg" width="100%"> |
| **15. Optimised charging.** Load under each charging strategy, scenario table, feeder maps before and after coordination. Pointer: lowest possible peak, 1,611 MW. | **16. Calibration.** Synthetic recovery test of the feeder calibration and the agent model checked against the survey. |
| <img src="figures/simwrapper/17_feeder_power_flow.jpg" width="100%"> | <img src="figures/simwrapper/18_figures.jpg" width="100%"> |
| **17. Feeder power flow.** Line loading and voltage on three rebuilt DPDC 11 kV feeders, single-line diagrams, results table. | **18. Figures.** Figs. 2–6 of the paper as interactive charts and maps, drawn from the same data with the paper's colours, axes and captions. Pointer: agent model, 2,171 MW at 23:30 (Fig. 2c). |

The dashboards are the `output/dashboard-*.yaml` files; each reads the CSV, GeoJSON and Markdown files next to it
in `output/`. Pictures in the text panels are embedded, so the folder works on any computer.

---

## Repository structure

```
├── notebooks/                    Google Colab notebook that reruns the models and shows Tables II–IV and Figs. 2–6
├── src/                          Python and Java code of all models (run order below)
│   └── figures/                  Scripts for the paper figures and dashboard pictures
├── data/                         Measured and surveyed inputs, thanas, MATSim agents (see DATA_SOURCES.md)
├── raw/                          Open grid data (PGCB, DESCO, OSM substations); DPDC GIS is downloaded by a script
├── matsim/scenario/              MATSim input: network, plans, vehicles, chargers, config
├── output/                       All results and the 18 SimWrapper dashboards (open this folder in SimWrapper)
│   ├── survey_model/             City load model, 2 million vehicles (Table II, Figs. 2–3)
│   ├── survey_model_1M/          Same, 1 million vehicles
│   ├── matsim/                   Agent-model analysis and seed sensitivity
│   ├── optimization/             Coordinated charging (Table III, Fig. 4)
│   ├── feeder_powerflow/         Power flow on three DPDC feeders (Table IV, Fig. 5)
│   ├── calibration/              Synthetic calibration test (Fig. 6c)
│   └── dashboard-*.yaml          SimWrapper dashboards
├── figures/                      Figures of the paper; simwrapper/ holds the dashboard pictures above
├── site/build_site.sh            Builds the SimWrapper website (GitHub Pages)
├── DATA_SOURCES.md               Where every input comes from, with licences
├── CITATION.cff                  Citation metadata ("Cite this repository" on GitHub)
└── requirements.txt
```

---

## Main results

### City load, uncontrolled and scenarios (Table II of the paper, 2 million vehicles)

`output/survey_model/scenarios.csv`

| Scenario | Peak (MW) | Time | Missing at departure | Bill (M BDT/night) |
|---|---:|---:|---:|---:|
| **Uncontrolled** | **2,282** | 23:13 | 0.1 % | 174 |
| Timer from 23:00 | 2,366 | 01:01 | 5.0 % | 153 |
| Faster 8 h chargers | 2,833 | 22:22 | 0.0 % | 177 |
| Solar hubs, 30 % of fleet by day | 1,597 | 23:13 | 0.1 % | 170 |
| Midday top-up, 20 % of fleet | 2,255 | 21:59 | 0.1 % | 174 |
| Outage 00:00–02:00 | 2,282 | 23:13 | 5.3 % | 166 |
| Hot season (+20 % energy) | 2,394 | 21:59 | 2.1 % | 203 |

Energy-based references with the same nightly energy (16.8 GWh) peak at 1,525–1,781 MW
(`output/survey_model/equal_energy_reference.csv`, `src/equal_energy_reference.py`).

### Coordinated charging (Table III)

`output/optimization/scenarios.csv`. The power limit follows the upper envelope of the measured curve, so the uncontrolled
peak here is 2,382 MW.

| Strategy | Dhaka peak (MW) | National peak (GW) | Not delivered | Bill (M BDT) |
|---|---:|---:|---:|---:|
| Uncontrolled | 2,382 | 14.9 | 0.04 % | 175.4 |
| Timer from 23:00 | 2,446 | 14.6 | 5.4 % | 152.6 |
| Lowest bill, ToU only | 2,392 | 14.6 | 0.04 % | 165.4 |
| Lowest bill, peak capped | 1,692 | 14.2 | 0.04 % | 171.6 |
| Local spread rule | 1,834 | 14.3 | 0.04 % | 171.5 |
| **Lowest Dhaka peak** | **1,611** | 14.2 | 0.04 % | 172.8 |
| Valley filling (national) | 2,220 | 13.4 | 0.04 % | 169.0 |
| Agent cohorts: uncontrolled → lowest peak | 2,406 → 1,573 | 15.0 → 14.2 | 0.14 % | 174.8 → 171.6 |

### Power flow on three rebuilt DPDC 11 kV feeders (Table IV)

`output/feeder_powerflow/results.csv`; 2 million fleet, ACSR Dog, household load 30 % of transformer rating.

| Feeder | Easy-bike peak (MW) | Line loading: none / uncontrolled / coordinated (%) | Min. voltage: unc. / coord. (pu) | DT loading: unc. / coord. (%) |
|---|---:|---:|---:|---:|
| Manda | 9.1 | 65 / 254 / 190 | 0.926 / 0.944 | 124 / 93 |
| Matuail | 5.6 | 82 / 200 / 160 | 0.908 / 0.926 | 79 / 63 |
| Boishakhi | 4.0 | 93 / 174 / 147 | 0.924 / 0.937 | 82 / 66 |

<p align="center">
<img src="figures/fig2_inputs_load.png" width="48%" alt="Survey inputs, charge curve and city load">
<img src="figures/fig4_coordination.png" width="48%" alt="Charging strategies and national demand">
</p>
<p align="center">
<img src="figures/fig3_maps.png" width="48%" alt="Peak per thana and per DPDC feeder">
<img src="figures/fig5_powerflow.png" width="48%" alt="Line loading and voltage on three DPDC feeders">
</p>

---

## How to run

### Google Colab (no installation)

Open [the notebook in Colab](https://colab.research.google.com/github/momin128/Dhaka-Easybike-Charging-Grid-Impact/blob/main/notebooks/dhaka_easybike_colab.ipynb) (or use the badge at the top) and choose `Runtime → Run all`.
It downloads the code and the DPDC GIS layers, reruns the city load model, the coordinated-charging linear programs,
the feeder power flow and the calibration test, and shows Tables II–IV and Figs. 2–6 of the paper (about 10–15 minutes;
set `QUICK = True` in the first code cell to skip the calibration test). The MATSim agent model is not run in Colab;
its stored results in `output/matsim/` are used.

### Local

Python 3.10+ and the packages in `requirements.txt`. The MATSim steps also need Java 21+ and a MATSim 2026.0 jar with the
`ev` contrib (for example the [matsim-example-project](https://github.com/matsim-org/matsim-example-project) built with
`mvn package`); `<jar>` below is its path.

```bash
git clone https://github.com/momin128/Dhaka-Easybike-Charging-Grid-Impact.git
cd Dhaka-Easybike-Charging-Grid-Impact
pip install -r requirements.txt
python src/download_dpdc_gis.py          # DPDC public GIS layers, about 180 MB (not stored in the repository)
```

All commands run from the repository root.

| Step | Command | Output | Time |
|---|---|---|---|
| City load model, 2 M and 1 M vehicles | `python src/easybike_model.py`<br>`python src/easybike_survey_model.py`<br>`FLEET=1e6 OUT=output/survey_model_1M python src/easybike_survey_model.py` | `output/`, `output/survey_model/`, `output/survey_model_1M/` | |
| Equal-energy references | `python src/equal_energy_reference.py` | `output/survey_model/equal_energy_reference.csv` | |
| Test feeder (IEEE 33-bus) | `IN=output/survey_model OUT=output/survey_model/grid_impact python src/grid_impact_pandapower.py` | `output/survey_model/grid_impact/` | |
| Agent model (MATSim) | `python src/matsim_build_plans.py 0.01`<br>`java -Xmx24g -cp <jar> src/BuildDhakaScenario.java raw/osm/bangladesh-latest.osm.pbf data/matsim matsim/scenario 1.0`<br>`java -Xmx24g -cp <jar> src/RunDhakaEasybike.java matsim/scenario/config.xml matsim/run2`<br>`python src/matsim_analysis.py` | `matsim/run2/`, `output/matsim/` | ~6 min |
| Coordinated charging | `python src/optimize_charging.py`<br>`python src/national_double_count.py` | `output/optimization/` | ~4 min |
| Feeder power flow | `python src/dpdc_feeder_powerflow.py`<br>`python src/dpdc_feeder_powerflow.py topology` | `output/feeder_powerflow/` | ~2 min each |
| Calibration test | `python src/calibrate_feeder.py --synthetic`<br>`python src/check_agent_vs_survey.py` | `output/calibration/` | ~5 min |
| Paper figures | `python src/figures/make_paper_figs.py` | `figures/` | |
| Dashboard data | `python src/simwrapper_dashboards.py`<br>`python src/simwrapper_extras.py`<br>`python src/simwrapper_result_tables.py`<br>`python src/simwrapper_paper_figs.py`<br>`python src/embed_dashboard_images.py` | `output/` | |

The website is SimWrapper ([GPL-3.0](https://github.com/simwrapper/simwrapper)) with `output/` inside it, built by
`bash site/build_site.sh push` and served by GitHub Pages from the `gh-pages` branch of
[momin128/dhaka-easybike-dashboards](https://github.com/momin128/dhaka-easybike-dashboards).

Notes:

* The MATSim scenario in `matsim/scenario/` is the one used in the paper, so the simulation can be run without the
  OpenStreetMap file. `BuildDhakaScenario.java` and `BuildZones.java` need the 356 MB OSM extract
  (see [DATA_SOURCES.md](DATA_SOURCES.md)). The full MATSim output (3 GB per run) is not stored.
* Seed sensitivity of the agent model: `bash src/run_matsim_seeds.sh 1 2`, then `python src/matsim_seed_sensitivity.py`.
* With measured feeder data: `python src/calibrate_feeder.py data/feeder_measurements.csv --treated <id> --control <id>`
  (format in `data/feeder_measurements_TEMPLATE.csv`).

---

## Limitations

* **No measured easy-bike load.** Fleet, timing and energy come from published surveys and one measured charge curve.
  The calibration method is tested on synthetic feeders only.
* **Synthetic agents.** Garages and stops are random points in each thana, and the agents are not validated against
  observed travel.
* **Rebuilt feeders.** The 11 kV route is rebuilt from GIS poles and the conductor is assumed; there is no low-voltage
  network. Household load is not included in the feeder screening map.
* **North Dhaka** (DESCO area) has no public feeder map and is not in the feeder results.

---

## Citation

If you use the data or code, please cite the paper (details will be updated after publication):

```bibtex
@unpublished{rahman2026easybike,
  title  = {Charging Behaviour and Grid Impacts of Electric Three-Wheelers in Dhaka:
            Peak Demand, Coordination, and Feeder Constraints},
  author = {Rahman, Mohammad Mominur},
  note   = {Manuscript for IEEE Transactions on Transportation Electrification},
  year   = {2026},
  url    = {https://github.com/momin128/Dhaka-Easybike-Charging-Grid-Impact}
}
```

## License

Code: [MIT](LICENSE). Data, results, dashboards and figures: [CC BY 4.0](LICENSE-DATA). Third-party data keep their own
licences, see [DATA_SOURCES.md](DATA_SOURCES.md).

## Contact

Corresponding author: Mohammad Mominur Rahman, KTH Royal Institute of Technology.
Questions and problems: please open a GitHub issue.
