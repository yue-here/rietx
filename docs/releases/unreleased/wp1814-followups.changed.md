- A free Z-matrix internal that moves no atom of its body is now refused at stage start in one
  more case (`RIGID_BODY_INERT_INTERNAL`): the length of a dummy that later lines use only as a
  direction, through an angle or a dihedral taken from the dummy's own reference. Its column is
  zero at every state. Such an internal used to run and come back with no esd and a
  `RIGID_BODY_UNSUPPORTED` warning after the fit. Hold it, as the message says.
