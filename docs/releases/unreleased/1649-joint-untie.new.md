- `JointRefinement.untie` releases a tie made with `expression=`, and
  `JointRefinement.remove_variable` deletes a variable from every pattern (#1649). Both
  behave as `Refinement`'s do. Until now each refused, and the joint fit had to be built
  again.
