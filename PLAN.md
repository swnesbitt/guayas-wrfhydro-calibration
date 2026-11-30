# calib5 plan

Steve Nesbitt, 2026-11-29: *"start over with pardig after round 5"* and *"make sure the approach matches deffi's for
initializing the model - upper and lower daule basin, reservoir rule, etc."* The design (live: `calib5/DESIGN.md`) was
approved the same day.

## Goal

Get WRF-Hydro parameters for the Guayas basin that rest on three things:
- the best available rain, PARDIG-NRT corrected to gauges with a regional factor;
- an initialization identical to WRF-RRI Hydro's, so the two models can be compared like for like and the parameters do not absorb a different start;
- a two-stage, zone-by-zone calibration that matches how WRF-RRI Hydro splits the basin at the Daule-Peripa dam.

Calibration and validation follow WRF-RRI Hydro's own: calibrate on the 2017 case, then validate on RRI's La Capilla window.
On top of that come independent seasons (2018–2025) and a 2026 test, which RRI does not have.

## Why restart (instead of continuing round 5)

1. **The rain changed.** Earlier rounds used PARDIG × the elevation-band factor. After gauge QC, the CELEC inland gauges are
   still about 13 % wetter than band-scaled PARDIG (1.36 vs 1.18). The band factor was fit to 164 INAMHI gauges over 20 days of
   October 2026, not to the wet season. Parameters tuned to biased rain compensate for the bias. When the rain
   changes, the parameters have to be found again.
2. **The start was not RRI's.** Earlier rounds started the reservoir at the observed CELEC level, with soils from a
   spin-up. WRF-RRI Hydro starts dry, with the reservoir at the climatological storage S0_clim and an empty inflow window.
   To compare the models, or to hand forecasts from one to the other, the starts must match.
3. **The order of the zones.** Earlier rounds calibrated the whole domain on natural inflow, and only then a dam → La Capilla
   zone on top. calib5 calibrates the upper Daule first on its own target, then the lower Daule with the upper fixed.
   That is the same split as WRF-RRI Hydro's upstream and main models.

## Steps (see `steps/` for commands)

1. **Regional PARDIG factor (step 01).**
   - Station gauge/PARDIG Jan–May ratios come from the QC'd CELEC and INAMHI gauges: 54 stations with at least 365 valid days.
   - A Gaussian kernel (L = 40 km) smooths log-ratios toward a ×1.18 prior (w0 = 0.1).
   - The result multiplies the elevation-band shape.
   - **Check:** the leave-one-out gauge/model ratio per station group. Result: Baba 1.08, Daule-Peripa 0.96, INAMHI-GYE 1.00, against 1.25, 1.06 and 0.98 with the band factor alone.
2. **Forcing (step 02).** Rescale the existing band-scaled LDASIN rain by F_regional / F_band (0.95–1.27), for 2016–2026.
3. **Model (steps 03, 05).**
   - v5.4.0 with the WRF-RRI Hydro reservoir: the flood_v3 rule, the Baba transfer climatology and ET0 evaporation.
   - The port is bit-close to RRI: 2 × 10⁻⁴ m³/s on 5,068 days.
   - The build accepts `init_storage_m3`.
4. **Base domain and cold start (steps 04, 06).**
   - Start from the *uncalibrated* domain (refkdt 3, slope 0.1, all factors 1).
   - Every season starts on 1 October, 01Z:
     - SMOIS = SH2O = the wilting point, per cell and layer;
     - GW buckets at the model default;
     - reservoir useful storage = **S0_clim = 1,830,838,667 m³** (79.48 m);
     - empty 7-day inflow window.
5. **Zones (step 07).**
   - **Upper:** the Daule-Peripa catchment, 4,188 km², D8-traced to the reservoir reaches.
   - **Lower:** dam → La Capilla, D8-traced to link 1520, minus the upper zone (about 5,000 km²).
   - Parameters are multiplied only inside a zone.
6. **Seasons (step 08), the same as WRF-RRI Hydro (Steve, 2026-11-30: *"make the calibration and validation the same as RRI"*).**
   - **Calibration:** the 2017 season only, RRI's calibration case. It runs 1 Oct 2016 → 31 May 2017 and is scored 1 Jan – 31 May 2017.
   - **Validation, RRI's window:** La Capilla daily, 30 Nov 2016 – 30 May 2017, where WRF-RRI Hydro is compared with CELEC. Both models are in-sample there.
   - **Validation, independent:** the seasons 2018–2025, each 1 Oct → 31 May and scored 1 Jan – 31 May.
   - **Test:** 2026, run 1 Oct 2025 → 15 Nov 2026 and scored 1 Jan – 4 Nov.
7. **Smoke test (step 09).** Run 2017 with the defaults to prove the setup before spending the DDS budget.
8. **Stage 1, upper zone (step 10).**
   - DDS on 10 multipliers (refkdt, slope, bexp, smcmax, dksat, ovrough, retdep, mann, zmax, coeff).
   - Target: CELEC **natural inflow** (`inflow − transfer_from_baba`) against the model's LAKEOUT inflow.
   - Objective: (1 − KGE) + 0.3 |top-5 % volume − 1| on the 2017 season.
   - Iteration 0 is the defaults and the round-2 whole-domain best (as multipliers, upper zone only).
   - Then 12 rounds × 8 candidates × 1 season: 98 season jobs, gated behind production.
   - *A five-season version (2017/19/21/23/25, 3 candidates per round) ran iterations 0–2 on 29–30 Nov 2026. It is archived in `calib5/archive_5season_20261130/`.*
9. **Stage 2, lower zone (step 11).**
   - Same algorithm and the same 2017 season, with the upper zone fixed at the stage-1 best.
   - Target: **La Capilla** (CELEC `Q_lacapilla`, frxst link 1520).
10. **Validation, test, comparison (step 12).**
    - Score La Capilla on RRI's window, 30 Nov 2016 – 30 May 2017, against WRF-RRI Hydro's KGE 0.655.
    - Score natural inflow, La Capilla, reservoir level and release on 2018–2025 and on 2026.
    - Compare with the RRI hindcast for 2018–2025, and with the round-5 parameters now in operations.
    - Switching operations to calib5 is a separate decision.

## WRF-RRI Hydro reference setup (what "match Deffi's" means)

This repository describes WRF-RRI Hydro; it does not copy its code. The settings come from her `RRI_2017_case/config.json`
and from the RRI hindcast design (`rri/hindcast/README.md`, `code/ops_run_hc.py`).

**Model structure:**
- Rainfall-Runoff-Inundation model at 15″ (about 500 m).
- An **upstream** model of the basin above the dam produces the daily natural inflow.
- A **main** model of the lower basin and estuary receives the reservoir release as its boundary.

**Reservoir ("reservoir v2"):**
- Useful capacity 3.26 × 10⁹ m³; storage–level coefficients 4.4492 / −473.0146 / 11320.08.
- k_evap 1.05, with ET0 from the forcing.
- Baba transfer as a monthly climatology.
- flood_v3 release rule (`release_rule_v3.json`).
- S0_clim 1,830,838,667 m³ and S_june_clim 3,023,476,417 m³, from CELEC.

**2017 calibration case:**
- Runs 2016-10-01 → 2017-05-31 and is scored from 2017-01-01.
- Stations: La Capilla and Vinces (GRDC IDs 3844400 and 3844450).
- Calibrated with a Latin hypercube plus Bayesian optimization, in waves, stopping at KGE ≥ 0.8.

**Hindcast:**
- 1988–2025 with CHIRPS rain and ERA5-Land FAO-56 ET0.
- Harmonic tide; the patched binary with the |err| fix; 12 OpenMP threads on h20 nodes.

**Benchmark scores on 30/11/2016–30/05/2017** (inside its own calibration event):

| Target | KGE | r | bias | NSE |
|---|---|---|---|---|
| La Capilla | 0.655 | 0.885 | 1.27 | 0.51 |
| Natural inflow | 0.577 | 0.685 | 1.27 | 0.32 |

## Open questions

1. **The February 2017 local-runoff miss.**
   - Earlier rounds miss the local flow between the dam and La Capilla in early 2017. In round 5, 2017 has the lowest
     local-flow KGE of the five seasons: 0.42, against 0.55–0.66 in the others.
   - Steve lists this as an open question. No written diagnosis exists on keeling yet.
   - Candidates to check:
     - the rain (PARDIG over the lower Daule in February 2017, and the regional factor there);
     - withdrawals;
     - the CELEC release record.
   - Stage 2 will show whether the regional factor and the RRI-style start change it.
2. **Withdrawals of 0–60 m³/s between the dam and La Capilla.**
   - CELEC local flow (La Capilla − dam release) is negative July–December on 65–84 % of days, in every year 2013–2026.
     Water is taken out for irrigation, or lost.
   - Earlier rounds fitted a constant withdrawal per season (0, 0, 14, 48 and 58 m³/s for 2017–2025), growing in recent years.
   - The model does not represent withdrawals, so simulated La Capilla can run up to about 60 m³/s high.
   - **Decision needed for stage 2:** score La Capilla directly (what WRF-RRI Hydro does, and what the design names), or
     score local flow with a fitted withdrawal.
3. **No Vinces observations on keeling.** WRF-RRI Hydro is scored at Vinces as well, but calib5 cannot be. The data would
   have to come from CELEC or INAMHI through the Prefectura.
4. **Radiation.** The forcing still estimates SWDOWN and LWDOWN from ERA5-Land *net* radiation. The downward fields have
   been downloaded but are not wired in. Changing them would mean redoing the calibration.
5. **Regional factor provenance.** The script that made `pardig_factor.npz` was not saved. `regional_factor.py` reconstructs it
   to within 3 % (step 01). If the factor is ever refit, regenerate it with the script and record the version used.
6. **One calibration season.** Matching RRI means calibrating on 2017 alone, the coastal El Niño year. An earlier round
   showed that one-season calibrations can over-fit, so validation on 2018–2025 is the real test of the parameters.
   If they fail there, revisit the choice of calibration seasons.
7. **Interannual variation in PARDIG bias.** Gauge/PARDIG at the CELEC gauges ranges from 1.24 to 1.57 by year, but the
   factor is a single field for all years. A per-year or per-season factor is possible. It is not planned, because it
   cannot be applied to forecasts.
