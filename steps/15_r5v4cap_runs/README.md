# Step 15: Long runs with round 5 + v4cap, the configuration in operations (2026-12-04)

**Purpose:** produce continuous WRF-Hydro records with the exact setup that operations use since 4 Dec 2026 11:25Z:
round-5 parameters (`calib4/domains/full_pd_c4r5`), build `v5.4.0-spatial-rri4` and the `v4cap` Daule-Peripa rule
(`steps/14_dam_rule_refit/reservoir_rule_refit_cap.txt`, the same file as `ops/rule/reservoir_rule_v4cap.txt`).
Why round 5 and not the PARDIG calibration's `it010_0`: see PROGRESS.md, 2026-12-04 (10-season validation).

The runs are research only (the Tablero reads the river climatology). They run on the `node` partition, 1 node × 20 ranks, and never write
into the production tree (`wrfhydro/ops`). They import the production code (`ops/rundir.py` and friends) to build run
directories, so they need the ops tree next to them (see [paths.md](../../paths.md)).

## `hindcast/`: analysis from 1 Oct 2026 (for the RRI coupling)

`hindcast.py` (live `wrfhydro/hindcast_r5v4cap/`) builds a continuous hourly record for Deffi's coupling of WRF-Hydro
to RRI.
- **`analysis`** (Slurm job `wrfh_r5hca`): seed `runs/spinup_2025090200` from 23 Nov 2025 to 1 Oct 2026 00Z with
  CHRTOUT off, then 1 Oct to the newest production analysis day with hourly CHRTOUT and daily restarts.
  - Rain: `forcing/pardigreg22_2026` (regional gauge-scaled PARDIG) to 28 Nov 2026 00Z, then the operational
    gauge-scaled PARDIG (`ops/analysis/forcing`).
  - Output: `analysis/flow/<day>.npz` (`q` [24, 3128] float32 + `hours_ending`, the ops format), `analysis/lake/`, `analysis/restarts/`.
- **`sanity`**: compares La Capilla with the production analysis (and CELEC, read in place) and writes `sanity_lacapilla.csv`, which stays on keeling.
- **`plan` / `scan` / `gate` / `work`**: member forecasts for every 00/12Z cycle since 1 Oct (the plan grows with each
  new cycle; 1,345 members at the start). `ctl.sh` is a 15-minute controller and `job.sh` is the worker.
  - Started 2026-12-04 23:20Z; status in PROGRESS.md.
  - **Radiation fill (`_read_radfill`, since 2026-12-06, approved by Steve):** MPAS members converted before 26 Nov 12Z
    have no `GLW` (20 Nov: no `SWDOWN` either). Only the missing field(s) for that hour come from the same driver's WRF
    control (`<driver>-arg`): the forecast cycle's own file if it has the hour, else the ops chain choice. Rain and all
    other fields stay the member's own. The member's `done.json` gets a flag and `radfill:*` keys in `forcing_sources`.

```bash
cd /data/elnino-ec/a/snesbitt/wrfhydro
sbatch --export=NONE -J wrfh_r5hca hindcast_r5v4cap/job.sh analysis   # ~1 h (2026-12-04: seg 1 45 min, seg 2 12 min)
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I hindcast_r5v4cap/hindcast.py sanity
```

## `reanalysis/`: continuous river record 2016 to now (river climatology)

`reanalysis.py` (live `wrfhydro/reanalysis_r5v4cap/`) runs one continuous record for model-native river percentiles
and 2/5/10-year return levels per reach (for the Tablero), with the same configuration.
- **Forcing:** hardlinked hour by hour, one source per hour:
  - `pardigreg22_1617` from 2016-01-01 09Z;
  - `pardigreg22_1725` from 2017-06-01;
  - `pardigreg22_2026` from 2025-11-23 01Z;
  - the ops forcing from 2026-11-28 01Z.
- **Spin-up:** 2016 is run twice. Segment `p0` is a cold start with CHRTOUT off. Its end state is relabeled to 2016-01-01 08Z and starts `p1`.
- **Segments:** `y2017` … `y2025` (restart each 1 Jan), then `y2026` to the newest production analysis day.
  - `job.sh` runs one segment per job and resubmits itself.
  - A failed segment stops the chain; resume with `sbatch` again. `reanalysis.py extend` continues later.
- **Climatology:** `clim.py`. Baseline 2017–2025; water years Oct–Sep, WY2017–WY2025.
  - Writes `reach_clim.json.gz` / `reach_clim.npz`, plus `lacapilla.csv` and `sanity.json` (CELEC read in place). These stay on keeling.

```bash
sbatch --export=NONE /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap/job.sh   # start or resume
touch /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap/STOP                    # stop after the running segment
```

- `clim_hourly.py` (2026-12-05) adds percentiles of hourly flow per reach, overall and by month (`reach_clim_hourly.npz`).

## `soil/`: soil-moisture rerun and daily climatology (2026-12-05)

`soil.py` (live `wrfhydro/reanalysis_r5v4cap_soil/`) reruns the reanalysis segments (s2016, y2017 … y2026) from the
same restarts with LDASOUT every 3 h and CHRTOUT off, reduces SOIL_M to daily means (03Z–24Z) while the model runs, and
checks the gauge-point output against `reanalysis/` every hour (it must be identical). `soil_clim.py` builds a day-of-year
mean/standard deviation and monthly P10/P50/P90 (2017–2025) for top 10 cm, root zone and their saturation.
- Segments must start at the original 1 Jan restarts: the dam rule's inflow window is not in the restart, so a
  mid-year restart differs below Daule-Peripa.
- `ops_patch_soil.diff` is the forecast-side patch for `ops/member.py` (daily means per member, same keys).

```bash
cd /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I soil.py launch   # or: status; touch STOP to stop
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I clim/soil_clim.py
```

## Checks

- Every run checks the `flood_v4` lines in its `model.log` and refuses to continue without them (an untested rule).
- `md5sum` of the rule file must be `a16bbddf3a48a4cc9d9294599fb5447c`.
- Status as of each day: PROGRESS.md.
