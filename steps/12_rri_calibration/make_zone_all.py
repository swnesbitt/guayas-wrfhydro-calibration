"""calib6: whole-domain 'zone' for calib5/apply_zone5.apply (Deffi's 2002/2003 calibration is not split by zone at the
level of these multipliers): every LSM cell, every 250 m routing cell, every GW bucket, every Route_Link reach."""
import numpy as np, netCDF4 as nc
D = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5/domains/base_dry"
ny, nx = nc.Dataset(f"{D}/soil_properties.nc")["refkdt"].shape[1:]
rt = nc.Dataset(f"{D}/Fulldom_hires.nc")["OVROUGHRTFAC"].shape
ngw = nc.Dataset(f"{D}/GWBUCKPARM.nc")["Coeff"].shape[0]; nl = nc.Dataset(f"{D}/Route_Link.nc")["n"].shape[0]
np.savez("/data/elnino-ec/a/snesbitt/wrfhydro/calib6/zone_all.npz", lsm=np.ones((ny, nx), bool), rt=np.ones(rt, bool),
         gw=np.ones(ngw, bool), links=np.arange(nl, dtype=np.int64))
print(ny, nx, rt, ngw, nl)
