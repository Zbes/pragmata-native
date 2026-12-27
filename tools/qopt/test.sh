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
