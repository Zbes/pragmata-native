// Included by vka_shader.c after runs_one_lane. Only the system driver's
// opt-in safe path. The failing compile is synchronous, before any dispatch.
#ifndef PRG_QSHADER_H
#define PRG_QSHADER_H

static int prg_q_target(const vka_shader *s) {
    return V.prg_qcom_safe && s->key == UINT64_C(0xe0130b0c599353e7) &&
           s->e && s->e->key == s->key && s->e->stage == DMSH_VK_STAGE_CS &&
           s->e->shared == 1136;
}


// Two large compute programs failed pipeline creation on Adreno 830.
// Keep the first shader's full-wave and LDS workarounds strictly separate.
static int prg_q_large(const vka_shader *s) {
    return V.prg_qcom_safe && s->e && s->e->key == s->key && s->e->stage == DMSH_VK_STAGE_CS &&
           (s->key == UINT64_C(0x9afa34b0c2072bfb) || s->key == UINT64_C(0x6e3e1db38660f8b5));
}

#if defined(__ANDROID__)
#include "prg_qload.h"
static void prg_q_base(uint32_t **words, size_t *bytes);
static void prg_q_simplify(const vka_shader *s, uint32_t **w, size_t *bytes) {
    if (!prg_q_large(s) || !s->lib || !s->lib->h || s->lib->differs || !*w ||
        (*bytes & 3) || V.props.apiVersion < VK_API_VERSION_1_3) return;
    const char *alt = getenv("DM_PRG_QCOM_ALT");
    const int diagnostic = alt && !strcmp(alt, "1");
    pthread_once(&prg_load_once, prg_q_load);
    if (!prg_rewrite) return;
    size_t n = *bytes / 4, count = 0;
    uint32_t *out = NULL;
    char msg[256] = "";
    // Alternate: try retaining structured branches and 32-bit address pairs
    // on a private copy. The same optimizer validates the input and output.
    uint32_t *trial = NULL;
    size_t trial_bytes = *bytes;
    if (diagnostic && n >= 5 && n <= 393216u) {
        trial = malloc(trial_bytes);
        if (!trial) return;
        memcpy(trial, *w, trial_bytes);
        prg_q_base(&trial, &trial_bytes);
    }
    const int r = prg_rewrite(trial ? trial : *w, trial_bytes / 4, 3, 0, &out, &count, msg, sizeof msg);
    free(trial);
    VLOG("PRG QCOM SAFE large key=%016llx status=%d words=%zu->%zu mode=%s %s",
         (unsigned long long)s->key, r, n, count, diagnostic ? "structured" : "standard", msg);
    if (r != 1 || !out || count < 5 || count > n) { free(out); return; }
    free(*w); *w = out; *bytes = count * 4;
}
static int prg_q_rebuild(const vka_shader *s, uint32_t **w, size_t *bytes) {
    if (!prg_q_target(s) || !s->lib || !s->lib->h || s->lib->differs ||
        s->e->local[0] != 256 || s->e->local[1] != 1 || s->e->local[2] != 1 ||
        V.props.apiVersion < VK_API_VERSION_1_3 || !*w || (*bytes & 3)) return 0;
    pthread_once(&prg_load_once,prg_q_load);
    if (!prg_rewrite) return 0;
    int lower = V.subgroup_min == 64 && V.subgroup_max == 64 && s->lib->h->subgroup_size == 64 &&
                (V.subgroup_stages & VK_SHADER_STAGE_COMPUTE_BIT) && (V.subgroup_ops & VK_SUBGROUP_FEATURE_BASIC_BIT) &&
                (V.subgroup_ops & VK_SUBGROUP_FEATURE_ARITHMETIC_BIT) && !(V.subgroup_ops & VK_SUBGROUP_FEATURE_CLUSTERED_BIT);
    const char *mode = getenv("DM_PRG_QCOM_ALT");
    const int alt = mode && !strcmp(mode, "1");
    uint32_t *out = NULL;
    size_t n = *bytes / 4, count = 0;
    char msg[256] = "";
    int r = prg_rewrite(*w, n, lower, alt, &out, &count, msg, sizeof msg);
    VLOG("PRG QCOM SAFE rewrite key=%016llx mode=%s status=%d words=%zu->%zu %s",
         (unsigned long long)s->key, alt ? "scalar" : "ssa", r, n, count, msg);
    // 0.33 alternate inlining duplicated six barriers into thirteen. Keep the
    // guard and retry the original input through the proven standard passes.
    if (alt && r < 0) {
        free(out); out = NULL; count = 0;
        r = prg_rewrite(*w, n, lower, 0, &out, &count, msg, sizeof msg);
        VLOG("PRG QCOM SAFE retry key=%016llx mode=ssa status=%d words=%zu->%zu %s",
             (unsigned long long)s->key, r, n, count, msg);
    }
    if (r != 1 || !out || count < 5) { free(out); return 0; }
    free(*w); *w = out; *bytes = count * 4;
    return 1;
}
#else
static void prg_q_simplify(const vka_shader *s, uint32_t **w, size_t *bytes) {}
static int prg_q_rebuild(const vka_shader *s, uint32_t **w, size_t *bytes) { return 0; }
#endif

// The alternate module produced by the translator exchanges shuffle values
// through LDS. Keep all resource bindings and the 64-lane subgroup contract.
static int prg_q_variant(const vka_shader *s) {
    const int has = s->lib && vka_shlib_module(s->lib, s->e, DMSH_VK_MOD_SHUFFLE_LDS);
    const int lds = has && s->lib->h && !s->lib->differs && s->lib->h->subgroup_size == 64 &&
                    V.subgroup_min == 64 && V.subgroup_max == 64 &&
                    (V.subgroup_stages & VK_SHADER_STAGE_COMPUTE_BIT) &&
                    (V.subgroup_ops & VK_SUBGROUP_FEATURE_BASIC_BIT) &&
                    V.props.limits.maxComputeSharedMemorySize >= DMSH_VK_SHARED_MAX &&
                    (s->e->flags & DMSH_VK_F_SUBGROUP) && !runs_one_lane(s->key, s->e->stage);
    static _Atomic unsigned reports;
    if (atomic_fetch_add_explicit(&reports, 1, memory_order_relaxed) < 4)
        VLOG("PRG QCOM SAFE select key=%016llx variant=%s hasLDS=%d count=%u flags=%#x local=%ux%ux%u shared=%u/%u",
             (unsigned long long)s->key, lds ? "LDS" : "base", has,
             (unsigned)s->e->mod_count, (unsigned)s->e->flags,
             (unsigned)s->e->local[0], (unsigned)s->e->local[1], (unsigned)s->e->local[2],
             (unsigned)s->e->shared, V.props.limits.maxComputeSharedMemorySize);
    return lds ? DMSH_VK_MOD_SHUFFLE_LDS : DMSH_VK_MOD_BASE;
}

// The base module is also made when an LDS variant exists. Only change the
// temporary heap copy, never the installed library. Large keys only use this in Alternate.
static void prg_q_base(uint32_t **words, size_t *bytes) {
    uint32_t *w = *words;
    size_t n = *bytes / 4;
    if (!w || (*bytes & 3) || n < 5 || w[0] != 0x07230203u || !w[3] || w[3] > (1u << 22)) return;
    unsigned psb = 0, ptrs = 0, shuffles = 0, loops = 0, branches = 0;
    // Check every word count before modifying the first instruction.
    for (size_t i = 5; i < n;) {
        unsigned len = w[i] >> 16, op = w[i] & 65535u;
        if (!len || len > n - i) return;
        if (op == 14 && len == 3 && w[i + 1] == 5348) psb = 1; // PhysicalStorageBuffer64
        if (op == 120 && len == 4) ++ptrs; // OpConvertUToPtr
        if (op == 345) ++shuffles;          // OpGroupNonUniformShuffle
        i += len;
    }
    // Only unset control masks on simple merges. Keep explicit choices and
    // optional loop operands intact. No edits to branches, memory or barriers.
    for (size_t i = 5; i < n; i += w[i] >> 16) {
        if (w[i] == ((4u << 16) | 246u) && !w[i + 3]) { w[i + 3] = 2; ++loops; }    // DontUnroll
        if (w[i] == ((3u << 16) | 247u) && !w[i + 2]) { w[i + 2] = 2; ++branches; } // DontFlatten
    }
    // The replay's existing 1.5 rewrite only accepts Int64 bitcasts of
    // pairs of 32-bit words consumed as pointers. Real 64-bit math stays.
    int folded = 0, i64 = vka_spv_declares_int64(w, n);
    if (psb && ptrs && i64 && V.int64 && V.props.apiVersion >= VK_API_VERSION_1_2 &&
        w[1] <= 0x10500u) {
        size_t out = 0;
        int changed = 0;
        char err[160] = "";
        uint32_t *p = vka_spv_no_int64(w, n, &out, &changed, err, sizeof err);
        if (p && changed && out >= 5 && !vka_spv_declares_int64(p, out)) {
            free(w);
            *words = p;
            *bytes = out * 4;
            folded = 1;
        } else free(p);
    }
    static _Atomic unsigned reports;
    if (atomic_fetch_add_explicit(&reports, 1, memory_order_relaxed) < 4)
        VLOG("PRG QCOM SAFE base words=%zu->%zu shuffles=%u int64=%d pointers=%u folded=%d DontUnroll=%u DontFlatten=%u",
             n, *bytes / 4, shuffles, i64, ptrs, folded, loops, branches);
}
#endif
