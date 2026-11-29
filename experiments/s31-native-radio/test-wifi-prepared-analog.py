#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Test the exact kernel analog sample predicate, with no hardware access."""
import pathlib
import re
import subprocess
import sys
import tempfile

if len(sys.argv) != 2:
    raise SystemExit("usage: test-wifi-prepared-analog.py LINUX_SOURCE_TREE")
source = (pathlib.Path(sys.argv[1]) / "drivers/soc/esp32s31-wifi-irq.c").read_text()
start = source.index("enum s31_ana_observed {")
end = source.index("static int s31_prepared_ana_sample(")
headers = '#include <assert.h>\n#include <stdbool.h>\n#include <stdint.h>\n#include <stdio.h>\n#include <string.h>\ntypedef uint32_t u32;\n#define U32_MAX UINT32_MAX\n#define BIT(n) (UINT32_C(1) << (n))\n#define GENMASK(h,l) ((UINT32_MAX >> (31-(h))) & (UINT32_MAX << (l)))\n'
for name in ("S31_ANA_DATE_ID", "S31_ANA_BUSY", "S31_ANA_ARB_DIS"):
    headers += re.search(r"(?m)^#define " + name + r"[^\n]+", source)[0] + "\n"
test = 'int main(void)\n{\n\tconst u32 base[S31_ANA_OBS_COUNT] = {\n\t\t[S31_ANA_OBS_DATE] = 0x02411290,\n\t\t[S31_ANA_OBS_TIMING0] = 0x07000000,\n\t\t[S31_ANA_OBS_TIMING1] = 0x06000000,\n\t\t[S31_ANA_OBS_BURST] = 0x40000001,\n\t\t[S31_ANA_OBS_CFG] = 0x2d,\n\t\t[S31_ANA_OBS_ROUTE] = 4,\n\t\t[S31_ANA_OBS_ARB] = 0x42,\n\t};\n\tu32 a[S31_ANA_OBS_COUNT], b[S31_ANA_OBS_COUNT];\n\tunsigned int i, total = 0;\n\n\tassert(s31_prepared_ana_samples_match(base, base));\n\tfor (i = 0; i < S31_ANA_OBS_COUNT; i++) {\n\t\tmemcpy(a, base, sizeof(a));\n\t\tmemcpy(b, base, sizeof(b));\n\t\ta[i] ^= 1;\n\t\tassert(!s31_prepared_ana_samples_match(a, b));\n\t\ttotal++;\n\t\ta[i] = b[i] = U32_MAX;\n\t\tassert(!s31_prepared_ana_samples_match(a, b));\n\t\ttotal++;\n\t}\n\tconst unsigned int fields[] = {S31_ANA_OBS_DATE, S31_ANA_OBS_CTRL0,\n\t\tS31_ANA_OBS_CTRL1, S31_ANA_OBS_BURST, S31_ANA_OBS_BURST,\n\t\tS31_ANA_OBS_ARB};\n\tconst u32 masks[] = {1, S31_ANA_BUSY, S31_ANA_BUSY,\n\t\tBIT(1), BIT(2), S31_ANA_ARB_DIS};\n\tfor (i = 0; i < sizeof(fields)/sizeof(fields[0]); i++) {\n\t\tmemcpy(a, base, sizeof(a));\n\t\ta[fields[i]] ^= masks[i];\n\t\tassert(!s31_prepared_ana_samples_match(a, a));\n\t\ttotal++;\n\t}\n\tmemcpy(a, base, sizeof(a));\n\ta[S31_ANA_OBS_BURST] &= ~BIT(0);\n\tassert(s31_prepared_ana_samples_match(a, a));\n\tprintf("PASS: exact analog sample predicate, %u negative cases; DONE=0 not a busy proof\\n",total);\n\treturn 0;\n}\n'
with tempfile.TemporaryDirectory(prefix="s31-ana-test-") as tmp:
    path = pathlib.Path(tmp)
    (path / "test.c").write_text(headers + source[start:end] + test)
    for opts in (["-O2"], ["-O1", "-g", "-fsanitize=address,undefined",
                          "-fno-omit-frame-pointer", "-no-pie"]):
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        *opts, str(path / "test.c"), "-o", str(path / "test")],
                       check=True)
        subprocess.run([str(path / "test")], check=True)
