#!/bin/bash
# Start (or resume) the calib5 STAGE-2 DDS driver (dds5_lower.py) in the background; pid in logs/dds2.pid, log logs/dds2.log.
#   ./dds_launch5_lower.sh [n_iter=10] [K=3]
C=/data/elnino-ec/a/snesbitt/wrfhydro/calib5
if [ -f $C/logs/dds2.pid ] && kill -0 $(cat $C/logs/dds2.pid) 2>/dev/null; then echo "already running: $(cat $C/logs/dds2.pid)"; exit 1; fi
[ -d $C/domains/upper_best ] || { echo "no domains/upper_best (after_stage1.sh builds it)"; exit 1; }
cd $C && for v in $(env | grep -o '^SLURM_[A-Z_]*'); do unset $v; done
PYTHONNOUSERSITE=1 nohup /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I -u dds5_lower.py ${1:-10} ${2:-3} >> $C/logs/dds2.log 2>&1 &
echo $! > $C/logs/dds2.pid; echo "dds5_lower pid $(cat $C/logs/dds2.pid)"
