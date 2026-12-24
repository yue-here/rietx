"""Build the Claude Desktop add-on, one ``.mcpb`` file (WP-2404).

    .venv/bin/python tools/claude_desktop/build.py [FOLDER]

The file is a zip of ``manifest.json``, the launcher and ``server/bundle.json``.
The last holds what the launcher takes from rietx: the tool list, the words Claude
is given, and the names of the state folder.  They are written here from
``rietx.gui.addon`` and ``rietx._about``, so no second copy is kept by hand.

The same tree gives the same bytes.  Check the file with the format's own tool:
``npx @anthropic-ai/mcpb validate`` on the manifest, or ``mcpb info`` on the file.
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path

from rietx import _about
from rietx.gui import addon, attached

HERE = Path(__file__).resolve().parent
#: The first release whose windows name their Python is the one after this.
NEWER_THAN = "1.14"


def contents() -> dict[str, str]:
    """Every file of the add-on, by its path inside."""
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    manifest["tools"] = [{"name": t["name"], "description": t["title"]} for t in addon.TOOLS]
    bundle = {
        "name": manifest["name"], "title": manifest["display_name"],
        "version": manifest["version"], "module": addon.__name__,
        "stateDir": _about.STATE_DIR_NAME, "stateDirEnv": _about.STATE_DIR_ENV,
        "serversDir": attached.SERVERS_DIR_NAME,
        "instructions": addon.INSTRUCTIONS, "tools": addon.TOOLS,
        "noWindow": addon.NO_WINDOW,
        "tooOld": (f"The rietx that is open is too old for this add-on, which needs one newer than "
                   f"{NEWER_THAN}. Ask the person to update rietx (pip install --upgrade "
                   f"{_about.DIST_NAME}), and to open their project again."),
    }
    return {
        "manifest.json": json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        "server/index.js": (HERE / "launcher.js").read_text(encoding="utf-8"),
        "server/bundle.json": json.dumps(bundle, indent=1, ensure_ascii=False) + "\n",
    }


def build(folder: Path) -> Path:
    """Write the add-on into ``folder`` and return its path."""
    files = contents()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{json.loads(files['manifest.json'])['name']}.mcpb"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in files.items():
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, text)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", nargs="?", type=Path, default=HERE / "dist")
    print(build(parser.parse_args().folder))
