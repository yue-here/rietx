(guide-limit)=
# How to set limits on a parameter

Set `Parameter.min` and `Parameter.max` on the parameter before the fit, as in `structure.phases[0].cell.a.max = 4.1580`, and the fit keeps the value between them.

Use a limit for a fact the pattern does not hold, such as a lattice parameter that a substitution can only shrink.
Every parameter of a structure or an instrument takes one, in the parameter's own unit.
A limit does nothing until the fit reaches it.
The results call a limit a bound, as in `at_bound`.
To fix a value, see [How to keep a parameter fixed whatever the plan frees](hold.md).
To pull a value towards a target, see [How to restrain a bond length or an angle](restrain.md).
To limit a quantity computed from several parameters, such as a cell volume, see [Put a limit on a quantity](restrain.md#put-a-limit-on-a-quantity).

## Set the limit

This fits a synthetic LaB6 pattern whose true lattice parameter a is 4.1566 Å, with a kept at or below 4.1580 Å:

```{literalinclude} ../../../examples/guides/limit.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/limit.py -->
```text
phases.0.cell.a  4.1565938(44)  vary
phases.0.cell.b  4.1565938(44)  tied
phases.0.cell.c  4.1565938(44)  tied
```

The limit is set on `a` alone.
In a cubic cell the space group ties `b` and `c` to `a`, so they stay under it too.

The starting value must lie inside the limits, or the assignment raises `ValidationError`.
Move the start first, with `rx.Cell.cubic(4.1550)` here.
A new cell comes without limits, so set them after it.
Changing `cell.a.value` alone leaves `b` and `c` at the old value, and the fit refuses that cell.

## See whether the limit acted

With the limit at 4.1560 Å, below the true value, the fit stops on it:

```{literalinclude} ../../../examples/guides/limit.py
:language: python
:start-after: "# guide: tight start"
:end-before: "# guide: tight end"
```

<!-- output of examples/guides/limit.py -->
```text
4.156 True
['phases.0.cell.a'] phases.0.cell.a stopped on an upper limit of 4.156, and the fit would take it higher.
```

`RefinedParameter.at_bound` is `True` when the data still push the value past the limit, and the fit then reports [`BOUND_HIT`](../reference/diagnostics-refinement.md#bound_hit).
The value is your limit, so do not quote it as a measurement.
On the first fit `at_bound` is `False`, and the answer is the one the fit gives with no limit.

## Compare with the fit without the limit

A limit the data push against can raise Rwp and move other parameters.
Fit again without it and compare:

```{literalinclude} ../../../examples/guides/limit.py
:language: python
:start-after: "# guide: compare start"
:end-before: "# guide: compare end"
```

<!-- output of examples/guides/limit.py -->
```text
no limit: a = 4.15659 Å, zero shift = 0.0080°, Rwp = 4.1 %
4.1580 Å: a = 4.15659 Å, zero shift = 0.0080°, Rwp = 4.1 %
4.1560 Å: a = 4.15600 Å, zero shift = 0.0062°, Rwp = 10.7 %
```

At 4.1560 Å, Rwp is more than twice as high, so the data disagree with the limit.
The zero shift has moved from its true 0.0080° to make up part of the difference.
Check where the limit came from, then the wavelength and the zero shift, before you keep either fit.
A small rise in Rwp does not show that the limit is right.

(guide-limit-series)=
## Limit a parameter in a series

A series takes the limit from the structure you give it and keeps it in every pattern.
These four patterns run from 300 K to 600 K, and the true a passes 4.1615 Å in the last:

```{literalinclude} ../../../examples/guides/limit.py
:language: python
:start-after: "# guide: series start"
:end-before: "# guide: series end"
```

<!-- output of examples/guides/limit.py -->
```text
300 4.15659 []
400 4.15867 []
500 4.16076 []
600 4.16150 [['phases.0.cell.a']]
```

(guide-limit-equation)=
## Limit a parameter that an equation sets

A tie or a formula can set the parameter in one fit ([How to tie parameters together](tie.md)).
In a joint fit, an equation can set it in every pattern ([Parametric refinement](../reference/parametric.md)).
Whether the parameter's own limit holds depends on two things:

- The equation must be linear in the numbers it refines, as `a_600 + slope*(T - 600)` is. Every tie to a sum of parameters is linear, and so is every `basis` except some `"expression"` formulas. The default solver then holds the limit in every pattern, and `solver="trf"` does not.
- The equation must start inside the limit. If you give each pattern of a joint fit its own starting cell, the line fitted through those cells can begin past the limit, and then nothing holds it.

A fit that ends past the limit still finishes, and warns with [`PARAMETRIC_OUT_OF_RANGE`](../reference/diagnostics-series.md#parametric_out_of_range).
Its result gives the equation's value.
The fitted structure, and a CIF written from it, hold the limit instead, with no esd.

Some values are placed by the model itself.
A rigid body places its atoms, a parent cell places its child's cell, and distortion modes place the coordinates they move.
Set the limit on the body's origin, on `parent_cell.cell` or on the amplitudes, and the fit holds it.
A limit set on the placed value may be passed.
The fit then finishes with the same warning, and the fitted structure keeps the fitted value and loses the limit.

For a formula that is not linear, make the limited value one of its variables, and set the limit on that variable.
Here a constant expansion coefficient `alpha` gives an exponential in temperature, written around a at 600 K, the hottest pattern.
`alpha` has a `min` of 0, so no other pattern can have a larger a:

```{literalinclude} ../../../examples/guides/limit.py
:language: python
:start-after: "# guide: formula start"
:end-before: "# guide: formula end"
```

<!-- output of examples/guides/limit.py -->
```text
4.1615 True
4.1615
```

The first line is the variable with its `at_bound`, and the second is the largest a of the four patterns.
`BOUND_HIT` names the variable, `vars.a_600`.

The full script is `examples/guides/limit.py`.

## See also

- [How to quote a parameter that ended on its bound](interval.md) gives a one-sided interval for a value on its limit.
- [How to tie parameters together](tie.md) explains which limits a tied parameter passes to its source.
- [`Parameter`](../reference/data.md) lists the fields of a parameter.
