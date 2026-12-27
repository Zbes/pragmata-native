"""Validate the production GSR2 guard and strict CS address rewrite, including negative cases."""
from pathlib import Path
import subprocess as sp
import tempfile
import sys

vk = Path(sys.argv[1]) / "dm/gfx/vk_android"
fg = (vk / "vka_framegen.c").read_text()
assert 'guard_on && native ? 15.0 : 21.0' in fg
start = fg.rindex("typedef struct {", 0, fg.index("} astra_guard;"))
body = fg[start:fg.index("\n}", fg.index("static int guard_real("))+2]
source = r"""
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include "vka_spvpatch.h"
#define VLOG(...) ((void)0)
#define vka_astra_native() 1
""" + body + r"""
static double now = 1;
static int series(astra_guard *g, double rate, int windows, double lag, double floor) {
    int result=0;
    for(int i=0; i<windows*12; ++i) {
        now+=1.0/rate;
        result=guard_real(g,1,now,now+lag,24.0,floor,0.04,"GSR2");
    }
    return result;
}
int main(int argc, char **argv) {
    astra_guard g={0};
    assert(!guard_real(&g,1,now,now,24,21,0,"GSR2"));
    assert(series(&g,15.4,1,0,21));
    g=(astra_guard){0};
    assert(!guard_real(&g,1,now,now,24,15,0,"GSR2"));
    assert(!series(&g,15.4,3,0,15));
    assert(!series(&g,14.6,1,0,15));
    assert(series(&g,14.6,1,0,15));
    assert(series(&g,17,1,0,15));
    assert(!series(&g,17,2,0,15));
    assert(series(&g,12,1,0,15));
    assert(!series(&g,19,3,0,15));
    assert(series(&g,22,2,0.040,15));
    assert(!guard_real(&g,0,now,now,24,15,0,"GSR2"));
    uint32_t data[4096], seed=1;
    for(int i=0; i<65536; ++i) {
        seed=1664525u*seed+1013904223u;
        uint32_t base=i<64?UINT32_MAX-i:seed;
        uint32_t off=i<64?0x100000u:((seed>>9)&0xffffcu);
        assert(((base+off-(base&~63u))>>2)==(((base&63u)>>2)+(off>>2)));
    }
    assert(argc==4);
    FILE *f=fopen(argv[1],"rb"); assert(f);
    size_t n=fread(data,4,4096,f),on=0; fclose(f);
    char err[256]={0}; int sites=0;
    uint32_t *out=prg_cs_fold(data,n,&on,&sites,err,sizeof(err));
    assert(!err[0] && sites==atoi(argv[3]));
    assert((out!=NULL)==(sites!=0));
    if(out) {
        FILE *b=fopen(argv[2],"wb"); assert(b);
        assert(fwrite(out,4,on,b)==on); fclose(b); free(out);
    }
    return 0;
}
"""
asm = """
OpCapability Shader
OpMemoryModel Logical GLSL450
OpEntryPoint GLCompute %main "main" %buffer
OpExecutionMode %main LocalSize 1 1 1
OpDecorate %arr ArrayStride 4
OpMemberDecorate %block 0 Offset 0
OpDecorate %block Block
OpDecorate %buffer DescriptorSet 0
OpDecorate %buffer Binding 0
%void = OpTypeVoid
%fn = OpTypeFunction %void
%u = OpTypeInt 32 0
%zero = OpConstant %u 0
%two = OpConstant %u 2
%k = OpConstant %u 12
%mask = OpConstant %u 4294967232
%arr = OpTypeRuntimeArray %u
%block = OpTypeStruct %arr
%bp = OpTypePointer StorageBuffer %block
%up = OpTypePointer StorageBuffer %u
%buffer = OpVariable %bp StorageBuffer
%main = OpFunction %void None %fn
%entry = OpLabel
%src = OpAccessChain %up %buffer %zero %zero
%base = OpLoad %u %src
%a = OpBitwiseAnd %u %base %mask
%address = OpIAdd %u %base %k
%sub = OpISub %u %address %a
%i = OpShiftRightLogical %u %sub %two
%dest = OpAccessChain %up %buffer %zero %i
OpStore %dest %k
OpReturn
OpFunctionEnd
"""
with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    test, src, before, after, exe = (work / n for n in ["test.c","a.spvasm","before.spv","after.spv","test"])
    test.write_text(source)
    for cc, runner in [("gcc",[]), ("aarch64-linux-gnu-gcc",["qemu-aarch64"])]:
        sp.run([cc,"-O2","-std=gnu11","-I",vk,test,vk / "vka_spvpatch.c","-lm","-static","-o",exe],check=True)
        for text, count in [(asm,1),(asm.replace("4294967232","4294967264"),0),
                            (asm.replace("OpIAdd %u %base %k","OpIAdd %u %base %base"),0),
                            (asm.replace("OpStore %dest %k","OpStore %dest %i"),0)]:
            src.write_text(text)
            sp.run(["spirv-as","--target-env","vulkan1.2",src,"-o",before], check=True)
            sp.run(["spirv-val","--target-env","vulkan1.2",before], check=True)
            sp.run([*runner,exe,before,after,str(count)],check=True)
            if count:
                sp.run(["spirv-val","--target-env","vulkan1.2",after],check=True)
        print(f"PASS: {cc} GSR2 15.4 fps hold, low-rate pause, recovery and pressure, strict CS folding")
