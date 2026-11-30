#!/bin/bash
#SBATCH -J wrfh_cal5L
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/logs/season2-%j.out
# calib5 STAGE 2 season (copy of run_season5.sh; stage 1 keeps using run_season5.sh unchanged).
# Differences: the seasons file is an argument (default years5_22.json -> pardigreg22_* forcing), and after score5.py
# (natural inflow, kept as score_upper.json) it runs score5_lower.py (La Capilla -> score_lower.json = score.json).
#   sbatch run_season5b.sh EVAL_DIR YEAR [YEARS_JSON]
set -u
E=$1; Y=$2; C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5; YJ=${3:-$C5/years5_22.json}
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$YJ'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
echo "Y=$Y years=$YJ forcing=$FD" > $R/forcing.txt
$PY -I $C5/make_run5.py $R $S $EN $E/DOMAIN $FD || { echo FAIL make > $R/status; exit 1; }
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
if [ $rc -eq 0 ]; then
  $PY -I $C5/score5.py $R $Y > score_upper.out 2>&1 || echo "score5 (natural inflow check) failed" >> wall.txt
  $PY -I $C5/score5_lower.py $R $Y $YJ && echo done > $R/status || echo "FAIL score_lower" > $R/status
else echo "FAIL model rc=$rc" > $R/status; fi
rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null; rm -rf $R/FORCING
