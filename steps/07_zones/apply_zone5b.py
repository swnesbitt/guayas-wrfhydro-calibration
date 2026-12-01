"""calib5 stage 2 (restart 2026-11-30, "dds3"): apply_zone5.py plus two lower-zone multipliers that stage 1 and the
first stage 2 held fixed.  Copy a DOMAIN and multiply parameters ONLY inside a zone mask:
  everything apply_zone5.apply does (refkdt, slope, dksat, bexp, smcmax, ovrough, retdep, mann, coeff, zmax), and
  Fulldom_hires.nc LKSATFAC (250 m routing grid, zone 'rt' cells)  *= lksatfac_mult   (default domain value 1000;
      the model uses LKSATRT = LKSAT(hydro2dtbl.nc) * LKSATFAC * soil-moisture scale, Noah_distr_routing.F90)
  GWBUCKPARM.nc Expon (zone 'gw' buckets)                         *= expon_mult      (default 3; GWBASESWCRT = 1)
Missing keys = 1 (unchanged from SRC).  With lksatfac_mult = expon_mult = 1 the result is byte-identical in its model
variables to apply_zone5.apply (checked by the dds3 smoke test).
    python apply_zone5b.py SRC_DOMAIN DST_DOMAIN params.json [ZONE.npz]
"""
import json, os, sys
import numpy as np, netCDF4 as nc
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import apply_zone5                                   # noqa: E402
ZDEF = apply_zone5.ZDEF
KEYS = apply_zone5.KEYS + ("lksatfac_mult", "expon_mult")


def apply(src, dst, p, zone=ZDEF, tag="params_zone.json"):
    q = {k: 1.0 for k in KEYS}; q.update(p)
    apply_zone5.apply(src, dst, {k: q[k] for k in apply_zone5.KEYS}, zone, tag=tag)   # copies Fulldom/GWBUCKPARM
    Z = np.load(zone); rt, gw = Z["rt"], Z["gw"]
    if q["lksatfac_mult"] != 1.0:
        with nc.Dataset(os.path.join(dst, "Fulldom_hires.nc"), "a") as f:
            a = np.asarray(f["LKSATFAC"][:]); f["LKSATFAC"][:] = np.where(rt, a * q["lksatfac_mult"], a)
    if q["expon_mult"] != 1.0:
        with nc.Dataset(os.path.join(dst, "GWBUCKPARM.nc"), "a") as g:
            e = np.asarray(g["Expon"][:]); e[gw] = e[gw] * q["expon_mult"]; g["Expon"][:] = e
    t = os.path.join(dst, tag)
    if os.path.lexists(t): os.remove(t)
    json.dump(dict(q, zone=zone), open(t, "w"), indent=1)


if __name__ == "__main__":
    apply(sys.argv[1], sys.argv[2], json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}, *sys.argv[4:5])
