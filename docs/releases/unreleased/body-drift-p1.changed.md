- A phase holding one rigid body in a polar space group (P 1, P 2₁, Cc, …)
  refines with the default solver. The shift of its only body changes no
  intensity, but the solver read that column's rounding noise as a gradient,
  moved the body up to 10¹¹ cells and stopped with
  `RIGID_BODY_TEMPLATE_DRIFT at commit`. The column is now an exact zero, so
  the origin stays where you put it and `RIGID_BODY_UNSUPPORTED` names it. The
  same holds for a named variable that shifts every atom of a phase together,
  and for a Z-matrix distance from a leading dummy that does: such a fit could
  read converged with coordinates near 10¹¹. It now keeps the value you gave it
  and reports no esd for it. Bond, angle, torsion, planarity, tether and
  anti-bump restraints on the shifted atoms do not move it either; a target on
  a coordinate does. No diagnostic names the variable yet. The distance
  can still be missed in a body of about 20 atoms or more where two 90° angles
  put the dummy and two atoms on one straight line; hold it there.
