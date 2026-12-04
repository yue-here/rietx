"""Print RESULTS.md's tables from fluorite_bias.py's output (tests/output/wp2321/).

Run from the repository root, as ``fluorite_bias.py`` is::

    PYTHONPATH=. .venv/bin/python docs/wp/2321-probe/tables.py
"""
import json
from statistics import mean

from fluorite_bias import OUT, VARIANTS, esd_text

SAMPLES = [f"cpd-1{c}" for c in "abcdefgh"]


def load(arm, variant):
    path = OUT / f"{arm}_{variant}.json"
    return {r["sample"]: r for r in json.loads(path.read_text(encoding="utf-8"))} if path.exists() else None


def rietveld_table():
    print("| Variant | " + " | ".join(s[-2:] for s in SAMPLES) + " | mean 1d-1h |")
    print("|---" * (len(SAMPLES) + 2) + "|")
    for variant, what in VARIANTS.items():
        runs = load("rietveld", variant)
        if runs is None:
            continue
        cells = [f"{runs[s]['fl_over_zn']:.3f}" for s in SAMPLES]
        tail = mean(runs[s]["fl_over_zn"] for s in SAMPLES[3:])
        print(f"| {variant}: {what} | " + " | ".join(cells) + f" | {tail:.3f} |")


def ponkcs_table(variants):
    for name in ("corundum", "fluorite", "zincite"):
        print(f"\n{name}, measured - weighed (esd), wt %:\n")
        print("| Variant | " + " | ".join(s[-2:] for s in SAMPLES) + " | inside ±0.35 |")
        print("|---" * (len(SAMPLES) + 2) + "|")
        for variant in variants:
            runs = load("ponkcs", variant)
            if runs is None:
                continue
            b = [runs[s][name]["bias"] for s in SAMPLES]
            cells = [f"{runs[s][name]['bias']:+.2f} ({esd_text(runs[s][name]['esd'], '.2f')})"
                     for s in SAMPLES]
            inside = sum(abs(x) <= 0.35 for x in b)
            print(f"| {variant} | " + " | ".join(cells) + f" | {inside} of 8 |")


if __name__ == "__main__":
    rietveld_table()
    ponkcs_table(["base", "fl_biso_pure", "biso_pure", "ionic_fl"])
    for variant in ("base", "fl_biso_pure", "biso_pure", "ionic_fl"):
        runs = load("ponkcs", variant)
        if runs:
            r = runs["cpd-1e"]
            print(f"{variant}: ZM = {r['zm']:.1f} ± {esd_text(r['zm_esd'], '.1f')}")
