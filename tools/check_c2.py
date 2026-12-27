#!/usr/bin/env python3
"""Run after preparing the lab. Compare the actual driver fill against the pinned original."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile


RUNTIME = Path(sys.argv[1] if len(sys.argv) > 1 else 'runtime').resolve()
VK = RUNTIME / 'dm/gfx/vk_android'
# The original driver fill is from KintsugiVK/pragmata-android-lab
# 9cdb99244787d919b218b8ffdb1dc5939e2636f7, dm/gfx/vk_android/vka_bind.c.
# Include the complete production binding walker, then the old entry under a
# private name. Keep the real ABI headers and the unchanged c0 implementation.
TEST = r'''
/*
MIT License

Copyright (c) 2026 seedds
Copyright (c) 2026 Swap2-Native contributors
Copyright (c) 2026 EddizEge (file-backed memory pools, from Anka Native)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
*/
#include <assert.h>
#include "vka_bind.c"
#define vka_drv_fill original_drv_fill
void vka_drv_fill(const vka_bstate *s, int st, int bank, int pool, uint8_t *d) {
    if (bank == DMSH_PUSH_BANK) { memcpy(d, s->push[st == 5], DMSH_PUSH_BYTES); return; }
    memset(d, 0, DMSH_DRV_SIZE);
    if (bank == 0) {
        int base = c0_ssbo_base(st);
        if (base >= 0) for (int r = 0; r < DMSH_C0_SSBO_SLOTS; r++) {
            uint64_t a = s->ssbo[st][r].addr; uint32_t n = (uint32_t)s->ssbo[st][r].size;
            memcpy(d + base + DMSH_C0_ROW * r, &a, 8); memcpy(d + base + DMSH_C0_ROW * r + 8, &n, 4);
        }
        if (st != 5) { const float max_point = 2047.0f; memcpy(d + DMSH_C0_POINT_SIZE, &max_point, 4); memcpy(d + DMSH_C0_BASE_INSTANCE, &s->base_instance, 4); }
        if (st == 1) c0_sample_rows(d, s->samples);
        if (st == 5) {
            memcpy(d + DMSH_C0_DISPATCH, s->dispatch, 12);
            // NVN2's compute driver segment keeps the counts at c0 + 4 too (x, y, z), below the per-shader layout the translator remaps from 0x10 (InstEmitAmpere.AMapC0):
            // a shader that indexes by them reads 0 otherwise and every workgroup of a column writes the same entry (upstream nxnative 0a759de7: nvn_mtl.m encode_args_; Fire Emblem Fortune's Weave's light culling)
            if (s->nvn2) memcpy(d + DMSH_C0_DISPATCH_NVN2, s->dispatch, 12);
            for (int r = 0; r < DMSH_C0_CS_UBO_SLOTS; r++) {
                uint64_t a = s->ubo[5][r].addr; uint32_t n = (uint32_t)s->ubo[5][r].size;
                memcpy(d + DMSH_C0_CS_UBO + DMSH_C0_ROW * r, &a, 8); memcpy(d + DMSH_C0_CS_UBO + DMSH_C0_ROW * r + 8, &n, 4);
            }
        }
    } else if (bank == 2) {
        // A shader that reads the pools indexes them with the IDs it reads, which are the bound pool's own: its c2 holds the handles as the game bound them, without the bases
        int tb = pool ? s->tex_base : 0, sb = pool ? s->samp_base : 0;
#define C2_LOCAL(h) ((uint32_t)((((h) & 0xfffff) ? ((h) & 0xfffff) - (uint64_t)tb : 0) | ((((h) >> 20) & 0xfff) ? ((((h) >> 20) & 0xfff) - (uint64_t)sb) << 20 : 0)))
        const uint64_t *tx = s->tex[st], *im = s->img[st];
        for (int r = 0; r < DMSH_C2_IMG_SLOTS; r++) { uint32_t ih = (uint32_t)im[r]; memcpy(d + DMSH_C2_IMG + DMSH_C2_ROW * r, &ih, 4); }
        for (int r = 0; r < DMSH_C2_TEX_SLOTS; r++) {   // a combined slot past 31 is written when it is bound and the image slot it shares is not
            if (r >= 32 && (!tx[r] || (r - 32 < DMSH_C2_IMG_SLOTS && im[r - 32]))) continue;
            uint32_t v = C2_LOCAL(tx[r]); memcpy(d + DMSH_C2_TEX + DMSH_C2_ROW * r, &v, 4);
        }
        for (int r = 0; r < DMSH_C2_SEP_SLOTS; r++) { uint64_t h = tx[DMSH_SEPTEX_SLOT0 + r]; uint32_t v = C2_LOCAL(h); memcpy(d + DMSH_C2_SEPTEX + DMSH_C2_ROW * r, &v, 4); }
        for (int r = 0; r < DMSH_C2_SEP_SLOTS; r++) { uint64_t h = s->samp[st][r]; uint32_t v = C2_LOCAL(h); memcpy(d + DMSH_C2_SAMP + DMSH_C2_ROW * r, &v, 4); }
#undef C2_LOCAL
    }
}
#undef vka_drv_fill

static uint32_t state = 0x73f2145bu;
static uint32_t next_u32(void) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    return state;
}

static uint64_t handle(void) {
    switch (next_u32() % 10) {
    case 0: case 1: return 0;
    case 2: return UINT64_MAX;
    case 3: return UINT64_C(1) << 32;
    case 4: return next_u32() & 0xfffffu;
    case 5: return next_u32() & 0xfff00000u;
    case 6: return 1;
    default: {
        uint64_t top = next_u32();
        return (top << 32) | next_u32();
    }
    }
}

static void compare(const vka_bstate *s, int st, int pool, int bank, unsigned trial) {
    size_t bytes = vka_drv_size(bank);
    assert(bytes == (bank == DMSH_PUSH_BANK ? DMSH_PUSH_BYTES : DMSH_DRV_SIZE));
    enum { CAP = DMSH_DRV_SIZE > DMSH_PUSH_BYTES ? DMSH_DRV_SIZE : DMSH_PUSH_BYTES };
    uint8_t old[CAP + 64], got[CAP + 64];
    const unsigned off = 16 + ((trial / VKA_NSTAGE) & 15);
    // Match the caller's exact span, including unaligned starts and poison
    // bytes. Different initial contents prove both paths initialize every byte.
    memset(old, 0x6d, sizeof old);
    memset(got, 0x6d, sizeof got);
    memset(old + off, 0x42, bytes);
    memset(got + off, 0x99, bytes);
    original_drv_fill(s, st, bank, pool, old + off);
    vka_drv_fill(s, st, bank, pool, got + off);
    for (size_t i = 0; i < sizeof got; ++i) {
        if (i < off || i >= off + bytes) assert(got[i] == 0x6d);
        if (got[i] != old[i]) {
            fprintf(stderr, "Mismatch trial=%u st=%d pool=%d bank=%d byte=%zu\n", trial, st, pool, bank, i);
            assert(0);
        }
    }
}

int main(void) {
    static vka_bstate s;
    for (unsigned trial = 0; trial < 32768; ++trial) {
        int st = trial % VKA_NSTAGE;
        int pool = (trial / VKA_NSTAGE) & 1;
        const unsigned kind = (trial / (2 * VKA_NSTAGE)) & 7;
        s.tex_base = kind & 1 ? (int)(next_u32() & 0xfffffu) : 0;
        s.samp_base = kind & 2 ? (int)(next_u32() & 0xfffu) : 0;
        if (kind == 7) { s.tex_base = -7; s.samp_base = -1; }
        for (int i = 0; i < VKA_NTEX; ++i) s.tex[st][i] = kind == 4 ? 0 : handle();
        for (int i = 0; i < DMSH_C2_SEP_SLOTS; ++i) s.samp[st][i] = kind == 4 ? 0 : handle();
        for (int i = 0; i < DMSH_C2_IMG_SLOTS; ++i) {
            s.img[st][i] = kind == 4 ? 0 : handle();
            if (kind == 5) {
                s.img[st][i] = (i & 1) ? UINT64_C(0x100000000) : 0;
                s.tex[st][i + 32] = UINT32_MAX;
            }
        }
        compare(&s, st, pool, 2, trial);
        if (trial < 1024) {
            memset(s.push[st == 5], trial & 255, DMSH_PUSH_BYTES);
            s.samples = 1u << (trial % 5);
            s.base_instance = next_u32();
            s.dispatch[0] = next_u32();
            s.nvn2 = pool;
            compare(&s, st, pool, DMSH_PUSH_BANK, trial);
            compare(&s, st, pool, 0, trial);
            compare(&s, st, pool, 17, trial);
        }
    }
    puts("PASS: 32768 byte-exact c2 cases, 3072 other banks, all stages and caller span guards");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as work:
    base = Path(work)
    src = base / 'driver.c'
    src.write_text(TEST)
    flags = ['-std=gnu11', '-O2', '-I', str(VK), str(src)]
    subprocess.run(['cc', *flags, '-no-pie', '-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-o', str(base / 'native')], check=True)
    subprocess.run([base / 'native'], check=True)
    if which('aarch64-linux-gnu-gcc') and which('qemu-aarch64'):
        subprocess.run(['aarch64-linux-gnu-gcc', *flags, '-static', '-fsigned-char',
                        '-o', str(base / 'arm64')], check=True)
        subprocess.run(['qemu-aarch64', base / 'arm64'], check=True)
    else:
        print('AArch64 replay not run (install gcc-aarch64-linux-gnu and qemu-user)')
