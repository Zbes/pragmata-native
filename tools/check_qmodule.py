"""Check the final shader-module wrapper on synthetic SPIR-V without a GPU."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

dm = (Path(sys.argv[1]) / "dm").resolve()
vk = dm / "gfx/vk_android"
shader = (vk / "vka_shader.c").read_text(encoding="utf8")
dev = (vk / "vka_dev.c").read_text(encoding="utf8")
assert '#include "prg_qmodule.h"' in shader
start = shader.index("void vka_shader_module_id_hook(void) {")
hook = shader[start:shader.index("\n}", start)]
assert hook.index("vk.vkDestroyShaderModule = dsm_id;") < hook.index("\n    }\n    prg_q_install();")
assert dev.index("vka_shader_module_id_hook();") < dev.index("V.prg_qcom_safe =")

source = r"""
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static struct {
    int prg_qcom_safe;
    struct { uint32_t apiVersion; } props;
    unsigned subgroup_min, subgroup_max, subgroup_ops, subgroup_stages;
} V;
static struct { PFN_vkCreateShaderModule vkCreateShaderModule; } vk;
static char log_line[1024];
#define VLOG(...) ((void)snprintf(log_line, sizeof log_line, __VA_ARGS__))
#define VRED(...) VLOG(__VA_ARGS__)
typedef int (*prg_rewrite_fn)(const uint32_t *, size_t, int, int, uint32_t **, size_t *, char *, size_t);
static prg_rewrite_fn prg_rewrite;
static pthread_once_t prg_load_once = PTHREAD_ONCE_INIT;
static unsigned loads, rewrites, calls;
static int fail, expect_copy;
static const VkShaderModuleCreateInfo *original;
static const VkAllocationCallbacks alloc;
static VkShaderModule module;

static int rewrite_stub(const uint32_t *w, size_t n, int mode, int alt,
                        uint32_t **out, size_t *count, char *msg, size_t cap) {
    ++rewrites;
    assert(w == original->pCode && n * 4 == original->codeSize);
    assert(mode == 2 && alt == 0 && n > 13 && w[12] == 67);
    snprintf(msg, cap, "mock");
    if (fail == 1) return -5;
    if (fail == 3) {
        *count = n; *out = malloc(n * 4); assert(*out);
        memcpy(*out, w, n * 4);
        return 1; // a reported success with the unsupported capability still present
    }
    // Remove the unused Clustered capability in this synthetic fixture.
    *count = n - 2;
    *out = malloc(*count * 4);
    assert(*out);
    memcpy(*out, w, 11 * 4);
    memcpy(*out + 11, w + 13, (n - 13) * 4);
    return 1;
}
static void prg_q_load(void) { ++loads; prg_rewrite = rewrite_stub; }

static VkResult VKAPI_CALL next_module(VkDevice d, const VkShaderModuleCreateInfo *ci,
                                       const VkAllocationCallbacks *a, VkShaderModule *m) {
    ++calls;
    assert(!d && a == &alloc && m == &module && ci->sType == original->sType);
    assert(ci->flags == original->flags && ci->pNext == original->pNext);
    if (expect_copy) {
        assert(ci != original && ci->pCode != original->pCode && ci->codeSize + 8 == original->codeSize);
        assert(!memcmp(ci->pCode, original->pCode, 44));
        assert(!memcmp(ci->pCode + 11, original->pCode + 13, ci->codeSize - 44));
    } else assert(ci->pCode == original->pCode && ci->codeSize == original->codeSize);
    return VK_SUCCESS;
}
#define __ANDROID__ 1
#include "prg_qmodule.h"

static void check(unsigned model, unsigned cap, int action) {
    // 0 forwards, 1 copies, -1 fails rewriting, -2 rejects the stage,
    // -3 rejects incomplete rewriting and -4 simulates an unavailable optimizer.
    uint32_t code[] = {
        0x07230203u,0x00010500u,0,5,0,
        0x20011,1, 0x20011,61, 0x20011,63, 0x20011,cap,
        0x3000e,0,1, 0x5000f,model,1,0x6e69616d,0,
        0x60010,1,17,64,1,1,
        0x20013,2,0x30021,3,2,0x50036,2,1,0,3,0x200f8,4,0x100fd,0x10038
    };
    size_t size = sizeof code;
    if (model == 4) {
        code[21] = 0x30010; code[23] = 7;
        memmove(code+24, code+27, size - 27*4);
        size -= 12;
    }
    uint32_t saved[sizeof code / sizeof *code]; memcpy(saved, code, sizeof code);
    const VkShaderModuleCreateInfo ci = {
        .sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO, .codeSize = size, .pCode = code
    };
    original = &ci;
    fail = action < 0 ? -action : 0; expect_copy = action > 0;
    unsigned rc = rewrites, nc = calls;
    module = (VkShaderModule)(uintptr_t)1;
    VkResult result = vk.vkCreateShaderModule(VK_NULL_HANDLE, &ci, &alloc, &module);
    assert(result == (fail ? VK_ERROR_INVALID_SHADER_NV : VK_SUCCESS));
    assert(calls == nc + !fail && rewrites == rc + (action == 1 || fail == 1 || fail == 3));
    if (fail) assert(module == VK_NULL_HANDLE);
    assert(ci.codeSize == size && ci.pCode == code && !memcmp(code,saved,sizeof code));
    original = NULL;
}

int main(void) {
    vk.vkCreateShaderModule = next_module;
    // The hook is installed before vka_dev.c identifies the Vulkan driver.
    prg_q_install(); prg_q_install();
    V.props.apiVersion = VK_API_VERSION_1_3;
    V.subgroup_min = V.subgroup_max = 64;
    V.subgroup_ops = VK_SUBGROUP_FEATURE_BASIC_BIT | VK_SUBGROUP_FEATURE_ARITHMETIC_BIT;
    V.subgroup_stages = VK_SHADER_STAGE_COMPUTE_BIT | VK_SHADER_STAGE_FRAGMENT_BIT;
    check(5, 67, 0);
    V.prg_qcom_safe = 1;
    check(5, 64, 0);
    V.subgroup_ops |= VK_SUBGROUP_FEATURE_CLUSTERED_BIT;
    check(4, 67, 0);
    V.subgroup_ops &= ~VK_SUBGROUP_FEATURE_CLUSTERED_BIT;
    V.props.apiVersion = VK_API_VERSION_1_2; check(5, 67, 0); V.props.apiVersion = VK_API_VERSION_1_3;
    V.subgroup_min = 32; check(5, 67, 0); V.subgroup_min = 64;
    V.subgroup_max = 128; check(5, 67, 0); V.subgroup_max = 64;
    V.subgroup_ops = VK_SUBGROUP_FEATURE_BASIC_BIT; check(5, 67, 0);
    V.subgroup_ops = VK_SUBGROUP_FEATURE_ARITHMETIC_BIT; check(5, 67, 0);
    V.subgroup_ops |= VK_SUBGROUP_FEATURE_BASIC_BIT;
    check(0, 67, -2);
    V.subgroup_stages = VK_SHADER_STAGE_COMPUTE_BIT; check(4, 67, -2);
    V.subgroup_stages |= VK_SHADER_STAGE_FRAGMENT_BIT;
    check(5, 67, 1);
    check(4, 67, 1);
    check(5, 67, -1);
    check(4, 67, -1);
    check(5, 67, -3);
    prg_rewrite = NULL; check(5, 67, -4);
    assert(loads == 1);
    V.prg_qcom_safe = 0;
    check(5, 67, 0);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as td:
    test = Path(td) / "module.c"
    exe = Path(td) / "module"
    test.write_text(source, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-pthread",
                        "-I", dm / "third_party/vulkan-headers/include", "-I", vk, test,
                        *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} Qualcomm module rewrite, capability guards and original SPIR-V preservation")
