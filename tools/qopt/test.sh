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
    "$tmp/qopt" "$tmp/in.spv"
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
