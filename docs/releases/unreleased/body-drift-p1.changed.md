- A phase holding one rigid body in a polar space group (P 1, P 2₁, Cc, …)
  refines. The shift of its only body changes no intensity, but the solver
  read that column's rounding noise as a gradient, moved the body up to 10¹¹
  cells and stopped with `RIGID_BODY_TEMPLATE_DRIFT at commit`. The column is
  now an exact zero, so the default solver leaves the origin where you put it,
  and `RIGID_BODY_UNSUPPORTED` names it. The same holds for a named variable
  that shifts every atom of a phase together: such a fit read converged with
  coordinates near 10¹¹ and no warning.
