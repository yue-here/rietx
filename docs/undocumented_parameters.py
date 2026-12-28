"""The arguments on the manual's API pages that have no Parameters entry yet.

Shrink-only (WP-2024): `tests/test_reference_pages.py` fails on an argument
missing from both its call's Parameters section and this set, on a line here
whose argument is documented or gone, and on a set whose size is not
`UNDOCUMENTED_CAP`.  Write the entry, delete the line and lower the cap in
the same commit, so the room is not spent on a new argument
(`CONTRIBUTING.md` § A Parameters section under each call).  WP-2025 emptied
the everyday pages' lines, and WP-2026 empties the technique pages'; a line reads
`<name as the page lists it>(<argument>)`, in the pages' reading order.
"""

#: The most lines the set may hold: its size when the gate landed.
UNDOCUMENTED_CAP = 65

UNDOCUMENTED_PARAMETERS = frozenset({
    "rx.solve_magnetic(refinement)",
    "rx.solve_magnetic(data)",
    "rx.solve_magnetic(phase)",
    "rx.solve_magnetic(sites)",
    "rx.solve_magnetic(species)",
    "rx.solve_magnetic(ion)",
    "rx.solve_magnetic(g)",
    "rx.solve_magnetic(k)",
    "rx.solve_magnetic(top_k)",
    "rx.solve_magnetic(d_min)",
    "rx.solve_magnetic(magnitude)",
    "rx.solve_magnetic(plan)",
    "rx.solve_magnetic(nuclear_group)",
    "rx.solve_magnetic(generator)",
    "rx.solve_magnetic(tie_width)",
    "rx.solve_magnetic(k_trials)",
    "rx.solve_magnetic(k_tie_width)",
    "rx.solve_magnetic(cif_dir)",
    "rx.solve_magnetic(tie_to_parent)",
    "rietx.crystallography.representation.distortion.mode_amplitudes(parent)",
    "rietx.crystallography.representation.distortion.mode_amplitudes(child)",
    "rietx.crystallography.representation.distortion.mode_amplitudes(transform)",
    "rietx.crystallography.representation.distortion.mode_amplitudes(reference)",
    "rietx.crystallography.representation.distortion.mode_amplitudes(tolerance)",
    "rietx.crystallography.representation.distortion.distortion_basis(parent)",
    "rietx.crystallography.representation.distortion.distortion_basis(child)",
    "rietx.crystallography.representation.distortion.distortion_basis(transform)",
    "rietx.crystallography.representation.distortion.distortion_basis(reference)",
    "rietx.crystallography.representation.distortion.displacive_statement(parent)",
    "rietx.crystallography.representation.distortion.displacive_statement(child)",
    "rietx.crystallography.representation.distortion.displacive_statement(transform)",
    "rietx.crystallography.representation.distortion.displacive_statement(seed)",
    "rietx.crystallography.representation.distortion.displacive_statement(reference)",
    "rietx.crystallography.representation.distortion.displacive_statement(tolerance)",
    "rietx.report.block_comparison(chi2_restricted)",
    "rietx.report.block_comparison(chi2_full)",
    "rietx.report.block_comparison(n_points)",
    "rietx.report.block_comparison(m)",
    "rietx.report.block_comparison(esd_inflation_restricted)",
    "rietx.report.block_comparison(esd_inflation_full)",
    "rietx.report.block_comparison(chi2_red_full)",
    "rietx.report.detectability_amplitude(lambdas)",
    "rietx.report.detectability_amplitude(exponents)",
    "rietx.report.detectability_amplitude(target)",
    "rietx.report.detectability_amplitude(probe)",
    "rietx.crystallography.magnetic.isotropy.distortion_candidates(parent)",
    "rietx.crystallography.magnetic.isotropy.distortion_candidates(k)",
    "rietx.crystallography.magnetic.isotropy.distortion_candidates(sites)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(parent)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(candidate)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(group)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(transform)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(k)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(bns_number)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(nuclear_group)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(magnetic_species)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(ion)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(g)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(magnitude)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(vary)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(name)",
    "rietx.crystallography.magnetic.supercell.magnetic_supercell(parent_cell)",
    "rx.help_key_for(path)",
    "rx.RefinementTree(header)",
    "rx.RefinementTree(path)",
})
