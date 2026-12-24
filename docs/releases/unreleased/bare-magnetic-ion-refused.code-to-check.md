- **A bare element label on a moment is refused** (reverses 1.14.0's #1806 reading). A
  magnetic form factor depends on the oxidation state, and `"Fe"` leaves it open, so no
  ion is assumed any more. `Moment(ion="Fe")` is refused when the phase is built, a
  magCIF site typed `Fe` (MAGNDATA's usual spelling) is refused at
  `Structure.from_cif` unless `moment_ions=` states its ion, a TOPAS site written
  `occ Fe` with a moment is refused at the build, and `solve_magnetic` refuses every
  selected site whose species is a bare element of that kind until `ion=` states it.
  `solve_magnetic(ion="Mn3+")` with no `sites=` or `species=` is refused where the
  species of a site it takes states another ion: the string was dropped in silence, and
  the moment came from the species' ion. Name the site, or pass a mapping,
  `ion={"Mn1": "Mn3+"}`.
  Each refusal of a bare label lists the ions the table carries for the element, with
  their share of one ICSD census (Ding, Kumagai, Oba & Burton 2020, SI Table 1; no share for a
  5d element), and the neutral spelling `"Fe0"`. State the ion: `moment_ions={"Mn1": "Mn3+"}`,
  `ion={"Fe1": "Fe2+"}`, `occ Mn+3`. A project or history saved by 1.14.0 with a bare moment ion still opens, with one
  `HISTORY_MOMENT_ION_UNSTATED` per site; its saved fits stay readable and no ion is picked for it. The
  next fit and every other `Refinement.edit` refuse until `Atom.moment.ion` states the ion, set on a copy of
  the structure and applied with `Refinement.edit(structure=copy)`. A structure saved on its own with
  `model_dump_json` is not covered: `Structure.model_validate_json` refuses a bare moment ion in it. In the GUI, a magCIF whose refusal
  names a site can state the ion in the file: in a `_rietx_atom_site_moment` loop (ion, and g for a 4f/5f
  ion), or, for a charged ion, as that site's `_atom_site_type_symbol` (`Cr3+`).
  `MAGNETIC_ION_ASSUMED` is retired, and the magCIF reader no longer assumes a Landé g
  (`LANDE_G_ASSUMED` now comes only from `solve_magnetic`, for a site whose species
  states a 4f/5f ion). A bare species keeps the neutral atom's X-ray scattering factor
  (`MAGNETIC_SITE_CHARGE_NOT_STATED`, unchanged).
