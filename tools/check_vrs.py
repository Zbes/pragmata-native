#!/usr/bin/env python3
"""Exercise the patched replay's VRS rules and telemetry with a fake Vulkan sink."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

source = (Path(sys.argv[1] if len(sys.argv) > 1 else "runtime")
          / "dm/gfx/vk_android/vka_draw.c").read_text(encoding="utf8")


def section(first, end):
    if source.count(first) != 1:
        raise ValueError("ambiguous or missing VRS anchor: " + first)
    pos = source.index(first)
    return source[pos:source.index(end, pos)]


# Reuse production pass classification, per-draw guards and final counter placement.
rules = section("static uint64_t g_vrs_n,", "\ntypedef struct {")
draw = section("    if (V.vrs) {\n        uint32_t ew = R.vrs_pass_w", "\n    DY.valid = 1;")
count = section("    #undef PSQ\n    g_draws++;", "\n    if (icand")
if not (source.index(draw) < source.index("    #define PSQ(call)") < source.index(count)):
    raise ValueError("coarse draws must be counted after encoding")

stub = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef unsigned VkFormat;
typedef struct { int imageView; } VkRenderingAttachmentInfo;
enum { VK_FORMAT_UNDEFINED=0, VK_FORMAT_R8G8B8A8_UNORM=37, VK_FORMAT_R8G8B8A8_SRGB=43,
       VK_FORMAT_B8G8R8A8_UNORM=44, VK_FORMAT_B8G8R8A8_SRGB=50, VK_FORMAT_R16G16_SFLOAT=83,
       VK_FORMAT_R32G32_UINT=101, VK_FORMAT_B10G11R11_UFLOAT_PACK32=122,
       VK_FORMAT_D32_SFLOAT_S8_UINT=130, VK_COMPARE_OP_ALWAYS=7 };
enum { VKA_VRS_1X1=1, VKA_VRS_2X1=2, VKA_VRS_1X2=4, VKA_VRS_2X2=8,
       VKA_VRS_4X2=16, VKA_VRS_2X4=32, VKA_VRS_4X4=64 };
#define DM_GAME_VRS_PASSES ""
#define VKA_ENV(key, fallback) (getenv(key) ? atoi(getenv(key)) : (fallback))
static _Atomic uint32_t vka_env_gen=1;
static struct { uint32_t vrs_pass_w, vrs_pass_h, ncolor; int prg_vrs_need_depth; VkFormat cf[3], df, sf; } R;
static struct { int vrs; uint32_t vrs_rates_1x; } V = {1, 15};
static struct { uint32_t vrs_w, vrs_h, dw, dt, dc; } DY;
static unsigned reports, g_draws;
static char msg[512];
#define VLOG(...) do { ++reports; snprintf(msg,sizeof msg,__VA_ARGS__); } while (0)
static int vka_env_str(const char *key, char *out, size_t n) {
    const char *s=getenv(key);
    if (!s || !*s) return 0;
    snprintf(out,n,"%s",s);
    return 1;
}
static void vrs_emit(uint32_t w, uint32_t h) { DY.vrs_w=w; DY.vrs_h=h; }
'''
fixture = r'''
static void change(const char *key, const char *value) {
    assert((value ? setenv(key,value,1) : unsetenv(key)) == 0);
    ++vka_env_gen;
}
static void pass(int w, int h, int colors, VkFormat fmt, VkFormat depth,
                 int layers, int samples, int bc, int clear, unsigned expected) {
    VkRenderingAttachmentInfo ca[3]={{0}};
    R.ncolor=colors;
    R.df=depth;
    for (int i=0; i<colors; i++) { ca[i].imageView=1; R.cf[i]=fmt; }
    vrs_pass(ca,colors,depth!=0,w,h,layers,samples,bc,clear);
    assert(DY.vrs_w==expected && DY.vrs_h==1);
}
enum { VKA_FS_F_DISCARD=1, VKA_FS_F_DEPTH_OR_SMASK=2 };
#define draw_writes(sh,d) 0
#define stencil_writes(d) 1
static void issue(int guard, int aborted, int mdi_n) {
    struct { int a2c, alpha_func, logic_en; struct { int mask; } att[3]; } k={0};
    struct { int rast_discard; } state={guard==8}, *d=&state;
    struct { int fs_flags; } flags={guard==3 ? 1 : guard==4 ? 2 : 0}, *fs=&flags;
    int hs=guard==2, memory_writes=guard==5, mesh=guard==6, g_dyn_filter=1;
    void *memu_e=guard==10 ? &state : NULL;
    k.att[0].mask=guard!=7; k.logic_en=guard==9; k.a2c=guard==11; k.alpha_func=guard==12;
    DY.dw=guard==1;
    DY.dt=guard!=13;
    DY.dc=guard==14 ? VK_COMPARE_OP_ALWAYS : 1;
'''
tests = r'''
}
int main(void) {
    char stats[600];
    change("DM_VK_VRS_PASSES",NULL);
    change("DM_VK_VRS_RATE",NULL);
    change("DM_VK_VRS_COARSE","1");
    change("DM_PRG_FULL_HD","1");
    change("DM_PRG_SOURCE_HEIGHT","720");
    // The generic size-free rule cannot match 1280-wide targets.
    uint32_t rw=1,rh=1;
    assert(!vrs_match_entry("c0:122 d:130=2x1",1280,720,"c0:122 d:130",2,1,&rw,&rh));
    pass(1280,720,1,122,130,1,1,0,0,2);
    assert(prg_vrs.rated==1 && prg_vrs.draws==0);
    for(int i=1; i<=12; i++) {
        issue(i,0,0);
        assert(DY.vrs_w==1 && DY.vrs_h==1 && !prg_vrs.draws);
    }
    // Depth attached does not imply a scene draw. A fullscreen resolve can
    // disable depth or set ALWAYS, then a scene draw should restore 2x1.
    issue(13,0,0); assert(DY.vrs_w==1 && !prg_vrs.draws);
    issue(14,0,0); assert(DY.vrs_w==1 && !prg_vrs.draws);
    assert(prg_vrs.post_draws==2);
    issue(0,1,0); issue(0,0,1);
    assert(!prg_vrs.draws);
    issue(0,0,0);
    assert(prg_vrs.draws==1 && g_vrs_draw_demote==14 && DY.vrs_w==2);
    // 1:1 scene and post output have identical 1280x720 packed colour.
    pass(1280,720,1,122,0,1,1,0,0,1);
    issue(0,0,0); assert(DY.vrs_w==1 && prg_vrs.draws==1);
    // No accidental HUD, motion, shadow, MRT, depth-clear, MSAA or array coverage.
    pass(1280,720,0,0,130,1,1,0,0,1);
    pass(1280,720,1,44,0,1,1,0,0,1);
    pass(1280,720,1,83,0,1,1,0,0,1);
    pass(1280,720,2,122,130,1,1,0,0,1);
    pass(1280,720,1,122,126,1,1,0,0,1);
    pass(1280,720,1,122,130,1,1,0,1,1);
    pass(1280,720,1,122,130,1,4,0,0,1);
    pass(1280,720,1,122,130,2,1,0,0,1);
    pass(1280,720,1,122,130,1,1,1,0,1);
    pass(640,360,1,122,130,1,1,0,0,1);
    pass(640,360,1,122,0,1,1,0,0,2);
    issue(13,0,0); assert(DY.vrs_w==2 && prg_vrs.post_draws==2);
    assert(prg_vrs.full==6 && prg_vrs.half==1 && prg_vrs.blocked==5 && prg_vrs.rated==2);
    change("DM_PRG_SOURCE_HEIGHT","540");
    pass(960,540,1,122,130,1,1,0,0,2);
    pass(960,540,1,122,0,1,1,0,0,2);
    issue(13,0,0); assert(DY.vrs_w==2 && prg_vrs.post_draws==2);
    pass(480,270,1,122,0,1,1,0,0,2);
    pass(480,270,1,122,130,1,1,0,0,1);
    pass(960,540,1,83,0,1,1,0,0,1);
    pass(960,540,2,122,130,1,1,0,0,1);
    pass(992,558,1,122,0,1,1,0,0,1);
    pass(1280,720,1,122,0,1,1,0,0,1);
    change("DM_VK_VRS_COARSE","0");
    pass(960,540,1,122,130,1,1,0,0,1);
    change("DM_VK_VRS_COARSE","1");
    change("DM_PRG_SOURCE_HEIGHT","558");
    pass(992,558,1,122,0,1,1,0,0,1);
    pass(496,279,1,122,0,1,1,0,0,1);
    pass(992,560,1,122,0,1,1,0,0,1);
    change("DM_PRG_SOURCE_HEIGHT","360");
    pass(640,360,1,122,130,1,1,0,0,2);
    pass(320,180,1,122,0,1,1,0,0,2);
    assert(prg_vrs.rated==7);
    assert(!prg_vrs_height(NULL,"720") && !prg_vrs_height("1","560") && !prg_vrs_height("1",NULL));
    change("DM_PRG_SOURCE_HEIGHT","720");
    change("DM_VK_VRS_RATE","1x1");
    pass(1280,720,1,122,130,1,1,0,0,1);
    change("DM_VK_VRS_RATE",NULL);
    V.vrs_rates_1x=VKA_VRS_1X1;
    pass(1280,720,1,122,130,1,1,0,0,1);
    V.vrs_rates_1x=15;
    change("DM_VK_VRS_COARSE","0");
    pass(1280,720,1,122,130,1,1,0,0,1);
    vka_vrs_stats(stats,sizeof stats,1);
    assert(!reports && prg_vrs.rated==7);
    change("DM_VK_VRS_COARSE","1");
    change("DM_VK_VRS_PASSES","1280x720 c0:122 d:130=1x1; 1280x720 c0:122=2x1");
    pass(1280,720,1,122,130,1,1,0,0,1);
    pass(1280,720,1,122,0,1,1,0,0,2);
    issue(13,0,0);
    assert(DY.vrs_w==2 && !prg_vrs.height && prg_vrs.draws==3 && prg_vrs.rated==7);
    change("DM_VK_VRS_PASSES",NULL);
    change("DM_PRG_FULL_HD","0");
    pass(1280,720,1,122,130,1,1,0,0,1);
    pass(384,216,1,122,0,1,1,0,0,2);
    change("DM_PRG_FULL_HD","1");
    pass(1280,720,1,122,130,1,1,0,0,2);
    for(int i=0; i<20; i++) vka_vrs_stats(stats,sizeof stats,1);
    assert(reports==12 && strstr(msg,"rated=8 coarse single draws=3 post guards=2"));
    puts("PASS: VRS 720p post protection, 540p opt-in, scene sizes, guards, overrides and bounded diagnostics");
}
'''
with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    test = root / "vrs_test.c"
    test.write_text("\n".join([stub, rules, fixture, draw, "    if (aborted) return;", count, tests]),
                    encoding="utf8")
    flags = ["-std=gnu11", "-O2", "-Wall", "-Werror=implicit-function-declaration", str(test)]
    subprocess.run(["gcc", *flags, "-o", root / "host"], check=True)
    subprocess.run([root / "host"], check=True)
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        subprocess.run(["aarch64-linux-gnu-gcc", *flags, "-static", "-o", root / "arm64"], check=True)
        subprocess.run(["qemu-aarch64", root / "arm64"], check=True)
    else:
        print("ARM64 VRS test unavailable (requires gcc-aarch64-linux-gnu and qemu-user)")
