#!/usr/bin/env bash
set -euo pipefail
python3 tools/fg_shaders.py
d=runtime/dm/gfx/vk_android/lsfg
cc -std=c11 -Wall -Wextra -O2 -I"$d" tools/test_prg_fg.c -lvulkan -lm -o /tmp/prg-fg
icds=(/usr/share/vulkan/icd.d/lvp*.json)
test -f "${icds[0]}"
export VK_ICD_FILENAMES="${icds[0]}"
export VK_INSTANCE_LAYERS=VK_LAYER_KHRONOS_validation
timeout 45 /tmp/prg-fg 2>&1 | tee /tmp/prg-vulkan.log
if grep -Ei 'validation error|VUID-|SYNC-HAZARD' /tmp/prg-vulkan.log; then exit 1; fi
cc -std=c11 -O2 -I"$d/.." tools/test_duet.c -o /tmp/prg-duet
/tmp/prg-duet
aarch64-linux-gnu-gcc -std=c11 -O2 -static -I"$d/.." tools/test_duet.c -o /tmp/prg-duet-arm
qemu-aarch64 /tmp/prg-duet-arm
