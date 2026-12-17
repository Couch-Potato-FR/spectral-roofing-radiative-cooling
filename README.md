# Spectrally resolved radiative properties of roofing materials

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24682286.svg)](https://doi.org/10.5281/zenodo.24682286)

Computational scripts for the article

> Y. Yan, A. Hervé, M. Hendel, T. Bourouina, E. Nefzaoui,
> *Spectrally resolved radiative properties of roofing materials for urban heat
> mitigation and building energy assessment*, Urban Climate 70 (2026) 103169.
> [https://doi.org/10.1016/j.uclim.2026.103169](https://doi.org/10.1016/j.uclim.2026.103169)# Spectrally resolved radiative properties of roofing materials

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24682286.svg)](https://doi.org/10.5281/zenodo.24682286)

Computational scripts for the article

> Y. Yan, A. Hervé, M. Hendel, T. Bourouina, E. Nefzaoui,
> *Spectrally resolved radiative properties of roofing materials for urban heat
> mitigation and building energy assessment*, Urban Climate 70 (2026) 103169.
> https://doi.org/10.1016/j.uclim.2026.103169

The repository contains the spectral radiative cooling calculations and the
coupled Python–EnergyPlus simulation described in the article.

## Contents

| Path | Purpose |
| --- | --- |
| `src/spectral_model.py` | Spectral radiative model: emitted power, absorbed atmospheric and solar power (Eqs. 1–3, 6) |
| `src/cooling_power.py` | Material-scale radiative cooling power (Section 3.2, Fig. 4) |
| `src/broadband_average.py` | Broadband thermal emissivity and solar absorptance from the spectra (Table 2) |
| `src/coupled_energyplus.py` | Coupled spectral model / EnergyPlus simulation (Sections 2.4 and 3.3) |
| `src/constant_emissivity.py` | Reference simulation with the constant-emissivity model of EnergyPlus |
| `src/energyplus_io.py` | Helpers: EPW reading, IDF editing, running EnergyPlus, reading outputs |
| `energyplus/` | EnergyPlus input files of the five-zone building (see `energyplus/README.md`) |
| `data/` | Input data (see `data/README.md`) |

## Requirements

- Python 3.9 or later, with the packages of `requirements.txt`:

  ```bash
  pip install -r requirements.txt
  ```

- [EnergyPlus](https://energyplus.net) 24.2 for the building simulations. The
  input files are in the 24.2 format; other versions need them to be converted
  with the EnergyPlus IDF version updater.
- The weather file `FRA_Paris.Orly.071490_IWEC.epw` (Paris-Orly, IWEC), which
  can be downloaded from https://energyplus.net/weather and placed in
  `data/weather/`.

The scripts were tested with Python 3.9, NumPy 2.0, SciPy 1.13, pandas 2.3 and
h5py 3.14, and with EnergyPlus 24.2.0 on macOS (Apple silicon). The results of
the article were obtained with EnergyPlus 24.2.0 on Windows; for identical
input files, the macOS build gives a cooling electricity consumption 2–3%
lower than the Windows build.

## Usage

The commands are run from the root of the repository.

Radiative cooling power of the materials at 303.15 K, clear sky:

```bash
python src/cooling_power.py
```

Broadband properties used by the constant-emissivity model:

```bash
python src/broadband_average.py
```

Coupled simulation for one material (`new_zinc`, `zinc_3_4_year`,
`zinc_150_year`, `quartz_zinc` or `copper`):

```bash
python src/coupled_energyplus.py --material zinc_150_year --energyplus /path/to/energyplus
```

Constant-emissivity reference simulation:

```bash
python src/constant_emissivity.py --material zinc_150_year --energyplus /path/to/energyplus
```

The EnergyPlus executable can also be given once through the environment
variable `ENERGYPLUS_EXE`. Every script lists its options with `--help`.

## Method

### Spectral radiative model

The measured hemispherical reflectance R(λ) gives the spectral emissivity
ε(λ) = 1 − R(λ) (opaque samples), used as an angle-independent emissivity.
With the atmospheric emissivity ε_atm(λ, θ) = 1 − (1 − c) t(λ)^(1/cos θ), where
t(λ) is the zenith atmospheric transmittance and c the cloud fraction, the
model evaluates

- P_rad(T): thermal radiation emitted by the surface at temperature T,
- P_atm(T_amb): atmospheric radiation absorbed by the surface,
- P_sun: absorbed AM1.5 solar irradiance,

by numerical integration over wavelength (0.25–19.974 µm) and zenith angle
(1° steps). The material-scale results use 8000 wavelength points and the
coupled simulation 1000.

### Coupling with EnergyPlus

The long-wave model of EnergyPlus is switched off for the roof by setting its
thermal absorptance to 10⁻⁶. The net spectral long-wave flux
P_LWR,spectral = P_rad − P_atm is instead applied to the outside face of the
roof (surface `TOP-1`) as an hourly heat sink, through the schedule
`RC_qDelta_Sched` of a `SurfaceProperty:HeatBalanceSourceTerm` object. The
solar absorptance of the roof is that of the material `F08` in the input file,
0.89; another value can be given with `--solar-absorptance`.

P_rad depends on the roof surface temperature, which is itself a result of
EnergyPlus. The simulation therefore proceeds day by day: the 24 hourly fluxes
are computed from the hourly air temperature and opaque sky cover of the
weather file and from an estimate of the hourly roof surface temperature;
EnergyPlus simulates the day; the estimate is then replaced by the mean of the
estimate and the simulated temperature, until the largest hourly difference is
below the tolerance (`--tol`, 0.1 K by default). The estimate is carried over
from one day to the next, starting from 297.15 K.

Two iteration procedures are available (`--iteration`):

- `converged` (default) is the procedure described in the article. The fluxes
  are recomputed and EnergyPlus is run again at every iteration, until the
  surface temperature used for the fluxes and the simulated one agree within
  the tolerance on the same day.
- `as-published` computes the fluxes of a day once, from the surface
  temperature estimate obtained on the preceding day, and runs EnergyPlus once
  per day. The cooling electricity consumptions of Fig. 5 of the article were
  obtained with this procedure and a tolerance of 1 K
  (`--iteration as-published --tol 1`).

The results of Fig. 5 cover the cooling season, from 1 April to 31 October,
which are the default values of `--start` and `--end`.

`coupled_energyplus.py` writes the daily results (iterations, residual,
cooling electricity) to `results_<material>.csv` and prints the monthly
cooling electricity consumption.

## Data

- `data/AM15_bis.mat`: AM1.5 reference solar spectrum (wavelength in µm,
  irradiance in W m⁻² nm⁻¹).
- `data/Trans_litt_03_20mum.mat`: zenith atmospheric transmittance spectrum
  (wavelength in µm, transmittance), from the infrared transmission spectra
  published by the Gemini Observatory:
  https://www.gemini.edu/observing/telescopes-and-sites/sites#Transmission
- `data/spectra/`: measured hemispherical reflectance spectra of the five
  roofing materials, 0.25–19.974 µm (wavelength in µm, reflectance in %). The
  files are described in `data/README.md`.

## Citation

If you use this code, please cite the article above. Citation metadata are
given in `CITATION.cff`.

Version 1.0.0, which corresponds to the article, is archived on Zenodo:
https://doi.org/10.5281/zenodo.24682286

## License

The code is released under the MIT License (see `LICENSE`). The EnergyPlus
input files are derived from an example file distributed with EnergyPlus and
remain subject to the EnergyPlus license (see `energyplus/README.md`).


The repository contains the spectral radiative cooling calculations and the
coupled Python–EnergyPlus simulation described in the article.

<!-- === DEMO_ADDON_START (delete this block to restore original README) === -->
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776ab)](https://www.python.org/)
[![EnergyPlus](https://img.shields.io/badge/EnergyPlus-24.2-e05a2b)](https://energyplus.net)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

```text
Inputs (spectra, AM1.5, transmittance, IWEC EPW)
  │
  ▼
src/spectral_model.py ──► P_LWR,spectral = P_rad − P_atm (RC_qDelta_Sched)
  │                                          │
  ▼ (loop until max |T_sim − T_est| < tol)   ▼
T_est update ◄──── EnergyPlus 24.2 (roof absorptance = 1e-6, TOP-1) ──► results_<material>.csv
```

<details>
<summary>Quick commands (converged vs. as-published)</summary>

```bash
export ENERGYPLUS_EXE=/path/to/energyplus
python src/coupled_energyplus.py --material zinc_150_year --iteration as-published --tol 1
python src/coupled_energyplus.py --material zinc_150_year --iteration converged --tol 0.1
```

</details>
<!-- === DEMO_ADDON_END === -->

## Contents

| Path | Purpose |
| --- | --- |
| `src/spectral_model.py` | Spectral radiative model: emitted power, absorbed atmospheric and solar power (Eqs. 1–3, 6) |
| `src/cooling_power.py` | Material-scale radiative cooling power (Section 3.2, Fig. 4) |
| `src/broadband_average.py` | Broadband thermal emissivity and solar absorptance from the spectra (Table 2) |
| `src/coupled_energyplus.py` | Coupled spectral model / EnergyPlus simulation (Sections 2.4 and 3.3) |
| `src/constant_emissivity.py` | Reference simulation with the constant-emissivity model of EnergyPlus |
| `src/energyplus_io.py` | Helpers: EPW reading, IDF editing, running EnergyPlus, reading outputs |
| `energyplus/` | EnergyPlus input files of the five-zone building (see `energyplus/README.md`) |
| `data/` | Input data (see `data/README.md`) |

## Requirements

- Python 3.9 or later, with the packages of `requirements.txt`:

  ```bash
  pip install -r requirements.txt
  ```

- [EnergyPlus](https://energyplus.net) 24.2 for the building simulations. The
  input files are in the 24.2 format; other versions need them to be converted
  with the EnergyPlus IDF version updater.
- The weather file `FRA_Paris.Orly.071490_IWEC.epw` (Paris-Orly, IWEC), which
  can be downloaded from [https://energyplus.net/weather](https://energyplus.net/weather) and placed in
  `data/weather/`.

The scripts were tested with Python 3.9, NumPy 2.0, SciPy 1.13, pandas 2.3 and
h5py 3.14, and with EnergyPlus 24.2.0 on macOS (Apple silicon). The results of
the article were obtained with EnergyPlus 24.2.0 on Windows; for identical
input files, the macOS build gives a cooling electricity consumption 2–3%
lower than the Windows build.

## Usage

The commands are run from the root of the repository.

Radiative cooling power of the materials at 303.15 K, clear sky:

```bash
python src/cooling_power.py
```

Broadband properties used by the constant-emissivity model:

```bash
python src/broadband_average.py
```

Coupled simulation for one material (`new_zinc`, `zinc_3_4_year`,
`zinc_150_year`, `quartz_zinc` or `copper`):

```bash
python src/coupled_energyplus.py --material zinc_150_year --energyplus /path/to/energyplus
```

Constant-emissivity reference simulation:

```bash
python src/constant_emissivity.py --material zinc_150_year --energyplus /path/to/energyplus
```

The EnergyPlus executable can also be given once through the environment
variable `ENERGYPLUS_EXE`. Every script lists its options with `--help`.

## Method

### Spectral radiative model

The measured hemispherical reflectance R(λ) gives the spectral emissivity
ε(λ) = 1 − R(λ) (opaque samples), used as an angle-independent emissivity.
With the atmospheric emissivity ε_atm(λ, θ) = 1 − (1 − c) t(λ)^(1/cos θ), where
t(λ) is the zenith atmospheric transmittance and c the cloud fraction, the
model evaluates

- P_rad(T): thermal radiation emitted by the surface at temperature T,
- P_atm(T_amb): atmospheric radiation absorbed by the surface,
- P_sun: absorbed AM1.5 solar irradiance,

by numerical integration over wavelength (0.25–19.974 µm) and zenith angle
(1° steps). The material-scale results use 8000 wavelength points and the
coupled simulation 1000.

### Coupling with EnergyPlus

The long-wave model of EnergyPlus is switched off for the roof by setting its
thermal absorptance to 10⁻⁶. The net spectral long-wave flux
P_LWR,spectral = P_rad − P_atm is instead applied to the outside face of the
roof (surface `TOP-1`) as an hourly heat sink, through the schedule
`RC_qDelta_Sched` of a `SurfaceProperty:HeatBalanceSourceTerm` object. The
solar absorptance of the roof is that of the material `F08` in the input file,
0.89; another value can be given with `--solar-absorptance`.

P_rad depends on the roof surface temperature, which is itself a result of
EnergyPlus. The simulation therefore proceeds day by day: the 24 hourly fluxes
are computed from the hourly air temperature and opaque sky cover of the
weather file and from an estimate of the hourly roof surface temperature;
EnergyPlus simulates the day; the estimate is then replaced by the mean of the
estimate and the simulated temperature, until the largest hourly difference is
below the tolerance (`--tol`, 0.1 K by default). The estimate is carried over
from one day to the next, starting from 297.15 K.

Two iteration procedures are available (`--iteration`):

- `converged` (default) is the procedure described in the article. The fluxes
  are recomputed and EnergyPlus is run again at every iteration, until the
  surface temperature used for the fluxes and the simulated one agree within
  the tolerance on the same day.
- `as-published` computes the fluxes of a day once, from the surface
  temperature estimate obtained on the preceding day, and runs EnergyPlus once
  per day. The cooling electricity consumptions of Fig. 5 of the article were
  obtained with this procedure and a tolerance of 1 K
  (`--iteration as-published --tol 1`).

The results of Fig. 5 cover the cooling season, from 1 April to 31 October,
which are the default values of `--start` and `--end`.

`coupled_energyplus.py` writes the daily results (iterations, residual,
cooling electricity) to `results_<material>.csv` and prints the monthly
cooling electricity consumption.

## Data

- `data/AM15_bis.mat`: AM1.5 reference solar spectrum (wavelength in µm,
  irradiance in W m⁻² nm⁻¹).
- `data/Trans_litt_03_20mum.mat`: zenith atmospheric transmittance spectrum
  (wavelength in µm, transmittance), from the infrared transmission spectra
  published by the Gemini Observatory:
  [https://www.gemini.edu/observing/telescopes-and-sites/sites#Transmission](https://www.gemini.edu/observing/telescopes-and-sites/sites#Transmission)
- `data/spectra/`: measured hemispherical reflectance spectra of the five
  roofing materials, 0.25–19.974 µm (wavelength in µm, reflectance in %). The
  files are described in `data/README.md`.

## Citation

If you use this code, please cite the article above. Citation metadata are
given in `CITATION.cff`.

Version 1.0.0, which corresponds to the article, is archived on Zenodo:
[https://doi.org/10.5281/zenodo.24682286](https://doi.org/10.5281/zenodo.24682286)

## License

The code is released under the MIT License (see `LICENSE`). The EnergyPlus
input files are derived from an example file distributed with EnergyPlus and
remain subject to the EnergyPlus license (see `energyplus/README.md`).

```
