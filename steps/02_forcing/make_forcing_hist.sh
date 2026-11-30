#!/bin/bash
#SBATCH -J wrfh_frc_pd
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -N 1 -n 1 -c 6 --mem=40G -t 04:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib2/logs/forcing_hist-%j.out
# Gauge-scaled PARDIG forcing 2016-2025: sub-domain (ERA5-Land met) and full domain 2016-01..2017-05 (met from hind_1517).
export PYTHONNOUSERSITE=1; PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
W=/data/elnino-ec/a/snesbitt/wrfhydro; cd $W/calib2
SUB=$W/calib/subdomain/geo_em.dp.nc; FULL=$W/domain/geo_em.guayas.nc
WRFH_GEO=$SUB $PY -s pardig_forcing.py 2016010109 2017123123 $W/calib2/forcing_sub_pd era5 > logs/fs1.log 2>&1 &
WRFH_GEO=$SUB $PY -s pardig_forcing.py 2018010100 2019123123 $W/calib2/forcing_sub_pd era5 > logs/fs2.log 2>&1 &
WRFH_GEO=$SUB $PY -s pardig_forcing.py 2020010100 2021123123 $W/calib2/forcing_sub_pd era5 > logs/fs3.log 2>&1 &
WRFH_GEO=$SUB $PY -s pardig_forcing.py 2022010100 2023123123 $W/calib2/forcing_sub_pd era5 > logs/fs4.log 2>&1 &
WRFH_GEO=$SUB $PY -s pardig_forcing.py 2024010100 2025123123 $W/calib2/forcing_sub_pd era5 > logs/fs5.log 2>&1 &
WRFH_GEO=$FULL $PY -s pardig_forcing.py 2016010109 2017053123 $W/forcing/pardig_1617 $W/forcing/hind_1517 > logs/ff1617.log 2>&1 &
wait; echo DONE
