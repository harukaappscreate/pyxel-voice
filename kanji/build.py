"""Makes docs/kanji/ again: the part that reads kanji, and its dictionary. Rarely needed.

Usage (needs Rust, and pip install jpreprocess):
    rustup target add wasm32-unknown-unknown
    python kanji/build.py
    python web/build.py

The dictionary is the naist-jdic that jpreprocess hands out, packed with gzip and not changed.

SPDX-License-Identifier: MIT
"""

import gzip
import json
import os
import subprocess
from pathlib import Path

import jpreprocess
from jpreprocess.dictionary import dictionary_path

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parent / "docs" / "kanji"
TARGET = "wasm32-unknown-unknown"
DICTIONARY = (
    "metadata.json", "char_def.bin", "matrix.mtx", "dict.trie", "dict.valsidx",
    "dict.vals", "dict.wordsidx", "dict.words", "unk.bin",
)
LINE = "=" * 76


def pack(path):
    # Without a date, the same content always gives the same file
    data = gzip.compress(path.read_bytes(), 9, mtime=0)
    (OUTPUT / f"{path.name}.gz").write_bytes(data)


def cargo(*args):
    # Keeps the names of folders on the builder's computer out of the file
    home = os.environ.get("CARGO_HOME", str(Path.home() / ".cargo"))
    hide = f"--remap-path-prefix={home}=/cargo --remap-path-prefix={HERE}=/kanji"
    return subprocess.run(
        ["cargo", *args], cwd=HERE, check=True, stdout=subprocess.PIPE,
        env={**os.environ, "RUSTFLAGS": hide},
    ).stdout


def licenses():
    """Puts the licences of all programs and dictionaries inside into one file."""
    parts = [
        "Licences of the kanji reader (kanji_reader.wasm.gz) and its dictionary (the other .gz files)",
        LINE, "naist-jdic (dictionary data, distributed by the jpreprocess project)", LINE,
        (HERE / "licenses/naist-jdic.txt").read_text(encoding="utf-8").strip(),
    ]
    info = json.loads(cargo("metadata", "--format-version", "1", "--filter-platform", TARGET))
    used = {
        line.split()[0] + " " + line.split()[1].removeprefix("v")
        for line in cargo("tree", "--target", TARGET, "-e", "normal", "--prefix", "none")
        .decode().splitlines() if line.strip()
    }
    for package in sorted(info["packages"], key=lambda p: (p["name"], p["version"])):
        name = f"{package['name']} {package['version']}"
        if name not in used or package["name"] == "kanji-reader":
            continue
        folder = Path(package["manifest_path"]).parent
        texts = sorted(
            path for path in folder.iterdir()
            if path.is_file() and path.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE"))
        )
        if not texts:
            # Some crates carry no licence text. Theirs was copied from where they are published
            texts = [HERE / "licenses" / f"{package['name'].split('-')[0]}.txt"]
        # Of "MIT or Apache-2.0", MIT is chosen
        if any("MIT" in path.name.upper() for path in texts):
            texts = [path for path in texts if "APACHE" not in path.name.upper()]
        parts += [LINE, f"{name} ({package['license']})  {package['repository'] or ''}", LINE]
        parts += [path.read_text(encoding="utf-8", errors="replace").strip() for path in texts]
    return "\n\n".join(parts) + "\n"


def main():
    cargo("build", "--release", "--locked", "--target", TARGET)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pack(HERE / "target" / TARGET / "release" / "kanji_reader.wasm")
    folder = Path(dictionary_path(f"v{jpreprocess.JPREPROCESS_VERSION}"))
    if not folder.exists():
        jpreprocess.download_dictionary(f"v{jpreprocess.JPREPROCESS_VERSION}")
    for name in DICTIONARY:
        pack(folder / name)
    (OUTPUT / "LICENSES.txt").write_text(licenses(), encoding="utf-8", newline="\n")
    print("docs/kanji/ is new. Now run python web/build.py")


if __name__ == "__main__":
    main()
