"""Material-scale radiative cooling power (Section 2.3 of the paper).

Computes P_rad, P_atm and P_sun for each roofing material at a fixed surface
and ambient temperature, without conduction or convection, and prints the
night-time (P_rad - P_atm) and daytime (P_rad - P_atm - P_sun) net cooling
power.

    python src/cooling_power.py
    python src/cooling_power.py --materials new_zinc copper --temperature 303.15
"""

import argparse

from spectral_model import DATA_DIR, MATERIALS, load_material


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--materials", nargs="+", default=list(MATERIALS), choices=list(MATERIALS))
    parser.add_argument("--spectra-dir", default=DATA_DIR / "spectra")
    parser.add_argument("--temperature", type=float, default=303.15, help="surface temperature, K")
    parser.add_argument("--ambient", type=float, default=303.15, help="ambient air temperature, K")
    parser.add_argument("--cloud", type=float, default=0.0, help="cloud fraction, 0-1")
    parser.add_argument("--n-wavelengths", type=int, default=8000, help="points of the wavelength grid")
    args = parser.parse_args()

    print(f"{'material':<16}{'P_rad':>9}{'P_atm':>9}{'P_sun':>9}{'night':>9}{'day':>9}   (W/m2)")
    for name in args.materials:
        surface = load_material(name, args.spectra_dir, n_wavelengths=args.n_wavelengths)
        p_rad = surface.emitted_power(args.temperature)
        p_atm = surface.absorbed_atmospheric_power(args.ambient, args.cloud)
        p_sun = surface.absorbed_solar_power()
        night = p_rad - p_atm
        print(f"{name:<16}{p_rad:9.1f}{p_atm:9.1f}{p_sun:9.1f}{night:9.1f}{night - p_sun:9.1f}")


if __name__ == "__main__":
    main()
