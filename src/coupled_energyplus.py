"""Coupled spectral radiative model / EnergyPlus simulation (Section 2.4 of the paper).

For each simulated day:

1. the net long-wave flux of the roof, P_LWR,spectral = P_rad - P_atm, is
   computed for each hour from the measured spectral emissivity, the hourly
   air temperature and opaque sky cover of the weather file, and an estimate
   of the hourly roof surface temperature;
2. the 24 fluxes are written to the EnergyPlus input file as a heat sink on
   the outside face of the roof (SurfaceProperty:HeatBalanceSourceTerm), the
   thermal absorptance of the roof being set to ~0 to switch off the
   constant-emissivity long-wave model of EnergyPlus;
3. EnergyPlus simulates the day and returns the roof surface temperature;
4. the surface temperature estimate is replaced by the mean of the estimate
   and the simulated value, until both agree within the tolerance.

The cooling electricity consumption of the day is that of the last run.

    python src/coupled_energyplus.py --material zinc_150_year --energyplus /path/to/energyplus
"""

import argparse
import csv
from pathlib import Path

import numpy as np

import energyplus_io as ep
from spectral_model import DATA_DIR, MATERIALS, load_material

TEMPLATE_IDF = ep.REPO_DIR / "energyplus" / "5ZoneAirCooled_spectral.idf"
SCHEDULE = "RC_qDelta_Sched"


def parse_date(text):
    month, day = (int(part) for part in text.split("-"))
    return month, day


def simulate_day(args, surface, template, weather, energyplus, doy, guess):
    """Iterate one day; returns (cooling electricity J, iterations, residual K, new guess)."""
    air_temperature, cloud = weather
    month, day = ep.month_and_day(doy)
    hours = range((doy - 1) * 24, doy * 24)
    idf = Path(args.work_dir) / "coupled.idf"
    output_dir = Path(args.work_dir) / "outputs"

    def run(surface_temperature):
        flux = [
            surface.net_longwave_flux(surface_temperature[h], air_temperature[row], cloud[row])
            for h, row in enumerate(hours)
        ]
        lines = list(template)
        ep.set_hourly_schedule(lines, SCHEDULE, [-q for q in flux])  # negative = heat sink
        ep.set_run_period(lines, (month, day), (month, day))
        ep.write_idf(idf, lines)
        ep.run_energyplus(energyplus, idf, args.weather, output_dir)
        return ep.read_hourly_surface_temperature(output_dir, month, day)

    simulated = None
    for iteration in range(1, args.max_iter + 1):
        if simulated is None or args.iteration == "converged":
            simulated = run(guess)
        residual = np.abs(guess - simulated).max()
        if residual <= args.tol:
            break
        guess = (guess + simulated) / 2.0
    else:
        print(f"  {month:02d}/{day:02d}: tolerance not reached after {args.max_iter} iterations")

    cooling = ep.read_cooling_electricity(output_dir).sum()
    return cooling, iteration, residual, guess


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--material", required=True, choices=list(MATERIALS))
    parser.add_argument("--energyplus", help="EnergyPlus executable (default: $ENERGYPLUS_EXE or 'energyplus')")
    parser.add_argument("--weather", default=ep.DEFAULT_WEATHER, help="EPW weather file")
    parser.add_argument("--idf", default=TEMPLATE_IDF, help="EnergyPlus input file used as template")
    parser.add_argument("--spectra-dir", default=DATA_DIR / "spectra")
    parser.add_argument(
        "--solar-absorptance", type=float,
        help="solar absorptance of the roof (default: value of the input file, 0.89)",
    )
    parser.add_argument("--start", type=parse_date, default=(4, 1), metavar="MM-DD", help="first day (default 04-01)")
    parser.add_argument("--end", type=parse_date, default=(10, 31), metavar="MM-DD", help="last day (default 10-31)")
    parser.add_argument(
        "--tol", type=float, default=0.1, help="convergence tolerance on the surface temperature, K (default 0.1)"
    )
    parser.add_argument("--max-iter", type=int, default=50)
    parser.add_argument("--initial-temperature", type=float, default=297.15, help="first surface temperature guess, K")
    parser.add_argument(
        "--iteration", choices=["converged", "as-published"], default="converged",
        help="'converged' (default): the flux is recomputed and EnergyPlus re-run at every iteration. "
        "'as-published': the flux of each day is computed once, from the surface temperature "
        "estimate carried over from the previous day (see README).",
    )
    parser.add_argument("--work-dir", default="run", help="directory for the working IDF and EnergyPlus outputs")
    parser.add_argument("--results", help="CSV file for the daily results (default: results_<material>.csv)")
    args = parser.parse_args()

    energyplus = ep.find_energyplus(args.energyplus)
    weather = ep.read_epw(args.weather)
    surface = load_material(args.material, args.spectra_dir)
    template = ep.read_idf(args.idf)
    ep.set_roof_absorptance(template, thermal="0.000001", solar=args.solar_absorptance)

    results = Path(args.results or f"results_{args.material}.csv")
    monthly = np.zeros(12)
    guess = np.full(24, args.initial_temperature)
    with open(results, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["month", "day", "iterations", "residual_K", "cooling_electricity_J"])
        for doy in range(ep.day_of_year(*args.start), ep.day_of_year(*args.end) + 1):
            cooling, iterations, residual, guess = simulate_day(
                args, surface, template, weather, energyplus, doy, guess
            )
            month, day = ep.month_and_day(doy)
            monthly[month - 1] += cooling
            writer.writerow([month, day, iterations, f"{residual:.4f}", f"{cooling:.1f}"])
            f.flush()
            print(f"{month:02d}/{day:02d}  iterations={iterations}  residual={residual:.3f} K  "
                  f"cooling={cooling / 3.6e6:.2f} kWh")

    ep.print_monthly(monthly)
    print(f"\nDaily results written to {results}")


if __name__ == "__main__":
    main()
