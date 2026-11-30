"""DEM for the second routing pass: Copernicus GLO-30 (ocean masked) averaged onto the exact 250 m routing grid,
with the WRF-RRI Hydro river network burned in.

    python -s burn_dem.py      (wrfh_gis env) -> dem_250m_burned.tif

Why: in the flat Guayas delta the 30 m surface model (trees, buildings) puts the rivers 1-3 km from the RRI
(HydroSHEDS-conditioned) channels and the forecast points.  Burning at 30 m would be averaged away by the 250 m
resampling, so the DEM is resampled here, on the grid of the first pass's Fulldom_hires.nc (x/y cell centers,
crs esri_pe_string), and the river cells are lowered there.
River network: RRI topo_500m (15", 473 x 528 from -80.595, -2.4367): cells with acc >= ACC_MIN joined to their
D8 downstream cell, rasterized all-touched, lowered by BURN_M.  South of 2.44 S (outside RRI) the DEM is unburned.
"""
import os
import numpy as np
import netCDF4 as nc
from osgeo import gdal, ogr, osr
gdal.UseExceptions(); ogr.UseExceptions()

H = os.path.dirname(os.path.abspath(__file__))
TOPO = "/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/topo_500m"
ACC_MIN = 100        # RRI cells (~0.21 km2 each): ~21 km2, near the WRF-Hydro channel threshold (200 x 0.0625 km2)
BURN_M = 20.0

f = nc.Dataset(f"{H}/DOMAIN/Fulldom_hires.nc")
x, y = np.asarray(f["x"][:]), np.asarray(f["y"][:])
dx = float(x[1] - x[0]); dy = float(y[1] - y[0])            # dy < 0: row 0 is north
nx, ny = len(x), len(y)
gt = (float(x[0]) - dx / 2, dx, 0.0, float(y[0]) - dy / 2, 0.0, dy)
wkt = f["crs"].getncattr("esri_pe_string")
sr = osr.SpatialReference(); sr.ImportFromWkt(wkt); sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
print(f"routing grid {nx} x {ny}, {dx:.1f} m")

w = gdal.Warp("/vsimem/d250.tif", f"{H}/dem_cop30_land.tif", dstSRS=sr.ExportToWkt(),
              outputBounds=[gt[0], gt[3] + dy * ny, gt[0] + dx * nx, gt[3]], width=nx, height=ny,
              resampleAlg="average", srcNodata=-9999, dstNodata=-9999)
z = w.GetRasterBand(1).ReadAsArray().astype(np.float32)

def asc(name):
    with open(f"{TOPO}/{name}") as fh:
        hdr = {}
        for _ in range(6):
            k, v = fh.readline().split(); hdr[k.lower()] = float(v)
        a = np.loadtxt(fh)
    return hdr, a
hdr, acc = asc("acc.txt"); _, dr = asc("dir.txt")
x0, y0, cs, nr = hdr["xllcorner"], hdr["yllcorner"], hdr["cellsize"], int(hdr["nrows"])
lon = lambda c: x0 + (c + .5) * cs
lat = lambda r: y0 + (nr - r - .5) * cs
step = {1: (0, 1), 2: (1, 1), 4: (1, 0), 8: (1, -1), 16: (0, -1), 32: (-1, -1), 64: (-1, 0), 128: (-1, 1)}
geo = osr.SpatialReference(); geo.ImportFromEPSG(4326); geo.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(geo, sr)
mem = ogr.GetDriverByName("MEM").CreateDataSource("r"); ly = mem.CreateLayer("riv", sr, ogr.wkbLineString)
n = 0
for r, c in zip(*np.where(acc >= ACC_MIN)):
    s = step.get(int(dr[r, c]))
    if s is None:
        continue
    r2, c2 = r + s[0], c + s[1]
    if not (0 <= r2 < acc.shape[0] and 0 <= c2 < acc.shape[1]):
        continue
    g = ogr.Geometry(ogr.wkbLineString); g.AddPoint_2D(lon(c), lat(r)); g.AddPoint_2D(lon(c2), lat(r2)); g.Transform(tr)
    ft = ogr.Feature(ly.GetLayerDefn()); ft.SetGeometry(g); ly.CreateFeature(ft); n += 1
burn = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Byte)
burn.SetGeoTransform(gt); burn.SetProjection(sr.ExportToWkt())
gdal.RasterizeLayer(burn, [1], ly, burn_values=[1], options=["ALL_TOUCHED=TRUE"])
# Estuary as sea: lake/river water of the Copernicus water body mask (mode-resampled to this grid) that connects to
# the open ocean, south of ESTUARY_LAT (keeps the Guayas at Guayaquil/Duran and every forecast point on land).  Without
# it the southern rivers (Taura, Bulubulu, Canar, Naranjal) ran along the coastal shrimp-pond strip to one outlet.
from scipy import ndimage
ESTUARY_LAT = -2.25
wbm = gdal.Warp("/vsimem/wbm250.tif", f"{H}/dem_cop30/wbm.vrt", dstSRS=sr.ExportToWkt(),
                outputBounds=[gt[0], gt[3] + dy * ny, gt[0] + dx * nx, gt[3]], width=nx, height=ny, resampleAlg="mode")
wb = wbm.GetRasterBand(1).ReadAsArray()
lat2d = np.asarray(f["LATITUDE"][:])
water = np.isin(wb, (1, 2, 3)) & ((lat2d < ESTUARY_LAT) | (wb == 1))
lab, _ = ndimage.label(water, structure=np.ones((3, 3)))
keep = np.unique(lab[(wb == 1) & (lab > 0)])
est = np.isin(lab, keep) & (wb != 1) & (z > -9000)
z[est] = -9999.0
print(f"estuary/pond water south of {ESTUARY_LAT} connected to the ocean, set to sea: {int(est.sum())} cells ({est.sum() * dx * dx / 1e6:.0f} km2)")
b = burn.GetRasterBand(1).ReadAsArray().astype(bool) & (z > -9000)
z[b] -= BURN_M
print(f"{n} RRI river segments (acc >= {ACC_MIN}); {int(b.sum())} routing cells lowered by {BURN_M} m")
o = gdal.GetDriverByName("GTiff").Create(f"{H}/dem_250m_burned.tif", nx, ny, 1, gdal.GDT_Float32, ["COMPRESS=DEFLATE"])
o.SetGeoTransform(gt); o.SetProjection(sr.ExportToWkt()); ob = o.GetRasterBand(1); ob.SetNoDataValue(-9999); ob.WriteArray(z); o = None
print("wrote dem_250m_burned.tif")
