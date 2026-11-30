"""Second pass inputs for Build_Routing_Stack.py, from the first pass's DOMAIN/Fulldom_hires.nc:

forecast_points_snapped.csv  each WRF-RRI point moved to the channel cell with the largest FLOWACC within SNAP_M
                             (the 250 m channel misses the 15" RRI cell centers by a few hundred meters)
lakes_model.shp              lakes.shp reprojected to the routing grid's own CRS (Fulldom crs esri_pe_string), so
                             the preprocessor does not transform it (its own transform found 0 reaches in the lake:
                             lat/lon axis order under GDAL 3)
"""
import csv, os
import numpy as np
import netCDF4 as nc
from osgeo import ogr, osr
ogr.UseExceptions(); osr.UseExceptions()

H = os.path.dirname(os.path.abspath(__file__))
SNAP_M = 3000.0
d = nc.Dataset(f"{H}/DOMAIN/Fulldom_hires.nc")
ch = d["CHANNELGRID"][:].filled(-9999) if hasattr(d["CHANNELGRID"][:], "filled") else d["CHANNELGRID"][:]
fa = np.asarray(d["FLOWACC"][:], np.float64)
la, lo = np.asarray(d["LATITUDE"][:]), np.asarray(d["LONGITUDE"][:])
onch = ch >= 0
rows = list(csv.DictReader(open(f"{H}/forecast_points.csv")))
with open(f"{H}/forecast_points_snapped.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["FID", "LAT", "LON", "NAME"])
    for r in rows:
        y, x = float(r["LAT"]), float(r["LON"])
        dist = np.hypot((la - y) * 111320, (lo - x) * 111320 * np.cos(np.radians(y)))
        m = onch & (dist <= SNAP_M)
        if not m.any():
            print(f"{r['NAME']}: no channel within {SNAP_M} m"); continue
        k = np.argmax(np.where(m, fa, -1))
        j, i = np.unravel_index(k, fa.shape)
        print(f"{r['NAME']:18s} moved {dist[j, i]:5.0f} m, FLOWACC {fa[j, i] * 0.0625:8.0f} km2")
        w.writerow([r["FID"], round(float(la[j, i]), 5), round(float(lo[j, i]), 5), r["NAME"]])

wkt = d["crs"].getncattr("esri_pe_string")
dst_sr = osr.SpatialReference(); dst_sr.ImportFromWkt(wkt); dst_sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
src = ogr.Open(f"{H}/lakes.shp"); sl = src.GetLayer()
src_sr = sl.GetSpatialRef(); src_sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(src_sr, dst_sr)
out = f"{H}/lakes_model.shp"; drv = ogr.GetDriverByName("ESRI Shapefile")
if os.path.exists(out): drv.DeleteDataSource(out)
o = drv.CreateDataSource(out); ol = o.CreateLayer("lakes_model", dst_sr, ogr.wkbMultiPolygon)
dfn = sl.GetLayerDefn()
for i in range(dfn.GetFieldCount()): ol.CreateField(dfn.GetFieldDefn(i))
for f in sl:
    g = f.GetGeometryRef().Clone(); g.Transform(tr)
    nf = ogr.Feature(ol.GetLayerDefn()); nf.SetGeometry(g)
    for i in range(dfn.GetFieldCount()): nf.SetField(i, f.GetField(i))
    ol.CreateFeature(nf)
    e = g.GetEnvelope(); print("lake in model CRS: x", round(e[0]), round(e[1]), "y", round(e[2]), round(e[3]))
o = None
print("routing grid x", float(d["x"][0]), float(d["x"][-1]), "y", float(d["y"][0]), float(d["y"][-1]))
