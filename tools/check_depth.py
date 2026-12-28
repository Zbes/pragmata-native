"""Check the 0.38 Adreno draw signature, cache identity and guarded compatibility paths."""
from pathlib import Path
import subprocess
import sys
import tempfile
from shutil import which

vk = (Path(sys.argv[1]) / "dm/gfx/vk_android").resolve()
draw, pso = [(vk/name).read_text(encoding="utf8") for name in ("vka_draw.c", "vka_pso.c")]
assert "R.prg_depth = prg_depth_plan(prg_match" in draw
assert "R.prg_depth == PRG_CLASSIC ? PRG_CLASSIC" in draw
probe = draw.index("vka_gkey probe;")
assert probe < draw.index("vka_gfx_pipeline(fsc->sh, fsc->lay, &probe)") < draw.index("if (!fb) R.prg_depth = PRG_DYNAMIC;")
assert draw.index("if (!fb) R.prg_depth = PRG_DYNAMIC;") < draw.index("vk.vkCmdBeginRenderPass(g_cb, &rb") < draw.index("if (!R.classic) vk.vkCmdBeginRendering(g_cb, &ri);")
assert "if (lay->push && !V.db_on) g_pd[0].n = 0;" in draw
assert "const int use_classic = prg_compat || vka_classic_rp();" in pso
assert ".pNext = use_classic ? P->ri.pNext : &P->ri" in pso
assert "if (prg_compat && !P->ci.renderPass) return 0;" in pso
assert "k->prg_depth == PRG_LATE && !mesh" in pso
assert "mod = vka_shader_pfb_pick(mod, 1, k->alpha_func)" in pso
assert "k->a2c = 1" not in pso
assert "len - offsetof(gkey_full, k)" in pso
code = r"""
#include <vulkan/vulkan_core.h>
#include <assert.h>
#include <stddef.h>
#include <string.h>
#include "vka_gkey.h"
#include "prg_qdepth.h"
_Static_assert(offsetof(vka_gkey, prg_depth) == 60, "key gap");
_Static_assert(offsetof(vka_gkey, tex_u) == 64, "texture mask offset");
_Static_assert(offsetof(vka_gkey, va) == 212, "dynamic key size");
_Static_assert(sizeof(vka_gkey) == 992, "prewarm key ABI");
int main(void) {
    uint64_t v=UINT64_C(0x518a96a76b22d1fe), f=UINT64_C(0xb56b768f0f3035d5);
    assert(prg_depth_match(1,v,f,0,0,129,1,512,512));
    assert(prg_depth_match(1,v,f,0,0,129,1,768,768));
    assert(prg_depth_match(1,v,f,0,0,129,1,1024,1024));
    assert(prg_depth_match(1,v,f,0,0,129,1,384,384));
    assert(!prg_depth_match(0,v,f,0,0,129,1,512,512));
    assert(!prg_depth_match(1,v,f,0,0,129,1,512,256));
    assert(!prg_depth_match(1,v,f,0,0,129,1,2048,2048));
    assert(!prg_depth_match(1,v+1,f,0,0,129,1,512,512));
    assert(!prg_depth_match(1,v,f-1,0,0,129,1,512,512));
    assert(!prg_depth_match(1,v,f,1,0,129,1,512,512));
    assert(!prg_depth_match(1,v,f,0,1,129,1,512,512));
    assert(!prg_depth_match(1,v,f,0,0,130,1,512,512));
    assert(!prg_depth_match(1,v,f,0,0,129,4,512,512));
    vka_gkey keys[3] = {0};
    for (int i=0;i<3;i++) {
        keys[i].prg_depth = i;
        for (int j=0;j<i;j++) assert(memcmp(&keys[i],&keys[j],offsetof(vka_gkey,va)));
    }
    for (int mask=0;mask<64;mask++) {
        int m=mask&1,c=mask&2,a=mask&4,im=mask&8,gpl=mask&16,cut=mask&32;
        int plan=prg_depth_plan(m,c,a,im,gpl,cut);
        if (!m||c||gpl||cut) assert(plan==PRG_DYNAMIC);
        else if (!a && im) assert(plan==PRG_CLASSIC);
        else assert(plan==PRG_LATE);
    }
    return 0;
}
"""
with tempfile.TemporaryDirectory() as td:
    src, exe = Path(td)/"depth.c", Path(td)/"depth"
    src.write_text(code, encoding="utf8")
    runners = [("gcc", [])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        runners.append(("aarch64-linux-gnu-gcc", ["qemu-aarch64"]))
    for cc, run in runners:
        subprocess.run([cc, "-std=gnu11", "-Wall", "-Werror", "-O2", "-I", vk, "-I", vk.parents[1]/"third_party/vulkan-headers/include",
                        src, *(["-static"] if run else []), "-o", exe], check=True)
        subprocess.run([*run, exe], check=True, timeout=10)
        print(f"PASS: {cc} stock depth pair, classic / dynamic fallback and pipeline key ABI")
