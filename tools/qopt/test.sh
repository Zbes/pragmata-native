#!/usr/bin/env bash
# Verify the same C ABI against host SPIRV-Tools, using a synthetic shader.
set -euo pipefail
cd tools/qopt
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cat > "$tmp/test.cpp" <<'CPP'
#include "rewrite.cpp"
#include <cassert>
#include <fstream>
#include <iostream>
int main(int argc, char **argv) {
    std::ifstream f(argv[1],std::ios::binary|std::ios::ate);
    size_t bytes=f.tellg(); f.seekg(0); std::vector<uint32_t> v(bytes/4);
    f.read(reinterpret_cast<char*>(v.data()),bytes); assert(f);
    std::vector<uint32_t> original=v;
    char msg[256]; size_t n=0; uint32_t *result=nullptr;
    if (argc == 3 && !strcmp(argv[2],"guard")) {
        spvtools::SpirvTools validator(SPV_ENV_VULKAN_1_3);
        assert(validator.Validate(v));
        Counts before;
        before.scan(v);
        // The only removable stores in this module are to %800.
        std::vector<uint32_t> expected(v.begin(),v.begin()+5);
        for (size_t i=5; i<v.size(); i+=v[i]>>16) {
            if (v[i]==((3u<<16)|62u) && v[i+1]==800) continue;
            expected.insert(expected.end(),v.begin()+i,v.begin()+i+(v[i]>>16));
        }
        assert(expected.size()+6==v.size());
        assert(prg_drop_write_only(validator,v,before)==2);
        assert(v==expected && validator.Validate(v) && prg_effects(v)==prg_effects(original));
        assert(!prg_drop_write_only(validator,v,before) && v==expected);
        v=original;
        ++before.stores; // Reject mismatched counts without touching the input.
        assert(!prg_drop_write_only(validator,v,before) && v==original);
        return 0;
    }
    if (argc == 3 && !strcmp(argv[2],"fallback")) {
        int r=prg_spv_rewrite(v.data(),v.size(),3,0,&result,&n,msg,sizeof msg);
        std::cerr<<"fallback: "<<r<<" "<<msg<<" words="<<v.size()<<"->"<<n<<"\n";
        assert(r==1 && result && n<v.size() && v==original && strstr(msg,"dce=0"));
        assert(strstr(msg,"writeOnly=") && !strstr(msg,"writeOnly=0") && strstr(msg,"dceCheck="));
        std::vector<uint32_t> out(result,result+n); free(result);
        Counts after;
        after.scan(out);
        assert(after.stores>=1 && after.stores<65 && after.atomic==1);
        return 0;
    }
    const bool bindings=argc==3 && !strcmp(argv[2],"bindings");
    if (bindings || (argc == 3 && !strcmp(argv[2],"stores"))) {
        Counts before,after;
        before.scan(v);
        assert(before.stores==8193 && before.branches==512 && before.atomic==1);
        int r=prg_spv_rewrite(v.data(),v.size(),3,0,&result,&n,msg,sizeof msg);
        std::cerr<<"store stress: "<<r<<" "<<msg<<" words="<<v.size()<<"->"<<n<<"\n";
        assert(r==1 && result && n<v.size() && v==original && strstr(msg,"dce=1"));
        assert(strstr(msg,"writeOnly=0") && strstr(msg,"dceCheck=ok"));
        std::vector<uint32_t> out(result,result+n); free(result);
        after.scan(out);
        assert(after.stores==1 && after.atomic==1 && after.branches==512);
        auto expected=prg_effects(out);
        char ops[16]={};
        assert(prg_same_effects(expected,expected,ops) && !ops[0]);
        bool binding=false,spec=false;
        bool store=false,atomic=false;
        for (size_t i=5; i<out.size(); i+=out[i]>>16) {
            unsigned op=out[i]&65535u;
            if (op==71 && (out[i]>>16)==4) {
                binding|=out[i+2]==33 && out[i+3]==1;
                spec|=out[i+2]==1 && out[i+3]==42;
            }
            if (op!=62 && op!=234) continue;
            // The guard must notice changed operands, not just instruction counts.
            out[i+(out[i]>>16)-1]^=1;
            auto changed=prg_effects(out);
            assert(changed!=expected && !prg_same_effects(expected,changed,ops));
            assert(!strcmp(ops,op==62 ? "/62/62" : "/234/234"));
            out[i+(out[i]>>16)-1]^=1;
            // Omit the external store or the final atomic. Both are protected
            // even though no direct Function store survives this fixture.
            auto dropped=out;
            dropped.erase(dropped.begin()+i,dropped.begin()+i+(out[i]>>16));
            auto effects=prg_effects(dropped);
            assert(!prg_same_effects(expected,effects,ops));
            assert(!strcmp(ops,op==62 ? "/62/234" : "/234/0"));
            assert(!prg_same_effects(effects,expected,ops));
            assert(!strcmp(ops,op==62 ? "/234/62" : "/0/234"));
            store|=op==62;
            atomic|=op==234;
        }
        assert(store && atomic);
        assert(binding==bindings && spec==bindings);
        return 0;
    }
    for (int alt : {0,1,2}) {
        int r=prg_spv_rewrite(v.data(),v.size(),alt==2?2:1,alt==1,&result,&n,msg,sizeof msg);
        std::cerr<<r<<" "<<msg<<"\n";
        assert(r==1 && v==original && result && n);
        std::vector<uint32_t> out(result,result+n); free(result);
        assert(prg_lower_clusters(out)==0);
        int reduce=0;
        for(size_t i=5; i<out.size(); i+=out[i]>>16) {
            auto op=out[i]&65535;
            if(op>=349 && op<=364) { assert(out[i+4]==0); ++reduce; }
        }
        assert(reduce==2);
    }
    if (argc == 3) {
        assert(prg_spv_rewrite(v.data(),v.size(),3,0,&result,&n,msg,sizeof msg)==0 && !result);
        assert(prg_lower_clusters(v)>0);
        // Pad a valid module with unused debug strings before annotations.
        size_t i=5;
        while (i<v.size() && (v[i]&65535)!=71) i+=v[i]>>16;
        assert(i<v.size());
        std::vector<uint32_t> debug(5*53000);
        for (size_t j=0; j<debug.size(); j+=5) {
            debug[j]=(5u<<16)|7; debug[j+1]=v[3]++; // OpString
            debug[j+2]=0x41414141; debug[j+3]=0x42424242; debug[j+4]=0;
        }
        v.insert(v.begin()+i,debug.begin(),debug.end());
        assert(prg_spv_rewrite(v.data(),v.size(),1,0,&result,&n,msg,sizeof msg)==-1);
        int status=prg_spv_rewrite(v.data(),v.size(),3,0,&result,&n,msg,sizeof msg);
        std::cerr<<"large: "<<status<<" "<<msg<<"\n";
        assert(status==1 && result && n<65536);
        free(result);
    }
    v[0]=0;
    assert(prg_spv_rewrite(v.data(),v.size(),1,0,&result,&n,msg,sizeof msg)<0 && !result);
    v=original;
    for(size_t i=5; i<v.size(); i+=v[i]>>16)
        if((v[i]&65535)==43 && v[i+3]==32) v[i+3]=16;
    auto untouched=v;
    assert(prg_lower_clusters(v)==-1 && v==untouched);
}
CPP
g++ -std=c++17 -O2 -I. "$tmp/test.cpp" -lSPIRV-Tools-opt -lSPIRV-Tools -lpthread -o "$tmp/qopt"
# Exercise the fallback directly against a physical-addressing module. ID 801
# coincides with a literal and must be retained, even without any actual reads.
sed -e '/^OpCapability Group/d' -e '/^%main = OpFunction/,$d' \
    -e '/^OpCapability Shader/a OpCapability PhysicalStorageBufferAddresses' \
    -e 's/OpMemoryModel Logical/OpMemoryModel PhysicalStorageBuffer64/' cluster.spvasm > "$tmp/guard.asm"
cat >> "$tmp/guard.asm" <<'ASM'
%ptr = OpTypePointer Function %u
%reader = OpTypeFunction %u %ptr
%literal = OpConstant %u 801
%main = OpFunction %void None %fn
%entry = OpLabel
%800 = OpVariable %ptr Function
%801 = OpVariable %ptr Function
%read = OpVariable %ptr Function
%copied = OpVariable %ptr Function
%escaped = OpVariable %ptr Function
%vol = OpVariable %ptr Function
%initialized = OpVariable %ptr Function %zero
%idx = OpLoad %u %local
OpStore %800 %idx
OpStore %801 %idx
OpStore %read %idx
OpStore %copied %idx
OpStore %escaped %idx
OpStore %vol %idx
OpStore %vol %zero Volatile
OpStore %initialized %idx
%fromRead = OpLoad %u %read
%copy = OpCopyObject %ptr %copied
%fromCopy = OpLoad %u %copy
%fromCall = OpFunctionCall %u %callee %escaped
%target = OpAccessChain %pout %out %zero %idx
OpStore %target %fromCall
OpStore %800 %zero
OpReturn
OpFunctionEnd
%callee = OpFunction %u None %reader
%param = OpFunctionParameter %ptr
%label = OpLabel
%value = OpLoad %u %param
OpReturnValue %value
OpFunctionEnd
ASM
spirv-as --preserve-numeric-ids --target-env vulkan1.3 "$tmp/guard.asm" -o "$tmp/guard.spv"
spirv-val --target-env vulkan1.3 "$tmp/guard.spv"
"$tmp/qopt" "$tmp/guard.spv" guard
# VariablePointersStorageBuffer makes aggressive DCE decline the module.
python3 - <<'PY' > "$tmp/fallback.asm"
from pathlib import Path
prefix=Path("cluster.spvasm").read_text().split("%main = OpFunction")[0]
print("\n".join(line for line in prefix.splitlines() if "OpCapability Group" not in line)
      .replace("OpCapability Shader","OpCapability Shader\nOpCapability VariablePointersStorageBuffer"))
print("""%ptr = OpTypePointer Function %u
%device = OpConstant %u 1
%main = OpFunction %void None %fn
%entry = OpLabel""")
for k in range(64):
    print(f"%var{k} = OpVariable %ptr Function")
print("%idx = OpLoad %u %local")
for k in range(64):
    print(f"OpStore %var{k} %idx")
print("""%target = OpAccessChain %pout %out %zero %idx
OpStore %target %idx
%atomic = OpAtomicIAdd %u %target %device %zero %idx
OpReturn
OpFunctionEnd""")
PY
spirv-as --target-env vulkan1.3 "$tmp/fallback.asm" -o "$tmp/fallback.spv"
spirv-val --target-env vulkan1.3 "$tmp/fallback.spv"
"$tmp/qopt" "$tmp/fallback.spv" fallback
echo "PASS: write-only fallback, rejected escapes, volatile, physical addressing and literal collisions"
# A long chain of dynamic diamonds. Every path writes eight locals. Their
# merged values feed one storage-buffer store and one observable atomic.
python3 - <<'PY' > "$tmp/stores.asm"
from pathlib import Path
prefix=Path("cluster.spvasm").read_text().split("%main = OpFunction")[0]
print("\n".join(line for line in prefix.splitlines() if "OpCapability Group" not in line))
print("""%bool = OpTypeBool
%ptr = OpTypePointer Function %u
%device = OpConstant %u 1
%main = OpFunction %void None %fn
%entry = OpLabel""")
for k in range(8):
    print(f"%var{k} = OpVariable %ptr Function")
print("%idx = OpLoad %u %local")
cur="%idx"
for i in range(512):
    print(f"%cond{i} = OpINotEqual %bool {cur} %zero")
    print(f"OpSelectionMerge %join{i} None")
    print(f"OpBranchConditional %cond{i} %left{i} %right{i}")
    for label,other in (("left", "%idx"), ("right", "%scope")):
        print(f"%{label}{i} = OpLabel")
        for k in range(8):
            print(f"OpStore %var{k} {other}")
        print(f"OpBranch %join{i}")
    print(f"%join{i} = OpLabel")
    for k in range(8):
        print(f"%x{i}_{k} = OpLoad %u %var{k}")
        print(f"%v{i}_{k} = OpIAdd %u {cur} %x{i}_{k}")
        cur=f"%v{i}_{k}"
print("%target = OpAccessChain %pout %out %zero %idx")
print(f"OpStore %target {cur}")
print(f"%atomic = OpAtomicIAdd %u %target %device %zero {cur}")
print("OpReturn\nOpFunctionEnd")
PY
spirv-as --target-env vulkan1.3 "$tmp/stores.asm" -o "$tmp/stores.spv"
spirv-val --target-env vulkan1.3 "$tmp/stores.spv"
"$tmp/qopt" "$tmp/stores.spv" stores
echo "PASS: Qualcomm local store stress, external store and atomic guards"
# An entry-point interface alone need not protect an unused descriptor or
# specialization constant. Check the full pipeline, including compaction.
sed -e '/^OpDecorate %out Binding 0/a OpDecorate %unused DescriptorSet 0\nOpDecorate %unused Binding 1\nOpDecorate %spec SpecId 42' \
    -e '/^%out = OpVariable/a %unused = OpVariable %pblock StorageBuffer\n%spec = OpSpecConstant %u 7' \
    "$tmp/stores.asm" > "$tmp/bindings.asm"
spirv-as --target-env vulkan1.3 "$tmp/bindings.asm" -o "$tmp/bindings.spv"
spirv-val --target-env vulkan1.3 "$tmp/bindings.spv"
"$tmp/qopt" "$tmp/bindings.spv" bindings
echo "PASS: DCE retains unused bindings and specialization constants, identifies divergent effects"
for op in IAdd UMax UMin BitwiseAnd BitwiseOr BitwiseXor SMin SMax; do
    sed "s/NonUniformIAdd/NonUniform$op/" cluster.spvasm > "$tmp/in.asm"
    if [[ "$op" == S* ]]; then
        sed -i -e '/%u = OpTypeInt/a %s = OpTypeInt 32 1' -e '/%sum =/i %idxS = OpBitcast %s %idx' \
            -e 's/%sum = \(.*\) %u %scope ClusteredReduce %idx /%sumS = \1 %s %scope ClusteredReduce %idxS /' \
            -e '/%target =/i %sum = OpBitcast %u %sumS' "$tmp/in.asm"
    fi
    spirv-as --target-env vulkan1.3 "$tmp/in.asm" -o "$tmp/in.spv"
    spirv-val --target-env vulkan1.3 "$tmp/in.spv"
    if [[ "$op" == IAdd ]]; then "$tmp/qopt" "$tmp/in.spv" large; else "$tmp/qopt" "$tmp/in.spv"; fi
    for input in existing added; do
        sed -e 's/GLCompute/Fragment/' -e 's/LocalSize 256 1 1/OriginUpperLeft/' \
            -e '/OpDecorate %local BuiltIn/c OpDecorate %local Flat' "$tmp/in.asm" > "$tmp/fs.asm"
        if [[ "$input" == existing ]]; then
            sed -i '/OpDecorate %local Flat/a OpDecorate %local BuiltIn SubgroupLocalInvocationId' "$tmp/fs.asm"
        else
            sed -i '/OpDecorate %local Flat/a OpDecorate %local Location 0' "$tmp/fs.asm"
        fi
        spirv-as --target-env vulkan1.3 "$tmp/fs.asm" -o "$tmp/fs.spv"
        spirv-val --target-env vulkan1.3 "$tmp/fs.spv"
        "$tmp/qopt" "$tmp/fs.spv"
    done
done
echo "PASS: validated Qualcomm compute/fragment standard, alternate and cluster-only rewrites for eight integer operations, rejecting malformed and unsupported input"
