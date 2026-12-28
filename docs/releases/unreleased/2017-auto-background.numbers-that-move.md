- **`rx.auto_background` puts a spline knot every 3° on every pattern, and adds no air-scatter term.** It used to choose
  8° on patterns with a flat background, and to add a 1/2θ term on patterns that rise towards low angle. Over 18
  patterns, 15 fits move: Biso by at most 1.7 esd, a weight fraction by at most 0.023 wt %. The SRM 660c cell stays
  4.156883 Å. The weighed CPD mixtures read an rms error of 2.245 wt %, against 2.239 before. On four patterns with a
  measured empty capillary, the 3° spacing ends nearer that measurement than 8° did. It is not tested on neutron data or
  on very broad peaks. To declare the term or a spacing yourself, set `background.air_scatter = rx.Parameter(value=1e-3,
  min=0.0)` or use `BackgroundPSpline.for_range(lo, hi, knot_step_deg=8)`. `kind="chebyshev"` is unchanged.
