#!/bin/bash
#SBATCH -J wrfh_r5ra
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint="h20|h24|g20"
#SBATCH -N 1 -n 20 --mem=48G -t 04:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap/logs/job-%j.out
# Round 5 + v4cap river reanalysis 2016 -> now (README.md). One segment per job; resubmits itself for the next one.
#   start/resume: sbatch --export=NONE /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap/job.sh
#   stop:         touch /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap/STOP   (after the running segment)
umask 022
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1
unset SLURM_MEM_PER_NODE SLURM_MEM_PER_CPU SLURM_MEM_PER_GPU
R=/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap
cd "$R" || exit 1
[ -f STOP ] && { echo "STOP present"; exit 0; }
/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I reanalysis.py step; rc=$?
if [ $rc -eq 0 ] && [ ! -f STOP ]; then
  for v in $(compgen -e | grep '^SLURM_'); do unset "$v"; done
  sbatch --export=NONE "$R/job.sh" || echo "resubmit FAILED"
elif [ $rc -eq 10 ]; then
  echo "all segments done"; date -u > state/ALL_DONE
fi
exit $rc
