"""Exercise the stock-driver diagnostic wrappers with synthetic Vulkan calls."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

dm = (Path(sys.argv[1]) / "dm").resolve()
vka = dm / "gfx/vk_android"
dev = (vka / "vka_dev.c").read_text(encoding="utf8")
pso = (vka / "vka_pso.c").read_text(encoding="utf8")
shader = (vka / "vka_shader.c").read_text(encoding="utf8")
assert dev.index("vka_shader_module_id_hook();") < dev.index("V.prg_qcom_safe =") < dev.index("prg_trace_install();")
assert "prg_q_scope(what, vs, fs);" in pso and "prg_q_scope(NULL, 0, 0);" in pso
assert 'prg_q_scope("retyped", s->key, 0);' in shader
assert 'prg_q_scope("library", key, 0);' in shader
body = dev[dev.index("// PRG compile trace:"):dev.index("// End PRG compile trace.")]
test = r"""
#define _GNU_SOURCE
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <stdatomic.h>
#include <pthread.h>
#include <stdio.h>
#include <string.h>
static struct { int prg_qcom_safe; } V;
static struct {
    PFN_vkCreateShaderModule vkCreateShaderModule;
    PFN_vkCreateComputePipelines vkCreateComputePipelines;
    PFN_vkCreateGraphicsPipelines vkCreateGraphicsPipelines;
} vk;
static _Thread_local unsigned messages;
static _Thread_local char buf[2][384];
#define VLOG(...) ((void)snprintf(buf[messages++ % 2],sizeof buf[0],__VA_ARGS__))
""" + body + r"""
static unsigned forwarded;
static VkResult VKAPI_CALL cc(VkDevice d, VkPipelineCache c, uint32_t n, const VkComputePipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *p) {
    assert(n == 1 && i->flags == 7); forwarded++; return VK_ERROR_UNKNOWN;
}
static VkResult VKAPI_CALL gc(VkDevice d, VkPipelineCache c, uint32_t n, const VkGraphicsPipelineCreateInfo *i, const VkAllocationCallbacks *a, VkPipeline *p) {
    assert(n == 1 && i->flags == 3); forwarded++; return VK_SUCCESS;
}
static VkResult VKAPI_CALL sm(VkDevice d, const VkShaderModuleCreateInfo *ci, const VkAllocationCallbacks *a, VkShaderModule *m) {
    assert(ci->codeSize == 32); forwarded++; return VK_SUCCESS;
}
static void *other(void *arg) {
    assert(!prg_ctx.name);
    prg_q_scope("retyped", 42, 0);
    VkShaderModuleCreateInfo ci = {.codeSize=32};
    assert(vk.vkCreateShaderModule(NULL,&ci,NULL,NULL)==VK_SUCCESS);
    assert(messages == 2 && strstr(buf[0],"begin #1 ") && strstr(buf[1],"end #1 "));
    assert(strstr(buf[0],"retyped keys=000000000000002a/") && strstr(buf[0],"count=8"));
    return NULL;
}
int main(void) {
    vk.vkCreateComputePipelines = cc; vk.vkCreateGraphicsPipelines = gc; vk.vkCreateShaderModule = sm;
    prg_trace_install();
    assert(vk.vkCreateComputePipelines==cc && vk.vkCreateGraphicsPipelines==gc && vk.vkCreateShaderModule==sm);
    V.prg_qcom_safe = 1; prg_trace_install(); prg_trace_install();
    prg_q_scope("gfx-sample", 1, 2);
    pthread_t thread;
    assert(!pthread_create(&thread,NULL,other,NULL));
    assert(!pthread_join(thread,NULL));
    VkGraphicsPipelineCreateInfo g = {.flags=3};
    VkComputePipelineCreateInfo c = {.flags=7};
    for (int i=0; i<2048; ++i)
        assert(vk.vkCreateGraphicsPipelines(NULL,VK_NULL_HANDLE,1,&g,NULL,NULL)==VK_SUCCESS);
    assert(messages==4094 && forwarded==2049);
    assert(strstr(buf[0],"begin #2048 ") && strstr(buf[1],"end #2048 "));
    assert(strstr(buf[0],"gfx-sample keys=0000000000000001/0000000000000002"));
    prg_q_scope(NULL,0,0);
    assert(vk.vkCreateComputePipelines(NULL,VK_NULL_HANDLE,1,&c,NULL,NULL)==VK_ERROR_UNKNOWN);
    assert(messages==4096 && forwarded==2050);
    assert(strstr(buf[0],"begin #2050 ") && strstr(buf[0],"kind=cs aux keys=0000000000000000/"));
    assert(strstr(buf[1],"end #2050 ") && strstr(buf[1],"result=-"));
    return 0;
}
"""
with tempfile.TemporaryDirectory() as td:
    source = Path(td) / "trace.c"
    exe = Path(td) / "trace"
    source.write_text(test, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-pthread",
                        "-I", dm / "third_party/vulkan-headers/include", source,
                        *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} QCOM paired compiler diagnostics, thread keys and compute after cap")
