"""WP-2004, the clash table: plant one known fault in a pattern, refit without the cure, keep every statement.

data' = y + calc(faulted specimen) - calc(converged model). 'meas' keeps the pattern's own misfit and noise,
'sim' is the converged model plus Gaussian noise of the pattern's sigma. The model never holds the fault.
Two refits per fault: 'short' frees scale and background; 'long' adds cell, zero, widths and Biso, less the
family the fault belongs to. The standards are `rietx compare`'s; about 1 min each.
usage: python clash_plant.py <standard> <out dir> [faults]; then clash_table.py <out dir>"""
import copy
import os
import pathlib
import pickle
import sys
import time
import warnings

os.environ['RIETX_TELEMETRY'] = '0'
os.environ['OPENBLAS_NUM_THREADS'] = '2'
warnings.simplefilter('ignore')
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3]))      # for tests/
import numpy as np
import rietx as rx
from rietx.viz import compare as C
from rietx.refine import Refinement
from rietx.schemas.pattern import PatternData
from rietx.schemas.instrument import BackgroundChebyshev, BackgroundPSpline
from rietx.schemas.structure import PreferredOrientation, StephensStrain
from rietx.crystallography.stephens import stephens_basis, isotropic_coefficients
from rietx.crystallography.symmetry import resolve_group
from rietx.report import build_report
from tests.test_fitreport_layers import _result_for

key, out = sys.argv[1], sys.argv[2]
print(rx.__file__)


def base():
    f = f'{out}/fit_{key}.pkl'
    if os.path.exists(f):
        return pickle.load(open(f, 'rb'))
    inp = C.STANDARD_BY_KEY[key].build(C.default_data_dir()); d = inp.data
    if inp.two_theta_limits:
        lo, hi = inp.two_theta_limits; tt = np.asarray(d.two_theta); m = (tt >= lo) & (tt <= hi)
        dd = d.model_dump()
        for k, v in list(dd.items()):
            if isinstance(v, (list, np.ndarray)) and len(v) == len(tt):
                dd[k] = np.asarray(v)[m].tolist()
        d = PatternData(**dd)
    ref = Refinement(inp.structure, inp.instrument, history=False); res = ref.fit(d, plan=inp.plan)
    o = (ref.structure, ref.instrument, d, res.statistics.rwp); pickle.dump(o, open(f, 'wb')); return o


S0, I0, D0, rwp0 = base()


def calc(S, I, d):
    r, m, v = _result_for(S, I, d)
    return np.asarray(r.y_calc), np.asarray(r.y_background), m, r


y0, b0, M0, R0 = calc(S0, I0, D0)
sig = np.asarray(M0.sigma); tt = np.asarray(M0.tt); ymeas = np.asarray(M0.y_obs)
r_, m_, v_ = _result_for(S0, I0, D0)
att = build_report(r_, model=m_, values=v_, structure=S0, instrument=I0).attribution
fw = float(np.median([a.mean_fwhm for a in att if a.mean_fwhm > 0])); mid = float(np.median([a.mean_two_theta for a in att]))
cub = abs(S0.phases[0].cell.a.value - S0.phases[0].cell.c.value) < 1e-9


def spec(fn, k):
    S, I = copy.deepcopy(S0), copy.deepcopy(I0); fn(S, I, k); return calc(S, I, D0)[0] - y0
def _zero(S, I, k): I.zero_shift.value += k*fw
def _cell(S, I, k):
    x = k*fw*np.pi/180/(2*np.tan(np.radians(mid/2))); c = S.phases[0].cell
    for n in ('a', 'b', 'c'):
        getattr(c, n).value *= 1 + x
def _wide(S, I, k): S.phases[0].lor_size.value += k*fw
def _tex(S, I, k):
    S.phases[0].preferred_orientation = PreferredOrientation(axis=(1, 1, 1) if cub else (0, 0, 1), r=rx.Parameter(value=k))
def _biso(S, I, k):
    for a in S.phases[0].atoms:
        a.biso.value += k
def _occ(S, I, k): S.phases[0].atoms[0].occ.value *= k
def _strain(S, I, k):
    p = S.phases[0]; ms = 1.0*fw*np.pi/180*1e6
    g = resolve_group(M0.phases[0].reflections.spacegroup, M0.phases[0].reflections.operations)
    B = stephens_basis(g).astype(float); s = np.asarray(isotropic_coefficients(p.cell.lengths_angles(), ms))
    th = np.linalg.lstsq(B.T, s, rcond=None)[0]; j = 0 if cub else len(th) - 1; th[j] *= k
    p.lor_strain.value = 0.; p.lor_strain.vary = False; p.microstrain = StephensStrain.from_values(th@B)
def _imp(k):
    ticks = np.sort(np.concatenate([np.asarray(v) for v in R0.ticks.values()])); pos = []
    for g, t in sorted(((np.min(np.abs(ticks - t)), t) for t in np.linspace(tt[0]+1, tt[-1]-1, 4000)), reverse=True):
        if all(abs(t-p) > 8*fw for p in pos):
            pos.append(t)
        if len(pos) == 4:
            break
    pk = float((y0-b0).max())
    return sum(k*pk*np.exp(-4*np.log(2)*((tt-p)/fw)**2) for p in pos)
def _hump(k):
    c = tt[0] + .35*(tt[-1]-tt[0]); w = .08*(tt[-1]-tt[0]); return k*np.median(b0)*np.exp(-.5*((tt-c)/w)**2)
def _stiff(S, I): I.background = BackgroundChebyshev.with_terms(2)
def _free(S, I): I.background = BackgroundPSpline.for_range(tt[0], tt[-1], knot_step_deg=max(3*fw, (tt[-1]-tt[0])/120), lambda_smooth=0.)
def _broad(k):
    def f(S, I): S.phases[0].lor_size.value += k*fw
    return f


Z = ['instrument.zero_shift']; CE = ['phases.*.cell.*']
WI = ['phases.*.lor_size', 'phases.*.lor_strain']; BI = ['phases.*.atoms.*.biso']; SC = ['phases.*.scale', 'instrument.background.*']
# (name, size, delta-y, model edit, families the long refit leaves out, extra for both)
F = [('none', 0, None, None, [], [])]
F += [('zero', k, lambda k=k: spec(_zero, k), None, Z, []) for k in (.05, .2, 1.)]
F += [('cell', k, lambda k=k: spec(_cell, k), None, CE, []) for k in (.05, .2, 1.)]
F += [('impurity', k, lambda k=k: _imp(k), None, [], []) for k in (.01, .1)]
F += [('bg_stiff', k, lambda k=k: _hump(k), _stiff, [], []) for k in (.05, .3)]
F += [('bg_free', 1, None, _free, [], BI)]
F += [('too_narrow', k, lambda k=k: spec(_wide, k), None, WI, []) for k in (.1, .5)]
F += [('too_broad', k, None, _broad(k), WI, []) for k in (.1, .5)]
F += [('texture', k, lambda k=k: spec(_tex, k), None, [], []) for k in (.85, .6)]
F += [('biso', k, lambda k=k: spec(_biso, k), None, BI, []) for k in (.3, 1.5)]
F += [('occupancy', k, lambda k=k: spec(_occ, k), None, [], []) for k in (.9, .6)]
F += [('strain_dir', k, lambda k=k: spec(_strain, k), None, [], WI) for k in (3., 10.)]
only = sys.argv[3].split(',') if len(sys.argv) > 3 else None
noise = np.random.default_rng(20261224).normal(size=len(tt))*sig
rows = []; t0 = time.time()
for how in ('meas', 'sim'):
    for name, k, dy, edit, skip, extra in F:
        if only and name not in only:
            continue
        try:
            y = (ymeas if how == 'meas' else y0 + noise) + (dy() if dy else 0.)
            d = PatternData(two_theta=tt.tolist(), intensity=np.maximum(y, 0.).tolist(), sigma=sig.tolist())
            for refit in ('short', 'long'):
                S, I = copy.deepcopy(S0), copy.deepcopy(I0)
                if edit:
                    edit(S, I)
                on = SC + extra + ([p for p in Z + CE + WI + BI if p not in skip and p not in extra] if refit == 'long' else [])
                ref = Refinement(S, I, history=False); t1 = time.time()
                res = ref.fit(d, plan=rx.RefinementPlan(stages=[rx.Stage('a', on)])); t2 = time.time()
                rep = ref.report(); t3 = time.time()
                rows.append(dict(std=key, how=how, fault=name, size=k, refit=refit, status=res.status, rep=rep.model_dump(), fwhm=fw,
                    widths={n: [getattr(p, n).value for p in ref.structure.phases] for n in ('lor_size', 'lor_strain')},
                    diags=[(x.code, x.level, list(x.where or []), x.message) for x in res.diagnostics], fit_s=t2-t1, rep_s=t3-t2,
                    curves=(tt, np.asarray(res.y_obs), np.asarray(res.y_calc), np.asarray(res.y_background), sig, dict(res.ticks))))
                print('%-9s %s %-10s %5s %-5s rwp %.3f gof %.2f %s %s | %.1f+%.1fs' % (key, how, name, k, refit, rep.rwp, rep.gof, rep.abstained_kind, [(a.kind.replace('refine_', ''), round(a.confidence, 2)) for a in rep.suggested_actions if a.active][:3], t2-t1, t3-t2), flush=True)
        except Exception as e:
            print('ERR', key, how, name, k, repr(e)[:300], flush=True)
        pickle.dump(rows, open(f'{out}/rows_{key}.pkl', 'wb'))
print('total %.0fs' % (time.time()-t0))
