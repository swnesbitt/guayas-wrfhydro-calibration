# Daule-Peripa dam rule: switch from flood_v3 to v4cap (3 December 2026)

> **Update 2026-12-04.** The 3 Dec switch did not take effect. `switch_v4cap.sh` used `#` as its sed delimiter, and the
> replacement text contains `#` comments. The delimiter is now `|`. Production switched at ~11:25Z 4 Dec, so the 00Z
> 4 Dec cycle still ran flood_v3 and 06Z 4 Dec was the first v4cap cycle. The validation on round 5 is in PROGRESS.md
> (2026-12-04): round 5 + v4cap scores 0.622 mean La Capilla KGE over 10 seasons.

**Decision.** WRF-Hydro operations switch the Daule-Peripa release rule from `flood_v3` (the rule shared with
WRF-RRI Hydro) to the refit, capped, one-sided rule **`v4cap`**. Steve Nesbitt approved the switch on 3 December 2026,
noting that this is a wet year, the kind of season in which v4cap does best. The switch happens between the 12Z
3 Dec and 00Z 4 Dec forecast cycles, so no forecast cycle mixes the two rules.

## Why change the rule
- With the dam on its rule, every calibration we tried (and WRF-RRI Hydro itself) ties at about **0.45 KGE** at La
  Capilla (Jan–May, daily). Driving the same model with CELEC's observed release lifts La Capilla to 0.55 (validation
  seasons) and 0.87 (2026 test). The release rule, not the catchment parameters, was the bottleneck (PLAN.md item 12).
- flood_v3's daily release scores only 0.26 KGE against CELEC, and it overreleases in some seasons (in 2017 its
  mean release was about a third above CELEC's).

## What v4cap is
- **Same structure as flood_v3** (release from current inflow, 7-day mean inflow and storage), refit to CELEC daily
  operations 2013–2026, with two additions:
  - a **monthly target level** (`target_level`, mid-month values from 72.2 m in January to 84.2 m in May);
  - a **level response**: when the reservoir is above the month's target, release increases by 50 m³/s per metre
    (`level_response 50`); below the target there is no cut (`level_response_below 0`, the "one-sided" part).
- **Release capped at 410 m³/s** (`rmax`, CELEC's turbine capacity). The uncapped, two-sided refit (k20) lost 0.115
  KGE in 2022 and failed the promotion bar; the cap and the one-sided response fixed that.
- Implemented in WRF-Hydro build `v5.4.0-spatial-rri4` (module_rule_reservoir.F90). Without the new keys rri4 is
  byte-identical to the previous build (rri2).
- Rule file: `calib5/dam_refit/reservoir_rule_refit_cap.txt` (md5 a16bbddf…), installed for operations as
  `wrfhydro/ops/rule/reservoir_rule_v4cap.txt`. The calibration rule file `calib/rule/reservoir_rule.txt` is unchanged.

## Results in the coupled model (10 seasons, PARDIG forcing, calib5 parameters)
La Capilla Jan–May daily KGE:

| Season | Role | flood_v3 | v4cap | Observed release (upper bound) |
|---|---|---|---|---|
| 2017 (coastal El Niño) | validation | 0.637 | **0.698** | 0.482 |
| 2018 | validation | 0.205 | 0.215 | 0.335 |
| 2019 | calibration | 0.547 | **0.604** | 0.618 |
| 2020 | validation | 0.387 | 0.404 | 0.735 |
| 2021 | calibration | 0.462 | 0.488 | 0.731 |
| 2022 | validation | 0.542 | 0.557 | 0.516 |
| 2023 (El Niño) | calibration | 0.650 | **0.748** | 0.670 |
| 2024 | validation | 0.222 | **0.534** | 0.703 |
| 2025 | calibration | 0.520 | 0.597 | 0.490 |
| 2026 | test | 0.550 | 0.560 | 0.874 |
| **Validation mean (5)** | | **0.399** | **0.482** | 0.554 |
| Calibration mean (4) | | 0.545 | 0.609 | 0.627 |
| All 10 | | 0.472 | 0.540 | 0.615 |

- v4cap is better than or equal to flood_v3 in every season, and clears the promotion bar we set in advance:
  validation mean ≥ 0.44, and no validation season more than 0.03 worse (2018 and 2022 were the risk seasons).
- The largest gain is 2024 (+0.31). The El Niño seasons 2017 and 2023 gain 0.06 and 0.10.
- Daily release KGE against CELEC improves from 0.26 to 0.34.
- Details: `calib5/dam_refit/SCREEN.md`, `VALIDATION.md` (kept on keeling).

## What it gives up: reservoir realism
v4cap is tuned for flow below the dam, not for the reservoir itself.
- **Reservoir level** RMSE 1.49 m (flood_v3 1.55 m). The level runs low in years when inflow arrives late (2018 bias
  −2.5 m, 2022 −1.4 m).
- **Spill onset is late or missed**, more so than with flood_v3. In 2017 the real dam first spilled on 25 January;
  flood_v3 first spills on 14 April and v4cap on 20 April. v4cap opens the spillway 4–12 weeks late and never in 2018,
  2020 or 2026. Spill hit rate 0.29 (flood_v3 0.40).
- **Use:** La Capilla and downstream flows from v4cap are the product. Its reservoir level and spill dates should not
  be presented as a forecast of dam operations.

## Side-by-side operational trial (cycles 30 Nov–3 Dec, run 2–3 December)
Before the switch, every production member was rerun with v4cap. The trial kept everything else identical: the same
forcing, the same starting land state, and the same RRI reservoir state. Ensemble-mean results, 10 members per cycle:

| Cycle | La Capilla peak, flood_v3 → v4cap (m³/s) | Peak timing | Mean release (m³/s) | Spill hours |
|---|---|---|---|---|
| 00Z 30 Nov | 1202 → 1233 | same | 402 → 410 | – |
| 12Z 30 Nov | 1021 → 1025 | same | 422 → 426 | – |
| 00Z 1 Dec | 978 → 986 | same | 420 → 427 | 72 → 82 |
| 12Z 1 Dec | 1167 → 1143 | same | 472 → 472 | 82 → 70 |
| 00Z 2 Dec | 1276 → 1251 | same | 493 → 498 | 82 → 82 |
| 12Z 2 Dec | 1162 → 1141 | same | 488 → 495 | 82 → 82 |
| 00Z 3 Dec | 1057 → 1044 | same | 486 → 497 | 82 → 82 |

- **Effect inside an 82-hour forecast:** small and consistent. La Capilla peaks change by −24 to +31 m³/s with the same
  timing, releases are 0–11 m³/s higher, and end levels are within 0.02 m.
- **Setup checks:** every trial member was confirmed to use the same forcing and the same namelists as its production
  member, with a rule file that differs only in the rule line and the v4 keys.
- **Cycles not compared:** cycles before 00Z 30 Nov were also rerun, but they are not like-for-like. Production ran
  them from analysis restarts that were rebuilt afterward (29 Nov 21:09Z, after the switch to the `full_pd_c4r5`
  domain), while the trial could only start from the rebuilt ones. In 12Z 28 Nov this alone moved the La Capilla peak
  by about 400 m³/s, so these cycles are left out of the comparison.
- **No observed scoring yet:** the CELEC record on keeling ends on 4 November 2026.

## Operational details
- `wrfhydro/ops/common.py`: `EXE` points to the rri4 build and `RULE` to `ops/rule/reservoir_rule_v4cap.txt`. The
  switch is made by `ops/switch_v4cap.sh`.
- **Safety check:** every member checks its model log for the v4cap lines ("flood_v4 target k=" and "flood_v4
  below-target k="). If they are missing it fails instead of running an untested rule, and it records `dam_rule` in
  `done.json`.
- **Reservoir start state:** each forecast still starts from RRI's analysis reservoir state (storage plus the 7-day
  inflow window). WRF-Hydro therefore starts from the same dam state as WRF-RRI Hydro but evolves it with v4cap
  during the forecast. A WRF-Hydro reservoir analysis of its own is a later option.
- **Rollback:** `ops/switch_v4cap.sh --rollback` restores the previous `common.py`. rri2 and the flood_v3 rule file
  are untouched.
- **Divergence from WRF-RRI Hydro:** the two systems now use different dam rules. RRI keeps flood_v3.

## Open items
- **Observed scoring** of the switched forecasts once a CELEC file after 4 November 2026 is available.
- **Watch reservoir level** against observations in any late-inflow stretch, the known weakness.
- **A free-running v4cap reservoir analysis** (`ops/analysis.py` with rri4), if the RRI-state start proves
  inconsistent.
