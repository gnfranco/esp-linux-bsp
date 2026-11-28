#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
set -eu
[ "$#" -eq 2 ] || { echo "usage: $0 KERNEL_TREE NEW_OUTPUT_DIR" >&2; exit 2; }
src=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
kernel=$(CDPATH= cd -- "$1" && pwd)
umask 077
mkdir "$2"
out=$(CDPATH= cd -- "$2" && pwd)
mkdir "$out/linux"
printf '#include <stdbool.h>\n#include <stdint.h>\ntypedef uint64_t u64;\n' > "$out/linux/types.h"
printf '#include <stdint.h>\n#define U64_MAX UINT64_MAX\n' > "$out/linux/limits.h"
for mode in normal sanitized; do
    flags=
    [ "$mode" != sanitized ] || flags='-g -O1 -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -fno-pie -no-pie'
    # shellcheck disable=SC2086
    cc -std=c11 -O2 -Wall -Wextra -Werror -pedantic -pthread $flags \
        -I"$out" -I"$kernel/drivers/soc" "$src/test-wifi-irq-group-model.c" \
        -o "$out/$mode"
    ASAN_OPTIONS=detect_leaks=1 timeout 15s "$out/$mode"
done
sha256sum "$kernel/drivers/soc/esp32s31-wifi-irq-state.h" "$src/test-wifi-irq-group-model.c" "$out/normal" "$out/sanitized"
