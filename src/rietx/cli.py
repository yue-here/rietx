"""The ``rietx`` command-line entry point.

Deliberately tiny: the package is API-first, and the CLI exists for the few
things that are genuinely terminal-shaped — watching a running refinement,
summarising an event log or a batch's runs after the fact, rendering a result file, launching the settings-comparison UI, and asking "what
is the cell of this pattern I just collected?".

``rietx index`` prints the **candidate list**, never one cell.  Its exit status
is 0 when the search listed any candidate and 1 when it listed none.
"""

from __future__ import annotations

import argparse
import sys

from ._nearmiss import check_choice, did_you_mean


def _utf8_output() -> None:
    """Pin this CLI's own output to UTF-8, whatever the console code page is.

    The prose this package prints carries ``Å``, ``θ``, ``°`` and ``Kα``, and
    ``skill --print`` emits a whole UTF-8 document.  A Windows *console* has
    been UTF-8 since PEP 528, but a captured **pipe** falls back to the ANSI
    code page, and cp1252 cannot encode ``α``: on the nightly's Windows runner
    both ``rietx skill --print`` and ``rietx index --help`` exited 1 with
    ``UnicodeEncodeError`` (run 33251188429).

    ``examples/`` met the same wall in WP-1003 and pinned the pipe from the
    *test* side, on the argument that a reader runs those scripts interactively
    and only the capture is cp1252.  That argument does not reach here: the
    documented purpose of ``skill --print`` is to be piped into a harness that
    reads no skills, so for this command the pipe **is** the consumer.  A
    document is handed over whole or not at all, which also rules out
    ``errors="replace"`` — ``K?`` in an instruction an agent will follow is a
    corruption, not a degradation.

    Reconfiguring a stream already UTF-8 is a no-op, and a stream that cannot
    be reconfigured at all (a pytest capture object, a closed stream) is left
    as it is rather than made an error of its own.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):
            pass


class CommandParser(argparse.ArgumentParser):
    """``argparse``'s parser, naming the option a misspelt one is close to.

    Every ``rietx`` command parses with it (``tests/test_stored_words.py``).
    """

    def parse_args(self, args=None, namespace=None):
        known, extra = self.parse_known_args(args, namespace)
        if extra:
            options = [o for action in self._actions for o in action.option_strings]
            hints = [did_you_mean(word.partition("=")[0], options, n=1)
                     for word in extra if word.startswith("-")]
            self.error("; ".join([f"unrecognized arguments: {' '.join(extra)}",
                                  *filter(None, hints)]))
        return known


def main(argv: list[str] | None = None) -> int:
    _utf8_output()
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: rietx <command> [...]\n\n"
              "commands:\n"
              "  gui [PROJECT.rex] [--scratch | --watch] [--port N] [--no-open]\n"
              "                                    the refinement GUI (localhost)\n"
              "  watch [dir] [--port N] [--open] [--read-only]\n"
              "                                    list and watch the runs under a directory\n"
              "  events <events.jsonl | run dir> [--json]\n"
              "                                    summarise an event log, run by run\n"
              "  runs [dir] [--label NAME] [--json]\n"
              "                                    summarise the runs under a directory,\n"
              "                                    job by job\n"
              "  html <result.json> <out.html> [--pattern N]\n"
              "                                    render a saved RefinementResult to HTML\n"
              "  index <pattern> --wavelength A [...]\n"
              "                                    determine the unit cell of an unknown\n"
              "                                    phase (rietx index --help)\n"
              "  compare [--data DIR] [--port N] [--open]\n"
              "                                    browser UI comparing refinement\n"
              "                                    settings on the bundled standards\n"
              "  skill [--path | --print [SECTION] | --install [DIR]]\n"
              "                                    the agent skill: where it is, its\n"
              "                                    text, or install it into a repo\n"
              "                                    (rietx skill --help)")
        return 0

    command, rest = argv[0], argv[1:]
    if command not in COMMANDS:
        hint = did_you_mean(command, COMMANDS, n=1)
        print(f"rietx: unknown command {command!r}{'; ' if hint else ''}{hint} "
              "(try --help)", file=sys.stderr)
        return 2
    return COMMANDS[command](rest)


def _gui(argv: list[str]) -> int:
    from .gui.server import main as gui_main

    return gui_main(argv)


def _watch(argv: list[str]) -> int:
    from .watch import main as watch_main

    watch_main(argv)
    return 0


def _compare(argv: list[str]) -> int:
    from .compare_app import main as compare_main

    return compare_main(argv)


def _html(argv: list[str]) -> int:
    p = CommandParser(
        prog="rietx html",
        description="Write a saved RefinementResult as a standalone HTML page.")
    p.add_argument("result", help="a RefinementResult saved as JSON")
    p.add_argument("out", help="the HTML file to write")
    p.add_argument("--pattern", type=int, default=None, metavar="N",
                   help="which pattern of a joint fit to draw, counting from 0; "
                        "a joint result of several is refused without it, and "
                        "the refusal lists them")
    args = p.parse_args(argv)
    from pydantic import ValidationError

    from .schemas.results import RefinementResult
    from .viz.html import write_html

    try:
        with open(args.result, encoding="utf-8") as fh:
            result = RefinementResult.model_validate_json(fh.read())
    except OSError as exc:
        p.error(f"cannot read {args.result}: {exc.strerror or exc}")
    except ValueError as exc:       # a pydantic report, or bytes that are not text
        why = (exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc))
        p.error(f"{args.result} is not a RefinementResult saved as JSON: {why}")
    # a single fit is its own pattern 0
    n = max(1, len(result.patterns))
    if args.pattern is None and n > 1:
        listed = "".join(f"\n  --pattern {h}  {q.label}  Rwp={q.statistics.rwp:.4f}"
                         for h, q in enumerate(result.patterns))
        p.error(f"{args.result} holds a joint fit of {n} patterns, and a page "
                f"draws one: pass --pattern <n>{listed}")
    if args.pattern is not None and not 0 <= args.pattern < n:
        p.error(f"--pattern {args.pattern}: {args.result} holds {n} pattern(s), "
                f"counted from 0")
    if result.patterns:
        result = result.for_pattern(args.pattern or 0)
    try:
        write_html(result, args.out)
    except OSError as exc:
        p.error(f"cannot write {args.out}: {exc.strerror or exc}")
    print(f"wrote {args.out}")
    return 0


def _events(argv: list[str]) -> int:
    """``rietx events`` — an event log after the fact, one run at a time.

    Terminal-shaped for the reason ``html`` is: the run happened somewhere
    else, and the question is asked of the file it left.  Thin over
    :func:`rietx.history.aggregate.summarize_events`, so a CI job can call
    either; ``--json`` is that function's answer, serialised.
    """
    p = CommandParser(
        prog="rietx events",
        description="Summarise an events.jsonl run by run: fits and stages "
                    "(or a structure solution's units) "
                    "counted, wall clock per stage, the termination "
                    "histogram, the most-held paths, first and last Rwp.")
    p.add_argument("log", help="an events.jsonl, or a run directory holding one")
    p.add_argument("--json", action="store_true",
                   help="print the summary as JSON instead of text")
    try:
        args = p.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)

    from .history.aggregate import summarize_events

    try:
        summary = summarize_events(args.log)
    except FileNotFoundError as exc:
        print(f"rietx events: {exc}", file=sys.stderr)
        return 2
    print(summary.model_dump_json(indent=1) if args.json else summary)
    return 0


def _runs(argv: list[str]) -> int:
    """``rietx runs`` — the run directories under a root, job by job (WP-1464).

    ``events`` reads one log; this reads the many directories a batch leaves,
    because a person checks an overnight screen from the shell.  Thin over
    :func:`rietx.runs.job_summary`; ``--json`` is that function's answer,
    serialised, as ``events --json`` is.
    """
    p = CommandParser(
        prog="rietx runs",
        description="Summarise the recorded runs under a directory, one block "
                    "per label: runs counted by state, the wall clock from "
                    "first start to last end, the slowest run against the "
                    "median, failed runs timed too, and how long the runs "
                    "still going have gone so far.")
    p.add_argument("directory", nargs="?", default=None,
                   help="directory to scan (default: the working directory, "
                        "as rietx watch)")
    p.add_argument("--label", default=None, metavar="NAME",
                   help="only the runs whose label= matches NAME, a glob "
                        "('screen-1/*'), summarised as one job")
    p.add_argument("--json", action="store_true",
                   help="print the summary as JSON instead of text")
    try:
        args = p.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)

    from pathlib import Path

    from .runs import job_summary

    if args.directory is not None and not Path(args.directory).is_dir():
        print(f"rietx runs: {args.directory} is not a directory",
              file=sys.stderr)
        return 2
    summary = job_summary(args.directory, label=args.label)
    print(summary.model_dump_json(indent=1) if args.json else summary)
    return 0


def _skill(argv: list[str]) -> int:
    """``rietx skill`` — the agent-facing protocol, and how it reaches a repo.

    Terminal-shaped for the same reason ``index`` is: the three questions here
    are asked *about the installation* rather than about a refinement.  Where is
    the skill (so a harness can be pointed at it)?  What does it say (for a
    harness that reads no skills, and takes plain text)?  And put it in this
    repository (so every harness working here finds it).

    ``--install`` prints the `AGENTS.md` / `CLAUDE.md` snippet and never writes
    it: see :mod:`rietx.skill` on why those files stay their owner's.
    """
    from . import skill as skill_module

    p = CommandParser(
        prog="rietx skill",
        description="The rietx agent skill (agentskills.io format): print its "
                    "path, print its text, or install it into a repository.")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--path", action="store_true",
                      help="print the skill directory this build carries")
    mode.add_argument("--print", nargs="?", const="SKILL", metavar="SECTION",
                      dest="print_section",
                      help="print the skill as text: the body by default, a "
                           "reference file by name, or 'all' for the tree")
    mode.add_argument("--install", nargs="?", const=".", metavar="DIR",
                      help="install into DIR (default the current directory): "
                           "one copy in .agents/skills/, a link from each "
                           "requested harness's own directory")
    mode.add_argument("--list-agents", action="store_true",
                      help="print the harness table with its sources and dates")
    p.add_argument("--user", action="store_true",
                   help="install for the user (~) rather than into a project")
    p.add_argument("--agent", action="append", default=None, metavar="NAME",
                   help="harness to link for; repeatable (default: "
                        + ", ".join(skill_module.DEFAULT_AGENTS) + ")")
    p.add_argument("--copy", action="store_true",
                   help="copy rather than symlink (always so on Windows)")
    args = p.parse_args(argv)

    if args.list_agents:
        width = max(len(h.name) for h in skill_module.HARNESSES)
        for h in skill_module.HARNESSES:
            print(f"{h.name:<{width}}  {h.project_dir:<18}  {h.user_dir:<24}  "
                  f"{h.label} ({h.verified}) {h.source}")
        return 0

    if args.print_section is not None:
        try:
            print(skill_module.read(args.print_section))
        except KeyError as exc:
            print(f"rietx skill: {exc.args[0]}", file=sys.stderr)
            return 2
        return 0

    if args.install is not None:
        agents = tuple(args.agent) if args.agent else skill_module.DEFAULT_AGENTS
        try:
            written = skill_module.install(args.install, user=args.user,
                                           agents=agents, copy=args.copy)
        except KeyError as exc:
            print(f"rietx skill: {exc.args[0]}", file=sys.stderr)
            return 2
        except OSError as exc:
            print(f"rietx skill: cannot install into {args.install}: {exc}",
                  file=sys.stderr)
            return 2
        print(f"skill installed at {written['canonical']}")
        for name in agents:
            target = written[name]
            note = " (already there)" if target == written["canonical"] else ""
            print(f"  {name}: {target}{note}")
        print("\nAdd these two lines to the project's AGENTS.md or CLAUDE.md "
              "(not written for you):\n")
        print(skill_module.instructions_snippet())
        return 0

    # --path, and the bare default: the question a harness asks first
    path = skill_module.skill_path()
    if path is None:
        print("rietx skill: this build carries no skill directory",
              file=sys.stderr)
        return 1
    print(path)
    return 0


def _index(argv: list[str]) -> int:
    """``rietx index`` — terminal-shaped because "what is this cell?" is a
    question you ask about a file you just collected.

    It prints the **candidate list**, never one cell: the API has no ``.cell`` and
    the CLI must not invent one.  The exit code says whether the search listed
    anything: 0 with at least one candidate, 1 with none.  Which candidate to
    trust is the reader's call, on the grades and reasons printed (Yue,
    2026-12-22, WP-2007).
    """
    p = CommandParser(
        prog="rietx index",
        description="Determine the unit cell of an unknown phase from a powder "
                    "pattern. Prints every candidate with its confidence and the "
                    "reasons it is not higher; exits 0 if it lists any candidate "
                    "and 1 if it lists none.")
    # from the registry, because this string was already stale once: it named
    # five extensions and no pdCIF suffix while three readers were registered
    from .io.readers import PATTERN_FORMATS
    p.add_argument("pattern", help="pattern file — " + ", ".join(
        sorted({e for f in PATTERN_FORMATS if f.refuses is None
                for e in f.extensions})) + ", or any two/three-column ASCII")
    p.add_argument("--scan", type=int, default=None,
                   help="which scan to read, counting from 0, in a file that "
                        "holds several; such a file is refused without it, "
                        "and the refusal lists each scan's range and step")
    p.add_argument("--wavelength", type=float, required=True,
                   help="primary wavelength in Å. A single line: for a lab Kα "
                        "doublet build the Instrument in python "
                        "(Instrument.bragg_brentano(radiation='CuKa')) and call "
                        "index_pattern — peak picking recognises the Kα2 alias of "
                        "each line and a one-line source cannot")
    p.add_argument("--geometry", default="debye_scherrer",
                   choices=("debye_scherrer", "bragg_brentano",
                            "flat_plate_transmission"))
    p.add_argument("--radius", type=float, default=None,
                   help="goniometer radius in mm (required for bragg_brentano)")
    p.add_argument("--systems", default=None,
                   help="comma-separated crystal systems (default: all). A "
                        "restricted search reports what it did not cover rather "
                        "than concluding anything about the specimen")
    p.add_argument("--engines", default=None,
                   help="comma-separated engines (default: all — 'high' "
                        "confidence means every engine that ran agreed)")
    p.add_argument("--max-d", type=float, default=None,
                   help="longest principal d-spacing in Å (default 25); domain "
                        "size is what an exhaustive search pays for")
    p.add_argument("--min-d", type=float, default=None,
                   help="shortest principal d-spacing in Å (default 2)")
    p.add_argument("--budget", type=float, default=None,
                   help="wall-clock seconds per (engine x crystal system) slice "
                        "of the search (default 30 — so an unbounded "
                        "three-engine, seven-system run is up to 3x7x30 s of "
                        "search, before the probe and validation; --ceiling "
                        "prints the arithmetic). Under --total-budget no slice "
                        "runs past the search's time over the engines")
    p.add_argument("--total-budget", type=float, default=None,
                   help="wall-clock ceiling for the WHOLE run — search, probe "
                        "and validation. The run returns what was reached and "
                        "INDEX_BUDGET_EXHAUSTED names the systems truncated or "
                        "not reached. Overrides the preset's ceiling")
    p.add_argument("--preset", default=None,
                   help="search preset (default 'quick': every engine and "
                        "system under a whole-run ceiling, truncation reported; "
                        "'full': no ceiling, the pre-1.0 behaviour)")
    p.add_argument("--ceiling", action="store_true",
                   help="print the pre-run cost ceiling for these options — "
                        "worst-case arithmetic and the measured typical range — "
                        "and exit without searching")
    p.add_argument("--shift-allowance", type=float, default=None,
                   help="a MEASURED systematic 2θ allowance in degrees — the "
                        "shift's amplitude a window must span, not the residual "
                        "scatter a template leaves; without one the engines "
                        "assume 0.05° and cap confidence, because a cell found "
                        "in a widened window absorbs the shift")
    p.add_argument("--formula", default=None,
                   help="the specimen's chemical formula (e.g. C7H6O2; write a "
                        "hydrate with '·'). Each candidate records the "
                        "formula units it holds by Hofmann's (2002) volumes "
                        "(formula_units); it never narrows the search")
    p.add_argument("--temperature", type=float, default=None,
                   help="the pattern's temperature in K, for --formula's "
                        "volumes (default 298); needs --formula")
    p.add_argument("--no-flag-contamination", action="store_true",
                   help="keep lines at the Kβ and tungsten Lα positions of the "
                        "strongest reflections in the search. By default they "
                        "are left out when at least five of the eight strongest "
                        "carry one at a common intensity ratio, and "
                        "PEAK_CONTAMINATION_LINE lists them. Pass it for a "
                        "synchrotron or monochromated beam, or when a listed "
                        "line is real")
    p.add_argument("--no-validate", action="store_true",
                   help="skip the Pawley validation fit (caps every "
                        "candidate at medium)")
    p.add_argument("--json", metavar="FILE", default=None,
                   help="write the full IndexingResult as JSON")
    args = p.parse_args(argv)

    def words(typed: str | None) -> tuple[str, ...] | None:
        return tuple(w.strip() for w in typed.split(",")) if typed else None

    from .indexing.engines import SEARCH_PRESETS, check_search_words, engine_names

    systems, engines = words(args.systems), words(args.engines)
    # a word no search knows, or a bad formula or temperature, is a usage error, refused before the
    # pattern is read, never a traceback from deep in the run; and a flag that
    # would change nothing is refused rather than ignored.  The words are
    # check_formula_input's, which a project file's IndexingControls refuses
    # with too
    from .crystallography.atomic_volume import TABLE_TEMPERATURE, check_formula_input

    try:
        check_search_words(systems=systems)
        for name in engines or ():
            check_choice("engines", name, engine_names())
        if args.preset is not None:
            check_choice("preset", args.preset, SEARCH_PRESETS)
        check_formula_input(args.formula, args.temperature)
    except ValueError as exc:
        p.error(str(exc))
    temperature = TABLE_TEMPERATURE if args.temperature is None else args.temperature

    from .indexing import SearchSpec, index_pattern
    from .io.formats.base import ScanNotChosen
    from .io.readers import read_pattern
    from .schemas.instrument import Geometry, Instrument

    # what the reader repaired or assumed goes to stderr before anything else:
    # a reversed scan or a dropped duplicate changes the numbers below it, and
    # the CLI is one of the two consumers the GUI preview would otherwise leave
    # blind (the other is the API)
    read_notes: list = []
    try:
        data = read_pattern(args.pattern, diagnostics=read_notes,
                            **({} if args.scan is None else {"scan": args.scan}))
    except ScanNotChosen as exc:
        # the reader's listing in the command line's own spelling
        p.error(str(exc).replace("scan=<n>", "--scan <n>")
                .replace(", or call list_scans(path) for them as data", "")
                .replace("  scan=", "  --scan "))
    for note in read_notes:
        print(note, file=sys.stderr)
    instrument = Instrument.debye_scherrer(wavelength=args.wavelength)
    if args.geometry != "debye_scherrer":
        # built rather than assigned: Geometry's validator refuses a
        # bragg_brentano with no radius, and that refusal is the point
        instrument = instrument.model_copy(update={"geometry": Geometry(
            kind=args.geometry, goniometer_radius_mm=args.radius)})
    spec_kw: dict = {}
    if systems:
        spec_kw["systems"] = systems
    for name, value in (("min_d_axis", args.min_d), ("max_d_axis", args.max_d),
                        ("budget_seconds", args.budget),
                        ("total_budget_seconds", args.total_budget),
                        ("shift_allowance_deg", args.shift_allowance)):
        if value is not None:
            spec_kw[name] = value
    spec = SearchSpec(**spec_kw)

    if args.ceiling:
        _print_ceiling(spec, engines, validate=not args.no_validate)
        return 0

    result = index_pattern(data=data, instrument=instrument,
                           spec=spec, preset=args.preset, engines=engines,
                           validate=not args.no_validate,
                           flag_contamination=not args.no_flag_contamination,
                           formula=args.formula, temperature=temperature)
    print(result)
    if args.json:
        from pathlib import Path

        Path(args.json).write_text(result.model_dump_json(indent=2),
                                   encoding="utf-8")
        print(f"\nwrote {args.json}")
    return 0 if result.candidates else 1


def _print_ceiling(spec, engine_names, *, validate: bool) -> None:
    """The pre-run cost answer, printed with its own epistemics: the search and
    probe lines are arithmetic the per-system budgets enforce, the validation
    line is a measured range, and the typical line is why the worst case is not
    an ETA (``engines.estimate_ceiling``)."""
    from .indexing.engines import estimate_ceiling

    est = estimate_ceiling(spec, engines=engine_names, validate=validate)
    lo, hi = est.validation_seconds_each
    t_lo, t_hi = est.typical_seconds
    print(f"worst case: {est.worst_case_seconds:.0f} s   "
          f"(search {est.search_seconds:.0f} + probe {est.probe_seconds:.0f}, "
          "arithmetic on the per-system budgets; "
          f"+ validation {est.validation_calls} fits x {lo:g}-{hi:g} s, "
          "a measured range — the fit's cost is data-dependent)")
    print(f"measured typical: {t_lo:g}-{t_hi:g} s per real dataset "
          "(searches finish their systems early far more often than not)")
    print(f"a --total-budget binds within ~{est.granularity_seconds:g} s "
          "(the longest uninterruptible stretch)")
    if est.unmodelled:
        print(f"NOT modelled: engine(s) {', '.join(est.unmodelled)} — "
              "the worst case above omits their cost")


#: The commands by name: what :func:`main` runs, and what it offers for a
#: misspelt one.
COMMANDS = {"gui": _gui, "watch": _watch, "events": _events, "runs": _runs,
            "html": _html, "index": _index, "compare": _compare, "skill": _skill}


if __name__ == "__main__":
    raise SystemExit(main())
