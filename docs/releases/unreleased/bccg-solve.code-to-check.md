- **`rietx.optimize.bccg.solve` is removed**, with its result class `BCCGResult`. It was the bound-constrained conjugate
  gradient method of Coelho (2005). rietx stopped using it in 1.9.0, because it stepped the wrong way on large Pawley
  fits. `rietx.optimize.bccg.projected_cg(H, g, lo, hi)` solves the same bounded problem, where the bounds enclose zero.
  It returns the solution and which bound holds each variable. No fit changes.
