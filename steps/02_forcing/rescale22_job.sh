#!/bin/bash
#SBATCH -J wrfh_c5frc22
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -N 1 -n 16 --mem=32G -t 05:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib5/logs/rescale22-%j.out
F=/data/elnino-ec/a/snesbitt/wrfhydro/forcing; export PYTHONNOUSERSITE=1
export PARDIG_FACTOR=/data/elnino-ec/a/snesbitt/wrfhydro/calib5/pardig_factor_logistic22.npz
for d in pardig_1617 pardig_1725 pardig_2026; do
  /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I /data/elnino-ec/a/snesbitt/wrfhydro/calib5/rescale_forcing22.py $F/$d $F/${d/pardig_/pardigreg22_} 16
done
