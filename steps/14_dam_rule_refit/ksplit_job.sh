#!/bin/bash
#SBATCH -J damrefit_ksplit
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -N 1 -n 1 -c 16 --mem=24G -t 03:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/dam_refit/logs/ksplit-%j.out
cd /data/elnino-ec/a/snesbitt/wrfhydro/calib5/dam_refit
export PYTHONNOUSERSITE=1 NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1
/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I fit_ksweep.py 15 split && echo FIT_DONE
