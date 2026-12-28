"""Run the device-loss range diagnostic against a synthetic placed-memory table."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

dm = (Path(sys.argv[1]) / "dm").resolve()
vk = dm / "gfx/vk_android"
dev = (vk / "vka_dev.c").read_text(encoding="utf8")
mem = (vk / "vka_mem.c").read_text(encoding="utf8")
header = (vk / "vka.h").read_text(encoding="utf8")
assert "void prg_fault_ranges(uint32_t count, const VkDeviceFaultAddressInfoEXT *faults);" in header
call = "prg_fault_ranges(n.addressInfoCount, ai);"
assert dev.count(call) == 1
assert dev.index("static void fault_report(void) {") < dev.index("GPU hang: fault address") < dev.index(call) < dev.index("GPU hang: vendor fault")
segment = next(s for s in mem.splitlines() if s.startswith("typedef struct { uintptr_t lo, hi;") and s.endswith("} seg_t;"))
probe = mem[mem.index("// PRG fault coverage."):mem.index("// End PRG fault coverage.")]
assert "pthread_rwlock_tryrdlock" in probe and "pthread_rwlock_rdlock" not in probe
assert not any(x in probe for x in ("vk.", "malloc(", "g_vp_mu", "memcpy(", "%p", "vka_addr("))
code = r"""
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdarg.h>

static struct { int prg_qcom_safe, driver_id; struct { uint32_t vendorID; } props; } V;
static int held, busy, attempts, g_rw;
static int try_read(int *lock) {
    assert(lock == &g_rw && !held);
    ++attempts;
    if (busy) return 1;
    held = 1;
    return 0;
}
static void release(int *lock) { assert(lock == &g_rw && held); held = 0; }
#define pthread_rwlock_tryrdlock try_read
#define pthread_rwlock_unlock release
static uint64_t vka_mem_gen(void) { assert(held); return 71; }
static int nlog;
static char output[70][240];
static void logmsg(const char *fmt, ...) __attribute__((format(printf,1,2)));
static void logmsg(const char *fmt, ...) {
    assert(!held && nlog < 70);
    va_list ap; va_start(ap, fmt);
    int n = vsnprintf(output[nlog++], sizeof output[0], fmt, ap);
    va_end(ap);
    assert(n > 0 && n < (int)sizeof output[0]);
}
#define VLOG logmsg
""" + segment + r"""
static seg_t g_sg[] = {
    {.lo=100,.hi=130,.bda=500,.cpu_mapped=1,.fd_alias=1},
    {.lo=150,.hi=160,.bda=0,.cpu_mapped=1},
    {.lo=300,.hi=330,.bda=111},
    {.lo=400,.hi=402,.bda=UINT64_MAX},
    {.lo=500,.hi=500,.bda=400}
};
static int g_nsg = 5;
""" + probe + r"""
int main(void) {
    seg_t saved[5]; memcpy(saved, g_sg, sizeof saved);
    VkDeviceFaultAddressInfoEXT faults[32] = {
        {VK_DEVICE_FAULT_ADDRESS_TYPE_READ_INVALID_EXT, 111, 0},
        {VK_DEVICE_FAULT_ADDRESS_TYPE_WRITE_INVALID_EXT, 130, 0},
        {VK_DEVICE_FAULT_ADDRESS_TYPE_EXECUTE_INVALID_EXT, 0, 0},
        {VK_DEVICE_FAULT_ADDRESS_TYPE_READ_INVALID_EXT, 499, 0},
        {VK_DEVICE_FAULT_ADDRESS_TYPE_READ_INVALID_EXT, 155, 0},
        {VK_DEVICE_FAULT_ADDRESS_TYPE_READ_INVALID_EXT, UINT64_MAX, 0}
    };
    V.props.vendorID=0x5143;
    V.driver_id=VK_DRIVER_ID_QUALCOMM_PROPRIETARY;
    prg_fault_ranges(1, faults);
    V.prg_qcom_safe=1; V.driver_id=VK_DRIVER_ID_MESA_TURNIP;
    prg_fault_ranges(1, faults);
    V.driver_id=VK_DRIVER_ID_QUALCOMM_PROPRIETARY; V.props.vendorID=0;
    prg_fault_ranges(1, faults);
    V.props.vendorID=0x5143;
    prg_fault_ranges(0, faults);
    prg_fault_ranges(1, NULL);
    assert(!nlog && !attempts);
    busy=1;
    prg_fault_ranges(6, faults);
    assert(attempts==1 && nlog==1 && strstr(output[0],"busy") && !held);
    busy=0; nlog=0;
    prg_fault_ranges(6, faults);
    assert(attempts==2 && !held && nlog==11);
    assert(strstr(output[0], "5 placed segments generation=71"));
    assert(strstr(output[1], "#1 guest=inside nearestByte=0 span=30 offset=11 fd=1 mapped=1"));
    assert(strstr(output[2], "#1 bda=inside nearestByte=0 span=30 offset=0"));
    assert(strstr(output[3], "#2 guest=after nearestByte=1"));
    assert(strstr(output[4], "#2 bda=inside nearestByte=0 span=30 offset=19"));
    assert(strstr(output[5], "#4 guest=after nearestByte=98"));
    assert(strstr(output[6], "#4 bda=before nearestByte=1"));
    assert(strstr(output[7], "#5 guest=inside nearestByte=0 span=10 offset=5"));
    assert(strstr(output[8], "#5 bda=after nearestByte=15"));
    assert(strstr(output[10], "#6 bda=after nearestByte=")); // wrapping BDA span ignored
    assert(!memcmp(saved, g_sg, sizeof saved));
    g_nsg=0; nlog=0;
    for (int i=0; i<32; ++i) faults[i]=faults[0];
    prg_fault_ranges(33, faults);
    assert(!held && nlog==65 && strstr(output[63], "#32 guest=none") && strstr(output[64], "#32 bda=none"));
    return 0;
}
"""
with tempfile.TemporaryDirectory() as td:
    source, exe = Path(td) / "fault.c", Path(td) / "fault"
    source.write_text(code, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-I",
                        dm / "third_party/vulkan-headers/include", source,
                        *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} nonblocking Qualcomm fault diagnostics, guest and device ranges")
