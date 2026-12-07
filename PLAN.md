# Calibration plan

Steve Nesbitt, 2026-11-29: *"start over with pardig after round 5"* and *"make sure the approach matches deffi's for
initializing the model - upper and lower daule basin, reservoir rule, etc."* The design was approved
the same day (live file `calib5/DESIGN.md`). It became the PARDIG calibration; the RRI calibration was added on 2026-11-30.

## Goal

Get WRF-Hydro parameters for the Guayas basin that rest on three things:
- the best available rain, PARDIG-NRT corrected to gauges with a regional factor;
- an initialization identical to WRF-RRI Hydro's, so the two models can be compared like for like and the parameters do not absorb a different start;
- a two-stage, zone-by-zone calibration that matches how WRF-RRI Hydro splits the basin at the Daule-Peripa dam.

Two calibrations run side by side and are compared (Steve, 2026-11-30: *"do 1 and 2 and compare"*):
- **The RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was):** January–May 2002 and 2003 against GRDC
  La Capilla and Vinces, with Deffi's IMERG-corrected-with-CHIRPS rain; validation on the 2017 case.
- **The PARDIG calibration:** January–May 2019, 2021, 2023 and 2025 on regional gauge-corrected PARDIG, upper zone then
  lower zone; validation on WRF-RRI Hydro's 2017 season plus 2018, 2020, 2022 and 2024; test 2026.
Both use the same model build, domain, reservoir rule and RRI-style cold start (steps 03–07), and both are validated on 2017,
the season WRF-RRI Hydro was checked on.

## Why restart (instead of continuing round 5)

1. **The rain changed.** Earlier rounds used PARDIG × the elevation-band factor. After gauge QC, the CELEC inland gauges are
   still about 13 % wetter than band-scaled PARDIG (1.36 vs 1.18). The band factor was fit to 164 INAMHI gauges over 20 days of
   October 2026, not to the wet season. Parameters tuned to biased rain compensate for the bias. When the rain
   changes, the parameters have to be found again.
2. **The start was not RRI's.** Earlier rounds started the reservoir at the observed CELEC level, with soils from a
   spin-up. WRF-RRI Hydro starts dry, with the reservoir at the climatological storage S0_clim and an empty inflow window.
   To compare the models, or to hand forecasts from one to the other, the starts must match.
3. **The order of the zones.** Earlier rounds calibrated the whole domain on natural inflow, and only then a dam → La Capilla
   zone on top. The PARDIG calibration calibrates the upper Daule first on its own target, then the lower Daule with the upper fixed.
   That is the same split as WRF-RRI Hydro's upstream and main models.

## Steps (see `steps/` for commands)

Items 1–5 are shared by both calibrations; items 6–9 are the PARDIG calibration; item 10 is the RRI calibration; item 11 compares them; item 12 is the dam rule; item 13 is the choice of parameter set; item 14 is what comes next.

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
6. **Seasons (step 08), PARDIG calibration.** Each season runs 1 Oct → 31 May and is scored 1 Jan – 31 May.
   - **Calibration:** 2019, 2021, 2023, 2025.
   - **Validation, RRI's season:** 2017 (cold start 1 Oct 2016). La Capilla on both RRI windows: 1 Jan – 31 May 2017 (WRF-RRI
     Hydro KGE 0.549, the run that set its operational configuration) and 30 Nov 2016 – 30 May 2017 (0.655 in the reports).
     2017 is out of sample for both models.
   - **Validation, other seasons:** 2018, 2020, 2022, 2024.
   - **Test:** 2026, run 1 Oct 2025 → 15 Nov 2026 and scored 1 Jan – 4 Nov.
   - *History: a 2017-only calibration (iteration 0 only) is archived in `calib5/archive_2017only_20261130/`; it was dropped
     when WRF-RRI Hydro's calibration turned out to be 2002–2003, not 2017.*
7. **Smoke test (step 09).** Run 2017 with the defaults to prove the setup before spending the DDS budget.
8. **Stage 1, upper zone (step 10).**
   - DDS on 10 multipliers (refkdt, slope, bexp, smcmax, dksat, ovrough, retdep, mann, zmax, coeff).
   - Target: CELEC **natural inflow** (`inflow − transfer_from_baba`) against the model's LAKEOUT inflow.
   - Objective: (1 − KGE) + 0.3 |top-5 % volume − 1|, averaged over the four calibration seasons.
   - Iteration 0 is the defaults and the round-2 whole-domain best (as multipliers, upper zone only).
   - Then 10 rounds × 3 candidates × 4 seasons (`dds_launch5.sh 10 3`), at most 12 jobs at once, gated behind production.
   - *A five-season version (2017/19/21/23/25, 3 candidates per round) ran iterations 0–2 on 29–30 Nov 2026. It is archived in `calib5/archive_5season_20261130/`.*
9. **Stage 2, lower zone (step 11).**
   - Same algorithm and the same four seasons, with the upper zone fixed at the stage-1 best.
   - Target: **La Capilla** (CELEC `Q_lacapilla`, frxst link 1520).
   - *Changed 2026-11-30 19:00Z (Steve: "stop stage 2 now and restart with the fixes"):* after the sensitivity tests, stage 2
     calibrates with the **observed dam release** (build rri3, `release_series`), so errors of the rule's timing do not
     enter the lower-zone parameters; validation uses the rule again. The lower-zone ranges were widened (ovrough to 15,
     retdep to 50) and LKSATFAC and the groundwater exponent were freed (12 multipliers). The rule-release run was
     archived at iteration 7.
10. **The RRI calibration (step 12).**
    - Seasons: cold start 1 Oct 2001 (scored 1 Jan – 31 May 2002) and 1 Oct 2002 (scored 1 Jan – 31 May 2003), same dry start and reservoir.
    - Rain: Deffi's IMERG corrected with CHIRPS, regridded to the WRF-Hydro grid; ERA5-Land for the other variables.
    - Targets: GRDC daily discharge at La Capilla (3844400) and Vinces (3844450); objective the mean of 1 − KGE over the four
      station-years, as in her wave calibration. CELEC data do not exist before 2013, so there is no inflow target.
    - Parameters: the same 10 multipliers over the whole domain (her calibration is not split by zone).
    - DDS about 10 rounds × 3 candidates × 2 seasons, at most 6 jobs at once.
11. **Validation, test, comparison (step 13).** For the best set of each calibration:
    - 2017 La Capilla on both RRI windows and 2017 natural inflow, next to WRF-RRI Hydro (0.549 and 0.655);
    - 2002/2003 at GRDC La Capilla and Vinces, next to WRF-RRI Hydro's calibration scores;
    - Score natural inflow, La Capilla, reservoir level and release on 2018–2025 and on 2026.
    - Compare with the RRI hindcast for 2018–2025, and with the parameters now in operations (round 5).
    - Switching operations to either calibration is a separate decision.
12. **Dam release rule (added 2026-12-01).** Validation showed that with the dam on its rule every calibration and
    WRF-RRI Hydro tie at about 0.45 KGE at La Capilla, while the observed release lifts the PARDIG calibration to 0.55
    (validation) and 0.87 (2026 test). The rule is the bottleneck. Next: re-fit the release rule to CELEC 2013–2026
    (`calib5/dam_refit/`, step 14) or use forecast-informed releases, then validate the stage-2 best with the new rule.
    - *Done 2026-12-01:* offline refit (flood_v4, a monthly target level with a level response), then coupled runs on a
      new rri4 build. The k20 refit failed the promotion bar on 2022. The capped, one-sided variant **`v4cap`** (rmax
      410 m³/s, `level_response 50` above the target, `level_response_below 0`) passes: La Capilla validation mean
      0.40 → 0.48, 2018 0.215, 2022 0.557. It gives up reservoir level and spill timing.
    - *Done 2026-12-02/03:* unpublished side-by-side ops trial of rri4 + `v4cap` next to production (7 comparable
      cycles: La Capilla peak −24 to +31 m³/s, same timing).
    - *Decided 2026-12-03 (Steve: a wet year):* operations switch to rri4 + `v4cap` between the 12Z 3 Dec and
      00Z 4 Dec cycles. Write-up: `notes/2026-12-03-dam-rule-v4cap.md`. Round 5 parameters unchanged; RRI keeps flood_v3.
    - *Done 2026-12-04:* the switch took effect at ~11:25Z 4 Dec. A sed bug in `switch_v4cap.sh` had made the 3 Dec
      attempt a no-op. Production now runs round 5 + rri4 + `v4cap`; the first v4cap cycle was 06Z 4 Dec.
13. **Candidate parameter set: round 5 (decided 2026-12-04).** Round 5 (the parameters already in operations,
    `calib4/domains/full_pd_c4r5`) was run on the same 10-season bar as the two calibrations.
    - La Capilla Jan–May KGE, mean of all 10: round 5 + v4cap **0.622**, round 5 + rule 0.558, PARDIG `it010_0` +
      v4cap 0.540, `it010_0` + rule 0.472. WRF-RRI Hydro scores 0.469 on its 9 seasons.
    - Round 5 + v4cap is the chosen configuration; `it010_0` is no longer the candidate.
    - The PARDIG and RRI calibrations stay documented as a method, and as the comparison.
    - Known weakness: wet-year peaks (max-flow ratio 2.0–2.5 in 2023 and 2025).
14. **Step 15 (round 5 + v4cap long runs):**
    - *Done 2026-12-04/05:* **river climatology.** The continuous 2016 → 3 Dec 2026 reanalysis
      (`wrfhydro/reanalysis_r5v4cap/`) gives model-native percentiles (daily and hourly) and 2/5/10-year return levels
      per reach, baseline 2017–2025. The production Tablero uses it for "Estado del río" and the return period. Its
      return levels are 1.6–2.3× the gauge's at La Capilla, so they are used only against the model's own forecasts.
    - *Done 2026-12-05:* **soil-moisture climatology.** A soil rerun of the same record
      (`wrfhydro/reanalysis_r5v4cap_soil/`) gives a 2017–2025 daily climatology for soil-moisture anomalies. The matching
      forecast-side patch (`ops_patch_soil.diff`) is approved and waits to be applied.
    - **Record for the RRI coupling.** The analysis from 1 Oct 2026 is done; the member forecasts
      (`wrfhydro/hindcast_r5v4cap/`) caught up on 6 Dec and now follow each new 00/12Z cycle. MPAS members of 20–26 Nov,
      which lack radiation fields, take only those fields from their driver's WRF control (approved by Steve 2026-12-06).
    - **Next for the record:** hand it to Deffi for the RRI coupling.
    - **Next:** keep the reanalysis current (`reanalysis.py extend`); a better reservoir release, either the CELEC
      real-time release feed in operations or a further rule refit aimed at wet-year peaks.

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

**Calibration (parameter set `w4_c09`):**
- January–May 2002 and January–May 2003, against GRDC daily discharge at La Capilla (3844400) and Vinces (3844450).
  The GRDC series end in 2005.
- Rain: IMERG corrected with CHIRPS; ET0 from ERA5-Land.
- Latin hypercube plus Bayesian optimization, in waves, objective KGE.
- KGE of the chosen set: La Capilla 0.756 (2002) and 0.665 (2003); Vinces 0.798 (2002) and 0.625 (2003).

**2017 case (validation and choice of configuration):**
- Runs 2016-10-01 → 2017-05-31, scored 1 Jan – 31 May 2017 against CELEC La Capilla (natural inflow as tie-break).
- Chose the operational configuration (WRF rain bias-corrected, tidal DEM, tide, reservoir v2) with the `w4_c09` parameters:
  run R6_wrfbc_w4_c09_tide, La Capilla KGE 0.549. Vinces was not scored (no data after 2005).

**Hindcast:**
- 1988–2025 with CHIRPS rain and ERA5-Land FAO-56 ET0.
- Harmonic tide; the patched binary with the |err| fix; 12 OpenMP threads on h20 nodes.

**Benchmark scores on 30/11/2016–30/05/2017** (WRF-RRI Hydro's 2017 validation case):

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
3. **Vinces observations end in 2005.** GRDC Vinces (on keeling, in Deffi's project) covers 1964–2005, so the RRI calibration
   can use it and the PARDIG calibration cannot. Recent Vinces data would have to come from INAMHI through the Prefectura.
4. **Radiation.** The forcing still estimates SWDOWN and LWDOWN from ERA5-Land *net* radiation. The downward fields have
   been downloaded but are not wired in. Changing them would mean redoing the calibration.
5. **Regional factor provenance.** The script that made `pardig_factor.npz` was not saved. `regional_factor.py` reconstructs it
   to within 3 % (step 01). If the factor is ever refit, regenerate it with the script and record the version used.
6. **Rain consistency in the RRI calibration.** It calibrates on Deffi's satellite rain but forecasts and validates on PARDIG.
   Parameters fitted to one rain product may not carry to another; the comparison with the PARDIG calibration measures that.
   The 2002–2003 runs also apply the 2013–2022 reservoir rule, as WRF-RRI Hydro did.
7. **Interannual variation in PARDIG bias.** Gauge/PARDIG at the CELEC gauges ranges from 1.24 to 1.57 by year, but the
   factor is a single field for all years. A per-year or per-season factor is possible. It is not planned, because it
   cannot be applied to forecasts.
