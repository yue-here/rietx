"""Data a measurement may read on this machine and the repository may not hold (WP-1325).

    python -m tests.local_data                  # fetch every registered dataset
    python -m tests.local_data durham-topas/wo3 # fetch one

**Where it lives.**  One directory outside every checkout, ``$RIETX_LOCAL_DATA``
or else ``~/rietx-local-data``, one subdirectory per source and dataset.  Every
worktree reaches the same copy there.  Removing a worktree or running
``git clean`` cannot take it, and it is never in a commit, a private
repository's included.

**What it holds.**  Public downloads that carry no licence to redistribute
them, kept byte for byte as downloaded.  :data:`DATASETS` registers each file
by URL and sha256.  A second machine then rebuilds the same bytes, and a
measurement can say which bytes it read.  Unpublished data may sit in the same
directory but is never registered here: it is cited by its corpus-map label
(root CLAUDE.md § Licensing), and the map records where it lives.

**What a reader does without it.**  It declines or skips, and never fails.  CI
and cloud sessions have none of this data.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import zipfile
from pathlib import Path

from rietx._about import DIST_NAME

ROOT_ENV = f"{DIST_NAME.upper()}_LOCAL_DATA"
DEFAULT_ROOT = Path.home() / f"{DIST_NAME}-local-data"

_DURHAM = "https://topas.webspace.durham.ac.uk/wp-content/uploads/sites/261/"
_DENVER = "https://mysite.du.edu/~balzar/"

#: dataset -> {file name: (source, sha256)}.  A source is a URL, or the name of
#: a zip registered earlier in the same dataset that holds the file.  Hashes
#: were taken on 2026-10-14, the ceria round robin's on 2026-12-24.
DATASETS: dict[str, dict[str, tuple[str, str]]] = {
    # Durham TOPAS tutorial 9.2: ZrMo2O8 on a temperature ramp, one Bruker RAW
    # with 82 ranges, of which the tutorial's inputs read the first 68.
    "durham-topas/zrmo2o8_vt": {
        "zrmo2o8_vt.zip": (
            _DURHAM + "2026/04/zrmo2o8_vt.zip",
            "69c406b9ff4be5e3cb49c434b6fd8e78d36c77291930ae8f59aaef11e1ab99b7",
        ),
        "d8_01612.raw": (
            "zrmo2o8_vt.zip",
            "762e403f948c55a38937446875809b3c2b3afec81d21df41d1732057e1bfed8b",
        ),
        "d8_01612_fit_01.inp": (
            "zrmo2o8_vt.zip",
            "cf4c42ebe2217e1b486b8c2386b5833e60d3777eb0b0867a399af187143f152e",
        ),
        "d8_01612_vt_02.inp": (
            "zrmo2o8_vt.zip",
            "f5b6a6109283328b1a66ad93c123efc5b4cfc1e8d183ce1705f73eb1db667318",
        ),
        "d8_01612_vt_reel_01.inp": (
            "zrmo2o8_vt.zip",
            "f2ceb549bc518f6ac26d4948001f339f49ba1c0365c58b3485691dc3759f97fe",
        ),
        "d8_01612_vt_reel_02.inp": (
            "zrmo2o8_vt.zip",
            "6d653b9d53fc7636eea103b181b54b3aa02afa9b6487fbb8b35f1f684de9d647",
        ),
    },
    # Durham TOPAS tutorial "Structure solution - inorganics": the PbSO4
    # round-robin X-ray pattern (Hill 1992, J. Appl. Cryst. 25, 589) as a
    # Bruker RAW version 2 file, the v2 reader's one real file (WP-2059). The
    # page states no licence. Hash checked again on 2026-10-28.
    "durham-topas/pbso4": {
        "Pbso4.raw": (
            _DURHAM + "2021/08/Pbso4.raw",
            "80e990bc360a3628dca6b0efca3ce03278b00136c4183c2088c0d52041a018d7",
        ),
    },
    # Durham TOPAS tutorial 9.5: ZrP2O7, parametric over temperature (Stinton &
    # Evans 2007, J. Appl. Cryst. 40, 87).
    "durham-topas/zrp2o7": {
        "d8_02999.raw": (
            _DURHAM + "2021/08/d8_02999.raw",
            "561b58e8a167d7add786f37d0cc90cd7b39bae6c9b7349c2cc8df7afc7085b5f",
        ),
        "d8_02999_35_annotate_04.inp": (
            _DURHAM + "2021/08/d8_02999_35_annotate_04.inp",
            "042cf10c8aebb552680b559a45eb90a423f2a72bfef571cd14e152a96f47616a",
        ),
    },
    # Durham TOPAS tutorials 9.3 and 9.4: WO3, 100 patterns cooled from 300 to
    # 90 K through its phase transitions, with three starting structures.
    "durham-topas/wo3": {
        "d9_02592.raw": (
            _DURHAM + "2021/08/d9_02592.raw",
            "d8b7c43f81665353f51ea2daf4a2c9754c8895d9717f12deb83b966f3459de00",
        ),
        "wo3_p21n_80056.cif": (
            _DURHAM + "2021/08/wo3_p21n_80056.cif",
            "6e83c4e162776c5f97c136fea85ebc6d4384fab294e1c35f2404b03061f297a2",
        ),
        "wo3_pb1_80053.cif": (
            _DURHAM + "2021/08/wo3_pb1_80053.cif",
            "2d11b29c89e8c374724f00a2395c584c3113256c327fe73d1f8e01d00d47b376",
        ),
        "wo3_pc_84843.cif": (
            _DURHAM + "2021/08/wo3_pc_84843.cif",
            "775ec7a6ee793aa83d050a0dffbe57c5ecd7913c59250d31f2384a3992c3ce43",
        ),
        "d9_02592_3phase_01.inp": (
            _DURHAM + "2021/08/d9_02592_3phase_01.inp",
            "21bd9fbe40dad5217c2074e5fb5f86c21e66654553fc854c65ee9ff3c2642249",
        ),
        "d9_02592_p21n_01.inp": (
            _DURHAM + "2021/08/d9_02592_p21n_01.inp",
            "a8244b8aa60e17971a39ffe6203926d04cb1552a21d29e6a4d38d703b20ab2a5",
        ),
        "d9_02592_pb1_01.inp": (
            _DURHAM + "2021/08/d9_02592_pb1_01.inp",
            "827a1a8e9129097de8135e1f65995368e56590919a717be57010789f7214740a",
        ),
        "wo3_t0000_04.inp": (
            _DURHAM + "2021/08/wo3_t0000_04.inp",
            "e295f25480059a067d2bfecce0246ea9140d7df2a5496550209ba7b1b2071a84",
        ),
        "parametric_04.inp": (
            _DURHAM + "2021/08/parametric_04.inp",
            "bb83bf04265da335254eb0daaebe032481122036c185c88ce775d5e052478552",
        ),
        "parametric_05.inp": (
            _DURHAM + "2023/11/parametric_05.inp",
            "7fadebd03d56324e020d32afd8e963aa2bdbc1b5992caf2ffd2ba3438f3d9962",
        ),
        "parametric_06.zip": (
            _DURHAM + "2026/07/parametric_06.zip",
            "b38e701071b995ad7621bbabd28086d74e5f9df5b2eb04f8dd749c31d0a6fa81",
        ),
    },
    # The GSAS-II tutorials' "TOF Sequential Single Peak Fit": a project GSAS-II
    # wrote, storing one equation fitted to its sequential table (WP-2106).
    # Redistributable under the GSAS-II licence, and kept here for its 8.3 MB.
    "gsas2-tutorials/steel": {
        "steel.gpx": (
            "https://raw.githubusercontent.com/AdvancedPhotonSource/GSAS-II-tutorials/"
            "494c2700cde7c92591e328fdce1515c662cf11ab/TOF%20Sequential%20Single%20Peak%20Fit/data/steel.gpx",
            "dbb3ad96eef5e6ce8826b2ade506680d15010e4324580b6a2c6a2a91c04b6e02",
        ),
    },
    # The IUCr CPD size-strain round robin on ceria (Balzar et al. 2004, J. Appl.
    # Cryst. 37, 911): the sharp (sh) and broadened (br) specimen on its two
    # laboratory, two synchrotron and two constant-wavelength neutron
    # instruments. The page, https://mysite.du.edu/~balzar/s-s_rr.htm, states no
    # licence. Its time-of-flight pair is not registered, since nothing reads it.
    "balzar/ceria-round-robin": {
        "langfsh1.xy": (
            _DENVER + "langfsh1.xy",
            "8b4c0562e3c25f2ed33bade08f03ba990f693c219f991bd408f73b2c6e7c8e9f",
        ),
        "langfsh2.xy": (
            _DENVER + "langfsh2.xy",
            "87fc1b17a7f17d441333eafea2aec7ad21cff1e25cb89c1bab915585868be963",
        ),
        "langfsh3.xy": (
            _DENVER + "langfsh3.xy",
            "387563d40cb287b0fc528616e38a65cf383382ed26927aca81cfaa3b277867ab",
        ),
        "langfbr1.xy": (
            _DENVER + "langfbr1.xy",
            "4c84a0fb8546bc04c12d86316b3eaa00bced244df875ce92af73d400beda6820",
        ),
        "langfbr2.xy": (
            _DENVER + "langfbr2.xy",
            "fbe42f048ef653731ebc767467d2a0b5fd0ed537c341901ed50b0a0379f812e4",
        ),
        "langfbr3.xy": (
            _DENVER + "langfbr3.xy",
            "ef3d0f202bf1f88cd6adc7d92cbce56906cb358cca7e1c5b0ed490f785741068",
        ),
        "lebailsh.xy": (
            _DENVER + "lebailsh.xy",
            "68f40c766077489fc57f0a4de8f3e1ea689645bc8179ccbed8f56878e9722f5b",
        ),
        "lebailbr.xy": (
            _DENVER + "lebailbr.xy",
            "60f6d32786d79b27600699619b2f98e80596a679bcdfab1bdf6c399d71b4b3e3",
        ),
        "massonsh.xy": (
            _DENVER + "massonsh.xy",
            "9d53c1d4bc45b46f7a422c81560c74afabb0402d62bd80c1bf915b9380d48ac3",
        ),
        "massonbr.xy": (
            _DENVER + "massonbr.xy",
            "93c62b6670ee3fdf1558e50fb1926f9bf5ef139b9756d040586b1bff6a6bbaa8",
        ),
        "stephsh.xy": (
            _DENVER + "stephsh.xy",
            "44c93fbbc069363bb863c1cd25f2077eb0f5a3754298bb8f896506258231b1c6",
        ),
        "stephbr.xy": (
            _DENVER + "stephbr.xy",
            "e6ef89c8e52480ae709612396304af42e4896d8e9fcb3d4081a645be171dd41d",
        ),
        "hewsh.xy": (
            _DENVER + "hewsh.xy",
            "5f5a62976e4d391ae8aa0edb60b2bde66969b19b5c0e439aef8b72bbe06f7c91",
        ),
        "hewbr.xy": (
            _DENVER + "hewbr.xy",
            "0f7aa78511e719c64538035ba8d87eff920217bc8eef5c90cc0f94d340c2ae8e",
        ),
        "tobysh.gs": (
            _DENVER + "tobysh.gs",
            "664286e987283615b305d28c0b18c1c422a687de177ef5095e2a3ef3f540e69a",
        ),
        "tobybr.gs": (
            _DENVER + "tobybr.gs",
            "f951c4eacdd48d494642bf58cc8f2f06bfe377d1b9a3a87264e199163b53761f",
        ),
    },
}


def root() -> Path:
    """The local data directory, whether or not it exists yet."""
    return Path(os.environ.get(ROOT_ENV) or DEFAULT_ROOT).expanduser()


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dataset(name: str) -> Path | None:
    """The dataset's directory, or None when any registered file is absent.

    A file that is present with other bytes raises, because a measurement on
    it would not be a measurement on the registered data.
    """
    where = root() / name
    for fname, (_, digest) in DATASETS[name].items():
        path = where / fname
        if not path.is_file():
            return None
        if _sha256(path) != digest:
            raise ValueError(
                f"{path} is not the registered file (sha256 {digest[:12]}…). "
                f"Delete it and run `python -m tests.local_data {name}`."
            )
    return where


def fetch(name: str) -> Path:
    """Download whatever of the dataset is missing, then check every file."""
    where = root() / name
    where.mkdir(parents=True, exist_ok=True)
    for fname, (source, digest) in DATASETS[name].items():
        path = where / fname
        if path.is_file():
            continue
        part = path.with_name(path.name + ".part")
        if source.startswith("https://"):
            # curl, because urllib stopped at 12.8 of Durham's 17.7 MB without
            # raising, and its default user agent is refused there with a 403.
            subprocess.run(
                ["curl", "-sSfL", "--retry", "3", "-m", "300", "-o", str(part), source],
                check=True,
            )
        else:
            with zipfile.ZipFile(where / source) as archive:
                part.write_bytes(archive.read(fname))
        # checked before it takes its name, so a short download never lands
        # where dataset() would refuse it and a zip is verified before it is read
        if _sha256(part) != digest:
            part.unlink()
            raise ValueError(f"{source} did not give the registered {fname} "
                             f"(sha256 {digest[:12]}…)")
        part.replace(path)
    found = dataset(name)
    assert found is not None
    return found


if __name__ == "__main__":
    for name in sys.argv[1:] or DATASETS:
        print(fetch(name))
