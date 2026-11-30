"""calib5 stage 2: build + check zone_lower.npz (= calib3/zone.npz minus 5 tied GW buckets, dam -> La Capilla, v2 D8 mask) against zone_upper.npz.
  disjoint from the upper zone on every grid; rt == La Capilla basin minus the upper zone; writes zone_lower.json.
    PYTHONNOUSERSITE=1 py3 -I check_zone_lower.py"""
import json, numpy as np, netCDF4 as nc
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; C = f"{W}/calib5"
U = np.load(f"{C}/zone_upper.npz"); L = dict(np.load(f"{W}/calib3/zone.npz"))
# 5 two-cell GW buckets split 1:1 between the zones pass the >= 0.5 share test in BOTH masks (calib3 built its mask
# independently). The upper zone owns them (stage 1 already calibrated them); drop them from the lower zone, else the
# chained apply_zone5 calls would multiply their Coeff/Zmax twice.
tie = L["gw"] & U["gw"]; L["gw"] = L["gw"] & ~U["gw"]
np.savez(f"{C}/zone_lower.npz", **L)
link = np.asarray(nc.Dataset(f"{C}/domains/base_dry/Route_Link.nc")["link"][:])
basin = L["basin"]; lt, ut = L["rt"], U["rt"]
out = dict(source="calib3/zone.npz (zone v2, calib3/zone_mask.py)",
           lower_km2=round(lt.sum() * 0.0625, 1), upper_km2=round(ut.sum() * 0.0625, 1),
           lacapilla_basin_km2=round(basin.sum() * 0.0625, 1),
           upper_inside_basin=round(float((ut & basin).sum() / ut.sum()), 4),
           rt_equals_basin_minus_upper=bool((lt == (basin & ~ut)).all()),
           rt_cells_basin_not_in_either=int((basin & ~lt & ~ut).sum()),
           shared_rt_cells=int((lt & ut).sum()), shared_lsm_cells=int((L["lsm"] & U["lsm"]).sum()),
           shared_gw_buckets=int((L["gw"] & U["gw"]).sum()),
           shared_links=int(len(set(L["links"].tolist()) & set(U["links"].tolist()))),
           gw_tie_buckets_given_to_upper=[int(i) for i in tie.nonzero()[0]], lsm_cells=int(L["lsm"].sum()), lsm_km2=float(L["lsm"].sum() * 9.0), gw_buckets=int(L["gw"].sum()),
           links=int(len(L["links"])), lacapilla_link_1520_in_zone=bool(1520 in set(L["links"].tolist())),
           lacapilla_feature_id=int(link[1520]), dam_link_439_in_zone=bool(439 in set(L["links"].tolist())))
out["ok"] = (out["shared_rt_cells"] == 0 and out["shared_lsm_cells"] == 0 and out["shared_gw_buckets"] == 0
             and out["shared_links"] == 0 and out["rt_equals_basin_minus_upper"] and out["upper_inside_basin"] == 1.0)
json.dump(out, open(f"{C}/zone_lower.json", "w"), indent=1); print(json.dumps(out, indent=1))
