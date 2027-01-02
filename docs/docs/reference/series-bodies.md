# Rigid bodies along a series

This page says how a series reports the orientation and the torsion angles of a rigid body on each pattern, and how a forward and a backward chain are compared.
It belongs with [Sequential refinement](series.md), which gives the calls and the `SeriesResult` these records are on.

## The orientation on each pattern

A commit folds a rigid body's turn into its orientation, so its `rotation` rows, like a torsion's `twist`, read 0 on every pattern, with an esd.
Read the orientation from `SeriesEntry.bodies`, which holds one `BodyOrientation` per rigid body.
`SeriesEntry.body` takes a dot-path, a name no other body has, or nothing if there is one body.

| Member | Holds |
|---|---|
| `BodyOrientation.quaternion` | the orientation (w, x, y, z), its sign kept continuous with the previous accepted pattern's; where `turn` is `None`, not a measurement of this pattern |
| `BodyOrientation.reference` | the lowest index of an accepted pattern of that chain that measured the orientation; the turn is 0 there |
| `BodyOrientation.turn` | the smallest angle from the reference's orientation, in degrees and unsigned; between the lines of a linear body; `None` where the fit measured no orientation (phase absent, rotation never refined, as in Pawley) |
| `BodyOrientation.turn_esd` | its esd, from both patterns' covariances; `None` on the reference, and where the last stage of this pattern or of the reference held the rotation or could not measure it |
| `BodyOrientation.covariance` | the 3 × 3 covariance (rad²) of a left-applied turn, last stage only |
| `BodyOrientation.torsions` | one `TorsionAngle` per declared torsion: `TorsionAngle.name`, `TorsionAngle.angle` in degrees, kept continuous across ±180°, and its esd `TorsionAngle.stderr` |
| `BodyOrientation.path`, `BodyOrientation.name` | which body |

The angle between any two patterns is twice the angle whose cosine is |q₁·q₂|, not the difference of their turns, whose axes may differ (a linear body's spin about its line, which moves no atom, counts in it); q and −q are one orientation, so never compare by component.
A series started from a `Refinement` starts each body where that fit left it, with its ties and settings; the turn is still measured from the series' own reference pattern.
A jump of 180°, 120°, 90° or 60° in a symmetric body may be the same body relabelled.
A series follows a rigid body, and a torsion of one, when a `prepare` hook changes the lists.
A declared body that the hook moves or renames starts at its last fitted pose, and a body the hook adds starts at the pose the hook gives it.
A tie or a restraint stays on the body it was declared for.
A body is the same one if its name is the same or if only its name changed, so a different body under the same name takes over what named the old one.
A different body under a new name stops the series where a restraint, or a tie of the `Refinement` the series started from, names the old one.
Where a hook swaps the names of two bodies, the poses and those ties stay with the bodies, and restraints and curves go with the names.
Reorder bodies in a `prepare` hook or on a copy given to `Refinement.edit`: bodies reordered in `ref.structure` itself, or in a `constrain` hook, leave a tie or a restraint on the place, now another body's, with no message.
So does one change that swaps the names of two phases and also reorders or removes the bodies of one, for a restraint: make the two changes one after the other.
A path in the results numbers the bodies as the declared structure does, then each new name in the order met; `SeriesEntry.pattern_paths` gives the path in that pattern's own fitted structure, which is the one a hook or a plan uses, where the two differ.
A body the hook renames gets a path and a trajectory of its own, whose turn starts again at 0.
`SeriesResult.body_trajectory` is the turn against `x`, with no point for a body no fit measured, and `plot_trajectory` takes its path, the body's with `.turn` added; `SeriesResult.body_names` lists the bodies' paths.

## The two chains compared

Under `direction="both"`, `SeriesResult.direction_gaps` holds a rigid body's rows beside the parameters' ([Forward and backward chains](series.md#forward-and-backward-chains)).
A rigid body gets a row where both chains measured its orientation, its path ending `.orientation`.
Its `gap` is the smallest angle in degrees between the two orientations over the body's proper point group, and `DirectionGap.element` is the element that gave it, a body-frame quaternion, `(1, 0, 0, 0)` for the identity.
Its `gap_esd` is that gap in esds.
Its `forward` and `backward` are each chain's `turn` from its own reference, so their difference is not the gap; 0 stands for a chain with no turn.
Where the element relabels atoms, their rows are compared relabelled, and `DirectionGap.backward_path` names the backward chain's atom.
Atoms whose occupancies or displacements differ are swapped only where both chains refined those in the last stage, and the atom rows then hold the difference.
A large gap at equal Rwp is one arrangement relabelled ([limits](../theory/esds.md#a-rigid-bodys-turn-along-a-series)) or two the data cannot tell apart: compare the atom positions, like atom to like, before calling a chain wrong.
A torsion's row ends `.torsions.t.angle`, compared modulo 360°.
