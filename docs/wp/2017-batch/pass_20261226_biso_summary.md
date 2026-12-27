# WP-2017, 2026-12-26: Biso started at half and twice its seed

Written by `pass_20261226_biso.py`; its docstring says what an arm is.  The move is
the largest of a row that is no background coefficient, in plain esd, against the
start at 0.5.

| Family | Start, A^2 | Move | Rwp | Evaluations | Against a measurement |
|---|---|---|---|---|---|
| lab6 | 0.5 | 0  | 0.08752 | 62 | a +24.9 ppm |
| lab6 | noise | 4.5e-07 phases.0.cell.a | 0.08752 | 62 | a +24.9 ppm |
| lab6 | 0.25 | 0.17 instrument.profile.x | 0.08752 | 66 | a +24.9 ppm |
| lab6 | 1.0 | 0.045 instrument.profile.x | 0.08752 | 60 | a +24.9 ppm |
| fap | 0.5 | 0  | 0.09250 | 33 |  |
| fap | noise | 2.1e-07 phases.0.cell.a | 0.09250 | 33 |  |
| fap | 0.25 | 0.12 instrument.geometry.axial_sl | 0.09250 | 34 |  |
| fap | 1.0 | 0.097 phases.0.lor_size | 0.09250 | 36 |  |
| cpd1a | 0.5 | 0  | 0.16716 | 136 | corundum +0.42, zincite -0.71, fluorite +0.30 wt % |
| cpd1a | noise | 4.1e-06 instrument.geometry.sample_displacement | 0.16716 | 136 | corundum +0.42, zincite -0.71, fluorite +0.30 wt % |
| cpd1a | 0.25 | 0.83 phases.2.lor_strain | 0.16721 | 122 | corundum +0.40, zincite -0.72, fluorite +0.32 wt % |
| cpd1a | 1.0 | 8.1 phases.2.lor_strain | 0.16700 | 148 | corundum +0.43, zincite -0.67, fluorite +0.25 wt % |
| nac | 0.5 | 0  | 0.09317 | 35 |  |
| nac | noise | 2.1e-06 phases.0.cell.a | 0.09317 | 35 |  |
| nac | 0.25 | 0.0085 phases.1.atoms.F.biso | 0.09317 | 36 |  |
| nac | 1.0 | 0.035 phases.1.atoms.F.biso | 0.09317 | 35 |  |
