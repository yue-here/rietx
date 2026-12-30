"""The joint ``.pcr`` of ``test_projects_fullprof_npatt`` with ``Npr = 7``.

FullProf's Thompson-Cox-Hastings pseudo-Voigt is the one peak shape
``fullprof.to_instrument`` reads. It writes two more values, ``S_L`` and
``D_L``, on the Pref/Asy line, so the fixture's six become eight.
"""

import re

from tests.test_projects_fullprof_npatt import (
    _CU_SITES,
    _P1,
    _P2,
    _PBSO4_SITES,
    _joint,
    _twin,
    _write,
)

#: U V W X Y GauSiz LorSiz Size-Model, one row per pattern: the columns
#: FullProf writes, with every one of the first six non-zero.
SHAPES = {1: "0.20000 -0.50000 0.40000 0.11000 0.07000 0.03000 0.00000 0",
          2: "0.02000 -0.02000 0.00800 0.04000 0.01500 0.00200 0.00000 0"}
#: Pref1 Pref2 Asy1 Asy2 Asy3 Asy4 S_L D_L
ASYM = "0.00000 0.00000 0.00000 0.00000 0.00000 0.00000 0.00000 0.00000"


def npr7(text: str, *, shapes=None, asym=None) -> str:
    """``text`` with every ``Npr`` 5 made 7 and each profile block's width and
    Pref/Asy lines replaced. ``shapes`` and ``asym`` plant one block's line,
    keyed ``(pattern, phase name)``."""
    text = re.sub(r"^([01]) 5 (.*)$", r"\1 7 \2", text, flags=re.M)
    text = re.sub(r"(0\.0 [0-9]+) 5 ([01])$", r"\1 7 \2", text, flags=re.M)

    def block(m):
        key = int(m["pattern"]), m["name"]
        width = (shapes or {}).get(key, SHAPES[key[0]])
        pref = (asym or {}).get(key, ASYM)
        return (f"{m['head']}{width}\n{m['mid']}! Pref1 Pref2 Asy1 Asy2 Asy3 "
                f"Asy4 S_L D_L\n{pref}\n{' 0.00' * 8}\n")

    text, n = re.subn(
        r"(?P<head>! Profile Parameters for Pattern # (?P<pattern>\d) Phase "
        r"(?P<name>\w+)\n.*\n.*\n.*\n! U V W.*\n).*\n(?P<mid>(?:.*\n){4})"
        r"! Pref1.*\n.*\n.*\n", block, text)
    assert n, "no profile block found"
    return text


def joint_file(tmp_path, *, shapes=None, asym=None, name="joint.pcr",
               edit=None, **kw):
    text = npr7(_joint(**kw), shapes=shapes, asym=asym)
    return _write(tmp_path, name, edit(text) if edit else text)


def twin_files(tmp_path, *, shapes=None, asym=None):
    """The single-pattern file each pattern of :func:`joint_file` would be."""
    one = _twin(_P1, [("PbSO4", _PBSO4_SITES, _P1["pbso4"], "6.79")])
    two = _twin(_P2, [("PbSO4", _PBSO4_SITES, _P2["pbso4"], "5.46"),
                      ("Cu", _CU_SITES, _P2["cu"], "3.10")])
    return [_write(tmp_path, name, npr7(text, shapes=shapes, asym=asym))
            for name, text in (("one.pcr", one), ("two.pcr", two))]
