"""Spectrally resolved radiative heat-flux model (Eqs. 1-3 and 6 of the paper).

All integrals use the same discretisation as the calculations reported in the
paper: a uniform wavelength grid (1000 points, 0.25-19.974 um), a 1 degree
zenith-angle grid (0-89 degrees) and left Riemann sums.  The measured
hemispherical emissivity is used as an angle-independent emissivity.
"""

from pathlib import Path

import numpy as np
from scipy.interpolate import interp1d
from scipy.io import loadmat

# Physical constants, with the rounded values used for the paper's results.
H_PLANCK = 6.626e-34  # J s
C_LIGHT = 3e8  # m/s
K_BOLTZMANN = 1.38e-23  # J/K

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Spectrum file, and the broadband values of Table 2 of the paper.
MATERIALS = {
    "new_zinc": {"file": "Zinc_new.mat", "solar_absorptance": 0.30, "thermal_absorptance": 0.03},
    "zinc_3_4_year": {"file": "Zinc_3_4.mat", "solar_absorptance": 0.87, "thermal_absorptance": 0.84},
    "zinc_150_year": {"file": "Zinc_150.mat", "solar_absorptance": 0.74, "thermal_absorptance": 0.92},
    "quartz_zinc": {"file": "Quartz_Zinc.mat", "solar_absorptance": 0.75, "thermal_absorptance": 0.51},
    "copper": {"file": "Copper.mat", "solar_absorptance": 0.36, "thermal_absorptance": 0.02},
}


def load_two_column(path):
    """Read a two-column table (x, y) from a MATLAB .mat file or a text/CSV file.

    Handles both MATLAB v5 files and v7.3 (HDF5) files, whatever the name of
    the variable stored inside and whichever way round the array is.
    """
    path = Path(path)
    if path.suffix.lower() == ".mat":
        try:
            content = loadmat(path)
            arrays = [v for k, v in content.items() if not k.startswith("__")]
        except NotImplementedError:  # MATLAB v7.3 = HDF5
            import h5py

            with h5py.File(path, "r") as f:
                arrays = [f[k][:] for k in f.keys()]
        data = np.asarray(arrays[0], dtype=float)
    else:
        data = np.genfromtxt(path, delimiter=",", comments="#")
        data = data[~np.isnan(data).any(axis=1)]  # drop a header line, if any
    if data.shape[0] == 2 and data.shape[1] != 2:
        data = data.T
    return data[:, 0], data[:, 1]


def load_emissivity(path):
    """Spectral emissivity (0-1) from a measured hemispherical reflectance file.

    The file holds wavelength (um) and hemispherical reflectance (%).  The
    samples are opaque, so emissivity = absorptivity = 1 - reflectance.
    """
    wavelength_um, reflectance_percent = load_two_column(path)
    return wavelength_um, (100.0 - reflectance_percent) / 100.0


def resample(x, y, grid):
    """Linear interpolation onto ``grid``; zero outside the measured range."""
    values = interp1d(x, y, bounds_error=False, fill_value=0)(grid)
    return np.nan_to_num(values)


def planck(wavelength_m, temperature):
    """Blackbody spectral radiance, W m-2 sr-1 m-1."""
    exponent = H_PLANCK * C_LIGHT / (wavelength_m * K_BOLTZMANN * temperature)
    return 2 * H_PLANCK * C_LIGHT**2 / wavelength_m**5 / (np.exp(exponent) - 1)


class SpectralSurface:
    """A surface with a measured spectral emissivity under a given atmosphere."""

    def __init__(
        self,
        spectrum_file,
        transmittance_file=DATA_DIR / "Trans_litt_03_20mum.mat",
        solar_file=DATA_DIR / "AM15_bis.mat",
        n_wavelengths=1000,
        wavelength_range=(0.25, 19.974),
        n_angles=91,
    ):
        self.wavelength_um = np.linspace(*wavelength_range, n_wavelengths)
        zenith = np.radians(np.linspace(0, 90, n_angles))

        self.emissivity = resample(*load_emissivity(spectrum_file), self.wavelength_um)
        self.transmittance = resample(*load_two_column(transmittance_file), self.wavelength_um)
        # AM1.5 spectral irradiance, W m-2 nm-1
        self.solar_irradiance = resample(*load_two_column(solar_file), self.wavelength_um)

        # Left Riemann sums: the last wavelength and the 90 degree angle are end points.
        self._wavelength_m = self.wavelength_um[:-1] * 1e-6
        self._d_wavelength = np.diff(self.wavelength_um) * 1e-6
        self._eps = self.emissivity[:-1]
        theta = zenith[:-1]
        weights = 2 * np.pi * np.diff(zenith) * np.sin(theta) * np.cos(theta)
        self._hemisphere = weights.sum()
        # Angular integral of t(lambda)**(1/cos(theta)), the clear-sky path transmittance.
        path_transmittance = self.transmittance[:-1, None] ** (1.0 / np.cos(theta)[None, :])
        self._sky_window = (path_transmittance * weights).sum(axis=1)

    def emitted_power(self, surface_temperature):
        """P_rad (W/m2), Eq. 1: thermal radiation emitted by the surface."""
        spectral = self._d_wavelength * planck(self._wavelength_m, surface_temperature) * self._eps
        return self._hemisphere * spectral.sum()

    def absorbed_atmospheric_power(self, ambient_temperature, cloud_fraction=0.0):
        """P_atm (W/m2), Eq. 2: atmospheric radiation absorbed by the surface.

        The atmospheric emissivity is 1 - (1 - c) * t(lambda)**(1/cos(theta)),
        with c the cloud fraction (0-1).
        """
        spectral = self._d_wavelength * planck(self._wavelength_m, ambient_temperature) * self._eps
        sky_emissivity = self._hemisphere - (1.0 - cloud_fraction) * self._sky_window
        return (spectral * sky_emissivity).sum()

    def absorbed_solar_power(self):
        """P_sun (W/m2), Eq. 3: absorbed AM1.5 solar irradiance."""
        d_wavelength_nm = self._d_wavelength * 1e9
        return (d_wavelength_nm * self._eps * self.solar_irradiance[:-1]).sum()

    def net_longwave_flux(self, surface_temperature, ambient_temperature, cloud_fraction=0.0):
        """P_LWR,spectral = P_rad - P_atm (W/m2), Eq. 6.  Positive = heat loss."""
        return self.emitted_power(surface_temperature) - self.absorbed_atmospheric_power(
            ambient_temperature, cloud_fraction
        )


def load_material(name, spectra_dir=DATA_DIR / "spectra", **kwargs):
    """Build the :class:`SpectralSurface` of one of the materials of the paper."""
    return SpectralSurface(Path(spectra_dir) / MATERIALS[name]["file"], **kwargs)
