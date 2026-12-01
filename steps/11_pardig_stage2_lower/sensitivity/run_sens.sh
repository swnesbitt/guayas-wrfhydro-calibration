#!/bin/bash
#SBATCH -J wrfh_sens
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/sensitivity/logs/sens-%j.out
# calib5/sensitivity: one season (copy of calib5/run_season5b.sh) with three switches:
#   sbatch run_sens.sh RUN_PARENT YEAR DOMAIN BUILD(rri2|rri3) CC(0|1) REL(0|1)
#   CC=1  -> hydro.namelist compound_channel = .TRUE. (DOMAIN must carry TopWdth/TopWdthCC/nCC, make_cc_domain.py)
#   REL=1 -> reservoir_rule.txt gets release_series = CELEC observed release (add_release_series.py; needs rri3)
# Same run (make_run5.py: dry cold start, S0_clim, pardigreg22 via years5_22.json), same scoring (score5.py natural
# inflow -> score_upper.json; score5_lower.py La Capilla -> score_lower.json).  Bulky outputs deleted, frxst kept.
set -u
E=$1; Y=$2; DOM=$3; BLD=$4; CC=$5; REL=$6
C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5; YJ=$C5/years5_22.json; SD=$C5/sensitivity
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$YJ'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
echo "Y=$Y years=$YJ forcing=$FD domain=$DOM build=$BLD cc=$CC rel=$REL" > $R/forcing.txt
$PY -I $C5/make_run5.py $R $S $EN $DOM $FD || { echo FAIL make > $R/status; exit 1; }
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
EXE=/data/elnino-ec/a/snesbitt/wrfhydro/build/v5.4.0-spatial-$BLD/Run/wrf_hydro_NoahMP.exe
[ -x $EXE ] || { echo "FAIL no exe $EXE" > $R/status; exit 1; }
rm -f wrf_hydro.exe; ln -s $EXE wrf_hydro.exe
if [ "$CC" = 1 ]; then
  sed -i -e 's/^compound_channel *=.*/compound_channel = .TRUE./' hydro.namelist
  grep -q '^compound_channel = .TRUE.' hydro.namelist || { echo "FAIL cc namelist" > $R/status; exit 1; }
fi
if [ "$REL" = 1 ]; then
  [ "$BLD" = rri3 ] || { echo "FAIL release_series needs rri3" > $R/status; exit 1; }
  $PY -I $SD/add_release_series.py $R $EN >> $R/forcing.txt || { echo "FAIL release" > $R/status; exit 1; }
fi
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
if [ $rc -eq 0 ]; then
  $PY -I $C5/score5.py $R $Y > score_upper.out 2>&1 || echo "score5 (natural inflow check) failed" >> wall.txt
  $PY -I $C5/score5_lower.py $R $Y $YJ > score_lower.out 2>&1 && echo done > $R/status || echo "FAIL score_lower" > $R/status
else echo "FAIL model rc=$rc" > $R/status; fi
rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null; rm -rf $R/FORCING
