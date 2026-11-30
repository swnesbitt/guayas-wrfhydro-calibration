"""calib5 (copy of calib3/apply_zone.py with the zone file as an argument): copy a DOMAIN and multiply calibration
parameters ONLY inside a zone mask (default calib5/zone_upper.npz = catchment of the Daule-Peripa reservoir).
    python apply_zone5.py SRC_DOMAIN DST_DOMAIN params.json [ZONE.npz]
Stage 2 chains it: apply(base, tmp, upper_params, zone_upper.npz) then apply(tmp, dst, lower_params, zone_lower.npz).
Multipliers (1 = unchanged from SRC; for calib5 SRC = domains/base_dry, the uncalibrated domain with the dry start):
  soil_properties.nc (LSM grid)  refkdt_mult, dksat_mult, bexp_mult, smcmax_mult (<=0.95, water left), slope_mult (<=1)
  Fulldom_hires.nc (250 m)       ovrough_mult, retdep_mult
  Route_Link.nc (zone links)     mann_mult
  GWBUCKPARM.nc (zone buckets)   coeff_mult, zmax_mult (Zinit = 0.2 Zmax)
"""
import json, os, shutil, sys
import numpy as np, netCDF4 as nc
ZDEF = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5/zone_upper.npz"
CHANGED = ("soil_properties.nc", "Fulldom_hires.nc", "GWBUCKPARM.nc", "Route_Link.nc")
KEYS = ("refkdt_mult", "dksat_mult", "bexp_mult", "smcmax_mult", "slope_mult", "ovrough_mult", "retdep_mult",
        "mann_mult", "coeff_mult", "zmax_mult")

def apply(src, dst, p, zone=ZDEF, tag="params_zone.json"):
    Z = np.load(zone)
    q = {k: 1.0 for k in KEYS}; q.update(p)
    os.makedirs(dst, exist_ok=True)
    for f in os.listdir(src):
        s, d = os.path.join(src, f), os.path.join(dst, f)
        if os.path.lexists(d): os.remove(d)
        if f in CHANGED: shutil.copyfile(s, d)
        else:
            try: os.link(s, d)
            except OSError: shutil.copyfile(s, d)
    lsm, rt, gw, links = Z["lsm"], Z["rt"], Z["gw"], Z["links"]
    with nc.Dataset(os.path.join(dst, "soil_properties.nc"), "a") as s:
        def mul2(v, m, cap=None):                     # (Time, y, x)
            a = np.asarray(s[v][:]); b = a[0]; b = np.where(lsm, b * m, b)
            if cap is not None: b = np.where(lsm, np.minimum(b, cap), b)
            a[0] = b; s[v][:] = a
        def mul3(v, m, cap=None, keepwater=False):    # (Time, layer, y, x)
            a = np.asarray(s[v][:])
            for k in range(a.shape[1]):
                b = a[0, k]; nb = b * m
                if cap is not None: nb = np.minimum(nb, cap)
                if keepwater: nb = np.where(b >= 0.999, b, nb)
                a[0, k] = np.where(lsm, nb, b)
            s[v][:] = a
        mul2("refkdt", q["refkdt_mult"]); mul2("slope", q["slope_mult"], cap=1.0)
        mul3("dksat", q["dksat_mult"]); mul3("bexp", q["bexp_mult"]); mul3("smcmax", q["smcmax_mult"], cap=0.95, keepwater=True)
    with nc.Dataset(os.path.join(dst, "Fulldom_hires.nc"), "a") as f:
        for v, k in (("OVROUGHRTFAC", "ovrough_mult"), ("RETDEPRTFAC", "retdep_mult")):
            a = np.asarray(f[v][:]); f[v][:] = np.where(rt, a * q[k], a)
    with nc.Dataset(os.path.join(dst, "Route_Link.nc"), "a") as r:
        n = np.asarray(r["n"][:]); n[links] = n[links] * q["mann_mult"]; r["n"][:] = n
    with nc.Dataset(os.path.join(dst, "GWBUCKPARM.nc"), "a") as g:
        c = np.asarray(g["Coeff"][:]); c[gw] = c[gw] * q["coeff_mult"]; g["Coeff"][:] = c
        zm = np.asarray(g["Zmax"][:]); zm[gw] = zm[gw] * q["zmax_mult"]; g["Zmax"][:] = zm
        zi = np.asarray(g["Zinit"][:]); zi[gw] = 0.2 * zm[gw]; g["Zinit"][:] = zi
    t = os.path.join(dst, tag)
    if os.path.lexists(t): os.remove(t)               # may be a hard link to SRC's copy when chaining
    json.dump(dict(q, zone=zone), open(t, "w"), indent=1)

if __name__ == "__main__":
    apply(sys.argv[1], sys.argv[2], json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}, *sys.argv[4:5])
