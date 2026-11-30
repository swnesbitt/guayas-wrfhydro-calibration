"""Plot observed vs simulated daily series for every evaluated season into results/hydrographs/ (PNG only).
The data stay on keeling: this reads each season's daily.csv in place and writes figures, never the numbers
(Steve Nesbitt, 2026-11-30: "it's ok to include plots of observations, just keep the data on keeling").

    PYTHONNOUSERSITE=1 python -I tools/plot_series.py      (py3 env; run from the repo root)

PARDIG calibration: <W>/calib5/evals/<tag>/y<Y>/daily.csv  (CELEC natural inflow, release, reservoir level; local days)
RRI calibration:    <W>/calib6/evals/<tag>/y<Y>/daily.csv  (GRDC La Capilla 3844400 and Vinces 3844450; UTC days)
Smoke tests:        <W>/calib5/archive_*/evals/smoke_default/y2017, <W>/calib6/smoke/default/y2002
Writes results/hydrographs/{pardig,rri}/<tag>_y<Y>.png and skips figures that are newer than their daily.csv.
"""
import glob, os
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; import pandas as pd
W = "/data/elnino-ec/a/snesbitt/wrfhydro"; B, O = "#13294B", "#FF5F05"
SRC = {"pardig": [f"{W}/calib5/evals/*/y*/daily.csv", f"{W}/calib5/archive_*/evals/smoke_default/y*/daily.csv"],
       "rri": [f"{W}/calib6/evals/*/y*/daily.csv", f"{W}/calib6/smoke/*/y*/daily.csv"]}
PANELS = {"pardig": [("obs", "sim", "Natural inflow to Daule-Peripa (m³/s)"), ("obs_release", "sim_release", "Dam release (m³/s)"),
                     ("obs_level", "sim_level", "Reservoir level (m)")],
          "rri": [("obs_3844400", "sim_3844400", "La Capilla (GRDC, m³/s)"), ("obs_3844450", "sim_3844450", "Vinces (GRDC, m³/s)")]}
n = 0
for cal, pats in SRC.items():
    out = f"results/hydrographs/{cal}"; os.makedirs(out, exist_ok=True)
    for pat in pats:
        for f in sorted(glob.glob(pat)):
            y = os.path.basename(os.path.dirname(f)); tag = os.path.basename(os.path.dirname(os.path.dirname(f)))
            if "smoke" in f: tag = "smoke_default"
            png = f"{out}/{tag}_{y}.png"
            if os.path.exists(png) and os.path.getmtime(png) > os.path.getmtime(f): continue
            d = pd.read_csv(f, index_col=0, parse_dates=True)
            pan = [p for p in PANELS[cal] if p[0] in d and p[1] in d]
            fig, ax = plt.subplots(len(pan), 1, figsize=(8, 2.4 * len(pan)), sharex=True, squeeze=False)
            for a, (o, s, lab) in zip(ax[:, 0], pan):
                a.plot(d.index, d[o], color=B, lw=1.4, label="observed"); a.plot(d.index, d[s], color=O, lw=1.4, label="simulated")
                a.set_ylabel(lab, fontsize=8); a.grid(axis="y", color="#C6C7C6", lw=0.5)
                for k in ("top", "right"): a.spines[k].set_visible(False)
            ax[0, 0].legend(frameon=False, fontsize=8, loc="upper left")
            ax[0, 0].set_title(f"{'PARDIG' if cal == 'pardig' else 'RRI'} calibration · {tag} · season {y[1:]}", loc="left", fontsize=9, color=B)
            fig.tight_layout(); fig.savefig(png, dpi=110); plt.close(fig); n += 1
print(f"{n} figures written")
