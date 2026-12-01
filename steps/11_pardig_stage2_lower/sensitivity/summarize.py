"""calib5/sensitivity: table of La Capilla KGE / r / bias / gamma (+ natural-inflow KGE, mean dam release) per run and
season -> results.csv, results.md; La Capilla daily hydrographs 2019 & 2023 -> hydrographs.png.
Also checks the rri3 regression: runs/base_rri3/y2019 frxst_pts_out.txt vs runs/base/y2019 (byte compare).
    python summarize.py
"""
import filecmp, json, os
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
SD = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5/sensitivity"; C5 = os.path.dirname(SD)
RUNS = ["base", "base_rri3", "cc_lower", "cc_lower_q550", "cc_all", "obsrel"]
LABEL = {"base": "1 baseline (it002_0)", "base_rri3": "1b baseline, rri3 build", "cc_lower": "2 compound, lower zone, Qbf 1100",
         "cc_lower_q550": "2b compound, lower zone, Qbf 550", "cc_all": "2c compound, all links, Qbf 1100",
         "obsrel": "3 observed release (CELEC)"}


def main():
    rows = []
    for y in ("2019", "2023"):
        s = json.load(open(f"{C5}/evals2/it002_0/y{y}/score_lower.json"))
        rows.append(dict(run="dds2 it002_0 (reference)", year=y, kge=s["kge"], r=s["r"], bias=s["bias"], gamma=s["gamma"],
                         peak_ratio=s["peak_ratio"], max_sim=s["max_sim"], max_obs=s["max_obs"],
                         nat_kge=s["natural_inflow_check"]["kge"], rel_sim=s.get("mean_release_sim"),
                         rel_obs=s.get("mean_release_obs"), objective=s["objective"]))
        for run in RUNS:
            p = f"{SD}/runs/{run}/y{y}/score_lower.json"
            if not os.path.exists(p): continue
            s = json.load(open(p))
            rows.append(dict(run=LABEL[run], year=y, kge=s["kge"], r=s["r"], bias=s["bias"], gamma=s["gamma"],
                             peak_ratio=s["peak_ratio"], max_sim=s["max_sim"], max_obs=s["max_obs"],
                             nat_kge=s.get("natural_inflow_check", {}).get("kge"), rel_sim=s.get("mean_release_sim"),
                             rel_obs=s.get("mean_release_obs"), objective=s["objective"]))
    t = pd.DataFrame(rows); t.to_csv(f"{SD}/results.csv", index=False)
    # decomposition: dam release and the local increment (La Capilla - release, same day) vs CELEC, KGE parts
    dec = ["", "Decomposition (daily Jan-May): release = dam outflow; increment = La Capilla - release (same day).",
           "| run | season | release r | release bias | release gamma | increment r | increment bias | increment gamma |",
           "|---|---|---|---|---|---|---|---|"]
    def parts(o, s):
        return s.corr(o), s.mean() / o.mean(), (s.std() / s.mean()) / (o.std() / o.mean())
    for y in ("2019", "2023"):
        for run in RUNS:
            p = f"{SD}/runs/{run}/y{y}/daily_lower.csv"
            if not os.path.exists(p): continue
            d = pd.read_csv(p, index_col=0, parse_dates=True).dropna()
            r1 = parts(d.obs_release, d.sim_release); r2 = parts(d.obs - d.obs_release, d.sim - d.sim_release)
            dec.append(f"| {LABEL[run]} | {y} | " + " | ".join(f"{v:.3f}" for v in r1 + r2) + " |")
    md = ["| run | season | KGE | r | bias | gamma | peak ratio | max sim / obs | natural-inflow KGE | mean release sim / obs | objective |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, x in t.sort_values(["year"], kind="stable").iterrows():
        md.append(f"| {x.run} | {x.year} | {x.kge:.3f} | {x.r:.3f} | {x.bias:.3f} | {x.gamma:.3f} | {x.peak_ratio:.2f} | "
                  f"{x.max_sim:.0f} / {x.max_obs:.0f} | {x.nat_kge:.3f} | {x.rel_sim} / {x.rel_obs} | {x.objective:.3f} |")
    a, b = f"{SD}/runs/base/y2019/frxst_pts_out.txt", f"{SD}/runs/base_rri3/y2019/frxst_pts_out.txt"
    if os.path.exists(a) and os.path.exists(b):
        md.append(f"\nrri3 regression (2019 frxst_pts_out.txt, rri3 without release_series vs rri2): "
                  f"{'IDENTICAL' if filecmp.cmp(a, b, shallow=False) else 'DIFFERENT'}")
    a2 = f"{C5}/evals2/it002_0/y2019/frxst_pts_out.txt"
    if os.path.exists(a):
        md.append(f"baseline reproduction (2019 frxst vs evals2/it002_0): "
                  f"{'IDENTICAL' if filecmp.cmp(a, a2, shallow=False) else 'DIFFERENT'}")
    md += dec
    open(f"{SD}/results.md", "w").write("\n".join(md) + "\n"); print("\n".join(md))

    # hydrographs: neutral ink for obs, reference categorical slots 1-3 for the runs
    series = [("base", "Baseline (it002_0)", "#2a78d6"), ("cc_lower", "Compound channel (lower zone)", "#eb6834"),
              ("obsrel", "Observed release", "#1baf7a")]
    fig, axs = plt.subplots(2, 1, figsize=(11, 7.5), sharey=True, constrained_layout=True)
    for ax, y in zip(axs, ("2019", "2023")):
        obs = None
        for run, lab, col in series:
            p = f"{SD}/runs/{run}/y{y}/daily_lower.csv"
            if not os.path.exists(p): continue
            d = pd.read_csv(p, index_col=0, parse_dates=True)
            obs = d["obs"] if obs is None else obs
            k = t[(t.run == LABEL[run]) & (t.year == y)].iloc[0]
            ax.plot(d.index, d["sim"], color=col, lw=1.8, label=f"{lab}  KGE {k.kge:.2f}, γ {k.gamma:.2f}")
        if obs is not None:
            ax.plot(obs.index, obs, color="#222222", lw=2.2, label="Observed (CELEC)", zorder=5)
        ax.set_ylabel("La Capilla daily Q (m³/s)")
        ax.grid(axis="y", color="#dddddd", lw=0.8); ax.set_axisbelow(True)
        for s in ("top", "right"): ax.spines[s].set_visible(False)
        lg = ax.legend(loc="upper left", frameon=False, fontsize=9, title=y, alignment="left")
        lg.get_title().set_fontweight("bold"); lg.get_title().set_fontsize(12)
    fig.savefig(f"{SD}/hydrographs.png", dpi=150); os.chmod(f"{SD}/hydrographs.png", 0o644)


if __name__ == "__main__":
    main()
