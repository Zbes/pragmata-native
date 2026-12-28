"""Exercise actual NVN pool teardown and worker drain against a deterministic queue."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

gfx = (Path(sys.argv[1]) / "dm/gfx").resolve()
nvn = (gfx / "nvn/hle_nvn.c").read_text(encoding="utf8")
worker = (gfx / "vk_android/vka_worker.c").read_text(encoding="utf8")
mem = (gfx / "vk_android/vka_mem.c").read_text(encoding="utf8")
assert "int prg_vp_soft(void) { return atomic_load_explicit(&prg_soft_active," in mem
begin = nvn.index("// PRG: Replay may still resolve software aliases")
finalize = nvn[begin:nvn.index("\nstatic void ft_flush(", begin)]
start = worker.index("void vka_worker_drain(void) {")
drain = worker[start:worker.index("\n", worker.index("void mtl_worker_drain(void) {", start))]

source = r"""
#include <assert.h>
#include <stdint.h>
#if TEST_ANDROID
#define __ANDROID__ 1
#endif
#define PLAT_APPLE 0
#define NVN(name, ret, ...) ret name(__VA_ARGS__)
#define NVN_MEMORY_POOL_FLAGS_PHYSICAL 0x400
#define NVN_MEMORY_POOL_FLAGS_VIRTUAL 0x200
typedef struct { void *mem; uint64_t size; unsigned flags; void *vp; int magic; } pool_t;
typedef pool_t NVNmemoryPool;
static int g_on, g_up, t_worker, hung, active, pool_locked, removed, waiting, checks;
static uint64_t g_qin, g_qout;
#define vka_hung() hung
#define pthread_mutex_lock(...) do { assert(!pool_locked && !removed && !waiting); waiting=1; } while (0)
#define pthread_mutex_unlock(...) do { assert(waiting); waiting=0; } while (0)
#define pthread_cond_wait(...) do { assert(waiting && !removed && !pool_locked && g_qout<g_qin); g_qout++; } while (0)
#define pthread_rwlock_wrlock(...) do { assert(!waiting && !pool_locked); pool_locked=1; } while (0)
#define pthread_rwlock_unlock(...) do { assert(pool_locked); pool_locked=0; } while (0)
#define pl_del(...) do { assert(pool_locked && !removed); removed=1; } while (0)
#define pc_del(...) ((void)0)
#define shp_del(...) ((void)0)
#define vpool_release(...) ((void)0)
#define nvn_dirty_remove_range(...) ((void)0)
#define vpool_drop_phys(...) assert(removed && !pool_locked)
#define mtl_pool_del(...) ((void)0)
#define fl_drop(...) ((void)0)
#define dm_device_share(...) ((void)0)
#define mtl_alias_drop_pool(...) ((void)0)
""" + drain + "\n" + finalize + r"""
#if SOFT
int prg_vp_soft(void) { ++checks; return active; }
#endif
static void run(unsigned flags, int storage, int bytes, int mode) {
    pool_t p = {storage ? &p : 0, bytes, flags, 0, 1};
    g_on = mode != 1;
    g_up = mode != 2;
    t_worker = mode == 3;
    hung = mode == 4;
    active = mode != 5;
    g_qin = mode == 6 ? 0 : 3;
    g_qout = removed = checks = 0;
    nvnMemoryPoolFinalize(&p);
    int eligible = TEST_ANDROID && SOFT && storage && bytes && flags == NVN_MEMORY_POOL_FLAGS_PHYSICAL;
    assert(checks == eligible);
    assert(g_qout == (eligible && mode == 0 ? 3 : 0));
    assert(!p.magic && removed && !pool_locked && !waiting);
}
int main(void) {
    unsigned phys = NVN_MEMORY_POOL_FLAGS_PHYSICAL, virt = NVN_MEMORY_POOL_FLAGS_VIRTUAL;
    for (int i = 0; i <= 6; i++) run(phys, 1, 4096, i);
    run(phys, 0, 4096, 0);
    run(phys, 1, 0, 0);
    run(virt, 1, 4096, 0);
    run(phys|virt, 1, 4096, 0);
    run(0, 1, 4096, 0);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as td:
    test, exe = Path(td) / "life.c", Path(td) / "life"
    test.write_text(source, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for compiler, runner in runners:
        for android, soft in [(1, 1), (1, 0), (0, 1)]:
            subprocess.run([compiler, "-std=gnu11", "-O2", "-Wall", "-Werror",
                            f"-DTEST_ANDROID={android}", f"-DSOFT={soft}", test,
                            *(["-static"] if runner else []), "-o", exe], check=True)
            subprocess.run([*runner, exe], check=True, timeout=15)
        print(f"PASS: {compiler} physical teardown before alias removal, worker guards and optional backend")
