"""Exercise the actual stock driver full-wave selection on host and ARM64."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

vk = (Path(sys.argv[1]) / "dm/gfx/vk_android").resolve()
pso = (vk / "vka_pso.c").read_text(encoding="utf8")
start = pso.index("static int prg_q_full_stage(")
helper = pso[start:pso.index("\n}", start) + 2]
assert pso.count("full = prg_q_full_stage(cs, &ci);") == 1
assert "if (!full) ci.flags |= VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION_BIT;" in pso
assert "PRG QCOM SAFE compute begin" in pso and "stageFlags=%#x" in pso

test = r"""
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include "vka_shlib.h"
enum { VK_DRIVER_ID_QUALCOMM_PROPRIETARY=8, VK_API_VERSION_1_3=0x403000,
       VK_SHADER_STAGE_COMPUTE_BIT=32, VK_SUBGROUP_FEATURE_BASIC_BIT=1,
       VK_PIPELINE_SHADER_STAGE_CREATE_REQUIRE_FULL_SUBGROUPS_BIT=2 };
typedef struct {
    uint64_t key;
    const dmsh_vk_entry *e;
    const vka_shlib *lib;
    uint8_t memu, memu_w64;
} vka_shader;
typedef struct {
    unsigned flags;
    struct { unsigned flags, stage; const void *pNext, *pSpecializationInfo; } stage;
} VkComputePipelineCreateInfo;
static struct {
    int prg_qcom_safe, driver_id, subgroup_full;
    unsigned subgroup_size, subgroup_min, subgroup_max, subgroup_stages, subgroup_ops;
    struct {
        unsigned vendorID, apiVersion;
        struct {
            unsigned maxComputeWorkGroupInvocations, maxComputeWorkGroupSize[3], maxComputeSharedMemorySize;
        } limits;
    } props;
} V = {1, 8, 1, 64, 64, 64, 0x30, 0x2bf,
       {0x5143, VK_API_VERSION_1_3, {256, {256, 256, 64}, 32768}}};
""" + helper + r"""
int main(void) {
    dmsh_vk_header h = {.subgroup_size = 64};
    vka_shlib lib = {.h = &h};
    dmsh_vk_entry e = {.key = UINT64_C(0xe0130b0c599353e7), .stage = DMSH_VK_STAGE_CS,
                       .flags = DMSH_VK_F_SUBGROUP, .shared = 1136, .local = {256,1,1}};
    vka_shader cs = {.key = e.key, .e = &e, .lib = &lib};
    VkComputePipelineCreateInfo ci = {.flags = 0x810, .stage = {.stage = VK_SHADER_STAGE_COMPUTE_BIT}};
    assert(prg_q_full_stage(&cs, &ci));
    assert(ci.flags == 0x810 && ci.stage.flags == 2 && !ci.stage.pNext && !ci.stage.pSpecializationInfo);
    ci.stage.flags = 0;
#define REJECT(field, value) do { \
    __typeof__(field) saved = field; field = value; \
    VkComputePipelineCreateInfo before; memcpy(&before, &ci, sizeof ci); \
    assert(!prg_q_full_stage(&cs, &ci) && !memcmp(&ci, &before, sizeof ci)); \
    field = saved; \
} while (0)
    REJECT(V.prg_qcom_safe, 0); REJECT(V.driver_id, 18); REJECT(V.props.vendorID, 0);
    REJECT(V.props.apiVersion, 0x402000); REJECT(V.subgroup_full, 0);
    REJECT(V.subgroup_size, 32); REJECT(V.subgroup_min, 32); REJECT(V.subgroup_max, 128);
    REJECT(V.subgroup_stages, 16); REJECT(V.subgroup_ops, 0);
    REJECT(V.props.limits.maxComputeWorkGroupInvocations, 128);
    REJECT(V.props.limits.maxComputeWorkGroupSize[0], 128);
    REJECT(V.props.limits.maxComputeSharedMemorySize, 1135);
    REJECT(cs.key, 1); REJECT(cs.memu, 1); REJECT(cs.memu_w64, 2);
    REJECT(cs.e, NULL); REJECT(e.key, 1); REJECT(e.stage, DMSH_VK_STAGE_FS);
    REJECT(e.shared, 1135); REJECT(e.flags, 0); REJECT(e.local[0], 128);
    REJECT(e.local[1], 2); REJECT(e.local[2], 2);
    REJECT(cs.lib, NULL); REJECT(lib.h, NULL); REJECT(lib.differs, 1); REJECT(h.subgroup_size, 32);
    REJECT(ci.stage.stage, 16); REJECT(ci.stage.flags, 1);
    REJECT(ci.stage.pNext, &ci); REJECT(ci.stage.pSpecializationInfo, &cs);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as td:
    src = Path(td) / "qstage.c"
    exe = Path(td) / "qstage"
    src.write_text(test, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-I", vk, src,
                        *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} Qualcomm full-wave guard, unchanged dispatch and stage fallback")
