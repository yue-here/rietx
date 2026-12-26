"""The ``.pcr`` multi-pattern (``NPATT``) layout, constant wavelength (WP-2058 F3).

The layout is the July 2001 manual's (Rodríguez-Carvajal, *An Introduction to
the Program FullProf 2000*, pp. 65-110), checked line by line against a public
joint neutron and X-ray file a later FullProf wrote (``enhantica/edi``'s
``pd-neut-xray-cwl_pbso4-d1a-lab/fit.pcr``, BSD-3). The fixture below keeps
that file's line layout and carries synthetic numbers.

The central check is a **twin**: each pattern of the joint file, built with
``to_structure(model, dataset=N)``, must equal the single-pattern file that
pattern would be, read alone. Every other case is a planted value the reader
does not read, refused by name.
"""

import pytest

from rietx.io.projects.fullprof import (
    FullProfPcrError,
    read_fullprof_pcr,
    to_structure,
)

#: PbSO4 in Pnma (Pb, S, O1, O2 on 4c, O3 on 8d, so Occ 0.5 and 1.0) and Cu
#: in Fm-3m (4a, Occ 4/192). Codewords on the atoms are shared by every
#: pattern, as the atoms are.
_PBSO4_SITES = """\
P n m a                 <--Space group symbol
!Atom Typ X Y Z Biso Occ In Fin N_t Spc /Codes
Pb PB 0.18800 0.25000 0.16700 1.40000 0.50000 0 0 0 0
171.00 0.00 181.00 191.00 0.00
S S 0.06300 0.25000 0.68400 0.40000 0.50000 0 0 0 0
0.00 0.00 0.00 0.00 0.00
O1 O 0.90800 0.25000 0.59500 1.90000 0.50000 0 0 0 0
0.00 0.00 0.00 0.00 0.00
O2 O 0.19400 0.25000 0.54300 1.50000 0.50000 0 0 0 0
0.00 0.00 0.00 0.00 0.00
O3 O 0.08100 0.02700 0.80900 1.30000 1.00000 0 0 0 0
0.00 0.00 0.00 0.00 0.00
"""

_CU_SITES = """\
F m -3 m                <--Space group symbol
!Atom Typ X Y Z Biso Occ In Fin N_t Spc /Codes
Cu CU 0.00000 0.00000 0.00000 0.60000 0.02083 0 0 0 0
0.00 0.00 0.00 0.00 0.00
"""


def _profile(scale, scale_code, widths, cell, cell_codes, pattern, name):
    return f"""\
! Profile Parameters for Pattern # {pattern} Phase {name}
! Scale Shape1 Bov Str1 Str2 Str3 Strain-Model
{scale} 0.50000 0.00000 0.00000 0.00000 0.00000 0
{scale_code} 0.00 0.00 0.00 0.00 0.00
! U V W X Y GauSiz LorSiz Size-Model
{widths} 0.00000 0.00000 0.00000 0.00000 0
0.00 0.00 0.00 0.00 0.00 0.00 0.00
! a b c alpha beta gamma
{cell}
{cell_codes}
! Pref1 Pref2 Asy1 Asy2 Asy3 Asy4
0.00000 0.00000 0.00000 0.00000 0.00000 0.00000
0.00 0.00 0.00 0.00 0.00 0.00
"""


#: Pattern 1 is neutron (Job 1, three background points), pattern 2 X-ray
#: (Job 0, a six-term polynomial on LINE 17 after its zero line). PbSO4
#: contributes to both, Cu to pattern 2 only. The cell carries the same
#: codewords in both patterns, as the PbSO4 file's does.
_P1 = dict(job=1, nba=3, lam="1.91000 1.91000 0.00000 82.700 60.000 0.0000 0.0000 180.000 0.0000 0.0000",
           span="10.000 0.05000 155.450 0.000 0.000",
           points="11.0000 200.00 11.00\n70.0000 205.00 21.00\n153.0000 210.00 31.00\n",
           zero="0.01000 41.00 0.00000 0.00 0.00000 0.00 0.00000 0.00 0", coeffs="",
           pbso4=_profile("1.50000", "61.00", "0.20000 -0.50000 0.40000",
                          "8.48000 5.40000 6.96000 90.00000 90.00000 90.00000",
                          "81.00 91.00 101.00 0.00 0.00 0.00", 1, "PbSO4"),
           cu=None, rng="10.000 155.450 {p}")
_P2 = dict(job=0, nba=0, lam="1.54056 1.54439 0.50000 87.500 96.000 0.8000 0.0000 180.000 0.0000 0.0000",
           span="15.000 0.02500 160.000 0.000 0.000", points="",
           zero="-0.02000 51.00 0.00000 0.00 0.00000 0.00 0.00000 0.00 0",
           coeffs=("120.000 -3.000 0.500 0.000 0.000 0.000\n"
                   "111.00 121.00 0.00 0.00 0.00 0.00\n"),
           pbso4=_profile("0.00050", "131.00", "0.02000 -0.02000 0.00800",
                          "8.48000 5.40000 6.96000 90.00000 90.00000 90.00000",
                          "81.00 91.00 101.00 0.00 0.00 0.00", 2, "PbSO4"),
           cu=_profile("0.00020", "141.00", "0.01000 -0.01000 0.00500",
                       "3.61500 3.61500 3.61500 90.00000 90.00000 90.00000",
                       "151.00 0.00 0.00 0.00 0.00 0.00", 2, "Cu"),
           rng="15.000 160.000 {p}")


def _joint(*, npatt="NPATT 2 1 1", w_pat="W_PAT 1.0 1.0", extra4="0 0",
           extra193="0 0", brind="1.0", jbt_pbso4="0", jcontr_cu="0 1",
           ranges=None, flags_pbso4="0 0 0.0 0 0", line191="", line20="") -> str:
    """The joint file. Keyword arguments plant one field each.

    ``flags_pbso4`` is PbSO4's ``Str Furth ATZ Nvk More``, ``line191`` its LINE
    19-1 and ``line20`` its LINES 20 to 21-2, each written where the manual puts
    it (pp. 88 and 94)."""
    def control(p):
        return f"{p['job']} 5 {p['nba']} 0 0 0 0 0 0 0 0 0 {extra4}".rstrip()

    def per_pattern(npr_line, pr_line):
        return f"{npr_line}\n{pr_line}\n"

    pbso4_19 = "".join(
        per_pattern(f"! Irf Npr Jtyp Nsp_Ref Ph_Shift for Pattern# {k}\n0 5 {p['job']} {extra193}".rstrip(),
                    f"! Pr1 Pr2 Pr3 Brind Rmua Rmub Rmuc for Pattern# {k}\n0.0 0.0 1.0 {brind if k == 1 else '1.0'} 0.0 0.0 0.0")
        for k, p in ((1, _P1), (2, _P2)))
    flags = [int(x) for x in jcontr_cu.split()]
    cu_19 = "".join(
        per_pattern(f"0 5 {p['job']} {extra193}".rstrip(), "0.0 0.0 1.0 1.0 0.0 0.0 0.0")
        for p, on in zip((_P1, _P2), flags, strict=True) if on)
    cu_blocks = "".join(
        p["cu"] or _profile("0.00020", "0.00", "0.01000 -0.01000 0.00500",
                            "3.61500 3.61500 3.61500 90.00000 90.00000 90.00000",
                            "151.00 0.00 0.00 0.00 0.00 0.00", 1, "Cu")
        for p, on in zip((_P1, _P2), flags, strict=True) if on)
    if ranges is None:
        ranges = (_P1["rng"].format(p=1), _P2["rng"].format(p=2))
    return (
        "COMM joint neutron and X-ray\n"
        f"{npatt}\n{w_pat}\n"
        "!Nph Dum Ias Nre Cry Opt Aut\n2 0 0 0 0 1 1\n"
        "!Job Npr Nba Nex Nsc Nor Iwg Ilo Res Ste Uni Cor Anm Int\n"
        f"{control(_P1)} !-> Patt#: 1\n{control(_P2)} !-> Patt#: 2\n"
        "!File names of data(patterns) files\nneutron.dat\nxray.dat\n"
        "!Mat Pcr NLI Rpa Sym Sho\n0 2 0 1 1 1\n"
        "!Ipr Ppl Ioc Ls1 Ls2 Ls3 Prf Ins Hkl Fou Ana\n"
        "2 2 1 0 4 0 2 10 0 0 1 !-> Patt#: 1\n2 2 1 0 4 0 2 10 0 0 1 !-> Patt#: 2\n"
        f"! Lambda1 Lambda2 Ratio Bkpos Wdt Cthm muR AsyLim Rpolarz 2nd-muR for Pattern# 1\n{_P1['lam']}\n"
        f"! Lambda1 Lambda2 Ratio Bkpos Wdt Cthm muR AsyLim Rpolarz 2nd-muR for Pattern# 2\n{_P2['lam']}\n"
        "!NCY Eps R_at R_an R_pr R_gl\n200 0.1 0.2 0.2 0.2 0.2\n"
        f"! Range minimum step maximum for Pattern# 1\n{_P1['span']}\n"
        f"! Range minimum step maximum for Pattern# 2\n{_P2['span']}\n"
        f"!2Theta/TOF/E(Kev) Background for Pattern# 1\n{_P1['points']}"
        "! Excluded regions (LowT HighT) for Pattern# 1\n"
        "! Excluded regions (LowT HighT) for Pattern# 2\n"
        "15 !Number of refined parameters\n"
        f"! Zero Code SyCos Code SySin Code Lambda Code MORE -> Patt# 1\n{_P1['zero']}\n{_P1['coeffs']}"
        f"! Zero Code SyCos Code SySin Code Lambda Code MORE -> Patt# 2\n{_P2['zero']}\n"
        f"! Background coefficients/codes for Pattern# 2\n{_P2['coeffs']}"
        "!  Data for PHASE number:   1  ==> Current R_Bragg for Pattern#  1:     6.79\n"
        "!  Data for PHASE number:   1  ==> Current R_Bragg for Pattern#  2:     5.46\n"
        "PbSO4\n!Nat Dis Ang Jbt Isy Str Furth ATZ Nvk More\n"
        f"5 0 0 {jbt_pbso4} 0 {flags_pbso4}\n{line191}"
        f"!Contributions (0/1) of this phase to the patterns\n1 1\n{pbso4_19}"
        f"{line20}{_PBSO4_SITES}{_P1['pbso4']}{_P2['pbso4']}"
        "!  Data for PHASE number:   2  ==> Current R_Bragg for Pattern#  2:     3.10\n"
        "Cu\n!Nat Dis Ang Jbt Isy Str Furth ATZ Nvk More\n1 0 0 0 0 0 0 0.0 0 0\n"
        f"!Contributions (0/1) of this phase to the patterns\n{jcontr_cu}\n{cu_19}"
        f"{_CU_SITES}{cu_blocks}"
        "! 2Th1/TOF1 2Th2/TOF2 Pattern to plot\n" + "\n".join(ranges) + "\n")


def _twin(p: dict, phases: list[tuple[str, str, str, str]], *, str_=0,
          line191="", line20="") -> str:
    """The single-pattern file pattern ``p`` would be: LINE 4 and LINE 7 in
    their nineteen- and seventeen-field forms, LINE 9 with the range on it, and
    each phase's LINE 19 in its fifteen-field form. ``phases`` is (name, sites,
    profile, R_Bragg) per phase. ``str_``, ``line191`` (with ``More`` 1) and
    ``line20`` are the first phase's, as in :func:`_joint`."""
    blocks = "".join(
        f"!  Data for PHASE number:   {i + 1}  ==> Current R_Bragg for Pattern#  1:     {rb}\n"
        f"{name}\n! Nat Dis Ang Pr1 Pr2 Pr3 Jbt Irf Isy Str Furth ATZ Nvk Npr More\n"
        f"{sites.count(chr(10)) // 2 - 1} 0 0 0.0 0.0 1.0 0 0 0 "
        f"{0 if i else str_} 0 0.0 0 5 {int(not i and line191 != '')}\n"
        f"{'' if i else line191 + line20}{sites}{profile}"
        for i, (name, sites, profile, rb) in enumerate(phases))
    return (
        "COMM twin\n"
        "! Job Npr Nph Nba Nex Nsc Nor Dum Iwg Ilo Ias Res Ste Nre Cry Uni Cor Opt Aut\n"
        f"{p['job']} 5 {len(phases)} {p['nba']} 0 0 0 0 0 0 0 0 0 0 0 0 0 1 1\n"
        "! Ipr Ppl Ioc Mat Pcr Ls1 Ls2 Ls3 NLI Prf Ins Rpa Sym Hkl Fou Sho Ana\n"
        "2 2 1 0 2 0 4 0 0 2 10 1 1 0 0 1 1\n"
        f"! Lambda line\n{p['lam']}\n"
        f"! NCY Eps R_at R_an R_pr R_gl Thmin Step Thmax PSD Sent0\n200 0.1 0.2 0.2 0.2 0.2 {p['span']}\n"
        f"{p['points']}15 !Number of refined parameters\n{p['zero']}\n{p['coeffs']}"
        f"{blocks}! 2Th1/TOF1 2Th2/TOF2 Pattern to plot\n{p['rng'].format(p=1)}\n")


def _write(tmp_path, name: str, text: str):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def _twins(tmp_path):
    one = _twin(_P1, [("PbSO4", _PBSO4_SITES, _P1["pbso4"], "6.79")])
    two = _twin(_P2, [("PbSO4", _PBSO4_SITES, _P2["pbso4"], "5.46"),
                      ("Cu", _CU_SITES, _P2["cu"], "3.10")])
    return _write(tmp_path, "one.pcr", one), _write(tmp_path, "two.pcr", two)


def _build(path, **kw):
    diagnostics: list = []
    structure = to_structure(read_fullprof_pcr(path), diagnostics=diagnostics, **kw)
    return structure.model_dump(mode="json"), sorted(d.code for d in diagnostics)


# ------------------------------------------------------------------ the twin


def test_each_pattern_builds_to_its_single_pattern_twin(tmp_path):
    """The central check: pattern N of the joint file is the single-pattern
    file it would be. Same Structure, same diagnostics."""
    joint = _write(tmp_path, "joint.pcr", _joint())
    for dataset, twin in enumerate(_twins(tmp_path)):
        assert _build(joint, dataset=dataset) == _build(twin)


def test_each_pattern_reads_to_its_twins_model(tmp_path):
    """Below the Structure: every split line merged back to the single-pattern
    table, and the phases JCONTR names, with their R_Bragg comments."""
    model = read_fullprof_pcr(_write(tmp_path, "joint.pcr", _joint()))
    assert model.pattern_flags == (1, 1)
    assert model.pattern_weights == (1.0, 1.0)
    assert model.control["nph"] == 2 and model.phases == []
    for view, twin_path in zip(model.patterns, _twins(tmp_path), strict=True):
        twin = read_fullprof_pcr(twin_path)
        for name in ("control", "output", "pattern", "cycles", "background",
                     "background_coefficients", "zero_shift"):
            assert getattr(view, name) == getattr(twin, name), name
        assert [(p.name, p.r_bragg, p.cell, p.profile) for p in view.phases] == [
            (p.name, p.r_bragg, p.cell, p.profile) for p in twin.phases]
    assert [v.data_file for v in model.patterns] == ["neutron.dat", "xray.dat"]
    assert [p.contributes for p in model.patterns[1].phases] == [(1, 1), (0, 1)]
    assert [v.fitted_range for v in model.patterns] == [
        (10.0, 155.45, 1.0), (15.0, 160.0, 2.0)]


def test_the_manuals_shorter_lines_read_as_the_later_ones(tmp_path):
    """The July 2001 manual's LINE 4n has twelve fields and LINE 19-3 three;
    later files write thirteen (``corpus file 5``) or fourteen, and five, the
    extra ones 0. All read the same, and W_PAT is optional (LINE 3)."""
    long = _build(_write(tmp_path, "long.pcr", _joint()), dataset=1)
    short = _write(tmp_path, "short.pcr", _joint(extra4="", extra193="", w_pat=""))
    assert _build(short, dataset=1) == long
    assert _build(_write(tmp_path, "anm.pcr", _joint(extra4="0")), dataset=1) == long
    assert read_fullprof_pcr(short).pattern_weights is None


def test_one_pattern_needs_no_dataset(tmp_path):
    """NPATT 1 is the multi-pattern format holding one pattern (p. 66)."""
    text = _joint().replace("NPATT 2 1 1", "NPATT 1 1").replace("W_PAT 1.0 1.0", "W_PAT 1.0")
    # Drop pattern 2's lines, keeping pattern 1's in the same layout.
    text = _twin_free_single(text)
    structure, _ = _build(_write(tmp_path, "one.pcr", text))
    assert [p["name"] for p in structure["phases"]] == ["PbSO4"]


def _twin_free_single(text: str) -> str:
    """The joint fixture cut to pattern 1 alone, by line."""
    lines = text.split("\n")
    drop = {
        f"{_P2['job']} 5 {_P2['nba']} 0 0 0 0 0 0 0 0 0 0 0 !-> Patt#: 2", "xray.dat",
        "2 2 1 0 4 0 2 10 0 0 1 !-> Patt#: 2", _P2["lam"], _P2["span"], _P2["zero"],
        _P2["rng"].format(p=2)}
    out = [ln for ln in lines if ln not in drop]
    text = "\n".join(out).replace(_P2["coeffs"], "").replace(_P2["pbso4"], "")
    text = text.replace("!Contributions (0/1) of this phase to the patterns\n1 1\n",
                        "!Contributions (0/1) of this phase to the patterns\n1\n")
    start = text.index("! Irf Npr Jtyp Nsp_Ref Ph_Shift for Pattern# 2")
    end = text.index("P n m a")
    text = text[:start] + text[end:]
    # Cu contributes to pattern 2 only, so it leaves with it.
    cu = text.index("!  Data for PHASE number:   2")
    tail = text.index("! 2Th1/TOF1 2Th2/TOF2 Pattern to plot")
    text = text[:cu] + text[tail:]
    return text.replace("2 0 0 0 0 1 1\n", "1 0 0 0 0 1 1\n", 1)


# ------------------------------------------------ More = 1: LINES 19-1 to 21-2


#: LINE 19-1 in the multi-pattern form a later FullProf writes, and the same
#: phase's in the single-pattern form, which carries the per-pattern fields too.
_L191 = "!Jvi Jdi Hel Sol Mom Ter N_Domains\n{jvi} {jdi} 0 0 0 0 0\n"
_L191_ONE = ("!Jvi Jdi Hel Sol Mom Ter Brind RMua RMub RMuc Jtyp Nsp_Ref Ph_Shift "
             "N_Domains\n{jvi} {jdi} 0 0 0 0 1.0000 0.0 0.0 0.0 {jtyp} 0 0 0\n")
_L20 = "! Max_dst(dist) (angles) Bond-Valence Calc\n3.2000 3.1000 0\n"
_L20_BVS = ("! Max_dst(dist) (angles) Bond-Valence Calc\n3.2000 0.0000 BVS\n"
            "! N_cations N_anions Tolerance(%) / Name cations/ and Anions\n"
            "2 1 15.00\nPB+2 S+6\nO-2\n")
_MORE = "0 0 0.0 0 1"


@pytest.mark.parametrize("jvi, jdi, line20", [
    (0, 0, ""), (3, 1, ""), (0, 3, _L20), (1, 4, _L20_BVS)])
def test_a_phase_with_more_reads_to_its_single_pattern_twin(tmp_path, jvi, jdi, line20):
    """LINE 19-1 sits between LINE 19 and JCONTR, LINE 20 before the space
    group (manual pp. 88 and 94). Both choose printed output, so the Structure
    is the plain file's, and every field is on the model."""
    joint = _write(tmp_path, "joint.pcr", _joint(
        flags_pbso4=_MORE, line191=_L191.format(jvi=jvi, jdi=jdi), line20=line20))
    plain = _write(tmp_path, "plain.pcr", _joint())
    phases = {0: [("PbSO4", _PBSO4_SITES, _P1["pbso4"], "6.79")],
              1: [("PbSO4", _PBSO4_SITES, _P2["pbso4"], "5.46"),
                  ("Cu", _CU_SITES, _P2["cu"], "3.10")]}
    model = read_fullprof_pcr(joint)
    for dataset, p in enumerate((_P1, _P2)):
        twin = _write(tmp_path, "twin.pcr", _twin(
            p, phases[dataset], line20=line20,
            line191=_L191_ONE.format(jvi=jvi, jdi=jdi, jtyp=p["job"])))
        assert (_build(joint, dataset=dataset) == _build(twin)
                == _build(plain, dataset=dataset))
        mine = model.patterns[dataset].phases[0]
        theirs = read_fullprof_pcr(twin).phases[0]
        assert mine.control == theirs.control
        assert (mine.control["jvi"], mine.control["jdi"]) == (jvi, jdi)
        assert mine.distance_output == theirs.distance_output
    assert model.patterns[0].phases[0].distance_output == {
        "": {}, _L20: dict(dis_max=3.2, ang_max=3.1, bvs=False),
        _L20_BVS: dict(dis_max=3.2, ang_max=0.0, bvs=True, n_cations=2, n_anions=1,
                       tolerance=15.0, cations=("PB+2", "S+6"), anions=("O-2",)),
    }[line20]


def test_the_manuals_line_19_1_reads_as_the_later_one(tmp_path):
    """Six fields in the July 2001 manual, seven in a later FullProf's file;
    eleven and fourteen in the single-pattern form."""
    short = _joint(flags_pbso4=_MORE, line191="0 0 0 0 0 0\n")
    long = _joint(flags_pbso4=_MORE, line191="0 0 0 0 0 0 0\n")
    assert (_build(_write(tmp_path, "s.pcr", short), dataset=0)
            == _build(_write(tmp_path, "l.pcr", long), dataset=0))
    phases = [("PbSO4", _PBSO4_SITES, _P1["pbso4"], "6.79")]
    built = [_build(_write(tmp_path, "one.pcr", _twin(_P1, phases, line191=line)))
             for line in ("0 0 0 0 0 0 1.0 0.0 0.0 0.0 1\n",
                          "0 0 0 0 0 0 1.0 0.0 0.0 0.0 1 0 0 0\n")]
    assert built[0] == built[1]


def test_a_single_pattern_brindley_coefficient_refuses_at_build(tmp_path):
    """The single-pattern LINE 19-1 is where such a file states Brind."""
    text = _twin(_P1, [("PbSO4", _PBSO4_SITES, _P1["pbso4"], "6.79")],
                 line191="0 0 0 0 0 0 0.8 0.0 0.0 0.0 1\n")
    model = read_fullprof_pcr(_write(tmp_path, "brind.pcr", text))
    with pytest.raises(FullProfPcrError, match=r"Brind = 0.8, the Brindley"):
        to_structure(model)


@pytest.mark.parametrize("line191, line20, match", [
    ("0 0 1 0 0 0\n", "", r"Hel = 1 on LINE 19-1.*helix.*Set it to 0"),
    ("0 0 0 1 0 0\n", "", r"Sol = 1 on LINE 19-1.*LINES 34-35.*Remove those lines"),
    ("0 0 0 0 1 0\n", "", r"Mom = 1 on LINE 19-1.*unused"),
    ("0 0 0 0 0 1\n", "", r"Ter = 1 on LINE 19-1.*unused"),
    ("0 0 0 0 0 0 2\n", "", r"N_Domains = 2 on LINE 19-1.*not known.*Remove any lines"),
    ("7 0 0 0 0 0\n", "", r"Jvi = 7 on LINE 19-1.*set it to 0"),
    ("0 5 0 0 0 0\n", "", r"Jdi = 5 on LINE 19-1.*set it to 0"),
    ("0 0 0 0 0\n", "", r"expected 6 fields .*or up to 7 .*N_Domains.*found 5"),
    ("0 0.5 0 0 0 0\n", "", r"0.5 is not an integer"),
    ("", "", r"LINE 19-1.*found 2 in '1 1'"),
    ("0 3 0 0 0 0\n", "", r"LINE 20, read because Jdi is 3 or 4.*'P n m a'"),
    ("0 3 0 0 0 0\n", "3.0 3.0 ABC\n", r"the third word is BVS.*'ABC'"),
    ("0 4 0 0 0 0\n", "3.0 0.0 BVS\n2 1 0.0\nPB+2\nO-2\n",
     r"LINE 21-1.*expected 2 names.*found 1"),
])
def test_a_line_19_1_that_cannot_be_read_is_refused_by_name(
        tmp_path, line191, line20, match):
    text = _joint(flags_pbso4=_MORE, line191=line191, line20=line20)
    with pytest.raises(FullProfPcrError, match=match):
        read_fullprof_pcr(_write(tmp_path, "planted.pcr", text))


# ------------------------------------------------------- Str = 1: LINES 36 to 38


#: The manual's table (pp. 119-120), typed here and not read off the reader:
#: Strain-Model to the coefficient names of each LINE 37.
_QUARTIC = {
    2: ("400 040 004 220 202", "022 121 301 103"),
    -2: ("400 040 004 220 202", "022 112 310 130"),
    3: ("400 040 004 220 202 022",),
    4: ("400 004 220 202",), 5: ("400 004 220 202",),
    6: ("400 004 112 211",), 7: ("400 004 112 211",),
    8: ("400 004 112",), 9: ("400 004 112",), 10: ("400 004 112",),
    11: ("400 004 112",), 12: ("400 004 112",),
    13: ("400 220",), 14: ("400 220",),
}


def _strained(profile: str, model: int, *, first=0.5, size=0, xi="0.25000 311.00",
              lines=None) -> str:
    """``profile`` with ``Strain-Model`` ``model`` and its LINES 37-38, and
    LINE 36 where ``size`` is 1 or -1. The coefficients count up from
    ``first`` in the manual's order; codewords 201, 211, …"""
    rows = profile.split("\n")
    at = {name: next(i for i, r in enumerate(rows) if name in r)
          for name in ("Strain-Model", "Size-Model")}
    for name, value in (("Strain-Model", model), ("Size-Model", size)):
        assert rows[at[name] + 1].endswith(" 0")
        rows[at[name] + 1] = rows[at[name] + 1][:-1] + str(value)
    tail = "0.0000 0.0000 1.0000   Platelet-Needle vector (Size)\n" if abs(size) == 1 else ""
    if lines is None:
        lines, n = "", 0
        for names in _QUARTIC[model]:
            names = names.split()
            lines += "! " + " ".join(f"S_{x}" for x in names) + "\n"
            lines += " ".join(f"{first + n + j:.6f}" for j in range(len(names))) + "\n"
            lines += " ".join(f"{201 + 10 * (n + j):.2f}" for j in range(len(names))) + "\n"
            n += len(names)
    return "\n".join(rows) + tail + lines + f"! Lorentzian strain coeff.+ code\n{xi}\n"


def _joint_strained(model, **kw):
    """The joint file with PbSO4 strained in both patterns, by unequal values."""
    text = _joint(flags_pbso4="1 0 0.0 0 0")
    for p, first in ((_P1, 0.5), (_P2, 40.5)):
        text = text.replace(p["pbso4"], _strained(p["pbso4"], model, first=first, **kw))
    return text


@pytest.mark.parametrize("model", sorted(_QUARTIC))
def test_each_strain_model_reads_its_own_coefficients(tmp_path, model):
    """Each pattern states its own LINES 37-38 (p. 119), every value under the
    manual's name with its codeword. The single-pattern twin reads the same."""
    path = _write(tmp_path, "joint.pcr", _joint_strained(model))
    names = " ".join(_QUARTIC[model]).split()
    views = read_fullprof_pcr(path).patterns
    for view, first in zip(views, (0.5, 40.5), strict=True):
        profile = view.phases[0].profile
        assert view.phases[0].strain_model == model
        assert {k: (v.value, v.codeword) for k, v in profile.items()
                if k.startswith("s_") and k != "s_l"} == {
            f"s_{x}": (first + j, 201.0 + 10 * j) for j, x in enumerate(names)}
        assert (profile["xi"].value, profile["xi"].code.number) == (0.25, 31)
        assert {20, 31} <= view.parameter_numbers
    assert views[1].phases[1].profile.keys() == read_fullprof_pcr(
        _twins(tmp_path)[1]).phases[1].profile.keys()    # Cu has none
    twin = _twin(_P1, [("PbSO4", _PBSO4_SITES, _strained(_P1["pbso4"], model),
                        "6.79")], str_=1)
    twin = read_fullprof_pcr(_write(tmp_path, "twin.pcr", twin))
    assert twin.phases[0].profile == views[0].phases[0].profile
    assert twin.fitted_range == views[0].fitted_range[:2] + (1.0,)


def test_the_strain_leaves_the_structure_as_the_plain_file_builds_it(tmp_path):
    """No width of a .pcr builds, and the strain is one: it stays on
    ``phase.profile``, as U to Y, the size and Str1 to Str3 do."""
    strained = _write(tmp_path, "strained.pcr", _joint_strained(3))
    plain = _write(tmp_path, "plain.pcr", _joint())
    for dataset in (0, 1):
        structure, codes = _build(plain, dataset=dataset)
        assert _build(strained, dataset=dataset) == (
            structure, [*codes, "IMPORT_SETTING_NOT_CARRIED"])


@pytest.mark.parametrize("size", [1, -1])
def test_the_platelet_axis_is_read_before_the_strain(tmp_path, size):
    """LINE 36, where Size-Model is ±1, comes before LINE 37 (p. 117). It has no
    codeword line, so nothing says it refined."""
    view = read_fullprof_pcr(_write(
        tmp_path, "axis.pcr", _joint_strained(3, size=size))).patterns[1]
    profile = view.phases[0].profile
    assert [profile[k].value for k in ("sz1", "sz2", "sz3")] == [0.0, 0.0, 1.0]
    assert profile["sz1"].vary is None
    assert profile["s_400"].value == 40.5 and view.phases[0].size_model == size


def test_a_strain_model_without_str_reads_its_own_lines(tmp_path):
    """Under Str = 0, Strain-Model 7 adds LINE 37's axis and, with Npr = 7, any
    model adds LINE 38 (pp. 119-120). Read where More is not 0."""
    lines = "! Axial vector Microstrain\n0.0000 1.0000 0.0000\n"
    text = _joint(flags_pbso4=_MORE, line191="0 0 0 0 0 0 0\n")
    for p in (_P1, _P2):
        axis = _strained(p["pbso4"], 7, lines=lines).split("! Lorentzian")[0]
        text = text.replace(p["pbso4"], axis)
    view = read_fullprof_pcr(_write(tmp_path, "axis.pcr", text)).patterns[0]
    profile = view.phases[0].profile
    assert [profile[k].value for k in ("st1", "st2", "st3")] == [0.0, 1.0, 0.0]
    assert "xi" not in profile          # Npr = 5 here
    npr7 = _strained(_P1["pbso4"], 7, lines=lines).replace(
        "Asy4\n0.00000 0.00000", "Asy4 S_L D_L\n0.00000 0.00000 0.00000 0.00000").replace(
        "\n0.00 0.00 0.00 0.00 0.00 0.00\n! Axial",
        "\n0.00 0.00 0.00 0.00 0.00 0.00 0.00 0.00\n! Axial")
    text = _twin(_P1, [("PbSO4", _PBSO4_SITES, npr7, "6.79")],
                 line191="0 0 0 0 0 0 1.0 0.0 0.0 0.0 1\n").replace(" 0 5 1\n", " 0 7 1\n")
    profile = read_fullprof_pcr(_write(tmp_path, "npr7.pcr", text)).phases[0].profile
    assert (profile["st2"].value, profile["xi"].value) == (1.0, 0.25)


def test_a_limit_on_a_strain_coefficient_is_reported_and_not_applied(tmp_path):
    text = _joint_strained(3).replace("\n2 0 0 0 0 1 1\n", "\n2 0 0 1 0 1 1\n").replace(
        "! 2Th1/TOF1", "20 0.0 100.0 0.0 0 strain\n! 2Th1/TOF1")
    diagnostics: list = []
    to_structure(read_fullprof_pcr(_write(tmp_path, "nre.pcr", text)),
                 dataset=0, diagnostics=diagnostics)
    (found,) = [d for d in diagnostics if d.code == "FULLPROF_LIMITS_NOT_APPLIED"]
    assert "S_400" in found.message


@pytest.mark.parametrize("flags, kw, match", [
    ("1 0 0.0 0 0", dict(model=0, lines=""), r"Str = 1 with Strain-Model = 0.*STR4 to STR15"),
    ("1 0 0.0 0 0", dict(model=1, lines=""), r"Strain-Model = 1.*S_301 twice and S_310 missing"),
    ("1 0 0.0 0 0", dict(model=15, lines=""), r"Strain-Model = 15.*does not define"),
    ("2 0 0.0 0 0", dict(model=0, lines=""), r"Str = 2.*six generalised size.*set it to 0"),
    ("-1 0 0.0 0 0", dict(model=3), r"Str = -1.*six generalised size"),
    ("4 0 0.0 0 0", dict(model=3), r"Str = 4.*does not define"),
    ("1 0 0.0 0 0", dict(model=3, size=18), r"Size-Model = 18.*spherical-harmonic.*set it to 0"),
    ("1 0 0.0 0 0", dict(model=3, size=-3), r"Size-Model = -3.*3 line\(s\) of selective"),
    ("1 0 0.0 0 0", dict(model=3, size=14), r"Size-Model = 14.*does not define"),
    ("1 0 0.0 0 0", dict(model=4, lines="1 1 1 1 1 1\n0 0 0 0 0 0\n"),
     r"LINE 37, Str = 1 with Strain-Model = 4.*expected 4 numbers \(S_400 S_004 S_220 S_202\), found 6"),
    ("1 0 0.0 0 0", dict(model=3, xi="10.000 155.450 1"),
     r"LINE 38, read because Str is 1 and Strain-Model 3.*expected 2 numbers, found 3"),
])
def test_a_strain_or_size_model_that_is_not_read_is_refused_by_name(
        tmp_path, flags, kw, match):
    text = _joint(flags_pbso4=flags).replace(
        _P1["pbso4"], _strained(_P1["pbso4"], **kw))
    with pytest.raises(FullProfPcrError, match=match):
        read_fullprof_pcr(_write(tmp_path, "planted.pcr", text))


# ------------------------------------------------------------- the selection


def test_several_patterns_and_no_dataset_is_refused_naming_them(tmp_path):
    model = read_fullprof_pcr(_write(tmp_path, "joint.pcr", _joint()))
    with pytest.raises(FullProfPcrError,
                       match=r"NPATT 2.*dataset=0: Pattern# 1, neutron.dat "
                             r"\(neutron, 1 phase\); dataset=1: Pattern# 2, "
                             r"xray.dat \(X-ray, 2 phases\)"):
        to_structure(model)
    with pytest.raises(FullProfPcrError, match=r"dataset=2 names none"):
        to_structure(model, dataset=2)


def test_a_single_pattern_file_takes_dataset_0_only(tmp_path):
    one, _ = _twins(tmp_path)
    assert _build(one, dataset=0) == _build(one)
    with pytest.raises(FullProfPcrError, match=r"dataset=1.*single-pattern"):
        to_structure(read_fullprof_pcr(one), dataset=1)


# --------------------------------------------------------------- refusals


@pytest.mark.parametrize("kw, match", [
    (dict(npatt="NPATT 2 1 0"), r"one flag per pattern.*0 for excluded.*each 1.*"
                                r"Set every flag to 1"),
    (dict(npatt="NPATT 2 1"), r"one flag per pattern"),
    (dict(npatt="NPATT 0"), r"at least 1"),
    (dict(w_pat="W_PAT 1.0"), r"W_PAT is one weight per pattern, 2 here"),
    (dict(w_pat="W_PAT 1.0 0.0"), r"each must be a positive number"),
    (dict(extra4="1 0"), r"pattern 1 of NPATT 2.*Anm = 1.*Only Anm = 0 is read.*Set it to 0"),
    (dict(extra4="0 1"), r"Int = 1.*integrated intensities.*remove this one"),
    (dict(extra193="2 0"), r"pattern 1: line \d+: Nsp_Ref = 2.*Remove those lines"),
    (dict(extra193="0 1"), r"pattern 1: line \d+: Ph_Shift = 1.*Remove those lines"),
    (dict(jbt_pbso4="1"), r"Jbt = 1 in a multi-pattern file"),
    (dict(flags_pbso4="0 0 0.0 1 0"), r"Nvk = 1.*propagation.*set Nvk to 0"),
    (dict(jcontr_cu="0 0"), r"JCONTR = 0 0.*contributing to no pattern"),
    (dict(ranges=("10.000 155.450 1", "15.000 160.000 3")),
     r"does not name one of the file's 2 patterns"),
])
def test_what_the_layout_does_not_establish_is_refused_by_name(tmp_path, kw, match):
    with pytest.raises(FullProfPcrError, match=match):
        read_fullprof_pcr(_write(tmp_path, "planted.pcr", _joint(**kw)))


def test_a_brindley_coefficient_reads_and_refuses_at_build(tmp_path):
    """Brind enters only the weight fractions (manual p. 89), so it is read
    at any value and refused where a Structure would drop it, at build, for
    the pattern that states it; the other pattern still builds."""
    model = read_fullprof_pcr(_write(tmp_path, "brind.pcr", _joint(brind="0.8")))
    assert model.patterns[0].phases[0].control["brind"] == 0.8
    with pytest.raises(FullProfPcrError, match=r"Brind = 0.8, the Brindley"):
        to_structure(model, dataset=0)
    to_structure(model, dataset=1)


def test_a_time_of_flight_pattern_is_refused_naming_it(tmp_path):
    """Time of flight stays fenced (#193) in a joint file too."""
    text = _joint().replace(
        f"{_P2['job']} 5 {_P2['nba']} 0 0 0", f"-1 5 {_P2['nba']} 0 0 0", 1)
    with pytest.raises(FullProfPcrError,
                       match=r"pattern 2 of NPATT 2\): Job = -1 \(neutron time-of-flight\)"):
        read_fullprof_pcr(_write(tmp_path, "tof.pcr", text))


def test_a_later_patterns_r_bragg_on_its_own_comment_line_is_read(tmp_path):
    """A pattern's R_Bragg may follow the phase's first comment on a line of
    its own, without the ``Data for PHASE number`` prefix; it is read as that
    phase's, not dropped and not miscounted."""
    text = _joint().replace(
        "!  Data for PHASE number:   1  ==> Current R_Bragg for Pattern#  2",
        "!                                ==> Current R_Bragg for Pattern#  2")
    model = read_fullprof_pcr(_write(tmp_path, "cont.pcr", text))
    reference = read_fullprof_pcr(_write(tmp_path, "joint.pcr", _joint()))
    assert [[p.r_bragg for p in v.phases] for v in model.patterns] == [
        [p.r_bragg for p in v.phases] for v in reference.patterns]


def test_the_files_own_model_refuses_a_per_pattern_field(tmp_path):
    """The multi-pattern file's own control line is the common one, so a
    field each pattern states for itself names ``patterns`` rather than
    raising a KeyError or reading as None."""
    from rietx.io.projects.fullprof import limit_readings
    model = read_fullprof_pcr(_write(tmp_path, "joint.pcr", _joint()))
    for read in (lambda: model.job, lambda: model.lambda1,
                 lambda: model.lambda_slot, lambda: limit_readings(model)):
        with pytest.raises(FullProfPcrError, match=r"model\.patterns\[N\]"):
            read()
    assert [v.job for v in model.patterns] == [1, 0]


def test_a_pattern_no_phase_contributes_to_refuses_a_build(tmp_path):
    """The single-pattern reader refuses Nph < 1; a pattern whose JCONTR is 0
    for every phase is that file, refused when it is selected."""
    model = read_fullprof_pcr(_write(tmp_path, "joint.pcr", _joint()))
    model.patterns[0].phases.clear()
    with pytest.raises(FullProfPcrError, match=r"dataset=0 .* no phase"):
        to_structure(model, dataset=0)


def test_an_r_bragg_comment_naming_no_pattern_is_refused(tmp_path):
    text = _joint().replace("R_Bragg for Pattern#  2:     3.10", "R_Bragg:     3.10")
    with pytest.raises(FullProfPcrError, match=r"names no pattern"):
        read_fullprof_pcr(_write(tmp_path, "rb.pcr", text))
