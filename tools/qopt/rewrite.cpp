// Runtime-only adapter for compute and fragment modules on the stock Qualcomm path.
// No game code, inputs or generated modules are written to disk.
#include <spirv-tools/optimizer.hpp>
#include <spirv-tools/libspirv.hpp>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include "cluster.h"

struct Counts {
    unsigned cluster=0, barrier=0, atomic=0, loads=0, branches=0, stores=0, phi=0;
    void scan(const std::vector<uint32_t>& w) {
        for (size_t i=5; i<w.size(); i+=w[i]>>16) {
            auto op=w[i]&65535u;
            if (op==17 && w[i+1]==67) ++cluster;
            if (op==224 || op==225) ++barrier;
            if (op>=227 && op<=242) ++atomic;
            if (op==61) ++loads;
            if (op==62) ++stores;
            if (op==245) ++phi;
            if (op==250) ++branches;
        }
    }
};

// Mode 2 only lowers unsupported 32-lane clusters. Optimizer passes are key-specific.
// Return a malloc-owned copy only after validation. Retain the original on any error.
extern "C" __attribute__((visibility("default")))
int prg_spv_rewrite(const uint32_t* input, size_t n, int lower, int alternate,
                    uint32_t** output, size_t* words, char* msg, size_t cap) {
    if (!output || !words || !msg || cap<2) return -1;
    *output=nullptr; *words=0; msg[0]=0;
    if (!input || n<5 || n>(lower==2 ? 1048576u : lower==3 ? 393216u : 65536u)) return -1;
    try {
        auto report=[&](spv_message_level_t level,const char*,const spv_position_t& at,const char* why) {
            if (level<=SPV_MSG_ERROR) snprintf(msg,cap,"at %zu %.150s",at.index,why?why:"invalid");
        };
        const auto env=SPV_ENV_VULKAN_1_3;
        spvtools::SpirvTools validator(env);
        validator.SetMessageConsumer(report);
        if (!validator.Validate(input,n)) return -2;
        std::vector<uint32_t> v(input,input+n), out;
        Counts before, after;
        before.scan(v);
        int changed=0;
        // Large compute programs use only the standard local passes. Leave
        // any cluster capability to the existing, device-gated final hook.
        if (lower==3 && (before.cluster || alternate)) return 0;
        if (lower && before.cluster) {
            changed=prg_lower_clusters(v);
            if (changed<=0 || !validator.Validate(v)) {
                if (!msg[0]) snprintf(msg,cap,"unsupported clustered shape");
                return -3;
            }
        }
        if (lower==2) {
            if (!changed) return 0;
            // Preserve IDs, control flow, barriers and all unrelated instructions.
            out.swap(v);
        } else {
            spvtools::Optimizer opt(env);
            opt.SetMessageConsumer(report);
            // Keep all externally observable stores, synchronization and numerical precision.
            opt.RegisterPass(spvtools::CreateStripDebugInfoPass());
            if (alternate) {
                opt.RegisterPass(spvtools::CreateInlineExhaustivePass());
                opt.RegisterPass(spvtools::CreateScalarReplacementPass(32));
            }
            opt.RegisterPass(spvtools::CreateLocalAccessChainConvertPass());
            opt.RegisterPass(spvtools::CreateLocalSingleBlockLoadStoreElimPass());
            opt.RegisterPass(spvtools::CreateLocalSingleStoreElimPass());
            opt.RegisterPass(spvtools::CreateSSARewritePass());
            if (alternate) opt.RegisterPass(spvtools::CreateIfConversionPass());
            opt.RegisterPass(spvtools::CreateLocalRedundancyEliminationPass());
            opt.RegisterPass(spvtools::CreateDeadBranchElimPass());
            opt.RegisterPass(spvtools::CreateCFGCleanupPass());
            opt.RegisterPass(spvtools::CreateBlockMergePass());
            opt.RegisterPass(spvtools::CreateCompactIdsPass());
            if (!opt.Run(v.data(),v.size(),&out) || !validator.Validate(out)) return -4;
        }
        after.scan(out);
        snprintf(msg,cap,"cluster=%u lowered=%d loads=%u/%u stores=%u/%u phi=%u/%u branches=%u/%u barriers=%u/%u atomics=%u/%u",
            before.cluster,changed?changed-1:0,before.loads,after.loads,before.stores,after.stores,
            before.phi,after.phi,before.branches,after.branches,before.barrier,after.barrier,before.atomic,after.atomic);
        if (lower==3 && (after.branches != before.branches || out.size()>n)) return 0;
        if ((lower && after.cluster) || after.barrier!=before.barrier || after.atomic!=before.atomic) return -5;
        if (out.size()==n && !memcmp(input,out.data(),n*sizeof(uint32_t))) return 0;
        auto data=static_cast<uint32_t*>(malloc(out.size()*sizeof(uint32_t)));
        if (!data) return -6;
        memcpy(data,out.data(),out.size()*sizeof(uint32_t));
        *output=data; *words=out.size();
        return 1;
    } catch (...) {
        snprintf(msg,cap,"optimizer exception");
        return -7;
    }
}
