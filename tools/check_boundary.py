"""Exercise the bounded stock Qualcomm material transition on host and ARM64."""
from pathlib import Path
from shutil import which
import subprocess
import sys
import tempfile

vk = Path(sys.argv[1]) / "dm/gfx/vk_android"
draw, replay, header = [(vk / p).read_text(encoding="utf8") for p in ("vka_draw.c", "vka_exec.c", "vka.h")]
enum = header[header.index("enum { CR_PART_BEGIN"):].split(";", 1)[0] + ";"
helpers = draw[draw.index("#define PRG_MATERIAL_KEY"):draw.index("static uint64_t g_skip_dev")]
assert draw.index("prg_before_pass(g_cb") < draw.index("vk.vkCmdBeginRenderPass(g_cb, &rb")
assert draw.index("prg_before_pass(g_cb") < draw.index("if (!R.classic) vk.vkCmdBeginRendering")
end = draw[draw.index("void vka_rp_end(void) {"):]
assert end.index("vk.vkCmdEndRendering(g_cb)") < end.index("prg_after_pass(g_cb") < end.index("bcrt_flush();")
assert end.index("bcrt_flush();") < end.index("vka_crumb(g_cb, CR_PASS_END")
dispatch = draw[draw.index("void vka_dispatch(vka_dstate *d,"):draw.index("void vka_draw_stats(")]
assert dispatch.index("prg_after_cs = 0") < dispatch.index("vka_rp_end()")
assert dispatch.index("vk.vkCmdDispatchIndirect(g_cb") < dispatch.index("prg_material_done(g_cb")
assert dispatch.index("vk.vkCmdDispatch(g_cb") < dispatch.index("prg_material_done(g_cb")
assert "void vka_draw_cb_switch(VkCommandBuffer cb) { prg_after_cs = 0;" in draw
assert "void vka_draw_sub_begin(VkCommandBuffer cb, unsigned slot) {\n    prg_after_cs = 0;" in draw
assert "if (prg_split || vka_ind_split())" in draw and "if (!g_cb || vka_hung()) return 0;" in draw
assert "if (ordered) dst |= VK_PIPELINE_STAGE_ALL_COMMANDS_BIT" in replay
assert "if (v % CRUMB_N == i" in replay
assert "c->kind < sizeof kn / sizeof kn[0]" in replay

code = r"""
#include <stdint.h>
#include <assert.h>
#include <stdio.h>
typedef uintptr_t VkCommandBuffer;
static struct {int prg_qcom_safe;} V;
static int prg_watch, g_crumb_lv, hung, kind, writes;
static uint64_t frame, tag;
static char report[512];
#define VLOG(...) ((void)snprintf(report,sizeof report,__VA_ARGS__))
static int vka_hung(void) { return hung; }
static int vka_crumbs_level(void) { return g_crumb_lv; }
static uint64_t vka_exec_replay_frame(void) { return frame; }
static void vka_crumb(VkCommandBuffer cb, int k, uint64_t key) {
    assert(cb == 1); ++writes; kind=k; tag=key;
}
""" + enum + "\n" + replay[replay.index("int prg_auto_capture(void) {"):replay.index("void vka_crumb(VkCommandBuffer cb, int kind, uint64_t key) {")] + helpers + r"""
int main(void) {
    const uint64_t t = UINT64_C(0x8ccc5ad89181ea36);
    assert(t == PRG_MATERIAL_KEY && CR_512_END == 8);
    g_crumb_lv=2;
    prg_material_done(1,t);
    prg_before_pass(1,512,512,4); prg_after_pass(1,4,1,0);
    assert(writes==0 && !prg_take_split());
    V.prg_qcom_safe=1;
    prg_material_done(1,t+1);
    prg_before_pass(1,512,256,5); prg_after_pass(1,5,1,0);
    assert(writes==0);
    // Manual / Alternate traces must never change submission boundaries.
    prg_material_done(1,t);
    assert(kind==CR_MATERIAL_END && tag==t && writes==1 && !prg_take_split());
    prg_before_pass(1,512,512,6);
    assert(kind==CR_512_BEGIN && tag==6 && prg_track_pass);
    prg_after_pass(1,6,0,1);
    assert(kind==CR_512_END && tag==6 && !prg_track_pass && writes==3);
    g_crumb_lv=1; prg_material_done(1,t);
    assert(writes==3 && !prg_take_split());
    g_crumb_lv=2; prg_watch=2;
    for (frame=40;frame<52;frame++) {
        for (int i=0;i<5;i++) {
            prg_material_done(1,t);
            assert(prg_take_split()==(i<2));
            assert(!prg_take_split());
        }
    }
    prg_material_done(1,t); frame++; assert(!prg_take_split());
    prg_material_done(1,t); hung=1; assert(!prg_take_split()); hung=0;
    prg_material_done(1,t); prg_watch=-1; assert(!prg_take_split());
    g_crumb_lv=0;
    prg_material_done(1,t); assert(!prg_take_split());
    return 0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    src=Path(tmp)/"boundary.c"
    src.write_text(code, encoding="utf8")
    compilers=[("gcc",[])]
    if which("aarch64-linux-gnu-gcc") and which("qemu-aarch64"):
        compilers.append(("aarch64-linux-gnu-gcc",["qemu-aarch64"]))
    for compiler, runner in compilers:
        binary=Path(tmp)/"transition"
        subprocess.run([compiler, "-std=gnu11", "-O2", "-Wall", "-Werror", *([] if not runner else ["-static"]), str(src), "-o", str(binary)], check=True)
        subprocess.run([*runner, str(binary)], check=True, timeout=15)
        print(f"PASS: {compiler} bounded Qualcomm material transition and 512 pass markers")
