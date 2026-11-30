"""calib5 stage 2 preparation steps, called by after_stage1.sh (each exits non-zero on any problem).
    python stage2_prep.py stage1_done N_ITER K   stage 1's dds_log.csv has iterations 0..N_ITER complete (K rows each)
    python stage2_prep.py upper_best             best accepted stage-1 row -> best_params.json {"upper": ...} and
                                                 domains/upper_best = apply(base_dry, ., upper, zone_upper.npz), checked
    python stage2_prep.py smoke_domain DIR       DIR/DOMAIN = apply(upper_best, ., lower defaults, zone_lower.npz)
    python stage2_prep.py smoke_check DIR YEAR   DIR/yYEAR: status done, pardigreg22 forcing, finite La Capilla score
"""
import json, math, os, sys
import numpy as np, netCDF4 as nc
C = "/data/elnino-ec/a/snesbitt/wrfhydro/calib5"
sys.path.insert(0, C); import apply_zone5   # noqa: E402


def rows():
    out = []
    for l in open(f"{C}/dds_log.csv").read().splitlines()[1:]:
        it, tag, obj, acc, par = l.split(";", 4); out.append((int(it), tag, float(obj), acc == "1", json.loads(par)))
    return out


def stage1_done(n_iter, k):
    r = rows(); n_iter, k = int(n_iter), int(k)
    per = {i: sum(1 for x in r if x[0] == i) for i in range(n_iter + 1)}
    ok = per.get(0, 0) == 2 and all(per[i] == k for i in range(1, n_iter + 1))
    print("stage-1 rows per iteration", per, "complete" if ok else "INCOMPLETE")
    if not ok: sys.exit(1)


def upper_best():
    acc = [x for x in rows() if x[3]]
    if not acc: sys.exit("no accepted row in dds_log.csv")
    it, tag, obj, _, par = min(acc, key=lambda x: x[2])
    bp = {"objective": obj, "upper": par, "zone": f"{C}/zone_upper.npz", "iter": it, "tag": tag,
          "source": "lowest-objective accepted row of dds_log.csv (stage 1 complete)"}
    tmp = f"{C}/best_params.json.tmp"; json.dump(bp, open(tmp, "w"), indent=1); os.replace(tmp, f"{C}/best_params.json")
    base, dst = f"{C}/domains/base_dry", f"{C}/domains/upper_best"
    apply_zone5.apply(base, dst, par, f"{C}/zone_upper.npz")
    Z = np.load(f"{C}/zone_upper.npz"); lsm = Z["lsm"]
    a = np.asarray(nc.Dataset(f"{base}/soil_properties.nc")["refkdt"][0]); b = np.asarray(nc.Dataset(f"{dst}/soil_properties.nc")["refkdt"][0])
    pz = lsm & (a > 0); rin, rout = float(np.median(b[pz] / a[pz])), float(np.abs(b[~lsm] - a[~lsm]).max())
    g0 = np.asarray(nc.Dataset(f"{base}/GWBUCKPARM.nc")["Coeff"][:]); g1 = np.asarray(nc.Dataset(f"{dst}/GWBUCKPARM.nc")["Coeff"][:])
    gz = Z["gw"] & (g0 > 0); cin, cout = float(np.median(g1[gz] / g0[gz])), float(np.abs(g1[~Z["gw"]] - g0[~Z["gw"]]).max())
    print(f"best {tag} (iter {it}) objective {obj}; upper_best refkdt ratio in zone {rin:.4f} (want {par['refkdt_mult']:.4f}),"
          f" max change outside {rout:g}; Coeff ratio in zone {cin:.4f} (want {par['coeff_mult']:.4f}), outside {cout:g}")
    if abs(rin - par["refkdt_mult"]) > 1e-3 * max(1, par["refkdt_mult"]) or rout > 0 or cout > 0 \
            or abs(cin - par["coeff_mult"]) > 1e-3 * max(1e-3, par["coeff_mult"]) \
            or not os.path.exists(f"{dst}/wrfinput.nc"):
        sys.exit("upper_best check FAILED")


def smoke_domain(d):
    os.makedirs(d, exist_ok=True); json.dump({}, open(f"{d}/params.json", "w"))
    apply_zone5.apply(f"{C}/domains/upper_best", f"{d}/DOMAIN", {}, f"{C}/zone_lower.npz", tag="params_lower.json")
    for f in ("params_zone.json", "params_lower.json", "wrfinput.nc", "Route_Link.nc"):
        if not os.path.exists(f"{d}/DOMAIN/{f}"): sys.exit(f"smoke DOMAIN lacks {f}")
    print("smoke DOMAIN built", d)


def smoke_check(d, y):
    r = f"{d}/y{y}"
    st = open(f"{r}/status").read().strip() if os.path.exists(f"{r}/status") else "no status"
    if st != "done": sys.exit(f"smoke status: {st}")
    if "pardigreg22_" not in open(f"{r}/forcing.txt").read(): sys.exit("smoke did not use pardigreg22 forcing")
    s = json.load(open(f"{r}/score_lower.json"))
    if not all(math.isfinite(s[k]) for k in ("kge", "objective")) or s["n"] < 100: sys.exit(f"bad smoke score {s}")
    print("smoke La Capilla", {k: s[k] for k in ("n", "kge", "r", "bias", "peak_ratio", "objective")},
          "natural inflow check", s.get("natural_inflow_check"))


if __name__ == "__main__":
    {"stage1_done": stage1_done, "upper_best": upper_best, "smoke_domain": smoke_domain,
     "smoke_check": smoke_check}[sys.argv[1]](*sys.argv[2:])
