# Step 05: Daule-Peripa rule reservoir (flood_v3 + Baba transfer), ported from WRF-RRI Hydro

**Purpose:** in WRF-Hydro, Daule-Peripa must release water the way Deffi Putri's WRF-RRI Hydro operates it, not like a
passive level pool. In the RRI setup, the reservoir is "reservoir v2" with the "flood_v3" release rule
(`RRI_CUI/Project/Ecuador_test/OPERATIONAL/ops_run.py`, `hanasaki_v2()`; parameters in
`RRI_forcing/DAM/release_rule_v3.json`). `patches/module_rule_reservoir.F90` is a line-by-line Fortran port of it.

## The rule (daily logic, applied at every routing step)

| Term | Formula / value |
|---|---|
| Inflow | I = Q_nat (routed channel inflow, LAKEOUT `inflow`) + Baba(month) |
| Baba transfer climatology (m³/s, Jan–Dec) | 119.4, 188.8, 188.2, 162.3, 143.0, 69.3, 37.1, 16.7, 10.0, 18.2, 20.9, 44.0 |
| Storage–level | V(h) = 4.4492 h² − 473.0146 h + 11320.08 (hm³) |
| Release | R = clip(165.808 + 0.2706 · I_m, 105.8, 343.6) + 359.0 · (h − 83.698) when h > 83.698 m; I_m = 7-day mean of I |
| Evaporation | E = 1.05 · ET0(month) · A(h); ET0 climatology (mm/day) 4.56 5.19 5.66 5.32 4.43 3.76 3.74 4.23 4.67 4.40 4.22 4.29 |
| Balance | S += (I − R − E) Δt, capped at the useful capacity 3.26 × 10⁹ m³ (excess spilled) and floored at 0 |

The rule is switched on by a text file named in the environment variable `WRFH_RES_RULE_FILE`, default
`./reservoir_rule.txt`. The template is [`reservoir_rule.txt`](reservoir_rule.txt). Only a lake that the file names is
operated by the rule; any other lake stays on the stock level pool.

**Optional start keys:**
- `init_storage_m3`: useful storage at the start; it overrides `init_level`.
- `init_hist n …`: RRI's 7-day inflow window, oldest first.
- `et0_days n …`: daily ET0 from `start_date`.

**Both calibrations use only `init_storage_m3 1830838667`.** It has no `init_hist`, so the window starts empty (step 06).

## Regression checks (already passed; rerun after any change to the module)

1. **Daily loop vs RRI, CELEC 2013–2026 (5,068 days).**
   - `test_driver.F90` drives the Fortran module with CELEC natural inflow held constant through each day, in hourly steps.
   - `rri_reference.py` is RRI's own daily loop (copied from `hanasaki_v2`), with the same climatologies.
   - **Result:** max |release difference| 2 × 10⁻⁴ m³/s, |level difference| 9 × 10⁻⁶ m.
   - `rule_nobaba.txt` is the same rule with the Baba transfer zeroed, for a sensitivity check.

   ```bash
   # in a scratch dir holding module_rule_reservoir.F90, test_driver.F90, reservoir_rule.txt and celec_daily.csv
   # celec_daily.csv (day, dp_inflow_m3s) is PRIVATE CELEC data: get it from the PI, never commit it
   mpiifx -O2 -c module_rule_reservoir.F90 && mpiifx -O2 test_driver.F90 module_rule_reservoir.o -o test_driver
   ./test_driver                                 # -> fortran_out.csv
   python rri_reference.py                       # -> ref_out.csv
   python -c "import pandas as p;a=p.read_csv('fortran_out.csv');b=p.read_csv('ref_out.csv');print((a.release-b.release).abs().max(),(a.level_end-b.level_end).abs().max())"
   ```
   It takes seconds on the login node.
2. **Start keys** (2026-11-28). Three RRI forecast members were replayed from RRI's own state. The worst case was
   max |release difference| 2 × 10⁻⁵ m³/s and |level difference| 4 × 10⁻⁶ m ([`seeding_check.json`](seeding_check.json)).
   Without the keys, the output is bit-identical to check 1.
3. **In the PARDIG calibration** (step 09), each season's `score.json` records the start state:
   - the rule log's initial storage, 1,830,838,667 m³;
   - the first-hour level, 79.478 m;
   - the storage implied by that level, 1.8302 × 10⁹ m³.

   The two storage numbers differ by 0.03 %. That gap is the inverse of the quadratic V(h) at three-decimal precision.

## Hard-coded paths

None in the module; the rule-file path comes from the environment or the run directory. `rri_reference.py` and
`test_driver.F90` read files in the current directory.
