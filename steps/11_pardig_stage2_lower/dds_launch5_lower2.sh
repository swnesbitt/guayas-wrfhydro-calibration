#!/bin/bash
# Start (or resume) the calib5 STAGE-2 RESTART DDS driver (dds5_lower2.py: observed release + slower lower zone) in the
# background; pid in logs/dds3.pid, log logs/dds3.log.
#   ./dds_launch5_lower2.sh [n_iter=10] [K=3]
C=/data/elnino-ec/a/snesbitt/wrfhydro/calib5
if [ -f $C/logs/dds3.pid ] && kill -0 $(cat $C/logs/dds3.pid) 2>/dev/null; then echo "already running: $(cat $C/logs/dds3.pid)"; exit 1; fi
if [ -f $C/logs/dds2.pid ] && kill -0 $(cat $C/logs/dds2.pid) 2>/dev/null; then echo "old stage-2 driver still running: $(cat $C/logs/dds2.pid)"; exit 1; fi
[ -d $C/domains/upper_best ] || { echo "no domains/upper_best"; exit 1; }
[ -x /data/elnino-ec/a/snesbitt/wrfhydro/build/v5.4.0-spatial-rri3/Run/wrf_hydro_NoahMP.exe ] || { echo "no rri3 build"; exit 1; }
cd $C && for v in $(env | grep -o '^SLURM_[A-Z_]*'); do unset $v; done
PYTHONNOUSERSITE=1 nohup /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I -u dds5_lower2.py ${1:-10} ${2:-3} >> $C/logs/dds3.log 2>&1 &
echo $! > $C/logs/dds3.pid; echo "dds5_lower2 pid $(cat $C/logs/dds3.pid)"
