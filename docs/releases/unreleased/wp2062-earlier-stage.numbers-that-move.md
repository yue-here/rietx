- A Le Bail or Pawley `run_stage` no longer counts a scale, an atom row or a texture coefficient that an
  earlier Rietveld stage left free (WP-2062). Those modes cannot refine such a row, so it never moved and had no
  esd. χ²_red and every esd fall slightly: by 0.05 to 0.15 % and 0.02 to 0.07 % on SRM 660c, fluorapatite and
  11-BM NAC. No refined value moves. The rows leave `result.parameters`, and a later Rietveld stage refines them
  again, as before. `fit()` never counted them.
