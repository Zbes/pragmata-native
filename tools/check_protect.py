"""Check stock Qualcomm robust-buffer defaults and optional GPU breadcrumbs."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

dm = (Path(sys.argv[1]) / "dm").resolve()
vk = dm / "gfx/vk_android"
dev = (vk / "vka_dev.c").read_text(encoding="utf8")
replay = (vk / "vka_exec.c").read_text(encoding="utf8")
guard = dev[dev.index("// PRG buffer guard:"):dev.index("// End PRG buffer guard.")]
probe = dev.index("VkPhysicalDeviceDescriptorIndexingProperties prg_di")
assert probe < dev.index(".pNext = &prg_di") < dev.index(".pNext = &pdr0") < dev.index("vk.vkGetPhysicalDeviceProperties2(V.pd, &pp0)")
assert dev.index("vk.vkGetPhysicalDeviceFeatures2(V.pd, &f2)") < dev.index(guard) < dev.index("vk.vkCreateDevice(V.pd,")
assert dev.index("V.desc_buf =") < dev.index(guard) < dev.index("V.prg_qcom_safe =")
begin = replay.index("static int prg_watch;")
end = replay.index("int vka_crumbs_level(void) {", begin)
crumbs = replay[begin:replay.index("\n}", end) + 2]
assert replay.count("vka_crumbs_dump();") >= 1
code = r"""
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>

static struct { int prg_qcom_safe, desc_buf; } V;
static const char *tag;
static const char *vka_driver_tag(void) { return tag; }
static int override = -1;
static char msg[512];
#define VLOG(...) ((void)snprintf(msg,sizeof msg,__VA_ARGS__))
#define VKA_ENV(k,d) (override < 0 ? (d) : override)
static VkPhysicalDeviceDescriptorIndexingProperties prg_di;
static VkPhysicalDeviceVulkan12Features f12;
static VkPhysicalDeviceProperties2 pp0;
static VkPhysicalDeviceDriverProperties pdr0;

static void check(int advertised, int advertised2, int expected) {
    VkPhysicalDeviceFeatures2 f2 = {0};
    f2.features.robustBufferAccess = advertised;
    struct { VkBool32 robustBufferAccess2; } frob = { advertised2 };
    VkPhysicalDeviceVulkan12Features saved = f12;
""" + guard + r"""
    assert(f2.features.robustBufferAccess == (advertised && expected));
    assert(frob.robustBufferAccess2 == (advertised2 && expected));
    assert(!memcmp(&saved,&f12,sizeof f12));
}

enum { CRUMB_N = 4096 };
static int g_crumb_lv, alloc_ok = 1;
static uint64_t frame;
static uint64_t vka_exec_replay_frame(void) { return frame; }
static uint32_t memory[CRUMB_N];
static struct { void *ptr; } g_crumb_buf;
#define vka_static(bytes,alignment,out) (alloc_ok ? ((out)->ptr=memory,1) : 0)
""" + crumbs + r"""
static void crumb_test(int safe, int expected) {
    V.prg_qcom_safe=safe;
    g_crumb_lv=-1;
    assert(vka_crumbs_level()==expected);
    assert(vka_crumbs_level()==expected);
}

int main(void) {
    unsetenv("DM_VK_DRIVER"); unsetenv("DM_PRG_QCOM_SAFE");
    pp0.properties.vendorID=0x5143;
    pdr0.driverID=VK_DRIVER_ID_QUALCOMM_PROPRIETARY;
    check(1,1,0);
    setenv("DM_PRG_QCOM_SAFE","1",1);
    check(1,1,1);
    check(1,0,1);
    check(0,1,0);
    check(0,0,0);
    f12.descriptorBindingSampledImageUpdateAfterBind=VK_TRUE;
    check(1,1,1);
    VkBool32 *flags[] = {&f12.descriptorBindingUniformBufferUpdateAfterBind,
        &f12.descriptorBindingStorageBufferUpdateAfterBind,
        &f12.descriptorBindingUniformTexelBufferUpdateAfterBind,
        &f12.descriptorBindingStorageTexelBufferUpdateAfterBind};
    for (int i=0; i<4; ++i) {
        *flags[i]=VK_TRUE;
        prg_di.robustBufferAccessUpdateAfterBind=VK_FALSE; check(1,1,0);
        override=1; check(1,1,0); override=-1;
        prg_di.robustBufferAccessUpdateAfterBind=VK_TRUE; check(1,1,1);
        *flags[i]=VK_FALSE;
    }
    V.desc_buf=1; check(1,1,0); V.desc_buf=0;
    override=0; check(1,1,0); override=-1;
    setenv("DM_VK_DRIVER","custom",1); check(1,1,0);
    setenv("DM_VK_DRIVER","system",1); check(1,1,1);
    tag="external"; check(1,1,0); tag=NULL;
    pp0.properties.vendorID=0x13b5; check(1,1,0);
    pp0.properties.vendorID=0x5143;
    pdr0.driverID=VK_DRIVER_ID_MESA_TURNIP; check(1,1,0);
    override=1; check(1,1,1); // an existing explicit override on other drivers
    unsetenv("DM_VK_CRUMBS"); unsetenv("DM_PRG_QCOM_ALT");
    crumb_test(1,0); crumb_test(0,0);
    const uint64_t first=0x9afa34b0c2072bfbULL, second=0x6e3e1db38660f8b5ULL;
    prg_watch_dispatch(first); assert(!prg_watch); // not stock
    crumb_test(1,0);
    prg_watch_dispatch(9); assert(!prg_watch);
    prg_watch_dispatch(first); assert(prg_watch==1 && !g_crumb_lv);
    frame=90; prg_watch_part(); assert(g_crumb_lv==2);
    frame=101; prg_watch_part(); assert(g_crumb_lv==2);
    frame=102; prg_watch_part(); assert(!g_crumb_lv);
    prg_watch_dispatch(second); prg_watch_part(); assert(!g_crumb_lv);
    prg_watch=0; alloc_ok=0;
    prg_watch_dispatch(second); prg_watch_part(); assert(!g_crumb_lv);
    alloc_ok=1; prg_watch=0;
    setenv("DM_PRG_QCOM_ALT","1",1);
    crumb_test(0,0); crumb_test(1,2);
    alloc_ok=0; crumb_test(1,0); alloc_ok=1;
    setenv("DM_VK_CRUMBS","0",1); crumb_test(1,0);
    prg_watch_dispatch(second); prg_watch_part(); assert(!g_crumb_lv);
    setenv("DM_VK_CRUMBS","1",1); crumb_test(1,1); crumb_test(0,1);
    return 0;
}
"""
with tempfile.TemporaryDirectory() as td:
    source = Path(td) / "protect.c"
    exe = Path(td) / "protect"
    source.write_text(code, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-I",
                        dm / "third_party/vulkan-headers/include", source,
                        *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} stock Qualcomm buffer robustness and bounded GPU trace and alternate mode")
