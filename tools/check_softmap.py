"""Run the actual Android virtual-pool map/teardown logic with stub physical buffers."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

gfx = (Path(sys.argv[1]) / "dm/gfx").resolve()
mem = (gfx / "vk_android/vka_mem.c").read_text(encoding="utf8")
nvn = (gfx / "nvn/hle_nvn.c").read_text(encoding="utf8")


start = mem.index("void vka_mem_direct_init(void) {")
assert start < mem.index("if (V.prg_qcom_safe && !V.placed && V.fd_alias)",start) < mem.index("if (!V.bda || !V.sparse_buf",start)


def section(src, first, after):
    start = src.index(first)
    return src[start:src.index(after, start)]


# Native submission and OS-specific memory creation are mocked. Use real protected
# reservations so that reading the unbacked address directly would fail the test.
source = r"""
#include <assert.h>
#include <stdatomic.h>
#include <pthread.h>
#include <sys/mman.h>
#include <unistd.h>
#include "vka_vpool.h"

#define PLAT_APPLE 0
#define LOG(...) ((void)0)
#define VLOG(...) ((void)0)
#define VRED(...) ((void)0)
#define VKA_ENV(k, d) enabled
#define die(msg) abort()

static int enabled = 1, hung, native_calls, native_result;
static struct {
    int prg_qcom_safe, sparse_buf, sparse_aliased, placed, fd_alias, bda;
    uint32_t guest_type;
} V = {1, 1, 0, 0, 1, 1, 6};
static int vka_init(void) { return 1; }
static int vka_ok(void) { return 1; }
static int vka_hung(void) { return hung; }
static int placed_on(void) { return 1; }
typedef struct { uintptr_t lo, hi, mem, buf, bda; int cpu_mapped; } seg_t;
static seg_t g_sg[2];
static int g_nsg = 2;
static pthread_rwlock_t g_rw = PTHREAD_RWLOCK_INITIALIZER;
""" + section(mem, "static int sg_find(", "static int sg_reserve(") + \
    section(mem, "static int can_place(", "\n") + "\n" + \
    section(mem, "static _Atomic int prg_soft_active;", "static void vp_vseg_del(") + \
    section(mem, "int mtl_vpool_map(", "    vp_bind_vec bv") + r"""
    ++native_calls;
    return native_result;
}

typedef struct {
    struct vpool *vp;
    uint8_t *mem;
    uint64_t size, generation;
} pool_t;
typedef pool_t NVNmemoryPool;
static pool_t phys, virt;
static int stale, finishes;
static uint64_t fence;
static uint64_t pool_live_mem(const pool_t *o, uintptr_t *ptr, uint64_t *sz) {
    if (ptr) *ptr = (uintptr_t)o->mem;
    if (sz) *sz = o->size;
    return o->generation;
}
static const void *nvn_dirty_span_born(const void *p, size_t n, uint64_t *born) {
    *born = 1;
    return p;
}
static void mtl_worker_drain(void) {
    if (stale == 1) ++phys.generation;
    if (stale == 2) ++virt.generation;
}
static void mtl_finish(void) { ++finishes; }
static void mtl_pool_need(const void *a, uint64_t n, const char *why) {}
static uint64_t mtl_last_fence(void) { return 7; }
static uint64_t mtl_completed_fence(void) { return fence; }
static int mtl_vpool_overwrites(uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e) { return 0; }
static void mtl_vpool_drain(uint64_t a, uint64_t b, uint64_t c, int d) {}
static void mtl_vpool_drop(uint64_t a, uint64_t b) {}
static int mtl_vpool_unmap_defer(uint64_t a, uint64_t b, uint64_t c, uint64_t d, uint64_t e) { return 1; }
""" + section(nvn, "typedef struct { NVNmemoryPool *phys;", "\n") + "\n" + \
    section(nvn, "enum { VPT_LEAF", "__attribute__((weak)) uint64_t mtl_completed_fence(") + \
    section(nvn, "static void vunmap_run(int all);", "#if PLAT_APPLE\n// Mapped runs") + \
    section(nvn, "static const vpte *vpt_get(", "NVN(nvnMemoryPoolMapVirtual,") + \
    section(nvn, "static struct vpool *vpool_at(const void *pool, uint64_t a) {", "int nvn_sparse_pool(") + \
    section(nvn, "uint64_t nvn_sparse_run(uint64_t a, uint64_t n, uint64_t *physical) {", "// Runs of consecutive physical pages") + r"""

static unsigned visits;
static int count_run(const uint8_t *p, uint64_t n, uint64_t arg) {
    ++visits; return 0;
}
static const uint8_t *changed;
static uint64_t edited;
static int nvn_dirty_since(const uint8_t *p, uint64_t n, uint64_t stamp) {
    return edited > stamp && changed >= p && changed < p+n;
}
static int nvn_dirty_span_clean(const void *span, uint64_t born, uint64_t stamp) {
    return edited <= stamp;
}
""" + section(nvn, "static uint64_t g_vp_meta_skip,", "static int run_protect(") + \
    section(nvn, "int nvn_sparse_since_locked(", "void nvn_sparse_meta_stats(") + r"""
enum { page = 4096, bytes = 16 * page };
static int change(pool_t *p, uint64_t po, uint64_t vo, uint64_t n) {
    map_req req = {.phys=p, .poff=po, .voff=vo, .size=n};
    int finished = 0;
    pthread_mutex_lock(&g_vp_mu);
    int ok = vpool_map(&virt, virt.vp, &req, &finished);
    pthread_mutex_unlock(&g_vp_mu);
    return ok;
}
int main(int argc, char **argv) {
    int mode = atoi(argv[1]);
    if (mode == 1) V.prg_qcom_safe = 0;
    if (mode == 2) enabled = 0;
    if (mode == 3) V.bda = 0;
    if (mode == 4) V.guest_type = UINT32_MAX;
    if (mode == 5) V.fd_alias = 0;
    if (mode == 6) V.placed = V.sparse_aliased = 1;
    uint8_t *physical = aligned_alloc(page, bytes);
    uint8_t *reserve = mmap(NULL, bytes, PROT_NONE, MAP_ANONYMOUS | MAP_PRIVATE, -1, 0);
    assert(physical && reserve != MAP_FAILED);
    uint64_t p = (uintptr_t)physical, a = (uintptr_t)reserve;
    memset(physical, 42, bytes);
    g_sg[0] = (seg_t){p, p+bytes/2, 1, 1, 1, 1};
    g_sg[1] = (seg_t){p+bytes/2, p+bytes, 2, 2, 2, 1};
    struct vpool *v = calloc(1,sizeof *v);
    phys = (pool_t){NULL, physical, bytes, 1};
    virt = (pool_t){v, reserve, bytes, 2};
    v->pool = &virt; v->base = reserve; v->size = v->len = bytes;
    v->pt = calloc(1,sizeof *v->pt);
    v->pt_meta = calloc(1,sizeof *v->pt_meta);
    g_vp = &v; g_nvp = 1;
    assert(!prg_vp_soft());
    uint64_t r = 0;
    if (mode) {
        assert(!change(&phys, 0, 0, bytes));
        assert(!prg_vp_soft() && !nvn_sparse_run(a, bytes, &r));
        assert(native_calls == (mode == 6));
        if (mode == 6) {
            native_result = 1;
            assert(change(&phys, 0, 0, bytes) && native_calls == 2);
            assert(!v->prg_soft && nvn_sparse_run(a, bytes, &r) == bytes && r == p);
        }
    } else {
        assert(!prg_soft_covered(a,a+bytes,a,bytes+page,p));
        assert(!prg_soft_covered(a,a+bytes,a,bytes,p+1));
        assert(!prg_soft_covered(a,a+bytes,a,bytes,UINT64_MAX - 4095));
        ++g_sg[1].lo; assert(!change(&phys,0,0,bytes)); --g_sg[1].lo;
        g_sg[1].bda = 0; assert(!change(&phys,0,0,bytes)); g_sg[1].bda = 2;
        hung = 1; assert(!change(&phys,0,0,bytes)); hung = 0;
        for (stale=1; stale<=2; ++stale) assert(!change(&phys,0,0,bytes));
        stale = 0;
        assert(!nvn_sparse_run(a, bytes, &r) && !atomic_load(&g_vp_gen));
        assert(change(&phys,0,0,bytes) && prg_vp_soft() && !native_calls);
        assert(nvn_sparse_run(a+1, bytes, &r) == bytes-1 && r == p+1);
        uint8_t val = 0;
        assert(!nvn_sparse_copy(&virt, &val, a, 1) && val == 42);
        // Updating a backing page does not remap the virtual address.
        uint64_t gen = atomic_load(&g_vp_gen);
        assert(!nvn_sparse_since(&virt, a, bytes, gen, 11));
        changed = physical + 3*page;
        edited = 12;
        assert(nvn_sparse_since(&virt, a, bytes, gen, 11));
        assert(!nvn_sparse_since(&virt, a+2*page, page, gen, 11));
        assert(!nvn_sparse_since(&virt, a+3*page, page, gen, 12));
        assert(atomic_load(&g_vp_gen) == gen);
        // Dropping part of a linear group must invalidate just those pages.
        vpool_drop_phys(physical + 3*page, page);
        assert(atomic_load(&g_vp_gen) == gen+1);
        assert(nvn_sparse_since(&virt, a+3*page, page, gen, 12));
        assert(!nvn_sparse_since(&virt, a+3*page, page, gen+1, 12));
        assert(!nvn_sparse_since(&virt, a+2*page, page, gen, 12));
        assert(nvn_sparse_copy(&virt, &val, a+3*page, 1) == 1 && !val);
        assert(nvn_sparse_run(a, bytes, &r) == 3*page && r == p);
        assert(change(&phys,3*page,3*page,page));
        assert(v->prg_soft && !vpt_walk(&virt, a, bytes, ~0ull, count_run, 0));
        assert(visits == 3); // adjacent ranges from three distinct runs
        assert(change(NULL,0,page,page));
        assert(nvn_sparse_run(a, bytes, &r) == page && r == p);
        assert(nvn_sparse_copy(&virt, &val, a+page, 1) == 1 && !val);
        assert(!finishes && change(&phys,2*page,page,page) && finishes == 1);
        fence = 7;
        pthread_mutex_lock(&g_vp_mu); vunmap_run(0); pthread_mutex_unlock(&g_vp_mu);
        assert(nvn_sparse_run(a+page, bytes, &r) == page && r == p+2*page);
        vpool_drop_phys(physical, bytes);
        assert(!nvn_sparse_run(a, bytes, &r));
    }
    uint64_t g = atomic_load(&g_vp_gen);
    vpool_release(&virt);
    assert(!virt.vp && !g_nvp && atomic_load(&g_vp_gen) > g);
    assert(!nvn_sparse_run(a, bytes, &r));
    free(g_vun);
    free(physical);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as td:
    test, exe = Path(td) / "softmap.c", Path(td) / "softmap"
    test.write_text(source, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for compiler, runner in runners:
        subprocess.run([compiler, "-std=gnu11", "-O2", "-pthread", "-I", gfx / "vk_android",
                        test, *(["-static"] if runner else []), "-o", exe], check=True)
        for mode in range(7):
            subprocess.run([*runner, exe, str(mode)], check=True)
        print(f"PASS: {compiler} Qualcomm software maps, physical coverage, overwrite fences, drop and native failure isolation")
