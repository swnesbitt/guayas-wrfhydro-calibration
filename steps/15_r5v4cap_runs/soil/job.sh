#!/bin/bash
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint="h20|h24|g20"
#SBATCH -N 1 -n 20 --mem=48G -t 04:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil/logs/job-%x-%j.out
# Soil-moisture rerun of the river reanalysis, one segment per job (README.md).  Job name wsoil_<seg>, set by
# `soil.py launch`, which also decides when to submit (capacity rules).  After the segment it launches the next ones.
#   start/resume: PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I soil.py launch
#   stop:         touch /data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil/STOP  (running segments finish)
#   test:         sbatch --export=NONE -J wsoil_test job.sh test   (runs test.sh)
umask 022
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONUNBUFFERED=1
unset SLURM_MEM_PER_NODE SLURM_MEM_PER_CPU SLURM_MEM_PER_GPU
S=/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil
PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
cd "$S" || exit 1
seg=$1
if [ "$seg" = test ]; then bash "$S/test.sh"; exit $?; fi
[ -f STOP ] && { echo "STOP present"; exit 0; }
$PY -I soil.py run "$seg"; rc=$?
self=$SLURM_JOB_ID
for v in $(compgen -e | grep '^SLURM_'); do unset "$v"; done
[ -f STOP ] || SOIL_SELF=$self $PY -I soil.py launch --wait 600
exit $rc
