"""Reference simulation with the constant-emissivity model of EnergyPlus.

The roof layer is given the broadband thermal and solar absorptance of the
material (Table 2 of the paper) and EnergyPlus is run once over the year.

    python src/constant_emissivity.py --material zinc_150_year --energyplus /path/to/energyplus
"""

import argparse
from pathlib import Path

import energyplus_io as ep
from spectral_model import MATERIALS

TEMPLATE_IDF = ep.REPO_DIR / "energyplus" / "5ZoneAirCooled_constant.idf"
BROADBAND = {**MATERIALS, "f08_metal": {"thermal_absorptance": 0.92, "solar_absorptance": 0.76}}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--material", required=True, choices=list(BROADBAND))
    parser.add_argument("--energyplus", help="EnergyPlus executable (default: $ENERGYPLUS_EXE or 'energyplus')")
    parser.add_argument("--weather", default=ep.DEFAULT_WEATHER, help="EPW weather file")
    parser.add_argument("--idf", default=TEMPLATE_IDF, help="EnergyPlus input file used as template")
    parser.add_argument("--work-dir", default="run_constant")
    args = parser.parse_args()

    properties = BROADBAND[args.material]
    lines = ep.read_idf(args.idf)
    ep.set_roof_absorptance(lines, properties["thermal_absorptance"], properties["solar_absorptance"])
    ep.set_run_period(lines, (1, 1), (12, 31))
    idf = Path(args.work_dir) / "constant.idf"
    ep.write_idf(idf, lines)

    output_dir = Path(args.work_dir) / "outputs"
    ep.run_energyplus(ep.find_energyplus(args.energyplus), idf, args.weather, output_dir)
    ep.print_monthly(ep.read_cooling_electricity(output_dir, "Monthly"))


if __name__ == "__main__":
    main()
