# Observed vs simulated hydrographs

Plots only. The observed and simulated numbers stay on keeling and are read in place by `tools/plot_series.py`.

| Folder | Calibration | What is plotted | Data on keeling (per season) |
|---|---|---|---|
| `pardig/` | PARDIG calibration | natural inflow to Daule-Peripa (CELEC inflow − Baba transfer), dam release, reservoir level; local days (UTC−5) | `/data/elnino-ec/a/snesbitt/wrfhydro/calib5/evals/<tag>/y<year>/daily.csv` (smoke test: `calib5/archive_5season_20261130/evals/smoke_default/y2017/daily.csv`) |
| `rri/` | RRI calibration | La Capilla (GRDC 3844400) and Vinces (GRDC 3844450); UTC days | `/data/elnino-ec/a/snesbitt/wrfhydro/calib6/evals/<tag>/y<year>/daily.csv` (smoke test: `calib6/smoke/default/y2002/daily.csv`) |

Raw observations, also on keeling (private; request access through the PI):
- CELEC daily reservoir and river data: `/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/daule_peripa_daily_celec.csv`
- GRDC daily discharge (La Capilla, Vinces): `/data/francina/b/deffip2/RRI_CUI/Project/Ecuador_test/RRI_v3_2002_2003/observations/GRDC_5stations.zip` (Deffi Putri's project, read-only)

File names: `<parameter-set tag>_y<scored year>.png`. See DATA.md for every other input.
