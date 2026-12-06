#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate the D70-A reference.c from the qualified D68-C app source."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="qualified D68-C main/reference.c")
    parser.add_argument("output", type=Path, help="new, separate D70-A reference.c")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    original = args.source.read_bytes()
    expected = (here / "reference-original.sha256").read_text().split()[0]
    if hashlib.sha256(original).hexdigest() != expected:
        parser.exit(1, "D68-C reference.c SHA-256 mismatch\n")

    with tempfile.TemporaryDirectory(prefix="s31-d70-reference-") as tmp:
        target = Path(tmp) / "main/reference.c"
        target.parent.mkdir()
        target.write_bytes(original)
        subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1",
                        "-i", str(here / "reference-lp-route.patch")],
                       cwd=tmp, check=True, stdout=subprocess.DEVNULL)
        generated = target.read_bytes()

    with args.output.open("xb") as out:
        out.write(generated)
    print(f"{hashlib.sha256(generated).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
