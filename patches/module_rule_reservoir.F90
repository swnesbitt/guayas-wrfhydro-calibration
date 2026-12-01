! LOCAL ADDITION (Guayas, 2026-11-27): operating rule for Daule-Peripa, ported from WRF-RRI Hydro
! (rri/.../OPERATIONAL/ops_run.py hanasaki_v2(), rule "flood_v3", parameters RRI_forcing/DAM/release_rule_v3.json,
! fitted to CELEC 2013-2022 by D. Putri).  The daily RRI algorithm is evaluated at the routing time step so that,
! for an inflow held constant through each model (UTC) day, it reproduces RRI's daily result exactly:
!
!   I    = Q_in + Q_lat + baba_clim(month)                    [m3/s]   (Baba transfer climatology, as RRI)
!   Im   = mean(I over the last `window` days, today included; today = running mean so far)
!   h0   = level at the start of the day, h(S) from V(h) = a h^2 + b h + c  [hm3 useful storage, h in m]
!   R    = clip(r0 + b_rel*Im, r_min, r_max) + c_spill*(h0 - h_spill) if h0 > h_spill
!   E    = k_evap * ET0(month)[mm/day] / 1000 / 86400 * A(S_day0),  A = (2 a h + b) 1e6  [m2]
!   S   += (I - R - E) dt;   S > C -> R += (S - C)/dt, S = C;   S < 0 -> R = max(R + S/dt, 0), S = 0
!   outflow = R;  water elevation = h(S)
!
! Active only for the lake in the rule file (env WRFH_RES_RULE_FILE, default ./reservoir_rule.txt); every other
! lake, and every run without the file, keeps the stock level pool physics.  The model clock for day/month
! boundaries is the rule file's start_date plus the routing time accumulated for that lake (one call per routing
! step).  Not restart-aware: the inflow window restarts empty after a restart, as RRI's cold start does.
!
! 2026-11-28, optional rule-file keys to start exactly as an RRI operational forecast does (calib2/rri_start.py):
!   init_storage_m3 S          useful storage at start_date (overrides init_level and the restart level)
!   init_hist n I1 .. In       the last n daily TOTAL inflows (natural + Baba, m3/s, oldest first) = RRI's I_hist;
!                              they fill the window before the first model day (otherwise it starts empty)
!   et0_days n E1 .. En        daily reservoir ET0 (mm/day) for model days 1..n counted from start_date (RRI takes ET0
!                              from its forcing's PET file per day); et0_clim(month) after day n or without the key
!
! 2026-11-30, optional rule-file key for sensitivity tests (calib5/sensitivity, test 3 "observed release"):
!   release_series n Q1 .. Qn  prescribed dam release (m3/s) for model (UTC) days 1..n counted from start_date's day
!                              (e.g. CELEC release_river).  On those days it replaces the flood_v3 release (rule and
!                              spill term); storage still updates with inflow, Baba, evaporation and the capacity /
!                              empty clamps.  After day n, or without the key, the rule decides (bit-identical).
module module_rule_reservoir
    use iso_fortran_env, only: int64
    implicit none
    private
    public :: rule_reservoir_active, rule_reservoir_step

    logical, save :: loaded = .false., present_ = .false.
    integer(kind=int64), save :: rule_lake = -1
    integer, save :: sy, sm, sd, sh, window = 7
    double precision, save :: r0, brel, rmin, rmax, hspill, cspill, va, vb, vc, cap, kevap, init_level = -1.d0
    double precision, save :: baba(12), et0(12), init_storage = -1.d0, et0d(64)
    integer, save :: n_et0d = 0, day0 = 0, n_rel = 0
    double precision, allocatable, save :: relser(:)
    ! state
    logical, save :: started = .false.
    double precision, save :: S, S_day0, elapsed = 0.d0, today_sum = 0.d0, today_t = 0.d0
    integer, save :: cur_day = -1, nhist = 0
    double precision, save :: hist(64)

contains

    subroutine load()
        character(len=512) :: path, key
        integer :: u, ios, i
        loaded = .true.
        call get_environment_variable("WRFH_RES_RULE_FILE", path)
        if (len_trim(path) == 0) path = "reservoir_rule.txt"
        open(newunit=u, file=trim(path), status="old", action="read", iostat=ios)
        if (ios /= 0) return
        do
            read(u, *, iostat=ios) key
            if (ios /= 0) exit
            backspace(u)
            select case (trim(key))
            case ("lake_id");     read(u, *) key, rule_lake
            case ("start_date");  read(u, *) key, sy, sm, sd, sh
            case ("rule");        read(u, *) key, r0, brel, rmin, rmax, hspill, cspill, window
            case ("vcoef");       read(u, *) key, va, vb, vc
            case ("capacity_m3"); read(u, *) key, cap
            case ("k_evap");      read(u, *) key, kevap
            case ("baba_clim");   read(u, *) key, (baba(i), i = 1, 12)
            case ("et0_clim");    read(u, *) key, (et0(i), i = 1, 12)
            case ("init_level");  read(u, *) key, init_level
            case ("init_storage_m3"); read(u, *) key, init_storage
            case ("init_hist")
                read(u, *) key, nhist
                nhist = min(nhist, size(hist)); backspace(u); read(u, *) key, nhist, (hist(i), i = 1, nhist)
            case ("release_series")
                read(u, *) key, n_rel
                allocate(relser(max(n_rel, 1))); backspace(u); read(u, *) key, n_rel, (relser(i), i = 1, n_rel)
            case ("et0_days")
                read(u, *) key, n_et0d
                n_et0d = min(n_et0d, size(et0d)); backspace(u); read(u, *) key, n_et0d, (et0d(i), i = 1, n_et0d)
            case default;         read(u, *)
            end select
        end do
        close(u)
        present_ = rule_lake > 0
        if (present_) print *, "rule reservoir (RRI flood_v3) active for lake ", rule_lake, " from ", trim(path)
        if (present_ .and. init_storage >= 0.d0) print *, "  rule reservoir: initial storage (m3) ", init_storage
        if (present_ .and. nhist > 0) print *, "  rule reservoir: seeded inflow history ", hist(1:nhist)
        if (present_ .and. n_et0d > 0) print *, "  rule reservoir: daily ET0 for ", n_et0d, " days"
        if (present_ .and. n_rel > 0) print *, "  rule reservoir: PRESCRIBED release_series for ", n_rel, " days"
        day0 = days_from_civil(sy, sm, sd)
    end subroutine load

    logical function rule_reservoir_active(ln)
        integer(kind=int64), intent(in) :: ln
        if (.not. loaded) call load()
        rule_reservoir_active = present_ .and. ln == rule_lake
    end function rule_reservoir_active

    double precision function vol(h)          ! m3 useful storage at level h
        double precision, intent(in) :: h
        vol = max((va * h * h + vb * h + vc) * 1.d6, 0.d0)
    end function vol

    double precision function lev(st)          ! level at useful storage st (m3)
        double precision, intent(in) :: st
        lev = (-vb + sqrt(vb * vb - 4.d0 * va * (vc - max(st, 0.d0) / 1.d6))) / (2.d0 * va)
    end function lev

    integer function days_from_civil(y, m, d)  ! days since 1970-01-01
        integer, intent(in) :: y, m, d
        integer :: yy, era, yoe, doy, doe, mp
        yy = y; if (m <= 2) yy = y - 1
        era = merge(yy, yy - 399, yy >= 0) / 400
        yoe = yy - era * 400
        mp = mod(m + 9, 12)
        doy = (153 * mp + 2) / 5 + d - 1
        doe = yoe * 365 + yoe / 4 - yoe / 100 + doy
        days_from_civil = era * 146097 + doe - 719468
    end function days_from_civil

    integer function month_of(daynum)          ! month (1-12) of a day count since 1970-01-01
        integer, intent(in) :: daynum
        integer :: z, era, doe, yoe, doy, mp
        z = daynum + 719468
        era = merge(z, z - 146096, z >= 0) / 146097
        doe = z - era * 146097
        yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
        doy = doe - (365 * yoe + yoe / 4 - yoe / 100)
        mp = (5 * doy + 2) / 153
        month_of = merge(mp + 3, mp - 9, mp < 10)
    end function month_of

    subroutine rule_reservoir_step(ln, qin, qlat, dt, H, qout)
        integer(kind=int64), intent(in) :: ln
        real, intent(in) :: qin, qlat, dt
        real, intent(inout) :: H
        real, intent(out) :: qout
        double precision :: t, inflow, im, h0, r, e, area
        integer :: day, mon, k, n
        if (.not. started) then
            if (init_storage >= 0.d0) then; S = init_storage
            else if (init_level > 0.d0) then; S = vol(init_level); else; S = vol(dble(H)); end if
            S = min(S, cap); S_day0 = S; started = .true.
        end if
        ! the time at the START of this step decides the day (no straddling when dt divides 86400)
        t = dble(days_from_civil(sy, sm, sd)) * 86400.d0 + dble(sh) * 3600.d0 + elapsed
        day = int(floor(t / 86400.d0))
        if (day /= cur_day) then
            if (cur_day >= 0 .and. today_t > 0.d0) then
                if (nhist == size(hist)) then; hist(1:nhist-1) = hist(2:nhist); nhist = nhist - 1; end if
                nhist = nhist + 1; hist(nhist) = today_sum / today_t
            end if
            cur_day = day; today_sum = 0.d0; today_t = 0.d0; S_day0 = S
        end if
        mon = month_of(day)
        inflow = dble(qin) + dble(qlat) + baba(mon)
        today_sum = today_sum + inflow * dble(dt); today_t = today_t + dble(dt)
        n = min(nhist, window - 1)
        im = today_sum / today_t
        do k = nhist - n + 1, nhist
            im = im + hist(k)
        end do
        im = im / dble(n + 1)
        h0 = lev(S_day0)
        if (n_rel > 0 .and. day - day0 + 1 >= 1 .and. day - day0 + 1 <= n_rel) then
            r = relser(day - day0 + 1)              ! prescribed (observed) release replaces the rule
        else
            r = min(max(r0 + brel * im, rmin), rmax)
            if (h0 > hspill) r = r + cspill * (h0 - hspill)
        end if
        area = (2.d0 * va * h0 + vb) * 1.d6
        if (day - day0 + 1 >= 1 .and. day - day0 + 1 <= n_et0d) then
            e = kevap * et0d(day - day0 + 1) / 1000.d0 / 86400.d0 * area
        else
            e = kevap * et0(mon) / 1000.d0 / 86400.d0 * area
        end if
        S = S + (inflow - r - e) * dble(dt)
        if (S > cap) then; r = r + (S - cap) / dble(dt); S = cap; end if
        if (S < 0.d0) then; r = max(r + S / dble(dt), 0.d0); S = 0.d0; end if
        elapsed = elapsed + dble(dt)
        qout = real(r)
        H = real(lev(S))
    end subroutine rule_reservoir_step

end module module_rule_reservoir
