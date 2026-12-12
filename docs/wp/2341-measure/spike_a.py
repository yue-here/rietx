"""WP-2341 task A3: the three-valued refine setting, applied to a copy of the tree.

Run it on a copy, never on a checkout: ``git archive -o snap.tar HEAD``, extract, then
``python spike_a.py <copy>``, and run the fast selection there with
``PYTHONPATH=<copy>/src``. Each edit asserts its anchor, so a tree that has moved fails
loudly instead of half-applying.

What it builds: ``Parameter.vary`` defaults to ``None``; the schema's own defaults and
bare-float coercions write ``None``; the table keeps each row's setting beside its entry;
a row set ``False`` is held on every build the refinement makes, so no plan frees it; and
``fit()`` refuses a row set ``True`` that no stage of its plan frees (D1).

What it leaves out: the readers and loaders still write ``False`` for an unflagged value
(task A4 neutralises them); the helpers defaulting to ``True`` (``with_terms``,
``BackgroundPSpline``, ``StephensStrain.isotropic``) are unchanged; derived rows, plain
booleans, ``turn_off`` against a ``True`` row and the verbs
are untouched. So it measures what the field and ``fit()`` alone move.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def sub(rel, old, new, count=1):
    p = root / rel
    t = p.read_text(encoding="utf-8")
    n = t.count(old)
    assert n == count, (rel, old, n)
    p.write_text(t.replace(old, new), encoding="utf-8")


# 1. the schema: three values, default None
sub("src/rietx/schemas/common.py", "    vary: bool = False\n    min: float = -math.inf",
    "    vary: bool | None = None\n    min: float = -math.inf")
sub("src/rietx/schemas/common.py", "def positive(cls, value: float, *, vary: bool = False,",
    "def positive(cls, value: float, *, vary: bool | None = None,")
# schema-level defaults and bare-float coercions: left to the plan
sub("src/rietx/schemas/instrument.py",
    "return Parameter(value=float(v), vary=False,\n                         min=_WAVELENGTH_MIN_A",
    "return Parameter(value=float(v), vary=None,\n                         min=_WAVELENGTH_MIN_A")
sub("src/rietx/schemas/instrument.py", "return Parameter(value=float(v), vary=False, **defaults)",
    "return Parameter(value=float(v), vary=None, **defaults)")
sub("src/rietx/schemas/instrument.py", "[Parameter(value=0.0, vary=False) for _ in range(4)]",
    "[Parameter(value=0.0, vary=None) for _ in range(4)]")
sub("src/rietx/schemas/structure.py", "Parameter(value=1.0, vary=False, min=MARCH_R_MIN)",
    "Parameter(value=1.0, vary=None, min=MARCH_R_MIN)")
sub("src/rietx/schemas/structure.py", "Parameter(value=1.0, vary=False, min=0.0)",
    "Parameter(value=1.0, vary=None, min=0.0)")
for sig in ['def cubic(cls, a: float, *, vary: bool = False)',
            'def isotropic(cls, uiso: float, cell: "Cell", *, vary: bool = False)']:
    sub("src/rietx/schemas/structure.py", sig,
        sig.replace("vary: bool = False", "vary: bool | None = None"))
sub("src/rietx/schemas/structure.py", "def from_values(cls, u6, *, vary: bool = False)",
    "def from_values(cls, u6, *, vary: bool | None = None)")
sub("src/rietx/schemas/structure.py", "def from_values(cls, s15, *, vary: bool = False)",
    "def from_values(cls, s15, *, vary: bool | None = None)")

# 2. the table records each row's setting
sub("src/rietx/params/vector.py",
    "            path=path, value=p.value, vary=p.vary and not force_fixed and tie is None,",
    "            path=path, value=p.value, vary=bool(p.vary) and not force_fixed and tie is None,")
sub("src/rietx/params/vector.py",
    "        self._units[path] = p.unit if unit is None else unit\n",
    "        self._units[path] = p.unit if unit is None else unit\n"
    "        self.__dict__.setdefault('_spike_settings', {})[path] = p.vary\n")

# 3. a row set fixed is held on every build the refinement makes
sub("src/rietx/refine.py",
    "        if not self._user_holds:\n            return\n"
    "        marked = set(table.set_held(self._user_holds, True))",
    "        _fixed = [p for p, v in getattr(table, '_spike_settings', {}).items() if v is False]\n"
    "        if _fixed:\n            table.set_held(_fixed, True)\n"
    "        if not self._user_holds:\n            return\n"
    "        marked = set(table.set_held(self._user_holds, True))")

# 4. a row set to refine that no stage frees is refused before any work (D1)
sub("src/rietx/refine.py",
    "            table = self._prepare_table(restore=False)\n"
    "            # the phases before any stage moves an atom,",
    "            table = self._prepare_table(restore=False)\n"
    "            _want = [e.path for e in table.entries\n"
    "                     if getattr(table, '_spike_settings', {}).get(e.path) is True\n"
    "                     and e.tie is None and not e.locked and not e.held]\n"
    "            if _want:\n"
    "                _freed = set()\n"
    "                for _st in plan.run_stages():\n"
    "                    _freed.update(table.would_free(_st.turn_on))\n"
    "                _missing = [p for p in _want if p not in _freed]\n"
    "                if _missing:\n"
    "                    raise ValueError('SPIKE-2341: set to refine but no stage of the plan '\n"
    "                                     f'frees: {_missing[:5]}')\n"
    "            # the phases before any stage moves an atom,")
print("spike A applied")
