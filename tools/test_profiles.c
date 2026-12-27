// Host verification of the same header-only helpers used by prg_render_scale.c.
// gcc -std=c11 -I runtime tools/test_profiles.c -lm && ./a.out
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "dm/gfx/nvn/dlss_scale.h"

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "profile check failed at %d: %s\n", __LINE__, #expr); \
    exit(1); \
} } while (0)

typedef prg_dlss_size_entry pair_t[2];

static void init_table(pair_t p, uint32_t w, uint32_t h) {
    for (int i = 0; i < 2; ++i) {
        // Different sentinels in the two records catch writes into padding.
        memset(&p[i], 0x65 + i, sizeof p[i]);
        p[i].valid = 1;
        p[i].method = 0;
        for (int j = 0; j < 3; ++j) {
            p[i].size[j][0] = w;
            p[i].size[j][1] = h;
        }
    }
}

static void rejected(pair_t p, uint32_t ow, uint32_t oh, uint32_t height) {
    pair_t before;
    memcpy(before, p, sizeof before);
    CHECK(!prg_hd_source_entries(p, ow, oh, height));
    CHECK(!memcmp(before, p, sizeof before));
}

static void profile(const char *value, uint32_t w, uint32_t h) {
    const char *modes[] = {"1", "2", "3", "4"};
    for (int i = 0; i < 4; ++i) {
        CHECK(prg_hd_source_height("1", value, modes[i], "100", "0", "0") == h);
        CHECK(prg_hd_source_height("1", value, modes[i], NULL, NULL, NULL) == h);
    }
    CHECK(w * 9u == h * 16u && w % 16u == 0 && h % 2u == 0);
    pair_t p, expected;
    init_table(p, 640, 360);
    init_table(expected, w, h);
    CHECK(prg_hd_source_entries(p, 1280, 720, h));
    CHECK(!memcmp(p, expected, sizeof p));
    if (h != 360u) rejected(p, 1280, 720, h);  // never scale a table twice

    for (int i = 0; i < 2; ++i) {
        init_table(p, 640, 360);
        p[i].valid = 0;
        rejected(p, 1280, 720, h);
        p[i].valid = 2;
        rejected(p, 1280, 720, h);
        p[i].valid = 1;
        p[i].method = 1;
        rejected(p, 1280, 720, h);
        for (int j = 0; j < 3; ++j) {
            for (int k = 0; k < 2; ++k) {
                init_table(p, 640, 360);
                p[i].size[j][k] += 1;
                rejected(p, 1280, 720, h);
            }
        }
    }

    // A perfectly formed table for any other output is still not ours.
    init_table(p, 768, 432);
    rejected(p, 1536, 864, h);
    init_table(p, 960, 540);
    rejected(p, 1920, 1080, h);
    init_table(p, 640, 360);
    rejected(p, 1281, 720, h);
    rejected(p, 1280, 721, h);
    CHECK(!prg_hd_source_entries(NULL, 1280, 720, h));
    // Fixed profiles must not grant the FSR4 path new image-size permissions.
    CHECK(dlss_scale_fsr4_input_valid(w, h, 1280, 720, 100, NULL) == (h == 360u));
}

int main(void) {
    profile("360", 640, 360);
    profile("540", 960, 540);
    profile("720", 1280, 720);
    const char *bad[] = {NULL, "", "0", "558", "560", "0540", "540 ", "720p", "720.0", "864", "-1", "1080"};
    for (size_t i = 0; i < sizeof bad / sizeof bad[0]; ++i)
        CHECK(!prg_hd_source_height("1", bad[i], "3", "100", "0", "0"));
    CHECK(!prg_hd_source_height(NULL, "540", "3", "100", "0", "0"));
    CHECK(!prg_hd_source_height("0", "540", "3", "100", "0", "0"));
    CHECK(!prg_hd_source_height("01", "540", "3", "100", "0", "0"));
    CHECK(!prg_hd_source_height("1", "540", NULL, "100", "0", "0"));
    CHECK(!prg_hd_source_height("1", "540", "5", "100", "0", "0"));
    CHECK(!prg_hd_source_height("1", "540", "3", "83", "0", "0"));
    CHECK(!prg_hd_source_height("1", "540", "3", "92", "0", "0"));
    CHECK(!prg_hd_source_height("1", "540", "3", "100", "1", "0"));
    CHECK(!prg_hd_source_height("1", "540", "3", "100", "3", "0"));
    CHECK(!prg_hd_source_height("1", "540", "3", "100", "0", "5"));
    pair_t p;
    init_table(p, 640, 360);
    rejected(p, 1280, 720, 0);
    rejected(p, 1280, 720, 360 + 1);
    rejected(p, 1280, 720, 560);
    rejected(p, 1280, 720, 864);
    rejected(p, 1280, 720, UINT32_MAX);
    puts("PRAGMATA 1080p profiles: source geometry, guards and table integrity passed");
    return 0;
}
