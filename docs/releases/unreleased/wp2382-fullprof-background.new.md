- **A FullProf `.pcr`'s background points reach the instrument** (WP-2382).
  `rietx.io.projects.fullprof.to_instrument` and `to_joint_refinement` read them as a manual background with
  straight lines between the points. A plan refines the heights. Until now the points were dropped
  and nothing said so. A background the file gives as a polynomial, a cosine series or a Chebyshev
  series is not read, and a warning says that the instrument you passed kept its own. The same
  warning names points that stop short of the range the file fits.
  Give `two_theta_limits` where your pattern runs past the points.
- **A joint refinement takes a manual background** (WP-2382), one set of points per pattern. Until
  now it refused one.
