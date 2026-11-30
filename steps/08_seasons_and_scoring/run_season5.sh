#!/bin/bash
#SBATCH -J wrfh_cal5
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/logs/season-%j.out
# One calib5 season: EVAL_DIR/DOMAIN (zone multipliers already applied on domains/base_dry by dds5.py) -> full-domain
# cold start 1 Oct (Y-1) as WRF-RRI Hydro (dry soils from the domain's wrfinput, reservoir S0_clim, empty inflow window),
# regional PARDIG (pardigreg_*) -> score5.py on natural inflow over the season's window.   sbatch run_season5.sh EVAL_DIR YEAR
set -u
E=$1; Y=$2; C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$C5/years5.json'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
$PY -I $C5/make_run5.py $R $S $EN $E/DOMAIN $FD || { echo FAIL make > $R/status; exit 1; }
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
[ $rc -eq 0 ] && $PY -I $C5/score5.py $R $Y && echo done > $R/status || echo "FAIL model rc=$rc or score" > $R/status
rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null; rm -rf $R/FORCING
