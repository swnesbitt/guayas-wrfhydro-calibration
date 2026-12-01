"""calib5/sensitivity test 2: a COPY of a DOMAIN whose Route_Link.nc gets the three variables WRF-Hydro v5.4 needs
for compound_channel = .TRUE. (module_HYDRO_io.F90 read_route_link_netcdf, all fatal if missing): TopWdth, TopWdthCC,
nCC.  Every other file is hard-linked to the source domain (nothing in the source is modified).

The domain has no TopWdth, and the compound formulation needs one because it sets bankfull depth
bfd = (TopWdth - BtmWdth) / (2 z), z = 1 / ChSlp (module_channel_routing.F90 SUBMUSKINGCUNGE).  Our channels are the
order-based trapezoids (order 5: Bw 7.4 m, z 25), so a regression width (Bieger et al. 2015: 67 m / 2.1 m at La Capilla)
would hold only ~115 m3/s in this trapezoid, below the regulated base flow.  Bankfull is therefore set hydraulically:
  Q_bf(link) = QBF_LC * (A / A_LC) ** 0.8          A = link drainage area from Fulldom FLOWACC (max over the link's
                                                   LINKID cells, 0.0625 km2 cells); A_LC = 9183.4 km2 (La Capilla)
  bfd        = depth at which Manning (n, So, Bw, z of the link, as in the domain) carries Q_bf in the trapezoid
  TopWdth    = Bw + 2 z bfd
  TopWdthCC  = 3 * TopWdth     (NWM convention)
  nCC        = 2 * n           (NWM convention)
QBF_LC 1100 m3/s ~ the 1.5-yr annual maximum of CELEC daily Q_lacapilla 2013-2025 (median annual max 1203).
SCOPE "lower": only the zone_lower links (dam -> La Capilla, 204 reaches); every other link gets TopWdth = TopWdthCC =
nCC = 0, which the routing treats exactly as compound off (Bw > Tw -> infinite bankfull, TwCC = 0 -> no compound).
SCOPE "all": every link.
    python make_cc_domain.py SRC_DOMAIN DST_DOMAIN QBF_LC {lower|all}
"""
import json, os, shutil, sys
import numpy as np, netCDF4 as nc, pandas as pd

C5 = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"
A_LC, ROW_LC = 9183.375, 1520


def manning_q(h, n, so, bw, z):
    a = (bw + z * h) * h; p = bw + 2 * h * np.sqrt(1 + z * z)
    return a / n * (a / p) ** (2 / 3) * np.sqrt(so)


def main(src, dst, qbf_lc, scope):
    qbf_lc = float(qbf_lc); assert scope in ("lower", "all")
    os.makedirs(dst, exist_ok=False)
    for f in os.listdir(src):
        if f == "Route_Link.nc": shutil.copyfile(f"{src}/{f}", f"{dst}/{f}")
        else: os.link(f"{src}/{f}", f"{dst}/{f}")
    fd = nc.Dataset(f"{src}/Fulldom_hires.nc")
    L = np.asarray(fd["LINKID"][:]).astype(np.int64); A = np.asarray(fd["FLOWACC"][:]).astype(np.int64); fd.close()
    m = L > 0; amax = pd.Series(A[m]).groupby(L[m]).max()
    r = nc.Dataset(f"{dst}/Route_Link.nc", "a")
    link = np.asarray(r["link"][:]); n = np.asarray(r["n"][:], float); so = np.maximum(np.asarray(r["So"][:], float), 1e-5)
    bw = np.asarray(r["BtmWdth"][:], float); cs = np.asarray(r["ChSlp"][:], float); z = np.where(cs == 0, 1.0, 1.0 / cs)
    da = np.array([amax.get(l, np.nan) for l in link]) * 0.0625
    assert not np.isnan(da).any() and abs(da[ROW_LC] - A_LC) < 1
    qbf = qbf_lc * (da / A_LC) ** 0.8
    lo, hi = np.zeros_like(qbf), np.full_like(qbf, 50.0)
    for _ in range(80):                                     # bisection on depth
        mid = 0.5 * (lo + hi); big = manning_q(mid, n, so, bw, z) > qbf; hi = np.where(big, mid, hi); lo = np.where(big, lo, mid)
    bfd = 0.5 * (lo + hi); tw = bw + 2 * z * bfd
    sel = np.ones(len(link), bool)
    if scope == "lower": sel[:] = False; sel[np.load(f"{C5}/zone_lower.npz")["links"]] = True
    TW = np.where(sel, tw, 0.0); TWCC = np.where(sel, 3 * tw, 0.0); NCC = np.where(sel, 2 * n, 0.0)
    for name, val, ln, units in (("TopWdth", TW, "Bankfull top width (sensitivity: Manning depth for area-scaled Q_bf)", "m"),
                                 ("TopWdthCC", TWCC, "Compound channel top width (3 x TopWdth)", "m"),
                                 ("nCC", NCC, "Compound channel Manning's n (2 x n)", "")):
        v = r.createVariable(name, "f4", ("feature_id",)); v[:] = val.astype("f4"); v.long_name = ln
        if units: v.units = units
        v.coordinates = "lat lon"; v.grid_mapping = "crs"
    r.sensitivity_note = f"calib5/sensitivity make_cc_domain.py QBF_LC={qbf_lc} scope={scope}"
    r.close()
    info = {"src": src, "qbf_lacapilla": qbf_lc, "scope": scope, "links_compound": int(sel.sum()),
            "lacapilla": {"da_km2": round(da[ROW_LC], 1), "qbf": round(qbf[ROW_LC], 1), "bfd_m": round(bfd[ROW_LC], 2),
                          "TopWdth": round(tw[ROW_LC], 1), "n": round(n[ROW_LC], 4)},
            "dam_reach_439": {"da_km2": round(da[439], 1), "qbf": round(qbf[439], 1), "bfd_m": round(bfd[439], 2),
                              "TopWdth": round(tw[439], 1)},
            "selected_bfd_m_pct": [round(float(x), 2) for x in np.percentile(bfd[sel], [5, 50, 95])],
            "selected_TopWdth_pct": [round(float(x), 1) for x in np.percentile(tw[sel], [5, 50, 95])]}
    json.dump(info, open(f"{dst}/CC_INFO.json", "w"), indent=1); print(json.dumps(info))


if __name__ == "__main__":
    main(*sys.argv[1:])
