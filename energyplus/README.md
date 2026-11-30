# EnergyPlus input files

Both files are derived from the example file `5ZoneAirCooled.idf` distributed
with EnergyPlus 24.2: a single-storey building with five conditioned zones
(four perimeter zones and a core zone), a return plenum and an air-cooled
chiller. The roof construction is a single layer of the material `F08`, with a
thickness of 0.8 mm.

| File | Use |
| --- | --- |
| `5ZoneAirCooled_spectral.idf` | Template of the coupled simulation. The thermal absorptance of `F08` is 10⁻⁶ and the schedule `RC_qDelta_Sched` applies the spectral long-wave flux (W/m², negative = heat loss) to the outside face of the roof surface `TOP-1` through `SurfaceProperty:HeatBalanceSourceTerm`. The solar absorptance of `F08` is 0.89. The schedule values and the run period are overwritten by `src/coupled_energyplus.py`. |
| `5ZoneAirCooled_constant.idf` | Constant-emissivity model. The thermal and solar absorptance of `F08` are overwritten by `src/constant_emissivity.py` with the broadband values of the material. |

EnergyPlus and its example files are distributed under the EnergyPlus license:
https://energyplus.net/licensing
