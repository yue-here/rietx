# rietx

[![CI](https://github.com/yue-here/rietx/actions/workflows/ci.yml/badge.svg)](https://github.com/yue-here/rietx/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/rietx)](https://pypi.org/project/rietx/)

**`rietx`** is an open-source Rietveld refinement and pattern analysis Python module with a streamlined API designed for those who want to drive refinements from code.

## Installation

```sh
pip install rietx            # Python >= 3.11; numpy/scipy core, compiled kernels, matplotlib figures
```

## Example refinement

Condensed from [`examples/nac_11bm.py`](https://github.com/yue-here/rietx/blob/main/examples/nac_11bm.py),
which fits APS 11-BM synchrotron data on Na₂Ca₃Al₂F₁₄ with a CaF₂ impurity.

```python
import rietx as rx

data = rx.read_pattern("11BM_NAC.fxye")              # esd column read from file
structure = rx.Structure.from_cif("cod_1000236.cif")
instrument = rx.Instrument.debye_scherrer(wavelength=0.4139090)

ref = rx.Refinement(structure, instrument)

# structure-free Pawley first: cell + profile + background
pawley = ref.fit(data, mode="pawley", plan="pawley_default", two_theta_limits=(2, 24))

# then Rietveld under the staged turn-on order of McCusker et al. (1999)
result = ref.fit(data, plan="mccusker_default", two_theta_limits=(2, 24))

report = rx.build_report(result)                     # numbers, not pixels
result.plot(path="fit.png")                          # obs/calc/diff/ticks
```

Output of the full script, trimmed:

```text
Pawley:   status=converged  Rwp=0.1348  GoF=5.12  a=10.251213 A
Rietveld: status=converged  Rwp=0.0933  GoF=3.54
          a = 10.251216 +/- 0.000040 A (COD reference 10.257(1); high-accuracy powder ~10.2497-10.2506)
          warning[FLOOR_HIT]: phases.1.atoms.Ca.biso refined to its floor (ρ=+0.187).
          info[CAPILLARY_OFFSET_UNAVAILABLE]: This capillary geometry declares no goniometer radius, …

FitReport: 53 misfit regions. The top 15 carry 74% of χ² and the other 38 carry 15%.
  region  14.22- 14.54 deg  localRwp=0.154  chi2share=13.6%  max|d/sig|=49.5
  …

Refinement history (every stage is a restorable checkpoint):
t5544a638  13 nodes  data=11BM_NAC.fxye
 n0000  root                   —
 n0001  stage:bkg              Rwp 0.7664
 …
*n0012  stage:biso             Rwp 0.0933
```

## Current features

- Multi-phase Rietveld, Le Bail and Pawley
- X-ray and constant-wavelength [neutron](https://rietx.org/docs/stable/reference/instrument.html#neutron-source) data,
  and [time-of-flight](https://rietx.org/docs/stable/reference/instrument.html#time-of-flight-bank)
  neutron data (single or joint Rietveld fits, from Python)
- [Magnetic refinement](https://rietx.org/docs/stable/reference/magnetic.html) (in progress)
- [Joint refinement](https://rietx.org/docs/stable/reference/joint.html) of several patterns
- Preset [staged plans](https://rietx.org/docs/stable/reference/plans.html)
- Extensively documented [forward model](https://rietx.org/docs/stable/theory/forward-model.html)
- [Corrections](https://rietx.org/docs/stable/theory/corrections.html): axial divergence, displacement and
  transparency, absorption, preferred orientation, anisotropic displacement and strain,
  anomalous dispersion
- [Constraints and restraints](https://rietx.org/docs/stable/reference/parameter-table.html#ties)
- [Quantitative phase analysis](https://rietx.org/docs/stable/reference/qpa.html)
- [Multiple solvers](https://rietx.org/docs/stable/theory/estimation.html)
- Optional [JAX & torch differentiable backends](https://rietx.org/docs/stable/start/install.html#optional-extras) 
- [Readers](https://rietx.org/docs/stable/reference/pattern-files.html) for many standard formats including
  `.xy`/`.xye`, GSAS raw, pdCIF, `.chi`, Rigaku `.ras`/`.rasx`, Bruker
  `.uxd`/`.brml`/`.raw`, PANalytical `.xrdml`/`.udf` and Philips `.rd`/`.sd`
- [Another program's refinement, read in](https://rietx.org/docs/stable/reference/foreign-models.html):
  `read_project_model` opens a TOPAS `.inp`, a FullProf `.pcr`, a GSAS `.EXP` or a
  GSAS-II `.gpx` by content, refine flags included but not applied
- [Writers](https://rietx.org/docs/stable/reference/foreign-writers.html) for TOPAS, FullProf, GSAS and GSAS-II files
- The [`FitReport`](https://rietx.org/docs/stable/reference/report.html), an output bundle designed for agentic consumption. 
- A git-style branchable [refinement history](https://rietx.org/docs/stable/reference/history.html)
- [Sequential refinements](https://rietx.org/docs/stable/reference/series.html)
- [Indexing](https://rietx.org/docs/stable/reference/indexing.html), and
  [peaks fitted on their own](https://rietx.org/docs/stable/reference/peaks.html)
  at positions you name, with no structure at all
- [Declared extra peaks and humps](https://rietx.org/docs/stable/reference/instrument.html#extra-components):
  a sample holder or an unidentified line stays in the fit instead of being
  excluded along with the sample peaks underneath it
- [Extensive agentic surface](https://rietx.org/docs/stable/reference/agents.html)
- [PowderLine recipe interchange](https://rietx.org/docs/stable/reference/recipe.html): read a
  pipeline's recipe, write its four tables back
- [GUI mode](https://rietx.org/docs/stable/start/gui-quickstart.html) `rietx gui`
- [Live run viewer](https://rietx.org/docs/stable/reference/cli.html#rietx-watch) `rietx watch`
- [Settings comparison](https://rietx.org/docs/stable/reference/cli.html#rietx-compare) `rietx compare`
- [Structure figures](https://rietx.org/docs/stable/reference/figures.html) `rx.viz.render_structure`
- [Jupyter display](https://rietx.org/docs/stable/reference/result.html#objects-in-a-notebook-or-a-terminal)
  and [tutorial notebooks](https://github.com/yue-here/rietx/tree/main/examples/tutorials)

## Validation

Validation suites are run in CI against real data. Details here: [docs/VALIDATION.md](https://github.com/yue-here/rietx/blob/main/docs/VALIDATION.md)

## Documentation

- HTML manual: https://rietx.org/docs/ (https://rietx.org/ is the project page)
- Driving instructions for agents: the [agent skill](https://rietx.org/skill/rietx/SKILL.md)
  (`rietx skill --install` puts it where your harness looks)

## Development

```sh
git clone https://github.com/yue-here/rietx && cd rietx
uv venv --python 3.12 && uv pip install -e ".[dev]"
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"   # ~20 min on a 12-core desktop
.venv/bin/python -m pytest -n auto --dist loadgroup                 # + real-data acceptance, ~4 h in CI
.venv/bin/python -m ruff check src tests examples
```

`--dist loadgroup` is required to keep shared expensive fixtures on one
worker. For the test ladder and style see
[CONTRIBUTING.md](https://github.com/yue-here/rietx/blob/main/CONTRIBUTING.md), and [AGENTS.md](https://github.com/yue-here/rietx/blob/main/AGENTS.md) if your
contributor is an agent.

## License and credits

MIT. Algorithms are independently implemented from the published literature, with sources cited in the manual. A full list of sources is also provided in
[ATTRIBUTION.md](https://github.com/yue-here/rietx/blob/main/ATTRIBUTION.md),
and test-data provenance is listed in
[tests/data/README.md](https://github.com/yue-here/rietx/blob/main/tests/data/README.md).
CIF and symmetry handling uses
[gemmi](https://github.com/project-gemmi/gemmi). To cite the package, use
[CITATION.cff](https://github.com/yue-here/rietx/blob/main/CITATION.cff).
