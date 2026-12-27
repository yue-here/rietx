"""The fluorapatite refinement behind the Switching tab's three pages (WP-1984).

`docs/docs/switching/topas.md`, `gsas2.md` and `fullprof.md` show lines from
the files this script writes and numbers from the objects it reads back, and
none of them is typed from memory.  Every figure a page quotes is asserted
here, so a change that moves one fails `tests/test_examples.py` and the page
is corrected in the same change.  A page prints a long number cut to six
significant figures (`cut`).  The assertion compares each number within
`REL_TOL`, because a fitted value moves in its fifth figure between the
compiled and numpy paths: `th2_offset` by 2.9e-5 relative, measured
2026-10-17 with `RIETX_COMPILED=0`.

Data: the GSAS-II `LabData` tutorial fluorapatite and GSAS's converged fit of
it, `FAP.EXP`, both shipped in `rietx.examples`.  Everything it writes goes
to a temporary directory.
"""

import math
import re
import tempfile
from pathlib import Path

import rietx as rx
from rietx.examples import examples_dir
from rietx.io.projects.topas_ties import TopasConstraints, apply_ties

OXYGENS = ["phases.0.atoms.O5.biso", "phases.0.atoms.O6.biso", "phases.0.atoms.O7.biso"]
LIMITS = (15, 130)

# The lines each page quotes, as the page prints them.
# Every fitted number here moved with WP-2317 R6 (2026-11-28; the last stage stops on the
# shift test): beq 0.382804 -> 0.382098, U -1.57916 -> -1.59458 centidegrees².
# The TOPAS lines moved again when the preset freed the displacement (WP-2369,
# 2026-12-25): beq 0.382683, and the displacement is a named parameter.
TOPAS_SITES = [
    "site O5 x O5_x 0.324669 y O5_y 0.484848 z ! 0.25 occ O ! 1.0 beq O5_biso 0.382683",
    "site O6 x O6_x 0.591017 y O6_y 0.468992 z ! 0.25 occ O ! 1.0 beq O5_biso 0.382683",
    "site O7 x O7_x 0.33985 y O7_y 0.25771 z O7_z 0.0704388 occ O ! 1.0 beq O5_biso 0.382683",
]
TOPAS_EXCERPT = [
    "prm geom_sample_displacement 0.0632315",
    'xdd "refined.xye" xye_format',
    "  weighting = 1 / SigmaYobs^2;",
    "  bkg @ 154.768 -172.223 123.709 -71.999 35.2485 -15.3093",
    "  th2_offset ! 0",
    "  th2_offset = -2*Rad*(geom_sample_displacement)*Cos(Th)/217.5;",
    "str",
    "  scale p0_scale 0.000470091 min 0",
    "  a p0_cell_a 9.37331",
    "  b p0_cell_a 9.37331",
]
INSTPRM = [
    "Type:PXC", "Lam1:1.54059", "Lam2:1.54443", "Zero:-0.0365507", "I(L2)/I(L1):0.5",
    "Polariz.:0.5", "U:-1.59458", "V:2.96895", "W:2.27659", "X:2.75011", "Y:3.98437",
]
# fullprof.md prints these runs with `...` between them; each run is
# consecutive in the file, so an atom's codeword line is the one under it.
PCR = [
    ["Ca1 CA 0.333333 0.666667 0.001913 0.479979 0.333333",
     "0.0 0.0 0.0 11.0 0.0"],
    ["O7 O 0.33951 0.258126 0.070641 0.530037 1.0",
     "0.0 0.0 21.0 0.0 0.0",
     "1.0 0.0 0.0 0.0 0.0 0.0 0",
     "31.0 0.0 0.0 0.0 0.0 0.0"],
    ["9.3717 9.3717 6.8859 90.0 90.0 120.0",
     "41.0 41.0 51.0 0.0 0.0 0.0"],
]

NUMBER = re.compile(r"-?\d+\.\d+")
REL_TOL = 1e-3      # 34x the measured path-to-path spread (module docstring)


#: The two rows an anode's name fixes, on an otherwise undecided model.
TUBE = ["instrument.source.lines.0.wavelength", "instrument.source.lines.1.wavelength"]


def cut(text: str) -> str:
    """`text` with every number past six significant figures cut to six."""
    def one(match: re.Match) -> str:
        number = match.group()
        digits = number.lstrip("-").replace(".", "").lstrip("0")
        return number if len(digits) <= 6 else f"{float(number):.6g}"
    return NUMBER.sub(one, text)


def lines_of(path: Path) -> list[str]:
    return [cut(line) for line in path.read_text(encoding="utf-8").splitlines()]


def same(quoted: str, line: str) -> bool:
    """Whether a file line reads as the page quotes it: the text equal, and
    each number within `REL_TOL`."""
    if NUMBER.sub("#", quoted) != NUMBER.sub("#", line):
        return False
    return all(math.isclose(float(q), float(f), rel_tol=REL_TOL)
               for q, f in zip(NUMBER.findall(quoted), NUMBER.findall(line)))


def in_order(runs: list[list[str]], lines: list[str]) -> bool:
    """Whether every quoted run is in the file, in the order quoted, with the
    lines of one run consecutive."""
    start = 0
    for run in runs:
        found = next((i for i in range(start, len(lines) - len(run) + 1)
                      if all(map(same, run, lines[i:i + len(run)]))), None)
        if found is None:
            return False
        start = found + len(run)
    return True


def each(quoted: list[str]) -> list[list[str]]:
    """Quoted lines that may sit anywhere after the one before."""
    return [[line] for line in quoted]


def build() -> tuple[rx.PatternData, rx.Refinement]:
    data = rx.read_pattern(examples_dir() / "FAP.XRA")
    structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
    instrument.geometry.axial_sl.value = 0.02
    instrument.geometry.axial_hl.value = 0.02
    instrument.background = rx.BackgroundChebyshev.with_terms(6)
    return data, rx.Refinement(structure, instrument)


def free_paths(ref: rx.Refinement) -> list[str]:
    return [row.path for row in ref.parameters() if row.free]


def gsas2_page(out: Path) -> None:
    """A four-stage plan, the counterpart of a GSAS-II refinement recipe, and
    the `.instprm` written from its answer."""
    data, ref = build()
    plan = rx.RefinementPlan(stages=[
        rx.Stage("background", turn_on=["instrument.background.*", "phases.*.scale"]),
        rx.Stage("cell", turn_on=["instrument.zero_shift", "phases.*.cell.*"]),
        rx.Stage("profile", turn_on=["instrument.profile.*"]),
        rx.Stage("atoms", turn_on=["phases.*.atoms.*.dof.*", "phases.*.atoms.*.biso"]),
    ])
    result = ref.fit(data, plan=plan, two_theta_limits=LIMITS)
    assert result.status == "converged"
    # Moved with WP-2222 (closing stage off by default, 2026-11-19): Rwp 0.0898 -> 0.0893,
    # and the plan's four stages are all it runs, with no 34-parameter `closing` stage.
    assert round(result.statistics.rwp, 4) == 0.0893
    assert [(s.name, len(s.freed)) for s in result.stages] == [
        ("background", 7), ("cell", 3), ("profile", 5), ("atoms", 19)]

    path = out / "refined.instprm"
    rx.write_gsas2_instprm(ref.fitted_instrument, path)
    lines = lines_of(path)
    assert in_order([INSTPRM], lines[1:12])
    assert "SH/L:0.04" in lines          # axial_sl + axial_hl, 0.02 each
    u_instprm = next(float(line.split(":")[1])
                     for line in path.read_text(encoding="utf-8").splitlines()
                     if line.startswith("U:"))
    u_rietx = rx.read_gsas2_instprm(path).profile.u.value
    assert same("-0.000884223", cut(repr(u_rietx)))
    assert math.isclose(u_instprm * 8 * math.log(2) * 1e-4, u_rietx, rel_tol=1e-6)


def topas_page(out: Path) -> None:
    """A tie, a fixed zero shift, and the file rietx writes for TOPAS from that state."""
    data, ref = build()
    # The plan object frees the zero shift.  Asked for by name, the preset frees
    # the displacement in its place on this geometry (WP-2369).
    first = ref.fit(data, plan=rx.RefinementPlan.mccusker_structural(), two_theta_limits=LIMITS)
    assert round(first.statistics.rwp, 4) == 0.0893
    a_free = ref.fitted_structure.phases[0].cell.a.value
    ref.tie_equal(OXYGENS)
    ref.set_values({"instrument.zero_shift": 0.0})
    ref.set_vary(["instrument.zero_shift"], False)
    held = ref.fit(data, plan="lab_bragg_brentano", two_theta_limits=LIMITS)
    assert "HOLD_BLOCKED_PLAN" in [d.code for d in held.diagnostics]
    final = ref.fit(data, plan="mccusker_structural", two_theta_limits=LIMITS)
    assert round(final.statistics.rwp, 4) == 0.0890
    # topas.md: the held zero moves the cell 110 ppm (111 before WP-2222) from the fit with it free.
    a_held = ref.fitted_structure.phases[0].cell.a.value
    assert cut(repr(a_free)) == "9.37228"
    assert round(1e6 * (a_held - a_free) / a_free) == 110

    path = out / "refined.inp"
    rx.write_topas_inp(ref.fitted_structure, path, free=ref, scale="topas",
                       instrument=ref.fitted_instrument, pattern=data)
    lines = lines_of(path)
    # topas.md prints the site lines without the file's indent.
    assert in_order(each(TOPAS_SITES), [line.strip() for line in lines])
    assert in_order(each(TOPAS_EXCERPT), lines)

    notes: list = []
    model = rx.read_project_model(path, diagnostics=notes)
    assert model.format.name == "topas_inp"
    assert model.stated.data_files == ["refined.xye"]
    assert (model.stated.background_terms, model.stated.background_refined) == (6, True)
    # topas.md: the flags are parsed onto model.stated; the structure leaves
    # every parameter to the plan, and apply_ties sets the file's free set.
    assert model.stated.phases[0].vary == {
        "a": True, "b": True, "c": True, "al": False, "be": False, "ga": False,
        "scale": True}
    cons = TopasConstraints()
    back = rx.Refinement(model.to_structure(scale="rietx", constraints=cons),
                         rx.Instrument.bragg_brentano(radiation="CuKa"))
    assert [row.path for row in back.parameters() if row.vary is not None] == TUBE
    apply_ties(back, cons)
    assert free_paths(back)[:4] == [
        "phases.0.cell.a", "phases.0.cell.c", "phases.0.scale", "phases.0.atoms.Ca1.dof.0"]
    # The oxygens' shared name came back as a tie on the second and third.
    rows = {row.path: row for row in back.parameters()}
    assert rows[OXYGENS[0]].tie is None
    assert all(rows[path].tie is not None for path in OXYGENS[1:])
    # None: the `LP_Factor(…)` the writer states is read, not an unread call
    # (WP-1530), and a peak shape is on the coverage alone (WP-2004).
    assert not model.diagnostics
    # topas.md quotes this line.
    assert model.stated.coverage.summary() == (
        "peak profile (Finger_et_al, peak_type, pv_fwhm, pv_lor) [fluorapatite]; "
        "2θ corrections (th2_offset); weighting (weighting)")


def gsas_exp_page() -> None:
    """The GSAS experiment file, its flags parsed and left on the model."""
    model = rx.read_project_model(examples_dir() / "FAP.EXP")
    assert (model.format.name, model.stated.rwp, model.stated.rp) == ("gsas_exp", 0.1005, 0.0766)
    assert (model.stated.n_variables, model.stated.n_observations) == (28, 5750)
    assert model.stated.profile().refined_names == ("LX", "LY", "shft")
    # gsas2.md: the flags are parsed onto model.stated, and the structure
    # leaves every parameter to the plan.
    assert [(a.refine_xyz, a.refine_u, a.refine_occupancy)
            for a in model.stated.phases[0].atoms[:2]] == [(True, True, False)] * 2
    structure_only = rx.Refinement(model.to_structure(),
                                   rx.Instrument.bragg_brentano(radiation="CuKa"))
    assert [row.path for row in structure_only.parameters() if row.vary is not None] == TUBE
    assert [d.code for d in model.diagnostics] == ["GSAS_EXP_BACKGROUND_NOT_CARRIED"]
    # gsas2.md quotes this message after the file's own path.
    assert model.diagnostics[0].message.endswith(
        "histogram 1 fitted GSAS background function 5 (reciprocal expansion in Q², for "
        "low-angle air scatter) with 3 terms. The coefficients are on "
        "model.histograms[...].background.")


def fullprof_page(out: Path) -> None:
    """One codeword for each free parameter, and the codewords read back."""
    structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
    phase = structure.phases[0]
    phase.cell.a.vary = phase.cell.c.vary = phase.scale.vary = True
    phase.atoms[0].biso.vary = True
    phase.atoms[6].z.vary = True
    path = out / "flags.pcr"
    rx.write_fullprof_pcr(structure, path)
    assert in_order(PCR, lines_of(path))

    model = rx.read_project_model(path)
    ref = rx.Refinement(model.to_structure(), rx.Instrument.bragg_brentano(radiation="CuKa"))
    # fullprof.md: each codeword is decoded onto model.stated, and the
    # structure leaves every parameter to the plan.
    assert [row.path for row in ref.parameters() if row.vary is not None] == TUBE
    expected = {"a": True, "b": True, "c": True,
                "alpha": False, "beta": False, "gamma": False}
    stated = model.stated.phases[0]
    assert {k: v.vary for k, v in stated.cell.items()} == expected
    assert [k for k, v in stated.atoms[6].values.items() if v.vary] == ["z"]

    # fullprof.md: the reader also accepts b sharing a's codeword, by hand or
    # as FullProf rewrites it (b and gamma on a's).
    text = path.read_text(encoding="utf-8")
    for codes in ("41.0 41.0 51.0 0.0 0.0 0.0", "41.0 41.0 51.0 0.0 0.0 41.0"):
        shared = out / "shared.pcr"
        shared.write_text(text.replace(PCR[-1][-1], codes), encoding="utf-8")
        model = rx.read_project_model(shared)
        rx.Refinement(model.to_structure(), rx.Instrument.bragg_brentano(radiation="CuKa"))
        cell = model.stated.phases[0].cell
        assert {k: cell[k].vary for k in ("a", "b", "c")} == {"a": True, "b": True, "c": True}


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        gsas2_page(out)
        topas_page(out)
        gsas_exp_page()
        fullprof_page(out)
    print("every figure the Switching pages quote reproduced")


if __name__ == "__main__":
    main()
