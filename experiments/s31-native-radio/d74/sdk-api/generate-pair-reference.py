#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Generate the D74 two-snapshot reference from the verified single-snapshot source."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="qualified D68-C main/reference.c")
    parser.add_argument("output", type=Path, help="new, separate D74 pair reference.c")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="s31-d74-pair-") as tmp:
        target = Path(tmp) / "main/reference.c"
        target.parent.mkdir()
        subprocess.run([sys.executable, "-B", str(here / "generate-reference.py"),
                        str(args.source.resolve()), str(target)], check=True)
        expected = (here / "reference-sdk-api.sha256").read_text().split()[0]
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected:
            parser.exit(1, "D74 SDK reference.c SHA-256 mismatch\n")
        subprocess.run(["patch", "--batch", "--forward", "--fuzz=0", "-p1",
                        "-i", str(here / "reference-pair.patch")],
                       cwd=tmp, check=True, stdout=subprocess.DEVNULL)
        generated = target.read_bytes()
    with args.output.open("xb") as out:
        out.write(generated)
    print(f"{hashlib.sha256(generated).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
