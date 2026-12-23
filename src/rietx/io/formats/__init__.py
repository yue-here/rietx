"""The pattern-format registry — one module per format, ordered for dispatch.

:data:`PATTERN_FORMATS` is the single ordered list every consumer reads: the
dispatch in :func:`rietx.io.readers.identify_format`, ``capabilities()``
(WP-1007, which must say what this build can actually open), and a project's
``DataRef`` (WP-1005, which records *which reader claimed the file*).

**The order is behaviour, not presentation** — the first format whose ``matches``
returns True reads the file — and it runs strongest evidence first:

1. **magic bytes** and container manifests, which no other format can imitate;
2. a **required first line** or XML root element, which the format's own spec
   mandates;
3. **suffix**, where the format has no in-band marker (pdCIF);
4. a **loose text sniff** (GSAS's ``BANK`` record anywhere in the first 64 kB);
5. the two/three-column ASCII catch-all, last **of the readers**;
6. one entry below even that: ``RAW_UNKNOWN``, which claims a binary ``.raw``
   only once every reader has already declined it.  It is a refusal rather than
   a reader, and its position is what makes it safe — reached last, it cannot
   shadow anything, so no ordering mistake can route a real Bruker or Philips
   file into a message that names six vendors and picks none.

Binary-claiming formats go first so nothing tries to decode their bytes as text.
"""

from __future__ import annotations

from .base import (
    HEAD_BYTES,
    METADATA_KEYS,
    READER_OPTIONS,
    Head,
    PatternFormat,
    ReaderOption,
    ScanInfo,
    ScanNotChosen,
    ascending,
    check_axis,
    decode,
    head,
    looks_binary,
    metadata,
    pattern_data,
    reader_options_for,
    require_scan,
    sigma_by_arithmetic,
    sigma_from_cps,
    sigma_from_scaled,
)
from .brml import BRML, read_brml
from .bruker_raw import BRUKER_RAW, read_bruker_raw
from .chi import CHI, read_chi
from .dif import DIF, read_dif
from .fullprof_ins0 import FULLPROF_INS0, read_fullprof_ins0
from .fullprof_ins8 import FULLPROF_INS8, read_fullprof_ins8
from .gpx import GPX, list_gpx_scans, read_gpx_pattern
from .gsas import GSAS, GSASBank, gsas_banks, read_gsas
from .hdf5 import HDF5, list_hdf5_scans, read_hdf5
from .pdcif import PDCIF, read_pdcif
from .peaklist import PEAK_LIST, read_peaklist
from .philips_rd import PHILIPS_RD, read_philips_rd
from .ras import RAS, read_ras
from .rasx import RASX, read_rasx
from .raw_unknown import RAW_UNKNOWN, read_unknown_raw
from .total_scattering import (
    TOTAL_SCATTERING,
    TotalScatteringRefused,
    read_total_scattering,
)
from .udf import UDF, read_udf
from .uxd import UXD, read_uxd
from .xrdml import XRDML, read_xrdml
from .xy import XY, read_xy
from .zip_collection import ZIP_COLLECTION, read_zip_collection

#: Every format ``read_pattern`` accepts, **in dispatch order** (see above).
#: ``BRUKER_RAW`` is first: its magic bytes name the format *and* its version at
#: offset 0, which no other entry can imitate and which no other entry needs to
#: be told apart from.  ``PHILIPS_RD`` is second on the same grounds, and the
#: pair is disjoint by construction — ``RAW…`` against ``V3RD``/``V5RD`` — which
#: matters more here than usual, since ``.raw`` is written by six unrelated
#: vendors and ``.rd`` by two, so neither reader may trust a suffix.
#: ``HDF5`` is third on the same footing: an eight-byte signature at offset 0
#: that neither of the two above shares, recognised whether or not h5py is
#: installed, so a file this build cannot open is refused by name rather than
#: reaching ``XY`` as binary (WP-1316).  ``GPX`` follows (WP-1943): a ``.gpx`` is a
#: binary pickle stream, and its two-clause test (a pickle opcode at byte 0 *and*
#: a GSAS-II tree label in the head) overlaps none of the magics above it.
#: ``RASX`` and ``BRML`` follow, sharing a zip's magic and
#: separated by their manifests rather than by it.  ``ZIP_COLLECTION`` (WP-1315)
#: comes straight after them: a zip neither manifest claims is a plain archive,
#: claimed when it opens (counting its patterns, and refusing an archive that
#: holds none, is the read's, as ``looks_zip_collection`` says), and it sits above every
#: text sniff because a *stored* archive shows its first member's text to them
#: (``gsas`` claimed one by its ``BANK`` record and failed on the zip's bytes).
#: Then ``RAS``, ``UXD``,
#: ``XRDML`` and ``UDF``, each recognised by a first line, a root element or a
#: required pair of header keys its own spec mandates, which is stronger
#: evidence than the suffix and loose-text sniffs below them.  ``UDF`` sits with
#: that group and not lower: its two required keys are what the *parser* needs
#: to build an abscissa at all, so a file matching them is a ``.udf`` or is
#: nothing, and putting it below ``PDCIF``/``GSAS`` would only let a weaker
#: sniff answer first.  ``PEAK_LIST`` sits beside ``DIF``, the refusal it
#: copies; ``TOTAL_SCATTERING`` (issue #1240) beside both, above ``XY``, the
#: one entry its files fell to, so it can shadow no reader.
#: ``FULLPROF_INS0`` (issue #1834) sits directly above ``XY``: its sniff is the
#: loosest of the readers' bar ``XY``'s own (a count line, then rows of
#: numbers), so every stronger sniff answers first, and ``XY`` is the entry
#: its files fell to.  ``FULLPROF_INS8`` (issue #2019) sits directly above
#: ``FULLPROF_INS0``: both claim a start-step-end line, and PSI's ``lambda=``
#: line 2 is the evidence that tells its file from an ``Ins = 0`` one, which
#: ``FULLPROF_INS0`` would otherwise claim and refuse.  Every stronger sniff
#: still answers first.  ``RAW_UNKNOWN`` sits below ``XY``, for the reason in
#: the module docstring.
PATTERN_FORMATS: tuple[PatternFormat, ...] = (BRUKER_RAW, PHILIPS_RD, HDF5, GPX, RASX, BRML,
                                              ZIP_COLLECTION, RAS, UXD, XRDML,
                                              UDF, PDCIF, GSAS,
                                              CHI, DIF, PEAK_LIST,
                                              TOTAL_SCATTERING, FULLPROF_INS8,
                                              FULLPROF_INS0, XY, RAW_UNKNOWN)


def _supported_formats(*, without: tuple[PatternFormat, ...] = ()) -> str:
    """The readers this build has, as a refusal's "Supported:" list.

    Built from :data:`PATTERN_FORMATS`, so a format added tomorrow appears in
    it; ``refuses`` entries are formats recognised in order to be declined and
    are left out.  ``identify_format`` and the zip collection's empty-archive
    refusal both print it, so a file no reader claims and an archive none of
    whose members a reader claims name the same fix.  ``without`` leaves out
    formats that would not help this caller: the empty-archive refusal drops the
    zip collection, since a member that is itself a plain zip is skipped and a
    caller told a zip is supported would send the same archive again.
    """
    return ", ".join(f"{f.title} [{', '.join(f.extensions) or 'any'}]"
                     for f in PATTERN_FORMATS if f.refuses is None and f not in without)


__all__ = [
    "HEAD_BYTES",
    "METADATA_KEYS",
    "PATTERN_FORMATS",
    "READER_OPTIONS",
    "GSASBank",
    "Head",
    "PatternFormat",
    "ReaderOption",
    "ScanInfo",
    "ScanNotChosen",
    "TotalScatteringRefused",
    "ascending",
    "check_axis",
    "decode",
    "gsas_banks",
    "head",
    "list_hdf5_scans",
    "looks_binary",
    "metadata",
    "pattern_data",
    "read_brml",
    "read_bruker_raw",
    "read_chi",
    "list_gpx_scans",
    "read_dif",
    "read_fullprof_ins0",
    "read_gpx_pattern",
    "read_fullprof_ins8",
    "read_gsas",
    "read_hdf5",
    "read_pdcif",
    "read_peaklist",
    "read_philips_rd",
    "read_ras",
    "read_rasx",
    "read_total_scattering",
    "read_udf",
    "read_unknown_raw",
    "read_uxd",
    "read_xrdml",
    "read_xy",
    "read_zip_collection",
    "reader_options_for",
    "require_scan",
    "sigma_by_arithmetic",
    "sigma_from_cps",
    "sigma_from_scaled",
]
