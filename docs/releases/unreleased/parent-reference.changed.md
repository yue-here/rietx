- **`mode_amplitudes` and `displacive_statement` read displacive mode amplitudes in the parent's stated cell by default** (`reference="parent"`; it was `"average"`).
  This is AMPLIMODES's reference structure, the parent the user states, at that parent's cell (Orobengoa et al. 2009, *J. Appl. Cryst.* **42**, 820, p. 822).
  Under it the amplitudes printed in the supplementary tables of Perez-Mato et al. (2010, *Acta Cryst.* A**66**, 558) are reproduced at their last digit (SrZrO₃, and LaMnO₃ at 300 K). The old default missed them by up to 0.013 Å.
  `reference="average"` keeps the old reading, the parent-symmetric part of the child's own cell, for a parent with no measured cell.
  The two differ by the Γ1 strain between that part and the stated parent cell. For a cubic parent every A_τ differs by the factor 1/(1 + ε), so a default call's A_τ rises by 1.1 % on SrZrO₃ and by 0.12 % on LaMnO₃ at 300 K.
  A parent typed at a round edge now rescales every A_τ, so the strain is printed per parent axis: `ModeDecomposition.reference_strain`, `reference_strain(phase)`, and at fit close `DistortionTotal.reference_strain` with its esds in `reference_strain_esd`.
  A fit still refines the amplitudes in the record's fixed `reference_cell` and never re-decomposes them against the refined cell.
  The parent's cell is read with its group's ties imposed, as its parameter table reads it, so a tied edge more than 1e-5 (relative) from its source is refused (`REFERENCE_CELL_NOT_PARENT_SYMMETRIC`).
  `displacive_statement(parent, candidate=...)` now accepts either reference, since a candidate's child sits at its parent's metric.
  `distortion_candidates` reads the stated parent cell the same way: ties within that tolerance are imposed, and a cell beyond it is refused before any candidate is built, with a message naming the edit to the cell. Its candidates on a parent stored a little off its ties (inside 1e-5) now state through `candidate=`; before, none did.
  This corrects the 1.10.0 note's "the parent's unstrained metric": under the 1.10.0 default it was the parent-symmetric part of the child's metric.
