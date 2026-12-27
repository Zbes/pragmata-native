#pragma once
// Included after the NVN sparse page table. Only the replay thread materializes
// the raw-address table. Use its physical BDA snapshot, never dereference a
// virtual reservation, never hold the pool lock while calling the Vulkan backend.
int prg_sparse_table(uint64_t *lo, uint64_t *hi, uint64_t *bda, int k, int cap, int *limited) {
    typedef struct { uint64_t lo, hi, dev; } span;
    static span add[8192];
    int count = 0, seg = -1;
    *limited = 0;
    if (k <= 0 || k > cap) return k;
    pthread_mutex_lock(&g_vp_mu);
    for (int index = 0; index < g_nvp; index++) {
        const struct vpool *v = g_vp[index];
        uint64_t base = (uint64_t)(uintptr_t)v->base;
        uint64_t end = v->size < v->len ? v->size : v->len;
        if (!base || end > UINT64_MAX - base) continue;
        // Reserved virtual intervals are distinct from native pools. Never
        // shadow a real segment, even if a reservation was made out of window.
        int l = 0, r = k;
        while (l < r) { int i = l + (r-l)/2; if (hi[i] <= base) l = i+1; else r = i; }
        if (l < k && lo[l] < base + end) continue;
        for (uint64_t off = 0; off < end;) {
            const vpte *leaf = v->pt[off >> 21];
            if (!leaf) { off = (off | 0x1fffffull) + 1; continue; }
            const vpte *entry = leaf + ((off >> 12) & (VPT_LEAF-1));
            uint64_t len = vpt_bytes(entry);
            if (len > end - off) len = end - off;
            uint64_t va = base + off, pa = (uint64_t)(uintptr_t)entry->phys;
            off += len;
            if (!pa || len > UINT64_MAX - pa) continue;
            // A contiguous 64 KiB VPT group can cross physical VkBuffers.
            while (len) {
                if (seg < 0 || pa < lo[seg] || pa >= hi[seg]) {
                    int a = 0, b = k;
                    while (a < b) { int i = a + (b-a)/2; if (hi[i] <= pa) a = i+1; else b = i; }
                    if (a == k) break;
                    if (lo[a] > pa) {
                        uint64_t gap = lo[a] - pa;
                        if (gap >= len) break;
                        va += gap; pa += gap; len -= gap;
                    }
                    seg = a;
                }
                uint64_t n = hi[seg] - pa;
                if (n > len) n = len;
                uint64_t delta = pa - lo[seg];
                if (!n || !bda[seg] || delta > UINT64_MAX - bda[seg] ||
                    n > UINT64_MAX - (bda[seg] + delta)) break;
                uint64_t dev = bda[seg] + delta;
                span *last = count ? &add[count-1] : NULL;
                if (last && va == last->hi && last->dev + (last->hi-last->lo) == dev &&
                    last->dev >= bda[seg] && last->lo >= base)
                    last->hi += n;
                else {
                    if (count == cap-k || count == (int)(sizeof add / sizeof *add)) {
                        *limited = 1;
                        goto done;
                    }
                    add[count++] = (span){va, va+n, dev};
                }
                va += n; pa += n; len -= n;
            }
        }
    }
done:
    pthread_mutex_unlock(&g_vp_mu);
    // Reverse merge in place. The native segments always keep their slots.
    int total = k + count, pos = total;
    while (count) {
        --pos;
        if (k && lo[k-1] > add[count-1].lo) {
            --k; lo[pos] = lo[k]; hi[pos] = hi[k]; bda[pos] = bda[k];
        } else {
            span item = add[--count];
            lo[pos] = item.lo; hi[pos] = item.hi; bda[pos] = item.dev;
        }
    }
    return total;
}
