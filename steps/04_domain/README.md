# Step 04: Domain (`domain/DOMAIN`)

**Purpose:** this step builds the WRF-Hydro domain once:
- a 3 km land grid cut from the WRF ensemble's d02, so that WRF/MPAS output needs no regridding in operations;
- 250 m terrain routing;
- reach-based channels (Route_Link);
- the Daule-Peripa reservoir as a reach-based lake;
- spatial soils.

Neither calibration rebuilds it. `make_base_domain.py` (step 06) hard-links `domain/DOMAIN` and changes only `wrfinput.nc`.
The domain was built on 2026-11-27.

| | |
|---|---|
| Land grid | d02 rows 102–217, cols 110–189 → 116 × 80 cells at 3 km, Mercator (lat −3.27 to −0.14, lon −80.69 to −78.53) |
| Coverage | Guayas province plus every basin that drains into or through it: 44,767 km² contributing (`figures/domain_plan.png`) |
| Routing grid | 250 m (AGGFACTRT 12), 1392 × 960 cells; stream threshold 200 cells |
| Terrain | Copernicus GLO-30, ocean masked. Estuary and shrimp-pond water south of 2.25°S that connects to the sea is kept as water. WRF-RRI Hydro's HydroSHEDS 15″ rivers are burned 20 m into the 250 m DEM, so both models share one river network |
| Result | Guayas basin 32,383 km² (WRF-RRI Hydro: 32,380 km²) (`figures/basins_final.png`) |
| Lake | Daule-Peripa, from the GLO-30 water-body mask; reach-based (13 Route_Link reaches with `NHDWaterbodyComID == 1`); LAKEGRID empty |
| Forecast points | WRF-RRI Hydro's points, snapped to channel cells by matching drainage area |
| Land surface | MODIS land use and soils from geo_em; `soil_properties.nc` and `hydro2dtbl.nc` from the preprocessor (spatial soils) |

## Files in `domain/DOMAIN`

| File | Contents |
|---|---|
| `geo_em.guayas.nc` | the land grid |
| `wrfinput.nc` | initial state; SMOIS uniform 0.20/0.21/0.25/0.27 before step 06 |
| `soil_properties.nc` | spatial soil parameters |
| `hydro2dtbl.nc` | 2-D routing table |
| `Fulldom_hires.nc` | the 250 m routing grid |
| `Route_Link.nc` | channel reaches |
| `LAKEPARM.nc` | lake parameters |
| `GWBASINS.nc`, `GWBUCKPARM.nc` | groundwater buckets |
| `GEOGRID_LDASOUT_Spatial_Metadata.nc` | spatial metadata |
| `lakes.*`, `streams.*` shapefiles | lake and stream geometry |

## Order of operations

The GIS preprocessor runs in the `wrfh_gis` conda env (`../../envs/wrfh_gis.yml`, numpy 1.26, libgdal-netcdf, f90nml),
patched with `../../patches/wrf_hydro_gis_preprocessor.patch`. **Run the preprocessor on the login node:**
WhiteboxTools panics under Slurm CPU limits. The Slurm attempt, job 1237117, failed in 6 s.

```bash
source /data/NASA/a/snesbitt/mambaforge/etc/profile.d/conda.sh; conda activate wrfh_gis
export WBT_PATH=$CONDA_PREFIX/bin PYTHONNOUSERSITE=1
cd /data/elnino-ec/a/snesbitt/wrfhydro/domain
python plan_domain.py            # GMTED2010 30" D8 contributing area -> domain_plan.json, domain_plan.png (py3 env)
python make_geo_and_dem.py       # cut geo_em.guayas.nc from the WRF d02 geo_em; mosaic GLO-30 tiles -> dem_cop30.tif
python -s make_points_lakes.py   # forecast_points.csv (WRF-RRI Hydro points) and lakes.shp (GLO-30 water-body mask)
#   (make_lake_dp.py: Daule-Peripa only, the very first test)
bash routing_stack.sh            # pass 1: Build_Routing_Stack.py -i geo_em.guayas.nc -d dem_cop30.tif -R 12 -t 200 -r True
                                 #          --CSV forecast_points.csv -l lakes.shp -o routing_guayas_250m.zip
python -s fix_points_lakes.py    # from pass 1's Fulldom: lakes_model.shp in the routing CRS; first snap of the points
python -s burn_dem.py            # GLO-30 averaged onto the exact 250 m grid, RRI rivers burned 20 m -> dem_250m_burned.tif
python snap_points.py            # snap points by drainage area -> forecast points CSV
# final pass (as logged in routing_guayas_250m.log):
python -s $SRC/wrfhydro_gis/Build_Routing_Stack.py -i geo_em.guayas.nc -d dem_250m_burned.tif -R 12 -t 200 -r True \
    --CSV forecast_points_in.csv -l lakes_model.shp -o routing_guayas_250m.zip
unzip -o routing_guayas_250m.zip -d DOMAIN     # NEVER delete DOMAIN/: it also holds wrfinput.nc and the soil files
python set_lakeparm.py           # Daule-Peripa level-pool first guess (LkMxE 86, WeirE 85, OrificeE 70.4, LkArea 225 km2)
python map_basins.py             # basins_final.png (py3 env)
```

**Not fully scripted.** On 2026-11-27, 13:53–13:54, `wrfinput.nc`, `soil_properties.nc` and `hydro2dtbl.nc` were made with the
preprocessor's own tools: `Create_wrfinput_from_Geogrid.py` and `Create_SoilProperties_and_Hydro2D.py` (patched to
landClass MODIS), on `geo_em.guayas.nc`. The exact command lines were not saved, so run each with `--help`.
- **Points file:** the final pass used `forecast_points_in.csv`, and `snap_points.py` writes `forecast_points.csv`. Check which one you feed in.
- **Level pool:** in both calibrations the rule reservoir (step 05) replaces the level-pool physics for Daule-Peripa. LAKEPARM still sets the lake's area and geometry.

## Resources

Everything runs on the login node in minutes. The timed steps of the final `Build_Routing_Stack.py` pass add up to under a minute
(`routing_guayas_250m.log`), but not every WhiteboxTools step is timed. Expect a few minutes per pass. `routing_stack.sh` has `#SBATCH` lines (8 tasks, 96 GB), but run it with `bash`, not `sbatch`.

## Checks

- `domain_plan.json` has 116 × 80 cells and `edge_hit: false`.
- `basins_final.png` shows the Guayas basin at about 32,380 km² and the channel network on the RRI rivers.
- `Route_Link.nc` has 13 reaches with `NHDWaterbodyComID == 1`, and the dam reach index is 439. La Capilla is link index 1520.
- `LAKEPARM.nc` has 1 lake.

## Hard-coded paths

- WRF d02 geo_em: `/data/elnino-ec/a/snesbitt/wrf_ec2/domains/fast_test/geo_em.d02.nc`.
- GMTED2010: `/data/accp/a/snesbitt/WPS_GEOG/topo_gmted2010_30s`.
- Province and canton outlines: `tablero_guayas/data/static/geo.json`.
- RRI topography: `rri/code/RRI_CUI/Project/Ecuador_test/topo_500m`.
- RRI forecast points: newest `wrf_datos/data/*/rri/rri.json`.
- CELEC reservoir record (private): `.../RRI_forcing/DAM/daule_peripa_daily_celec.csv`.
- GLO-30 tiles: `domain/dem_cop30/tiles`, `wbm/`.

See [paths.md](../../paths.md).
