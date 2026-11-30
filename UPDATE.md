# Keeping this repository current

The live work happens on keeling in the PARDIG and RRI calibration folders ([paths.md](paths.md)) and the folders that
step READMEs name. This repository is a curated copy. To refresh it:

## 1. Re-copy scripts and results

```bash
cd /data/keeling/a/snesbitt/guayas-wrfhydro-calibration
git pull
./sync.sh --dry-run      # list what changed upstream
./sync.sh                # copy, regenerate patches, collect scores, remake figures, run the guards
git diff --stat
```

What `sync.sh` does and does not do:
- **Copies** only the files listed in its `MAP`, plus the TBL run templates.
  - It never picks up new files on its own. When a new script appears upstream (for example the stage-2 scorer), add a `MAP` line on purpose.
- **Regenerates** `patches/*` from `git diff` of the live source trees.
- **Runs** `tools/collect_scores.py`, which writes scores only and drops observed means and maxima, then `tools/make_figures.py`.
- **Aborts** on forbidden file types (`.nc`, `.parquet`, `.xlsx`, `daily.csv`, `station_ratios.csv`, `celec_*.csv`, logs, binaries) or any file over 5 MB.
- **Never edits** PROGRESS.md, PLAN.md or any README. Those are written by hand (step 3).

Both `sync.sh` and `tools/*.py` only **read** the live tree. Never run anything from here that writes into the live calibration folders.
While a DDS runs, do not touch its `logs/dds.pid`, its jobs or its `evals/`.

## 2. Secrets and private-data check (before every commit)

```bash
git grep -nIE "(password|passwd|secret|token|api[_-]?key|elnino2026|AKIA|sk-[A-Za-z0-9]|gho_|ghp_|xox[bp]-|hooks\.slack\.com|BEGIN [A-Z ]*PRIVATE KEY)"
git status --short       # plots only (results/hydrographs/*.png); no observed numbers, no daily.csv, no CSV/parquet of gauges or flows
find . -path ./.git -prune -o -type f -size +5M -print
du -sh --exclude=.git .  # keep the repo under 100 MB
```

- **Hits:** clear every real hit. Mentions of the words in these docs and in `sync.sh` are fine.
- **Never include:** `~/.secrets`, `.netrc`, `.cdsapirc`, crontab contents, web passwords, or e-mail addresses from configuration files.

## 3. Write the PROGRESS.md entry

1. Add a dated section **at the top**, below "Current status".
2. Update "Current status" itself.
3. Use numbers from `results/calib5_*.csv`, the live READMEs and `dds_log.csv`.

Template:

```markdown
## YYYY-MM-DD HH:MMZ: <what happened, in a few words>

- **What:** <run / change / decision>, <job ids>, <who decided>.
- **Result:**

  | Target | Period | KGE | r | β | γ | NSE | Objective |
  |---|---|---|---|---|---|---|---|
  | Natural inflow | 1 Jan – 31 May 2017 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |

- **Best parameters so far** (multipliers): refkdt …, slope …, bexp …, smcmax …, dksat …, ovrough …, retdep …, mann …, zmax …, coeff ….
- **Runtime / resources:** <n jobs × minutes, ranks, memory>.
- **Next:** <the next step and what it waits on>.
- **Files:** <live paths; anything new added to sync.sh>.
```

## 4. Commit and push

Commit in logical chunks, for example `steps: sync from live tree` and `PROGRESS: stage-1 round 6`. End every commit
message with the attribution lines the PI asks for, then `git push origin main`.

## Useful live sources (PARDIG calibration)

| What | Live path |
|---|---|
| DDS log, best set | `calib5/dds_log.csv`, `calib5/best_params.json`, `calib5/logs/dds.log` |
| Per-season scores | `calib5/evals/<tag>/y<Y>/score.json` (`daily.csv` stays on keeling; `tools/plot_series.py` turns it into PNGs) |
| Design changes | the end of `calib5/DESIGN.md` and `calib5/README.md` |
| Seasons and roles | `calib5/years5.json` |
| Archived five-season attempt | `calib5/archive_5season_20261130/` |
