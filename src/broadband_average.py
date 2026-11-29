"""Broadband properties derived from the measured spectra (Table 2 of the paper).

* thermal emissivity: spectral emissivity weighted by the blackbody spectrum
  at 300 K over 2.5-19.974 um;
* solar absorptance: 1 - spectral reflectance weighted by the AM1.5 spectrum
  over 0.25-2.5 um.

These are the constant values given to EnergyPlus in the constant-emissivity
model.

    python src/broadband_average.py
"""

import argparse
from pathlib import Path

import numpy as np

from spectral_model import DATA_DIR, MATERIALS, load_emissivity, load_two_column

_trapz = getattr(np, "trapezoid", None) or np.trapz  # NumPy 2 renamed trapz


def planck_exitance(wavelength_m, temperature):
    """Blackbody spectral exitance, W m-2 m-1 (CODATA constants)."""
    h, c, k = 6.62607015e-34, 299792458.0, 1.380649e-23
    return 2 * np.pi * h * c**2 / wavelength_m**5 / (np.exp(h * c / (wavelength_m * k * temperature)) - 1.0)


def thermal_emissivity(wavelength_um, emissivity, temperature=300.0, band_um=(2.5, 19.974)):
    order = np.argsort(wavelength_um)
    wavelength_um, emissivity = wavelength_um[order], emissivity[order]
    band = (wavelength_um >= band_um[0]) & (wavelength_um <= band_um[1])
    wavelength_m = wavelength_um[band] * 1e-6
    blackbody = planck_exitance(wavelength_m, temperature)
    return _trapz(emissivity[band] * blackbody, wavelength_m) / _trapz(blackbody, wavelength_m)


def solar_absorptance(wavelength_um, emissivity, solar_wavelength_um, solar_irradiance, band_um=(0.25, 2.5)):
    order = np.argsort(solar_wavelength_um)
    solar_wavelength_um, solar_irradiance = solar_wavelength_um[order], solar_irradiance[order]
    band = (
        (solar_wavelength_um >= max(band_um[0], wavelength_um.min()))
        & (solar_wavelength_um <= min(band_um[1], wavelength_um.max()))
    )
    order = np.argsort(wavelength_um)
    reflectance = np.interp(solar_wavelength_um[band], wavelength_um[order], 1.0 - emissivity[order])
    albedo = _trapz(reflectance * solar_irradiance[band], solar_wavelength_um[band]) / _trapz(
        solar_irradiance[band], solar_wavelength_um[band]
    )
    return 1.0 - albedo


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--materials", nargs="+", default=list(MATERIALS), choices=list(MATERIALS))
    parser.add_argument("--spectra-dir", default=DATA_DIR / "spectra")
    args = parser.parse_args()

    solar = load_two_column(DATA_DIR / "AM15_bis.mat")
    print(f"{'material':<16}{'thermal emissivity':>20}{'solar absorptance':>20}")
    for name in args.materials:
        wavelength_um, emissivity = load_emissivity(Path(args.spectra_dir) / MATERIALS[name]["file"])
        eps = thermal_emissivity(wavelength_um, emissivity)
        alpha = solar_absorptance(wavelength_um, emissivity, *solar)
        print(f"{name:<16}{eps:20.3f}{alpha:20.3f}")


if __name__ == "__main__":
    main()
