- `compare_freed` and `predict_then_verify` now read the t-ratio of a rigid body's freed turn, or of
  a torsion, from the orientation or the angle itself (WP-2418). Both are stored as zero after every
  stage, so the t-ratio read 0. On a simulated biphenyl pattern, a torsion freed at 27° that landed
  at 30° read t = 0.0 beside a ΔBIC of +635. It now reads 75.
