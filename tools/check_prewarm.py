"""Test the production Turnip prewarm fallback on host and ARM64."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

pso = (Path(sys.argv[1]) / "dm/gfx/vk_android/vka_pso.c").read_text()
helper = pso[pso.index("static FILE *prg_seed_keys("):pso.index("static void pw_load(void) {")]
opening = pso[pso.index('    FILE *f = fopen(g_pw_path, "rb");'):pso.index("    // No list of this driver's yet:")]
assert 'fopen(previous, "rb")' in helper and "g_pc_path" not in helper
assert pso.index("prg_seed_keys()))") < pso.index("pw_take(d, (size_t)sz")
code = r"""
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#define VLOG(...) ((void)0)
#define VK_DRIVER_ID_MESA_TURNIP 18
static struct { int driver_id; } V = {18};
static char g_pw_path[1100];
static int g_pw_dirty;
""" + helper + r"""
static void check(const char *path, int expected, int dirty) {
    strcpy(g_pw_path, path);
    g_pw_dirty = 0;
""" + opening + r"""
    assert(!strcmp(path, g_pw_path));
    assert((f ? fgetc(f) : EOF) == expected);
    if (f) fclose(f);
    assert(g_pw_dirty == dirty);
}
static void put(const char *path, int c) {
    FILE *f = fopen(path, "wb");
    assert(f && fputc(c, f) == c && !fclose(f));
}
int main(void) {
    const char *path = "V41.keys.v3.prg1.c1";
    put("V41.keys.v3.c1", 'A');
    put("V41.keys.v3", 'B');
    put("V41.bin.v3.c7", 'C');
    unsetenv("DM_VK_PREWARM_FILE");
    unsetenv("DM_VK_PCACHE");
    setenv("DM_PRG_TURNIP_CS", "1", 1);
    check(path, 'A', 1);
    check("V41.keys.v3.prg1", 'B', 1);
    check("V41.keys.v3.prg1.c7", EOF, 0);
    check("other.keys.v3.prg1.c1", EOF, 0);
    check("V41.keys.v3.prg1.c8", EOF, 0);
    check("V41.keys.v3.c1", 'A', 0);
    V.driver_id = 8;
    check(path, EOF, 0);
    V.driver_id = 18;
    setenv("DM_VK_PCACHE", "override", 1);
    check(path, EOF, 0);
    unsetenv("DM_VK_PCACHE");
    setenv("DM_VK_PREWARM_FILE", "override", 1);
    check(path, EOF, 0);
    unsetenv("DM_VK_PREWARM_FILE");
    setenv("DM_PRG_TURNIP_CS", "0", 1);
    check(path, EOF, 0);
    setenv("DM_PRG_TURNIP_CS", "1", 1);
    put(path, 'D');
    check(path, 'D', 0);
    check("V41.keys.v3.c1", 'A', 0);
}
"""
for cc, runner in [("gcc", []), ("aarch64-linux-gnu-gcc", ["qemu-aarch64"])]:
    with tempfile.TemporaryDirectory() as tmp:
        sp.run([cc, "-std=gnu11", "-O2", "-Wall", "-Werror", "-static", "-x", "c", "-", "-o", "test"],
               input=code, text=True, cwd=tmp, check=True)
        sp.run([*runner, "./test"], cwd=tmp, check=True)
        print(f"PASS: {cc} Turnip private prewarm, same-driver key seed, suffix and override guards")
