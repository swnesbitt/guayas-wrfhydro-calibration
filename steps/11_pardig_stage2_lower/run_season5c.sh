#!/bin/bash
#SBATCH -J wrfh_cal5M
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/logs/season3-%j.out
# calib5 STAGE 2 restart ("dds3", 2026-11-30) season: copy of run_season5b.sh with two changes
#   1. build v5.4.0-spatial-rri3 instead of rri2;
#   2. reservoir_rule.txt gets `release_series` = CELEC observed daily release_river for the WHOLE run (1 Oct -> 31 May),
#      via sensitivity/add_release_series.py (reads the private CELEC file in place; nothing is copied off keeling).
# Same make_run5.py cold start, same scoring (score5.py natural inflow -> score_upper.json; score5_lower.py La Capilla
# vs CELEC Q_lacapilla -> score_lower.json = score.json).
#   sbatch run_season5c.sh EVAL_DIR YEAR [YEARS_JSON=years5_22.json] [KEEP=0]
#   KEEP=1 keeps LAKEOUT files (smoke test: release check); bulky outputs are deleted otherwise.
set -u
E=$1; Y=$2; C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5; YJ=${3:-$C5/years5_22.json}; KEEP=${4:-0}
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
EXE=/data/elnino-ec/a/snesbitt/wrfhydro/build/v5.4.0-spatial-rri3/Run/wrf_hydro_NoahMP.exe
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$YJ'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
echo "Y=$Y years=$YJ forcing=$FD build=rri3 release=CELEC" > $R/forcing.txt
$PY -I $C5/make_run5.py $R $S $EN $E/DOMAIN $FD || { echo FAIL make > $R/status; exit 1; }
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
[ -x $EXE ] || { echo "FAIL no exe $EXE" > $R/status; exit 1; }
rm -f wrf_hydro.exe; ln -s $EXE wrf_hydro.exe
$PY -I $C5/sensitivity/add_release_series.py $R $EN >> $R/forcing.txt || { echo "FAIL release" > $R/status; exit 1; }
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
grep -q 'PRESCRIBED release_series' model.log || rc=97      # the series must have been read
if [ $rc -eq 0 ]; then
  $PY -I $C5/score5.py $R $Y > score_upper.out 2>&1 || echo "score5 (natural inflow check) failed" >> wall.txt
  $PY -I $C5/score5_lower.py $R $Y $YJ > score_lower.out 2>&1 && echo done > $R/status || echo "FAIL score_lower" > $R/status
else echo "FAIL model rc=$rc" > $R/status; fi
[ "$KEEP" = 1 ] && rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/RESTART.* $R/HYDRO_RST.* 2>/dev/null \
  || rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null
rm -rf $R/FORCING
