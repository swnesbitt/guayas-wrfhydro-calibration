# Step 12: Validation, test, and comparison with WRF-RRI Hydro (PLANNED)

**Purpose:** score the final stage-1 + stage-2 parameters on seasons the DDS never saw, then compare with WRF-RRI Hydro.

## Plan (matches WRF-RRI Hydro's validation, plus checks RRI lacks)

1. **Final domain.** Chain `apply_zone5` twice: upper best, then lower best, both on `domains/base_dry`.
2. **RRI's validation window.**
   - Score **La Capilla, daily, 30 Nov 2016 – 30 May 2017** (182 days), from the 2017 calibration run.
   - This is the window where WRF-RRI Hydro is compared with CELEC (`rri/hindcast/README.md` validation gate). **Both models are in-sample here.**
   - WRF-RRI Hydro's scores there: La Capilla KGE 0.655 (r 0.885, bias 1.27, NSE 0.51) and natural inflow KGE 0.577 (r 0.685, bias 1.27).
   - Score natural inflow and the reservoir level on the same days.
3. **Independent seasons 2018–2025** (`years5.json` role `valid`, 8 seasons).
   - Run each with `run_season5.sh <eval_dir> <Y>`: about 36 min, and all 8 can run at once.
   - Score natural inflow, La Capilla, the reservoir level (CELEC `level_res`) and the release over 1 Jan – 31 May.
   - The RRI hindcast (`rri/hindcast`, CHIRPS rain, 1988–2025) gives WRF-RRI Hydro's La Capilla for the same years. Note that its rain differs from ours.
4. **Test season 2026.**
   - Runs 1 Oct 2025 → 15 Nov 2026 and is scored 1 Jan → 4 Nov 2026, the end of the CELEC data on keeling.
   - Its forcing is `pardigreg_1725,pardigreg_2026`. No WRF-RRI Hydro run covers it.
5. **Vinces:** no observations are available on keeling, so Vinces cannot be scored.
6. **Before operations.**
   - Operations keep the round-5 parameters until the calib5 parameters beat them on steps 3 and 4.
   - Compare the calib5 final with the round-5 domain on the same seasons and the same forcing.
   - Switching operations is a separate decision for Steve. It is not part of this repository.

**New code needed:** a scorer that reads `frxst_pts_out.txt` (La Capilla, link 1520) for an arbitrary window, which the stage-2
scorer can share.

## Outputs to add here when done

- `results/calib5_validation.csv`, with scores only.
- A figure of KGE by season and target for calib5 vs WRF-RRI Hydro.
- A PROGRESS.md entry.
