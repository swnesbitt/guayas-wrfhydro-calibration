#!/bin/bash
#SBATCH -J wrfh_frc_pd26
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -N 1 -n 1 -c 4 --mem=24G -t 02:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib2/logs/forcing_2026-%j.out
# Full domain 2025-11-23 .. 2026-11-27 00Z: met from forcing/spinup (to 2026-08-31) / forcing/bridge, rain = gauge-scaled
# PARDIG; then the sub-domain slice of 2026 appended to calib2/forcing_sub_pd.
export PYTHONNOUSERSITE=1; PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
W=/data/elnino-ec/a/snesbitt/wrfhydro; cd $W/calib2; export WRFH_GEO=$W/domain/geo_em.guayas.nc
$PY -s pardig_forcing.py 2025112301 2026043023 $W/forcing/pardig_2026 $W/forcing/spinup,$W/forcing/bridge > logs/ff26a.log 2>&1 &
$PY -s pardig_forcing.py 2026050100 2026112700 $W/forcing/pardig_2026 $W/forcing/spinup,$W/forcing/bridge > logs/ff26b.log 2>&1 &
wait
$PY -I slice_forcing.py $W/forcing/pardig_2026 $W/calib2/forcing_sub_pd 2026010100 2026112700 > logs/slice26.log 2>&1
echo DONE
