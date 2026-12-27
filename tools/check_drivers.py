"""Compile the launcher's actual driver resolution, persistence and environment methods on JDK 17."""
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("runtime")
src = (root / "android/app/src/main/java/dev/nxnative/android/GpuDriver.java").read_text(encoding="utf8")
methods = src[src.index("    static Info selected(Context c)"):src.index("    private static JSONObject meta(")]
before = """
import java.io.File;
import java.util.*;

class DriverCheck {
    static final class Context {}
    static final class PragmaProfile { static final String ID = "0400C76024710000"; }
    static final class Recommend { static final String SYSTEM = ":system"; }
    static final class R { static final class string { static int game_gpu_driver_system; } }
    static final class Tx { static String s(int id) { return "system"; } }
    static final class Info {
        File dir;
        Info(String name) { dir = new File("/gpu_drivers", name); }
        String label() { return dir.getName(); }
    }
    static final List<Info> drivers = new ArrayList<>();
    static List<Info> installed(Context c) { return drivers; }
    static final class Prefs {
        static final Prefs instance = new Prefs();
        final Map<String,String> values = new HashMap<>();
        int commits;
        static String gameKey(String k, String id) { return k + "@" + id; }
        static Prefs of(Context c) { return instance; }
        static String recommendedDriver(Context c, String id) { return "Other"; }
        String getString(String key, String d) { return values.getOrDefault(key, d); }
        Prefs edit() { return this; }
        Prefs putString(String key, String value) { values.put(key, value); return this; }
        Prefs remove(String key) { values.remove(key); return this; }
        boolean commit() { commits++; return true; }
    }
"""
after = """
    static void check(Context c, Info expected) {
        String id = PragmaProfile.ID;
        assert selected(c) == expected;
        assert selected(c, null) == expected;
        assert selected(c, id) == expected;
        assert isSystem(c) == (expected == null);
        List<String> out = new ArrayList<>();
        env(c, id, out);
        if (expected == null) assert out.isEmpty();
        else assert out.equals(List.of("DM_VK_DRIVER=" + expected.dir.getPath()));
    }
    public static void main(String[] args) {
        if (!DriverCheck.class.desiredAssertionStatus()) throw new AssertionError("need -ea");
        Context c = new Context();
        String id = PragmaProfile.ID;
        Prefs p = Prefs.of(c);
        Info turnip = new Info("Turnip"), other = new Info("Other");
        drivers.addAll(List.of(turnip, other));
        check(c, null);
        p.putString("gpu_driver", "Turnip");
        check(c, turnip);
        p.putString("gpu_driver@" + id, SYSTEM);
        check(c, null);
        select(c, other);
        check(c, other);
        assert p.commits == 1 && p.getString("gpu_driver", "").equals("Other") && choice(c, id).equals("Other");
        select(c, null);
        check(c, null);
        assert p.commits == 2 && p.getString("gpu_driver", "?").isEmpty() && choice(c, id).equals(SYSTEM);
        choice(c, id, "Turnip");
        check(c, turnip);
        assert p.getString("gpu_driver", "").equals("Turnip");
        drivers.remove(turnip);
        check(c, null);
        select(c, null);
        drivers.add(turnip);
        check(c, null);
        System.out.println("PASS: old override, global selection, title pick, removal, fallback, driver launch environment");
    }
}
"""
with tempfile.TemporaryDirectory() as path:
    source = Path(path) / "DriverCheck.java"
    source.write_text(before + methods.replace("android.content.SharedPreferences.Editor", "Prefs") + after, encoding="utf8")
    subprocess.run(["java", "-ea", str(source)], check=True)
