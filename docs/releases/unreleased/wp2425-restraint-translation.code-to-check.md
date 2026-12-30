- A `BondRestraint`, `TetherRestraint`, `AntiBumpRestraint` or `AngleRestraint` with a
  `translation` and no `op_index` is refused. It dropped the translation without a word and
  restrained the nearest image. Add `op_index=0` to mean the atom as it is stored, moved by that
  translation. A history that holds one still opens, `HISTORY_RESTRAINT_IMAGE_UNSTATED` names it, and
  its next fit is refused until you put it right.
