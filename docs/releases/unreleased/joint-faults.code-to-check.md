- `plot`, `plot_for_vlm`, `write_html`, `write_refinement_cif`, `build_report` and the other readers
  of one pattern's curves refuse a joint result of several patterns. They drew or wrote pattern 0's
  curve under the pooled Rwp. Pass `result.for_pattern(h)`, once per pattern. `rietx html` takes
  `--pattern N` for a joint file.
