#!/bin/bash
#SBATCH -J wrfh_routing
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 8 --mem=96G -t 04:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/logs/routing-%j.out
# WRF-Hydro routing stack for the Guayas domain: 250 m routing (nest factor 12 on the 3 km d02 cut),
# reach-based routing (RouteLink), the WRF-RRI forecast points, Daule-Peripa as the one reservoir (first test).
set -e
source /data/NASA/a/snesbitt/mambaforge/etc/profile.d/conda.sh; conda activate wrfh_gis
export WBT_PATH=$CONDA_PREFIX/bin PYTHONNOUSERSITE=1
cd /data/elnino-ec/a/snesbitt/wrfhydro/domain
python -s /data/elnino-ec/a/snesbitt/wrfhydro/src/wrf_hydro_gis_preprocessor/wrfhydro_gis/Build_Routing_Stack.py \
  -i geo_em.guayas.nc -d dem_cop30.tif -R 12 -t 200 -r True --CSV forecast_points.csv -l lakes.shp \
  -o routing_guayas_250m.zip
ls -la routing_guayas_250m.zip
