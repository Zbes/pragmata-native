#pragma once
#include <dlfcn.h>
#include <pthread.h>

typedef int (*prg_rewrite_fn)(const uint32_t *, size_t, int, int, uint32_t **, size_t *, char *, size_t);
static prg_rewrite_fn prg_rewrite;
static pthread_once_t prg_load_once = PTHREAD_ONCE_INIT;
static void prg_q_load(void) {
    // Keep the C ABI loaded for any later shader rebuild on another worker.
    void *handle = dlopen("libprg_spv.so", RTLD_NOW | RTLD_LOCAL);
    if (handle) prg_rewrite = (prg_rewrite_fn)dlsym(handle, "prg_spv_rewrite");
    if (!prg_rewrite) VRED("PRG QCOM SAFE optimizer unavailable: %s", dlerror());
}
