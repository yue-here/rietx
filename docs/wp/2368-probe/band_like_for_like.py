"""How much wider the background's band gets when only the data count (decision 3).

Both esds of one Pawley fit with an `auto_background` P-spline: every row kept (the GUI's
band) and the data rows alone (`y_background_esd`), on the last solve's own columns, as a %
of the fitted background. `crowded` is seeds 1 and 2 of `background_band.py`.
python band_like_for_like.py ROOT
"""
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor

import background_band as B
import numpy as np
import standards_band as S

import rietx as rx
from rietx.optimize.background_band import background_esd
from rietx.optimize.least_squares import _make_jacobian, _make_residual


def job(key):
    if key.startswith("crowded"):
        data, _ = B.simulate("crowded", int(key[-1]))
        r, res, _ = B.fit("crowded", data, rx.auto_background(data, seed=True).background)
    else:
        r, res, _ = S.run(key, "pawley", lambda d: rx.auto_background(d, seed=True).background)
    m, table = r._model, r._answer_covariance[1]
    theta = np.concatenate([table.x0(), m.pawley_x0()])
    jac, resid = (np.asarray(f(m, table)(theta)) for f in (_make_jacobian, _make_residual))
    kept, only = (background_esd(m, table, theta, jac, resid, data_rows_only=o).esd for o in (False, True))
    assert np.allclose(only, np.array(res.y_background_esd, dtype=float), rtol=1e-6)
    tt, yb = np.asarray(res.two_theta), np.abs(np.asarray(res.y_background))
    end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
    line = f"{key:15s}"
    for name, w in (("whole range", np.ones_like(end)), ("last tenth", end)):
        line += (f" | {name}: every row {100*np.median((kept/yb)[w]):.3g} %, data alone "
                 f"{100*np.median((only/yb)[w]):.3g} %, ratio {np.median((only/kept)[w]):.3g}")
    dropped = [p for p in r._working_table().free_paths if p not in set(table.free_paths) and ".profile." in p]
    return line + f" | free in the table, not in the last solve: {dropped or 'none'} held {res.stages[-1].held}"


if __name__ == "__main__":
    print("one esd, median over the channels, % of the fitted background")
    with ProcessPoolExecutor(5, mp_context=mp.get_context("spawn")) as ex:
        for line in ex.map(job, (*S.KEYS, "crowded1", "crowded2")):
            print(line, flush=True)
