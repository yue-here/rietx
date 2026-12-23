"""WP-1314 — the Jana ``.m50``/``.m40``/``.m41`` reader, on synthetic sets.

No licence-clean Jana file exists to vendor: Jana2020's licence covers the
program and its documentation and says nothing about example data, the
Jana2000 manual's example archives state no terms, and a bounded sweep of the
private archive found no m-file at all (the WP's Context).  So every set here
is **synthesized from the specification** (Jana98 manual Table 9 and Table 10,
Jana2000 manual pp. 50-54) by the writer below, which spells the layout out
literally rather than importing anything from the reader.

The structures are invented for the test: a Pbam phase whose four sites sit on
Wyckoff 2a, 4g, 4h and 8i (so ai = 1/4, 1/2, 1/2 and 1 for a full site), and
rock-salt NaCl in Fm-3m.
"""

from __future__ import annotations

import re

import gemmi
import pytest

import rietx as rx
from rietx.io.projects import jana
from rietx.schemas.common import Diagnostic

PBAM_OPS = ["x y z", "x y -z", "1/2-x 1/2+y z", "1/2-x 1/2+y -z"]


def _num(v: float) -> str:
    """Jana's value field as the manuals' listings show it: nine characters,
    as many decimals as fit, a positive keeping one blank in front (``90.00000``)
    and a negative filling the field, so it fuses (``0.500000-0.063340``)."""
    room = 9 if v < 0 else 8
    for d in range(6, -1, -1):
        text = f"{v:.{d}f}"
        if len(text) <= room:
            return text.rjust(9)
    raise ValueError(v)


def _keyed(values, keys: str) -> str:
    return "".join(_num(v) for v in values).ljust(60) + keys


def _fm3m_ops() -> list[str]:
    """Fm-3m's operators without centring or inversion, as Jana lists them."""
    sg = gemmi.SpaceGroup("F m -3 m")
    seen, out = set(), []
    for op in sg.operations().sym_ops:
        rot = tuple(map(tuple, op.rot))
        neg = tuple(tuple(-c for c in row) for row in op.rot)
        if rot in seen or neg in seen:
            continue
        seen.add(rot)
        out.append(op.triplet().replace(",", " "))
    return out


def m50(*, extra_global: str = "", extra_phase: str = "", refine: str = "autkeys 0",
        two_phase: bool = True) -> str:
    lines = ["title synthetic WP-1314 set",
             "lambda 1.5406 radtype 1 lpfactor 1 monangle 0",
             extra_global,
             "-" * 40,
             "phase Alpha" if two_phase else "",
             "cell 8.1 9.2 4.3 90 90 90",
             "esdcell 0 0 0 0 0 0",
             "spgroup Pbam 55 3",
             "centro",
             "lattice P"]
    lines += [f"symmetry {op}" for op in PBAM_OPS]
    lines += ["unitsnumb 4", "chemform Ba1Ti2O6",
              "atom Ba", "atweight 137.33 f' -0.2 f\" 2.0",
              "atom Ti", "atweight 47.867",
              "atom O", "atweight 15.999",
              extra_phase]
    if two_phase:
        lines += ["-" * 40, "phase NaCl", "cell 5.64 5.64 5.64 90 90 90",
                  "spgroup Fm-3m 225 7", "centro", "lattice F"]
        lines += [f"symmetry {op}" for op in _fm3m_ops()]
        lines += ["atom Na", "atom Cl"]
    lines += ["end", "*" * 60, "refine", refine, "end"]
    return "\n".join(line for line in lines if line is not None) + "\n"


def m40(*, two_phase: bool = True, header_a: str = "    4    0    0    0",
        ba_line: str | None = None, ti_adp: str | None = None,
        o2_adp: str | None = None, o2_z: float = 0.23) -> str:
    lines = [header_a]
    if two_phase:
        lines.append("    2    0    0    0")
    lines += [_keyed([0.84, 0, 0, 0, 0, 0.16], "100001"),
              _num(0.0),
              _keyed([0] * 6, "000000"),
              _keyed([0] * 6, "000000")]
    # Ba on 2a (site order 4, ai 1/4), half occupied: ai = 0.125
    lines.append(ba_line or ("Ba1       1  1     " + "".join(
        _num(v) for v in (0.125, 0.0, 0.0, 0.0))))
    lines.append(_keyed([0.010, 0, 0, 0, 0, 0], "1111100000"))
    # Ti on 4g (x, y, 0; site order 2): ai = 0.5, anisotropic
    lines.append("Ti1       2  2     " + "".join(
        _num(v) for v in (0.5, 0.21, -0.36, 0.0)))
    lines.append(ti_adp or _keyed([0.011, 0.012, 0.013, 0.001, 0, 0], "0110111100"))
    # O on 4h (x, y, 1/2): ai = 0.5; negative coordinates fuse
    lines.append("O1        3  1     " + "".join(
        _num(v) for v in (0.5, -0.063340, -0.320221, 0.5)))
    lines.append(_keyed([0.02, 0, 0, 0, 0, 0], "0110100000"))
    # O on 8i, the general position: ai = 1
    lines.append("O2        3  1     " + "".join(
        _num(v) for v in (1.0, 0.11, 0.27, o2_z)))
    lines.append(o2_adp or _keyed([0.02, 0, 0, 0, 0, 0], "0111100000"))
    if two_phase:
        lines += ["Na1       1  1     " + "".join(_num(v) for v in (1 / 48, 0, 0, 0)),
                  _keyed([0.015, 0, 0, 0, 0, 0], "0000100000"),
                  "Cl1       2  1     " + "".join(_num(v) for v in (1 / 48, .5, .5, .5)),
                  _keyed([0.016, 0, 0, 0, 0, 0], "0000100000")]
    return "\n".join(lines) + "\n"


def m41(*, two_phase: bool = True) -> str:
    lines = ["bckgtype 1 bckgnum 3 manbckg 0 wtlebail 0",
             "phase Alpha" if two_phase else "",
             "proffun 3 asymm 0 strain 0 cutoff 8",
             "end", "*" * 60,
             "# Shift parameters - zero, sycos, sysin",
             _keyed([0.01, 0, 0], "100"),
             "# Background parameters",
             _keyed([100.0, -20.0, 3.0], "111")]
    blocks = [("Alpha", [8.11, 9.21, 4.31, 90, 90, 90], "111000")]
    if two_phase:
        blocks.append(("NaCl", [5.641, 5.641, 5.641, 90, 90, 90], "100000"))
    for name, cell, keys in blocks:
        if two_phase:
            lines.append(f"### phase {name}")
        lines += ["# Cell parameters - a,b,c,alpha,beta,gamma", _keyed(cell, keys),
                  "# Gaussian parameters - U,V,W,P", _keyed([30, -10, 20, 0], "1110")]
    return "\n".join(line for line in lines if line != "") + "\n"


def write_set(tmp_path, stem="syn", **kw):
    two = kw.pop("two_phase", True)
    texts = {".m50": kw.pop("m50", None) or m50(two_phase=two),
             ".m40": kw.pop("m40", None) or m40(two_phase=two),
             ".m41": kw.pop("m41", None) or m41(two_phase=two)}
    for suffix, text in texts.items():
        (tmp_path / f"{stem}{suffix}").write_text(text, encoding="utf-8")
    return tmp_path / f"{stem}.m50"


# --------------------------------------------------------------- reading

def test_a_two_phase_set_reads_what_the_files_state(tmp_path):
    model = jana.read_jana(write_set(tmp_path))
    assert [p.name for p in model.phases] == ["Alpha", "NaCl"]
    alpha = model.phases[0]
    assert alpha.space_group == "Pbam" and alpha.space_group_number == 55
    assert alpha.centro and alpha.symmetry[2] == "1/2-x,1/2+y,z"
    assert [t.symbol for t in alpha.atom_types] == ["Ba", "Ti", "O"]
    assert alpha.atom_types[0].values == {"atweight": 137.33, "f'": -0.2, 'f"': 2.0}
    assert model.wavelength == 1.5406 and model.radtype == 1 and model.autkeys == 0
    o1 = model.atoms[0][2]
    assert o1.xyz == (-0.06334, -0.320221, 0.5)  # fused negatives split
    assert o1.keys == (False, True, True, False, True) + (False,) * 5
    assert model.scale.values[-1] == 0.16 and model.scale.keys[0]
    assert model.m41_common["Background parameters"].values == [100.0, -20.0, 3.0]
    assert model.m41_phases[1].name == "NaCl"
    assert model.m41_phases[0].sections["Gaussian parameters - U,V,W,P"].values \
        == [30.0, -10.0, 20.0, 0.0]
    assert model.experiment == {"lpfactor": "1", "monangle": "0"}


@pytest.mark.parametrize("path", ["syn.m40", "syn.m41", "syn"])
def test_any_member_or_the_stem_opens_the_set(tmp_path, path):
    write_set(tmp_path)
    assert len(jana.read_jana(tmp_path / path).phases) == 2


def test_a_set_missing_its_m41_is_refused_by_name(tmp_path):
    write_set(tmp_path)
    (tmp_path / "syn.m41").unlink()
    with pytest.raises(jana.JanaError, match=r"needs \.m41"):
        jana.read_jana(tmp_path / "syn.m50")


def test_keywords_may_be_abbreviated_while_unique(tmp_path):
    text = m50().replace("unitsnumb 4", "units 4").replace("esdcell", "esdc")
    model = jana.read_jana(write_set(tmp_path, m50=text))
    assert model.phases[0].other["unitsnumb"] == "4"


# --------------------------------------------------------------- converting

def test_the_structure_carries_occupancy_symmetry_and_flags(tmp_path):
    model = jana.read_jana(write_set(tmp_path))
    diags: list[Diagnostic] = []
    s = jana.to_structure(model, phase="Alpha", diagnostics=diags)
    phase = s.phases[0]
    assert gemmi.SpaceGroup(phase.space_group).number == 55
    atoms = {a.label: a for a in phase.atoms}
    # ai x general multiplicity / site multiplicity (M98 p. 116)
    assert atoms["Ba1"].occ.value == pytest.approx(0.5)
    assert atoms["Ti1"].occ.value == pytest.approx(1.0)
    assert atoms["O1"].occ.value == pytest.approx(1.0)
    assert atoms["O2"].occ.value == pytest.approx(1.0)
    assert atoms["Ba1"].occ.vary and not atoms["O1"].occ.vary
    # Ba on 2a is fully fixed: its key is set, the coordinate is held
    assert not atoms["Ba1"].x.vary
    assert atoms["O2"].x.vary and atoms["O2"].z.vary
    assert atoms["Ba1"].biso.value == pytest.approx(0.010 * jana.EIGHT_PI_SQUARED)
    assert atoms["Ba1"].biso.vary
    assert atoms["Ti1"].aniso is not None and atoms["Ti1"].aniso.u12.value == 0.001
    assert atoms["Ti1"].aniso.u11.vary and not atoms["Ti1"].biso.vary
    cell = phase.cell
    assert [getattr(cell, n).value for n in ("a", "b", "c", "alpha", "beta", "gamma")] \
        == [8.11, 9.21, 4.31, 90.0, 90.0, 90.0]
    assert (cell.a.vary, cell.c.vary, cell.alpha.vary) == (True, True, False)
    (fixed,) = [d for d in diags if d.code == "JANA_COORDINATES_SYMMETRY_FIXED"]
    assert "Ba1" in fixed.message and fixed.where == ["phases.0.atoms.0.x"]
    (scale,) = [d for d in diags if d.code == "JANA_SCALE_NOT_COMPARABLE"]
    assert scale.where == ["phases.0.scale"] and scale.suggestion


def test_the_cubic_phase_reads_its_setting_from_the_operators(tmp_path):
    s = jana.to_structure(jana.read_jana(write_set(tmp_path)), phase=1)
    phase = s.phases[0]
    assert gemmi.SpaceGroup(phase.space_group).number == 225
    # ai = 1/48 printed to six decimals: 0.020833 x 48 = 0.999984 lies within
    # 48 x 5e-7 of a full site, so it is read as full (and reported)
    assert [a.occ.value for a in phase.atoms] == [1.0, 1.0]
    assert phase.cell.a.vary and phase.cell.a.value == 5.641


def test_a_single_phase_set_needs_no_phase_lines(tmp_path):
    model = jana.read_jana(write_set(tmp_path, two_phase=False))
    assert [p.name for p in model.phases] == [None]
    s = jana.to_structure(model)
    assert s.phases[0].cell.a.value == 8.11 and s.phases[0].cell.a.vary


def test_several_phases_and_none_chosen_is_refused(tmp_path):
    with pytest.raises(jana.JanaError, match="pass phase="):
        jana.to_structure(jana.read_jana(write_set(tmp_path)))


def test_a_number_the_operators_contradict_is_refused(tmp_path):
    text = m50().replace("spgroup Pbam 55 3", "spgroup Pbam 62 3")
    with pytest.raises(jana.JanaError, match="its operators are"):
        jana.to_structure(jana.read_jana(write_set(tmp_path, m50=text)), phase=0)


# --------------------------------------------------------------- diagnostics

def test_automatic_keys_are_reported_unless_stated_off(tmp_path):
    diags: list[Diagnostic] = []
    jana.read_jana(write_set(tmp_path, m50=m50(refine="autkeys 1")), diagnostics=diags)
    assert [d.code for d in diags] == ["JANA_KEYS_MAY_BE_IGNORED"]
    diags.clear()
    jana.read_jana(write_set(tmp_path, stem="b", m50=m50(refine="")), diagnostics=diags)
    assert [d.code for d in diags] == ["JANA_KEYS_MAY_BE_IGNORED"]
    diags.clear()
    jana.read_jana(write_set(tmp_path, stem="c"), diagnostics=diags)
    assert diags == []


def test_constraint_commands_are_reported_not_carried(tmp_path):
    diags: list[Diagnostic] = []
    text = m50(refine="autkeys 0\nrestric O1 1\nequation : x[O1]=x[O2]")
    model = jana.read_jana(write_set(tmp_path, m50=text), diagnostics=diags)
    assert len(model.constraints) == 2
    assert [d.code for d in diags] == ["JANA_CONSTRAINTS_NOT_CARRIED"]


# --------------------------------------------------------------- refusals

@pytest.mark.parametrize("extra, match", [
    ("ndim 4", "modulated"),
    ("qi 0.1 0 0", "modulation vector"),
    ("commen 2 1 1", "commensurate modulated"),
    ("ncomp 2", "composite"),
    ("wmatrix", "composite matrices"),
    ("twin 2", "twin domains"),
    ("magnetic 1", "not in the Jana98"),
])
def test_the_refusal_list_is_refused_by_name(tmp_path, extra, match):
    with pytest.raises(jana.JanaError, match=match):
        jana.read_jana(write_set(tmp_path, m50=m50(extra_global=extra)))


def test_a_superspace_symbol_is_refused(tmp_path):
    text = m50().replace("spgroup Pbam 55 3", "spgroup Pbam(00g)0s0 55 3")
    with pytest.raises(jana.JanaError, match="superspace"):
        jana.read_jana(write_set(tmp_path, m50=text))


def test_a_four_component_operator_is_refused(tmp_path):
    text = m50().replace("symmetry x y z\n", "symmetry x1 x2 x3 x4\n", 1)
    with pytest.raises(jana.JanaError, match="three-dimensional"):
        jana.read_jana(write_set(tmp_path, m50=text))


@pytest.mark.parametrize("kw, match", [
    (dict(header_a="    4    1    0    0"), "rigid-body"),
    (dict(header_a="    4    0    1    0"), "beta form"),
    (dict(header_a="    4    0    0"), "Nat Nmol Itemp Irot"),
    (dict(ba_line="Ba1       1  3     " + "".join(_num(v) for v in (0.125, 0, 0, 0))),
     "anharmonic"),
    (dict(ba_line="Ba1       1  0     " + "".join(_num(v) for v in (0.125, 0, 0, 0))),
     "TLS"),
    (dict(ba_line="Ba1       1  1     " + "".join(_num(v) for v in (0.125, 0, 0, 0))
          + "      000  0  2  2"), "modulation waves"),
    (dict(ti_adp=_keyed([0.011, 0.012, 0.013, 0.001, 0, 0], "")), "no refinement key"),
    (dict(ti_adp=_keyed([0.011, 0.012, 0.013, 0.001, 0, 0], "0110")), "4 refinement key"),
    (dict(ti_adp="".join(_num(v) for v in (0.011, 0.012)) + "*********" + " 0110111100"),
     "unreadable field"),
])
def test_m40_constructs_outside_the_layout_are_refused(tmp_path, kw, match):
    with pytest.raises(jana.JanaError, match=match):
        jana.read_jana(write_set(tmp_path, m40=m40(**kw)))


def test_an_m40_commands_section_is_refused(tmp_path):
    with pytest.raises(jana.JanaError, match="commands section"):
        jana.read_jana(write_set(tmp_path, m40="commands\nmaxsc 12\nend\n" + m40()))


def test_an_atom_type_index_past_the_m50_list_is_refused(tmp_path):
    line = "Ba1       9  1     " + "".join(_num(v) for v in (0.125, 0, 0, 0))
    with pytest.raises(jana.JanaError, match="names atom type 9"):
        jana.read_jana(write_set(tmp_path, m40=m40(ba_line=line)))


# --------------------------------------------------------------- perturbation

def test_every_truncation_raises_naming_the_file_or_reads(tmp_path):
    """io/CLAUDE.md § Refusals' discipline on the synthetic set: never a parser exception."""
    full = {".m50": m50(), ".m40": m40(), ".m41": m41()}
    for target, text in full.items():
        for cut in range(0, len(text), max(1, len(text) // 25)):
            files = dict(full, **{target: text[:cut]})
            stem = f"t{target[1:]}_{cut}"
            for suffix, body in files.items():
                (tmp_path / f"{stem}{suffix}").write_text(body, encoding="utf-8")
            try:
                model = jana.read_jana(tmp_path / f"{stem}.m50")
                for index in range(len(model.phases)):
                    jana.to_structure(model, phase=index)
            except jana.JanaError as exc:
                assert str(tmp_path) in str(exc), exc


# --------------------------------------------------------------- review findings

def test_a_positive_value_run_into_its_neighbour_is_refused(tmp_path):
    text = m41().replace(" 8.110000 9.210000", " 8.1100009.210000")
    with pytest.raises(jana.JanaError, match="run together"):
        jana.read_jana(write_set(tmp_path, m41=text))


def test_a_non_finite_value_is_refused_naming_the_file(tmp_path):
    text = m40().replace(" 0.840000", "1.0E999  ", 1)
    with pytest.raises(jana.JanaError, match="non-finite") as info:
        jana.read_jana(write_set(tmp_path, m40=text))
    assert "syn.m40" in str(info.value)


def test_a_form_factor_table_is_read_past_across_lines(tmp_path):
    text = m50().replace("atom O\natweight 15.999\n",
                         "atom O\nformtab -4\n 8.0 7.5\n 7.0 6.5 atweight 15.999\n")
    types = jana.read_jana(write_set(tmp_path, m50=text)).phases[0].atom_types
    assert len(types) == 3 and types[2].values["atweight"] == 15.999


def test_an_operator_listed_and_generated_is_one_operation(tmp_path):
    text = m50().replace("symmetry x y z\n", "symmetry x y z\nsymmetry -x -y -z\n", 1)
    s = jana.to_structure(jana.read_jana(write_set(tmp_path, m50=text)), phase=0)
    assert gemmi.SpaceGroup(s.phases[0].space_group).number == 55


def test_rows_after_the_declared_atoms_are_counted_and_named(tmp_path):
    text = m40() + " 0.001000 0.000000 0.000000 0.000000 0.000000 0.000000\n"
    model = jana.read_jana(write_set(tmp_path, m40=text))
    assert model.m40_trailing == 1
    diags: list[Diagnostic] = []
    jana.to_structure(model, phase=0, diagnostics=diags)
    assert "after the declared atoms" in _info(diags).message


@pytest.mark.parametrize("which", [".m50", ".m41"])
def test_a_keyword_part_without_its_end_is_refused(tmp_path, which):
    texts = {".m50": m50(), ".m41": m41()}
    texts[which] = texts[which].replace("\nend\n", "\n")  # every one
    with pytest.raises(jana.JanaError, match="no 'end' line"):
        jana.read_jana(write_set(tmp_path, m50=texts[".m50"], m41=texts[".m41"]))


def test_a_phase_keyword_before_the_first_phase_is_refused(tmp_path):
    text = m50().replace("phase Alpha\n", "centro\nphase Alpha\n")
    with pytest.raises(jana.JanaError, match="before the first 'phase'"):
        jana.read_jana(write_set(tmp_path, m50=text))


def test_an_occupancy_past_one_is_refused_and_a_full_site_is_full(tmp_path):
    line = "Ba1       1  1     " + "".join(_num(v) for v in (1.0, 0, 0, 0))
    model = jana.read_jana(write_set(tmp_path, m40=m40(ba_line=line)))
    with pytest.raises(jana.JanaError, match="symmetry order 4"):
        jana.to_structure(model, phase=0)
    s = jana.to_structure(jana.read_jana(write_set(tmp_path, stem="b")), phase=1)
    assert [a.occ.value for a in s.phases[0].atoms] == [1.0, 1.0]


def test_a_phase_with_no_operator_is_refused(tmp_path):
    text = m50(two_phase=False)
    text = "\n".join(x for x in text.splitlines() if not x.startswith("symmetry"))
    model = jana.read_jana(write_set(tmp_path, m50=text + "\n", two_phase=False))
    with pytest.raises(jana.JanaError, match="no symmetry operator"):
        jana.to_structure(model)


def test_a_tensor_outside_its_site_symmetry_is_refused_naming_the_file(tmp_path):
    adp = _keyed([0.011, 0.012, 0.013, 0.001, 0.003, 0], "0110111111")
    model = jana.read_jana(write_set(tmp_path, m40=m40(ti_adp=adp)))
    with pytest.raises(jana.JanaError, match="syn.m50"):
        jana.to_structure(model, phase=0)


def test_an_ambiguous_abbreviation_is_refused(tmp_path):
    text = m50().replace("atweight 47.867", "f 47.867")
    with pytest.raises(jana.JanaError, match="'f' is not in"):
        jana.read_jana(write_set(tmp_path, m50=text))


def test_abbreviated_refine_commands_are_still_read(tmp_path):
    diags: list[Diagnostic] = []
    text = m50(refine="autk 0\nrestr O1 1").replace("\nrefine\n", "\nref\n")
    model = jana.read_jana(write_set(tmp_path, m50=text), diagnostics=diags)
    assert model.autkeys == 0 and model.constraints == ["restr O1 1"]
    assert [d.code for d in diags] == ["JANA_CONSTRAINTS_NOT_CARRIED"]


def test_a_stated_automatic_mode_is_said_plainly(tmp_path):
    diags: list[Diagnostic] = []
    jana.read_jana(write_set(tmp_path, m50=m50(refine="autkeys 1")), diagnostics=diags)
    assert "are not the set" in diags[0].message


# --------------------------------------------------------------- second review (PR #1627)

def _p63mmc_set(tmp_path, u: tuple[float, ...], stem: str = "hex", *,
                ai_text: str | None = None, u_text: list[str] | None = None):
    """Mg on 2c (1/3, 2/3, 1/4) of P6_3/mmc, anisotropic: ai = 2/24 = 1/12, and
    the site's 3m symmetry ties U22 = U11, U12 = U11/2, U13 = U23 = 0."""
    sg = gemmi.SpaceGroup("P 63/m m c")
    seen, ops = set(), []
    for op in sg.operations().sym_ops:
        rot = tuple(map(tuple, op.rot))
        neg = tuple(tuple(-c for c in row) for row in op.rot)
        if rot in seen or neg in seen:
            continue
        seen.add(rot)
        ops.append(op.triplet().replace(",", " "))
    text50 = "\n".join(
        ["title hexagonal", "lambda 1.5406 radtype 1", "-" * 40,
         "cell 3.21 3.21 5.21 90 90 120", "spgroup P63/mmc 194 6", "centro",
         "lattice P"] + [f"symmetry {op}" for op in ops]
        + ["atom Mg", "end", "*" * 60, "refine", "autkeys 0", "end"]) + "\n"
    ai = (ai_text or _num(1 / 12)).rjust(9)
    keyed_u = (_keyed(u, "0000111100") if u_text is None else
               "".join(t.rjust(9) for t in u_text).ljust(60) + "0000111100")
    text40 = "\n".join([
        "    1    0    0    0",
        _keyed([1.0, 0, 0, 0, 0, 0], "100000"), _num(0.0),
        _keyed([0] * 6, "000000"), _keyed([0] * 6, "000000"),
        "Mg1       1  2     " + ai + "".join(_num(v) for v in (1 / 3, 2 / 3, 0.25)),
        keyed_u]) + "\n"
    text41 = "\n".join([
        "bckgtype 1 bckgnum 3", "end", "*" * 60,
        "# Cell parameters - a,b,c,alpha,beta,gamma",
        _keyed([3.21, 3.21, 5.21, 90, 90, 120], "101000")]) + "\n"
    return write_set(tmp_path, stem=stem, m50=text50, m40=text40, m41=text41,
                     two_phase=False)


def test_a_tied_tensor_rounded_in_its_last_digit_is_read_on_the_site(tmp_path):
    """U12 = U11/2 = 0.0061735 prints 0.006174: the file's rounding, not a
    contradiction of the 2c site's symmetry, so it is read on the site and said."""
    model = jana.read_jana(_p63mmc_set(tmp_path, (0.012347, 0.012347, 0.015,
                                                  0.006174, 0, 0)))
    diags: list[Diagnostic] = []
    s = jana.to_structure(model, diagnostics=diags)
    aniso = s.phases[0].atoms[0].aniso
    assert aniso.u12.value == pytest.approx(aniso.u11.value / 2, abs=1e-12)
    assert abs(aniso.u12.value - 0.006174) <= 5e-7 + 1e-12
    assert abs(aniso.u11.value - 0.012347) <= 5e-7 + 1e-12
    assert aniso.u13.value == 0.0 and aniso.u33.value == 0.015
    (info,) = [d for d in diags if d.code == "JANA_PRINTED_DIGIT_REPAIRED"]
    assert "U^ij of Mg1" in info.message
    assert any(w.startswith("phases.0.atoms.0.aniso.") for w in info.where)
    # the snapped ai (1/12 printed 0.083333) points at the occupancy
    assert "phases.0.atoms.0.occ" in info.where


def test_a_tied_tensor_off_by_more_than_its_print_is_still_refused(tmp_path):
    model = jana.read_jana(_p63mmc_set(tmp_path, (0.012347, 0.012347, 0.015,
                                                  0.006180, 0, 0)))
    with pytest.raises(jana.JanaError, match="hex.m50"):
        jana.to_structure(model)


def test_m41_phase_blocks_are_matched_by_name(tmp_path):
    alpha, nacl = m41().split("### phase NaCl\n")
    head, alpha = alpha.split("### phase Alpha\n")
    swapped = head + "### phase NaCl\n" + nacl + "### phase Alpha\n" + alpha
    model = jana.read_jana(write_set(tmp_path, m41=swapped))
    s = jana.to_structure(model, phase="Alpha")
    assert s.phases[0].cell.a.value == 8.11
    assert jana.to_structure(model, phase="NaCl").phases[0].cell.a.value == 5.641


def test_m41_phase_names_that_differ_from_the_m50_are_refused(tmp_path):
    text = m41().replace("### phase NaCl", "### phase Halite")
    with pytest.raises(jana.JanaError, match=r"syn\.m41.*Halite.*syn\.m50"):
        jana.read_jana(write_set(tmp_path, m41=text))


def test_commands_on_the_refine_line_are_read(tmp_path):
    diags: list[Diagnostic] = []
    text = m50(refine="").replace("\nrefine\n", "\nrefine restric O1 1\n")
    model = jana.read_jana(write_set(tmp_path, m50=text), diagnostics=diags)
    assert model.constraints == ["restric O1 1"]
    assert "JANA_CONSTRAINTS_NOT_CARRIED" in [d.code for d in diags]
    diags.clear()
    text = m50(refine="").replace("\nrefine\n", "\nrefine autkeys 0\n")
    model = jana.read_jana(write_set(tmp_path, stem="b", m50=text), diagnostics=diags)
    assert model.autkeys == 0 and diags == []


# --------------------------------------------------------------- third review (PR #1627)

def _info(diags, code="JANA_NOT_CARRIED"):
    (info,) = [d for d in diags if d.code == code]
    return info


def _codes(diags):
    return [d.code for d in diags]


def test_a_uij_key_on_some_components_is_reported_as_merged(tmp_path):
    """Ti1 on 4g allows U11, U22, U33 and U12; a key on U11 alone is read by
    ParameterTable as one flag for all four: said, as the xyz merge is."""
    ti = _keyed([0.011, 0.012, 0.013, 0.001, 0, 0], "0110100000")
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, m40=m40(ti_adp=ti))),
                      phase="Alpha", diagnostics=diags)
    info = _info(diags, "JANA_REFINE_KEY_MERGED")
    assert info.level == "warning"
    assert ("Ti1 U^ij: U22 (phases.0.atoms.1.adp.1), U33 (phases.0.atoms.1.adp.2), "
            "U12 (phases.0.atoms.1.adp.3)") in info.message
    assert info.where == [f"phases.0.atoms.1.adp.{k}" for k in (1, 2, 3)]


def test_a_uij_key_on_every_allowed_component_reports_no_merge(tmp_path):
    """The default fixture keys U11, U22, U33 and U12 and leaves the two the
    4g symmetry fixes at zero: that is the whole allowed set, not a merge."""
    ti = _keyed([0.011, 0.012, 0.013, 0.001, 0, 0], "0110111100")
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, m40=m40(ti_adp=ti))),
                      phase="Alpha", diagnostics=diags)
    assert "JANA_REFINE_KEY_MERGED" not in _codes(diags)


def test_a_nonzero_origin_shift_is_refused_and_a_zero_one_read(tmp_path):
    """No page of M98 says the listed operators include the shift, so a nonzero
    one could land the structure at the wrong origin without a signal."""
    shifted = m50(extra_phase="sgshift 0.5 0 0")
    model = jana.read_jana(write_set(tmp_path, m50=shifted))
    assert model.phases[0].sgshift == (0.5, 0.0, 0.0)
    with pytest.raises(jana.JanaError, match=r"syn\.m50.*origin shift"):
        jana.to_structure(model, phase="Alpha")
    zero = m50(extra_phase="sgshift 0 0 0")
    jana.to_structure(jana.read_jana(write_set(tmp_path, stem="z", m50=zero)),
                      phase="Alpha")


def test_a_stated_form_factor_table_is_reported_not_carried(tmp_path):
    with_table = m50(extra_phase="formtab 4\n 1.0 2.0 3.0 4.0")
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, m50=with_table)),
                      phase="Alpha", diagnostics=diags)
    assert "formtab" in _info(diags).message
    diags = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, stem="b")),
                      phase="Alpha", diagnostics=diags)
    assert "JANA_NOT_CARRIED" not in _codes(diags)


def test_ai_is_read_to_its_own_last_printed_digit(tmp_path):
    """1/12 printed 0.083 is 0.996 of a full 2c site, inside half a unit of
    its own last digit (5e-4 x the order 12): full, and said. Six-decimal
    printing, which the first slice assumed for every file, would leave 0.996."""
    diags: list[Diagnostic] = []
    s = jana.to_structure(jana.read_jana(_p63mmc_set(
        tmp_path, (0.012347, 0.012347, 0.015, 0.006174, 0, 0), ai_text="0.083")),
        diagnostics=diags)
    assert s.phases[0].atoms[0].occ.value == 1.0
    assert "phases.0.atoms.0.occ" in _info(diags, "JANA_PRINTED_DIGIT_REPAIRED").where


def test_a_uij_is_moved_within_its_own_last_printed_digit(tmp_path):
    """U11 = 0.0123 with U12 printed 0.0062 (the tie wants 0.00615): 5e-5 off,
    half a unit of a four-decimal token, so read on the site; the same offset
    on six-decimal tokens (U12 0.006180) is refused above."""
    model = jana.read_jana(_p63mmc_set(
        tmp_path, (0, 0, 0, 0, 0, 0),
        u_text=["0.0123", "0.0123", "0.0150", "0.0062", "0.0000", "0.0000"]))
    s = jana.to_structure(model)
    aniso = s.phases[0].atoms[0].aniso
    assert aniso.u12.value == pytest.approx(aniso.u11.value / 2, abs=1e-12)
    assert abs(aniso.u12.value - 0.0062) <= 5e-5 + 1e-12


# --------------------------------------------------------------- fourth review (PR #1627)

@pytest.mark.parametrize("old, new, match", [
    ("lambda 1.5406", "lambda 1.5406\nlambda 0.7093", "'lambda' is stated twice for the set"),
    ("radtype 1", "radtype 1 radtype 2", "'radtype' is stated twice"),
    ("cell 8.1 9.2 4.3 90 90 90", "cell 8.1 9.2 4.3 90 90 90\ncell 8.2 9.2 4.3 90 90 90",
     "'cell' is stated twice for phase 1"),
    ("spgroup Pbam 55 3", "spgroup Pbam 55 3\nspgroup Pbnm 62 3", "'spgroup' is stated twice"),
    ("lattice P", "lattice P\nlattice C", "'lattice' is stated twice"),
    ("atweight 47.867", "atweight 47.867 atweight 47.9",
     "'atweight' is stated twice for atom type 2 of phase 1"),
])
def test_a_single_valued_keyword_stated_twice_is_refused(tmp_path, old, new, match):
    """io/CLAUDE.md: a row the format states two ways is refused, not picked."""
    with pytest.raises(jana.JanaError, match=match) as info:
        jana.read_jana(write_set(tmp_path, m50=m50().replace(old, new, 1)))
    assert "syn.m50 line" in str(info.value)


def test_the_same_keyword_in_two_phases_or_two_atom_types_is_not_a_repeat(tmp_path):
    """Each phase states its own cell and each atom type its own weight."""
    model = jana.read_jana(write_set(tmp_path))
    assert [p.cell[0] for p in model.phases] == [8.1, 5.64]
    assert [t.values["atweight"] for t in model.phases[0].atom_types] \
        == [137.33, 47.867, 15.999]


def test_autkeys_stated_twice_is_refused(tmp_path):
    with pytest.raises(jana.JanaError, match="autkeys is stated twice"):
        jana.read_jana(write_set(tmp_path, m50=m50(refine="autkeys 0\nautkeys 1")))


def test_a_second_refine_section_is_refused(tmp_path):
    text = m50() + "refine\nautkeys 1\nend\n"
    with pytest.raises(jana.JanaError, match=r"syn\.m50 line \d+: a second REFINE"):
        jana.read_jana(write_set(tmp_path, m50=text))
    # a repeated section of a program the reader reads nothing from still reads
    other = m50() + "fourier\nend\nfourier\nend\n"
    assert jana.read_jana(write_set(tmp_path, stem="b", m50=other)).autkeys == 0


def test_keys_on_every_direction_a_partly_special_site_allows_are_no_merge(tmp_path):
    """Ti1 (4g) and O1 (4h) of Pbam have z fixed by symmetry and keys on x and
    y: every allowed direction is keyed, so nothing is merged or reported."""
    diags: list[Diagnostic] = []
    s = jana.to_structure(jana.read_jana(write_set(tmp_path)), phase="Alpha",
                          diagnostics=diags)
    assert "JANA_REFINE_KEY_MERGED" not in _codes(diags)
    # the first slice said "the per-axis coordinate keys of Ti1, O1" here
    assert not any("Ti1" in d.message or "O1" in d.message for d in diags)
    atoms = {a.label: a for a in s.phases[0].atoms}
    assert atoms["Ti1"].x.vary and atoms["O1"].y.vary


def test_a_coordinate_key_on_some_allowed_axes_is_a_merge_warning(tmp_path):
    """O2 on 8i (general) keyed on x and y only: z, which the Jana run held,
    is freed with them, and the warning names it."""
    o2 = _keyed([0.02, 0, 0, 0, 0, 0], "0110100000")
    diags: list[Diagnostic] = []
    s = jana.to_structure(jana.read_jana(write_set(tmp_path, m40=m40(o2_adp=o2))),
                          phase="Alpha", diagnostics=diags)
    (warn,) = [d for d in diags if d.code == "JANA_REFINE_KEY_MERGED"]
    assert warn.level == "warning"
    assert "O2 coordinates: z (phases.0.atoms.3.dof.2)" in warn.message
    assert "Ti1" not in warn.message and "O1" not in warn.message
    # Pbam is centrosymmetric: its origin cannot float, so neither text offers it
    assert "floating_origin" not in warn.message + warn.suggestion
    assert "polar" not in warn.message
    assert warn.where == ["phases.0.atoms.3.dof.2"]
    assert "Refinement.hold(['phases.0.atoms.3.dof.2'])" in warn.suggestion
    assert s.phases[0].atoms[3].z.vary
    # the named path is the table's own row: holding it holds z and nothing else
    ref = rx.Refinement(s, rx.Instrument.constant_wavelength_neutron(1.0))
    assert ref.hold(warn.where) == ["phases.0.atoms.3.dof.2"]


def test_a_site_the_build_moves_onto_a_special_position_is_judged_where_it_lands(tmp_path):
    """O2 at z = 0.0002 is 8i of Pbam, 0.0017 A from 4g: ``merge_site_twins`` moves
    it to z = 0, where z is fixed by symmetry and its ``dof.2`` no longer exists.
    Keys on x and y are then every allowed direction, so no key is merged and no
    path is named; judged on the coordinates as read, the warning named z
    (``phases.0.atoms.3.dof.2``), which the table lacks and which
    ``Refinement.hold`` refuses (PR #1627, round 6)."""
    o2 = _keyed([0.02, 0, 0, 0, 0, 0], "0110100000")
    diags: list[Diagnostic] = []
    s = jana.to_structure(
        jana.read_jana(write_set(tmp_path, m40=m40(o2_adp=o2, o2_z=0.0002))),
        phase="Alpha", diagnostics=diags)
    assert "SITE_TWINS_MERGED" in _codes(diags)
    assert s.phases[0].atoms[3].z.value == 0.0
    assert "JANA_REFINE_KEY_MERGED" not in _codes(diags)
    # the same site left at 0.23, keyed the same way, is the merge warning
    kept: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, stem="b", m40=m40(o2_adp=o2))),
                      phase="Alpha", diagnostics=kept)
    assert "JANA_REFINE_KEY_MERGED" in _codes(kept)


def test_a_merge_onto_a_special_position_names_only_paths_the_table_has(tmp_path):
    """Keyed on x alone, the moved site still leaves y held by the Jana run, and
    the path named for it is a row ``ParameterTable`` carries."""
    o2 = _keyed([0.02, 0, 0, 0, 0, 0], "0100100000")
    diags: list[Diagnostic] = []
    s = jana.to_structure(
        jana.read_jana(write_set(tmp_path, m40=m40(o2_adp=o2, o2_z=0.0002))),
        phase="Alpha", diagnostics=diags)
    (warn,) = [d for d in diags if d.code == "JANA_REFINE_KEY_MERGED"]
    assert warn.where == ["phases.0.atoms.3.dof.1"]
    assert "O2 coordinates: y (phases.0.atoms.3.dof.1)" in warn.message
    ref = rx.Refinement(s, rx.Instrument.constant_wavelength_neutron(1.0))
    assert ref.hold(warn.where) == ["phases.0.atoms.3.dof.1"]


def test_held_directions_counts_a_tied_direction_keyed_through_any_member():
    """x, x, z: a key on x alone keys the tied x/y direction; on x and nothing
    else of x, y, z, the held direction is z."""
    basis = [[1, 1, 0], [0, 0, 1]]
    assert jana.held_directions(basis, (True, False, True), ("x", "y", "z")) == []
    assert jana.held_directions(basis, (True, False, False), ("x", "y", "z")) == [(1, "z")]
    assert jana.held_directions(basis, (False, False, True), ("x", "y", "z")) == [(0, "x/y")]
    assert jana.held_directions(basis, (False, False, False), ("x", "y", "z")) == []
    assert jana.held_directions([], (True, True, True), ("x", "y", "z")) == []


def test_a_tied_tensor_keyed_on_one_member_of_each_tie_is_no_merge(tmp_path):
    """Mg1 on 2c of P6_3/mmc: U22 and U12 follow U11. Keys on U11 and U33 key
    both allowed directions, so the earlier per-component test's merge report
    (U22 and U12 unkeyed) was false."""
    path = _p63mmc_set(tmp_path, (0.012347, 0.012347, 0.015, 0.0061735, 0, 0))
    text = path.with_suffix(".m40").read_text(encoding="utf-8")
    path.with_suffix(".m40").write_text(text.replace("0000111100", "0000101000"),
                                        encoding="utf-8")
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(path), diagnostics=diags)
    assert "JANA_REFINE_KEY_MERGED" not in _codes(diags)


def test_a_zero_cell_length_is_refused_naming_the_file(tmp_path):
    """U_eq's Cholesky factor of the metric raised LinAlgError outside the guard."""
    text = m41(two_phase=False).replace(
        _keyed([8.11, 9.21, 4.31, 90, 90, 90], "111000"),
        _keyed([8.11, 0.0, 4.31, 90, 90, 90], "111000"))
    model = jana.read_jana(write_set(tmp_path, m41=text, two_phase=False))
    with pytest.raises(jana.JanaError, match=r"syn\.m50"):
        jana.to_structure(model)


def test_a_build_says_each_kind_under_its_own_code(tmp_path):
    """The action is a warning; fixed keys, repairs and the seeded scale are
    infos of their own; JANA_NOT_CARRIED holds only what is left."""
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(write_set(tmp_path)), phase=1, diagnostics=diags)
    assert _codes(diags) == ["JANA_PRINTED_DIGIT_REPAIRED", "JANA_SCALE_NOT_COMPARABLE"]
    repaired = _info(diags, "JANA_PRINTED_DIGIT_REPAIRED")
    assert "ai of Na1, Cl1 read as fully occupied" in repaired.message
    assert repaired.where == ["phases.0.atoms.0.occ", "phases.0.atoms.1.occ"]


def test_clauses_that_read_the_same_on_every_file_are_cut(tmp_path):
    """The .m50 cell against the .m41's, stated f' and f'', the volume
    fractions and the .m41 sections on the model fire on every such file."""
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(write_set(tmp_path)), phase="Alpha",
                      diagnostics=diags)
    text = " ".join(d.message for d in diags)
    for clause in (".m50 cell", "f'", "volume fractions", "Gaussian parameters",
                   "stay on the model"):
        assert clause not in text
    assert "JANA_NOT_CARRIED" not in _codes(diags)
    with_neutron = m50(extra_phase="fneutron 5.8")
    diags = []
    jana.to_structure(jana.read_jana(write_set(tmp_path, stem="n", m50=with_neutron)),
                      phase="Alpha", diagnostics=diags)
    assert "fneutron" in _info(diags).message and "f'" not in _info(diags).message


def _p1_set(tmp_path, refine: str = "autkeys 0"):
    """One Zn on the general position of P1, a polar group, keyed on x and y only."""
    text50 = "\n".join(
        ["title polar", "lambda 1.5406 radtype 1", "-" * 40,
         "cell 4.1 5.2 6.3 90 90 90", "spgroup P1 1 1", "lattice P",
         "symmetry x y z", "atom Zn", "end", "*" * 60, "refine", refine, "end"]) + "\n"
    text40 = "\n".join([
        "    1    0    0    0",
        _keyed([1.0, 0, 0, 0, 0, 0], "100000"), _num(0.0),
        _keyed([0] * 6, "000000"), _keyed([0] * 6, "000000"),
        "Zn1       1  1     " + "".join(_num(v) for v in (1.0, 0.11, 0.27, 0.23)),
        _keyed([0.02, 0, 0, 0, 0, 0], "0110100000")]) + "\n"
    text41 = "\n".join([
        "bckgtype 1 bckgnum 3", "end", "*" * 60,
        "# Cell parameters - a,b,c,alpha,beta,gamma",
        _keyed([4.1, 5.2, 6.3, 90, 90, 90], "111000")]) + "\n"
    return write_set(tmp_path, m50=text50, m40=text40, m41=text41, two_phase=False)


def test_a_merge_in_a_polar_group_names_the_origin_and_offers_it(tmp_path):
    """P1's origin floats along every axis, so a coordinate left without a key
    can be what fixed it: the sentence and the verb are offered here, and only
    here (the Pbam case above is silent on both)."""
    diags: list[Diagnostic] = []
    jana.to_structure(jana.read_jana(_p1_set(tmp_path)), diagnostics=diags)
    warn = _info(diags, "JANA_REFINE_KEY_MERGED")
    assert "Zn1 coordinates: z (phases.0.atoms.0.dof.2)" in warn.message
    assert "The group is polar" in warn.message and "Phase.floating_origin" in warn.message
    assert ", or set Phase.floating_origin" in warn.suggestion


def test_the_merge_warning_holds_whether_or_not_autkeys_is_stated(tmp_path):
    """Without ``autkeys 0`` the keys may not be what the Jana run held, so the
    warning says the named directions carry no key, never that the run held them."""
    for refine in ("autkeys 0", "autkeys 1", ""):
        diags: list[Diagnostic] = []
        path = write_set(tmp_path, stem="a" + str(len(refine)),
                         m50=m50(refine=refine),
                         m40=m40(o2_adp=_keyed([0.02, 0, 0, 0, 0, 0], "0110100000")))
        jana.to_structure(jana.read_jana(path), phase="Alpha", diagnostics=diags)
        warn = _info(diags, "JANA_REFINE_KEY_MERGED")
        assert "carry no Jana key and will refine" in warn.message, refine
        assert "the Jana run held" not in warn.message, refine


# --------------------------------------------------------------- defect review (PR #1627)

def _swap(text: str, old: str, new: str) -> str:
    """``text`` with its one ``old`` replaced: a fixture that drifts fails here."""
    assert text.count(old) >= 1, old
    return text.replace(old, new, 1)


def _build(tmp_path, stem="syn", phase="Alpha", **kw):
    diags: list[Diagnostic] = []
    model = jana.read_jana(write_set(tmp_path, stem=stem, **kw), diagnostics=diags)
    return jana.to_structure(model, phase=phase, diagnostics=diags).phases[0], diags


def test_a_nonzero_overall_temperature_factor_is_refused(tmp_path):
    """It changes every atom's U and was dropped with no word."""
    lines = m40().split("\n")
    lines[3] = _num(1.5)
    model = jana.read_jana(write_set(tmp_path, m40="\n".join(lines)))
    assert model.overall_temperature == 1.5
    with pytest.raises(jana.JanaError, match=r"syn\.m40: a nonzero overall temperature"):
        jana.to_structure(model, phase="Alpha")


def test_nonzero_extinction_is_refused(tmp_path):
    """io/CLAUDE.md: a value at the identity is dropped and said, any other refused."""
    lines = m40().split("\n")
    lines[4] = _keyed([0.5, 0, 0, 0, 0, 0], "100000")
    model = jana.read_jana(write_set(tmp_path, m40="\n".join(lines)))
    with pytest.raises(jana.JanaError, match=r"syn\.m40: nonzero extinction parameters \(0\.5\)"):
        jana.to_structure(model, phase="Alpha")
    lines[4] = _keyed([0] * 6, "100000")
    _, diags = _build(tmp_path, stem="b", m40="\n".join(lines))
    assert "keys on extinction parameters that are zero" in _info(diags).message


def test_a_phase_with_no_atoms_is_refused_by_name(tmp_path):
    """A header counting none built a phase that scatters nothing."""
    rows = m40().split("\n")
    rows[1] = "    0    0    0    0"
    text = "\n".join(rows[:-5]) + "\n"
    model = jana.read_jana(write_set(tmp_path, m40=text))
    with pytest.raises(jana.JanaError, match="phase 'NaCl' has no atoms"):
        jana.to_structure(model, phase="NaCl")


def test_a_cell_the_m41_does_not_state_is_the_m50s_held_and_said(tmp_path):
    head, a, b = m41().split("### phase ")
    a = "\n".join(line for i, line in enumerate(a.split("\n")) if i not in (1, 2))
    s, diags = _build(tmp_path, m41="### phase ".join([head, a, b]))
    assert s.cell.a.value == 8.1 and not s.cell.a.vary
    assert ".m50 cell is taken and held" in _info(diags).message


def test_two_phases_of_one_name_are_refused(tmp_path):
    """Matched by name, both took the first .m41 block's cell."""
    with pytest.raises(jana.JanaError, match="2 phases are named 'Alpha'"):
        jana.read_jana(write_set(tmp_path, m50=_swap(m50(), "phase NaCl", "phase Alpha")))


def test_a_named_block_at_another_phases_position_is_refused(tmp_path):
    """With one phase unnamed the blocks go by position, which a name can contradict."""
    unnamed = _swap(m50(), "phase NaCl", "phase")
    assert len(jana.read_jana(write_set(tmp_path, m50=unnamed)).phases) == 2
    head, a, b = m41().split("### phase ")
    with pytest.raises(jana.JanaError, match="block 1 is named 'NaCl', but phase 1"):
        jana.read_jana(write_set(tmp_path, stem="b", m50=unnamed,
                                 m41="### phase ".join([head, b, a])))


@pytest.mark.parametrize("symbol", ["Pb'am'", "Pbam1'", "Pbam.1'", "P_cbam"])
def test_a_magnetic_symbol_is_refused(tmp_path, symbol):
    with pytest.raises(jana.JanaError, match="magnetic space-group symbol"):
        jana.read_jana(write_set(tmp_path, m50=_swap(m50(), "spgroup Pbam", f"spgroup {symbol}")))


def test_a_symbol_the_operators_contradict_is_refused(tmp_path):
    text = _swap(m50(), "spgroup Pbam 55 3", "spgroup Fm-3m 55 3")
    with pytest.raises(jana.JanaError, match=r"symbol 'Fm-3m' \(No. 225\) but its operators"):
        jana.to_structure(jana.read_jana(write_set(tmp_path, m50=text)), phase=0)


def test_a_centring_nothing_states_or_checks_is_refused(tmp_path):
    """NaCl without its lattice and spgroup lines built as Pm-3m."""
    text = _swap(_swap(m50(), "lattice F\n", ""), "spgroup Fm-3m 225 7\n", "")
    with pytest.raises(jana.JanaError, match="its centring is not established"):
        jana.to_structure(jana.read_jana(write_set(tmp_path, m50=text)), phase="NaCl")
    # a stated number is the check: Pbam's reads, Fm-3m's contradicts
    s, _ = _build(tmp_path, stem="b", m50=_swap(m50(), "lattice P\n", ""))
    assert gemmi.SpaceGroup(s.space_group).number == 55
    text = _swap(m50(), "lattice F\n", "")
    with pytest.raises(jana.JanaError, match="its operators are"):
        jana.to_structure(jana.read_jana(write_set(tmp_path, stem="c", m50=text)), phase="NaCl")


@pytest.mark.parametrize("line", [
    "equation:x[O1]=x[O2]", "restric: O1 1", "restrict O1 1", "eq x[O1]=x[O2]",
    "fi xyz O1", "cycles 10 fixed xyz O1", "damp 1 restric O1 1",
])
def test_a_constraint_is_reported_wherever_and_however_it_is_written(tmp_path, line):
    diags: list[Diagnostic] = []
    model = jana.read_jana(write_set(tmp_path, m50=m50(refine=f"autkeys 0\n{line}")),
                           diagnostics=diags)
    assert model.constraints == [line]
    assert _codes(diags) == ["JANA_CONSTRAINTS_NOT_CARRIED"]


def test_a_constraint_after_autkeys_on_its_line_is_reported(tmp_path):
    model = jana.read_jana(write_set(tmp_path, m50=m50(refine="autkeys 0 restric O1 1")))
    assert model.autkeys == 0 and model.constraints == ["autkeys 0 restric O1 1"]


def test_an_element_named_on_a_refine_line_is_no_constraint(tmp_path):
    """``Re`` and ``Eq`` past the line's head are arguments, not ``restric``/``equation``."""
    model = jana.read_jana(write_set(tmp_path, m50=m50(refine="autkeys 0\ncycles 10 Re")))
    assert model.constraints == []


@pytest.mark.parametrize("text, match", [
    ("refine\nautkeys 0\nrestric O1 1\n", "has no 'end'"),
    ("fourier\nrefine\nautkeys 0\nrestric O1 1\nend\n", "starts inside the section"),
    ("end\nrefine\nautkeys 0\nend\n", "'end' that closes no"),
])
def test_a_control_section_not_opened_and_closed_is_refused(tmp_path, text, match):
    """Each lost REFINE's constraints, and blamed the file for stating no autkeys."""
    head = m50().split("refine\n")[0]
    with pytest.raises(jana.JanaError, match=match):
        jana.read_jana(write_set(tmp_path, m50=head + text))


def test_an_atom_the_header_does_not_count_is_refused(tmp_path):
    """A header of 1 for NaCl's two atoms dropped Cl1 as an 's.u. line'."""
    text = _swap(m40(), "    2    0    0    0", "    1    0    0    0")
    with pytest.raises(jana.JanaError, match="atom 'Cl1' follows the 5 atom"):
        jana.read_jana(write_set(tmp_path, m40=text))
    # an s.u. block laid out like the atoms it repeats is not a new atom
    again = m40() + "\n".join(m40().split("\n")[-3:-1]) + "\n"
    assert jana.read_jana(write_set(tmp_path, stem="b", m40=again)).m40_trailing == 2


@pytest.mark.parametrize("adp, keys", [([0.02, 0.5, 0, 0, 0, 0], "0000100000"),
                                       ([0.02, 0, 0, 0, 0, 0], "0000110000")])
def test_an_isotropic_atom_stating_a_tensor_is_refused(tmp_path, adp, keys):
    with pytest.raises(jana.JanaError, match="'O2' is isotropic"):
        jana.read_jana(write_set(tmp_path, m40=m40(o2_adp=_keyed(adp, keys))))


def test_a_missing_type_column_is_refused(tmp_path):
    """``1.000000`` read as type 1 and an ai of .000000: an absent atom."""
    text = _swap(m40(), "O2        3  1     ", "O2        3        ")
    with pytest.raises(jana.JanaError, match="not an atom line"):
        jana.read_jana(write_set(tmp_path, m40=text))


def test_a_key_digit_other_than_0_and_1_is_refused(tmp_path):
    adp = _keyed([0.02, 0, 0, 0, 0, 0], "0222200000")
    with pytest.raises(jana.JanaError, match="a key is 1"):
        jana.read_jana(write_set(tmp_path, m40=m40(o2_adp=adp)))


def test_keys_only_on_a_symmetry_fixed_component_free_nothing(tmp_path):
    """Ti1 on 4g (x, y, 0) keyed on z and U13: both are fixed there, and
    freeing x, y and the four allowed U^ij went unreported."""
    adp = _keyed([0.011, 0.012, 0.013, 0.001, 0, 0], "0001000010")
    s, diags = _build(tmp_path, m40=m40(ti_adp=adp))
    ti = s.atoms[1]
    assert not ti.x.vary and not ti.y.vary and not ti.aniso.u11.vary
    assert "Ti1" in _info(diags, "JANA_COORDINATES_SYMMETRY_FIXED").message


def test_a_moved_site_keyed_only_on_what_its_position_fixes_is_held(tmp_path):
    """O2 at z = 0.0002 is moved to 4g; a key on z alone names no direction there."""
    adp = _keyed([0.02, 0, 0, 0, 0, 0], "0001100000")
    s, diags = _build(tmp_path, m40=m40(o2_adp=adp, o2_z=0.0002))
    assert "SITE_TWINS_MERGED" in _codes(diags)
    assert not any(p.vary for p in (s.atoms[3].x, s.atoms[3].y, s.atoms[3].z))
    assert "O2" in _info(diags, "JANA_COORDINATES_SYMMETRY_FIXED").message


def test_an_ai_printed_zero_is_an_absent_atom(tmp_path):
    """0.0 on Fm-3m's 4a stands for up to 0.05, and 48 x 0.05 covers a full site."""
    text = m40()
    for name, i in (("Na1", 1), ("Cl1", 2)):
        x = 0.0 if i == 1 else 0.5
        text = _swap(text, f"{name}       {i}  1     " + _num(1 / 48) + _num(x),
                     f"{name}       {i}  1     " + "      0.0" + _num(x))
    s, diags = _build(tmp_path, phase="NaCl", m40=text)
    assert [a.occ.value for a in s.atoms] == [0.0, 0.0]
    assert "JANA_PRINTED_DIGIT_REPAIRED" not in _codes(diags)


def test_a_cell_key_on_a_tied_axis_frees_the_axis_it_follows(tmp_path):
    """Cubic NaCl keyed on b alone kept a, the table's one free length, held."""
    text = _swap(m41(), _keyed([5.641, 5.641, 5.641, 90, 90, 90], "100000"),
                 _keyed([5.641, 5.641, 5.641, 90, 90, 90], "010000"))
    s, _ = _build(tmp_path, phase="NaCl", m41=text)
    assert s.cell.a.vary


def test_labels_a_phase_cannot_hold_are_renamed_and_said(tmp_path):
    """The rename every project reader makes, and paths that follow the atom."""
    text = _swap(_swap(m40(), "O1        3", "O(1)      3"), "O2        3", "O(1)      3")
    text = _swap(text, "0111100000", "0110100000")  # the second O(1): z unkeyed
    s, diags = _build(tmp_path, m40=text)
    assert len({a.label for a in s.atoms}) == 4
    assert _info(diags, "ATOM_LABELS_RENAMED").where == [
        "phases.0.atoms.2.label", "phases.0.atoms.3.label"]
    (warn,) = [d for d in diags if d.code == "JANA_REFINE_KEY_MERGED"]
    assert warn.where == ["phases.0.atoms.3.dof.2"]
    assert s.atoms[3].label + " coordinates: z" in warn.message


@pytest.mark.parametrize("symbol", ["Ba+2", "Xq"])
def test_an_atom_type_without_a_form_factor_is_refused(tmp_path, symbol):
    """It built, and failed at the first calculation naming no file."""
    text = _swap(m50(), "atom Ba\n", f"atom {symbol}\n")
    model = jana.read_jana(write_set(tmp_path, m50=text))
    with pytest.raises(jana.JanaError, match=f"atom type '{re.escape(symbol)}' is not"):
        jana.to_structure(model, phase="Alpha")


@pytest.mark.parametrize("title", ["# Cell Parameters - a,b,c", "# cell parameters: a,b,c"])
def test_the_cell_section_is_found_however_its_title_is_written(tmp_path, title):
    text = m41().replace("# Cell parameters - a,b,c,alpha,beta,gamma", title)
    s, _ = _build(tmp_path, m41=text)
    assert s.cell.a.value == 8.11


def test_a_cell_section_no_phase_or_two_sections_claim_is_refused(tmp_path):
    cell = "# Cell parameters - a,b,c,alpha,beta,gamma\n" \
        + _keyed([8.0, 9.0, 4.0, 90, 90, 90], "000000") + "\n"
    common = _swap(m41(), "### phase Alpha", cell + "### phase Alpha")
    with pytest.raises(jana.JanaError, match="before the first '### phase'"):
        jana.read_jana(write_set(tmp_path, m41=common))
    twice = _swap(m41(), "# Gaussian", cell.replace(" - a,b", " - a, b") + "# Gaussian")
    with pytest.raises(jana.JanaError, match="a second cell section"):
        jana.read_jana(write_set(tmp_path, stem="b", m41=twice))


@pytest.mark.parametrize("token", ["1.0E-99999999999999999999", "1.0E99999999999999999999"])
def test_an_exponent_out_of_range_is_refused_naming_the_file(tmp_path, token):
    line = f"O2        3  1     {token} 0.110000 0.270000 0.230000"
    text = m40()
    old = next(t for t in text.split("\n") if t.startswith("O2"))
    with pytest.raises(jana.JanaError, match=r"syn\.m40"):
        jana.read_jana(write_set(tmp_path, m40=_swap(text, old, line)))


def test_a_path_or_phase_that_names_nothing_is_a_jana_error(tmp_path):
    for path in ("", ".", "/"):
        with pytest.raises(jana.JanaError, match="names no file"):
            jana.read_jana(path)
    model = jana.read_jana(write_set(tmp_path))
    for phase in (1.5, True):
        with pytest.raises(jana.JanaError, match="neither a phase's name nor its index"):
            jana.to_structure(model, phase=phase)


def test_byte_order_and_end_of_file_marks_are_not_content(tmp_path):
    path = write_set(tmp_path)
    for suffix in (".m50", ".m40", ".m41"):
        p = path.with_suffix(suffix)
        p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes() + b"\x1a")
    model = jana.read_jana(path)
    assert model.title == "synthetic WP-1314 set" and model.m40_trailing == 0
    path.write_text(m50(), encoding="utf-16")
    with pytest.raises(jana.JanaError, match="UTF-16"):
        jana.read_jana(path)


@pytest.mark.parametrize("old, new", [("cell 8.1 ", "cell 8_1.0 "), ("radtype 1", "radtype 1_0")])
def test_an_underscore_inside_a_number_is_refused(tmp_path, old, new):
    with pytest.raises(jana.JanaError, match="unreadable value"):
        jana.read_jana(write_set(tmp_path, m50=_swap(m50(), old, new)))
