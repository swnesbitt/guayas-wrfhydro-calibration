# Step 07: Parameter zones (upper Daule, then dam → La Capilla)

**Purpose:** WRF-RRI Hydro models the upper Daule (above the dam) and the lower Daule (dam → La Capilla) separately. To
match that, the PARDIG calibration calibrates two parameter zones in sequence (the RRI calibration uses the whole domain). Each zone has its own target:
- **Upper zone:** CELEC natural inflow to Daule-Peripa (stage 1, step 10).
- **Lower zone:** La Capilla, below the dam (stage 2, step 11).

Outside the zone being calibrated, every parameter stays at the uncalibrated defaults of `domains/base_dry`.

## Upper zone (`zone_upper.py` → `zone_upper.npz`, `zone_upper.json`)

The upper zone is every 250 m routing cell whose D8 path reaches a cell of the reservoir's Route_Link reaches. It is
traced with Fulldom FLOWDIRECTION, using ESRI codes. The reservoir reaches are those with `NHDWaterbodyComID == 1`.
The lake is reach-based, so LAKEGRID is empty.

The cell mask is then carried to the other grids:

| Grid | Rule | Zone |
|---|---|---|
| 250 m routing cells | traced | **4,187.6 km²** |
| 3 km LSM cells | 12 × 12 block share ≥ 0.5 | 464 cells (4,176 km²) |
| GW buckets | most GWBASINS cells in the LSM zone | 113 |
| Route_Link reaches | most LINKID cells in the zone | 178, including the dam reach (index 439) |

**Cross-checks** (`zone_upper.json`):
- The zone is identical, cell for cell, to `calib/subdomain/catchment_mask_full250.npy`, the reservoir catchment used in earlier rounds.
- It shares no cells with the lower zone.

```bash
PYTHONNOUSERSITE=1 /data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python -I zone_upper.py /data/elnino-ec/a/snesbitt/wrfhydro/domain/DOMAIN
# seconds to a minute on the login node; zone_upper.npz is 1.3 MB (not in this repo: regenerate it)
```

## Lower zone (stage 2; not yet built for the PARDIG calibration)

The lower zone is every cell draining to La Capilla's channel cell (Route_Link index 1520), minus the upper zone. It is
carried to the LSM cells, GW buckets and links the same way. `zone_mask.py` (round 3, v2) builds exactly this.

```bash
python -I zone_mask.py /data/elnino-ec/a/snesbitt/wrfhydro/calib5/domains/base_dry    # writes calib3/zone.npz (hard-coded OUT)
cp /data/elnino-ec/a/snesbitt/wrfhydro/calib3/zone.npz /data/elnino-ec/a/snesbitt/wrfhydro/calib5/zone_lower.npz
```

- **Already built:** `calib3/zone.npz` exists, and the live PARDIG calibration README says it is the same zone. Copying it is enough.
- **Before you run `zone_mask.py`:** edit its `OUT=` line, or it overwrites the round-3 file.
- **History:** v1 of the zone mask matched GW basin indices against link IDs and scattered the zone across the south. Trace with D8, as v2 does.
- **Size:** about 5,000 km².

## Applying parameters in a zone (`apply_zone5.py`)

`apply_zone5.apply(SRC_DOMAIN, DST_DOMAIN, params, ZONE.npz)` copies a domain and multiplies parameters **only inside
the zone**:

| File | Multipliers |
|---|---|
| `soil_properties.nc` (LSM grid) | refkdt; dksat, bexp, smcmax per layer (smcmax capped 0.95, water cells left); slope (capped 1) |
| `Fulldom_hires.nc` (250 m) | OVROUGHRTFAC, RETDEPRTFAC |
| `Route_Link.nc` (zone links) | Manning n |
| `GWBUCKPARM.nc` (zone buckets) | Coeff, Zmax; Zinit = 0.2 Zmax |

Stage 2 chains two calls:
```python
apply(base_dry, upper_best, best_params.json["upper"], zone_upper.npz)
apply(upper_best, eval/DOMAIN, lower_params, zone_lower.npz, tag="params_lower.json")
```

## Hard-coded paths

`W=/data/elnino-ec/a/snesbitt/wrfhydro` and the default zone file `calib5/zone_upper.npz` in `zone_upper.py` and `apply_zone5.py`; `OUT` in `zone_mask.py`.
