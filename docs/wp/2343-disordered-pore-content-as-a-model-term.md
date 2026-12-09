# WP-2343 — disordered pore content as a model term, for the solve cost and the fit

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by @claude (ghostshift runner)
Track: Data and metadata in, a structure out
Depends on: — (1997 soft: the solve cost the term would also enter)
Priority: P3 2026-12-08 — a workaround covers it (exclude the low-angle region by hand and let the framework absorb the rest), and the form is unchosen

## Goal

A porous solid's disordered guests or solvent have a term with few
parameters that enters both the Rietveld model and the direct-space solve
cost. It refines to zero within its esd on a guest-free pattern, and recovers a
known guest density on a simulated framework.

## Context

From issue #2072 (mustachefeeling, 2026-12-07), a proposal with three
candidate forms and no code. The reporter will survey the literature first and
read no other program's source.

**Checked against the tree at `be05e4760`.** No model term carries pore
content. The report already names its signature: Layer 1's pore-proxy
scenario reads a low-angle intensity deficit as possible "un-modelled
scattering contents (guest or pore species, …)" (`report/layer1.py`), and
`solve/chemistry.py` documents a composition gate that tolerates "a framework
with its pore contents left out". So the report says the term is missing, and
this WP would let the fit model it.

**The forms the issue compares:**
- (a) pseudo-atoms or smeared density at chosen pore centres, with refined
  occupancy and a large isotropic displacement. Recalled as common practice
  in powder work on MOFs and zeolites (not checked).
- (b) a solvent-mask correction: the structure factor of a uniform density
  filling the voids the framework leaves, with a scale and a smearing B. The
  single-crystal origin is van der Sluis & Spek (1990), *Acta Cryst.* A46,
  194-201 (BYPASS, later PLATON's SQUEEZE). PLATON is closed: paper only.
  cctbx's masks are BSD-licensed, to confirm at the start.
- (c) a broad background component tied to a pore length scale, for content
  that is not periodic at all. It would be an `Instrument.extra_components`
  member (root CLAUDE.md: an additive non-Bragg term is a member, never a new
  field), whose six-clause contract applies.

**What a new topic owes** (DESIGN-RULES.md Rule 4): a test that verifies it
lands with the code; an independent measurement named before the code is
written, or the topic recorded not yet validated; its equation in the manual's
Theory tab with its source; its off state reproducing every earlier number.

**Open questions from the issue**, to settle under the decision funnel:
the form; whether the void is recomputed from the current model during a
search (the cost then moves as the search moves) or fixed from a declared
framework; how the term enters the Pawley floor comparison, and how the guest
electron count is reported with its esd. A new model term is new physics on
the main refinement surface, so the chosen form comes to Yue as a brief.

### Inherited

## Non-goals

- Ordered guests, which are atoms or rigid bodies like any other.
- Total scattering or a PDF treatment of the pore contents (v2+, #192).

## Tasks

- [x] Practice survey: TOPAS, GSAS-II, FullProf and the literature on guest
      and solvent density in powder refinement, and the single-crystal mask
      methods; into `docs/practice.md`
- [ ] A brief to Yue choosing the form, with the survey and a measurement on
      a simulated framework
- [ ] The term in the forward model, its Jacobian columns and a
      `test_cross_backend.py` row; the off state reproduces every number
- [ ] The term in the solve cost, with the Pawley floor comparison settled
- [ ] Tests: a simulated framework with a known guest density recovers the
      framework atoms and the guest scale within their esds; without the term
      the same fit is measurably biased; on a guest-free pattern the term
      refines to zero within its esd
- [ ] The equation in the manual's Theory tab with its `*Source:*` line
- [ ] Skill: a reference row naming the term and the Layer 1 scenario that
      points to it

## Acceptance

The issue's three arms pass as tests, and the topic carries its validation
state in `tests/validation_matrix.py`.

```sh
.venv/bin/python -m pytest tests/test_cross_backend.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2072. van der Sluis, P. & Spek, A. L. (1990), *Acta Cryst.* A46, 194-201.
- `report/layer1.py` (the pore-proxy scenario), WP-1997 (the solve cost).

## Handover log

- **2026-12-08** — created, from the 2026-12-08 issue triage (issue #2072).
  Checked against the tree at `be05e4760`: no model term carries pore content;
  Layer 1's pore-proxy scenario and the solver's composition gate both name
  the gap. No open WP owns it: WP-1997's tasks are the solver's machinery, and
  no other open WP adds a scattering term for disordered content. Next: the
  survey.
