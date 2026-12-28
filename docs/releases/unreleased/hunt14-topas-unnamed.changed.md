- **A TOPAS `str` with no `phase_name` is read as a phase** (WP-1911). TOPAS runs such a file, and
  `topas.to_structure` refused it. The phase is named `phase N`, the file's N-th `str`, and
  `TOPAS_PHASE_UNNAMED` (info) says so. A magnetic one is still refused, since a magnetic part finds
  its nuclear phase by name.
