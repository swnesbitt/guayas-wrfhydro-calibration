"""Figures for results/ (small PNGs, no observed series).

    PYTHONNOUSERSITE=1 python -I tools/make_figures.py      (py3 env; run from the repo root after collect_scores.py)

results/fig_pardig_factor.png   the calib5 regional PARDIG factor F (results/pardig_factor.npz) and F / elevation band,
                                on the WRF-Hydro land grid (needs domain/geo_em.guayas.nc on keeling for lat/lon/HGT)
results/fig_calib5_dds.png      stage-1 DDS objective per evaluation and the running best (once a round is logged)
"""
import csv, collections, os
import numpy as np, netCDF4 as nc, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

GEO = "/data/elnino-ec/a/snesbitt/wrfhydro/domain/geo_em.guayas.nc"
ADJ = ((500, 1.18), (1500, 1.21), (2500, 1.27), (99999, 1.74))

# --- factor map
g = nc.Dataset(GEO)
lat = np.asarray(g["XLAT_M"][0]); lon = np.asarray(g["XLONG_M"][0]); hgt = np.asarray(g["HGT_M"][0])
band = np.array([f for _, f in ADJ])[np.searchsorted([e for e, _ in ADJ], hgt)]
F = np.load("results/pardig_factor.npz")["F"]
fig, ax = plt.subplots(1, 2, figsize=(9, 5.4), constrained_layout=True)
m0 = ax[0].pcolormesh(lon, lat, F, cmap="viridis", vmin=1.1, vmax=2.25, shading="auto")
fig.colorbar(m0, ax=ax[0], shrink=0.8, label="factor on raw PARDIG")
ax[0].contour(lon, lat, hgt, levels=[500, 1500, 2500], colors="w", linewidths=0.5)
ax[0].set_title("(a) Regional factor F (calib5)", loc="left", fontsize=10)
m1 = ax[1].pcolormesh(lon, lat, F / band, cmap="RdBu_r", vmin=0.8, vmax=1.2, shading="auto")
fig.colorbar(m1, ax=ax[1], shrink=0.8, label="F / elevation-band factor")
ax[1].contour(lon, lat, hgt, levels=[500, 1500, 2500], colors="k", linewidths=0.4)
ax[1].set_title("(b) Change vs the band factor", loc="left", fontsize=10)
for a in ax:
    a.set_aspect("equal"); a.set_xlabel("longitude"); a.set_ylabel("latitude")
fig.text(0.01, 0.005, "Gaussian kernel L = 40 km, w0 = 0.1, prior x1.18; contours 500/1500/2500 m. "
         "Rain is rescaled by F / band (rescale_forcing.py).", fontsize=7, color="0.4")
fig.savefig("results/fig_pardig_factor.png", dpi=110); plt.close(fig)

# --- DDS progress (stage 1, 2017 season): objective of each evaluation and the running best
rows = [r for r in csv.reader(open("results/calib5_dds_log.csv"), delimiter=";")][1:] if os.path.exists("results/calib5_dds_log.csv") else []
if rows:
    obj = [float(r[2]) for r in rows]; best = np.minimum.accumulate(obj)
    fig, ax = plt.subplots(figsize=(7.5, 3.8), constrained_layout=True)
    ax.plot(range(len(obj)), obj, "o", ms=4, color="0.55", label="evaluation")
    ax.step(range(len(obj)), best, where="post", color="C3", lw=1.5, label="best so far")
    ax.axhline(0.50384, color="C0", lw=0.8, ls="--", label="defaults (smoke test) 0.504")
    ax.set_xlabel("evaluation (log order)"); ax.set_ylabel("objective: 1 - KGE + 0.3 |top-5% vol - 1|")
    ax.set_title("calib5 stage 1 (upper Daule), 2017 season: DDS progress", loc="left", fontsize=10)
    ax.legend(fontsize=8); ax.grid(lw=0.3)
    fig.savefig("results/fig_calib5_dds.png", dpi=110); plt.close(fig)
    print("wrote results/fig_calib5_dds.png")
else:
    print("no completed DDS rounds yet: fig_calib5_dds.png not made")
print("wrote results/fig_pardig_factor.png")
