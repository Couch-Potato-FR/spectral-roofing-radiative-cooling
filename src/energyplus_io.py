"""Helpers to edit the EnergyPlus input file, run EnergyPlus and read its results."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

REPO_DIR = Path(__file__).resolve().parent.parent
DEFAULT_WEATHER = REPO_DIR / "data" / "weather" / "FRA_Paris.Orly.071490_IWEC.epw"
DAYS_IN_MONTH = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ----------------------------------------------------------------- weather

def read_epw(path):
    """Hourly dry-bulb temperature (K) and opaque sky cover (0-1) of an EPW file."""
    data = pd.read_csv(path, skiprows=8, header=None)
    if len(data) != 8760:
        raise ValueError(f"{path}: expected 8760 hourly records, found {len(data)}")
    dry_bulb_k = data[6].to_numpy(dtype=float) + 273.15
    opaque_sky_cover = data[23].to_numpy(dtype=float) / 10.0  # EPW gives tenths
    return dry_bulb_k, opaque_sky_cover


def day_of_year(month, day):
    return sum(DAYS_IN_MONTH[: month - 1]) + day


def month_and_day(doy):
    month = 1
    for length in DAYS_IN_MONTH:
        if doy <= length:
            return month, doy
        doy -= length
        month += 1
    raise ValueError("day of year out of range")


# ---------------------------------------------------------------- IDF edits

def _code(line):
    return line.split("!")[0]


def _find_object(lines, class_name, object_name):
    """(first field line, last line) of the object ``class_name`` named ``object_name``."""
    for start, line in enumerate(lines):
        if _code(line).strip().lower() != class_name.lower() + ",":
            continue
        name_line = start + 1
        while not _code(lines[name_line]).strip():
            name_line += 1
        if _code(lines[name_line]).split(",")[0].strip().lower() != object_name.lower():
            continue
        end = name_line
        while ";" not in _code(lines[end]):
            end += 1
        return name_line + 1, end
    raise ValueError(f"{class_name} object '{object_name}' not found in the IDF")


def set_fields(lines, class_name, object_name, values):
    """Set fields of an IDF object, identified by their ``!- Field Name`` comment."""
    first, last = _find_object(lines, class_name, object_name)
    remaining = {label.lower(): value for label, value in values.items()}
    for i in range(first, last + 1):
        if "!-" not in lines[i]:
            continue
        label = lines[i].split("!-", 1)[1].strip().lower()
        if label in remaining:
            lines[i] = re.sub(r"^(\s*)[^,;!]*([,;])", rf"\g<1>{remaining.pop(label)}\g<2>", lines[i], count=1)
    if remaining:
        raise ValueError(f"fields {sorted(remaining)} not found in {class_name} '{object_name}'")


_UNTIL = re.compile(r"(Until:\s*\d{1,2}:\d{2}\s*,\s*)(-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)(\s*[;,])", re.IGNORECASE)


def set_hourly_schedule(lines, schedule_name, hourly_values):
    """Write 24 hourly values into the ``Until:`` lines of a Schedule:Compact."""
    first, last = _find_object(lines, "Schedule:Compact", schedule_name)
    values = iter(hourly_values)
    count = 0
    for i in range(first, last + 1):
        if "until:" in _code(lines[i]).lower():
            lines[i] = _UNTIL.sub(lambda m: f"{m.group(1)}{next(values)}{m.group(3)}", lines[i], count=1)
            count += 1
    if count != 24:
        raise ValueError(f"schedule '{schedule_name}' has {count} 'Until:' lines, expected 24")


def set_run_period(lines, begin, end, name="Run Period 1"):
    """Set the simulated period; ``begin`` and ``end`` are (month, day)."""
    set_fields(lines, "RunPeriod", name, {
        "Begin Month": begin[0], "Begin Day of Month": begin[1],
        "End Month": end[0], "End Day of Month": end[1],
    })


def set_roof_absorptance(lines, thermal, solar=None, material="F08"):
    """Set the radiative properties of the roof layer (visible = solar).

    With ``solar=None`` the solar and visible absorptance of the input file are kept.
    """
    values = {"Thermal Absorptance": thermal}
    if solar is not None:
        values.update({"Solar Absorptance": solar, "Visible Absorptance": solar})
    set_fields(lines, "Material", material, values)


def read_idf(path):
    with open(path, "r", encoding="utf-8", newline="") as f:
        return f.readlines()


def write_idf(path, lines):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.writelines(lines)


# ------------------------------------------------------------------ running

def find_energyplus(executable=None):
    executable = executable or os.environ.get("ENERGYPLUS_EXE") or "energyplus"
    found = shutil.which(executable)
    if found is None:
        raise FileNotFoundError(
            f"EnergyPlus executable '{executable}' not found. Pass --energyplus or set ENERGYPLUS_EXE."
        )
    return found


def run_energyplus(executable, idf, weather, output_dir):
    """Run EnergyPlus (with ReadVarsESO, so that the .csv outputs are written)."""
    output_dir = Path(output_dir).resolve()
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)
    # ReadVarsESO writes temporary files in the current directory: run from the
    # output directory so that simultaneous simulations do not interfere.
    result = subprocess.run(
        [executable, "-w", str(Path(weather).resolve()), "-d", str(output_dir), "-r", str(Path(idf).resolve())],
        capture_output=True, text=True, cwd=output_dir,
    )
    if result.returncode != 0 or not (output_dir / "eplusout.csv").exists():
        err_file = output_dir / "eplusout.err"
        details = err_file.read_text(errors="replace")[-2000:] if err_file.exists() else result.stderr[-2000:]
        raise RuntimeError(f"EnergyPlus failed (return code {result.returncode}):\n{details}")


# ------------------------------------------------------------------ results

def _column(frame, prefix):
    matches = [c for c in frame.columns if c.strip().lower().startswith(prefix.lower())]
    if not matches:
        raise KeyError(f"no column starting with '{prefix}' in the EnergyPlus output")
    return matches[0]


def read_hourly_surface_temperature(output_dir, month, day, surface="TOP-1"):
    """The 24 hourly outside-face temperatures (K) of ``surface`` on one day."""
    frame = pd.read_csv(Path(output_dir) / "eplusout.csv")
    stamps = frame[_column(frame, "Date/Time")].astype(str).str.strip()
    rows = frame[stamps.str.startswith(f"{month:02d}/{day:02d}")].copy()
    rows["hour"] = stamps[rows.index].map(lambda s: int(s.split()[1].split(":")[0]))
    rows = rows.drop_duplicates("hour").sort_values("hour")
    temperatures = rows[_column(frame, f"{surface}:Surface Outside Face Temperature")].to_numpy(dtype=float)
    if len(temperatures) != 24:
        raise ValueError(f"expected 24 hourly temperatures for {month:02d}/{day:02d}, found {len(temperatures)}")
    return temperatures + 273.15


def read_cooling_electricity(output_dir, frequency="Hourly"):
    """Cooling electricity (J) from the meter file, one value per reporting period."""
    frame = pd.read_csv(Path(output_dir) / "eplusmtr.csv")
    return frame[_column(frame, f"Cooling:Electricity [J]({frequency})")].dropna().to_numpy(dtype=float)


def print_monthly(monthly_joules):
    print(f"\n{'month':<8}{'cooling electricity (kWh)':>28}")
    for name, joules in zip(MONTH_NAMES, monthly_joules):
        print(f"{name:<8}{joules / 3.6e6:28.1f}")
    print(f"{'total':<8}{np.sum(monthly_joules) / 3.6e6:28.1f}")
