# Progress log: the RRI calibration and the PARDIG calibration

Newest first. Times are UTC; keeling file times and Slurm print US Central, which is UTC−6. Numbers are KGE on daily means unless noted. To add an entry, see [UPDATE.md](UPDATE.md).

## Current status (2026-12-08 12:50Z)

**Operations run round 5 + `v4cap` since 4 Dec ~11:25Z** (`wrfhydro/ops`): round-5 parameters (domain
`calib4/domains/full_pd_c4r5`), build `v5.4.0-spatial-rri4` and the `v4cap` Daule-Peripa rule. Every member of the
cycles 12Z 4 Dec through 06Z 8 Dec has `dam_rule: v4cap` in its `done.json` (all 20 member variants at 00/12Z, both at 06/18Z). RRI keeps
flood_v3. WRF-Hydro also runs at 06/18Z as an 11-member time-lagged ensemble (from 2026120406). The member rain
correction uses the pooled QM table retrained on 5 Dec (`pooled-20261205`) from the 12Z 5 Dec cycle on.

**The production Tablero rivers are WRF-Hydro** since 5 Dec. "Estado del río" and the return period compare the day's
peak with WRF-Hydro's own climatology from the river reanalysis (2017–2025), not with gauges.

**Candidate parameter set: round 5 + v4cap** (10-season La Capilla Jan–May KGE 0.622; see 2026-12-04). The PARDIG and
RRI calibrations are complete and stay documented (steps 08–13); their parameters are not used. No DDS is running.

**Done (step 15):**
- `wrfhydro/reanalysis_r5v4cap/`: the 2016 → 3 Dec 2026 river reanalysis and its climatology (`clim/`).
- `wrfhydro/reanalysis_r5v4cap_soil/`: the soil-moisture rerun of the same record and a 2017–2025 daily climatology.
- `wrfhydro/hindcast_r5v4cap/`: member forecasts from 1 Oct through 12Z 6 Dec (1,405 members). MPAS members without
  radiation fields use the "radiation fill" (see 2026-12-07).

**Running / next:**
- The member hindcast is **waiting**: the plan now has 137 cycles / 1,435 members, and the 30 members of 00Z 7 Dec,
  12Z 7 Dec and 00Z 8 Dec cannot start until the hindcast's own analysis (`hindcast.py analysis`, still ending
  6 Dec 00Z) is extended. The controller keeps running and finds nothing to do.
- Hand the hindcast record to Deffi for the RRI coupling.
- The ops soil patch (`ops_patch_soil.diff`, daily soil means per forecast member) is prepared but **not applied** as
  of 12:50Z 8 Dec; approval status to be confirmed by Steve.
- A better reservoir release: the CELEC real-time feed, or a rule refit aimed at wet-year peaks.

## 2026-12-08 12:50Z: no calibration runs; member hindcast waits on its analysis extension; soil patch still not applied

- **What:** the update since a5bb5b7 (7 Dec 12:47Z). `sync.sh` found nothing to copy: no mapped script, patch or
  result changed upstream.
  - **Calibration and testing: nothing ran in the last 24 h.** `calib5/dds_log.csv` (30 Nov 11:50Z) and
    `best_params.json` (1 Dec 01:47Z) are unchanged, no new `calib5/logs/*.out`, there is no new `score.json` under
    `calib5/` or `calib6/`, and no `calib*/README.md` or `calib5/DESIGN.md` changed. No DDS is running. The candidate
    set stays round 5 + v4cap (10-season KGE 0.622).
  - **Production code:** no file in `wrfhydro/ops/` changed (newest is still `publish.sh`, 5 Dec 04:24Z). The cycles
    12Z 7 Dec – 06Z 8 Dec all finished with `dam_rule: v4cap` on every member (20 member variants at 00/12Z, 2 at
    06/18Z, each 06/18Z product an 11-member lagged ensemble) and QM table `pooled-20261205`. No error in the 22 ops
    job logs of the period. The ops analysis is current to 8 Dec 00Z (`analysis/status.json` ok, finished 07:42Z).
- **Member hindcast `hindcast_r5v4cap`: no new members since 22:49Z 6 Dec.** The plan grew to 137 cycles / 1,435
  members (00Z 7 Dec, 12Z 7 Dec and 00Z 8 Dec added); 1,405 are done, none failed. The other 30 are not claimable
  because a member is only run once the hindcast's own analysis covers its cycle day, and that analysis still ends
  6 Dec 00Z (last extended 13:01Z 6 Dec). The controller chain is alive (heartbeat 12:42Z 8 Dec) and simply finds
  nothing to do. Extending it is the manual `hindcast.py analysis` step (job `wrfh_r5hca`).
- **Ops soil patch: still not applied; approval status to be confirmed by Steve.** `ops/member.py` is unchanged
  since 4 Dec, there is no `member.py.bak.*-soil`, and no member `done.json` of 12Z 7 Dec – 06Z 8 Dec has `soil_days`.
- **River reanalysis:** `reanalysis_r5v4cap` still ends 3 Dec (`flow/20261203.npz`); no `extend` run.
- **Runtime / resources:** no calibration or hindcast worker jobs; only the 15-min hindcast controller (`wrfh_r5hc`,
  1 core) on `node`.
- **Next:**
  - extend the hindcast analysis, let the controller run the 30 waiting members, and hand the record to Deffi;
  - Steve to confirm the soil patch; if confirmed, apply it between WRF-Hydro runs;
  - `reanalysis.py extend` to keep the river record current;
  - a better reservoir release (CELEC real-time feed or a refit aimed at wet-year peaks).
- **Files:** nothing new; `sync.sh` unchanged.

## 2026-12-07 12:50Z: no calibration runs; member hindcast complete with a radiation fill for old MPAS members

- **What:** the update since e028d77 (6 Dec 12:47Z). `sync.sh` copied one changed script,
  `steps/15_r5v4cap_runs/hindcast/hindcast.py` (live 13:00Z 6 Dec).
  - **Calibration and testing: nothing ran in the last 24 h.** `calib5/dds_log.csv` (30 Nov 11:50Z) and
    `best_params.json` (1 Dec 01:47Z) are unchanged, the newest `calib5/logs/*.out` are still the 4 Dec validation
    seasons, there is no new `score.json` under `calib5/` or `calib6/`, and no `calib*/README.md` or `calib5/DESIGN.md`
    changed. No DDS is running. The candidate set stays round 5 + v4cap (10-season KGE 0.622).
  - **Production code:** no file in `wrfhydro/ops/` changed (newest is `publish.sh`, 5 Dec 04:24Z). The cycles
    12Z 6 Dec – 06Z 7 Dec all finished with `dam_rule: v4cap` on every member (20 member variants at 00/12Z, 2 at
    06/18Z) and QM table `pooled-20261205`. The analysis is current to 7 Dec 00Z (`analysis/status.json` ok).
- **Member hindcast `hindcast_r5v4cap`: radiation fill, then complete.** Steve approved the method on 6 Dec.
  - **Problem:** MPAS members converted to WRF-like files before 26 Nov 12Z have no `GLW` (and on 20 Nov no
    `SWDOWN`), so their forcing failed (29 members in yesterday's count).
  - **Fix:** `hindcast.py` `_read_radfill` takes only the missing radiation field(s), hour by hour, from the same
    driver's WRF control (`<driver>-arg`): the forecast cycle's own file when it has that hour, else the file the ops
    chain would choose. Rain, temperature, humidity, pressure and wind stay the member's own. Any other missing field
    still stops the run.
  - **Bookkeeping:** each affected member's `done.json` has a "radiation missing … filled from the driver's WRF
    control" flag and `radfill:<fields>:<member>@<cycle>` counts in `forcing_sources`; 29 members carry the flag. The
    old failure markers stay as `FAILED.20261205`.
  - **Progress:** the plan was regenerated to 133 cycles / 1,395 members (to 00Z 6 Dec) with the analysis extended to
    6 Dec 00Z; all 1,395 were done at 16:26Z 6 Dec, including the 30 new members of 00Z 5 Dec, 12Z 5 Dec and 00Z 6 Dec
    and the retried 15 Nov 12Z `gfs-hernmynn`. The 12Z 6 Dec cycle (10 members) followed at 22:49Z. At 12:15Z 7 Dec the
    plan has 135 cycles / 1,415 members; the ten members of 00Z 7 Dec are not run yet. Controller heartbeat 12:45Z 7 Dec.
- **Ops soil patch: still not applied; approval status to be confirmed by Steve.** `ops/member.py` is unchanged
  since 4 Dec, there is no `member.py.bak.*-soil`, and no 7 Dec `done.json` has `soil_days`. The 2026-12-05 entry and
  `PLAN.md` still call the patch "approved"; that wording is left as is until Steve confirms.
- **Runtime / resources:** hindcast workers `wrfh_r5hcw` on `node`, 1 node × 20 ranks each; about 2 min per member
  (forcing 17–61 s, model 74–95 s). No calibration jobs.
- **Next:**
  - run the 00Z 7 Dec hindcast members and hand the record to Deffi;
  - Steve to confirm the soil patch; if confirmed, apply it between WRF-Hydro runs;
  - `reanalysis.py extend` to keep the river record current (still ends 3 Dec);
  - a better reservoir release (CELEC real-time feed or a refit aimed at wet-year peaks).
- **Files:** `steps/15_r5v4cap_runs/hindcast/hindcast.py` (synced); `steps/15_r5v4cap_runs/README.md` and `PLAN.md`
  describe the radiation fill. `sync.sh` unchanged.

## 2026-12-06 12:50Z: no calibration runs; weekly rain-correction (QM) table retrained; soil patch still not applied

- **What:** the update since 9f48bf5 (5 Dec, entry time 14:00Z). `sync.sh` found nothing to copy: no mapped script,
  patch or result changed upstream.
  - **Calibration and testing: nothing ran in the last 24 h.** `calib5/dds_log.csv` (30 Nov 11:50Z) and
    `best_params.json` (1 Dec 01:47Z) are unchanged, the newest `calib5/logs/*.out` are still the 4 Dec 03:3xZ
    validation seasons, there is no new `score.json` under `calib5/` or `calib6/`, and no `calib*/README.md` or
    `calib5/DESIGN.md` changed. No DDS is running. The candidate set stays round 5 + v4cap (10-season KGE 0.622).
  - **Production code:** no file in `wrfhydro/ops/` changed (`member.py`, `common.py`, `products.py`, `rundir.py`,
    `wrfh_ops.py` and `README.md` are from 4 Dec 12:36Z, `publish.sh` from 5 Dec 04:24Z). The only change is the QM
    table below, which the ops controller retrains by itself once the current table is more than 7 days old.
- **QM table retrained** (`ops/qm_pooled.py`, job 1262371, submitted 16:57Z, trained 16:58Z 5 Dec, 1.9 min).
  - **Training set:** 131 cycles, 2026100100 – 2026120500, **1,375 runs**, 675 cells, lead bands 1–24, 25–48 and
    49–84 h; truth is the gauge-scaled PARDIG. The previous table (28 Nov) had 117 cycles and 1,195 runs.
  - **Choice:** `pooled` again (one table per lead band for all members), version `pooled-20261205`.
  - **In use from the 12Z 5 Dec cycle:** the QM members of 12Z and 18Z 5 Dec and 00Z and 06Z 6 Dec carry
    `pooled-20261205` in `done.json`; 00Z and 06Z 5 Dec still used `pooled-20261128`.
- **Result** (leave-blocks-out validation in `ops/qm/validation_20261205.json`; aggregate scores only):

  | Rain | Volume ratio 1–24 h | 25–48 h | 49–84 h | Frequency bias ≥ 10 mm/h, 1–24 h | Mean cell Brier |
  |---|---|---|---|---|---|
  | Raw members | 1.44 | 1.51 | 1.37 | 2.35 | 0.1348 |
  | Pooled QM (used) | 1.00 | 1.00 | 1.00 | 1.00 | 0.1227 |
  | Per-driver QM | 1.00 | 1.03 | 0.99 | 1.00 | 0.1225 |

  Brier skill score of the pooled-QM day-1 probabilities against climatology: 0.120 (≥ 10 mm/day), 0.057 (≥ 25 mm/day),
  −0.123 (≥ 50 mm/day); raw: 0.105, −0.052, −0.528. The raw members' volume excess is a little smaller than in the 28 Nov
  training (1.51 / 1.60 / 1.47), and the heaviest daily threshold still has no skill after correction.
- **Operations, 12Z 5 Dec – 06Z 6 Dec:** all four cycles finished with `dam_rule: v4cap` on every member (20 member
  variants at 00/12Z, 2 at 06/18Z). The analysis is current to 6 Dec 00Z (`analysis/status.json` ok, 07:44Z 6 Dec).
- **Ops soil patch: still not applied; approval status to be confirmed by Steve.** `ops/member.py` is unchanged since
  4 Dec, a reverse dry run of `ops_patch_soil.diff` does not match it, there is no `member.py.bak.20261205-soil`, and
  no `done.json` has `soil_days`. The live soil README (13:36Z 5 Dec) records an approval relayed through the
  coordinating agent and says that the edit to `ops/` was refused by a permission check. The 5 Dec entry below and
  `PLAN.md` call the patch "approved"; treat that as unconfirmed until Steve confirms it directly.
- **Member-forecast hindcast `hindcast_r5v4cap`: no progress.** The last member finished at 06:27Z 5 Dec. The plan
  (regenerated 12:07Z 6 Dec) now has 133 cycles and 1,395 members, to 2026120600: 1,335 done, 30 not yet run (the ten
  members each of 00Z 5 Dec, 12Z 5 Dec and 00Z 6 Dec), and the same 30 failures as yesterday (29 MPAS members of
  20–26 Nov without radiation fields, and 15 Nov 12Z `gfs-hernmynn`). The controller is alive (heartbeat 12:37Z 6 Dec,
  next job pending); why it has not started the new cycles was not determined.
- **Runtime / resources:** QM retrain 1 job × 1.9 min. No calibration jobs.
- **Next:**
  - Steve to confirm the soil patch; if confirmed, apply it between WRF-Hydro runs and check `soil_daily.npz` and
    `soil_days` on the next cycle;
  - find out why the member hindcast is idle, run the 30 new members, retry `gfs-hernmynn`, and decide what to do with
    the MPAS members that lack radiation; hand the record to Deffi;
  - `reanalysis.py extend` to keep the river record current;
  - a better reservoir release (CELEC real-time feed or a refit aimed at wet-year peaks).
- **Files:** nothing new in the repository; `sync.sh` unchanged. `ops/qm/` (tables and validation JSON) and the rest of
  the ops tree stay on keeling.

## 2026-12-05 14:00Z: river reanalysis and climatology done; Tablero rivers on WRF-Hydro; member hindcast nearly done; soil-moisture climatology built

- **What:** the update since 918e56b (4 Dec 12:49Z).
  - **Calibration trees:** no new DDS work. `calib5/dds_log.csv` (30 Nov 05:50 CST) and `best_params.json` are
    unchanged, the newest `calib5/logs/*.out` are the 4 Dec validation seasons already reported, there is no new
    `score.json` anywhere under `wrfhydro/`, and no `calib*/README.md` changed.
  - **Production:** unchanged configuration (round 5 + rri4 + v4cap). The code in `ops/` did not change after the 4 Dec
    06/18Z edits. Only `ops/publish.sh` changed (5 Dec ~04:24Z): it now also copies the WRF-Hydro product store to the
    production Tablero (backup `publish.sh.pre-wrfh-promote-20261205`; Steve: "roll this over to operational").
- **River reanalysis `reanalysis_r5v4cap` done** (12 chained jobs, 1257781 → 1258783, 12:50Z → 23:32Z 4 Dec).
  - **Segments:** p0 (cold-start spin-up), p1 (2016 again), y2017 … y2025, y2026 to 4 Dec 00Z; about 2,900–3,300 s of
    model time per year on 1 node × 20 ranks. Output: 3,989 flow days, 2 Jan 2016 – 3 Dec 2026, 3,128 reaches.
  - **Climatology** (`clim/clim.py`, job 1259678, 23:34Z 4 Dec): per-reach percentiles and Gumbel 2/5/10-year levels,
    baseline 2017–2025 (water years). `clim/clim_hourly.py` (5 Dec 13:37Z, job 1261895; Steve: compare the hourly forecast
    peak with percentiles of hourly flow) adds hourly-flow percentiles per reach, overall and by month.
  - **Against the La Capilla gauge** (CELEC read in place; aggregate scores only), daily means:

    | Period | Days | Volume ratio (sim/obs) | r | KGE |
    |---|---|---|---|---|
    | All, 2016 – 3 Dec 2026 | 3,888 | 1.13 | 0.85 | 0.75 |
    | Best year (2017) | 365 | 1.05 | 0.89 | 0.85 |
    | Worst year (2025) | 365 | 1.31 | 0.95 | 0.38 |

    Yearly KGE is 0.58–0.85 in 2017–2024 and 2026 (spin-up 2016: 0.46).
  - **Return levels are high.** At La Capilla the reanalysis's 2/5/10-year Gumbel levels are **1.6–1.8×** the gauge's
    (gauge Gumbel on daily annual maxima) on daily means, and **1.9–2.3×** on hourly peaks. This matches the known
    wet-year peak weakness of round 5 + v4cap. Since the Tablero compares forecasts with the model's own climatology,
    this bias largely cancels there; model flows should not be compared with gauge return periods.
  - Flags in `clim/sanity.json`: 48 reaches dam-affected, 980 of 3,128 flagged unstable (the leave-one-out
    Gumbel 10-year level moves by more than 25 %, or L2 ≤ 0); none has fewer than 8 annual maxima.
- **Tablero:** the production Tablero now shows WRF-Hydro rivers (help text: experimental, run on each member's
  corrected rain). "Estado del río" and the return period compare the most likely peak of the day (median across members
  of the hourly peaks) with WRF-Hydro's climatology, with the 9-year caveat stated. Inundation stays WRF-RRI Hydro.
- **Member-forecast hindcast `hindcast_r5v4cap`** (Deffi's RRI coupling): the member controller started at 23:20Z
  4 Dec (workers 1258910 … 1261067, at most 4 at a time).
  - **Plan:** 131 cycles, 1,375 members (00/12Z from 2026100100; the plan now runs to 2026120500).
  - **Status at 13:45Z 5 Dec:** 1,335 members done, 30 failed, 10 (00Z 5 Dec) not yet run; the controller is waiting
    on its next start time.
  - **Failures:** 29 MPAS members from 20–26 Nov (`*-mpascp`, one `icon-mpasmr`) stop at forcing with `GLW` or `SWDOWN`
    not found: their converted MPAS output lacks the radiation fields. One, 15 Nov 12Z `gfs-hernmynn`, failed at MPI
    start-up (`rc 255`, Slurm bootstrap could not launch on a remote host); it is a retry candidate.
  - **Analysis sanity** (`sanity_lacapilla.csv`, 4 Dec 12:50Z): over the 51 days 14 Oct – 3 Dec that overlap the
    production analysis, the r5v4cap analysis's La Capilla daily flow averages **1.32×** production's (r 0.90). The two
    differ in rain until 28 Nov (regional PARDIG here, ops PARDIG there) and in the dam rule until 4 Dec.
- **Soil-moisture rerun `reanalysis_r5v4cap_soil`** (Steve: "rerun the climatology for soil moisture, to permit
  computing the anomaly from the daily mean").
  - **Design:** the same segments from the same restarts, with LDASOUT every 3 h and CHRTOUT off; SOIL_M is reduced to
    daily means (03Z – 24Z, 8 instants) while the model runs. 3-hourly vs hourly changes daily means by 0.0003 m³/m³ on
    average.
  - **Reproduction:** every segment checks the gauge-point output against the river reanalysis: bit-identical at all 7
    gauges, every hour (61,320 points a year, 0 error beyond print rounding, La Capilla included).
  - **Runs:** test job 1260692 (04:45Z 5 Dec), then s2016 and y2017 … y2026 (jobs 1260739 … 1261211, about 3,900–4,300 s
    each, 04:54Z → 08:42Z). `daily/<year>.npz` about 48 MB a year.
  - **Climatology** (`clim/soil_clim.py`, job 1261421, 09:15Z): day-of-year mean (±15-day window) and standard deviation,
    and monthly P10/P50/P90 for top 10 cm, root zone (0–100 cm) and their saturation, on the 1 km grid, 2017–2025.
    Domain-mean top-10 cm runs from 0.20 m³/m³ (September) to 0.32 (March); root-zone saturation 0.68–0.86.
  - **Finding: a mid-year restart is not exact below Daule-Peripa.** A 3-day test started from the 5 Oct 2026 daily
    restart matched the river run at gauges not downstream of the dam, but La Capilla and the other downstream gauges
    differed by up to 40 m³/s from the first hour. The dam rule's 7-day inflow window is not stored in the restart, so
    the rule restarts with an empty window. All segments therefore start at the original 1 Jan starts.
  - **Porosity:** Noah-MP forces SMCMAX = 0.45 at urban cells (IMPERV_OPTION = 9); using that effective porosity keeps
    saturation ≤ 1.0 (it reached 1.17 at 62 urban cells otherwise).
  - **Ops patch: prepared, not applied.** `ops_patch_soil.diff` makes each forecast member write `soil_daily.npz` with
    the same daily means (3-hourly output, about 1 s of model time). Steve approved it ~13:35Z 5 Dec, but the edit to
    `ops/` was refused by a permission check. At 13:45Z `ops/member.py` was unchanged since 4 Dec and there was no
    `member.py.bak.20261205-soil`.
- **Runtime / resources:** reanalysis 12 jobs × ~50–55 min; soil rerun 12 jobs × ~65–72 min (up to 4 at a time); member
  hindcast up to 4 workers × 1 node × 20 ranks, about 40 s of model time per member; all on `node`.
- **Next:**
  - apply the ops soil patch between WRF-Hydro runs, then check `soil_daily.npz` and `soil_days` on the next cycle;
  - finish the member hindcast (00Z 5 Dec), retry the `gfs-hernmynn` member, and decide what to do with the MPAS
    members that lack radiation; hand the record to Deffi;
  - `reanalysis.py extend` to keep the river record current;
  - a better reservoir release (CELEC real-time feed or a refit aimed at wet-year peaks).
- **Files:** new `steps/15_r5v4cap_runs/reanalysis/clim_hourly.py` and `steps/15_r5v4cap_runs/soil/` (`soil.py`,
  `job.sh`, `test.sh`, `soil_clim.py`, `ops_patch_soil.diff`); MAP lines added to `sync.sh`. The outputs (`flow/`,
  `clim/*.npz`, `sanity.json`, `lacapilla.csv`, `daily/*.npz`, `soil_clim.npz`, `sanity_lacapilla.csv`) stay on keeling.

## 2026-12-04 13:00Z: round 5 + v4cap wins the 10-season validation; operations switched to it; 06/18Z WRF-Hydro; river reanalysis set up

- **What:** the update since 9fdec20 (3 Dec 19:33Z).
  - **Decided by Steve:** run the operational round-5 parameters on the same 10-season bar ("yes"), then keep round 5
    with v4cap, drop calib5 `it010_0`, rebuild Deffi's hindcast on round 5 + v4cap, and run a continuous river
    reanalysis ("Just do the hindcast on rivers").
  - **Calibration trees:** no new DDS work. `calib5/dds_log.csv` and `best_params.json` are unchanged since 30 Nov, and
    there is no new `score.json` from a DDS. The `calib5/logs/season{2,4}-12561xx–12563xx.out` files of 4 Dec 02–03Z are
    the 20 validation seasons below.
- **Round 5 on the 10-season validation** (`calib5/validation_dds3/`, RESULTS.md "Update 2026-12-04").
  - **Sets:** two new ones, both on the round-5 domain (`calib4/domains/full_pd_c4r5` = ops `common.DOMAIN`).
    - `r5_rule`: build rri2 with the flood_v3 rule.
    - `r5_v4cap`: build rri4 with `reservoir_rule_refit_cap.txt`.
    - Same as the other sets: `make_run5.py` cold start, S0_clim reservoir, `pardigreg22` forcing.
  - **Jobs:** 20 seasons, 1256193–1256323, submitted 02:11Z and 02:54Z 4 Dec.
  - **Code:** `validate.py` and `analyze.py` gained the two sets (live backups `*.pre-r5-20261204`; synced).
  - **Result:** La Capilla Jan–May KGE (`table_pivot.csv`):

  | Season | Role | r5_v4cap | r5_rule | it010_0_v4cap | it010_0_rule | WRF-RRI Hydro |
  |---|---|---|---|---|---|---|
  | 2017 | valid | 0.752 | 0.660 | 0.698 | 0.637 | 0.648 |
  | 2018 | valid | 0.400 | 0.400 | 0.215 | 0.205 | 0.253 |
  | 2019 | calib | 0.589 | 0.581 | 0.604 | 0.547 | 0.628 |
  | 2020 | valid | 0.649 | 0.577 | 0.404 | 0.387 | 0.499 |
  | 2021 | calib | 0.666 | 0.631 | 0.488 | 0.462 | 0.580 |
  | 2022 | valid | 0.548 | 0.523 | 0.557 | 0.542 | 0.447 |
  | 2023 | calib | 0.667 | 0.595 | 0.748 | 0.650 | 0.395 |
  | 2024 | valid | 0.755 | 0.498 | 0.534 | 0.222 | 0.414 |
  | 2025 | calib | 0.556 | 0.479 | 0.597 | 0.520 | 0.361 |
  | 2026 | test | 0.636 | 0.636 | 0.560 | 0.550 | – |
  | **Mean, all 10** | | **0.622** | 0.558 | 0.540 | 0.472 | 0.469 (9 seasons) |

  - **Means by role** (`summary_by_role.csv`, calibration / validation / test):

    | Set | Calibration | Validation | Test |
    |---|---|---|---|
    | r5_v4cap | 0.619 | 0.621 | 0.636 |
    | r5_rule | 0.572 | 0.532 | 0.636 |
    | it010_0_v4cap | 0.610 | 0.482 | 0.560 |

    - Round 5 scores as well out of sample as in the calibration seasons. Its parameters were not fit to these seasons.
  - **WRF-RRI Hydro:** its hindcast now covers 2021 and 2022 as well, 9 seasons in all. Its mean is 0.469, against
    r5_v4cap 0.620 on the same 9 seasons. On the earlier 7 (2017–20, 2023–25) it is 0.457 against 0.624.
  - **Natural inflow KGE** (calibration / validation / test):
    - round 5: 0.83 / 0.79 / 0.85;
    - it010_0: 0.80 / 0.75 / 0.88.
  - **Volume bias** (r5_v4cap): 1.09–1.23.
  - **Reservoir level RMSE** (r5_v4cap, same order): 0.90 / 1.39 / 1.35 m. That is better than r5_rule (1.34 / 1.83 / 2.37 m).
  - **Head to head:** r5_v4cap beats it010_0_v4cap in **6 of 10 seasons**; it loses 2019, 2022, 2023 and 2025.
    - Against r5_rule it is higher in 8 seasons. 2018 and 2026 are ties at three decimals.
    - *RESULTS.md says "wins 8 of 10 seasons vs it010_0_v4cap"; the table gives 6 of 10.*
  - **Weakness: wet-year peaks.** The max-flow ratio (simulated/observed) of r5_v4cap is 2.46 in 2023 and 2.00 in
    2025, against 1.80 and 1.52 for it010_0_v4cap.
  - **Conclusion:** keep the round-5 parameters; calib5 `it010_0` is dropped as the candidate set. v4cap on round 5 is
    the chosen configuration, and it is what operations already run (below).
- **Operations switched to round 5 + v4cap** (`wrfhydro/ops`, ~11:25Z 4 Dec, `ops/switch_v4cap.sh`).
  - `common.py` now has the round-5 `DOMAIN` (unchanged), `EXE` = build rri4, and `RULE` = `ops/rule/reservoir_rule_v4cap.txt`.
    The rule file is byte-identical to `steps/14_dam_rule_refit/reservoir_rule_refit_cap.txt` (md5 a16bbddf…).
  - **Why the 3 Dec switch did nothing:** `switch_v4cap.sh` used `#` as the sed delimiter. The replacement text holds
    `#` comments, so the `EXE` and `RULE` lines were never rewritten. The delimiter is now `|` (backup
    `switch_v4cap.sh.bak.20261204-sed`). Lesson: check `common.py` (or a member's `dam_rule`) after any scripted switch.
  - The 00Z 4 Dec cycle (10/10 members by 11:01Z) still ran on flood_v3. The 06Z 4 Dec `gfs-arg` member is the first on
    v4cap; its `done.json` has `dam_rule: v4cap`.
- **The v4cap side-by-side trial is stopped** (`wrfhydro/ops_trial_v4cap/STOP`, 11:25Z).
  - **Coverage:** `summary.csv` has 12 cycles. The 8 like-for-like ones run from 12Z 30 Nov to 00Z 4 Dec.
  - **Over those 8** (trial − production, ensemble means over the forecast):
    - La Capilla peak: −24.4 to +11.9 m³/s, always at the same lead time;
    - mean dam release: −0.4 to +18.8 m³/s (+3 to +19 in every cycle except 12Z 1 Dec);
    - end level: −0.010 to +0.004 m.
  - Forcing matched in every cycle. No observed scoring (no CELEC days in the window).
- **06Z and 18Z cycles** (Steve: "add wrf hydro to the 06 and 18z cycles"; `ops/README.md`, backups `*.bak.20261204-0618`).
  - **What runs:** at 06/18Z WRF-Hydro runs the new `gfs-arg` member (pooled QM and raw). It is published with the 10
    members of the previous 00/12Z cycle as an 11-member time-lagged ensemble, as the rest of the Ecuador products do.
  - **Start state:** the same analysis restart and RRI reservoir state as the lagged members.
  - **Where it shows:** /hidro/ only. It is not mirrored to the tablero, and RRI has no 06/18Z run.
  - **Status:** live from 2026120406. That cycle finished at 12:43Z with 11 members (11 raw). The test run reproduced the
    trial's 00Z `gfs-arg` exactly.
  - *The agent doing this work may still be finishing documentation or checks.*
- **The calib5 + v4cap shadow chain is paused** (`wrfhydro/ops_shadow_c5v4`, built 3–4 Dec, test pages only).
  - **What it ran:** the calib5 `it010_0` domain with rri4 + v4cap on every production cycle. It had its own spin-up on `pardigreg22_2026`.
  - **Peaks:** the first cycle, 12Z 3 Dec, put the La Capilla peak at 1,562 m³/s against production's 1,285
    (`compare.csv`). 00Z 4 Dec (9 members): 1,384 against 1,164.
  - **Its hindcast from 1 Oct** ran 12 members of 2026100100 before it was stopped. Over the 50 days that overlap the
    production analysis (14 Oct – 2 Dec), its daily La Capilla flow averaged **1.37×** production's (r 0.67,
    `hindcast/sanity_lacapilla.csv`).
  - **Stopped:** `hindcast/STOP` at 03:34Z 4 Dec and `STOP` at 11:10Z 4 Dec. It is kept for comparison only.
- **New runs on round 5 + v4cap (step 15, scripts now synced):**
  - **`wrfhydro/hindcast_r5v4cap/`**, for Deffi's RRI coupling: the same configuration as production; rain is
    `pardigreg22_2026` to 28 Nov, then the ops forcing.
    - **Analysis:** job 1257528 COMPLETED (57 min). Seg 1, the 23 Nov 2025 seed to 1 Oct, took 2,706 s. Seg 2, 1 Oct to
      4 Dec 00Z, took 693 s: 64 flow days and 66 restarts.
    - **Not yet:** `hindcast.py sanity` has not been run (no `sanity_lacapilla.csv`). The 1,345 member forecasts are
      not approved.
  - **`wrfhydro/reanalysis_r5v4cap/`**, a continuous 2016 → now river reanalysis on regional gauge-scaled PARDIG.
    - **Purpose:** model-native percentiles and 2/5/10-year return levels per reach (baseline 2017–2025, water years).
    - **Status:** the forcing set was assembled at 11:32Z (`pardigreg22_1617` / `_1725` / `_2026`, then ops forcing).
      **Not started:** no Slurm job, no segment done (`state/` empty).
- **Runtime / resources:**
  - validation: 20 season jobs, 1 node × 20 ranks each;
  - hindcast analysis: 1 node, 57 min;
  - 06Z production member: about 85 s per variant.
- **Next:**
  - start the reanalysis chain (Steve), then `clim.py` for the river climatology;
  - run `hindcast.py sanity` and hand the 1 Oct record to Deffi;
  - observed scoring of v4cap forecasts once CELEC data after early November arrive;
  - a better reservoir release: the CELEC real-time feed, or a rule refit aimed at wet-year peaks.
- **Files:**
  - new `steps/15_r5v4cap_runs/` with the hindcast and reanalysis scripts (MAP lines added to `sync.sh`);
  - `steps/13_comparison/validation_dds3/{validate,analyze}.py` and `kge_bars.png` re-synced.
  - The shadow chain, the trial and the ops tree are not copied; their tables stay on keeling.

## 2026-12-03 (evening): dam rule switch to v4cap
- Steve approved switching WRF-Hydro operations to the `v4cap` Daule-Peripa rule (rri4 build), citing a wet
  year. The switch is scheduled between the 12Z 3 Dec and 00Z 4 Dec cycles; rollback script kept. Write-up with the
  validation table, the reservoir-realism trade-off and the ops trial: `notes/2026-12-03-dam-rule-v4cap.md`.
- The trial comparison now aligns members on common hours (the 12Z 1 Dec crash is fixed and that cycle is compared).
- Trial cycles before 00Z 30 Nov were backfilled but are not like-for-like (production ran them on the pre-c4r5 domain
  and from restarts rebuilt on 29 Nov 21:09Z); they are excluded.

## 2026-12-03 12:50Z: v4cap ops trial running (4 cycles compared); production caught up after a Slurm hold; coastline-channel test dropped

- **What:** the update since b9b0f0d (2 Dec 12:48Z). There were no calibration runs: `calib5/dds_log.csv` and
  `calib5/logs/` are unchanged since 30 Nov and 1 Dec, there is no new `score.json`, and `calib6` is unchanged.
  `sync.sh` copied nothing. The only calibration-tree change is a new section at the end of `calib5/DESIGN.md`, which
  records the start of the trial.
- **v4cap side-by-side ops trial** (Steve: "the side-by-side trial of the v4cap dam rule"; step 5 of `SCREEN.md` §6).
  - **Setup:** started 2 Dec 15:56Z in `wrfhydro/ops_trial_v4cap/`. Every regular production member is rerun on
    build `v5.4.0-spatial-rri4` with `reservoir_rule_v4cap.txt`.
  - **Shared with production:** domain c4r5, the analysis restart, RRI's reservoir start (`init_storage_m3` +
    `init_hist`), the pinned QM table and the forcing chain.
  - **Not run:** raw-rain twins. **Not published:** nothing from the trial is written to the web.
  - **How it runs:** controller `wrfh_trial` every 15 min; worker `wrfh_trialw` on 1 node with 20 ranks, about 11 min
    per 10-member cycle. Kill switch: `STOP` (not present).
  - **Test cycle 2026120200 (job 1251818):** the controls (rri2 + production rule) reproduce production's `flow.npz`
    exactly, and the production manifests are unchanged before and after.
  - **Comparison by cycle** (`summary.csv`; ensemble mean over the 82 h forecast window; production → trial):

    | Cycle | Members | La Capilla peak (m³/s) | Δ peak | Release mean (m³/s) | Release max | Level end (m) | Spill h |
    |---|---|---|---|---|---|---|---|
    | 2026120100 | 10 | 978 → 986 | +8 | 420 → 427 | 425 → 436 | 83.995 → 83.985 | 72 → 82 |
    | 2026120200 | 10 | 1,276 → 1,251 | −24 | 493 → 498 | 505 → 523 | 84.185 → 84.188 | 82 → 82 |
    | 2026120212 | 10 | 1,162 → 1,141 | −21 | 488 → 495 | 494 → 505 | 84.162 → 84.165 | 82 → 82 |
    | 2026120300 | 9 | 1,055 → 1,043 | −13 | 484 → 495 | 493 → 503 | 84.124 → 84.124 | 82 → 82 |

    - The peak lead time is unchanged in every cycle.
    - `same_forcing` is True in every cycle and `reaches_differ_outside_dam` is 0. In every member, the 36 reaches that
      change all lie within the 48 dam and downstream rows.
    - Levels stay at 83.98–84.19 m, inside the 70–85.5 m sanity band.
    - **CELEC days: 0.** The keeling CELEC file ends 2026-11-04, so nothing can be scored against observations yet.
  - **2026120112:** all 10 members ran and passed the checks, but the comparison step failed (job 1251855) with a
    `ValueError` in `trial.py _ens`, because the members' series have different lengths. The cycle has no
    `compare.csv` and no summary row. It is not yet fixed, and it does not affect the members or production.
  - **Promotion criteria** (trial README; Steve decides):
    - ≥ 8–10 cycles, preferably including a wet spell;
    - La Capilla no worse;
    - sane levels and releases;
    - zero cases of mismatched forcing or flow changes outside the dam reaches;
    - Steve's `SCREEN.md` §6.1 decisions.
  - **Status:** 4 of the 8–10 cycles needed have been compared.
- **Operations** (`wrfhydro/ops/logs/wrfh_ops.log`, round 5, unchanged):
  - **12Z 2 Dec:**
    - Members 1–2 (GFS) finished at 17:54Z.
    - Controller job 1252077 (`wrfh_ctl`), submitted at about 18:34Z, then sat in a Slurm hold until 00:29Z 3 Dec.
      sacct records the reason as `JobHeldUser`. The hold was reported as "user env retrieval failed" and released
      by Steve, but these logs do not show that message.
    - Catch-up worker 1253002 then ran the other 8 members and 8 raw twins at 00:29–00:48Z. The cycle finished 10/10
      about 6.5 h late, with inundation, the tablero-test publish and the /hidro/ deploy OK.
    - The trial waited for production and finished its own 12Z 2 Dec run at 00:53Z.
  - **00Z 3 Dec:**
    - 9/10 members and 9/10 raw at 05:58–10:47Z; `ifs-mpascp` had not arrived at 12:45Z.
    - The trial gate closed once while production was pending (10:24Z), as designed.
  - **Analysis:** advanced 2 Dec → 3 Dec at 07:38Z (rain 16.6 mm, model 13 s).
- **Tested, not adopted: extending the model channels to the HydroSHEDS coastline** (`wrfhydro/domain_coastfix`).
  - The model river network already ends at the model sea mask.
  - Burning extra channels to the coast broke the routing topology: WRF-Hydro stopped with a `READ_ROUTEDIM` error.
  - The test copy was deleted on 3 Dec. The production domain `calib4/domains/full_pd_c4r5` is untouched (files dated
    29 Nov).
  - The plan does not change.
- **Next:** let the trial reach ≥ 8–10 cycles and then decide on promotion (Steve). Fix the comparison of mixed-length
  members in `trial.py` so that 2026120112 gets a row. Score against CELEC once a newer file arrives.
- **Files:** live `wrfhydro/ops_trial_v4cap/` (README.md, trial.py, ctl.sh, job.sh, summary.csv). It is not yet in
  `sync.sh`.

## 2026-12-02 12:50Z: no calibration changes; operations ran the 12Z 1 Dec and 00Z 2 Dec cycles

- **What:** a routine check since the last update (03:25Z). No calibration runs, no new `score.json`, and no changes in
  `calib5` (DDS logs, `dam_refit/`, `validation_dds3/`), `calib6` or the calibration READMEs. `sync.sh` copied nothing.
  The `v4cap` ops trial still awaits Steve's decision.
- **Operations** (`wrfhydro/ops/logs/wrfh_ops.log`, round 5, unchanged):
  - 12Z 1 Dec: 10/10 members and 10/10 raw, products done 01:26Z 2 Dec.
  - 00Z 2 Dec: 10/10 members and 10/10 raw, 05:45–10:58Z, about 1 min per member. Inundation, the tablero-test publish
    and the /hidro/ viewer deploy all returned OK at each step.
  - The analysis advanced 1 Dec → 2 Dec at 07:37Z (rain 9.7 mm, model 14 s).
  - No errors since 28 Nov.
- **Next:** unchanged (the side-by-side ops trial of rri4 + `v4cap`, awaiting Steve).
- **Files:** none new.

## 2026-12-01 19:20Z: the refit Daule-Peripa release rule in WRF-Hydro; the capped, one-sided variant `v4cap` passes

- **What:** the coupled test of the offline refit (Steve: "go ahead with the wrf-hydro stuff"), then a capped-ceiling
  screen (Steve: "Should I run the capped-ceiling screen? yes"). Operations, the shared source tree and the rri2 build
  are untouched, and no rule was installed anywhere live.
  - **Build `v5.4.0-spatial-rri4`** (`build_rri4.sh`, Slurm jobs 1248086 and, after the new key, 1248494 on `node`) from a
    *copy* of the source tree (`src_rri4`). It adds the flood_v4 keys `target_level` and `level_response`, then the
    optional `level_response_below` (one-sided response). Without the keys, rri4 reproduces rri2 byte for byte (2019
    season, `frxst_pts_out.txt`). The module matches `rule_mirror.py` / `asym.py` within 2 × 10⁻⁴ m³/s.
  - **Coupled sets** (`run_season5d.sh` through `validate.py`; the same pardigreg22 forcing, dry cold start, S0_clim and
    `it010_0` domain as the rule runs): `it010_0_k20`, `it010_0_k142` and `it010_0_v4cap`, 10 seasons each. v4cap ran as
    10 jobs (1248503–1248514), 33–55 min each. The v4 keys were logged in every run.
  - **Offline screen** (`screen.py`, anchored on the coupled k20 runs; it reproduces the coupled rule and k142 sets within
    0.010 per season). A cap alone or the one-sided response alone fails on 2022. Refits with the cap fixed were worse
    (validation mean 0.32–0.41; `fit_cap.py`, job 1248490). The cap plus the one-sided response passes over rmax
    375–460 × k_up 20–100.
  - **Chosen `v4cap`**: the k20 parameters with rmax 410 m³/s (CELEC turbine capacity), `level_response 50` above the
    target and `level_response_below 0` (never cut the release below the target).
- **Result** (La Capilla, 1 Jan – 31 May, local days, KGE):

  | Rule | Validation mean (5) | Calibration mean (4) | 2026 test | All 10 | 2018 | 2022 | RRI's 7 seasons |
  |---|---|---|---|---|---|---|---|
  | current flood_v3 | 0.399 | 0.545 | 0.550 | 0.472 | 0.205 | 0.542 | 0.453 |
  | flood_v4 k = 20 | 0.446 | 0.598 | 0.648 | 0.527 | 0.179 | **0.427** | 0.524 |
  | flood_v4 k = 142 | 0.332 | 0.531 | 0.812 | 0.460 | 0.057 | 0.136 | 0.455 |
  | **`v4cap`** | **0.482** | **0.609** | 0.560 | **0.540** | **0.215** | **0.557** | **0.543** |
  | WRF-RRI Hydro (CHIRPS) | | | | | 0.253 | – | 0.457 |

  - **Promotion bar** (validation mean ≥ 0.44; 2018 and 2022 drop ≤ 0.05 from the rule):
    - k20 **fails** on 2022 alone (0.427 vs 0.542). The late model inflow leaves the reservoir below the target in
      February, so k20 cuts the release; then the refit rmax of 587 m³/s passes the March peak.
    - k142 fails all three conditions.
    - **`v4cap` passes** with margins 0.042 / 0.060 / 0.065. The offline estimate was within 0.004 in every season.
  - `v4cap` beats the current rule in all 10 seasons. It is below k20 in 2020 (−0.03), 2021 (−0.04) and 2026 (−0.09).
  - **Reservoir vs CELEC** (Jan–May, means of 10 seasons; rule / k20 / v4cap):
    - release KGE 0.26 / 0.38 / 0.34;
    - level RMSE 1.55 / 1.25 / 1.49 m; v4cap level bias −0.72 m (−2.5 m in 2018);
    - spill hit rate 0.40 / 0.67 / 0.29. v4cap opens the spillway 4–12 weeks after CELEC, and not at all in 2018, 2020
      and 2026.
  - In short, v4cap improves the downstream flow at the cost of storage and spill timing. The model's late inflow is the
    reason both cannot be had together.
- **Runtime / resources:** 30 coupled seasons plus 2 regression seasons, 1 node (20 ranks, 48 GB) each, about 35–55 min;
  2 builds; offline fits and screens of 5–15 min.
- **Next (proposed, awaiting Steve):** **not installed in operations.** The proposed next step is an unpublished
  side-by-side ops trial: rri4 + `v4cap` in a separate test tree next to production, over at least one cycle (preferably a
  wet week). Before any switch, Steve has to accept the reservoir trade-off and the lower 2026 score. Never put the
  `v4cap` keys in front of rri2: it skips them silently and would run an untested rule.
- **Files:** live `calib5/dam_refit/` (`VALIDATION.md`, `SCREEN.md`), `calib5/run_season5d.sh`, `build/build_rri4.sh`,
  `src_rri4/`. New here: [step 14](steps/14_dam_rule_refit/) (the rule mirror, fit and screen scripts,
  `run_season5d.sh`, the three rule files, `fig_coupled_level.png`), `steps/03_model_build/build_rri4.sh` and
  `PATCHES_rri4.txt`, and `patches/module_rule_reservoir_rri4.patch`. All are in `sync.sh`. The updated
  `validate.py`, `analyze.py`, `kge_bars.png` and `lacapilla_2017_2026.png` are in step 13. The score tables, fits and
  write-ups stay on keeling (CELEC series and observed means).

## 2026-12-01 12:19Z: offline refit of the Daule-Peripa release rule

- **What:** step 1 of the dam plan, offline only (`calib5/dam_refit/`). Nothing was installed: round 5, flood_v3, the
  ops domains and the rri2/rri3 builds are untouched. A numba mirror of `module_rule_reservoir.F90` (`rule_mirror.py`)
  matches the compiled Fortran to 2 × 10⁻⁴ m³/s and 9 × 10⁻⁶ m. Fits are differential evolution with leave-one-year-out
  over 14 water years (2013–2026), Slurm jobs 1247812, 1247822, 1247830 on `node`, ~5–15 min each.
- **Diagnosis:** the current rule fails at the **seasonal** scale. It releases 70–80 m³/s too little in Nov–Jan, so the
  reservoir enters the wet season ~2.7 m too high, then spills when CELEC did not (2018, 2020, 2022, 2024) and releases an
  April flood pulse. Day-to-day dispatch is only ~7–12 % of the release variance (the weekly cycle < 1 %).
- **Proposed rule, flood_v4:** a monthly target level plus a linear response to the departure from it
  (`target_level`, `level_response`; k = 0 is flood_v3 exactly).
- **Result** (held-out, means over 14 seasons, Jan–May, observed inflow):

  | Rule | Release KGE | Level RMSE (m) | Spill hit rate |
  |---|---|---|---|
  | current flood_v3 | 0.25 | 2.11 | 0.46 |
  | flood_v3 form, refit | 0.30 | 1.79 | 0.73 |
  | **flood_v4, k = 20 (recommended)** | **0.34** | **1.43** | 0.67 |
  | flood_v4, k = 142 | 0.55 | 1.01 | 0.86 |

  **La Capilla Jan–May KGE, estimated** with the PARDIG calibration's model inflow (routing the new release onto the
  existing rule runs; not a WRF-Hydro run): current 0.47 → **k = 20: 0.53** (all 10 seasons), validation mean
  0.40 → **0.45**, 2026 test 0.55 → 0.64; observed release 0.62 / 0.55 / 0.87. k = 20 is better or equal in 8 of 10
  seasons (worse in 2018 −0.03, 2022 −0.11). The strong k = 142 rule fails with model inflow (0.45), because WRF-Hydro's
  natural inflow arrives late (Feb inflow 30–60 % of observed, Apr–May too high).
- **2017:** the observed-release run scored lower than the rule run (0.48 vs 0.64) because of compensating errors. The model
  misses the February 2017 flood, then the model reservoir reaches capacity under CELEC's release and spills for 40 days.
- **Next (proposed, not run):** apply the v4 module to a *copy* of the source tree, build `v5.4.0-spatial-rri4`, check the
  no-key bit-identity, rerun the 10 validation seasons with `reservoir_rule_refit.txt` (and `_k142`), and score with
  `analyze.py`. **Gate for operations:** validation-mean KGE beats 0.40 by ≥ 0.04 and 2018/2022 lose ≤ 0.05.
- **Files:** `calib5/dam_refit/RESULTS.md`, `reservoir_rule_refit.txt`, `fortran_check/module_rule_reservoir_v4.F90`.
  The scripts are not copied here yet; the tables and `eval_series.pkl` stay on keeling (CELEC series).

## 2026-12-01 ~12Z: validation of the PARDIG calibration; the dam rule is the bottleneck; dam-rule refit started

- **What:** the stage-2 best (`it010_0`) was run on every season 2017–2026, once with the dam on its **rule** (build rri2,
  the operational setup) and once with the **observed release** (rri3). It was compared with the archived rule-calibrated
  stage-2 best (`it006_2`), the RRI calibration's best on the rule, and WRF-RRI Hydro's own hindcast (CHIRPS v3 rain).
  Same `pardigreg22` forcing, dry cold start and S0_clim for every WRF-Hydro run. Finished ~05Z (DESIGN.md 05:00Z).
- **Result** (La Capilla, 1 Jan – 31 May, local days):

  | Season | Role | PARDIG `it010_0`, rule | `it010_0`, observed release | old stage 2 `it006_2`, rule | RRI calibration, rule | WRF-RRI Hydro (CHIRPS) |
  |---|---|---|---|---|---|---|
  | 2017 | valid | 0.636 | 0.482 | 0.662 | 0.616 | 0.648 |
  | 2018 | valid | 0.205 | 0.335 | 0.214 | 0.109 | 0.253 |
  | 2019 | calib | 0.547 | 0.618 | 0.488 | 0.533 | 0.628 |
  | 2020 | valid | 0.386 | 0.735 | 0.441 | 0.278 | 0.499 |
  | 2021 | calib | 0.461 | 0.731 | 0.467 | 0.363 | – |
  | 2022 | valid | 0.541 | 0.516 | 0.534 | 0.564 | – |
  | 2023 | calib | 0.649 | 0.669 | 0.610 | 0.745 | 0.395 |
  | 2024 | valid | 0.222 | 0.702 | 0.334 | 0.173 | 0.413 |
  | 2025 | calib | 0.519 | 0.489 | 0.504 | 0.579 | 0.360 |
  | 2026 | test | 0.549 | 0.873 | 0.549 | 0.501 | – |
  | **Mean calib / valid / test** | | 0.545 / **0.398** / 0.549 | 0.627 / **0.554** / **0.873** | 0.517 / 0.437 / 0.549 | 0.555 / 0.348 / 0.501 | |

  On the 7 seasons WRF-RRI Hydro has (2017–20, 2023–25): WRF-RRI Hydro 0.457, `it010_0` rule 0.452, `it006_2` rule 0.465,
  RRI calibration rule 0.441, `it010_0` observed release 0.576.
- **Findings:**
  1. With the dam on its rule, both calibrations and WRF-RRI Hydro are tied at about 0.45. `it010_0` has the smallest
     volume bias (β 1.0–1.1, WRF-RRI Hydro 1.05–1.55).
  2. Natural-inflow KGE is 0.69–0.88 in every season, but the rule's release correlates poorly with CELEC's in 2018, 2020
     and 2024 (r 0.01 in 2020, −0.49 in 2024). With the observed release the same parameters gain 0.15 in validation
     (2020 0.39 → 0.74, 2024 0.22 → 0.70, 2026 0.55 → 0.87).
  3. 2017 is the exception (observed release 0.48 < rule 0.64): the simulated reservoir reaches the 85 m capacity and
     spills either way. To be checked.
  4. Wet years remain flashy (2023/2025 peaks about 2× observed) whatever the release.
  5. Vinces cannot be scored after 2005 (no GRDC data on keeling).
- **Implication** (RESULTS.md): the next gain is in reservoir operation. Re-fit the release rule to CELEC 2013–2026 (or use
  forecast-informed releases). Round 5 stays in operations; `it010_0` is the candidate set once a better rule is tested.
- **Dam-rule refit:** started ~11:50Z offline in `calib5/dam_refit/`; finished 12:19Z (entry above).
- **Figures:** `steps/13_comparison/validation_dds3/kge_bars.png`, `lacapilla_2017_2026.png`.
- **Files:** `calib5/validation_dds3/` (`validate.py`, `analyze.py`, `years5_val.json`, RESULTS.md). The tables
  `table_lacapilla.csv` and `summary_by_role.csv` stay on keeling: they hold observed means and maxima.

## 2026-12-01 01:47Z: stage 2 of the PARDIG calibration finished (restart with the observed release)

- **What:** Steve, 30 Nov 19:00Z: *"stop stage 2 now and restart with the fixes"*. The restart ("dds3", jobs
  `wrfh_cal5M_*`, 19:00Z → 01:47Z) differs from the first stage-2 run in two ways:
  1. **Observed dam release during calibration:** new build `v5.4.0-spatial-rri3` with an optional rule-file key
     `release_series` (patch in `module_rule_reservoir.F90`). The model takes CELEC's daily release for the whole run
     instead of the flood_v3 rule; storage still updates and a full reservoir still spills. Without the key the build is
     bit-identical to rri2. The CELEC file is read in place and never leaves keeling. Validation uses the rule again.
  2. **A slower lower zone allowed:** ovrough range 0.2–15 (was 0.2–5), retdep 0.1–50 (was 0.1–20), and two new free
     lower-zone multipliers, LKSATFAC (0.01–10, log) and the groundwater-bucket exponent (1/3–8/3). 12 multipliers.
  Iteration 0: defaults, the archived best `it006_2`, and a "slow" variant of it. Seasons 2019/2021/2023/2025, `pardigreg22`.
- **Best objective by iteration:**

  | Iteration | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
  |---|---|---|---|---|---|---|---|---|---|---|---|
  | Best so far | 0.519 | 0.512 | 0.512 | 0.497 | 0.492 | 0.474 | 0.474 | 0.454 | 0.454 | 0.450 | **0.449** |

- **Result** (best set `it010_0`, observed release):

  | Target | Period | KGE | r | β | γ | NSE | Objective |
  |---|---|---|---|---|---|---|---|
  | La Capilla | 1 Jan – 31 May 2019 | 0.618 | 0.874 | 1.069 | 1.354 | 0.406 | 0.450 |
  | La Capilla | 1 Jan – 31 May 2021 | 0.731 | 0.750 | 1.060 | 1.078 | 0.382 | 0.287 |
  | La Capilla | 1 Jan – 31 May 2023 | 0.670 | 0.898 | 1.205 | 1.238 | 0.364 | 0.406 |
  | La Capilla | 1 Jan – 31 May 2025 | 0.490 | 0.852 | 1.300 | 1.385 | −0.436 | 0.653 |
  | **Mean** | | **0.627** | | | | | **0.449** |

  Natural-inflow check of the same runs: 0.747 / 0.834 / 0.788 / 0.835.
- **Best parameters** (multipliers, lower zone): refkdt 1.12, slope 5.08, bexp 0.462, smcmax 0.935, dksat 0.577,
  ovrough 0.253, retdep 0.291, mann 1.54, zmax 3.83, coeff 0.140, LKSATFAC 3.16, groundwater exponent 0.482.
  The search did not move to a "slow" overland set (ovrough and retdep stayed low); variability is still high (γ 1.08–1.39).
- **Runtime / resources:** 11 rounds of 12 jobs, ~37 min per round, ~6.8 h in total; 20 ranks, 48 GB, `node` partition.
- **First stage-2 run (on the dam rule):** started 30 Nov ~12:35Z, stopped at iteration 7, best `it006_2`, objective
  0.565; archived in `calib5/archive_stage2_rule_20261130/`.
- **Files:** `calib5/dds3_log.csv`, `evals3/`, `best_params.json` (keys `lower_obsrel*`). New in this repository:
  `steps/03_model_build/build_rri3.sh`, `steps/07_zones/apply_zone5b.py`, `steps/11_pardig_stage2_lower/`
  `run_season5c.sh`, `dds5_lower2.py`, `dds_launch5_lower2.sh` (MAP lines added to sync.sh); the patch is in
  `patches/` via sync.sh.

## 2026-11-30 17:30Z: sensitivity tests: why simulated La Capilla is too flashy

- **What:** three tests on the first stage-2 run's best at the time (`it002_0`), seasons 2019 and 2023, approved by Steve;
  the running calibration was not touched. (1) baseline and an rri3 regression; (2) a compound channel/floodplain on
  the lower-zone links (bankfull 1100 and 550 m³/s) and on all links; (3) the observed dam release.
- **Result** (La Capilla, 1 Jan – 31 May):

  | Run | 2019 KGE | r | γ | 2023 KGE | r | γ |
  |---|---|---|---|---|---|---|
  | Baseline | 0.476 | 0.693 | 1.415 | 0.604 | 0.815 | 1.293 |
  | Compound channel, lower zone, bankfull 1100 | 0.493 | 0.704 | 1.401 | 0.622 | 0.829 | 1.278 |
  | Compound channel, lower zone, bankfull 550 | 0.496 | 0.705 | 1.398 | 0.620 | 0.828 | 1.281 |
  | Compound channel, all links, bankfull 1100 | 0.494 | 0.705 | 1.401 | 0.634 | 0.836 | 1.268 |
  | Observed release | 0.482 | 0.878 | 1.503 | 0.639 | 0.874 | 1.294 |

  The rri3 build without the key reproduces rri2 byte for byte.
- **Findings:**
  - The compound channel/floodplain is worth only about **+0.02 KGE**: it cuts the largest peaks by ~10 %, whatever the
    bankfull flow or the scope. Muskingum-Cunge has no 2-D floodplain storage like RRI's.
  - The observed release **fixes timing** (2019 r 0.69 → 0.88), **not flashiness** (γ unchanged or worse).
  - The flashiness comes from the **runoff below the dam**: the increment La Capilla − release has γ 1.49 in 2019, and is
    too large in 2023 (β 1.33). These led to the stage-2 restart above.
- **Figure:** `steps/11_pardig_stage2_lower/sensitivity/hydrographs.png`.
- **Files:** `calib5/sensitivity/` (README, results.md). Scripts copied to `steps/11_pardig_stage2_lower/sensitivity/`;
  `results.csv` stays on keeling (observed means and maxima).

## 2026-11-30 12:52Z: the RRI calibration finished

- **What:** the DDS (`dds6.py 10 3`) completed iterations 0–10. Iterations 9 and 10 improved the best twice
  (0.713 → 0.707 → **0.695**, `it010_0`).
- **Result** (best set `it010_0`, GRDC, 1 Jan – 31 May):

  | Target | 2002 KGE | 2003 KGE |
  |---|---|---|
  | La Capilla (3844400) | 0.634 | 0.261 |
  | Vinces (3844450) | 0.423 | 0.316 |

  Mean KGE 0.408, minimum 0.261. Objective 1 − (0.7 min + 0.3 mean) = 0.695. WRF-RRI Hydro's own calibration
  scored 0.756 / 0.665 (La Capilla) and 0.798 / 0.625 (Vinces).
- **Best parameters** (multipliers, whole domain): refkdt 1.10, slope 8.84, bexp 0.951, smcmax 0.936, dksat 0.943,
  ovrough 0.228, retdep 0.441, mann 1.52, zmax 1.96, coeff 0.860; res_f0 0.310.
- **Validation:** in the table of the 1 Dec entry ("RRI calibration, rule"): validation mean 0.348, 2026 test 0.501.
- **Files:** `calib6/dds_log.csv`, `calib6/best_params.json`.

## 2026-11-30 11:50Z: stage 1 of the PARDIG calibration finished; stage 2 smoke season running

- **What:** the stage-1 DDS (10 rounds × 3 candidates × 4 seasons after iteration 0; 128 season jobs, none failed) ended
  at 11:50Z. The watcher `after_stage1.sh` confirmed iterations 0–10 complete, built `domains/upper_best` (zone ratios
  checked: refkdt 1.1654, Coeff 0.0956 inside, no change outside) and wrote `best_params.json`, then submitted the stage-2
  smoke season (2019, lower zone at defaults on upper_best, `pardigreg22_*`), job 1244838 at 11:54Z.
- **Best objective by iteration:**

  | Iteration | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
  |---|---|---|---|---|---|---|---|---|---|---|---|
  | Best so far | 0.291 | 0.291 | 0.291 | 0.291 | 0.289 | 0.280 | 0.276 | 0.276 | 0.247 | 0.243 | **0.242** |

  Iteration 0's best was `it000_c2best` (defaults 0.433). Most of the late gain came from a lower ovrough (1.22 → 0.45 → 0.28).
- **Result** (best set `it010_0`, natural inflow to Daule-Peripa, defaults in brackets):

  | Target | Period | KGE | r | β | γ | NSE | Objective |
  |---|---|---|---|---|---|---|---|
  | Natural inflow | 1 Jan – 31 May 2019 | 0.740 (0.523) | 0.782 | 0.936 | 1.126 | 0.529 | 0.360 (0.634) |
  | Natural inflow | 1 Jan – 31 May 2021 | 0.827 (0.650) | 0.866 | 0.922 | 1.078 | 0.725 | 0.222 (0.427) |
  | Natural inflow | 1 Jan – 31 May 2023 | 0.784 (0.599) | 0.896 | 0.991 | 1.188 | 0.722 | 0.220 (0.410) |
  | Natural inflow | 1 Jan – 31 May 2025 | 0.842 (0.771) | 0.894 | 1.101 | 1.060 | 0.709 | 0.165 (0.261) |
  | **Mean** | | **0.798** (0.636) | | | | | **0.242** (0.433) |

  Variability is still a little high (γ 1.06–1.19, was 1.14–1.34) and 2019/2021 are 6–8 % low on volume.
- **Final best parameters** (multipliers, upper zone): refkdt 1.165, slope 4.18, bexp 0.724, smcmax 0.813, dksat 0.386,
  ovrough 0.275, retdep 0.548, mann 0.638, zmax 3.00, coeff 0.0956.
- **Runtime / resources:** 02:31–11:50Z (~9.3 h), rounds of 12 jobs × ~36 min, 20 ranks, 48 GB, ~55 min per round.
- **Next:** if the smoke season scores La Capilla, the watcher runs `dds_launch5_lower.sh 10 3` (~12:35Z, ~10 h);
  progress in `calib5/dds2_log.csv` and `logs/dds2.log`.
- **Files:** `calib5/best_params.json`, `calib5/domains/upper_best`, `calib5/evals2/smoke_default`; scores in
  `results/calib5_*.csv`, hydrographs in `results/hydrographs/pardig/`.

## 2026-11-30 02:56–11:05Z: ×2.2 forcing rebuild timed out, resubmitted and finished

- **Failure:** forcing job 1243998 hit its 5-hour limit at 02:56Z. It had written `pardigreg22_1617` (12,399 files) and
  74,143 of 74,329 files of `pardigreg22_1725` (186 short) and had not started 2026.
- **Watcher stop:** `after_stage1.sh` noticed the TIMEOUT at 08:57Z, found the file check failed (12,399 / 74,143 / 0) and
  stopped without launching anything, as designed. Stage 1 was unaffected (it runs on `pardigreg_*`).
- **Fix (~11:00Z):** `rescale22_job.sh` limit raised to 8 h and resubmitted as job 1244724; it resumes by skipping files
  already written. The watcher was restarted at 11:00Z pointed at job 1244724 (`FJOB` in `after_stage1.sh`; backup
  `after_stage1.sh.bak.20261130-fjob`).
- **Result:** job 1244724 COMPLETED in 38 s (11:00:23–11:01:01Z) and wrote the 186 missing 2017–25 files and all 8,880
  2026 files. The watcher confirmed 12,399 / 74,329 / 8,880 files at 11:05Z.
- **Files:** `steps/02_forcing/rescale22_job.sh` and `steps/11_pardig_stage2_lower/after_stage1.sh` re-synced.

## 2026-11-30 ~12:00Z: RRI calibration, iterations 1–8

- **What:** the DDS (`dds6.py 10 3`, started 02:55Z) has finished iterations 0–8; iteration 9 (jobs 1244761–1244766) is
  running. No season failed. `it008_0` scored badly (objective 1.240), a poor candidate, not a failure.
- **Best objective by iteration** (1 − (0.7 min + 0.3 mean) of the four KGEs):

  | Iteration | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
  |---|---|---|---|---|---|---|---|---|---|
  | Best so far | 0.938 | 0.754 | 0.754 | 0.754 | 0.754 | 0.748 | **0.713** | 0.713 | 0.713 |

  `it007_0` (0.71324) nearly tied the best; `it000_c2best` (the round-2 set) was poor here (1.615).
- **Result** (best set `it006_2`, GRDC, defaults in brackets):

  | Target | Period | KGE | r | α | β |
  |---|---|---|---|---|---|
  | La Capilla | 1 Jan – 31 May 2002 | 0.633 (0.434) | 0.735 | 1.150 | 0.796 |
  | Vinces | 1 Jan – 31 May 2002 | 0.423 (0.209) | 0.847 | 1.556 | 0.977 |
  | La Capilla | 1 Jan – 31 May 2003 | 0.238 (0.192) | 0.328 | 0.765 | 0.727 |
  | Vinces | 1 Jan – 31 May 2003 | 0.311 (−0.001) | 0.757 | 1.638 | 0.912 |

  Min KGE 0.238, mean 0.401 (WRF-RRI Hydro's `w4_c09`: 0.756/0.665 La Capilla, 0.798/0.625 Vinces). La Capilla 2003 is
  the limiting score (r 0.33, about 27 % low on volume); Vinces is too variable in both years (α 1.56–1.64).
- **Best parameters so far** (multipliers, whole domain): refkdt 1.262, slope 8.84, bexp 0.951, smcmax 0.936, dksat 0.943,
  ovrough 0.285, retdep 0.441, mann 1.518, zmax 1.963, coeff 0.860; `res_f0` fixed 0.3098.
- **Runtime / resources:** 6 season jobs per round, ~34 min each (20 ranks, 48 GB, h20); ~45–60 min per round with production gating.
- **Next:** iterations 9–10 (expected end ~13Z); then `compare.py submit` once stage 2 of the PARDIG calibration is done.
- **Files:** `calib6/dds_log.csv`, `calib6/best_params.json`, `calib6/logs/dds.log`; hydrographs in `results/hydrographs/rri/`.

## 2026-11-30 05:00Z: stage 2 of the PARDIG calibration built, auto-start armed

- **What:** stage 2 (lower Daule, dam → La Capilla) built and set to start after stage 1 (step 11). Steve: *"continue with
  wrf-hydro"*. Watcher `after_stage1.sh` running on the login node.
- **Zone:** calib3's dam → La Capilla zone minus 5 GW buckets tied with the upper zone: 4,995.8 km², 557 LSM cells,
  174 buckets, 204 links. Disjoint from the upper zone; together they are the 9,183.4 km² La Capilla basin.
- **Objective:** La Capilla directly vs CELEC (no withdrawal, as WRF-RRI Hydro was scored), (1 − KGE) + 0.3 |top-5 % − 1|,
  local daily Jan–May, mean of 2019/2021/2023/2025. Upper zone fixed at the stage-1 best; forcing `pardigreg22_*`.
- **Scorer test** (stage-1 runs, old forcing, lower zone at defaults, 2019):

  | Target | Period | KGE | r | β | γ | NSE | Objective |
  |---|---|---|---|---|---|---|---|
  | La Capilla, stage-1 defaults | 1 Jan – 31 May 2019 | 0.369 | 0.674 | 0.948 | 1.537 | −0.177 | 0.663 |
  | La Capilla, stage-1 round-2 best | 1 Jan – 31 May 2019 | 0.438 | 0.629 | 1.007 | 1.421 | −0.250 | 0.593 |

  Simulated La Capilla is too flashy (γ 1.4–1.5, peaks ~1.75× observed): the lower zone has something to fix.
- **Iteration 0:** defaults and calib4 round 5 re-expressed on the uncalibrated base.
- **Runtime / resources:** 129 season jobs (incl. 1 smoke) of ~36 min, 20 ranks, 48 GB; ~11 rounds of ~55 min.
- **Files:** `calib5/{check_zone_lower.py,zone_lower.*,years5_22.json,run_season5b.sh,score5_lower.py,dds5_lower.py,
  dds_launch5_lower.sh,stage2_prep.py,after_stage1.sh}`; all added to `sync.sh`.

## 2026-11-30 ~04:15Z: smooth PARDIG elevation factor, ×2.2 ceiling

- The regional factor used step bands (×1.27 → ×1.74 at 2,500 m). Replaced by the logistic with a ×2.2 ceiling, with the
  regional station adjustment tapered out between 1,500 and 3,000 m (step 01 §5b). Domain mean ×1.418 (was ×1.407).
- Highland check on INAMHI hourly gauges, 11 Sep – 27 Oct 2026 (no wet-season data exist): ×2.0–2.2 above 3,500 m where
  PARDIG totals are meaningful; ×2.5+ only from small totals. Steve chose ×2.2.
- Forcing rebuilt to `forcing/pardigreg22_*` (job 1243998).

## 2026-11-30 03:05Z: RRI calibration built, smoke test passed, DDS started

- **What:** the RRI calibration (WRF-Hydro calibrated as Deffi's WRF-RRI Hydro was) was built from her `RRI_v3_2002_2003`
  project. Forcing job 1243784, smoke-test job 1243790, DDS driver started 02:55Z. Steve: *"do 1 and 2 and compare"*.
- **Her setup, matched:** two cold starts (1 Oct 2001 and 1 Oct 2002, 00Z), scored 1 Jan – 31 May 2002 and 2003; GRDC
  La Capilla and Vinces; UTC daily means; ≥ 120 valid days; KGE 2009; objective 1 − (0.7 min + 0.3 mean) of the four KGEs;
  her four IMERG-corrected-CHIRPS rain files hour by hour; her Hanasaki reservoir (constant release from `res_f0`, no Baba,
  no evaporation) through the existing rule module, no rebuild. Free: the 10 multipliers over the whole domain; `res_f0` is
  fixed at her calibrated 0.3098.
- **Smoke test** (2002, defaults, `res_f0` 0.3098):

  | Target | Period | KGE | r | α | β |
  |---|---|---|---|---|---|
  | La Capilla (GRDC) | 1 Jan – 31 May 2002 | 0.434 | 0.624 | 1.286 | 0.688 |
  | Vinces (GRDC) | 1 Jan – 31 May 2002 | 0.209 | 0.724 | 1.738 | 0.936 |

  - Start state: soil moisture 0.0946 in all layers (the dried wrfinput); reservoir storage 1,558,684,240 m³ above the 5 %
    floor (= `res_f0` · 6 × 10⁹ m³ in her terms); release 64.14 m³/s.
  - Rain over her basin polygon: 1,747.6 mm (model) vs 1,746.9 mm (her file), Jan–May 2002.
  - The reservoir fills on 27 May 2002 and spills for 107 h (hers peaked at 96 %): the default model sends a little more
    water to the dam (264 vs 250 m³/s, Oct–May).
- **Runtime / resources:** one season = 2,030 s model time, 34.5 min per job (20 ranks, 48 GB, h20); 64 season jobs.
- **Next:** wait for the DDS (about 8 h); then run `compare.py submit` once both calibrations have finished (step 13).
- **Files:** live folder `wrfhydro/calib6/` (README.md there); scripts copied to `steps/12_rri_calibration/` and added to `sync.sh`.

## 2026-11-30 ~03:15Z: RRI calibration reservoir fraction fixed

- Steve: `res_f0` is **fixed at 0.31** (her `w4_c09` value, 0.3098; a constant release of 64.14 m³/s), not calibrated, so
  the RRI calibration and the PARDIG calibration tune the same 10 multipliers.
- The DDS had not finished any run (iteration 0 was still queued), so it was stopped and restarted from the beginning with
  `res_f0` removed from the free parameters (`dds6.py`; `./dds_launch6.sh 10 3`). Iteration 0 already used 0.3098, so no
  result changes.

## 2026-11-30 ~02:30Z: two calibrations, compared (RRI and PARDIG)

**Finding.** WRF-RRI Hydro was *not* calibrated on 2017. Its parameter set `w4_c09` comes from a wave calibration on
January–May 2002 and 2003 against GRDC La Capilla and Vinces (KGE 0.756/0.665 La Capilla, 0.798/0.625 Vinces), with IMERG
rain corrected with CHIRPS. The 2017 case (scored 1 Jan – 31 May 2017 against CELEC La Capilla, KGE 0.549) chose the
operational configuration and serves as its validation. The GRDC Vinces series ends in 2005.

**Decision.** Steve: *"do 1 and 2 and compare"*.
- **RRI calibration:** calibrate WRF-Hydro exactly as WRF-RRI Hydro was: 2002 and 2003, GRDC La Capilla + Vinces, Deffi's rain; validate on 2017.
- **PARDIG calibration:** calibrate on PARDIG seasons 2019, 2021, 2023, 2025; validate on 2017 and 2018, 2020, 2022, 2024; test 2026.

**How it was done.**
- The 2017-only PARDIG run (iteration 0 only, launched ~02:00Z) was stopped and archived in `calib5/archive_2017only_20261130/`.
- `years5.json` roles changed; `MAXJOBS` lowered to 12 so the RRI calibration can run alongside.

## 2026-11-30 ~02:00Z: calibration and validation changed to match WRF-RRI Hydro

**What changed.** Steve: *"make the calibration and validation the same as RRI."*
- **Calibration:** the 2017 season only, RRI's 2017 case (cold start 1 Oct 2016, scored 1 Jan – 31 May 2017).
  - Stage 1 (upper zone) is on natural inflow.
  - Stage 2 (lower zone) is on La Capilla.
- **Validation:**
  - RRI's comparison window: La Capilla daily, 30 Nov 2016 – 30 May 2017;
  - independent seasons 2018–2025;
  - the 2026 test.
- `years5.json`: the roles changed (2017 `calib`; 2018–2025 `valid`; 2026 `test`).

**How it was done.**
- The DDS was stopped and relaunched as 12 × 8 × 1 season.
- The five-season attempt is archived in `calib5/archive_5season_20261130/`. It was the 29–30 Nov run: iterations 0–2,
  best `it000_c2best`, objective 0.306.

## 2026-11-29 23:31Z: stage-1 DDS first launched

- **First form:** five seasons per evaluation, 8 iterations × 3 candidates. Replaced, see above.
- **Runtime:** season jobs took 34–41 min on h20 nodes, 20 ranks.

## 2026-11-29 22:55–23:31Z: smoke test, 2017 season, default parameters (step 09)

Job 1243340 used the uncalibrated `domains/base_dry`, the dry cold start, the S0_clim reservoir and the regional PARDIG.

| Target | KGE | r | β (bias) | γ (variability) | NSE | top-5 % volume | Objective |
|---|---|---|---|---|---|---|---|
| Natural inflow, 1 Jan – 31 May 2017 (150 days) | **0.566** | 0.695 | 0.986 | 1.308 | 0.129 | 0.766 | **0.504** |

**Start-state checks:**
- The rule's initial storage was 1,830,838,667 m³.
- The level at 2016-10-01 02Z was 79.478 m.
- The first LDASOUT SOIL_M was 0.0946 in all 4 layers, equal to the dried wrfinput.

**Run times:** model 2,131 s; job 36 min.

**Reading:** the volume is right, the variability is too high and the peaks are too small.

## 2026-11-29 ~22:50Z: stage 1 of the PARDIG calibration built (steps 06–08)

- **`domains/base_dry`:** SMOIS set to the wilting point on 8,267 soil cells. Before, the profile was 0.20/0.21/0.25/0.27; after, the mean is 0.0946 (range 0.047–0.138).
- **`zone_upper.npz`:**
  - 4,187.6 km² of 250 m cells, identical to the earlier reservoir-catchment mask;
  - 464 LSM cells, 113 GW buckets and 178 links, the dam reach included;
  - no overlap with the lower zone.
- **`make_run5.py`:** writes `init_storage_m3 1830838667` and no `init_hist`.
- **`score5.py`:** scores natural inflow = CELEC `inflow − transfer_from_baba` against LAKEOUT inflow.

## 2026-11-29 ~19:10–22:00Z: regional PARDIG factor and rescaled forcing (steps 01–02)

- **Station ratios:** 54 QC'd stations (30 CELEC, 24 INAMHI) with at least 365 valid days; Jan–May gauge/PARDIG ratios.
- **Kernel field:** L = 40 km, w0 = 0.1, prior ×1.18, times the elevation-band shape. F ranges from 1.12 to 2.21.
- **Leave-one-out median gauge/model:**

  | Group | Before (band only) | After |
  |---|---|---|
  | Baba | 1.25 | **1.08** |
  | Daule-Peripa | 1.06 | **0.96** |
  | INAMHI Guayaquil area | 0.98 | **1.00** |

- **Rescale** of `forcing/pardig_{1617,1725,2026}` to `pardigreg_*`, by a factor of 0.952–1.270:
  - 12,399 + 74,329 + 8,880 files;
  - job 1242802, 2 h 49 min on 16 cores.

## 2026-11-29 ~15:55Z: gauge QC (step 01)

- **Removed:** 1,743 of 111,482 station-days.

  | Rule | V1 | V2 | S1 | S2 | Y1 station-years |
  |---|---|---|---|---|---|
  | Station-days | 1 | 273 | 5 | 14 | 1,450 |

- **CELEC gauge / raw PARDIG after QC:** 1.363 overall and 1.325 Jan–May. By year it ranges from 1.24 to 1.57 (2016–2026). INAMHI is 1.19.
- **Conclusion:** band-scaled PARDIG (×1.18 in the lowlands) is still about 13 % dry inland. That is the reason for the regional factor.

## Before these calibrations (context only)

- **Build and domain:** WRF-Hydro v5.4.0 plus the rule reservoir (`v5.4.0-spatial-rri2`), and the domain, were built 2026-11-27/28 (steps 03–05).
- **Rule check:** the port matches RRI's daily loop over 5,068 CELEC days to within 2 × 10⁻⁴ m³/s and 9 × 10⁻⁶ m.
- **Operations:** run the round-5 parameters (now in operations).
