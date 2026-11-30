#!/bin/bash
#SBATCH -J wrfh_cal6_val
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 04:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib6/logs/val-%j.out
# One comparison run for compare.py: SET_DIR/DOMAIN, season YEAR, MODE flood (calib5/years5.json + calib5/make_run5.py:
# PARDIG regional, flood_v3 + Baba + S0_clim) or hanasaki (calib6/years6.json + make_run6.py: Deffi's rain and reservoir,
# res_f0 from SET_DIR/params.json).  Keeps series.csv (hourly La Capilla, Vinces, lake inflow/outflow) and the logs.
#     sbatch run_val6.sh SET_DIR YEAR MODE
set -u
E=$1; Y=$2; M=$3; C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5; C6=/data/elnino-ec/a/snesbitt/wrfhydro/calib6
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
if [ "$M" = flood ]; then
  read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$C5/years5.json'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
  $PY -I $C5/make_run5.py $R $S $EN $E/DOMAIN $FD || { echo FAIL make > $R/status; exit 1; }
else
  read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$C6/years6.json'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
  F0=$($PY -I -c "import json;print(json.load(open('$E/params.json'))['res_f0'])")
  $PY -I $C6/make_run6.py $R $S $EN $E/DOMAIN $FD $F0 || { echo FAIL make > $R/status; exit 1; }
fi
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y mode=$M model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
[ $rc -eq 0 ] && $PY -I $C6/extract_series.py $R && echo done > $R/status || echo "FAIL model rc=$rc or extract" > $R/status
rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null; rm -rf $R/FORCING
