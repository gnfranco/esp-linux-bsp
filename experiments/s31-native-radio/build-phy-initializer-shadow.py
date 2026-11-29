#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a private, bounded PHY initializer-only RV32 test.

No vendor data are copied into the worktree. Only the two qualified ROM
leaf pages are mapped at runtime; linker addresses for other symbols are
not proof of callable functions. The critical callbacks are fatal guards.
"""
import argparse
import hashlib
import pathlib
import re
import subprocess

HERE = pathlib.Path(__file__).resolve().parent
LOCAL = {"__divdi3", "memcpy", "memset", "phy_printf", "rtc_clk_xtal_freq_get"}
ARCH = ["-march=rv32imafc", "-mabi=ilp32f"]
LIB_HASH = "116c7c3a55e2ddfd7937edad2667b5d64717f1967519a0201ca6354246f0b1a2"
ROM_MANIFEST = "ee1ac73f713526b2a5ac051d1f074b8a3f6a4ef39dd6a1755d1a5d8956a5659d"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=pathlib.Path)
    parser.add_argument("--rom-root", required=True, type=pathlib.Path)
    parser.add_argument("--tool-prefix", required=True)
    parser.add_argument("--out", required=True, type=pathlib.Path)
    a = parser.parse_args()
    archive, root, out = a.archive.resolve(), a.rom_root.resolve(), a.out.resolve()
    require(not out.is_relative_to(HERE.parent.parent), "output must be private")
    require(sha(archive) == LIB_HASH, "PHY archive mismatch")
    manifest = root / "rom-sources.tsv"
    require(sha(manifest) == ROM_MANIFEST, "ROM manifest mismatch")
    addresses = {}
    for row in manifest.read_text().splitlines():
        blob, name = row.split("\t")
        raw = (root / "rom-maps" / name).read_bytes()
        require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest() == blob,
                f"ROM map mismatch: {name}")
        for n, val in re.findall(r"\b([A-Za-z_][A-Za-z_0-9]*)\s*=\s*(0x[0-9a-fA-F]+)\s*;", raw.decode()):
            addresses.setdefault(n, set()).add(int(val, 16))
    out.mkdir(mode=0o700)

    def run(tool, *args):
        r = subprocess.run([a.tool_prefix + tool, *map(str, args)], cwd=out,
                           text=True, capture_output=True, check=True)
        require(not r.stderr.strip(), f"{tool}: {r.stderr}")
        return r.stdout

    run("ld", "-m", "elf32lriscv", "-r", "--gc-sections", "--no-relax",
        "-u", "phy_get_romfunc_addr", "-Map", "closure.map", "-o", "closure.o", archive)
    undefined = run("nm", "-u", "closure.o")
    names = {line.split()[-1] for line in undefined.splitlines()}
    require(len(names) == 144 and LOCAL <= names, "unexpected closure")
    (out / "undefined.txt").write_text(undefined)
    assignments = {}
    for n in sorted(names - LOCAL):
        vals = addresses.get(n, set())
        require(len(vals) == 1, f"unresolved or ambiguous {n}")
        v = next(iter(vals))
        require(0x2f800000 <= v < 0x2f850000 or 0x2f07f000 <= v < 0x2f080000,
                f"unexpected ROM/SRAM address {n}")
        assignments[n] = v
    require(len(assignments) == 139, "unexpected ROM assignment count")
    for n, v in {"phy_param_addr": 0x2f8011f8, "phy_get_romfuncs": 0x2f8011fc,
                 "phy_param_rom": 0x2f07fc40, "rom_phyFuns": 0x2f07fc3c}.items():
        require(assignments.get(n) == v, f"unexpected {n}")
    (out / "rom.ld").write_text("".join(f"{n} = 0x{v:08x};\n" for n, v in assignments.items()))
    # The relocatable archive EH frame causes a malformed unwind-header
    # diagnostic with this toolchain. This C leaf-only test never unwinds
    # through the vendor object. Keep original closure.o for inspection.
    run("objcopy", "--remove-section=.eh_frame", "--remove-section=.rela.eh_frame",
        "closure.o", "closure-test.o")
    common = ARCH + ["-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-pie", "-mno-relax"]
    run("gcc", *common, "-c", HERE / "phy-initializer-shadow.c", "-o", "initializer.o")
    run("gcc", *common, "-pthread", "-c", HERE / "resources/radio-phy-service.c", "-o", "service.o")
    run("gcc", *ARCH, "-static", "-no-pie", "-mno-relax", "-pthread",
        "-Wl,--no-relax,-Map,initializer-final.map", "-o", "initializer-final-rv32",
        "initializer.o", "closure-test.o", "service.o",
        *[f"-Wl,--defsym={n}=0x{v:08x}" for n, v in assignments.items()])
    require(not run("nm", "-u", "initializer-final-rv32").strip(), "unresolved symbols")
    elf = run("readelf", "-h", "initializer-final-rv32")
    require("ELF32" in elf and "RISC-V" in elf and "single-float ABI" in elf, "wrong ABI")
    dis = run("objdump", "-d", "--disassemble=phy_get_romfunc_addr", "initializer-final-rv32")
    require(re.findall(r"jalr[^\n]*<([^>]+)>", dis) == ["phy_param_addr", "phy_get_romfuncs"],
            "unexpected initializer calls")
    (out / "initializer-final.dis").write_text(dis)
    sym = run("nm", "-S", "initializer-final-rv32")
    require(re.search(r"(?m)^[0-9a-f]+ 0*1ec D phy_param$", sym), "unexpected parameter size")
    for name in ("phy_i2c_enter_critical", "phy_i2c_exit_critical"):
        require(re.search(rf"(?m)^[0-9a-f]+ [0-9a-f]+ T {name}$", sym), "missing strong guard")
    run("strip", "--strip-all", "initializer-final-rv32")
    with (out / "initializer-final-rv32.gz").open("xb") as f:
        subprocess.run(["gzip", "-n", "-9", "-c", str(out / "initializer-final-rv32")],
                       stdout=f, check=True)
    for n in ("closure.o", "closure-test.o", "rom.ld", "initializer-final-rv32",
              "initializer-final-rv32.gz", "initializer-final.dis"):
        print(sha(out / n), n)
    print("S31_PHY_INITIALIZER_BUILD_PASS")
    print("RF_EXECUTION_ALLOWED=false")


if __name__ == "__main__":
    main()
