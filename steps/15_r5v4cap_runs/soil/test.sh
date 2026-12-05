#!/bin/bash
# Validation runs (README "Validation"): wet season Jan 2018 and dry season Oct 2026, CHRTOUT on for a bit comparison
# with the river reanalysis; plus the same Jan 2018 window with hourly LDASOUT to measure the output cost.
S=/data/elnino-ec/a/snesbitt/wrfhydro/reanalysis_r5v4cap_soil; PY=/data/NASA/a/snesbitt/mambaforge/envs/py3/bin/python
cd "$S" || exit 1
$PY -I soil.py run y2018 --test 72 --chrtout --tag t_wet2018 --keep-raw || exit 1
$PY -I soil.py run y2026 --test 72 --chrtout --tag t_dry2026 --start 2026100500 || exit 1
$PY -I soil.py run y2018 --test 72 --tag t_wet2018_hourly --out-s 3600 || exit 1
$PY -I soil.py run y2018 --test 72 --tag t_wet2018_none --out-s 259200 || exit 1
