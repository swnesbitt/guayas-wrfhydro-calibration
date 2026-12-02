"""Python (numba) mirror of module_rule_reservoir.F90 (WRF-Hydro build rri2/rri3, Daule-Peripa "flood_v3" rule), daily
steps, plus the proposed smallest extension ("flood_v4", offline only, NOT in any build):

  flood_v3 (current):  R = clip(r0 + b*Im, rmin, rmax) + cs*(h0 - hs)+
  flood_v4 (proposed): R = clip(r0 + b*Im + k*(h0 - htgt(day)), rmin, rmax) + cs*(h0 - hs)+
      htgt(day) = monthly target level (12 values, mid-month nodes, linear in between); k = level response (m3/s/m).
      With k = 0 flood_v4 is flood_v3 exactly.  k may differ by season: k_wet (Jan-May) and k_dry (Jun-Dec).
  then, as the Fortran: E = k_evap*ET0(month)/1000/86400*A(h0);  S += (I - R - E)*86400;
      S > C -> R += (S-C)/86400, S = C (capacity spill);  S < 0 -> R = max(R + S/86400, 0), S = 0.
  I = natural inflow + Baba (climatology, or observed when given), Im = mean of the last `window` daily I (today
  included; the window starts empty unless a history is passed, as the Fortran without init_hist).

The Fortran steps hourly with the inflow held through each UTC day; for a daily-constant inflow that equals this
daily loop (calib/rule: 2e-4 m3/s, 9e-6 m).  Verified here against the compiled standalone driver: verify_mirror.py.
"""
import math
import numpy as np
from numba import njit

VC = (4.4492, -473.0146, 11320.0802)
CAP = 3260000000.0
KEVAP = 1.05
BABA = np.array([119.4, 188.8, 188.2, 162.3, 143.0, 69.3, 37.1, 16.7, 10.0, 18.2, 20.9, 44.0])
ET0 = np.array([4.56, 5.19, 5.66, 5.32, 4.43, 3.76, 3.74, 4.23, 4.67, 4.4, 4.22, 4.29])
# current production rule (reservoir_rule.txt): r0, b, rmin, rmax, hs, cs, window
V3 = (165.80825943633027, 0.2706032882331429, 105.77256007226958, 343.62909887758815, 83.69832387650555,
      359.007021114371, 7)
S0_CLIM = 1830838667.0      # calib5 init_storage_m3 (1 Oct climatology)


@njit(cache=True)
def vol(h):
    a, b, c = 4.4492, -473.0146, 11320.0802
    return max((a * h * h + b * h + c) * 1e6, 0.0)


@njit(cache=True)
def lev(s):
    a, b, c = 4.4492, -473.0146, 11320.0802
    return (-b + math.sqrt(b * b - 4.0 * a * (c - max(s, 0.0) / 1e6))) / (2.0 * a)


@njit(cache=True)
def target(tgt, mon, dom, ndays_m, ndays_prev):
    """mid-month (day 15) nodes, linear in day; mon 1-12."""
    m = mon - 1
    if dom >= 15:
        m2 = (m + 1) % 12; f = (dom - 15.0) / ndays_m
    else:
        m2 = (m + 11) % 12; f = (15.0 - dom) / ndays_prev
    return tgt[m] + (tgt[m2] - tgt[m]) * f


@njit(cache=True)
def simulate(r0, b, rmin, rmax, hs, cs, window, kmon, tgt, inflow, mon, dom, ndm, ndp, S0, hist0, nh0):
    """inflow = TOTAL daily inflow (natural + Baba) m3/s.  Returns release, level_end, spill_flag (capacity overflow
    or flood term active), spill amount (flood term + capacity overflow, m3/s)."""
    n = inflow.shape[0]
    R = np.empty(n); H = np.empty(n); SP = np.zeros(n, np.int8); FL = np.zeros(n)
    hist = np.empty(n + 64); nh = 0
    for i in range(nh0):
        hist[nh] = hist0[i]; nh += 1
    S = min(S0, CAP)
    for d in range(n):
        I = inflow[d]
        hist[nh] = I; nh += 1
        w = min(window, nh)
        im = 0.0
        for j in range(nh - w, nh):
            im += hist[j]
        im /= w
        h0 = lev(S)
        r = r0 + b * im
        k = kmon[mon[d] - 1]
        if k != 0.0:
            r += k * (h0 - target(tgt, mon[d], dom[d], ndm[d], ndp[d]))
        r = min(max(r, rmin), rmax)
        if h0 > hs:
            fl = cs * (h0 - hs); r += fl; FL[d] = fl; SP[d] = 1
        area = (2.0 * 4.4492 * h0 - 473.0146) * 1e6
        e = KEVAP * ET0_[mon[d] - 1] / 1000.0 / 86400.0 * area
        S += (I - r - e) * 86400.0
        if S > CAP:
            FL[d] += (S - CAP) / 86400.0; r += (S - CAP) / 86400.0; S = CAP; SP[d] = 1
        if S < 0.0:
            r = max(r + S / 86400.0, 0.0); S = 0.0
        R[d] = r; H[d] = lev(S)
    return R, H, SP, FL


ET0_ = ET0.copy()


def calendar(days):
    """days: DatetimeIndex -> mon, dom, days in month, days in previous month (int arrays)."""
    import pandas as pd
    mon = days.month.values.astype(np.int64); dom = days.day.values.astype(np.int64)
    ndm = days.days_in_month.values.astype(np.float64)
    prev = (days.to_period("M") - 1).days_in_month.values.astype(np.float64)
    return mon, dom, ndm, prev


def run(params, days, inflow, S0, hist=None):
    """params: dict with r0,b,rmin,rmax,hs,cs,window and optional k,tgt."""
    mon, dom, ndm, ndp = calendar(days)
    k = kvec(params); tgt = np.asarray(params.get("tgt", np.zeros(12)), float)
    h0 = np.zeros(64) if hist is None else np.asarray(hist, float); nh0 = 0 if hist is None else len(hist)
    return simulate(float(params["r0"]), float(params["b"]), float(params["rmin"]), float(params["rmax"]),
                    float(params["hs"]), float(params["cs"]), int(params["window"]), k, tgt,
                    np.asarray(inflow, float), mon, dom, ndm, ndp, float(S0), h0, nh0)


def kvec(params):
    """12 monthly level responses: 'kmon' (12 values), or 'k_wet' (Jan-May) + 'k_dry' (Jun-Dec), or scalar 'k'."""
    if "kmon" in params: return np.asarray(params["kmon"], float)
    if "k_wet" in params:
        return np.array([params["k_wet"]] * 5 + [params["k_dry"]] * 7, float)
    return np.full(12, float(params.get("k", 0.0)))


def v3_params():
    return dict(zip(["r0", "b", "rmin", "rmax", "hs", "cs", "window"], V3))
