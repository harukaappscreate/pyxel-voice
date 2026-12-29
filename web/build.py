"""Makes the files in docs/ that come from other files.

Usage: python web/build.py
- docs/pyxel_voice.zip: the folder pyxel_voice/ with the voice Mei
- docs/kanji/files.json: size and SHA-256 of each file of the dictionary
Run it after every change of pyxel_voice/ (the tests notice if you forget).

SPDX-License-Identifier: MIT
"""

import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def package_files():
    folder = ROOT / "pyxel_voice"
    return sorted([*folder.glob("*.py"), *folder.glob("voices/*")])


def main():
    with zipfile.ZipFile(DOCS / "pyxel_voice.zip", "w", zipfile.ZIP_DEFLATED) as pack:
        for path in package_files():
            # A fixed date, so that the same content always gives the same file
            info = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            pack.writestr(info, path.read_bytes())

    files = {
        path.name: {
            "size": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        for path in sorted((DOCS / "kanji").glob("*.gz"))
    }
    (DOCS / "kanji" / "files.json").write_text(json.dumps(files, indent=1) + "\n", encoding="utf-8")
    print("docs/ is up to date")


if __name__ == "__main__":
    main()
