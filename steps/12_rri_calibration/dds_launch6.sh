#!/bin/bash
# Start (or resume) the calib6 DDS driver in the background on the login node; pid in logs/dds.pid.
C=/data/elnino-ec/a/snesbitt/wrfhydro/calib6
if [ -f $C/logs/dds.pid ] && kill -0 $(cat $C/logs/dds.pid) 2>/dev/null; then echo "already running: $(cat $C/logs/dds.pid)"; exit 1; fi
cd $C && for v in $(env | grep -o '^SLURM_[A-Z_]*'); do unset $v; done
PYTHONNOUSERSITE=1 nohup /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I -u dds6.py ${1:-10} ${2:-3} >> $C/logs/dds.log 2>&1 &
echo $! > $C/logs/dds.pid; echo "dds6 pid $(cat $C/logs/dds.pid)"
