# Step 11 (PARDIG calibration): Stage 2, lower Daule (dam → La Capilla) (PLANNED, not yet run)

**Purpose:** with the upper-zone parameters fixed at the stage-1 best, calibrate the lower zone against La Capilla.
In WRF-RRI Hydro's setup this is the main model, which receives the dam release as its boundary.

## Design (from the plan)

- **Zone:** the lower Daule, dam → La Capilla (step 07). Copy `calib3/zone.npz` to `zone_lower.npz` in the live folder, or
  regenerate it with `zone_mask.py` on `domains/base_dry`.
- **Fixed base domain:** `domains/upper_best = apply_zone5.apply(domains/base_dry, …, best_params.json["upper"], zone_upper.npz)`.
  It keeps the same dry cold start and S0_clim reservoir (step 06).
- **Candidates:** `apply_zone5.apply(domains/upper_best, evals/<tag>/DOMAIN, lower_params, zone_lower.npz, tag="params_lower.json")`.
- **Free parameters:** the same 10 multipliers and ranges as stage 1, with the same DDS settings (`10 3`, four seasons). For mann, coeff and zmax, the wider ranges
  from the earlier zone calibration can be considered (mann 0.5–3, coeff 0.05–3, zmax 0.3–4).
- **Seasons:** the four calibration seasons, 2019, 2021, 2023 and 2025, scored 1 Jan – 31 May (step 08). 2017, WRF-RRI Hydro's
  validation case, stays out of sample.
- **Objective:** La Capilla daily flow vs CELEC `Q_lacapilla`.
  - **Model output:** frxst link 1520, already written to every run's `frxst_pts_out.txt`.
  - **Score:** same form as stage 1: (1 − KGE) + 0.3 |top-5 % volume ratio − 1|.
  - **Decision for Steve:** score La Capilla directly (the design names La Capilla), or score the *local* flow (La Capilla − dam release) with a fitted constant withdrawal. See the open questions in [PLAN.md](../../PLAN.md).
- **New code needed:**
  - a `score5_lower.py`, which reads `frxst_pts_out.txt` and the CELEC La Capilla column;
  - a `dds5_lower.py` variant of `dds5.py`, with BASE = `domains/upper_best`, ZONE = `zone_lower.npz` and its own log.
  - When either exists, add it to `sync.sh` and to this folder.
- **Resources:** the same as stage 1: (2 + 10 × 3) candidates × 4 seasons, about 128 jobs of about 36 min, 20 ranks, 48 GB.
