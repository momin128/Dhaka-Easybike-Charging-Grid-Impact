**Adds**
- Plug-in time comes from when each simulated vehicle gets home after routing on the real street network. Stop times were calibrated per vehicle so that returns match the survey (src/matsim_calibrate_schedule.py): 98 % plugged in by 22:00, median 20:59.
- Charging starts from each battery's actual state of charge. Long days end nearly empty, short days do not.
- Shows where the vehicles drive and park, by road and by thana. These can be linked to DPDC feeders.

**Main results (2 million vehicles)**
- Grid peak 2,254 MW at 22:00. The survey-based model gives 2,282 MW at 23:13 (1 % apart). Both curves rise together; the agent model falls slightly earlier after midnight, because partly charged batteries finish sooner.
- Energy is 16,447 MWh a day, against 16,776 MWh in the survey-based model (2 % apart).
- 38.6 % of batteries ran empty before the end of the day. A 102 km day uses about 8.0 kWh from the battery (0.0785 kWh/km, assumption), which is all of the 8.0 kWh the battery starts with (95 % of 8.4 kWh). This points to midday top-ups or battery swaps, which the survey-based model treats as a scenario.
- 24.5 % of easy-bike km are on primary roads. They were allowed here, but easy bikes are banned from main roads (Khan et al. 2022).

**Cannot say**
- Trips and stops are synthetic: random points in each thana. There is no observed origin-destination data for easy bikes.
- There is no congestion feedback. With realistic road capacity the network gridlocks (see Traffic).
- One iteration only (no replanning).
- Garages are random points weighted by population, not surveyed sites.
