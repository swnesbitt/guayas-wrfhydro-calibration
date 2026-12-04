#!/bin/bash
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint="h20|h24|g20"
#SBATCH -N 1 -n 20 --mem=48G -t 04:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/hindcast_r5v4cap/logs/job-%x-%j.out
# Round 5 + v4cap hindcast job (research only, nothing published; README.md).
#   sbatch --export=NONE -J wrfh_r5hca hindcast_r5v4cap/job.sh analysis
#   sbatch --export=NONE -J wrfh_r5hcw hindcast_r5v4cap/job.sh work      (members: only after Steve's go-ahead)
umask 022
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1
unset SLURM_MEM_PER_NODE SLURM_MEM_PER_CPU SLURM_MEM_PER_GPU
cd /data/elnino-ec/a/snesbitt/wrfhydro/hindcast_r5v4cap || exit 1
[ -f STOP ] && { echo "STOP present"; exit 0; }
exec /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I hindcast.py "${1:-work}"
