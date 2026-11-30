#!/bin/bash
# calib5: start STAGE 2 automatically once stage 1 and the pardigreg22 forcing are finished.  Run detached:
#   cd calib5; nohup ./after_stage1.sh > /dev/null 2>&1 &  echo $! > logs/after_stage1.pid
# 1. wait: stage-1 driver (logs/dds.pid, a dds5.py process) has exited, dds_log.csv has iterations 0..10 x 3 complete,
#    no wrfh_cal5_* job left; forcing job 1243998 ended COMPLETED with 3 "written of" lines and
#    pardigreg22_1617/1725/2026 holding 12399/74329/8880 LDASIN files.
# 2. best_params.json {"upper": ...} + domains/upper_best (stage2_prep.py upper_best, checked)
# 3. smoke season 2019: lower defaults on upper_best, pardigreg22, run_season5b.sh -> La Capilla must score
# 4. ./dds_launch5_lower.sh 10 3
# Any failure: logged to logs/after_stage1.log and the script stops without launching.
# Stop: kill $(cat logs/after_stage1.pid)   (then, if stage 2 already started: kill $(cat logs/dds2.pid) and
#        scancel the wrfh_cal5L_* jobs)
set -u
C=/data/elnino-ec/a/snesbitt/wrfhydro/calib5; F=/data/elnino-ec/a/snesbitt/wrfhydro/forcing
# 2026-11-30: FJOB changed 1243998 -> 1244724 (the first rebuild hit its 5 h limit; resubmitted with 8 h)
N_ITER=10; K=3; FJOB=1244724; LOG=$C/logs/after_stage1.log
PY="/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I"; export PYTHONNOUSERSITE=1
for v in $(env | grep -o '^SLURM_[A-Z_]*'); do unset $v; done
log() { echo "$(date -u '+%Y-%m-%d %H:%M:%SZ') $*" >> $LOG; }
die() { log "STOP: $*"; exit 1; }
cd $C || exit 1
log "watcher start pid $$; waiting for stage 1 (driver $(cat logs/dds.pid)) and forcing job $FJOB"

driver_alive() { local p; p=$(cat $C/logs/dds.pid 2>/dev/null) || return 1
  [ -n "$p" ] && kill -0 $p 2>/dev/null && tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null | grep -q 'dds5\.py'; }
cal5_jobs() { squeue -u snesbitt -h -o '%j' | grep -c '^wrfh_cal5_'; }
job_state() { if [ -n "$(squeue -h -j $1 2>/dev/null)" ]; then echo RUNNING; else sacct -n -X -j $1 -o State%20 | awk 'NR==1{print $1}'; fi; }
nfiles() { ls $1 2>/dev/null | grep -c 'LDASIN_DOMAIN1$'; }
forcing_ok() {
  [ "$(job_state $FJOB)" = COMPLETED ] || return 1
  [ "$(grep -c 'written of' $C/logs/rescale22-$FJOB.out)" -eq 3 ] || return 1
  [ "$(nfiles $F/pardigreg22_1617)" -eq 12399 ] && [ "$(nfiles $F/pardigreg22_1725)" -eq 74329 ] && [ "$(nfiles $F/pardigreg22_2026)" -eq 8880 ]; }

# ---- 1. wait --------------------------------------------------------------------------------------------------
s1=0; fo=0; last=0
while :; do
  if [ $s1 -eq 0 ] && ! driver_alive && [ "$(cal5_jobs)" -eq 0 ]; then
    if $PY $C/stage2_prep.py stage1_done $N_ITER $K >> $LOG 2>&1; then s1=1; log "stage 1 complete"
    else die "stage-1 driver gone and no wrfh_cal5_* jobs, but dds_log.csv is incomplete (driver died?)"; fi
  fi
  if [ $fo -eq 0 ]; then
    st=$(job_state $FJOB)
    if forcing_ok; then fo=1; log "pardigreg22 forcing complete (job $FJOB COMPLETED, 12399/74329/8880 files)"
    elif [ "$st" != RUNNING ] && [ "$st" != PENDING ] && [ -n "$st" ]; then
      die "forcing job $FJOB ended $st but the pardigreg22 check failed: $(nfiles $F/pardigreg22_1617)/$(nfiles $F/pardigreg22_1725)/$(nfiles $F/pardigreg22_2026), $(grep -c 'written of' $C/logs/rescale22-$FJOB.out) written lines"; fi
  fi
  [ $s1 -eq 1 ] && [ $fo -eq 1 ] && break
  now=$(date +%s); if [ $((now - last)) -ge 3600 ]; then
    log "waiting: stage1_done=$s1 forcing_done=$fo stage-1 rows=$(($(wc -l < $C/dds_log.csv) - 1)) cal5 jobs=$(cal5_jobs)"; last=$now; fi
  sleep 300
done

# ---- 2. upper_best -----------------------------------------------------------------------------------------------
[ -e $C/domains/upper_best ] && die "domains/upper_best already exists; not overwriting (remove it to rebuild)"
$PY $C/stage2_prep.py upper_best >> $LOG 2>&1 || die "upper_best build/check failed"
log "domains/upper_best built; best_params.json written"

# ---- 3. smoke season ---------------------------------------------------------------------------------------------
E=$C/evals2/smoke_default; Y=2019
$PY $C/stage2_prep.py smoke_domain $E >> $LOG 2>&1 || die "smoke DOMAIN failed"
prod_pending() { squeue -u snesbitt -h -p node -t PD -o '%j %R' | grep -v -e Dependency -e BeginTime |
  awk '{print $1}' | grep -q -E '^(rri_ec|rri_post|mpas_post|mpasvec|mpas_clean|wrfdatos|tablero|ensview|veccycle)$|_pre_ec2$'; }
while prod_pending || [ $(squeue -u snesbitt -h -o '%j' | grep -c '^wrfh_cal5') -ge 12 ]; do sleep 120; done
J=$(sbatch --parsable -J wrfh_cal5L_smoke_$Y $C/run_season5b.sh $E $Y $C/years5_22.json) || die "smoke sbatch failed"
[ -n "$J" ] || die "smoke sbatch returned no job id"
log "smoke season submitted: job $J ($E/y$Y)"
while [ -n "$(squeue -h -j $J 2>/dev/null)" ]; do sleep 120; done; sleep 10
log "smoke job $J ended: $(sacct -n -X -j $J -o State%20,Elapsed | head -1)"
$PY $C/stage2_prep.py smoke_check $E $Y >> $LOG 2>&1 || die "smoke season did not score La Capilla (see $E/y$Y, logs/season2-$J.out)"

# ---- 4. launch -----------------------------------------------------------------------------------------------------
$C/dds_launch5_lower.sh $N_ITER $K >> $LOG 2>&1 || die "dds_launch5_lower.sh failed"
sleep 30; p=$(cat $C/logs/dds2.pid); kill -0 $p 2>/dev/null || die "stage-2 driver $p exited right away (logs/dds2.log)"
log "STAGE 2 LAUNCHED: dds5_lower.py pid $p (dds_launch5_lower.sh $N_ITER $K); log logs/dds2.log"
