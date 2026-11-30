#!/bin/bash
#SBATCH -J wrfh_cal6
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib6/logs/season-%j.out
# One calib6 season: EVAL_DIR/DOMAIN (whole-domain multipliers on calib5/domains/base_dry, dry wilting-point soils)
# -> full-domain cold start 1 Oct (Y-1) 00Z as Deffi's RRI_v3_2002_2003 (her Hanasaki reservoir with res_f0 from
# EVAL_DIR/params.json), ERA5-Land + her IMERG-corrected-CHIRPS rain -> score6.py (GRDC La Capilla + Vinces KGE).
#     sbatch run_season6.sh EVAL_DIR YEAR
set -u
E=$1; Y=$2; C6=/data/elnino-ec/a/snesbitt/wrfhydro/calib6
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$C6/years6.json'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
F0=$($PY -I -c "import json;print(json.load(open('$E/params.json')).get('res_f0',0.30978070669486146))")
$PY -I $C6/make_run6.py $R $S $EN $E/DOMAIN $FD $F0 || { echo FAIL make > $R/status; exit 1; }
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
[ $rc -eq 0 ] && $PY -I $C6/score6.py $R $Y && echo done > $R/status || echo "FAIL model rc=$rc or score" > $R/status
[ "${KEEP_OUTPUT:-0}" = 1 ] || { rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null; rm -rf $R/FORCING; }
