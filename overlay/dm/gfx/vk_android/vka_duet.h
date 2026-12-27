// Identity of the 3D picture and its motion snapshot. Only replay mutates
// duet_map. Present receives an immutable ticket and pins the snapshot by ID.
#pragma once
#include <stdint.h>

// Distinct from the FSR4 graph IDs, including across a reconstruction change.
enum { DUET_GSR2 = 0x47535232u };
typedef struct { uint32_t graph, rw, rh, ow, oh; } duet_size;
static inline int duet_same_size(duet_size a, duet_size b) {
    return a.graph == b.graph && a.rw == b.rw && a.rh == b.rh && a.ow == b.ow && a.oh == b.oh;
}
typedef struct { uint64_t frame, seq, mv, serial; unsigned pipe; duet_size size; } vka_duet;
typedef struct { vka_duet next; uint64_t frame, seq, last_frame, last_seq, last_mv; int ambiguous; duet_size last_size; } duet_map;

static inline void duet_prepare(duet_map *d, uint64_t frame, uint64_t seq, uint64_t prior, duet_size size) {
    int ambiguous = d->next.pipe != 0;
    if (size.graph == DUET_GSR2) {
        // GSR2 is synchronous. Its motion arrives after this call, for this
        // very frame. Never borrow an older snapshot when capture fails.
        d->next = (vka_duet){frame, seq, 0, 0, 1, size};
    } else {
        // Pipelined reconstruction shows the preceding frame.
        uint64_t mv = prior && frame && d->last_frame == frame - 1 &&
                      d->last_seq == prior && prior + 1 == seq &&
                      duet_same_size(d->last_size, size) ? d->last_mv : 0;
        d->next = (vka_duet){frame ? frame - 1 : 0, prior, mv, 0, 1, size};
    }
    d->frame = frame;
    d->seq = seq;
    d->last_mv = 0;
    d->ambiguous = ambiguous;
}
static inline void duet_capture(duet_map *d, uint64_t frame, uint64_t mv) {
    if (!d->next.pipe || frame != d->frame || !mv) return;
    if (d->last_mv) d->ambiguous = 1;
    if (d->next.size.graph == DUET_GSR2) d->next.mv = mv;
    d->last_mv = mv;
    d->last_frame = frame;
    d->last_seq = d->seq;
    d->last_size = d->next.size;
}
static inline void duet_window(duet_map *d, uint64_t serial, uint64_t frame) {
    if (!d->next.pipe || d->frame != frame || !serial) return;
    if (d->next.serial && d->next.serial != serial) d->ambiguous = 1;
    d->next.serial = serial;
}
static inline vka_duet duet_take(duet_map *d, uint64_t serial) {
    vka_duet t = d->next;
    if (!serial || t.serial != serial || d->ambiguous) t.mv = 0;
    if (d->ambiguous || !t.pipe) d->last_mv = 0;
    d->next = (vka_duet){0};
    d->ambiguous = 0;
    return t;
}

// Commit continuity only after a successful submission. Dropped frames,
// resolution changes, resets and switches of reconstruction invalidate it.
static inline int duet_contiguous(vka_duet a, uint64_t before, vka_duet c, uint64_t now) {
    if (!a.pipe && !c.pipe) return 1;
    return a.pipe && c.pipe && a.mv && c.mv && a.seq && c.seq &&
           duet_same_size(a.size, c.size) && before && now == before + 1 &&
           c.frame == a.frame + 1 && c.seq == a.seq + 1;
}

// The fixed-size GPU reconstruction may be composited into a larger game
// canvas. The interpolator reads the full canvas at the reconstruction size.
static inline int duet_downsample(duet_size size, int cw, int ch) {
    return size.graph == DUET_GSR2 && size.ow && size.oh && cw > 0 && ch > 0 &&
           (uint32_t)cw > size.ow && (uint32_t)ch > size.oh &&
           (uint64_t)cw * size.oh == (uint64_t)ch * size.ow;
}

// The PRAGMATA Android host keeps its 720p canvas even at a 1080p present.
// Accept only full-frame geometry actually observed with the 0.30 renderer.
static inline int prg_duet_geometry(int iw,int ih,int ow,int oh) {
    return ow==1280 && oh==720 && ((iw==640 && ih==360) ||
           (iw==960 && ih==540) || (iw==1280 && ih==720));
}
