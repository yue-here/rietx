# Rigid bodies along a series

This page says how a series reports the orientation and the torsion angles of a rigid body on each pattern, and how a forward and a backward chain are compared.
It belongs with [Sequential refinement](series.md), which gives the calls and the `SeriesResult` these records are on.

## The orientation on each pattern

A commit folds a rigid body's turn into its orientation, so its `rotation` rows, like a torsion's `twist`, read 0 on every pattern, with an esd.
Read the orientation from `SeriesEntry.bodies`, which holds one `BodyOrientation` per rigid body.
`SeriesEntry.body` takes a dot-path, a name no other body has, or nothing if there is one body.

| Member | Holds |
|---|---|
| `BodyOrientation.quaternion` | the orientation (w, x, y, z), its sign kept continuous with the previous accepted pattern's; where `turn` is `None`, the pose the fit was given, not a measurement |
| `BodyOrientation.reference` | the lowest index of an accepted pattern of that chain that measured the orientation; the turn is 0 there |
| `BodyOrientation.turn` | the smallest angle from the reference's orientation, in degrees and unsigned; between the lines of a linear body; `None` where the fit measured no orientation (phase absent, rotation never refined, as in Pawley) |
| `BodyOrientation.turn_esd` | its esd, from both patterns' covariances; `None` on the reference, and where the last stage of this pattern or of the reference held the rotation or could not measure it |
| `BodyOrientation.covariance` | the 3 × 3 covariance (rad²) of a left-applied turn, last stage only |
| `BodyOrientation.torsions` | one `TorsionAngle` per declared torsion: `TorsionAngle.name`, `TorsionAngle.angle` in degrees, kept continuous across ±180°, and its esd `TorsionAngle.stderr` |
| `BodyOrientation.path`, `BodyOrientation.name` | which body |

The angle between any two patterns is twice the angle whose cosine is |q₁·q₂|, not the difference of their turns, whose axes may differ (a linear body's spin about its line, which moves no atom, counts in it); q and −q are one orientation, so never compare by component.
A series started from a `Refinement` starts each body where that fit left it, with its ties and settings; the turn is still measured from the series' own reference pattern.
A jump of 180°, 120°, 90° or 60° in a symmetric body may be the same body relabelled.
A series follows a rigid body, and a torsion of one, by its name: a `prepare` hook may add, remove or reorder them, and each keeps its own pose, ties, restraints and curves.
Change a body list on a copy, with `Refinement.edit`: a tie or a restraint does not follow a list reordered in `ref.structure` itself.
A path numbers the bodies as the declared structure does, then each new name in the order met; `SeriesEntry.pattern_paths` gives the path in that pattern's own fitted structure.
A body the hook renames gets a path of its own and keeps its pose; another body put in its place starts at the pose the hook gives it, and a tie or a restraint on the one it replaced stops the series.
`SeriesResult.body_trajectory` is the turn against `x`, with no point for a body no fit measured, and `plot_trajectory` takes its path, the body's with `.turn` added; `SeriesResult.body_names` lists the bodies.

## The two chains compared

Under `direction="both"`, `SeriesResult.direction_gaps` holds a rigid body's rows beside the parameters' ([Forward and backward chains](series.md#forward-and-backward-chains)).
A rigid body gets a row where both chains measured its orientation, its path ending `.orientation`.
Its `gap` is the smallest angle in degrees between the two orientations over the body's proper point group, and `DirectionGap.element` is the element that gave it, a body-frame quaternion, `(1, 0, 0, 0)` for the identity.
Its `gap_esd` is that gap in esds.
Its `forward` and `backward` are each chain's `turn` from its own reference, so their difference is not the gap.
Where the element relabels atoms, their rows are compared relabelled, and `DirectionGap.backward_path` names the backward chain's atom.
Atoms whose occupancies or displacements differ are swapped only where both chains refined those in the last stage, and the atom rows then hold the difference.
A large gap at equal Rwp is one arrangement relabelled ([limits](../theory/esds.md#a-rigid-bodys-turn-along-a-series)) or two the data cannot tell apart: compare the atom positions, like atom to like, before calling a chain wrong.
A torsion's row ends `.torsions.t.angle`, compared modulo 360°.
