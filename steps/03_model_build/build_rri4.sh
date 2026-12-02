#!/bin/bash
#SBATCH -J wrfh_sens_build_rri4
#SBATCH -p node
#SBATCH -A snesbitt-group
#SBATCH --constraint=h20
#SBATCH -N 1 -n 16 --mem=32G -t 01:00:00
#SBATCH -o /data/elnino-ec/a/snesbitt/wrfhydro/logs/build-%j.out
# WRF-Hydro v5.4.0 standalone + LOCAL RRI flood_v3 rule reservoir (module_rule_reservoir.F90), 2026-11-27; + RRI-start keys init_storage_m3/init_hist/et0_days, 2026-11-28.  rri3 (2026-11-30): + release_series (prescribed dam release) for calib5/sensitivity.  rri4 (2026-12-01): rri3 + flood_v4 target_level/level_response keys, from the COPY wrfhydro/src_rri4 (shared src untouched), for calib5/dam_refit.  2026-12-01 rebuild: + optional level_response_below (asymmetric response; calib5/dam_refit/SCREEN.md); previous exe kept as build/wrf_hydro_NoahMP.exe.rri4.pre-asym-20261201.
set -e
source /data/keeling/a/snesbitt/wrf_realtime_ec2/scripts/config_ec2.sh
ec2_load_modules
export NETCDF=$(nc-config --prefix) NETCDF_FORTRAN=$(nf-config --prefix 2>/dev/null || nc-config --prefix)
export FC=mpiifx CC=mpiicx
command -v mpiifx >/dev/null || export FC=mpiifort CC=mpiicc
echo "FC=$FC NETCDF=$NETCDF NFF=$NETCDF_FORTRAN"; $FC --version | head -1
B=/data/elnino-ec/a/snesbitt/wrfhydro/build/v5.4.0-spatial-rri4
rm -rf $B; mkdir -p $B; cd $B
cmake /data/elnino-ec/a/snesbitt/wrfhydro/src_rri4/wrf_hydro_nwm_public -DSPATIAL_SOIL=1 -DWRF_HYDRO=1 \
  -DNetCDF_ROOT=$NETCDF -DCMAKE_BUILD_TYPE=Release
make -j 16 2>&1 | tail -30
ls -l $B/Run/ 2>/dev/null | head; find $B -name 'wrf_hydro*' -type f -perm -u+x | head
