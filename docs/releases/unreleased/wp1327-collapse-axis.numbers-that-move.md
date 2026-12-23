- **A moment direction that goes flat while a stage puts a cell back is turned about
  the right axis** (WP-1327, #1908's follow-up). When a stage's answer finds a moment
  whose flat direction is a combination of its two angles (a rhombohedral cell's
  [111], #599), and the same answer also puts the phase's cell back where the stage
  found it, the moment is turned onto its flat meridian before the azimuth is held.
  The axis was found in the frame built at the answer's cell, and the turn read it in
  the frame rebuilt at the start cell, so on a supercell whose lengths follow the
  parent's angle the turn missed the flat-direction floor and was refused:
  `StageResult.moment_turned` left the site out and the azimuth was held off the
  meridian. The axis now crosses the restore as a lattice direction. Only a fit that
  meets both conditions in one stage moves; every other fit is bit for bit unchanged.
