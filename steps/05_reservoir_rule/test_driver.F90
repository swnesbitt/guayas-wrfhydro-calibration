! Drive module_rule_reservoir with the CELEC daily natural inflow held constant through each day, hourly steps,
! as WRF-Hydro would call it.  -> fortran_out.csv (daily mean release, end-of-day level)
program test_driver
  use iso_fortran_env, only: int64
  use module_rule_reservoir
  implicit none
  integer(kind=int64) :: ln = 1
  real :: q, h, qo, dt = 3600.
  double precision :: rsum
  integer :: u, v, ios, k
  character(len=64) :: day, rest
  character(len=256) :: line
  if (.not. rule_reservoir_active(ln)) stop "rule not active"
  h = 70.0
  open(newunit=u, file="celec_daily.csv", status="old"); read(u, '(a)') line
  open(newunit=v, file="fortran_out.csv", status="replace"); write(v, '(a)') "day,release,level_end"
  do
    read(u, '(a)', iostat=ios) line; if (ios /= 0) exit
    day = line(1:10); rest = line(index(line, ",") + 1:)
    rest = rest(1:index(rest, ",") - 1)
    if (len_trim(rest) == 0) then; q = 0.; else; read(rest, *) q; end if
    rsum = 0.d0
    do k = 1, 24
      call rule_reservoir_step(ln, q, 0., dt, h, qo); rsum = rsum + qo
    end do
    write(v, '(a,",",f12.4,",",f10.5)') trim(day), rsum / 24.d0, h
  end do
end program test_driver
