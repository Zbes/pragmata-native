"""Exercise the patched Android GMEM table, sparse binding and cache on host/ARM64."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

gfx = (Path(sys.argv[1]) / "dm/gfx").resolve()
vk = gfx / "vk_android"
nvn = (gfx / "nvn/hle_nvn.c").read_text(encoding="utf8")
draw = (vk / "vka_draw.c").read_text(encoding="utf8")
mem = (vk / "vka_mem.c").read_text(encoding="utf8")
hdr = (vk / "vka.h").read_text(encoding="utf8")


def block(text, start, end="\n}"):
    i = text.index(start)
    return text[i:text.index(end, i) + len(end)] + "\n"


assert '#include "../vk_android/prg_sparse_gmem.h"' in nvn
assert "VBC.mg == mg && prg_vb_epoch == vp" in draw and "prg_vb_epoch = vp;" in draw
assert "prg_gpu_range(ind, 12, b, o)" in (vk / "vka_exec.c").read_text(encoding="utf8")

tex = (vk / "vka_tex.c").read_text(encoding="utf8")
assert draw.index("if (!gmem_map(&recorded))") < draw.index("gmem_log(bi, snapshot)")
assert "if (snapshot) *bi = recorded" in draw
assert "prg_map_entry(c->recorded" in tex and "prg_drop_map(prg_log_map[i]);" in tex
test = r"""
#include <assert.h>
#include <pthread.h>
#include <stdint.h>
#include <stdatomic.h>
#include <string.h>
typedef struct pool pool_t;
"""
test += block(nvn, "enum { VPT_LEAF =", "static _Atomic uint64_t g_vp_gen;")
test += block(nvn, "static const vpte *vpt_get(", "\n")
test += block(nvn, "static struct vpool *vpool_at(")
test += block(nvn, "uint64_t nvn_sparse_gen(void) {", "\n")
test += block(nvn, "uint64_t nvn_sparse_run(uint64_t a, uint64_t n, uint64_t *physical) {")
test += block(mem, "static _Atomic int prg_soft_active;", "memory_order_acquire); }")
test += r"""
#include "prg_sparse_gmem.h"
typedef uint64_t VkBuffer, VkDeviceSize;
typedef struct { VkBuffer buf; uint64_t off, size; } VkDescriptorBufferInfo;
typedef struct { VkBuffer buf; uint64_t off; uint8_t *ptr; } vka_span;
static struct { int prg_qcom_safe, sb_align; } V;
static struct { int valid; uint64_t gen; vka_span s; } g_gm;
static int g_drv_memo = 1, builds, placements;
enum { DMSH_GMEM_MAP_ENTRIES = 16, DMSH_GMEM_MAP_ENTRY = 32 };
static uint64_t table[DMSH_GMEM_MAP_ENTRIES + 1][4];
#define VLOG(...) ((void)0)
#define VRED_ONCE(...) assert(0)
#define vka_mem_direct_info(...) 0
#define vka_mem_sink() 0xdead
#define vka_mem_gen() 9
#define vka_gmem_hints(...) ((void)0)
static int vka_scratch(size_t n, int align, vka_span *s) {
    assert(n <= sizeof table);
    *s = (vka_span){++builds, 0, (uint8_t *)table};
    return 1;
}
static int vka_mem_chunks(uint64_t *l, uint64_t *h, uint64_t *b, int cap) {
    assert(cap >= 1);
    l[0] = 0x100000; h[0] = 0x110000; b[0] = 0x500000;
    return 1;
}
static uint64_t vka_addr_run(uint64_t addr, uint64_t len, VkBuffer *b, VkDeviceSize *o) {
    if (addr < 0x100000 || addr >= 0x110000) return 0;
    *b = 7; *o = addr - 0x100000;
    return len < 0x110000 - addr ? len : 0x110000 - addr;
}
static int vka_addr(uint64_t a, uint64_t n, VkBuffer *b, VkDeviceSize *o, void *unused) {
    return n && vka_addr_run(a, n, b, o) == n;
}
static void mtl_pool_need(const void *p, uint64_t n, const char *reason) {
    assert((uintptr_t)p >= 0x100000 && (uintptr_t)p + n <= 0x110000);
    ++placements;
}
"""
test += block(mem, "uint64_t vka_gpu_addr_run(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {")
test += block(mem, "int vka_gpu_addr(uint64_t addr, uint64_t len, VkBuffer *buf, VkDeviceSize *off) {")
test += block(hdr, "static inline int prg_gpu_range(")
test += block(hdr, "static inline uint64_t prg_gpu_run(")
test += block(draw, "static uint64_t prg_vp_epoch(void) {")
test += r"""
#include "prg_write_map.h"
#define PTR(x) ((uint8_t *)(uintptr_t)(x))
#define SPAN(i, l, h, d) assert(lo[i] == (l) && hi[i] == (h) && bda[i] == (d))
int main(void) {
    vpte pages[VPT_LEAF] = {0};
    vpte *pt[] = {pages, NULL, pages};
    struct vpool mid = {.base=PTR(0x200000), .size=0x6000, .len=0x5800, .pt=pt};
    struct vpool left = mid, right = mid;
    left.base = PTR(0x80000); left.size = 0x1000;
    right.base = PTR(0x400000); right.size = 0x2000;
    struct vpool *pools[] = {&left, &mid, &right};
    g_vp = pools; g_nvp = g_cvp = 3;
    pages[0].phys = PTR(0x101000); pages[1].phys = PTR(0x102000);
    pages[3].phys = PTR(0x103000); pages[4].phys = PTR(0x10f000);
    pages[5].phys = PTR(0x100000);
    uint64_t lo[16] = {0x100000,0x300000}, hi[16] = {0x110000,0x301000};
    uint64_t bda[16] = {0x500000,0x700000};
    int limited = 1;
    assert(prg_sparse_table(lo, hi, bda, 2, 8, &limited) == 8 && !limited);
    SPAN(0,0x80000,0x81000,0x501000);
    SPAN(1,0x100000,0x110000,0x500000);
    SPAN(2,0x200000,0x202000,0x501000);
    SPAN(3,0x203000,0x204000,0x503000);
    SPAN(4,0x204000,0x205000,0x50f000);
    SPAN(5,0x205000,0x205800,0x500000);
    SPAN(6,0x300000,0x301000,0x700000);
    SPAN(7,0x400000,0x402000,0x501000);

    // Exercise the real replay memo and GPU helpers. Virtual addresses are fake.
    g_vp = pools+1; g_nvp = 1;
    VkBuffer buf; VkDeviceSize off;
    VkDescriptorBufferInfo bi;
    atomic_store(&g_vp_gen, 5);
    for (int mode = 0; mode < 3; mode++) {
        V.prg_qcom_safe = mode & 1; atomic_store(&prg_soft_active, mode >> 1);
        assert(!prg_vp_epoch() && gmem_map(&bi) && builds == 1 && table[2][0] == UINT64_MAX);
        assert(!prg_gpu_run(0x200004, 4, &buf, &off));
        assert(!prg_gpu_range(0x200004, 4, &buf, &off) && !placements);
        assert(prg_gpu_range(0x100004, 4, &buf, &off) && off == 4);
    }
    V.prg_qcom_safe = 1;
    assert(prg_vp_epoch() == 5 && gmem_map(&bi) && builds == 2 && table[0][3] == 0xdead);
    assert(table[2][0] == 0x200000 && table[2][2] + 0x200000 == 0x501000);
    prg_write_map *cache = NULL;
    prg_write_map *prev = prg_keep_map(&cache, table, prg_map_serial);
    assert(prev && prev->count == 5 && prev->refs == 2);
    uint64_t ra, rb;
    assert(prg_map_entry(prev, 2, &ra, &rb) && ra == 0x200000 && rb == 0x202000);
    assert(!prg_map_entry(prev, 0, &ra, &rb) && !prg_map_entry(prev, 6, &ra, &rb));
    assert(prg_keep_map(&cache, table, prg_map_serial) == prev && prev->refs == 3);
    prg_drop_map(prev);
    assert(prg_gpu_run(0x200004, 0x3000, &buf, &off) == 0x1ffc && off == 0x1004 && buf == 7);
    assert(!prg_gpu_range(0x201ff0, 32, &buf, &off));
    assert(!prg_gpu_range(UINT64_MAX-1, 4, &buf, &off));
    assert(prg_gpu_range(0x200004, 4, &buf, &off) && off == 0x1004 && placements);
    assert(gmem_map(&bi) && builds == 2);
    pages[0].phys = PTR(0x100000); atomic_fetch_add(&g_vp_gen, 1);
    assert(gmem_map(&bi) && builds == 3 && table[2][2]+0x200000 == 0x500000);
    assert(prg_gpu_run(0x200000, 0x2000, &buf, &off) == 0x1000);
    atomic_store(&prg_soft_active, 0);
    assert(gmem_map(&bi) && builds == 4 && table[2][0] == UINT64_MAX);
    // Replace the scratch allocation before completing the original log.
    prg_write_map *next = prg_keep_map(&cache, table, prg_map_serial + 1);
    assert(next && next != prev && next->count == 1 && prev->refs == 1);
    assert(!prg_map_entry(next, 2, &ra, &rb));
    assert(prg_map_entry(prev, 2, &ra, &rb) && ra == 0x200000 && rb == 0x202000);
    table[1][1] = table[1][0];
    assert(!prg_keep_map(&cache, table, prg_map_serial + 2));
    assert(!prg_keep_map(&cache, NULL, 1) && cache == next && next->refs == 2);
    prg_drop_map(prev);
    prg_drop_map(next);
    prg_drop_map(cache);
    (void)prg_vb_epoch;

    // A 64 KiB head crosses two buffers, including a gap in physical coverage.
    mid.size = mid.len = 0x10000;
    pages[0].linear16 = 1;
    lo[0]=0x100000; hi[0]=0x104000; bda[0]=0x500000;
    lo[1]=0x106000; hi[1]=0x110000; bda[1]=0x700000;
    lo[3]=hi[3]=bda[3]=42;
    assert(prg_sparse_table(lo, hi, bda, 2, 2, &limited) == 2 && limited);
    assert(prg_sparse_table(lo, hi, bda, 2, 3, &limited) == 3 && limited);
    SPAN(2,0x200000,0x204000,0x500000);
    SPAN(3,42,42,42);
    assert(!pthread_mutex_trylock(&g_vp_mu)); pthread_mutex_unlock(&g_vp_mu);
    assert(prg_sparse_table(lo, hi, bda, 2, 4, &limited) == 4 && !limited);
    SPAN(3,0x206000,0x210000,0x700000);
    lo[1]=0x104000; bda[1]=0x504000;
    assert(prg_sparse_table(lo, hi, bda, 2, 4, &limited) == 4 && !limited);
    SPAN(2,0x200000,0x204000,0x500000);
    SPAN(3,0x204000,0x210000,0x504000);

    mid.base = PTR(0xff000); // a virtual reservation must not shadow real memory
    assert(prg_sparse_table(lo, hi, bda, 2, 8, &limited) == 2 && !limited);
    mid.base = PTR(UINT64_MAX-1);
    assert(prg_sparse_table(lo, hi, bda, 2, 8, &limited) == 2);
    mid.base = PTR(0x400000); mid.size = mid.len = 0x401000;
    hi[0]=0x110000;
    assert(prg_sparse_table(lo, hi, bda, 1, 8, &limited) == 3 && !limited);
    SPAN(1,0x400000,0x410000,0x500000);
    SPAN(2,0x800000,0x801000,0x500000);
    assert(prg_sparse_table(lo, hi, bda, 0, 8, &limited) == 0 && !limited);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as td:
    src, exe = Path(td) / "gmem.c", Path(td) / "gmem"
    src.write_text(test, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-O2", "-Wall", "-Werror", "-pthread",
                        "-I", vk, src, *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True)
        print(f"PASS: {cc} sparse GMEM, invalidation, delayed bitmap and snapshot lifetime")
