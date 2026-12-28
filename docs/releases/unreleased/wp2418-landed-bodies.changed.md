- A fit that lands a disordered rigid body on a symmetry element returns its result, and the calls after it go on from there (WP-2418).
  With one atom on a mirror and the body's origin off it, `fit` raised `RIGID_BODY_NOT_INVARIANT` after it had converged.
  With the origin on the mirror, the next call dropped the body's tilt and its shift off the mirror.
  In a simulated series whose body then moved 0.002 in y and tilted, the next pattern stopped at Rwp 0.071 for 0.038.
  A body stated on the element is read as before.
