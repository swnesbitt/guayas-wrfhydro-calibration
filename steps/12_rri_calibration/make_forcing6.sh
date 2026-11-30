#!/bin/bash
#SBATCH -J wrfh_frc6
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH -N 1 -n 1 -c 4 --mem=24G -t 02:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/calib6/logs/forcing-%j.out
# calib6 forcing: ERA5-Land met + Deffi's IMERG-corrected-CHIRPS rain (the spinup + calibration rain files of her
# RRI_v3_2002_2003 config.json), 1 Oct 00Z - 1 Jun 00Z of each calibration season -> forcing/rri2002_2003.
export PYTHONNOUSERSITE=1; PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
W=/data/elnino-ec/a/snesbitt/wrfhydro; I=/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/IMERG_RRI
export WRFH_GEO=$W/domain/geo_em.guayas.nc; O=$W/forcing/rri2002_2003; cd $W/calib6
$PY -I rri_forcing.py 2001100100 2002060100 $O $I/rain_IMERGcorrCHIRPS_20011001_20011231.dat,$I/rain_IMERGcorrCHIRPS_20020101_20020531.dat > logs/frc2002.log 2>&1 &
$PY -I rri_forcing.py 2002100100 2003060100 $O $I/rain_IMERGcorrCHIRPS_20021001_20021231.dat,$I/rain_IMERGcorrCHIRPS_20030101_20030531.dat > logs/frc2003.log 2>&1 &
wait; ls $O | wc -l; echo DONE
