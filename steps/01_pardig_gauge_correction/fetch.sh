#!/bin/bash
#SBATCH -J pardig_hist
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -n 1 -c 8 --mem=24G -t 12:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/pardig_hist/logs/fetch-%j.out
cd /data/elnino-ec/a/snesbitt/pardig_hist && PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/icechunk/bin/python -I fetch_pardig_hist.py
