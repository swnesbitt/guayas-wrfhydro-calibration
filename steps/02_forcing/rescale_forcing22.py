"""2026-11-30: PARDIG_FACTOR env selects the factor file (pardig_factor_logistic22.npz for the x2.2 logistic, tapered regional field).
Copy gauge-scaled PARDIG LDASIN forcing with RAINRATE rescaled from the elevation-band factor to the regional
factor field (calib5/pardig_factor.npz): rain_new = rain_old * F_regional / F_band.   python rescale_forcing.py SRC DST NPROC"""
import os, sys, glob, shutil, numpy as np, netCDF4 as nc
from multiprocessing import Pool
SRC, DST, NP = sys.argv[1], sys.argv[2], int(sys.argv[3])
W = "/data/elnino-ec/a/snesbitt/wrfhydro"
HGT = np.asarray(nc.Dataset(f"{W}/domain/geo_em.guayas.nc")["HGT_M"][0], np.float64)
ADJ = ((500, 1.18), (1500, 1.21), (2500, 1.27), (99999, 1.74))
BAND = np.array([f for _, f in ADJ])[np.searchsorted([e for e, _ in ADJ], HGT)]
R = (np.load(os.environ.get("PARDIG_FACTOR", f"{W}/calib5/pardig_factor.npz"))["F"] / BAND).astype(np.float32)
def one(f):
    out = os.path.join(DST, os.path.basename(f))
    if os.path.exists(out): return 0
    tmp = out + ".tmp"; shutil.copyfile(f, tmp)
    with nc.Dataset(tmp, "a") as d:
        v = d["RAINRATE"]; v[0] = np.asarray(v[0]) * R
    os.replace(tmp, out); return 1
if __name__ == "__main__":
    os.makedirs(DST, exist_ok=True)
    fs = sorted(glob.glob(f"{SRC}/*LDASIN_DOMAIN1"))
    with Pool(NP) as p: n = sum(p.imap_unordered(one, fs, chunksize=64))
    print(SRC, "->", DST, n, "written of", len(fs), "ratio min/max", float(R.min()), float(R.max()))
