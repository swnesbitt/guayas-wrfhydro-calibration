"""Neighborhood of the chosen screen variant (screen.py machinery): k_up x rmax with k_down 0, k20 base parameters.
    python -I screen_grid.py -> screen_grid.csv"""
import os, sys
import pandas as pd
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import screen as S, capilla as K, core as C

S.WK, _ = K.fit_kernel(); cel = C.load("ops"); oc = K.obs_cap()
seas = {y: S.Season(y, cel, oc) for y in S.YRS}
rows = []
for ku in (0.0, 10.0, 20.0, 30.0, 50.0, 70.0, 100.0):
    for cap in (344.0, 375.0, 390.0, 410.0, 430.0, 460.0, 587.37):
        p = {k: v for k, v in S.P20.items() if k != "k"}; p.update(k_up=ku, k_down=0.0, rmax=cap)
        for y in S.YRS: rows.append(dict(variant=f"u{ku:.0f}_cap{cap:.0f}", year=y, **seas[y].variant(p)))
G = S.summarize(pd.DataFrame(rows)); G.round(4).to_csv(f"{D}/screen_grid.csv", index=False)
print(G[["variant", "val_mean", "all10", "y2018", "y2022", "y2026", "rel_kge", "lev_rmse", "spill_hit", "margin", "passes"]]
      .round(3).to_string(index=False))
