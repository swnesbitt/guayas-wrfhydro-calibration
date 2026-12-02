#!/bin/bash
#SBATCH -J wrfh_cal5V
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 20 --mem=48G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/logs/season4-%j.out
# calib5 dam_refit (2026-12-01): copy of run_season5b.sh (rule release, make_run5.py cold start, same scoring) with
#   1. build v5.4.0-spatial-rri4 (rri3 + flood_v4 keys target_level / level_response; source copy wrfhydro/src_rri4);
#   2. RULE_FILE (optional): its lines replace calib/rule's in reservoir_rule.txt, with make_run5.py's start_date,
#      init_level -1 and init_storage_m3 S0_clim substitutions.  RULE_FILE = "-" keeps make_run5.py's file (the rri2
#      rule), for the rri4 bit-identity regression.  With a RULE_FILE that has level_response, model.log must show
#      "flood_v4 target k=" or the season fails (rc 96);
#   2b. (2026-12-01, SCREEN.md) a RULE_FILE with level_response_below must also log "flood_v4 below-target k=" (rc 97);
#   3. lake_hourly.csv (Daule-Peripa hourly inflow/outflow/level, whole run) is kept (dam_refit/extract_lake.py).
#   sbatch run_season5d.sh EVAL_DIR YEAR YEARS_JSON RULE_FILE|-
set -u
E=$1; Y=$2; YJ=$3; RF=${4:--}; C5=/data/elnino-ec/a/snesbitt/wrfhydro/calib5
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
EXE=/data/elnino-ec/a/snesbitt/wrfhydro/build/v5.4.0-spatial-rri4/Run/wrf_hydro_NoahMP.exe
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh >/dev/null 2>&1
ec2_load_modules >/dev/null 2>&1; ec2_scrub_slurm_mem; ulimit -s unlimited; export PYTHONNOUSERSITE=1
R=$E/y$Y; rm -rf $R; mkdir -p $R
read S EN FD <<<"$($PY -I -c "import json;v=json.load(open('$YJ'))['$Y'];print(v['start'],v['end'],v['forcing'])")"
echo "Y=$Y years=$YJ forcing=$FD build=rri4 rule=$RF" > $R/forcing.txt
$PY -I $C5/make_run5.py $R $S $EN $E/DOMAIN $FD || { echo FAIL make > $R/status; exit 1; }
cd $R && sed -i -e 's/^CHANOBS_DOMAIN *=.*/CHANOBS_DOMAIN = 0/' hydro.namelist
[ -x $EXE ] || { echo "FAIL no exe $EXE" > $R/status; exit 1; }
rm -f wrf_hydro.exe; ln -s $EXE wrf_hydro.exe
V4=0
if [ "$RF" != "-" ]; then
  cp reservoir_rule.txt reservoir_rule.make_run5.txt
  $PY -I - "$RF" reservoir_rule.make_run5.txt reservoir_rule.txt <<'PYEOF' || { echo "FAIL rule" > $R/status; exit 1; }
import re, sys
src, base, out = sys.argv[1:4]
b = open(base).read(); r = open(src).read()
sd = re.search(r"^start_date .*$", b, re.M).group(0); s0 = re.search(r"^init_storage_m3 .*$", b, re.M).group(0)
r = re.sub(r"^start_date .*$", sd, r, flags=re.M); r = re.sub(r"^init_level .*$", "init_level -1", r, flags=re.M)
assert "init_storage_m3" not in r and "init_hist" not in r and "release_series" not in r
open(out, "w").write(r.rstrip("\n") + "\n" + s0 + "\n")
PYEOF
  grep -q '^level_response' reservoir_rule.txt && V4=1
  grep -q '^level_response_below' reservoir_rule.txt && V4=2
fi
t0=$(date +%s); mpirun -np 20 ./wrf_hydro.exe > model.log 2>&1; rc=$?
echo "Y=$Y model rc=$rc wall=$(( $(date +%s) - t0 ))s" | tee $R/wall.txt
[ $V4 -ge 1 ] && { grep -q 'flood_v4 target k=' model.log || rc=96; }     # the v4 keys must have been read
[ $V4 = 2 ] && { grep -q 'flood_v4 below-target k=' model.log || rc=97; }  # and the asymmetric key (2026-12-01)
grep -E 'rule reservoir|flood_v4' model.log | sort -u > rule_log.txt
if [ $rc -eq 0 ]; then
  $PY -I $C5/dam_refit/extract_lake.py $R > extract.out 2>&1 || echo "extract_lake failed" >> wall.txt
  $PY -I $C5/score5.py $R $Y > score_upper.out 2>&1 || echo "score5 (natural inflow check) failed" >> wall.txt
  $PY -I $C5/score5_lower.py $R $Y $YJ > score_lower.out 2>&1 && echo done > $R/status || echo "FAIL score_lower" > $R/status
else echo "FAIL model rc=$rc" > $R/status; fi
rm -f $R/*CHRTOUT* $R/*LDASOUT* $R/*LAKEOUT* $R/RESTART.* $R/HYDRO_RST.* $R/diag_hydro.* 2>/dev/null; rm -rf $R/FORCING
