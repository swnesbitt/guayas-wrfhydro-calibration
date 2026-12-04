#!/bin/bash
#SBATCH -J wrfh_r5hc
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -n 1 --mem=2G -t 00:15:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/hindcast_r5v4cap/logs/ctl.out
#SBATCH --open-mode=append
# round 5 + v4cap hindcast controller: every 15 min on `node`; while members are unclaimed and the gate allows (no production
# job pending on node, <= 4 workers, all snesbitt jobs on node <= 12 incl. the new one) submit workers (job.sh work).
#   start (only after Steve's go-ahead for members): sbatch --export=NONE hindcast_r5v4cap/ctl.sh    stop: touch hindcast_r5v4cap/STOP
umask 022
T=/data/elnino-ec/a/snesbitt/wrfhydro
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
SELF=${SLURM_JOB_ID:-x}
for v in $(compgen -e | grep '^SLURM_'); do unset "$v"; done
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1
cd "$T" || exit 1
ts() { date -u +%Y-%m-%dT%H:%M:%SZ; }
[ -f hindcast_r5v4cap/STOP ] && { echo "$(ts) STOP present: chain ends"; exit 0; }
npend=$(squeue -u "$USER" -h -n wrfh_r5hc -t PD -o %i | grep -v "^${SELF}$" | wc -l)
[ "$npend" -eq 0 ] && { sbatch --export=NONE --begin=now+15minutes "$T/hindcast_r5v4cap/ctl.sh" >/dev/null 2>&1 || echo "$(ts) successor submit FAILED"; }
date -u +%s > hindcast_r5v4cap/state/ctl_heartbeat
w=$($PY -I hindcast_r5v4cap/hindcast.py scan 2>&1) || { [ $? -ne 1 ] && echo "$(ts) scan error: ${w: -300}"; exit 0; }
nw=$(squeue -u "$USER" -h -n wrfh_r5hcw -o %i | wc -l)
unc=$(echo "$w" | awk '{print $1}')
for i in 1 2 3 4; do
  [ "$nw" -ge "$unc" ] 2>/dev/null && break
  g=$($PY -I hindcast_r5v4cap/hindcast.py gate 2>&1) || { echo "$(ts) gate closed ($g): $w"; break; }
  j=$(sbatch --parsable --export=NONE -J wrfh_r5hcw "$T/hindcast_r5v4cap/job.sh" work 2>&1) && echo "$(ts) worker $j: $w ($g)" || { echo "$(ts) worker submit FAILED: $j"; break; }
  nw=$((nw + 1)); sleep 2
done
exit 0
