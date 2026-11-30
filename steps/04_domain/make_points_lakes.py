"""Forecast points CSV and reservoir polygons for Build_Routing_Stack.py.

    python -s make_points_lakes.py      (wrfh_gis env)

forecast_points.csv   FID,LAT,LON,NAME: the WRF-RRI Hydro points (rri.json), minus Guayaquil_centre (not a channel)
lakes.shp             Copernicus GLO-30 water body mask class 2 (lake/reservoir) polygons >= MIN_KM2 inside the
                      domain (Daule-Peripa, Baba, Chongon, ...); EPSG:4326
"""
import csv, glob, json, os
import numpy as np
from osgeo import gdal, ogr, osr
gdal.UseExceptions()

H = os.path.dirname(os.path.abspath(__file__))
MIN_KM2 = 5.0
P = json.load(open(f"{H}/domain_plan.json"))

rj = sorted(glob.glob("/data/elnino-ec/a/snesbitt/wrf_datos/data/*/rri/rri.json"))[-1]
pts = [p for p in json.load(open(rj))["points"] if p["id"] != "Guayaquil_centre"]
with open(f"{H}/forecast_points.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["FID", "LAT", "LON", "NAME"])
    for k, p in enumerate(pts, 1):
        w.writerow([k, p["lat"], p["lon"], p["id"]])
print(f"{len(pts)} forecast points from {rj}")

# lakes from the water body mask
vrt = gdal.BuildVRT(f"{H}/dem_cop30/wbm.vrt", sorted(glob.glob(f"{H}/dem_cop30/wbm/*_WBM.tif")))
vrt = None
w, s, e, n = P["lon"][0], P["lat"][0], P["lon"][1], P["lat"][1]
ds = gdal.Translate("/vsimem/wbm.tif", f"{H}/dem_cop30/wbm.vrt", projWin=[w, n, e, s])
a = ds.GetRasterBand(1).ReadAsArray()
print("WBM classes:", {int(v): int((a == v).sum()) for v in np.unique(a)})
lake = gdal.GetDriverByName("MEM").Create("", ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte)
lake.SetGeoTransform(ds.GetGeoTransform()); lake.SetProjection(ds.GetProjection())
lake.GetRasterBand(1).WriteArray((a == 2).astype(np.uint8))
sr = osr.SpatialReference(); sr.ImportFromEPSG(4326); sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
mem = ogr.GetDriverByName("Memory").CreateDataSource("m")
ml = mem.CreateLayer("l", sr, ogr.wkbPolygon); ml.CreateField(ogr.FieldDefn("v", ogr.OFTInteger))
gdal.Polygonize(lake.GetRasterBand(1), lake.GetRasterBand(1), ml, 0, ["8CONNECTED=8"])
ea = osr.SpatialReference(); ea.ImportFromProj4("+proj=cea +lon_0=-79.5 +lat_ts=-1.5 +datum=WGS84")
ea.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(sr, ea)
out = f"{H}/lakes.shp"
drv = ogr.GetDriverByName("ESRI Shapefile")
if os.path.exists(out):
    drv.DeleteDataSource(out)
ds2 = drv.CreateDataSource(out); ly = ds2.CreateLayer("lakes", sr, ogr.wkbPolygon)
for fn, ft in (("lake_id", ogr.OFTInteger), ("area_km2", ogr.OFTReal), ("lat", ogr.OFTReal), ("lon", ogr.OFTReal)):
    ly.CreateField(ogr.FieldDefn(fn, ft))
k = 0
for f in ml:
    g = f.GetGeometryRef().Clone(); g2 = g.Clone(); g2.Transform(tr)
    km2 = g2.GetArea() / 1e6
    if km2 < MIN_KM2:
        continue
    k += 1; c = g.Centroid()
    o = ogr.Feature(ly.GetLayerDefn()); o.SetGeometry(g.Buffer(0))
    o.SetField("lake_id", k); o.SetField("area_km2", round(km2, 2)); o.SetField("lat", round(c.GetY(), 4)); o.SetField("lon", round(c.GetX(), 4))
    ly.CreateFeature(o)
    print(f"lake {k}: {km2:7.1f} km2 at {c.GetY():.3f}, {c.GetX():.3f}")
ds2 = None
print(f"{k} lakes >= {MIN_KM2} km2 -> {out}")
