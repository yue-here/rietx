- `JointRefinement.profile_interval` gives the refined range of one parameter of a joint fit,
  shared or a pattern's own, by refitting every pattern at pinned values (#1649). It is the
  single fit's verb: same arguments, result and refusals. The threshold is scaled as the joint
  esd is, on the χ² the fit minimised with its `weights`.
- `profile_interval` takes `cancel=`, a `CancelToken`, on both kinds of fit. A stopped search
  raises `RefinementCancelled` and leaves the fit as it was.
