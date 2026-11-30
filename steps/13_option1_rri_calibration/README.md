# Step 13: Option 1 (calib6): WRF-RRI Hydro's own calibration (BEING BUILT)

**Purpose:** calibrate WRF-Hydro exactly as WRF-RRI Hydro was calibrated, so the two calibrations (this one and option 2,
steps 08–11) can be compared on the same validation seasons (step 12).

## What WRF-RRI Hydro did (Deffi Putri's project, read-only on keeling)
- Parameter set `w4_c09`: wave calibration (Latin hypercube + Bayesian) on **January–May 2002 and January–May 2003**.
- Targets: GRDC daily discharge at **La Capilla (3844400)** and **Vinces (3844450)**; KGE 0.756/0.665 and 0.798/0.625.
- Rain: IMERG corrected with CHIRPS (`RRI_forcing/IMERG_RRI/rain_IMERGcorrCHIRPS_*.dat`); ET0 from ERA5-Land.
- Validation and choice of configuration: the 2017 case, La Capilla (CELEC), KGE 0.549 (1 Jan – 31 May 2017).

## Planned design (`wrfhydro/calib6/`)
- Seasons: cold start 1 Oct 2001 → scored 1 Jan – 31 May 2002; cold start 1 Oct 2002 → scored 1 Jan – 31 May 2003.
  Same dry start (step 06) and reservoir start (S0_clim, flood_v3 + Baba as in her runs).
- Forcing: ERA5-Land met (as step 02) with RAINRATE from Deffi's rain, regridded; no PARDIG factor.
- Outputs: La Capilla (link 1520) and a Vinces point matched to GRDC 3844450 by drainage area.
- Objective: mean of 1 − KGE over the four station-years (≥ 120 valid days each).
- Parameters: the 10 calib5 multipliers over the whole domain; DDS about 10 rounds × 3 candidates × 2 seasons, ≤ 6 jobs.
- Smoke test first: 2002 with defaults (dry start, reservoir start, basin rain vs her file, KGE at both gauges).

Commands, resources and results will be added here when calib6 is built (see PROGRESS.md).
