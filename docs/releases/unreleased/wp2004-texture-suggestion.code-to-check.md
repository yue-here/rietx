- **The fit report no longer suggests refining preferred orientation** (WP-2004). `refine_preferred_orientation` leaves
  `ActionKind`, and `rietx.report.texture_actions` is removed. A report whose Layer 1 abstains now suggests nothing, and a
  `StageReport` no longer mentions texture. `report.texture` still says for each phase whether the peak heights look
  textured (`detected`), and ranks the axes. To correct for it, declare `Phase.preferred_orientation` with an axis and
  refine its r ([How to correct for preferred orientation](https://rietx.org/docs/guides/preferred_orientation.html)). A
  stored report that holds the suggestion opens without it.
