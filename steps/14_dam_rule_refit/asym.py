"""Asymmetric flood_v4 mirror for the capped-ceiling screen (2026-12-01, screen.py / fit_cap.py).

  flood_v4 (rule_mirror.py):   R = clip(r0 + b*Im + k*(h0 - htgt), rmin, rmax) + cs*(h0 - hs)+
  asymmetric (this file):      d = h0 - htgt;  R = clip(r0 + b*Im + (k_up if d > 0 else k_down)*d, rmin, rmax) + spill
      k_up   = response ABOVE the target (extra release, drawdown);
      k_down = response BELOW the target (release cut).  k_down = k_up is flood_v4 exactly; k_down = 0 never cuts.
Everything else (window, evaporation, capacity / empty clamps) is rule_mirror.simulate line for line.
In the rule file (src_rri4, optional) this is the key `level_response_below k_down` (default: = level_response).
"""
import math
import numpy as np
from numba import njit
import rule_mirror as M


@njit(cache=True)
def simulate(r0, b, rmin, rmax, hs, cs, window, kup, kdn, tgt, inflow, mon, dom, ndm, ndp, S0, hist0, nh0):
    n = inflow.shape[0]
    R = np.empty(n); H = np.empty(n); SP = np.zeros(n, np.int8); FL = np.zeros(n)
    hist = np.empty(n + 64); nh = 0
    for i in range(nh0):
        hist[nh] = hist0[i]; nh += 1
    S = min(S0, M.CAP)
    for d in range(n):
        I = inflow[d]
        hist[nh] = I; nh += 1
        w = min(window, nh)
        im = 0.0
        for j in range(nh - w, nh):
            im += hist[j]
        im /= w
        h0 = M.lev(S)
        r = r0 + b * im
        ku = kup[mon[d] - 1]; kd = kdn[mon[d] - 1]
        if ku != 0.0 or kd != 0.0:
            dh = h0 - M.target(tgt, mon[d], dom[d], ndm[d], ndp[d])
            if dh > 0.0:
                r += ku * dh
            else:
                r += kd * dh
        r = min(max(r, rmin), rmax)
        if h0 > hs:
            fl = cs * (h0 - hs); r += fl; FL[d] = fl; SP[d] = 1
        area = (2.0 * 4.4492 * h0 - 473.0146) * 1e6
        e = M.KEVAP * M.ET0_[mon[d] - 1] / 1000.0 / 86400.0 * area
        S += (I - r - e) * 86400.0
        if S > M.CAP:
            FL[d] += (S - M.CAP) / 86400.0; r += (S - M.CAP) / 86400.0; S = M.CAP; SP[d] = 1
        if S < 0.0:
            r = max(r + S / 86400.0, 0.0); S = 0.0
        R[d] = r; H[d] = M.lev(S)
    return R, H, SP, FL


def kvecs(p):
    """(k_up, k_down) monthly vectors: 'k_up'/'k_down' if given, else rule_mirror.kvec for both (symmetric)."""
    ks = M.kvec(p)
    ku = np.full(12, float(p["k_up"])) if "k_up" in p else ks
    kd = np.full(12, float(p["k_down"])) if "k_down" in p else ks
    return ku, kd


def run(p, days, inflow, S0, hist=None):
    mon, dom, ndm, ndp = M.calendar(days)
    ku, kd = kvecs(p); tgt = np.asarray(p.get("tgt", np.zeros(12)), float)
    h0 = np.zeros(64) if hist is None else np.asarray(hist, float); nh0 = 0 if hist is None else len(hist)
    return simulate(float(p["r0"]), float(p["b"]), float(p["rmin"]), float(p["rmax"]), float(p["hs"]), float(p["cs"]),
                    int(p["window"]), ku, kd, tgt, np.asarray(inflow, float), mon, dom, ndm, ndp, float(S0), h0, nh0)


@njit(cache=True)
def evaluate(r0, b, rmin, rmax, hs, cs, window, kup, kdn, tgt, I, Ro, Ho, So, jm, mon, dom, ndm, ndp, st, s0s):
    """core.evaluate with the asymmetric response (full water years, as fit.py)."""
    ns = st.shape[0] - 1; out = np.zeros((ns, 8))
    h0 = np.zeros(64)
    for s in range(ns):
        a = st[s]; e = st[s + 1]
        R, H, SP, FL = simulate(r0, b, rmin, rmax, hs, cs, window, kup, kdn, tgt, I[a:e], mon[a:e], dom[a:e],
                                ndm[a:e], ndp[a:e], s0s[s], h0, 0)
        ssim = np.zeros(e - a, np.int8)
        for i in range(e - a):
            if FL[i] > 10.0 or R[i] > 410.0: ssim[i] = 1
        r7s = _roll7(R); r7o = _roll7(Ro[a:e])
        ws = _wk(ssim); wo = _wk(So[a:e])
        o = Ro[a:e]; sm = R
        out[s, 0] = _kge(o, sm); out[s, 1] = _kge(r7o, r7s)
        dh = H - Ho[a:e]
        out[s, 2] = math.sqrt((dh * dh).mean()); out[s, 3] = dh.mean()
        out[s, 4] = ((ws == 1) & (wo == 1)).sum(); out[s, 5] = ((ws == 0) & (wo == 1)).sum()
        out[s, 6] = ((ws == 1) & (wo == 0)).sum()
    return out


from core import _kge, _roll7, _wk   # noqa: E402  (numba functions)


def eval_pack(p, P):
    ku, kd = kvecs(p)
    return evaluate(float(p["r0"]), float(p["b"]), float(p["rmin"]), float(p["rmax"]), float(p["hs"]), float(p["cs"]),
                    int(p["window"]), ku, kd, np.asarray(p.get("tgt", np.zeros(12)), float),
                    P.I, P.Ro, P.Ho, P.So, P.jm, P.mon, P.dom, P.ndm, P.ndp, P.st, P.s0)
