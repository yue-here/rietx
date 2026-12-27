- A free Z-matrix internal that moves no atom of its body is now refused at stage start in one
  more case (`RIGID_BODY_INERT_INTERNAL`): an internal of a dummy that later lines use only as a
  direction, where it does not turn that direction. The usual one is the dummy's length, taken
  through an angle or a dihedral from the dummy's own reference; in a flat group it is also the
  length or angle of an in-plane dummy used only for dihedrals. Such an internal used to run and
  come back with no esd and a `RIGID_BODY_UNSUPPORTED` warning after the fit. Hold it, as the
  message says. An internal tied to a variable is judged through the variable, and the message
  then names the variable to hold. It is not refused where the variable also drives an atom or
  another parameter.
