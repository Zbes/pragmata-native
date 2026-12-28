"""Exercise stock-driver sampled descriptor replacement and replay defaults."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

vk = (Path(sys.argv[1]) / "dm/gfx/vk_android").resolve()
draw = (vk / "vka_draw.c").read_text(encoding="utf8")
tex = (vk / "vka_tex.c").read_text(encoding="utf8")
rep = (vk / "vka_exec.c").read_text(encoding="utf8")


def function(text, signature):
    i = text.index(signature)
    return text[i:text.index("\n}", i)+2] + "\n"


write = function(tex, "static void write_tex(int id,")
zero = write.index("descriptor = prg_sample_zero(e, cb)")
# The first use can acquire g_tmu recursively through vka_tex_get.
assert write.rindex("pthread_mutex_unlock(", 0, zero) > write.rindex("pthread_mutex_lock(", 0, zero)
assert write.index("pthread_mutex_lock(", zero) < write.index("if (view == g_null_view) g_pfb_st[id] |= PFB_NULL")
assert "VK_NULL_HANDLE, descriptor, VK_IMAGE_LAYOUT_GENERAL" in write
assert "vka_tex_get(tt, cb)" in draw and "vka_tex_ref(*pim)" in draw
assert "prg_watch_dispatch(sh[5]->key)" in draw and "prg_watch_part();" in rep
assert 'VKA_ENV("DM_VK_TEX_POOL_LIFETIME", V.prg_qcom_safe)' in tex
assert "if ((sparse_scan || prg_cpu_scan) && g_nsparse_live)" in tex
assert "if (prg_cpu_scan && (im->vbind || im->stamp >= now)) continue;" in tex
assert "if (!sparse_scan && !(prg_cpu_scan && im->stamp < now)) continue;" in tex

test = r"""
#include <assert.h>
#include <stdint.h>
#include "vka_poolslot.h"
typedef uintptr_t VkImageView;
typedef uintptr_t VkCommandBuffer;
#define VK_NULL_HANDLE 0
#define VK_DRIVER_ID_MESA_TURNIP 18
static int override = -1;
#define VKA_ENV(name,def) (override < 0 ? (def) : override)
static struct { int prg_qcom_safe, db_on, driver_id; } V;
enum { NVN_TEXTURE_TARGET_1D, NVN_TEXTURE_TARGET_2D, NVN_TEXTURE_TARGET_3D,
       NVN_TEXTURE_TARGET_1D_ARRAY, NVN_TEXTURE_TARGET_2D_ARRAY,
       NVN_TEXTURE_TARGET_CUBEMAP, NVN_TEXTURE_TARGET_CUBEMAP_ARRAY };
enum { DMSH_VK_DIM_ARRAY=8, DMSH_VK_DIM_UINT=16, DMSH_VK_DIM_SINT=32 };
typedef struct { int set_target, target, set_format, format; } view_t;
typedef struct { int img, has_v; view_t v; struct { struct { int format, target, samples; } d; } t; } treg_ent;
typedef struct { int kind; } vka_fmt;
static int vka_fmt_of(int f, vka_fmt *out) { out->kind=f; return f>=0; }
static int typed_stencil_view(const treg_ent *e, int aspect) { return aspect==4; }
#define aspect_of(k) (k)
static VkImageView prg_placeholder_cb(uint8_t dim, int storage, VkCommandBuffer cb) {
    assert(!storage && cb == 7); return dim;
}
""" + function(tex, "static VkImageView prg_sample_zero(") + function(draw, "static int dispatch_order_on(") + r"""
int main(void) {
    treg_ent e = {0};
    e.t.d.target = NVN_TEXTURE_TARGET_2D;
    assert(!prg_sample_zero(&e, 7) && !dispatch_order_on());
    V.driver_id = VK_DRIVER_ID_MESA_TURNIP;
    assert(!prg_sample_zero(&e, 7) && dispatch_order_on());
    V.driver_id = 8;
    V.prg_qcom_safe = 1;
    assert(dispatch_order_on());
    override = 0;
    assert(!dispatch_order_on());
    assert(!prg_sample_zero(&e, 0));
    VkImageView dummy = prg_sample_zero(&e, 7);
    assert(dummy==1);
    vkps slots = {0};
    const void *old, *stale = &e, *placeholder = (void*)dummy;
    assert(vkps_put(&slots, 20, stale, 8, &old) && !old);
    assert(vkps_put(&slots, 20, placeholder, 0, &old) && old==stale);
    assert(!vkps_put(&slots, 20, placeholder, 0, &old));
    assert(vkps_put(&slots, 20, stale, 9, &old) && old==placeholder);
    vkps_free(&slots);
    e.has_v=1; e.v=(view_t){1, NVN_TEXTURE_TARGET_2D_ARRAY, 1, 1};
    assert(prg_sample_zero(&e, 7)==(1|8|16));
    e.v.target=NVN_TEXTURE_TARGET_CUBEMAP_ARRAY; e.v.format=2;
    assert(prg_sample_zero(&e, 7)==(3|8|32));
    e.v.target=NVN_TEXTURE_TARGET_3D; e.v.format=4;
    assert(prg_sample_zero(&e, 7)==(2|16));
    e.v.format=-1; assert(!prg_sample_zero(&e, 7));
    e.v.format=0; e.img=1; assert(!prg_sample_zero(&e, 7));
    e.img=0; e.t.d.samples=4; assert(!prg_sample_zero(&e, 7));
    e.t.d.samples=1; V.db_on=1; assert(!prg_sample_zero(&e, 7));
    return 0;
}
"""
with tempfile.TemporaryDirectory() as td:
    src, exe = Path(td)/"stream.c", Path(td)/"stream"
    src.write_text(test, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-I", vk,
                        src, *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True, timeout=10)
        print(f"PASS: {cc} stock sampled-slot replacement, typed views and dispatch ordering")
