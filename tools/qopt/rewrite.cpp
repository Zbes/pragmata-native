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

// Compare the validated SSA module with the DCE result before any further ID
// renumbering. Only plain, direct Function stores can disappear. Keep every
// other store (including aliased, volatile, physical and workgroup stores),
// binding, execution mode, image write, atomic, barrier and call byte-for-byte.
static std::vector<uint32_t> prg_effects(const std::vector<uint32_t>& w) {
    std::vector<unsigned char> local(w[3]);
    std::vector<uint32_t> effects;
    for (size_t i=5; i<w.size(); i+=w[i]>>16) {
        const uint32_t *p=&w[i];
        const unsigned op=*p&65535u, len=*p>>16;
        if (op==59 && p[3]==7) local[p[2]]=1; // OpVariable Function
        if (op==62 && len==3 && local[p[1]]) continue;
        if (op==14 || op==15 || op==16 || op==331 || op==57 ||
            (op==71 && (p[2]==1 || p[2]==33 || p[2]==34)) || // SpecId / Binding / DescriptorSet
            (op==61 && len>4 && (p[4]&1u)) || // volatile load
            (op>=62 && op<=64) || op==99 || op==224 || op==225 ||
            (op>=227 && op<=242) || op==318 || op==319 ||
            op==5614 || op==5615 || op==6035)
            effects.insert(effects.end(),p,p+len);
    }
    return effects;
}

// Compare complete instructions, including their operands. Report only the
// first differing opcode pair (SSA/DCE). Zero denotes the end of a stream.
// Identical opcodes with different operands are still a rejection.
static bool prg_same_effects(const std::vector<uint32_t>& a,
                             const std::vector<uint32_t>& b, char (&ops)[16]) {
    ops[0]=0;
    size_t i=0;
    while (i<a.size() || i<b.size()) {
        const uint32_t x=i<a.size() ? a[i] : 0, y=i<b.size() ? b[i] : 0;
        const size_t len=x>>16;
        if (x!=y || !len || len>a.size()-i || len>b.size()-i ||
            memcmp(a.data()+i,b.data()+i,len*sizeof(uint32_t))) {
            snprintf(ops,sizeof ops,"/%u/%u",x&65535u,y&65535u);
            return false;
        }
        i+=len;
    }
    return true;
}

// The first SSA pass replaces local reads but can leave thousands of dead
// stores and phi operands. Keep the validated first result as a fallback.
// Avoid the size preset (inlining, loop unrolling) and global value numbering
// (per-block maps) on the two exceptionally large compute programs.
static bool prg_prune_local(spv_target_env env, spvtools::SpirvTools& validator,
                            std::vector<uint32_t>& w, Counts& current,
                            const char*& why, char (&ops)[16]) {
    why="skip";
    if (!current.stores || !w[3] || w[3]>393216u) return false;
    try {
        spvtools::Optimizer dce(env);
        dce.RegisterPass(spvtools::CreateAggressiveDCEPass(true)); // preserve interface
        // The entry-point interface need not list unused descriptors or SpecIds.
        spvtools::OptimizerOptions options;
        options.set_preserve_bindings(true);
        options.set_preserve_spec_constants(true);
        std::vector<uint32_t> reduced;
        why="run";
        if (!dce.Run(w.data(),w.size(),&reduced,options) || reduced.size()<5) return false;
        why="size";
        if (reduced.size()>=w.size() || reduced[3]>393216u) return false;
        why="invalid";
        if (!validator.Validate(reduced)) return false;
        Counts candidate;
        candidate.scan(reduced);
        if (candidate.branches>current.branches) { why="branches"; return false; }
        if (candidate.stores>current.stores) { why="stores"; return false; }
        if (candidate.phi>current.phi) { why="phi"; return false; }
        if (candidate.cluster!=current.cluster) { why="cluster"; return false; }
        if (candidate.atomic!=current.atomic) { why="atomic"; return false; }
        if (candidate.barrier!=current.barrier) { why="barrier"; return false; }
        if (!prg_same_effects(prg_effects(w),prg_effects(reduced),ops)) {
            why="effects";
            return false;
        }
        current=candidate;
        w.swap(reduced);
        why="ok";
        return true;
    } catch (...) {
        why="exception";
        return false;
    }
}

// Some modules cannot use aggressive DCE. On the already validated SSA copy,
// prove write-only access for scalar Function variables without alias analysis.
// Every operand other than the declaration ID or a plain store destination
// vetoes the ID, even a coincident literal. This includes decorations, reads,
// address escapes, pointer copies and stores with any memory operand.
static unsigned prg_drop_write_only(spvtools::SpirvTools& validator,
                                    std::vector<uint32_t>& w, Counts& current) {
    if (!current.stores || w.size()<5 || !w[3] || w[3]>393216u) return 0;
    try {
        enum : unsigned char { Scalar=1, FunctionPtr, Local };
        std::vector<unsigned char> kind(w[3]);
        for (size_t i=5; i<w.size(); i+=w[i]>>16) {
            const uint32_t *p=&w[i];
            const unsigned op=*p&65535u, len=*p>>16;
            if (op==20 || op==21 || op==22) kind[p[1]]=Scalar; // Bool, Int, Float
            if (op==32 && p[2]==7 && kind[p[3]]==Scalar) kind[p[1]]=FunctionPtr;
            if (op==59 && len==4 && p[3]==7 && kind[p[1]]==FunctionPtr) kind[p[2]]=Local;
        }
        for (size_t i=5; i<w.size(); i+=w[i]>>16) {
            const uint32_t *p=&w[i];
            const unsigned op=*p&65535u, len=*p>>16;
            for (unsigned j=1; j<len; ++j) {
                if ((op==59 && j==2) || (op==62 && len==3 && j==1)) continue;
                if (p[j]<kind.size()) kind[p[j]]=0;
            }
        }
        std::vector<uint32_t> reduced;
        reduced.reserve(w.size());
        size_t start=0;
        unsigned count=0;
        for (size_t i=5; i<w.size(); i+=w[i]>>16) {
            if (w[i]!=((3u<<16)|62u) || kind[w[i+1]]!=Local) continue;
            reduced.insert(reduced.end(),w.begin()+start,w.begin()+i);
            start=i+3;
            ++count;
        }
        if (!count) return 0;
        reduced.insert(reduced.end(),w.begin()+start,w.end());
        if (!validator.Validate(reduced) || prg_effects(reduced)!=prg_effects(w)) return 0;
        Counts candidate;
        candidate.scan(reduced);
        if (candidate.stores+count!=current.stores || candidate.loads!=current.loads ||
            candidate.branches!=current.branches || candidate.phi!=current.phi ||
            candidate.atomic!=current.atomic || candidate.barrier!=current.barrier ||
            candidate.cluster!=current.cluster) return 0;
        current=candidate;
        w.swap(reduced);
        return count;
    } catch (...) {
        return 0;
    }
}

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
        if (lower==3 && (after.branches != before.branches || out.size()>393216u)) return 0;
        if ((lower && after.cluster) || after.barrier!=before.barrier || after.atomic!=before.atomic) return -5;
        const size_t ssaWords=out.size();
        // SSA may temporarily grow a module while both new Phi values
        // and obsolete stores are live. Enforce the input size after DCE.
        const char *why="skip";
        char ops[16]={};
        const bool pruned=lower==3 && prg_prune_local(env,validator,out,after,why,ops);
        const unsigned dropped=lower==3 && !pruned ? prg_drop_write_only(validator,out,after) : 0;
        if (lower==3 && out.size()>n) return 0;
        snprintf(msg,cap,"cluster=%u lowered=%d loads=%u/%u stores=%u/%u phi=%u/%u branches=%u/%u barriers=%u/%u atomics=%u/%u",
            before.cluster,changed?changed-1:0,before.loads,after.loads,before.stores,after.stores,
            before.phi,after.phi,before.branches,after.branches,before.barrier,after.barrier,before.atomic,after.atomic);
        if (lower==3) {
            const size_t used=strlen(msg);
            snprintf(msg+used,cap-used," dce=%d ssaWords=%zu writeOnly=%u dceCheck=%s%s",
                     int(pruned),ssaWords,dropped,why,ops);
        }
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
