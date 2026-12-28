"""Exercise the production depth read and graphics build call with mock Vulkan on host and ARM64."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

vk = (Path(sys.argv[1]) / "dm/gfx/vk_android").resolve()
draw, pso, replay, header = [(vk/p).read_text(encoding="utf8") for p in
                            ("vka_draw.c", "vka_pso.c", "vka_exec.c", "vka.h")]
crumbs = header[header.index("enum { CR_PART_BEGIN"):].split(";", 1)[0] + ";"
assert "before depth texel read for pass" in replay and "after depth texel read for pass" in replay
assert "c->kind == CR_DEPTH_READ || c->kind == CR_DEPTH_READY" in replay
a = draw.index("static int prg_depth_read(")
read = draw[a:draw.index("\n}", a)+2]
b = draw.index("int copied = prg_depth_read(")
assert draw.index("prg_depth_layer = l0;") < b < draw.index("prg_before_pass(g_cb") < draw.index("vk.vkCmdBeginRenderPass(g_cb, &rb")
assert "s_im[8], s_lv[8], prg_depth_layer, s_nl[8]" in draw[b:b+150]
assert "prg_match && !prg_alt && R.prg_depth == PRG_CLASSIC" in draw[b-300:b]
assert "dp->loadOp == VK_ATTACHMENT_LOAD_OP_LOAD && !nlate" in draw[b-300:b]
assert "PRG QCOM depth draw pass=" in draw
a = pso.index('const char *alt = getenv("DM_PRG_QCOM_ALT");',pso.index("PRG QCOM depth late twin changed"))
guard = pso[a:pso.index(";", pso.index("P->prg_alt_unopt =",a))+1]
assert "V.prg_qcom_safe && k->prg_depth == PRG_LATE && !mesh" in pso[a-760:a]
assert "prg_depth_pair(sh[0]->key, s->key)" in pso[a-760:a]
b = pso.index("static VkPipeline full_pipeline(")
a = pso.index("    VkResult r;\n    if (!how && P->prg_alt_unopt)",b)
compile_call = pso[a:pso.index("    P->ci.flags = flags0;",a)]
assert pso.index("build_begin(", b) < a < pso.index("build_end(bslot)",b)

c = r"""
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include "vka_gkey.h"
static char report[192];
#define VLOG(...) ((void)snprintf(report, sizeof report, __VA_ARGS__))
typedef struct {
    VkImage img;
    unsigned samples, aspect, usage, levels, layers;
    struct { VkFormat vk; } f;
} vka_img;
typedef struct { VkBuffer buf; VkDeviceSize off; } vka_span;
static int seq, no_scratch;
static int vka_scratch(size_t size, size_t align, vka_span *out) {
    assert(size == 16 && align == 16 && seq == 0);
    *out = (vka_span){(VkBuffer)3, 48};
    return !no_scratch;
}
""" + crumbs + r"""
static void vka_crumb(VkCommandBuffer cb, int kind, uint64_t pass) {
    assert(cb == (VkCommandBuffer)1 && pass == 63905);
    assert((seq == 0 && kind == CR_DEPTH_READ) || (seq == 4 && kind == CR_DEPTH_READY));
    ++seq;
}
static void vka_barrier(VkCommandBuffer cb) {
    assert(cb == (VkCommandBuffer)1 && (seq == 1 || seq == 3)); ++seq;
}
static VKAPI_ATTR void VKAPI_CALL copy(VkCommandBuffer cb, VkImage src, VkImageLayout layout,
                                       VkBuffer buf, uint32_t n, const VkBufferImageCopy *r) {
    assert(seq == 2 && n == 1 && cb == (VkCommandBuffer)1 && src == (VkImage)2);
    assert(layout == VK_IMAGE_LAYOUT_GENERAL && buf == (VkBuffer)3 && r->bufferOffset == 48);
    assert(r->imageSubresource.aspectMask == VK_IMAGE_ASPECT_DEPTH_BIT && r->imageSubresource.mipLevel == 2);
    assert(r->imageSubresource.baseArrayLayer == 3 && r->imageSubresource.layerCount == 1);
    assert(r->imageExtent.width == 1 && r->imageExtent.height == 1 && r->imageExtent.depth == 1);
    ++seq;
}
static VkPipelineCache g_pc = (VkPipelineCache)4;
static struct { VkDevice dev; int gpl, driver_id; struct {unsigned vendorID;} props; } V;
typedef struct { VkGraphicsPipelineCreateInfo ci; int prg_alt_unopt; } pstate;
static int tries, test_trial;
static VkResult fail;
static VkPipelineCreationFeedback fb_all, fb_st[5];
static VKAPI_ATTR VkResult VKAPI_CALL create(VkDevice dev, VkPipelineCache pc, uint32_t n,
    const VkGraphicsPipelineCreateInfo *ci, const VkAllocationCallbacks *alloc, VkPipeline *p) {
    assert(dev == V.dev && n == 1 && !alloc && !*p && ci->pNext == &fb_all);
    assert(ci->flags & VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR);
    assert(fb_all.duration == 0 && fb_st[4].duration == 0);
    ++tries;
    if (test_trial && tries == 1) {
        assert(!pc && (ci->flags & VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION_BIT));
        fb_all.duration = fb_st[4].duration = 8;
        if (fail) return fail;
    } else {
        assert(pc == g_pc && !(ci->flags & VK_PIPELINE_CREATE_DISABLE_OPTIMIZATION_BIT));
    }
    *p = (VkPipeline)5;
    return VK_SUCCESS;
}
static struct { PFN_vkCmdCopyImageToBuffer vkCmdCopyImageToBuffer;
                PFN_vkCreateGraphicsPipelines vkCreateGraphicsPipelines; } vk = {copy, create};
""" + read + r"""
static int selected(vka_gkey *k, int extra) {
    pstate state = {0}, *P = &state;
    int sh[8] = {0}; sh[2] = extra;
""" + guard + r"""
    return P->prg_alt_unopt;
}
static void run(int selected, const char *how, VkResult failure, VkResult expected, int count) {
    tries = 0; test_trial = selected && !how; fail = failure;
    pstate state = {0}, *P = &state;
    P->prg_alt_unopt = selected;
    P->ci.flags = VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR;
    P->ci.pNext = &fb_all;
    VkPipeline p = VK_NULL_HANDLE;
    fb_all.duration = fb_st[4].duration = 0;
""" + compile_call + r"""
    assert(tries == count && r == expected && !!p == (expected == VK_SUCCESS));
    assert(P->ci.flags == VK_PIPELINE_CREATE_CAPTURE_STATISTICS_BIT_KHR && P->ci.pNext == &fb_all);
}
int main(void) {
    vka_img im = {(VkImage)2, 1, VK_IMAGE_ASPECT_DEPTH_BIT | VK_IMAGE_ASPECT_STENCIL_BIT,
                  VK_IMAGE_USAGE_TRANSFER_SRC_BIT, 3, 4, {VK_FORMAT_D24_UNORM_S8_UINT}};
    VkCommandBuffer cb = (VkCommandBuffer)1;
    assert(!prg_depth_read(cb, NULL, 2,3,1,63905));
    assert(!prg_depth_read(cb, &im, 3,3,1,63905));
    assert(!prg_depth_read(cb, &im, 2,4,1,63905));
    assert(!prg_depth_read(cb, &im, 2,3,2,63905));
    im.samples = 4; assert(!prg_depth_read(cb, &im, 2,3,1,63905)); im.samples = 1;
    im.usage = 0; assert(!prg_depth_read(cb, &im, 2,3,1,63905)); im.usage = VK_IMAGE_USAGE_TRANSFER_SRC_BIT;
    no_scratch = 1; assert(!prg_depth_read(cb, &im, 2,3,1,63905)); no_scratch = 0;
    assert(seq == 0 && prg_depth_read(cb, &im, 2,3,1,63905) && seq == 5);
    vka_gkey k = {.dfmt = VK_FORMAT_D24_UNORM_S8_UINT, .samples = 1};
    V.props.vendorID = 0x5143u; V.driver_id = VK_DRIVER_ID_QUALCOMM_PROPRIETARY;
    unsetenv("DM_PRG_QCOM_ALT"); assert(!selected(&k,0));
    setenv("DM_PRG_QCOM_ALT","1",1); assert(selected(&k,0) && !selected(&k,1));
    V.gpl = 1; assert(!selected(&k,0)); V.gpl = 0;
    V.driver_id = VK_DRIVER_ID_MESA_TURNIP; assert(!selected(&k,0));
    run(0,NULL,0,0,1); run(1," (prewarm)",0,0,1); run(1,NULL,0,0,1);
    run(1,NULL,VK_ERROR_UNKNOWN,VK_SUCCESS,2);
    run(1,NULL,VK_ERROR_DEVICE_LOST,VK_ERROR_DEVICE_LOST,1);
    run(1,NULL,VK_ERROR_OUT_OF_DEVICE_MEMORY,VK_ERROR_OUT_OF_DEVICE_MEMORY,1);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as td:
    src, exe = Path(td)/"depth_sync.c", Path(td)/"test"
    src.write_text(c,encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc,"-std=gnu11","-Wall","-Werror","-O2","-I",vk,"-I",vk.parents[1]/"third_party/vulkan-headers/include",
                        src,*(["-static"] if run else []),"-o",exe],check=True)
        subprocess.run([*run, exe],check=True,timeout=10)
        print(f"PASS: {cc} depth view copy, barrier order, alternate compiler and bounded fallback")
