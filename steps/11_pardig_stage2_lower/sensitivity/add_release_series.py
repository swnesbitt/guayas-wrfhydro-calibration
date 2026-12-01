"""calib5/sensitivity test 3: append `release_series n Q1..Qn` (build v5.4.0-spatial-rri3) to a run's reservoir_rule.txt
= CELEC observed daily dam release to the river (release_river = turbined + spillway + both bottom outlets, checked
equal to 1e-13), read in place from the private CELEC file (never copied out of keeling).
Day k of the series is model UTC day k from the rule's start_date (2018-10-01 01Z -> day 1 = 2018-10-01); CELEC days are
Ecuador local days, assigned to the UTC day of the same date (a 5-h shift, documented in README.md).
    python add_release_series.py RUN_DIR END_YYYYMMDDHH
"""
import datetime as dt, re, sys
import pandas as pd
CELEC = ("/data/elnino-ec/a/snesbitt/rri/code/RRI_CUI/Project/Ecuador_test/RRI_forcing/DAM/"
         "daule_peripa_daily_celec.csv")


def main(run, end):
    p = f"{run}/reservoir_rule.txt"; rule = open(p).read()
    assert "release_series" not in rule
    y, m, d, _ = map(int, re.search(r"^start_date (\d+) (\d+) (\d+) (\d+)", rule, re.M).groups())
    d0, d1 = dt.date(y, m, d), dt.datetime.strptime(end, "%Y%m%d%H").date()
    q = pd.read_csv(CELEC, parse_dates=["date"]).set_index("date")["release_river"].loc[str(d0):str(d1)]
    days = pd.date_range(str(d0), str(d1), freq="D")
    assert len(q) == len(days) and q.notna().all(), "release_river gap in the run window"
    vals = [f"{v:.3f}" for v in q.values]
    lines = [" ".join(vals[i:i + 10]) for i in range(0, len(vals), 10)]
    open(p, "w").write(rule.rstrip("\n") + f"\nrelease_series {len(vals)}\n" + "\n".join(lines) + "\n")
    print(f"release_series {len(vals)} days {d0}..{d1}, mean {q.mean():.1f} m3/s")


if __name__ == "__main__":
    main(*sys.argv[1:])
