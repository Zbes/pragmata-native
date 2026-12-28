"""Test exactly one guarded stock-driver retry without a GPU or game data."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

dm = (Path(sys.argv[1]) / "dm").resolve()
vk = dm / "gfx/vk_android"
pso = (vk / "vka_pso.c").read_text(encoding="utf8")
start = pso.index("static VkResult prg_q_retry_compute(")
helper = pso[start:pso.index("\n}", start) + 2]
scope = pso.index('int bs = build_begin("compute pipeline", cs->key, 0);')
body = pso[scope:pso.index("build_end(bs);", scope)]
assert pso.count("prg_q_retry_compute(") == 2
assert body.index("r = vk.vkCreateComputePipelines(V.dev, cache, 1, &ci, NULL, &p);") < body.index(
    "if (r == VK_ERROR_UNKNOWN) r = prg_q_retry_compute(r, cs, &ci, &p, prewarm, async);"
)

shader = (vk / "vka_shader.c").read_text(encoding="utf8")
psb = shader[shader.index("static int psb_ptr_chain_enabled(void) {"):shader.index("static int mat_defer_enabled(void) {")]
assert psb.index("if (V.prg_qcom_safe)") < psb.index("return 0;") < psb.index('VKA_ENV("DM_VK_PSB_PTR_CHAIN"')
assert shader.count("!psb_ptr_chain_enabled()") == 2
assert pso.index('".q36a" : ".q36"') < pso.index("seed[0] = prev_seed[0] = 0;") < pso.index("const char *read_path = g_pc_path;")
test = r"""
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "vka_shlib.h"
typedef struct {
    uint64_t key; const dmsh_vk_entry *e;
    uint8_t memu, memu_w64;
} vka_shader;
static struct {
    int prg_qcom_safe, driver_id;
    VkDevice dev;
    struct { uint32_t vendorID; } props;
} V = {1, VK_DRIVER_ID_QUALCOMM_PROPRIETARY, (VkDevice)(uintptr_t)19, {0x5143u}};
static struct { PFN_vkCreateComputePipelines vkCreateComputePipelines; } vk;
static unsigned messages, calls;
static char log_lines[2][256];
#define VLOG(...) ((void)snprintf(log_lines[messages++ % 2], sizeof log_lines[0], __VA_ARGS__))
static uint64_t now_ns(void) { return 123456ULL; }
""" + helper + r"""
static VkComputePipelineCreateInfo ci;
static VkResult outcome;
static VkResult VKAPI_CALL compile(VkDevice d, VkPipelineCache cache, uint32_t count,
                                  const VkComputePipelineCreateInfo *retry,
                                  const VkAllocationCallbacks *alloc, VkPipeline *out) {
    ++calls;
    assert(d == V.dev && !cache && count == 1 && !alloc && !*out && retry != &ci);
    assert(retry->flags == (ci.flags | VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION_BIT));
    assert(retry->pNext == ci.pNext && retry->layout == ci.layout);
    assert(retry->stage.stage == ci.stage.stage && retry->stage.flags == ci.stage.flags);
    assert(retry->stage.pNext == ci.stage.pNext && retry->stage.module == ci.stage.module);
    assert(retry->stage.pName == ci.stage.pName && retry->stage.pSpecializationInfo == ci.stage.pSpecializationInfo);
    if (outcome == VK_SUCCESS) *out = (VkPipeline)(uintptr_t)123;
    return outcome;
}
int main(void) {
    vk.vkCreateComputePipelines = compile;
    VkSpecializationInfo spec = {0};
    VkPipelineShaderStageRequiredSubgroupSizeCreateInfo sg = {
        .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_REQUIRED_SUBGROUP_SIZE_CREATE_INFO,
        .requiredSubgroupSize = 64
    };
    ci = (VkComputePipelineCreateInfo){
        .sType = VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,
        .layout = (VkPipelineLayout)(uintptr_t)15,
        .stage = {.sType=VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
                  .pNext=&sg, .flags=VK_PIPELINE_SHADER_STAGE_CREATE_REQUIRE_FULL_SUBGROUPS_BIT,
                  .stage=VK_SHADER_STAGE_COMPUTE_BIT, .module=(VkShaderModule)(uintptr_t)1,
                  .pName="main", .pSpecializationInfo=&spec}
    };
    dmsh_vk_entry e = {.stage=DMSH_VK_STAGE_CS};
    vka_shader cs = {.e=&e};
    VkResult first = VK_ERROR_UNKNOWN;
    int prewarm=0, async=0;
    VkPipeline out=VK_NULL_HANDLE;
    uint64_t keys[] = {UINT64_C(0x9afa34b0c2072bfb), UINT64_C(0x6e3e1db38660f8b5)};
    for (int k=0; k<2; k++) {
        cs.key = e.key = keys[k];
        ci.flags = k ? VK_PIPELINE_CREATE_DISPATCH_BASE_BIT | VK_PIPELINE_CREATE_DESCRIPTOR_BUFFER_BIT_EXT : 0;
        VkComputePipelineCreateInfo before;
        memcpy(&before, &ci, sizeof ci);
        out = VK_NULL_HANDLE; calls=0; messages=0;
        unsetenv("DM_PRG_QCOM_ALT");
        assert(prg_q_retry_compute(first,&cs,&ci,&out,0,0) == first);
        assert(!calls && messages==1 && !out && strstr(log_lines[0],"retry=off"));
        setenv("DM_PRG_QCOM_ALT","0",1);
        assert(prg_q_retry_compute(first,&cs,&ci,&out,0,0) == first && !calls && !out);
        setenv("DM_PRG_QCOM_ALT","1",1);
        VkResult results[] = {VK_SUCCESS, VK_ERROR_UNKNOWN, VK_ERROR_DEVICE_LOST};
        for (int i=0; i<3; ++i) {
            outcome = results[i]; calls=0; messages=0; out=VK_NULL_HANDLE;
            assert(prg_q_retry_compute(first,&cs,&ci,&out,0,0) == outcome);
            assert(calls == 1 && messages == 2);
            assert(strstr(log_lines[0],"retry begin") && strstr(log_lines[1],"retry end"));
            assert(!memcmp(&ci,&before,sizeof ci));
            assert(out == (outcome == VK_SUCCESS ? (VkPipeline)(uintptr_t)123 : VK_NULL_HANDLE));
        }
    }
    calls=0; messages=0;
#define SKIP(field,value) do { \
    __typeof__(field) saved = field; field = value; \
    VkPipeline prior = out; \
    assert(prg_q_retry_compute(first,&cs,&ci,&out,prewarm,async)==first); \
    assert(!calls && !messages && out==prior); field = saved; \
} while (0)
    SKIP(first,VK_SUCCESS); SKIP(first,VK_ERROR_DEVICE_LOST);
    SKIP(first,VK_ERROR_OUT_OF_HOST_MEMORY); SKIP(first,VK_ERROR_OUT_OF_DEVICE_MEMORY);
    SKIP(first,VK_ERROR_INVALID_SHADER_NV); SKIP(first,VK_PIPELINE_COMPILE_REQUIRED);
    SKIP(V.prg_qcom_safe,0); SKIP(V.props.vendorID,0); SKIP(V.driver_id,VK_DRIVER_ID_MESA_TURNIP);
    SKIP(prewarm,1); SKIP(async,1); SKIP(async,2); SKIP(cs.memu,1); SKIP(cs.memu_w64,2);
    SKIP(cs.e,NULL); SKIP(e.key,0); SKIP(e.stage,DMSH_VK_STAGE_FS);
    SKIP(ci.stage.stage,VK_SHADER_STAGE_FRAGMENT_BIT);
    SKIP(ci.flags,VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION_BIT);
    SKIP(out,(VkPipeline)(uintptr_t)99);
    cs.key=e.key=UINT64_C(0xe0130b0c599353e7);
    assert(prg_q_retry_compute(first,&cs,&ci,&out,0,0)==first && !calls && !messages);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as td:
    src = Path(td) / "retry.c"
    exe = Path(td) / "retry"
    src.write_text(test, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2",
                        "-I", dm / "third_party/vulkan-headers/include", "-I", vk, src,
                        *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} standard mode no retry, diagnostic-only compute retries, first-result guards and preserved stage")
