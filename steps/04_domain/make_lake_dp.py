"""Daule-Peripa reservoir polygon for Build_Routing_Stack.py (first test: the only lake).
Copernicus GLO-30 water body mask, classes 2 (lake) + 3 (river), the 8-connected body containing the reservoir's
main basin (-0.871, -79.695), inside -1.25..-0.45 S, -79.98..-79.40 W.  -> lakes.shp (EPSG:4326)."""
import os, numpy as np
from osgeo import gdal, ogr, osr
from scipy import ndimage
gdal.UseExceptions(); ogr.UseExceptions()
H = os.path.dirname(os.path.abspath(__file__))
ds = gdal.Translate("/vsimem/dp.tif", f"{H}/dem_cop30/wbm.vrt", projWin=[-79.98, -0.45, -79.40, -1.25])
a = ds.GetRasterBand(1).ReadAsArray(); gt = ds.GetGeoTransform()
lab, n = ndimage.label(np.isin(a, (2, 3)), structure=np.ones((3, 3)))
j = int((-0.871 - gt[3]) / gt[5]); i = int((-79.695 - gt[0]) / gt[1])
k = lab[j, i] or np.bincount(lab[max(j-20,0):j+20, max(i-20,0):i+20].ravel())[1:].argmax() + 1
m = (lab == k).astype(np.uint8)
mem = gdal.GetDriverByName("MEM").Create("", m.shape[1], m.shape[0], 1, gdal.GDT_Byte)
mem.SetGeoTransform(gt); mem.SetProjection(ds.GetProjection()); mem.GetRasterBand(1).WriteArray(m)
sr = osr.SpatialReference(); sr.ImportFromEPSG(4326); sr.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tmp = ogr.GetDriverByName("Memory").CreateDataSource("t"); tl = tmp.CreateLayer("t", sr, ogr.wkbPolygon)
tl.CreateField(ogr.FieldDefn("v", ogr.OFTInteger))
gdal.Polygonize(mem.GetRasterBand(1), mem.GetRasterBand(1), tl, 0, ["8CONNECTED=8"])
geom = ogr.Geometry(ogr.wkbMultiPolygon)
for f in tl:
    geom = geom.Union(f.GetGeometryRef())
geom = geom.Buffer(0)
ea = osr.SpatialReference(); ea.ImportFromProj4("+proj=cea +lon_0=-79.7 +lat_ts=-0.9 +datum=WGS84"); ea.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
g2 = geom.Clone(); g2.Transform(osr.CoordinateTransformation(sr, ea)); km2 = g2.GetArea() / 1e6
env = geom.GetEnvelope()
out = f"{H}/lakes.shp"; drv = ogr.GetDriverByName("ESRI Shapefile")
if os.path.exists(out): drv.DeleteDataSource(out)
o = drv.CreateDataSource(out); ly = o.CreateLayer("lakes", sr, ogr.wkbMultiPolygon)
for fn, ft in (("lake_id", ogr.OFTInteger), ("name", ogr.OFTString), ("area_km2", ogr.OFTReal)): ly.CreateField(ogr.FieldDefn(fn, ft))
ft = ogr.Feature(ly.GetLayerDefn()); ft.SetGeometry(geom); ft.SetField("lake_id", 1); ft.SetField("name", "Daule-Peripa"); ft.SetField("area_km2", round(km2, 1))
ly.CreateFeature(ft); o = None
print(f"Daule-Peripa: {km2:.0f} km2, lon {env[0]:.3f}..{env[1]:.3f}, lat {env[2]:.3f}..{env[3]:.3f}")
