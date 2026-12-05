#!/bin/bash
# Re-copy the scripts of this repository from the live keeling tree (read-only there), then refresh results/.
# It never edits PROGRESS.md or any README: you write the new PROGRESS.md entry yourself (template in UPDATE.md).
#
#   ./sync.sh            copy + collect scores + figures, then show `git status`
#   ./sync.sh --dry-run  list what would change, copy nothing
#
# INCLUDE rule: only the files named in MAP below (scripts, small JSON configs, namelists, TBLs, the two domain figures).
# EXCLUDE rule (enforced after copying, the copy aborts on a hit):
#   - observed data: *.csv except the allow-list, *.parquet, *.xlsx, daily.csv, station_ratios.csv, celec_*, *_obs*
#   - model data: *.nc, *.npy, *.zarr, *.tif, *.zip, LDASIN/LDASOUT/CHRTOUT/RESTART/HYDRO_RST, logs, binaries (*.exe, *.mod, *.o)
#   - secrets: anything matching the grep in UPDATE.md
#   - any file > 5 MB
set -euo pipefail
cd "$(dirname "$0")"
W=/data/elnino-ec/a/snesbitt/wrfhydro
P=/data/elnino-ec/a/snesbitt/pardig_hist
DRY=0; [ "${1:-}" = "--dry-run" ] && DRY=1

# destination  <-  source
MAP=(
  "steps/01_pardig_gauge_correction/fetch_pardig_hist.py    $P/fetch_pardig_hist.py"
  "steps/01_pardig_gauge_correction/fetch.sh                $P/fetch.sh"
  "steps/01_pardig_gauge_correction/fetch_pardig_2026.py    $W/calib2/fetch_pardig_2026.py"
  "steps/01_pardig_gauge_correction/inamhi_email_daily.py   $P/inamhi_email_daily.py"
  "steps/01_pardig_gauge_correction/gauge_qc.py             $P/gauge_qc.py"
  "steps/01_pardig_gauge_correction/gauge_factor_check.py   $W/calib2/gauge_factor_check.py"
  "steps/01_pardig_gauge_correction/wetseason_gauge_check.py $P/wetseason_gauge_check.py"
  "steps/01_pardig_gauge_correction/fit_logistic_factor.py  $P/fit_logistic_factor.py"
  "steps/01_pardig_gauge_correction/highland_check.py       $P/highland_check/highland_check.py"
  "steps/01_pardig_gauge_correction/make_factor_logistic22.py $W/calib5/make_factor_logistic22.py"
  "steps/01_pardig_gauge_correction/logistic_factor_22.png  $W/calib5/logistic_factor_22.png"
  "steps/01_pardig_gauge_correction/pardig_factor_22_map.png $W/calib5/pardig_factor_22_map.png"
  "steps/01_pardig_gauge_correction/highland_logistic_wet.png $P/highland_check/logistic_wet.png"
  "steps/02_forcing/pardig_forcing.py         $W/calib2/pardig_forcing.py"
  "steps/02_forcing/spinup_forcing_geo.py     $W/calib/spinup_forcing_geo.py"
  "steps/02_forcing/spinup_forcing.py         $W/forcing/spinup_forcing.py"
  "steps/02_forcing/bridge_forcing.py         $W/forcing/bridge_forcing.py"
  "steps/02_forcing/make_forcing_hist.sh      $W/calib2/make_forcing_hist.sh"
  "steps/02_forcing/make_forcing_1725.sh      $W/calib3/make_forcing_1725.sh"
  "steps/02_forcing/make_forcing_2026.sh      $W/calib2/make_forcing_2026.sh"
  "steps/02_forcing/slice_forcing.py          $W/calib2/slice_forcing.py"
  "steps/02_forcing/rescale_forcing.py        $W/calib5/rescale_forcing.py"
  "steps/02_forcing/rescale_job.sh            $W/calib5/rescale_job.sh"
  "steps/02_forcing/rescale_forcing22.py      $W/calib5/rescale_forcing22.py"
  "steps/02_forcing/rescale22_job.sh          $W/calib5/rescale22_job.sh"
  "steps/02_forcing/era5l_rad_download.py     $W/era5l_rad/download.py"
  "steps/03_model_build/build.sh              $W/build/build.sh"
  "steps/03_model_build/build_rri2.sh         $W/build/build_rri2.sh"
  "steps/03_model_build/PATCHES.txt           $W/src/PATCHES.txt"
  "steps/03_model_build/run_templates/namelist.hrldas.cold  $W/runs/spinup_2025090200/namelist.hrldas.cold"
  "steps/03_model_build/run_templates/hydro.namelist.cold   $W/runs/spinup_2025090200/hydro.namelist.cold"
  "steps/04_domain/plan_domain.py             $W/domain/plan_domain.py"
  "steps/04_domain/make_geo_and_dem.py        $W/domain/make_geo_and_dem.py"
  "steps/04_domain/make_lake_dp.py            $W/domain/make_lake_dp.py"
  "steps/04_domain/make_points_lakes.py       $W/domain/make_points_lakes.py"
  "steps/04_domain/routing_stack.sh           $W/domain/routing_stack.sh"
  "steps/04_domain/fix_points_lakes.py        $W/domain/fix_points_lakes.py"
  "steps/04_domain/burn_dem.py                $W/domain/burn_dem.py"
  "steps/04_domain/snap_points.py             $W/domain/snap_points.py"
  "steps/04_domain/set_lakeparm.py            $W/domain/set_lakeparm.py"
  "steps/04_domain/map_basins.py              $W/domain/map_basins.py"
  "steps/04_domain/domain_plan.json           $W/domain/domain_plan.json"
  "steps/04_domain/figures/domain_plan.png    $W/domain/domain_plan.png"
  "steps/04_domain/figures/basins_final.png   $W/domain/basins_final.png"
  "steps/05_reservoir_rule/test_driver.F90    $W/calib/rule/test_driver.F90"
  "steps/05_reservoir_rule/rri_reference.py   $W/calib/rule/rri_reference.py"
  "steps/05_reservoir_rule/reservoir_rule.txt $W/calib/rule/reservoir_rule.txt"
  "steps/05_reservoir_rule/rule_nobaba.txt    $W/calib/rule/rule_nobaba.txt"
  "steps/05_reservoir_rule/seeding_check.json $W/calib2/rule_start/seeding_check.json"
  "steps/06_cold_start/make_base_domain.py    $W/calib5/make_base_domain.py"
  "steps/06_cold_start/make_run5.py           $W/calib5/make_run5.py"
  "steps/06_cold_start/dry_start.json         $W/calib5/domains/dry_start.json"
  "steps/07_zones/zone_upper.py               $W/calib5/zone_upper.py"
  "steps/07_zones/zone_upper.json             $W/calib5/zone_upper.json"
  "steps/07_zones/apply_zone5.py              $W/calib5/apply_zone5.py"
  "steps/07_zones/zone_mask.py                $W/calib3/zone_mask.py"
  "steps/08_pardig_seasons_and_scoring/years5.json   $W/calib5/years5.json"
  "steps/08_pardig_seasons_and_scoring/score5.py     $W/calib5/score5.py"
  "steps/08_pardig_seasons_and_scoring/run_season5.sh $W/calib5/run_season5.sh"
  "steps/10_pardig_stage1_upper/dds5.py         $W/calib5/dds5.py"
  "steps/10_pardig_stage1_upper/dds_launch5.sh  $W/calib5/dds_launch5.sh"
  "steps/07_zones/check_zone_lower.py         $W/calib5/check_zone_lower.py"
  "steps/07_zones/zone_lower.json             $W/calib5/zone_lower.json"
  "steps/11_pardig_stage2_lower/years5_22.json        $W/calib5/years5_22.json"
  "steps/11_pardig_stage2_lower/run_season5b.sh       $W/calib5/run_season5b.sh"
  "steps/11_pardig_stage2_lower/score5_lower.py       $W/calib5/score5_lower.py"
  "steps/11_pardig_stage2_lower/dds5_lower.py         $W/calib5/dds5_lower.py"
  "steps/11_pardig_stage2_lower/dds_launch5_lower.sh  $W/calib5/dds_launch5_lower.sh"
  "steps/11_pardig_stage2_lower/stage2_prep.py        $W/calib5/stage2_prep.py"
  "steps/11_pardig_stage2_lower/after_stage1.sh       $W/calib5/after_stage1.sh"
  "steps/03_model_build/build_rri3.sh                $W/build/build_rri3.sh"
  "steps/07_zones/apply_zone5b.py                    $W/calib5/apply_zone5b.py"
  "steps/11_pardig_stage2_lower/run_season5c.sh       $W/calib5/run_season5c.sh"
  "steps/11_pardig_stage2_lower/dds5_lower2.py        $W/calib5/dds5_lower2.py"
  "steps/11_pardig_stage2_lower/dds_launch5_lower2.sh $W/calib5/dds_launch5_lower2.sh"
  "steps/11_pardig_stage2_lower/sensitivity/add_release_series.py $W/calib5/sensitivity/add_release_series.py"
  "steps/11_pardig_stage2_lower/sensitivity/make_cc_domain.py     $W/calib5/sensitivity/make_cc_domain.py"
  "steps/11_pardig_stage2_lower/sensitivity/run_sens.sh           $W/calib5/sensitivity/run_sens.sh"
  "steps/11_pardig_stage2_lower/sensitivity/sens_driver.py        $W/calib5/sensitivity/sens_driver.py"
  "steps/11_pardig_stage2_lower/sensitivity/summarize.py          $W/calib5/sensitivity/summarize.py"
  "steps/11_pardig_stage2_lower/sensitivity/hydrographs.png       $W/calib5/sensitivity/hydrographs.png"
  "steps/13_comparison/validation_dds3/validate.py            $W/calib5/validation_dds3/validate.py"
  "steps/13_comparison/validation_dds3/analyze.py             $W/calib5/validation_dds3/analyze.py"
  "steps/13_comparison/validation_dds3/years5_val.json        $W/calib5/validation_dds3/years5_val.json"
  "steps/13_comparison/validation_dds3/kge_bars.png           $W/calib5/validation_dds3/kge_bars.png"
  "steps/13_comparison/validation_dds3/lacapilla_2017_2026.png $W/calib5/validation_dds3/lacapilla_2017_2026.png"
  "results/fig_pardig_justification.png       $W/calib2/fig_pardig_justification.png"
  "results/pardig_factor.npz                  $W/calib5/pardig_factor.npz"
  "results/pardig_factor.json                 $W/calib5/pardig_factor.json"
  "steps/12_rri_calibration/rri_forcing.py         $W/calib6/rri_forcing.py"
  "steps/12_rri_calibration/make_forcing6.sh       $W/calib6/make_forcing6.sh"
  "steps/12_rri_calibration/rain_check.py          $W/calib6/rain_check.py"
  "steps/12_rri_calibration/vinces_area.py         $W/calib6/vinces_area.py"
  "steps/12_rri_calibration/make_zone_all.py       $W/calib6/make_zone_all.py"
  "steps/12_rri_calibration/years6.json            $W/calib6/years6.json"
  "steps/12_rri_calibration/make_run6.py           $W/calib6/make_run6.py"
  "steps/12_rri_calibration/run_season6.sh         $W/calib6/run_season6.sh"
  "steps/12_rri_calibration/score6.py              $W/calib6/score6.py"
  "steps/12_rri_calibration/dds6.py                $W/calib6/dds6.py"
  "steps/12_rri_calibration/dds_launch6.sh         $W/calib6/dds_launch6.sh"
  "steps/12_rri_calibration/compare.py             $W/calib6/compare.py"
  "steps/12_rri_calibration/run_val6.sh            $W/calib6/run_val6.sh"
  "steps/12_rri_calibration/extract_series.py      $W/calib6/extract_series.py"
  # step 14: the Daule-Peripa release rule refit (flood_v4 / v4cap), 2026-12-01
  "steps/14_dam_rule_refit/core.py                          $W/calib5/dam_refit/core.py"
  "steps/14_dam_rule_refit/rule_mirror.py                   $W/calib5/dam_refit/rule_mirror.py"
  "steps/14_dam_rule_refit/diagnose.py                      $W/calib5/dam_refit/diagnose.py"
  "steps/14_dam_rule_refit/fit.py                           $W/calib5/dam_refit/fit.py"
  "steps/14_dam_rule_refit/fit_job.sh                       $W/calib5/dam_refit/fit_job.sh"
  "steps/14_dam_rule_refit/fit_ksweep.py                    $W/calib5/dam_refit/fit_ksweep.py"
  "steps/14_dam_rule_refit/ksweep_job.sh                    $W/calib5/dam_refit/ksweep_job.sh"
  "steps/14_dam_rule_refit/ksplit_job.sh                    $W/calib5/dam_refit/ksplit_job.sh"
  "steps/14_dam_rule_refit/evaluate.py                      $W/calib5/dam_refit/evaluate.py"
  "steps/14_dam_rule_refit/capilla.py                       $W/calib5/dam_refit/capilla.py"
  "steps/14_dam_rule_refit/figures.py                       $W/calib5/dam_refit/figures.py"
  "steps/14_dam_rule_refit/verify_mirror.py                 $W/calib5/dam_refit/verify_mirror.py"
  "steps/14_dam_rule_refit/verify_rri4.py                   $W/calib5/dam_refit/verify_rri4.py"
  "steps/14_dam_rule_refit/extract_lake.py                  $W/calib5/dam_refit/extract_lake.py"
  "steps/14_dam_rule_refit/coupled_reservoir.py             $W/calib5/dam_refit/coupled_reservoir.py"
  "steps/14_dam_rule_refit/asym.py                          $W/calib5/dam_refit/asym.py"
  "steps/14_dam_rule_refit/screen.py                        $W/calib5/dam_refit/screen.py"
  "steps/14_dam_rule_refit/screen_grid.py                   $W/calib5/dam_refit/screen_grid.py"
  "steps/14_dam_rule_refit/fit_cap.py                       $W/calib5/dam_refit/fit_cap.py"
  "steps/14_dam_rule_refit/fitcap_job.sh                    $W/calib5/dam_refit/fitcap_job.sh"
  "steps/14_dam_rule_refit/verify_asym.py                   $W/calib5/dam_refit/verify_asym.py"
  "steps/14_dam_rule_refit/reservoir_rule_refit.txt         $W/calib5/dam_refit/reservoir_rule_refit.txt"
  "steps/14_dam_rule_refit/reservoir_rule_refit_k142.txt    $W/calib5/dam_refit/reservoir_rule_refit_k142.txt"
  "steps/14_dam_rule_refit/reservoir_rule_refit_cap.txt     $W/calib5/dam_refit/reservoir_rule_refit_cap.txt"
  "steps/14_dam_rule_refit/fig_coupled_level.png            $W/calib5/dam_refit/fig_coupled_level.png"
  "steps/14_dam_rule_refit/run_season5d.sh                 $W/calib5/run_season5d.sh"
  "steps/03_model_build/build_rri4.sh                $W/build/build_rri4.sh"
  "steps/03_model_build/PATCHES_rri4.txt             $W/src_rri4/PATCHES.txt"
  # step 15: round 5 + v4cap runs, 2026-12-04 (the configuration production uses since 4 Dec 11:25Z)
  "steps/15_r5v4cap_runs/hindcast/hindcast.py        $W/hindcast_r5v4cap/hindcast.py"
  "steps/15_r5v4cap_runs/hindcast/ctl.sh             $W/hindcast_r5v4cap/ctl.sh"
  "steps/15_r5v4cap_runs/hindcast/job.sh             $W/hindcast_r5v4cap/job.sh"
  "steps/15_r5v4cap_runs/reanalysis/reanalysis.py    $W/reanalysis_r5v4cap/reanalysis.py"
  "steps/15_r5v4cap_runs/reanalysis/job.sh           $W/reanalysis_r5v4cap/job.sh"
  "steps/15_r5v4cap_runs/reanalysis/clim.py          $W/reanalysis_r5v4cap/clim/clim.py"
  "steps/15_r5v4cap_runs/reanalysis/clim_hourly.py   $W/reanalysis_r5v4cap/clim/clim_hourly.py"
  # step 15 soil-moisture rerun of the reanalysis + daily climatology, 2026-12-05 (scripts and the prepared ops patch only)
  "steps/15_r5v4cap_runs/soil/soil.py                $W/reanalysis_r5v4cap_soil/soil.py"
  "steps/15_r5v4cap_runs/soil/job.sh                 $W/reanalysis_r5v4cap_soil/job.sh"
  "steps/15_r5v4cap_runs/soil/test.sh                $W/reanalysis_r5v4cap_soil/test.sh"
  "steps/15_r5v4cap_runs/soil/soil_clim.py           $W/reanalysis_r5v4cap_soil/clim/soil_clim.py"
  "steps/15_r5v4cap_runs/soil/ops_patch_soil.diff    $W/reanalysis_r5v4cap_soil/ops_patch_soil.diff"
)
# New calib5 scripts that appear later are NOT picked up automatically: add a MAP line on purpose.
# Not copied on purpose: sensitivity/results.csv, validation_dds3/table_lacapilla.csv and summary_by_role.csv
# (they carry observed means/maxima); their scores are quoted in PROGRESS.md instead.
# Also not copied: dam_refit/*.csv, *.json fits, eval_series.pkl, RESULTS.md / VALIDATION.md / SCREEN.md (CELEC series,
# observed monthly means), fortran_check/ (CELEC forcing files); the scores are quoted in PROGRESS.md.
# Step 15 copies scripts only: the hindcast/reanalysis outputs (flow/, lake/, restarts/, sanity_lacapilla.csv,
# clim/lacapilla.csv, clim/sanity.json) stay on keeling, as do the soil rerun's daily/*.npz and clim/soil_clim.npz. ops_shadow_c5v4/ (calib5 + v4cap shadow chain, dropped and
# paused 2026-12-04) and the production ops tree (wrfhydro/ops) are not copied; the v4cap rule file is
# steps/14_dam_rule_refit/reservoir_rule_refit_cap.txt (same md5 as ops/rule/reservoir_rule_v4cap.txt).

for m in "${MAP[@]}"; do
  read -r dst src <<<"$m"
  if [ ! -f "$src" ]; then echo "MISSING  $src"; continue; fi
  if [ -f "$dst" ] && cmp -s "$src" "$dst"; then continue; fi
  echo "UPDATE   $dst"
  [ $DRY = 1 ] || { mkdir -p "$(dirname "$dst")"; cp -p "$src" "$dst"; chmod u+rw,go+r "$dst"; }
done
# run templates: the TBLs used by make_run5.py
for t in $W/runs/spinup_2025090200/*.TBL; do
  d=steps/03_model_build/run_templates/$(basename $t)
  cmp -s "$t" "$d" 2>/dev/null || { echo "UPDATE   $d"; [ $DRY = 1 ] || cp -p "$t" "$d"; }
done
# patches: the live source trees' diffs + the new module
S=$W/src
for f in patches/wrf_hydro_nwm_public-v5.4.0.patch patches/wrf_hydro_gis_preprocessor.patch patches/module_rule_reservoir.F90 patches/module_rule_reservoir_rri4.patch; do
  case $f in
    *rri4.patch) new=$(cd $W && diff -u src/wrf_hydro_nwm_public/src/Routing/Reservoirs/Level_Pool/module_rule_reservoir.F90 src_rri4/wrf_hydro_nwm_public/src/Routing/Reservoirs/Level_Pool/module_rule_reservoir.F90 || true) ;;
    *nwm_public*) new=$(git -C $S/wrf_hydro_nwm_public diff) ;;
    *gis_preprocessor*) new=$(git -C $S/wrf_hydro_gis_preprocessor diff) ;;
    *F90) new=$(cat $S/wrf_hydro_nwm_public/src/Routing/Reservoirs/Level_Pool/module_rule_reservoir.F90) ;;
  esac
  [ "$new" = "$(cat $f 2>/dev/null)" ] || { echo "UPDATE   $f"; [ $DRY = 1 ] || printf '%s\n' "$new" > $f; }
done
[ $DRY = 1 ] && exit 0

# results: scores and figures, including obs-vs-sim hydrograph plots (the data themselves stay on keeling)
export PYTHONNOUSERSITE=1; PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
$PY -I tools/collect_scores.py
$PY -I tools/plot_series.py
$PY -I tools/make_figures.py

# guards
bad=$(git ls-files --others --cached --exclude-standard | grep -E '(\.parquet|\.xlsx|\.nc|\.npy|\.zarr|\.tif|\.zip|\.exe|\.mod|\.o|/daily\.csv|station_ratios\.csv|celec_.*\.csv|LDASIN|LDASOUT|CHRTOUT|RESTART|HYDRO_RST|\.log)$' || true)
[ -z "$bad" ] || { echo "ABORT: forbidden file types:"; echo "$bad"; exit 1; }
big=$(find . -path ./.git -prune -o -type f -size +5M -print)
[ -z "$big" ] || { echo "ABORT: files over 5 MB:"; echo "$big"; exit 1; }
if git grep -nIE "(password|passwd|secret|token|api[_-]?key|elnino2026|AKIA|sk-[A-Za-z0-9]|gho_|ghp_|xox[bp]-|hooks\.slack\.com|BEGIN [A-Z ]*PRIVATE KEY)" -- . ':!UPDATE.md' ':!sync.sh' ':!envs'; then
  echo "CHECK the hits above (word mentions in docs are fine; real credentials are not)."
fi
git status --short
echo "Now write the PROGRESS.md entry (template in UPDATE.md), review git diff, commit."
