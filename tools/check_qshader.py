#!/usr/bin/env python3
"""Check targeted module choice and validate rewritten synthetic SPIR-V."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

vk = (Path(sys.argv[1] if len(sys.argv) > 1 else "runtime") / "dm/gfx/vk_android").resolve()
shader = (vk / "vka_shader.c").read_text(encoding="utf8")
assert shader.count("if (prg_q_target(s)) return prg_q_variant(s);") == 1
assert shader.count("if (w && prg_q_target(s) && m->variant == DMSH_VK_MOD_BASE && !prg_q_rebuild(s, &w, nb)) prg_q_base(&w, nb);") == 1
large = (vk / "prg_qshader.h").read_text(encoding="utf8")
assert large.index("if (diagnostic && n >= 5") < large.index("prg_q_base(&trial, &trial_bytes);")
assert large.index("prg_rewrite(trial ? trial : *w") < large.index("free(trial);") < large.index("free(*w);")
assert "int var = cs_variant(s);" in shader and "const int variant = cs_variant(s);" in shader
pso = (vk / "vka_pso.c").read_text(encoding="utf8")
assert "PRG QCOM SAFE compute begin" in pso and "PRG QCOM SAFE compute end" in pso

# No game assets. 64-bit words are either just an address, or also true math.
assembly = """
OpCapability Shader
OpCapability Int64
OpCapability PhysicalStorageBufferAddresses
OpMemoryModel PhysicalStorageBuffer64 GLSL450
OpEntryPoint GLCompute %main "main"
OpExecutionMode %main LocalSize 16 16 1
%void = OpTypeVoid
%func = OpTypeFunction %void
%bool = OpTypeBool
%no = OpConstantFalse %bool
%u32 = OpTypeInt 32 0
%u64 = OpTypeInt 64 0
%pair = OpTypeVector %u32 2
%zero = OpConstant %u32 0
%addr = OpConstantComposite %pair %zero %zero
%ptr = OpTypePointer PhysicalStorageBuffer %u32
%main = OpFunction %void None %func
%entry = OpLabel
%wide = OpBitcast %u64 %addr
%p = OpConvertUToPtr %ptr %wide
; MATH
OpBranch %loop
%loop = OpLabel
OpLoopMerge %done %cont None
OpBranchConditional %no %body %done
%body = OpLabel
OpSelectionMerge %join None
OpBranchConditional %no %yes %join
%yes = OpLabel
OpBranch %join
%join = OpLabel
OpBranch %cont
%cont = OpLabel
OpBranch %loop
%done = OpLabel
OpReturn
OpFunctionEnd
"""

test = r'''
#include <assert.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../nvn/dmsh_abi_vk.h"
#include "vka_spvpatch.h"
enum { VK_SHADER_STAGE_COMPUTE_BIT = 32, VK_SUBGROUP_FEATURE_BASIC_BIT = 1,
       VK_API_VERSION_1_2 = (1 << 22) | (2 << 12) };
static struct {
    int prg_qcom_safe, int64;
    unsigned subgroup_min, subgroup_max, subgroup_stages, subgroup_ops;
    struct { unsigned apiVersion; struct { unsigned maxComputeSharedMemorySize; } limits; } props;
} V = {1, 1, 64, 64, 32, 1, {VK_API_VERSION_1_2, {32768}}};
typedef struct { dmsh_vk_header *h; int differs; } library;
typedef struct { uint64_t key; dmsh_vk_entry *e; library *lib; } vka_shader;
static char msg[512];
#define VLOG(...) snprintf(msg, sizeof msg, __VA_ARGS__)
static int one;
static int runs_one_lane(uint64_t key, int stage) { return one; }
static const dmsh_vk_module *vka_shlib_module(library *l, dmsh_vk_entry *e, int variant) {
    static const dmsh_vk_module alt = {.variant = DMSH_VK_MOD_SHUFFLE_LDS};
    return e->mod_count == 2 && variant == alt.variant ? &alt : NULL;
}
#include "prg_qshader.h"

int main(int argc, char **argv) {
    assert(argc == 4);
    dmsh_vk_header h = {.subgroup_size = 64};
    library l = {&h, 0};
    dmsh_vk_entry e = {.key=UINT64_C(0xe0130b0c599353e7), .stage=DMSH_VK_STAGE_CS, .shared=1136,
                       .flags=DMSH_VK_F_SUBGROUP, .mod_count=2, .local={16,16,1}};
    vka_shader s = {e.key, &e, &l};
    assert(prg_q_target(&s) && prg_q_variant(&s)==DMSH_VK_MOD_SHUFFLE_LDS);
    assert(strstr(msg, "variant=LDS") && strstr(msg, "local=16x16x1"));
    V.prg_qcom_safe=0; assert(!prg_q_target(&s)); V.prg_qcom_safe=1;
    assert(!prg_q_large(&s));
    s.key++; assert(!prg_q_target(&s)); s.key--;
    uint64_t original_key = s.key;
    s.key=e.key=UINT64_C(0x9afa34b0c2072bfb);
    assert(prg_q_large(&s) && !prg_q_target(&s));
    V.prg_qcom_safe=0; assert(!prg_q_large(&s)); V.prg_qcom_safe=1;
    s.key=e.key=UINT64_C(0x6e3e1db38660f8b5);
    assert(prg_q_large(&s) && !prg_q_target(&s));
    e.stage=DMSH_VK_STAGE_FS; assert(!prg_q_large(&s)); e.stage=DMSH_VK_STAGE_CS;
    s.key=e.key=original_key;
    e.stage=DMSH_VK_STAGE_FS; assert(!prg_q_target(&s)); e.stage=DMSH_VK_STAGE_CS;
    e.shared++; assert(!prg_q_target(&s)); e.shared--;
    e.mod_count=1; assert(prg_q_variant(&s)==DMSH_VK_MOD_BASE); e.mod_count=2;
    V.props.limits.maxComputeSharedMemorySize=16384;
    assert(prg_q_variant(&s)==DMSH_VK_MOD_BASE); V.props.limits.maxComputeSharedMemorySize=32768;
    one=1; assert(prg_q_variant(&s)==DMSH_VK_MOD_BASE); one=0;
    l.differs=1; assert(prg_q_variant(&s)==DMSH_VK_MOD_BASE); l.differs=0;
    V.subgroup_max=128; assert(prg_q_variant(&s)==DMSH_VK_MOD_BASE); V.subgroup_max=64;
    V.subgroup_ops=0; assert(prg_q_variant(&s)==DMSH_VK_MOD_BASE); V.subgroup_ops=1;
    uint32_t broken[] = {0x07230203u,0x10500,0,10,0, (3u<<16)|247,1,0, (2u<<16)|17};
    uint32_t *b=broken; size_t bn=sizeof broken;
    prg_q_base(&b,&bn); assert(!b[7]);  // no partial modifications
    int mode=atoi(argv[1]);
    FILE *f=fopen(argv[2],"rb"); assert(f);
    fseek(f,0,SEEK_END); size_t bytes=ftell(f); rewind(f);
    uint32_t *w=malloc(bytes); assert(w && fread(w,1,bytes,f)==bytes); fclose(f);
    assert(vka_spv_declares_int64(w,bytes/4));
    if (mode==2) V.props.apiVersion=VK_API_VERSION_1_2-1;
    prg_q_base(&w,&bytes);
    assert(strstr(msg,mode==3 ? "DontUnroll=0 DontFlatten=0" : "DontUnroll=1 DontFlatten=1"));
    assert(vka_spv_declares_int64(w,bytes/4)==(mode==1 || mode==2));
    uint32_t *copy=malloc(bytes); assert(copy); memcpy(copy,w,bytes);
    size_t size=bytes;
    prg_q_base(&w,&bytes);
    assert(size==bytes && !memcmp(copy,w,size));
    f=fopen(argv[3],"wb"); assert(f && fwrite(w,1,bytes,f)==bytes); fclose(f);
    free(copy); free(w);
}
'''

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    src = root / "test.c"
    src.write_text(test, encoding="utf8")
    args = ["-std=gnu11", "-O2", "-I", vk, src, vk / "vka_spvpatch.c", "-lm"]
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for compiler, runner in runners:
        exe = root / "test"
        subprocess.run([compiler, *args, *(["-static"] if runner else []), "-o", exe], check=True)
        for mode, code in enumerate([
            assembly,
            assembly.replace("; MATH", "%sum = OpIAdd %u64 %wide %wide"),
            assembly,
            assembly.replace("%cont None", "%cont Unroll").replace("%join None", "%join Flatten"),
        ]):
            asm, before, after = (root / p for p in ["test.spvasm", "in.spv", "out.spv"])
            asm.write_text(code, encoding="utf8")
            env = ["--target-env", "vulkan1.2"]
            subprocess.run(["spirv-as", *env, asm, "-o", before], check=True)
            subprocess.run(["spirv-val", *env, before], check=True)
            subprocess.run([*runner, exe, str(mode), before, after], check=True)
            subprocess.run(["spirv-val", *env, after], check=True)
        print(f"PASS: {compiler} Qualcomm single-key variant guards, control hints and valid pointer-only SPIR-V")
