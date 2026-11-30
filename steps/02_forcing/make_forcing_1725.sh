#!/bin/bash
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -N 1 -n 1 -c 5 --mem=40G -t 12:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib3/logs/forcing_1725-%j.out
# Full-domain gauge-scaled PARDIG forcing 2017-06 .. 2025-11-23 00Z (ERA5-Land met, calib2/pardig_forcing.py "era5" mode),
# to join forcing/pardig_1617 (to 2017-05) and forcing/pardig_2026 (from 2025-11-23 01Z) for a 2016-2026 calibration.
#   sbatch -J wrfh_frc_a make_forcing_1725.sh A      (2017-06..2021)      sbatch -J wrfh_frc_b make_forcing_1725.sh B (2022..2025-11)
export PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1; PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
W=/data/elnino-ec/a/snesbitt/wrfhydro; OUT=$W/forcing/pardig_1725; mkdir -p $OUT $W/calib3/logs
cd $W/calib2; export WRFH_GEO=$W/domain/geo_em.guayas.nc
if [ "$1" = A ]; then R="2017060100:2017123123 2018010100:2018123123 2019010100:2019123123 2020010100:2020123123 2021010100:2021123123"
else R="2022010100:2022123123 2023010100:2023123123 2024010100:2024123123 2025010100:2025063023 2025070100:2025112300"; fi
for r in $R; do s=${r%:*}; e=${r#*:}; $PY -s pardig_forcing.py $s $e $OUT era5 > $W/calib3/logs/frc_$s.log 2>&1 & done
wait; echo DONE; ls $OUT | wc -l
