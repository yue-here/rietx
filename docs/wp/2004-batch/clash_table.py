"""WP-2004's clash table: count, over the reports `clash_plant.py` kept, each pair of
statements that read one misfit.  Writes `clash_counts.json` beside this file.
usage: python clash_table.py <folder of rows_*.pkl> [output file]"""
import collections
import glob
import json
import pathlib
import pickle
import sys

import numpy as np

POSITION = {"refine_zero_shift", "refine_sample_displacement", "refine_sample_transparency",
            "refine_capillary_offset_along_beam", "refine_capillary_offset_across_beam", "refine_cell"}
SAMPLE = {"refine_sample_size_broadening": ("inv_cos_theta", "lor_size"),
          "refine_sample_strain_broadening": ("tan_theta", "lor_strain")}
WIDTH = {*SAMPLE, "refine_profile_widths"}
INTENSITY = {"refine_biso", "refine_scale", "refine_preferred_orientation"}
SURE = 0.25                      # reading aid for the table alone, no rule of the package's


def features(r):
    p = r["rep"]
    tt, y_obs, y_calc, y_bkg, sigma, ticks = r["curves"]
    active = {a["kind"]: a["confidence"] for a in p["suggested_actions"] if not a["vetoed_by"]}
    lines = np.sort(np.concatenate([np.asarray(v) for v in ticks.values()]))
    att = p["attribution"]

    def width(t):
        return min(att, key=lambda a: abs(a["mean_two_theta"] - t))["mean_fwhm"] if att else r["fwhm"]
    obs = [u for u in p["unmatched"] if u["kind"] == "unmatched_obs"]
    dips = []                    # net observed over net calculated intensity at each unmatched_calc
    beside = 0
    for u in p["unmatched"]:
        if u["kind"] != "unmatched_calc":
            continue
        t = lines[np.argmin(np.abs(lines - u["two_theta"]))]
        near = np.abs(tt - t) <= 2 * width(t)
        calc = (y_calc - y_bkg)[near].sum()
        if calc > 0:
            dips.append(float((y_obs - y_bkg)[near].sum() / calc))
            beside += any(abs(v["two_theta"] - t) <= 1.5 * width(t) for v in obs)
    strong = [u for u in obs if u["height_over_sigma"] > 8 and not (u["flank"] and u["flank"]["on_flank"])]
    phase, bg = p.get("unidentified_phase"), p["background"]
    trends = {t["observable"]: t for t in p["trends"]}
    floor = 0
    for kind, (template, field) in SAMPLE.items():
        if kind in active:
            c = next(t["coefficient"] for t in trends["width"]["templates"] if t["name"] == template)
            floor += c < 0 and max(r["widths"][field]) <= 0
    return dict(
        std=r["std"], how=r["how"], fault=r["fault"], size=r["size"], refit=r["refit"], gof=p["gof"], k=active,
        abstained=p["abstained_kind"], passed=sum(a["gates_passed"] for a in att),
        misfit=sum(a["chi2_share"] for a in att if a["has_significant_misfit"]),
        read=sum(a["chi2_share"] for a in att if a["gates_passed"]),
        obs=len(obs), dips=dips, beside=beside,
        on_line=sum(bool(np.min(np.abs(lines - u["two_theta"])) <= 0.4 * width(u["two_theta"])) for u in obs),
        left_out=len(strong) - phase["n_foreign"] - phase["n_shift_matched"] if phase else 0,
        stiff=bg["off_region_chi2_reduced"] >= 3 and (bg["off_region_durbin_watson"] or 9) < 1,
        absorbed=bg["worst_absorption"] or 0.0, gap=p["lebail_gap"]["ratio"],
        texture=any(t["detected"] for t in p["texture"]), strain=any(t["detected"] for t in p["strain"]),
        floor=floor, trends=trends, codes={d[0] for d in r["diags"]}, id=p["identifiability"],
        micro=p["microstructure"], predicted={a["expected_delta_chi2"] for a in p["suggested_actions"]} - {None})


def position_named(f):
    sure = {k: v for k, v in f["k"].items() if k in POSITION}
    return max(sure, key=sure.get) if sure and max(sure.values()) >= 0.5 else None


PAIRS = {
    "region gates passed | layer abstained": lambda f: f["abstained"] and f["passed"],
    "immature by Rwp | 40 % of the misfit readable": lambda f: (
        f["abstained"] == "immature" and f["misfit"] > .2 and f["read"] >= .4 * f["misfit"]),
    "abstained | texture, strain or gap >= 1.5 speaks": lambda f: (
        f["abstained"] and (f["texture"] or f["strain"] or f["gap"] >= 1.5)),
    "off-region systematic | unmatched_obs listed": lambda f: f["stiff"] and f["obs"],
    "off-region systematic | background absorbs >= 0.3": lambda f: f["stiff"] and f["absorbed"] >= .3,
    "off-region systematic | width suggestion": lambda f: f["stiff"] and WIDTH & f["k"].keys(),
    "impurity suggested | none planted": lambda f: f["fault"] != "impurity" and "add_impurity_phase" in f["k"],
    "impurity suggested | position suggestion": lambda f: "add_impurity_phase" in f["k"] and POSITION & f["k"].keys(),
    "strong peaks left to the shift | any": lambda f: f["left_out"],
    "strong peaks left to the shift | no position suggestion": lambda f: f["left_out"] and not POSITION & f["k"].keys(),
    "texture detected | impurity suggested": lambda f: f["texture"] and "add_impurity_phase" in f["k"],
    "texture detected | Biso or scale suggestion": lambda f: f["texture"] and {"refine_biso", "refine_scale"} & f["k"].keys(),
    "texture detected | strain detected": lambda f: f["texture"] and f["strain"],
    "gap <= 1.1 | intensity suggestion": lambda f: f["gap"] <= 1.1 and INTENSITY & f["k"].keys(),
    "gap <= 1.1 | intensity suggestion above 0.25": lambda f: (
        f["gap"] <= 1.1 and any(f["k"].get(k, 0) > SURE for k in INTENSITY)),
    "gap >= 1.5 | no intensity suggestion": lambda f: f["gap"] >= 1.5 and not INTENSITY & f["k"].keys(),
    "gap >= 1.5 | position or width suggestion above 0.25": lambda f: (
        f["gap"] >= 1.5 and any(f["k"].get(k, 0) > SURE for k in POSITION | WIDTH)),
    "strain detected | none planted, simulated": lambda f: f["strain"] and f["how"] == "sim" and f["fault"] != "strain_dir",
    "strain detected | size or strain suggestion": lambda f: f["strain"] and SAMPLE.keys() & f["k"].keys(),
    "sample width suggested | its value at the floor": lambda f: f["floor"],
    "sample width suggested | instrument widths suggested": lambda f: SAMPLE.keys() & f["k"].keys() and "refine_profile_widths" in f["k"],
    "two or more position suggestions": lambda f: len(POSITION & f["k"].keys()) > 1,
    "two or more position suggestions | called separable": lambda f: (
        len(POSITION & f["k"].keys()) > 1 and f["trends"]["position"]["separable"]),
    "zero or cell planted, short refit | one named at 0.5": lambda f: (
        f["fault"] in ("zero", "cell") and f["refit"] == "short" and position_named(f)),
    "zero or cell planted, short refit | the wrong one named at 0.5": lambda f: (
        f["fault"] in ("zero", "cell") and f["refit"] == "short"
        and position_named(f) not in (None, {"zero": "refine_zero_shift", "cell": "refine_cell"}[f["fault"]])),
    "asymmetry suggested | none planted, simulated": lambda f: "refine_axial_asymmetry" in f["k"] and f["how"] == "sim",
    "Biso suggested | scale suggested": lambda f: {"refine_biso", "refine_scale"} <= f["k"].keys(),
    "PEAK_WIDTH_LAW_MISMATCH | the widths planted right, simulated": lambda f: (
        "PEAK_WIDTH_LAW_MISMATCH" in f["codes"] and f["how"] == "sim"
        and f["fault"] not in ("too_narrow", "too_broad", "strain_dir")),
    "MODEL_FAR_FROM_DATA | immature": lambda f: "MODEL_FAR_FROM_DATA" in f["codes"] and f["abstained"] == "immature",
    "GoF squared | chi2_reduced, apart by 1e-6": lambda f: abs(f["gof"] ** 2 / f["id"]["chi2_reduced"] - 1) > 1e-6,
    "width trend separable | microstructure separable, unlike": lambda f: any(
        b["separable"] is not None and b["separable"] != f["trends"]["width"]["separable"] for b in f["micro"]),
    "expected_delta_chi2 | more than one value in a report": lambda f: len(f["predicted"]) > 1,
}

if __name__ == "__main__":
    rows = []
    for path in sorted(glob.glob(f"{sys.argv[1]}/rows_*.pkl")):
        with open(path, "rb") as fh:
            rows += [features(r) for r in pickle.load(fh)]
    out = {"reports": len(rows), "standards": sorted({f["std"] for f in rows}),
           "reports_by_fault": dict(collections.Counter(f["fault"] for f in rows)),
           "suggestions_by_fault": {k: dict(collections.Counter(f["fault"] for f in rows if k in f["k"]))
                                    for k in sorted({k for f in rows for k in f["k"]})},
           "pairs": {}}
    for name, test in PAIRS.items():
        hit = [f for f in rows if test(f)]
        out["pairs"][name] = {"reports": len(hit), "standards": len({f["std"] for f in hit}),
                              "by_fault": dict(collections.Counter(f["fault"] for f in hit))}
    dips = np.array([d for f in rows for d in f["dips"]])
    shift = np.array([d for f in rows if f["fault"] == "zero" and f["size"] == .2 or f["fault"] == "too_broad" for d in f["dips"]])
    out["unmatched_calc"] = {"rows": len(dips), "holding_90_percent": round(float((dips >= .9).mean()), 3),
                             "holding_under_half": round(float((dips < .5).mean()), 3),
                             "beside_an_unmatched_obs": round(sum(f["beside"] for f in rows) / len(dips), 3),
                             "zero_0.2_or_too_broad_holding_90_percent": round(float((shift >= .9).mean()), 3)}
    out["unmatched_obs"] = {"rows": sum(f["obs"] for f in rows),
                            "on_a_reflection_for_the_satellite_arm": sum(f["on_line"] for f in rows)}
    target = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(__file__).with_name("clash_counts.json")
    target.write_bytes((json.dumps(out, indent=1) + "\n").encode())
    print(out["reports"], *(f"{v['reports']:4d} {v['standards']} {k}" for k, v in out["pairs"].items()), sep="\n")
    print(out["unmatched_calc"], out["unmatched_obs"])
