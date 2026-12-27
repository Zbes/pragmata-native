#pragma once

// Intercept the final module above the module-ID hook, including typed images,
// late fragments and mesh emulation. IDs describe what the driver actually sees.
// Device properties are populated AFTER hook registration. Gate at call time.
static PFN_vkCreateShaderModule prg_q_next;
static int prg_q_cluster_stage(const uint32_t *w, size_t n) {
    if (!w || n < 7 || w[0] != 0x07230203u) return 0;
    size_t i = 5;
    int clustered = 0;
    while (n-i >= 2 && w[i] == ((2u<<16)|17u)) {
        clustered |= w[i+1] == 67; // GroupNonUniformClustered
        i += 2;
    }
    if (!clustered) return 0;
    for (; i < n; i += w[i] >> 16) {
        unsigned len = w[i] >> 16, op = w[i] & 65535u;
        if (!len || len > n-i) break;
        if (op == 15 && len >= 4) {
            if (w[i+1] == 5) return VK_SHADER_STAGE_COMPUTE_BIT;
            if (w[i+1] == 4) return VK_SHADER_STAGE_FRAGMENT_BIT;
            break;
        }
        if (op == 54) break;
    }
    return -1;
}

static VkResult VKAPI_CALL prg_q_module(VkDevice d, const VkShaderModuleCreateInfo *ci,
                                        const VkAllocationCallbacks *a, VkShaderModule *m) {
    if (!V.prg_qcom_safe || !ci || (ci->codeSize & 3) ||
        V.props.apiVersion < VK_API_VERSION_1_3 || V.subgroup_min != 64 || V.subgroup_max != 64 ||
        (V.subgroup_ops & VK_SUBGROUP_FEATURE_CLUSTERED_BIT) ||
        !(V.subgroup_ops & VK_SUBGROUP_FEATURE_BASIC_BIT) ||
        !(V.subgroup_ops & VK_SUBGROUP_FEATURE_ARITHMETIC_BIT))
        return prg_q_next(d, ci, a, m);
    const size_t n = ci->codeSize / 4;
    const int stage = prg_q_cluster_stage(ci->pCode, n);
    if (!stage) return prg_q_next(d, ci, a, m);
    if (stage < 0 || !(V.subgroup_stages & stage)) {
        VRED("PRG QCOM SAFE unsupported clustered stage=%d words=%zu", stage, n);
        if (m) *m = VK_NULL_HANDLE;
        return VK_ERROR_INVALID_SHADER_NV;
    }
    pthread_once(&prg_load_once, prg_q_load);
    uint32_t *out = NULL;
    size_t count = 0;
    char msg[256] = "";
    const int r = prg_rewrite ? prg_rewrite(ci->pCode, n, 2, 0, &out, &count, msg, sizeof msg) : -8;
    if (r != 1 || !out || count < 5 || count > SIZE_MAX / 4 || prg_q_cluster_stage(out, count)) {
        VRED("PRG QCOM SAFE refused clustered stage=%d status=%d words=%zu %s", stage, r, n, msg);
        free(out);
        if (m) *m = VK_NULL_HANDLE;
        return VK_ERROR_INVALID_SHADER_NV;
    }
    VkShaderModuleCreateInfo patched = *ci;
    patched.pCode = out;
    patched.codeSize = count * 4;
    VLOG("PRG QCOM SAFE cluster stage=%d words=%zu->%zu %s", stage, n, count, msg);
    VkResult result = prg_q_next(d, &patched, a, m);
    free(out);
    return result;
}

static void prg_q_install(void) {
    if (vk.vkCreateShaderModule && vk.vkCreateShaderModule != prg_q_module) {
        prg_q_next = vk.vkCreateShaderModule;
        vk.vkCreateShaderModule = prg_q_module;
    }
}
