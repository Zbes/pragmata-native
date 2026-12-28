#pragma once
// GPU bitmap indexes must refer to the exact table used while recording,
// including software aliases. A newer table may have different slot numbers.
// All refcounts are under g_tmu. Never call the NVN mapper from this lock.
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    uint64_t version;
    unsigned refs, count;
    struct { uint64_t lo, hi; } ranges[];
} prg_write_map;

static void prg_drop_map(prg_write_map *m) {
    if (m && !--m->refs) free(m);
}

static prg_write_map *prg_keep_map(prg_write_map **recent, const void *data, uint64_t version) {
    if (!data || !version) return NULL;
    if (*recent && (*recent)->version == version) {
        ++(*recent)->refs;
        return *recent;
    }
    const unsigned char *entries = data;
    unsigned n = 0;
    uint64_t previous = 0;
    for (unsigned i = 1; i < DMSH_GMEM_MAP_ENTRIES; ++i) {
        uint64_t range[2];
        memcpy(range, entries + i * DMSH_GMEM_MAP_ENTRY, sizeof range);
        if (range[0] == UINT64_MAX) break;
        if (range[0] >= range[1] || range[0] < previous) return NULL;
        previous = range[1];
        ++n;
    }
    prg_write_map *copy = malloc(sizeof *copy + n * sizeof copy->ranges[0]);
    if (!copy) return NULL;
    copy->refs = 2; // one for the cache, one for this write log
    copy->version = version;
    copy->count = n;
    for (unsigned i = 0; i < n; ++i)
        memcpy(&copy->ranges[i], entries + (i + 1) * DMSH_GMEM_MAP_ENTRY, 2 * sizeof(uint64_t));
    prg_drop_map(*recent);
    *recent = copy;
    return copy;
}

static int prg_map_entry(const prg_write_map *m, int k, uint64_t *a, uint64_t *b) {
    if (!m || k <= 0 || (unsigned)k > m->count) return 0;
    *a = m->ranges[k-1].lo;
    *b = m->ranges[k-1].hi;
    return 1;
}
