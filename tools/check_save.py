"""Test the Android lifecycle checkpoint with the real saver loop and mocked disk writes."""
from pathlib import Path
import subprocess as sp
import sys
import tempfile

base = Path(sys.argv[1])
pso = (base / "dm/gfx/vk_android/vka_pso.c").read_text()
host = (base / "dm/host/android/input_android.c").read_text()
game = (base / "android/app/src/main/java/dev/nxnative/android/GameActivity.java").read_text()
assert "gettid() == getpid()) { prg_save_checkpoint(0); return; }" in pso
assert "g_sv_up = 1;" in pso and "int request = force || atomic_load(&g_prep) ? 2 : 1;" in pso
entry = host[host.index("void nxhost_lifecycle(int ev) {"):]
assert entry.index("if (ev == 6)") < entry.index("prg_save_checkpoint(1)") < entry.index("pthread_mutex_lock(&g_lc_mu)")
exit_code = game[game.index("private void endProcess() {"):]
assert exit_code.index("exit.postDelayed(kill, 900)") < exit_code.index("new Thread(() -> {") < exit_code.index("Native.lifecycle(6)") < exit_code.index("exit.postAtTime(kill, earliest)")
a = pso.index("static pthread_mutex_t g_sv_mu")
b = pso.index("static void *saver_main(void *a) {")
code = r"""
#define _GNU_SOURCE
#include <pthread.h>
#include <stdatomic.h>
#include <assert.h>
#include <unistd.h>
#include <stdio.h>
#define VLOG(...) ((void)0)
#define vka_fp_host(x) ((void)0)
static pthread_mutex_t g_save_mu = PTHREAD_MUTEX_INITIALIZER;
static _Atomic int writes, hold;
static void save_now(int routine) {
    assert(!routine);
    ++writes;
    while (hold) usleep(1000);
}
""" + pso[a:pso.index("\n}", a)+2] + "\n" + pso[b:pso.index("\n}", b)+2] + r"""
int main(void) {
    alarm(8);
    prg_save_checkpoint(1);
    assert(!prg_save_requested && !writes);
    g_sv_up = 1;
    hold = 1;
    prg_save_checkpoint(0);
    prg_save_checkpoint(0);
    assert(g_sv_want == 2 && !prg_save_finished);
    pthread_t t;
    assert(!pthread_create(&t, NULL, saver_main, NULL));
    while (!writes) usleep(1000);
    prg_save_checkpoint(1); // bounded even with a stalled writer
    assert(!prg_save_finished && writes == 1);
    hold = 0;
    prg_save_checkpoint(1);
    assert(prg_save_finished == 4 && writes >= 2 && writes <= 3);
    return 0;
}
"""
for cc, runner in [("gcc", []), ("aarch64-linux-gnu-gcc", ["qemu-aarch64"])]:
    with tempfile.TemporaryDirectory() as tmp:
        sp.run([cc, "-std=gnu11", "-O2", "-Wall", "-Werror", "-static", "-pthread", "-x", "c",
                "-", "-o", "test"], input=code, text=True, cwd=tmp, check=True)
        sp.run([*runner, "./test"], cwd=tmp, check=True, timeout=15)
        print(f"PASS: {cc} async background save, coalescing, bounded worker exit and in-flight checkpoint")
