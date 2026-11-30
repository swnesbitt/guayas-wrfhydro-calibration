"""Cut the WRF-Hydro land grid out of WRF geo_em.d02 and mosaic the Copernicus GLO-30 DEM over it.

    python make_geo_and_dem.py      (wrfh_gis env)

geo_em.guayas.nc   d02 rows/cols from domain_plan.json (cell-for-cell with wrfout_d02, so the forcing needs no
                   regridding); dimensions, *_GRID_DIMENSION and all 16 corner_lats/corner_lons recomputed
                   (the GIS preprocessor georeferences from corner index 13, the upper-left cell corner).
dem_cop30.tif      GLO-30 mosaic, EPSG:4326, clipped to the domain + 0.05 deg; sea (0) kept as 0.
"""
import json, os, glob
import numpy as np
import netCDF4 as nc
from osgeo import gdal

H = os.path.dirname(os.path.abspath(__file__))
SRC = "/data/elnino-ec/a/snesbitt/wrf_ec2/domains/fast_test/geo_em.d02.nc"
P = json.load(open(f"{H}/domain_plan.json"))
r0, r1 = P["d02_rows"]; c0, c1 = P["d02_cols"]
ny, nx = r1 - r0 + 1, c1 - c0 + 1

src = nc.Dataset(SRC)
out = f"{H}/geo_em.guayas.nc"
dst = nc.Dataset(out + ".tmp", "w", format=src.data_model)
sizes = {"west_east": nx, "south_north": ny, "west_east_stag": nx + 1, "south_north_stag": ny + 1}
for name, d in src.dimensions.items():
    dst.createDimension(name, None if d.isunlimited() else sizes.get(name, len(d)))
for name, v in src.variables.items():
    o = dst.createVariable(name, v.dtype, v.dimensions)
    o.setncatts({a: v.getncattr(a) for a in v.ncattrs()})
    sl = []
    for dn in v.dimensions:
        sl.append({"west_east": slice(c0, c1 + 1), "west_east_stag": slice(c0, c1 + 2),
                   "south_north": slice(r0, r1 + 1), "south_north_stag": slice(r0, r1 + 2)}.get(dn, slice(None)))
    o[:] = v[tuple(sl)]
att = {a: src.getncattr(a) for a in src.ncattrs()}
att["WEST-EAST_GRID_DIMENSION"] = np.int32(nx + 1)
att["SOUTH-NORTH_GRID_DIMENSION"] = np.int32(ny + 1)
att["WEST-EAST_PATCH_END_UNSTAG"] = np.int32(nx); att["WEST-EAST_PATCH_END_STAG"] = np.int32(nx + 1)
att["SOUTH-NORTH_PATCH_END_UNSTAG"] = np.int32(ny); att["SOUTH-NORTH_PATCH_END_STAG"] = np.int32(ny + 1)
g = lambda k: dst.variables[k][0]
M, U, V, C = (g("XLAT_M"), g("XLONG_M")), (g("XLAT_U"), g("XLONG_U")), (g("XLAT_V"), g("XLONG_V")), (g("XLAT_C"), g("XLONG_C"))
lats, lons = [], []
for la, lo in (M, U, V, C):                       # order per WPS: LL, UL, UR, LR for mass, U, V, then cell corners
    for j, i in ((0, 0), (-1, 0), (-1, -1), (0, -1)):
        lats.append(float(la[j, i])); lons.append(float(lo[j, i]))
att["corner_lats"] = np.array(lats, np.float32); att["corner_lons"] = np.array(lons, np.float32)
att["TITLE"] = att.get("TITLE", "") + f" | WRF-Hydro Guayas cut: d02 rows {r0}-{r1}, cols {c0}-{c1} (0-based)"
dst.setncatts(att)
dst.close(); os.replace(out + ".tmp", out)
# sanity: corner 13 vs the original grid
o = nc.Dataset(SRC)
print("cut", nx, "x", ny, "| UL corner (13):", lats[13], lons[13], "| original XLAT_C/XLONG_C there:",
      float(o["XLAT_C"][0][r1 + 1, c0]), float(o["XLONG_C"][0][r1 + 1, c0]))
print("orig corner_lats[13]:", o.getncattr("corner_lats")[13], "full-grid XLAT_C[-1,0]:", float(o["XLAT_C"][0][-1, 0]))

# DEM mosaic
tiles = sorted(glob.glob(f"{H}/dem_cop30/tiles/*.tif"))
vrt = gdal.BuildVRT(f"{H}/dem_cop30/mosaic.vrt", tiles); vrt = None
w, s, e, n = P["lon"][0] - .05, P["lat"][0] - .05, P["lon"][1] + .05, P["lat"][1] + .05
gdal.Translate(f"{H}/dem_cop30.tif", f"{H}/dem_cop30/mosaic.vrt", projWin=[w, n, e, s],
               creationOptions=["COMPRESS=DEFLATE", "TILED=YES", "BIGTIFF=IF_SAFER"])
d = gdal.Open(f"{H}/dem_cop30.tif"); a = d.GetRasterBand(1).ReadAsArray()
print("dem", d.RasterXSize, "x", d.RasterYSize, "min/max", float(a.min()), float(a.max()), "zero (sea) frac", float((a <= 0).mean()))
