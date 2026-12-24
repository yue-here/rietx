"""The agent's only sanctioned call path into a refinement (WP-1053).

It called the package's JSON envelope until WP-1303 retired that; the request
and response shapes are unchanged, because they were always this protocol's
rather than the package's, and :func:`run_request` below now runs them against
``Refinement.fit`` directly.

The shim, not the prompt, enforces the condition — an agent can ignore a
prompt; it cannot un-strip a response:

- the request is always ``episode.json`` (fixed) plus ``overlay.json``
  restricted to ``plan`` / ``mode`` / ``two_theta_limits`` — the agent
  structurally cannot touch the pattern or the starting parameter values;
- ``include_report`` and ``include_trajectory`` come from the **sibling**
  condition marker (``<episode_dir>.condition.json`` — outside the
  workspace, PROTOCOL.md 2.0), never from the agent: they are set on the
  request (so the package never builds what this condition withholds) **and**
  popped from the response (so a package default can never leak one back in);
- the 2.2 execution projection comes from the same marker (PROTOCOL.md 2.2):
  ``include_execution: false`` pops WP-1106's ``execution`` from every
  delivered action — response *shape*, not withholding, and inert when the
  report is withheld.  Its sibling, the placement arm, moved the
  identifiability sentence out of ``report.summary``.  The package stopped
  writing that sentence in thresholds version 1.29, so a marker asking for
  the arm is refused;
- every call is appended to ``calls.jsonl`` (the record the scorer and the
  call count come from, never the agent's self-report), with the bulk curve
  arrays elided — the fit is deterministic from episode + overlay, so the
  curves are reproducible, and what the agent saw is exactly what was logged.
  The log lives in the workspace, so it carries **no condition echo** — in
  1.1 each record repeated ``condition``/``include_report``/
  ``include_trajectory``, which was the same leak as the in-dir marker; the
  delivered response shape is itself the auditable evidence;
- calls beyond ``max_calls`` are refused (a runaway guard, never a timer),
  and a refused call is logged but does not count against the budget.

Usage (from the repository root)::

    python -m tests.eval_report_agent.run_refine EPISODE_DIR
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ALLOWED_OVERLAY_KEYS = frozenset({"plan", "mode", "two_theta_limits"})

#: every key a request may carry, after the overlay is merged in.  The shim
#: owns this vocabulary since WP-1303 — the package's request union used to —
#: so an episode key nobody reads is refused here rather than validated away
REQUEST_KEYS = frozenset({"task", "structure", "instrument", "pattern", "mode",
                          "plan", "two_theta_limits", "include_report",
                          "report_trajectory"})

#: bulk per-point arrays elided from the logged/printed response; each is
#: replaced by its length so the elision is visible, never silent
_BULK_KEYS = ("two_theta", "y_obs", "y_calc", "y_background", "sigma")


def _refusal(code: str, message: str) -> dict:
    """The envelope grammar, one grammar for every failure the agent can see,
    so it branches on ``ok``/``error.code`` whether the shim refused the call
    or the fit did."""
    return {"ok": False, "error": {"code": code, "message": message}}


def run_request(request: dict) -> dict:
    """One refinement request → the response envelope; never raises.

    The package answered this shape until WP-1303 retired its JSON module;
    retiring it moved the recipe here, which is where it belonged — the
    envelope is the **eval protocol's** contract (PROTOCOL.md), read by the
    scorer and the agent, and nothing outside this harness ever called it.
    What the package contributes is unchanged and is the whole of the work:
    ``Refinement.fit`` and ``Refinement.report``, dumped with
    ``model_dump(mode="json")``.

    Three error codes, the ones a request can actually reach here:
    ``INVALID_REQUEST`` (a key or a model the shim will not build),
    ``NO_PHASES`` (a structure with nothing to refine — the engine's own
    refusal, kept apart because "index it first" is not "retry"), and
    ``REFINEMENT_FAILED`` for anything the engine raises.
    """
    from pydantic import ValidationError

    import rietx as rx
    from rietx.refine import NoPhasesError
    from rietx.schemas.plan import PlanSpec

    unknown = sorted(set(request) - REQUEST_KEYS)
    if unknown:
        return _refusal("INVALID_REQUEST",
                        f"unknown request key(s): {', '.join(unknown)}; "
                        f"allowed: {', '.join(sorted(REQUEST_KEYS))}")
    if request.get("task") != "refine":
        return _refusal("INVALID_REQUEST",
                        f"task must be \"refine\", not {request.get('task')!r}")
    try:
        structure = rx.Structure.model_validate(request["structure"])
        instrument = rx.Instrument.model_validate(request["instrument"])
        pattern = rx.PatternData.model_validate(request["pattern"])
        plan = request.get("plan", "mccusker_default")
        if not isinstance(plan, str):
            plan = PlanSpec.model_validate(plan)
    except (KeyError, ValidationError, TypeError) as exc:
        return _refusal("INVALID_REQUEST", f"{type(exc).__name__}: {exc}")

    limits = request.get("two_theta_limits")
    include_report = bool(request.get("include_report", True))
    # include_report is the master switch for report *content*: declining the
    # report and being handed one a rung at a time would make the report-off
    # arm of an A/B (WP-1053, WP-1059) not a report-off arm
    trajectory = bool(request.get("report_trajectory")) and include_report

    ref = rx.Refinement(structure, instrument)
    try:
        result = ref.fit(pattern, mode=request.get("mode", "rietveld"),
                         plan=plan,
                         two_theta_limits=tuple(limits) if limits else None,
                         stage_reports=trajectory)
        report = ref.report(plan=plan) if include_report else None
    except NoPhasesError as exc:
        return _refusal("NO_PHASES", str(exc))
    except Exception as exc:  # noqa: BLE001 — the envelope IS the error channel
        return _refusal("REFINEMENT_FAILED", f"{type(exc).__name__}: {exc}")

    response = {"ok": True, "result": result.model_dump(mode="json")}
    if report is not None:
        response["report"] = report.model_dump(mode="json")
    response["trajectory"] = [rung.model_dump(mode="json")
                              for rung in ref.stage_reports_]
    return response


def trim_response(response: dict) -> dict:
    """Elide bulk curve arrays from a response (in the ``result`` arm and any
    per-pattern slices); every parameter, statistic, diagnostic and the
    report survive intact."""
    trimmed = json.loads(json.dumps(response))  # deep copy, JSON types only
    result = trimmed.get("result")
    blocks = [result] if isinstance(result, dict) else []
    if isinstance(result, dict):
        blocks.extend(h for h in result.get("patterns", ())
                      if isinstance(h, dict))
    for block in blocks:
        for key in _BULK_KEYS:
            if isinstance(block.get(key), list):
                block[key] = {"elided_n_points": len(block[key])}
        if isinstance(block.get("ticks"), dict):
            block["ticks"] = {name: {"elided_n_ticks": len(pos)}
                              for name, pos in block["ticks"].items()}
        if isinstance(block.get("history"), list):
            block["history"] = {"elided_n_iterations": len(block["history"])}
    return trimmed


def _count_prior_calls(log_path: Path) -> int:
    """Non-refused calls already on the log — the budget counter."""
    if not log_path.exists():
        return 0
    n = 0
    with log_path.open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not json.loads(line).get("refused", False):
                n += 1
    return n


def _condition_path(episode_dir: Path) -> Path:
    """The sibling marker (``build_fixtures.condition_marker_path`` writes
    it): derived from the episode dir, never named in the prompt."""
    path = episode_dir.resolve()
    return path.parent / f"{path.name}.condition.json"


def _strip_execution(response: dict) -> None:
    """The 2.2 ``include_execution: false`` projection: pop WP-1106's
    ``execution`` field from every delivered action.  The trajectory's rung
    actions are covered too — no 2.2 cell combines the arms, but the
    guarantee is the condition's, not the matrix's."""
    report = response.get("report")
    if isinstance(report, dict):
        for action in report.get("suggested_actions") or []:
            if isinstance(action, dict):
                action.pop("execution", None)
    for rung in response.get("trajectory") or []:
        if isinstance(rung, dict):
            for action in rung.get("actions") or []:
                if isinstance(action, dict):
                    action.pop("execution", None)


def run_episode(episode_dir: Path) -> dict:
    """One shim call: merge, enforce, run, log.  Returns what it printed."""
    episode_bytes = (episode_dir / "episode.json").read_bytes()
    condition = json.loads(
        _condition_path(episode_dir).read_text(encoding="utf-8"))
    log_path = episode_dir / "calls.jsonl"

    overlay_path = episode_dir / "overlay.json"
    overlay = {}
    refusal = None
    if overlay_path.exists():
        try:
            overlay = json.loads(overlay_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            refusal = _refusal("OVERLAY_INVALID",
                               f"overlay.json is not valid JSON: {exc}")
            overlay = {"unparseable": True}
    if refusal is None and not isinstance(overlay, dict):
        refusal = _refusal("OVERLAY_INVALID", "overlay.json must be an object")
    if refusal is None:
        bad = sorted(set(overlay) - ALLOWED_OVERLAY_KEYS)
        if bad:
            refusal = _refusal(
                "OVERLAY_KEY_REFUSED",
                f"overlay key(s) {', '.join(bad)} refused; allowed: "
                f"{', '.join(sorted(ALLOWED_OVERLAY_KEYS))}")
    if refusal is None and condition.get("license_placement") == "statistics":
        refusal = _refusal(
            "CONDITION_RETIRED",
            "the placement arm moved a sentence the package no longer writes "
            "(thresholds version 1.29)")
    if refusal is None and _count_prior_calls(log_path) >= condition["max_calls"]:
        refusal = _refusal(
            "CALL_BUDGET_EXHAUSTED",
            f"the {condition['max_calls']}-call budget is spent; "
            "write answer.json")

    if refusal is not None:
        record = {"refused": True, "overlay": overlay, "response": refusal}
    else:
        request = json.loads(episode_bytes)
        request.update({k: overlay[k] for k in ALLOWED_OVERLAY_KEYS
                        if k in overlay})
        # the condition, never the agent, decides which halves of the report
        # surface exist.  Every 2.0 marker carries both keys (the 1.0
        # single-switch compatibility read died with the relocation: an old
        # marker is in the wrong place to be read at all)
        include_report = condition["include_report"]
        include_trajectory = condition["include_trajectory"]
        request["include_report"] = include_report
        request["report_trajectory"] = include_trajectory
        response = run_request(request)
        # the 2.2 projection (PROTOCOL.md 2.2), applied before the pops so it
        # sees the report; the ``.get`` default is the pre-2.2 shape, so a
        # marker without the key — an archived round's — means status quo
        if include_report and not condition.get("include_execution", True):
            _strip_execution(response)
        # asked for on the request, popped again here: the shim's guarantee is
        # that *the condition* decides, not a package default that could move
        if not include_report:
            response.pop("report", None)
        if not include_trajectory:
            response.pop("trajectory", None)
        # no condition echo: the log lives in the workspace (module docstring)
        record = {
            "refused": False,
            "episode_sha256": hashlib.sha256(episode_bytes).hexdigest(),
            "overlay": overlay,
            "response": trim_response(response),
        }

    with log_path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record) + "\n")
    return record["response"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("episode_dir", type=Path)
    args = parser.parse_args(argv)
    response = run_episode(args.episode_dir)
    json.dump(response, sys.stdout, indent=1)
    sys.stdout.write("\n")
    return 0 if response.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
