# Data

## Reference spectra

| File | Content | Columns |
| --- | --- | --- |
| `AM15_bis.mat` | AM1.5 reference solar spectrum | wavelength (µm), spectral irradiance (W m⁻² nm⁻¹) |
| `Trans_litt_03_20mum.mat` | Zenith atmospheric transmittance | wavelength (µm), transmittance (0–1) |

The atmospheric transmittance comes from the infrared transmission spectra
published by the Gemini Observatory:
https://www.gemini.edu/observing/telescopes-and-sites/sites#Transmission

## Measured spectra of the roofing materials (`spectra/`)

One file per material:

| Material | File |
| --- | --- |
| New zinc | `Zinc_new.mat` |
| 3–4-year zinc | `Zinc_3_4.mat` |
| 150-year zinc | `Zinc_150.mat` |
| Quartz zinc | `Quartz_Zinc.mat` |
| Copper | `Copper.mat` |

Each file holds a two-column array: wavelength (µm, 0.25–19.974) and
hemispherical spectral reflectance (%), obtained by merging the UV–Vis–NIR
(PerkinElmer Lambda 1050) and mid-infrared (PerkinElmer Spectrum 3 FTIR with
integrating sphere) measurements. The files are in the MATLAB v7.3 (HDF5)
format.

To use other spectra, give their directory to the scripts with
`--spectra-dir`; MATLAB `.mat` files (v5 or v7.3) and two-column `.csv` files
are accepted.

## Weather file (`weather/`)

`FRA_Paris.Orly.071490_IWEC.epw` (Paris-Orly, IWEC) is not redistributed here.
It can be downloaded from https://energyplus.net/weather and placed in
`data/weather/`.
