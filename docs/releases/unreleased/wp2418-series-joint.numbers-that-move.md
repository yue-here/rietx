- A series and a second joint fit now count a collapsed split pair as the fit before them did (WP-2418).
  Before, the pair lost half its scattering in the next pattern or the next `JointRefinement.fit`. On a
  simulated pattern refitted from its own answer, Rwp was 17.5 % for 0.46 % in the series, with a
  negative B, and 23.8 % for 0.09 % in the joint fit. Such a pattern's history has one more step, which
  sets the coordinates the warm start gave.
- In a series, an anisotropic atom that one fit moves onto or off a special position passes its tensor on
  component by component (WP-2418). Before, the next pattern read the values under the wrong names, U13
  into U12 on a mirror normal to b, and could lose its warm start for it.
