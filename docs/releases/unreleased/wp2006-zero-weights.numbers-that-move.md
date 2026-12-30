- **A powder CIF's zero weights leave their points out of the fit, whichever column gives σ**
  (WP-2006). The pdCIF dictionary defines a `_pd_proc_ls_weight` of 0 as "a data point not
  used for refinement". rietx obeyed it only where that column also gave σ. A missing
  weight elsewhere in the column, or an uncertainty on the intensities, lost the marks with
  no message, and the fit took in the authors' excluded regions. Of 404 powder deposits
  from the COD, 107 hold such a column. On one neutron pattern (COD 4000617) Rwp goes from
  0.084 to 0.039, against 0.040 published. A refinement CIF that rietx wrote with a stated σ
  and an excluded region now reads back with that region. A saved project keeps its points.
  `PATTERN_ZERO_WEIGHT_EXCLUDED` gives the count and how to fit the points again.
