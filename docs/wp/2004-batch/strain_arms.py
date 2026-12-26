"""WP-2004 probe: the old and the new strain arm on the same planted fits.

    python docs/wp/2004-batch/strain_arms.py <case> <first seed> <seeds>

Run from the repository root, with a case of ``2348-probe/step_limits.py``,
whose fits this reads.  The old arm is main's at 7881f553a, taken from git.
Printed per seed and arm: whether the named axis is the planted one, r2,
the new arm's evidence, the ratio over the true one, the pair, and the seconds.
"""
import importlib.util
import re
import subprocess
import sys
import tempfile
import time
import types
from pathlib import Path

import rietx.report.strain as new

OLD = "7881f553a"


def _old_arm():
    text = subprocess.run(["git", "show", f"{OLD}:src/rietx/report/strain.py"],
                          capture_output=True, check=True).stdout
    path = Path(tempfile.mkdtemp()) / "strain_old.py"
    path.write_bytes(text)
    spec = importlib.util.spec_from_file_location("rietx.report.strain_old", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _cases():
    """The planted fits, without the variants that need the old constants."""
    source = Path("docs/wp/2348-probe/step_limits.py").read_text(encoding="utf-8")
    source = re.sub(r"^LIVE = .*?^VARIANTS = \{.*?^\}\n", "", source, flags=re.S | re.M)
    module = types.ModuleType("step_limits")
    exec(compile(source, "step_limits.py", "exec"), module.__dict__)
    return module


def main(case: str, first: int, seeds: int) -> None:
    old, cases = _old_arm(), _cases()
    name, _, profile = case.rpartition("-")
    for seed in range(first, first + seeds):
        model, values, truth = cases.planted(name, profile == "held", seed)
        got, extract = {}, old._strain_errors

        def kept(*args, got=got, extract=extract, **kwargs):
            got["weight"] = extract(*args, **kwargs)[1]
            return extract(*args, **kwargs)

        old._strain_errors = kept
        old.analyse_strain(model, values)
        old._strain_errors = extract
        # the widest planted width among the reflections the old arm may name
        weight = got["weight"]
        hkl = map(tuple, model.phases[0].reflections.hkl.tolist())
        widest = max(truth.get(h, 0.0) for h, w in zip(hkl, weight, strict=True)
                     if w > 0.01 * weight.max())
        for tag, arm in (("old", old), ("new", new)):
            start = time.perf_counter()
            row = arm.analyse_strain(model, values)[0]
            seconds = time.perf_counter() - start
            said, ratio = "none", float("nan")
            if row.broadest_hkl is not None:
                hi = truth[row.broadest_hkl]
                said = "right" if hi >= 0.95 * widest else "wrong"
                if row.anisotropy is not None:     # quoted only where both widths are seen
                    lo = truth[row.narrowest_hkl]
                    ratio = row.anisotropy / (hi / lo)
                    said = "REVERSED" if hi < lo else said
            print(f"{case} {seed} {tag} {said} r2 {row.r2 or 0.0:.2f} "
                  f"dBIC {getattr(row, 'delta_bic', None)} "
                  f"ratio/truth {ratio:.2f} {row.broadest_hkl} {row.narrowest_hkl} "
                  f"{seconds:.1f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
