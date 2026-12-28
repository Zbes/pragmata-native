// The first missing pass-end marker on 0.38 followed this vertex/fragment
// pair. Keep the regular dynamic path available if the driver cannot build
// the compatible pass, framebuffer or pipeline. No draw is discarded here.
#ifndef PRG_QDEPTH_H
#define PRG_QDEPTH_H
#include <stdint.h>

enum { PRG_DYNAMIC = 0, PRG_CLASSIC = 1, PRG_LATE = 2 };

static inline int prg_depth_pair(uint64_t vs, uint64_t fs) {
    return vs == UINT64_C(0x518a96a76b22d1fe) && fs == UINT64_C(0xb56b768f0f3035d5);
}
static inline int prg_depth_match(int stock, uint64_t vs, uint64_t fs, int extra,
                                  unsigned colors, unsigned depth, unsigned samples,
                                  unsigned width, unsigned height) {
    return stock && !extra && prg_depth_pair(vs, fs) && colors == 0 &&
           depth == VK_FORMAT_D24_UNORM_S8_UINT && samples == 1 &&
           width == height && (width == 384 || width == 512 || width == 768 || width == 1024);
}
static inline int prg_depth_plan(int matched, int force_classic, int alternate,
                                  int imageless, int gpl, int cut) {
    if (!matched || force_classic || gpl || cut) return PRG_DYNAMIC;
    return alternate || !imageless ? PRG_LATE : PRG_CLASSIC;
}
#endif
